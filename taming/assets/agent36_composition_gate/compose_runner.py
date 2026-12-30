#!/usr/bin/env python3
"""Reproducible end-to-end tam04 + tam05 overlay composition runner.

Composes a prepared Unity project in BOTH orders (tam04 overlay -> tam05
applier, and tam05 applier -> tam04 overlay), proves byte-identical tree
equality (order independence), checks second-apply idempotency, runs
compose_gate.py on both trees, and optionally runs the owners' verifiers,
CI validate_taming_project.py and agent-45's overlay gate, capturing compact
JSON evidence.

Usage (Windows or Linux):
  python compose_runner.py \
    --pristine PREPARED_DIR \
    --tam04-overlay tam04/project \
    --tam05-applier tam05/assets/apply_tam05.py \
    --ci-scripts scripts/taming \
    --tam04-verifier tam04/verify_project.py \
    --tam05-verifier tam05/assets/verify_overlay.py \
    --agent45-gate agent45_overlay_gate/verify_overlay_gate.py \
    --json-out evidence/composition_evidence.json

The pristine project is copied twice (about 400 MB each on the current
export).  With --work DIR the trees are kept for inspection; otherwise a temp
directory is removed at the end unless --keep-work is given.
Exit code: 0 when both orders compose to the same tree and compose_gate passes
on both; 1 otherwise.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
GATE = HERE / "compose_gate.py"


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def snapshot(root: Path) -> dict:
    out = {}
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames.sort()
        for name in sorted(filenames):
            p = Path(dirpath) / name
            rel = p.relative_to(root).as_posix()
            out[rel] = (p.stat().st_size, sha256_file(p))
    return out


def digest_of(snap: dict) -> str:
    h = hashlib.sha256()
    for rel in sorted(snap):
        size, digest = snap[rel]
        h.update(f"{rel} {size} {digest}\n".encode("utf-8"))
    return h.hexdigest()


def tree_info(root: Path) -> dict:
    snap = snapshot(root)
    return {
        "files": len(snap),
        "bytes": sum(v[0] for v in snap.values()),
        "digest": digest_of(snap),
    }


def diff_snapshots(base: dict, other: dict) -> dict:
    added = sorted(set(other) - set(base))
    removed = sorted(set(base) - set(other))
    changed = sorted(k for k in set(base) & set(other) if base[k] != other[k])
    return {
        "added": len(added),
        "removed": len(removed),
        "changed": len(changed),
        "added_paths": added,
        "removed_paths": removed,
        "changed_paths": changed,
    }


def copy_tree(src: Path, dst: Path):
    if os.name == "nt" and shutil.which("robocopy"):
        dst.mkdir(parents=True, exist_ok=True)
        proc = subprocess.run(
            ["robocopy", str(src), str(dst), "/MIR", "/NFL", "/NDL", "/NJH",
             "/NJS", "/NP", "/MT:8"],
            capture_output=True, text=True, encoding="utf-8", errors="replace",
        )
        if proc.returncode >= 8:
            raise RuntimeError(f"robocopy failed ({proc.returncode}): {proc.stdout}\n{proc.stderr}")
    else:
        shutil.copytree(src, dst)


def run_cmd(cmd, json_out: Path | None = None, json_compact=None):
    proc = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8",
                          errors="replace")
    result = {
        "cmd": [str(c) for c in cmd],
        "exit_code": proc.returncode,
    }
    lines = [ln for ln in (proc.stdout + "\n" + proc.stderr).splitlines() if ln.strip()]
    result["output_tail"] = lines[-4:]
    if json_out is not None and json_out.is_file():
        try:
            data = json.loads(json_out.read_text(encoding="utf-8"))
            result["json"] = json_compact(data) if json_compact else data
        except (OSError, ValueError) as exc:
            result["json_error"] = str(exc)
    return result


def compact_tam04_verify(data: dict) -> dict:
    return {
        "ok": data.get("ok"),
        "failures": [f.get("check", str(f)) if isinstance(f, dict) else str(f)
                     for f in data.get("failures", [])],
        "stats": {k: data.get("stats", {}).get(k) for k in (
            "checks", "failed_checks", "cs_files", "plugin_dlls",
            "massage_room_sha256", "meta_files", "manifest_dependencies")},
    }


def compact_tam05_verify(data: dict) -> dict:
    return {
        "ok": data.get("ok"),
        "guid_mode": data.get("guid_mode"),
        "counts": data.get("counts"),
        "failed_checks": [c.get("name") for c in data.get("checks", []) if not c.get("ok")],
        "checks_total": len(data.get("checks", [])),
    }


def compact_ci_validate(data: dict) -> dict:
    counts = data.get("counts", {})
    return {
        "errors": data.get("errors", []),
        "warnings": data.get("warnings", []),
        "counts": {k: counts.get(k) for k in (
            "unity_version", "all_cs", "scripts_cs", "firstpass_cs", "plugin_dlls",
            "scenes", "hard_marker_files", "hard_marker_occurrences",
            "dummy_shaders", "missing_cs_meta")},
    }


def compact_agent45_gate(data: dict) -> dict:
    return {
        "passed": data.get("passed"),
        "mode": data.get("mode"),
        "failures": [f.get("check") for f in data.get("failures", [])],
        "audit_summary": {
            "errors": data.get("audit_summary", {}).get("errors"),
            "error_codes": data.get("audit_summary", {}).get("error_codes"),
            "warning_codes": data.get("audit_summary", {}).get("warning_codes"),
        },
    }


def compact_apply_tam04(data: dict) -> dict:
    applied = data.get("applied")
    if isinstance(applied, list):
        actions = {}
        for item in applied:
            if isinstance(item, dict):
                action = item.get("action", "entry")
                actions[action] = actions.get(action, 0) + 1
        applied_summary = {"entries": len(applied), "actions": actions}
    else:
        applied_summary = applied
    return {
        "applied": applied_summary,
        "dry_run": data.get("dry_run"),
        "files": data.get("files"),
        "total_bytes": data.get("total_bytes"),
        "overlay": data.get("overlay"),
    }


def compact_apply_tam05(data: dict) -> dict:
    scene = data.get("scene_action", {})
    return {
        "mode": data.get("mode"),
        "conflicts": data.get("conflicts", []),
        "planned": data.get("planned"),
        "scene_action": {k: scene.get(k) for k in (
            "kind", "target", "sha256", "before_sha256", "after_sha256",
            "after_normalized_sha256", "unresolved_components", "removed_components")},
        "result": data.get("result"),
    }


def apply_order(label: str, work: Path, project: Path, args):
    out = {}
    ci_apply = Path(args.ci_scripts) / "apply_taming_overlay.py"
    tam04_manifest_out = work / f"{label}_apply_tam04.json"
    tam05_manifest_out = work / f"{label}_apply_tam05.json"

    if label == "order_a":  # tam04 -> tam05
        out["tam04"] = run_cmd(
            [sys.executable, str(ci_apply), str(args.tam04_overlay), str(project),
             "--manifest", str(tam04_manifest_out)],
            json_out=tam04_manifest_out, json_compact=compact_apply_tam04,
        )
        out["tam05"] = run_cmd(
            [sys.executable, str(args.tam05_applier), "--project", str(project),
             "--apply", "--json-out", str(tam05_manifest_out)],
            json_out=tam05_manifest_out, json_compact=compact_apply_tam05,
        )
    else:  # tam05 -> tam04
        out["tam05"] = run_cmd(
            [sys.executable, str(args.tam05_applier), "--project", str(project),
             "--apply", "--json-out", str(tam05_manifest_out)],
            json_out=tam05_manifest_out, json_compact=compact_apply_tam05,
        )
        out["tam04"] = run_cmd(
            [sys.executable, str(ci_apply), str(args.tam04_overlay), str(project),
             "--manifest", str(tam04_manifest_out)],
            json_out=tam04_manifest_out, json_compact=compact_apply_tam04,
        )
    return out


def run_verifiers(project: Path, work: Path, label: str, args):
    out = {}
    if args.tam04_verifier:
        jp = work / f"{label}_verify_tam04.json"
        out["tam04_verify"] = run_cmd(
            [sys.executable, str(args.tam04_verifier), str(project), "--json-out", str(jp)],
            json_out=jp, json_compact=compact_tam04_verify,
        )
    if args.tam05_verifier:
        jp = work / f"{label}_verify_tam05.json"
        out["tam05_verify"] = run_cmd(
            [sys.executable, str(args.tam05_verifier), "--project", str(project),
             "--json-out", str(jp)],
            json_out=jp, json_compact=compact_tam05_verify,
        )
    if args.ci_scripts and (Path(args.ci_scripts) / "validate_taming_project.py").is_file():
        jp = work / f"{label}_validate_ci.json"
        out["ci_validate"] = run_cmd(
            [sys.executable, str(Path(args.ci_scripts) / "validate_taming_project.py"),
             str(project), "--json-out", str(jp)],
            json_out=jp, json_compact=compact_ci_validate,
        )
    if args.agent45_gate:
        jp = work / f"{label}_agent45_gate.json"
        out["agent45_gate"] = run_cmd(
            [sys.executable, str(args.agent45_gate), "--project", str(project),
             "--json", str(jp)],
            json_out=jp, json_compact=compact_agent45_gate,
        )
    return out


def run_gate(project: Path, work: Path, label: str, args, compare_project=None):
    jp = work / f"{label}_compose_gate.json"
    cmd = [sys.executable, str(GATE), "--project", str(project), "--profile", args.profile,
           "--json-out", str(jp)]
    if args.tam04_manifest:
        cmd += ["--tam04-manifest", str(args.tam04_manifest)]
    if args.tam05_manifest:
        cmd += ["--tam05-manifest", str(args.tam05_manifest)]
    if args.tam04_manifest and args.tam05_manifest:
        cmd += ["--require-manifests"]
    if compare_project:
        cmd += ["--compare-project", str(compare_project)]
    res = run_cmd(cmd, json_out=jp)
    data = res.get("json")
    if isinstance(data, dict):
        res["json"] = {
            "ok": data.get("ok"),
            "profile": data.get("profile"),
            "failed_checks": [f.get("id") for f in data.get("failures", [])],
            "checks_total": len(data.get("checks", [])),
            "warnings": [w.get("code") for w in data.get("warnings", [])],
            "stats": data.get("stats", {}),
        }
    return res


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--pristine", required=True)
    ap.add_argument("--tam04-overlay", required=True)
    ap.add_argument("--tam05-applier", required=True)
    ap.add_argument("--ci-scripts", required=True)
    ap.add_argument("--work", help="keep trees here (default: temp dir, removed)")
    ap.add_argument("--keep-work", action="store_true")
    ap.add_argument("--profile", choices=("composed", "structural"), default="composed")
    ap.add_argument("--tam04-manifest",
                    help="default: <tam04-overlay>/manifest.json if present")
    ap.add_argument("--tam05-manifest",
                    help="default: <tam05-applier dir>/tam05_manifest.json if present")
    ap.add_argument("--tam04-verifier")
    ap.add_argument("--tam05-verifier")
    ap.add_argument("--agent45-gate")
    ap.add_argument("--json-out")
    args = ap.parse_args(argv)

    for label, path in (("--pristine", args.pristine), ("--tam04-overlay", args.tam04_overlay),
                        ("--tam05-applier", args.tam05_applier), ("--ci-scripts", args.ci_scripts)):
        if not Path(path).exists():
            print(f"ERROR: {label} not found: {path}", file=sys.stderr)
            return 2
    if not args.tam04_manifest:
        cand = Path(args.tam04_overlay) / "manifest.json"
        if cand.is_file():
            args.tam04_manifest = str(cand)
    if not args.tam05_manifest:
        cand = Path(args.tam05_applier).resolve().parent / "tam05_manifest.json"
        if cand.is_file():
            args.tam05_manifest = str(cand)

    if args.work:
        work = Path(args.work)
        work.mkdir(parents=True, exist_ok=True)
        keep = True
    else:
        work = Path(tempfile.mkdtemp(prefix="taming_compose_"))
        keep = args.keep_work

    try:
        order_a = work / "order_a_tam04_then_tam05"
        order_b = work / "order_b_tam05_then_tam04"
        for d in (order_a, order_b):
            if d.exists():
                shutil.rmtree(d)
        print(f"copying pristine -> {order_a}")
        copy_tree(Path(args.pristine), order_a)
        print(f"copying pristine -> {order_b}")
        copy_tree(Path(args.pristine), order_b)

        pristine_info = tree_info(Path(args.pristine))
        print(f"applying order A (tam04 -> tam05) in {order_a}")
        apply_a = apply_order("order_a", work, order_a, args)
        print(f"applying order B (tam05 -> tam04) in {order_b}")
        apply_b = apply_order("order_b", work, order_b, args)

        snap_a = snapshot(order_a)
        snap_b = snapshot(order_b)
        info_a = {"files": len(snap_a), "bytes": sum(v[0] for v in snap_a.values()),
                  "digest": digest_of(snap_a)}
        info_b = {"files": len(snap_b), "bytes": sum(v[0] for v in snap_b.values()),
                  "digest": digest_of(snap_b)}
        order_independent = info_a["digest"] == info_b["digest"]
        diff_ab = diff_snapshots(snap_a, snap_b)

        # second-apply idempotency on the composed tree
        ci_apply = Path(args.ci_scripts) / "apply_taming_overlay.py"
        re_tam05_json = work / "order_a_reapply_tam05.json"
        re_tam05 = run_cmd(
            [sys.executable, str(args.tam05_applier), "--project", str(order_a),
             "--apply", "--json-out", str(re_tam05_json)],
            json_out=re_tam05_json,
        )
        re_tam04 = run_cmd(
            [sys.executable, str(ci_apply), str(args.tam04_overlay), str(order_a)],
        )
        info_a2 = tree_info(order_a)
        second_apply = {
            "tam05_reapply": {
                "exit_code": re_tam05["exit_code"],
                "written": (re_tam05.get("json") or {}).get("result", {}).get("written")
                if isinstance(re_tam05.get("json"), dict) else None,
                "digest_unchanged": info_a2["digest"] == info_a["digest"],
                "output_tail": re_tam05["output_tail"][-2:],
            },
            "tam04_reapply": {
                "exit_code": re_tam04["exit_code"],
                "digest_unchanged": info_a2["digest"] == info_a["digest"],
                "output_tail": re_tam04["output_tail"][-2:],
            },
        }

        print("running compose gate on both orders")
        gate_a = run_gate(order_a, work, "order_a", args, compare_project=order_b)
        gate_b = run_gate(order_b, work, "order_b", args)

        verifiers = {}
        if args.tam04_verifier or args.tam05_verifier or args.agent45_gate:
            print("running external verifiers")
            verifiers["order_a"] = run_verifiers(order_a, work, "order_a", args)
            verifiers["order_b"] = run_verifiers(order_b, work, "order_b", args)

        evidence = {
            "schema": 1,
            "tool": "agent36_compose_runner",
            "profile": args.profile,
            "inputs": {
                "pristine": {"path": str(Path(args.pristine)), **pristine_info},
                "tam04_overlay": {
                    "path": str(Path(args.tam04_overlay)),
                    "manifest": str(args.tam04_manifest) if args.tam04_manifest else None,
                    "manifest_sha256": sha256_file(Path(args.tam04_manifest))
                    if args.tam04_manifest and Path(args.tam04_manifest).is_file() else None,
                },
                "tam05_applier": {
                    "path": str(Path(args.tam05_applier)),
                    "sha256": sha256_file(Path(args.tam05_applier)),
                    "manifest": str(args.tam05_manifest) if args.tam05_manifest else None,
                    "manifest_sha256": sha256_file(Path(args.tam05_manifest))
                    if args.tam05_manifest and Path(args.tam05_manifest).is_file() else None,
                },
            },
            "trees": {
                "pristine": pristine_info,
                "order_a_tam04_then_tam05": info_a,
                "order_b_tam05_then_tam04": info_b,
            },
            "order_independent": order_independent,
            "diff_order_a_vs_pristine": diff_snapshots(snapshot(Path(args.pristine)), snap_a),
            "diff_order_a_vs_order_b": diff_ab,
            "apply": {"order_a": apply_a, "order_b": apply_b},
            "second_apply": second_apply,
            "gate": {"order_a": gate_a, "order_b": gate_b},
            "verifiers": verifiers,
        }
        gate_ok = bool(
            isinstance(gate_a.get("json"), dict) and gate_a["json"].get("ok")
            and isinstance(gate_b.get("json"), dict) and gate_b["json"].get("ok")
        )
        ok = order_independent and gate_ok
        evidence["ok"] = ok
        out_path = Path(args.json_out) if args.json_out else work / "composition_evidence.json"
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(json.dumps(evidence, indent=2) + "\n", encoding="utf-8")

        print(f"order_a digest={info_a['digest']} files={info_a['files']} bytes={info_a['bytes']}")
        print(f"order_b digest={info_b['digest']} files={info_b['files']} bytes={info_b['bytes']}")
        print(f"order_independent={order_independent} gate_a_ok={gate_a.get('json', {}).get('ok')} "
              f"gate_b_ok={gate_b.get('json', {}).get('ok')}")
        print(f"evidence: {out_path}")
        return 0 if ok else 1
    finally:
        if not keep:
            shutil.rmtree(work, ignore_errors=True)


if __name__ == "__main__":
    sys.exit(main())
