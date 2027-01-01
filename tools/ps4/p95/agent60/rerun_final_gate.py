#!/usr/bin/env python3
"""p95 helper agent-60: one-command truthful final release-gate rerun.

Runs the exact final gate commands against a clean candidate worktree and,
optionally, fail-closed checks for the delivered final single-file PS4 PKG
v2.1 + PS4 crash-fix pins.

Exit codes:
  0  all executed gates returned 0 AND any supplied final-package checks passed
  2  BLOCKED (gate blocker, stale interim artifact, or required final package absent)
  3  PENDING_CONSOLE (no host blockers, console sign-off still pending)

This tool never edits the candidate tree and never fabricates console PASS.
"""
from __future__ import annotations

import argparse
import datetime
import hashlib
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

PIN_BOOT = {
    "analysis/gameplay/blueprint_probe.json": ("f65d1295f70028d79c125ce370d10f20cff5c79fef6c9543f98d83f7754a92f9", 119926),
    "analysis/gameplay/extracted/event_scripts/title.json": ("f393fbe3eca5bf17a26304eeb232956f08a7791f76efb6e202af200c9a03756d", 8457),
    "analysis/video/video_inventory.json": ("a706f8b9012a70c7389b613f1ea1e422e86ceb462394071f8036afc786080817", 491557),
}
PIN_FINAL_ELF = "be81fbd26f89799e79adee0a50ad48f445991f3d8e471930894545311479c6a8"
PIN_REGENERATED_MANIFEST = "4525faa9e8c4c554a95fde7f6988a6722429f819573157cdd5551886eb6903da"
PIN_REGENERATED_MANIFEST_BYTES = 292017
PIN_STALE_MANIFEST = "1df0c14414401366c59c44a4c5a43f14fa69e60f9571ebc88e2050af2dea7fab"
PIN_SHADER_MANIFEST = "8cfd506e4228032e6230e67b6ec270e3d9ae130a50a5bf455af7a218e0bd3cd2"
PIN_SHADER_MANIFEST_BYTES = 3059
PIN_SHADERS = {
    "clear.frag.sb": "be391a2b3606e4bc9d4142727384b420062429ca7346000ea4d17cfdaf1c2630",
    "dg_2d.frag.sb": "411de9fafa40b7ab4b07e1575cb021db0677ad91e871522bd7fef83167030192",
    "dg_2d.vert.sb": "7a93aa8f021362e376cd1f69c23a68f162e2526c58df1ce1d2b25f7dd459540d",
    "dg_scene3d.frag.sb": "3bde95459652b1471b6728f2da925dfcb42bb1a06cc32a3281b7a50b0a3e12fb",
    "dg_scene3d.vert.sb": "7842340086b0fd04ed37654515e40b6696b5ed60f60e5280306f9ccf47abc9e3",
    "tri_static.frag.sb": "a85b5ac8f4fd4089d3a8943e11f22c597705de02da05ea24567d046bdb93200f",
    "tri_static.vert.sb": "dbc2c7f4d19c29a23c5361049cd7dac299ed6c40f36dfc0e153ced7a9e13183c",
}
MANIFEST_COPIES = (
    "movies/prepared_movies_manifest.json",
    "assets/prepared_movies_manifest.json",
    "analysis/video/prepared_movies_manifest.json",
)
REJECTED_PKG_SHA_PREFIXES = {
    "6c411665": "gofile interim TEST-ONLY package (318 extras, missing 3 boot files, stale manifest)",
    "50899a05": "stale split-release v2.1 candidate (8 extras, split parts)",
    "9fa31ab5": "published v2.0 PKG (old p21 ELF 796913c1)",
}
REJECTED_LABEL_RE = re.compile(r"TEST|INCOMPLETE|interim|part-a|split", re.IGNORECASE)
HEX64_RE = re.compile(r"^[0-9a-f]{64}$")


def utcnow() -> str:
    return datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def run_cmd(name: str, argv: list[str], cwd: Path, out: Path, timeout: int) -> dict:
    started = utcnow()
    try:
        cp = subprocess.run(argv, cwd=str(cwd), capture_output=True, text=True,
                            encoding="utf-8", errors="replace", timeout=timeout)
        rc, stdout, stderr = cp.returncode, cp.stdout or "", cp.stderr or ""
        timed_out = False
    except subprocess.TimeoutExpired as exc:
        rc, timed_out = 124, True
        stdout = exc.stdout.decode("utf-8", "replace") if isinstance(exc.stdout, bytes) else (exc.stdout or "")
        stderr = exc.stderr.decode("utf-8", "replace") if isinstance(exc.stderr, bytes) else (exc.stderr or "")
    log = out / f"{name}.log"
    log.write_text(f"$ {' '.join(argv)}\n[exit {rc}] {started} -> {utcnow()}\n{stdout}\n{stderr}", encoding="utf-8", newline="\n")
    return {
        "name": name,
        "argv": argv,
        "exit_code": rc,
        "timed_out": timed_out,
        "started_utc": started,
        "finished_utc": utcnow(),
        "stdout_tail": (stdout or "")[-2000:],
        "stderr_tail": (stderr or "")[-2000:],
        "log": {"path": str(log.name), "sha256": sha256_file(log), "bytes": log.stat().st_size},
    }


def git_state(root: Path) -> dict:
    def git(args: list[str]) -> str:
        try:
            cp = subprocess.run(["git", *args], cwd=str(root), capture_output=True, text=True, timeout=30)
            return cp.stdout.strip()
        except Exception as exc:  # pragma: no cover - defensive
            return f"<git error: {exc}>"
    status = git(["status", "--porcelain"])
    return {"head": git(["rev-parse", "HEAD"]), "branch": git(["rev-parse", "--abbrev-ref", "HEAD"]),
            "dirty": bool(status), "status_lines": status.splitlines()[:20]}


def final_package_checks(args, root: Path) -> dict:
    checks: list[dict] = []
    def add(cid: str, ok: bool, detail):
        checks.append({"id": cid, "ok": bool(ok), "detail": detail})

    have_any = any([args.final_delivery_json, args.final_pkg, args.final_extract_root, args.staging_manifest_json])
    if not have_any:
        add("final_package_evidence_supplied", False,
            "no --final-delivery-json / --final-pkg / --final-extract-root / --staging-manifest-json supplied")
        return {"provided": False, "ok": False, "checks": checks, "observed": {}}

    observed: dict = {}
    delivery = None
    if args.final_delivery_json:
        p = Path(args.final_delivery_json)
        try:
            delivery = json.loads(p.read_text(encoding="utf-8-sig"))
            observed["delivery_json"] = str(p)
        except Exception as exc:
            add("delivery_json_parse", False, f"{p}: {exc}")
            delivery = None
    if delivery is not None:
        schema = str(delivery.get("schema", ""))
        add("delivery_schema", schema.startswith("dgps4.p93.final-delivery/"),
            {"schema": schema})
        name = str(delivery.get("name", ""))
        label = str(delivery.get("label", ""))
        add("delivery_name_single_pkg", name.lower().endswith(".pkg") and not REJECTED_LABEL_RE.search(name),
            {"name": name})
        add("delivery_label_not_test_or_interim", bool(label) and not REJECTED_LABEL_RE.search(label),
            {"label": label})
        sha = str(delivery.get("sha256", "")).lower()
        bad = next((pfx for pfx in REJECTED_PKG_SHA_PREFIXES if sha.startswith(pfx)), None)
        add("delivery_sha_not_stale_or_interim", bool(HEX64_RE.fullmatch(sha)) and bad is None,
            {"sha256": sha, "rejected_reason": REJECTED_PKG_SHA_PREFIXES.get(bad) if bad else None})
        size = delivery.get("size", delivery.get("bytes"))
        add("delivery_size_plausible_full_pkg", isinstance(size, int) and 2_500_000_000 <= size <= 3_000_000_000,
            {"size": size})
        page = delivery.get("downloadPage") or delivery.get("url") or delivery.get("directLink")
        add("delivery_download_page_present", isinstance(page, str) and page.startswith("http"),
            {"downloadPage": page})
        elf = str(delivery.get("embedded_elf_sha256", "")).lower()
        add("delivery_embedded_elf_final_be81fbd2", elf == PIN_FINAL_ELF, {"embedded_elf_sha256": elf})
        man = str(delivery.get("prepared_movies_manifest_sha256", "")).lower()
        add("delivery_uniform720_manifest_regenerated_4525faa9",
            man == PIN_REGENERATED_MANIFEST,
            {"prepared_movies_manifest_sha256": man, "stale_1df0c144": man == PIN_STALE_MANIFEST})
        observed["delivery"] = {k: delivery.get(k) for k in
                                ("schema", "name", "size", "bytes", "sha256", "downloadPage", "url",
                                 "label", "embedded_elf_sha256", "prepared_movies_manifest_sha256")}

    if args.final_pkg:
        p = Path(args.final_pkg)
        if not p.is_file():
            add("local_final_pkg_exists", False, str(p))
        else:
            size = p.stat().st_size
            sha = sha256_file(p)
            bad = next((pfx for pfx in REJECTED_PKG_SHA_PREFIXES if sha.startswith(pfx)), None)
            add("local_final_pkg_not_interim_or_stale", bad is None and not REJECTED_LABEL_RE.search(p.name),
                {"path": str(p), "bytes": size, "sha256": sha,
                 "rejected_reason": REJECTED_PKG_SHA_PREFIXES.get(bad) if bad else None})
            observed["local_pkg"] = {"path": str(p), "bytes": size, "sha256": sha}
            if delivery is not None:
                add("local_pkg_matches_delivery_sha", sha == str(delivery.get("sha256", "")).lower(),
                    {"local": sha, "declared": delivery.get("sha256")})
                dsize = delivery.get("size", delivery.get("bytes"))
                add("local_pkg_matches_delivery_size", size == dsize, {"local": size, "declared": dsize})

    if args.staging_manifest_json:
        p = Path(args.staging_manifest_json)
        try:
            doc = json.loads(p.read_text(encoding="utf-8-sig"))
            entries = doc.get("files") if isinstance(doc, dict) else doc
            if not isinstance(entries, list):
                raise ValueError("manifest has no files/entries list")
            rels = {}
            for e in entries:
                if isinstance(e, dict):
                    rel = e.get("stage_path") or e.get("path") or e.get("stage_rel")
                    if rel:
                        rels[str(rel).replace("\\", "/")] = e
                elif isinstance(e, str):
                    rels[e.replace("\\", "/")] = {}
            obs = {"count": len(rels), "path": str(p)}
            add("staging_extras_count_321", len(rels) == 321, obs)
            boot_ok = all(rel in rels for rel in PIN_BOOT)
            add("staging_has_three_boot_files", boot_ok,
                {"present": {rel: (rel in rels) for rel in PIN_BOOT}})
            bad_manifest = []
            for rel in MANIFEST_COPIES:
                if rel in rels:
                    e = rels[rel]
                    msha = str(e.get("sha256", "")).lower()
                    mbytes = e.get("bytes")
                    if msha and (msha != PIN_REGENERATED_MANIFEST or (mbytes is not None and mbytes != PIN_REGENERATED_MANIFEST_BYTES)):
                        bad_manifest.append({"path": rel, "sha256": msha, "bytes": mbytes})
            add("staging_manifest_regenerated_4525faa9", not bad_manifest and any(r in rels for r in MANIFEST_COPIES),
                {"bad_manifest_copies": bad_manifest,
                 "manifest_copies_present": [r for r in MANIFEST_COPIES if r in rels]})
        except Exception as exc:
            add("staging_manifest_parse", False, f"{p}: {exc}")

    if args.final_extract_root:
        root = Path(args.final_extract_root)
        if not root.is_dir():
            add("final_extract_root_exists", False, str(root))
        else:
            boot_results = {}
            for rel, (want, want_bytes) in PIN_BOOT.items():
                fp = root / rel
                ok = fp.is_file() and fp.stat().st_size == want_bytes and sha256_file(fp) == want
                boot_results[rel] = {"present": fp.is_file(), "ok": ok}
            add("extract_three_boot_files_pinned", all(v["ok"] for v in boot_results.values()), boot_results)
            man_results = []
            for rel in MANIFEST_COPIES:
                fp = root / rel
                if fp.is_file():
                    sha = sha256_file(fp)
                    man_results.append({"path": rel, "bytes": fp.stat().st_size, "sha256": sha,
                                        "ok": sha == PIN_REGENERATED_MANIFEST and fp.stat().st_size == PIN_REGENERATED_MANIFEST_BYTES})
            add("extract_uniform720_manifest_regenerated_4525faa9",
                bool(man_results) and all(x["ok"] for x in man_results), man_results)
            shader_results = {}
            for name, want in PIN_SHADERS.items():
                fp = root / "assets/shaders" / name
                shader_results[name] = bool(fp.is_file() and sha256_file(fp) == want)
            add("extract_7_gnm_shaders_pinned", all(shader_results.values()), shader_results)
            sm = root / "assets/shaders/shader-manifest.json"
            sm_ok = sm.is_file() and sm.stat().st_size == PIN_SHADER_MANIFEST_BYTES and sha256_file(sm) == PIN_SHADER_MANIFEST
            add("extract_shader_manifest_8cfd506e", sm_ok,
                {"present": sm.is_file(), "bytes": sm.stat().st_size if sm.is_file() else None,
                 "sha256": sha256_file(sm) if sm.is_file() else None})
            stale = root / "analysis/video/prepared_movies_manifest.json"
            add("extract_no_stale_action_manifest_1df0c144",
                not (stale.is_file() and sha256_file(stale) == PIN_STALE_MANIFEST),
                {"stale_present": stale.is_file() and sha256_file(stale) == PIN_STALE_MANIFEST})
            observed["extract_root"] = str(root)

    ok = all(c["ok"] for c in checks)
    return {"provided": True, "ok": ok, "checks": checks, "observed": observed}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--repo-root", required=True)
    ap.add_argument("--out-dir", required=True)
    ap.add_argument("--evidence-dir", default="analysis/release_gate/final")
    ap.add_argument("--tree-label", default="p95 helper agent-60 final-gate rerun")
    ap.add_argument("--run-host-build", action="store_true")
    ap.add_argument("--build-dir", default="")
    ap.add_argument("--final-delivery-json", default="")
    ap.add_argument("--final-pkg", default="")
    ap.add_argument("--final-extract-root", default="")
    ap.add_argument("--staging-manifest-json", default="")
    ap.add_argument("--require-final-package", action="store_true")
    ap.add_argument("--timeout", type=int, default=3600)
    args = ap.parse_args(argv)

    root = Path(args.repo_root).resolve()
    out = Path(args.out_dir).resolve()
    out.mkdir(parents=True, exist_ok=True)
    if not root.is_dir():
        print(f"repo root not found: {root}", file=sys.stderr)
        return 2

    py = sys.executable
    tree_before = git_state(root)
    commands: list[dict] = []

    rg = run_cmd("release_gate", [
        py, str(root / "tools/ps4/release_gate/release_gate.py"),
        "--root", ".", "--evidence-dir", args.evidence_dir,
        "--json-out", str(out / "final_verdict.json"),
        "--tree-label", args.tree_label,
    ], root, out, args.timeout)
    commands.append(rg)

    tg = run_cmd("release_truth_gate", [
        py, str(root / "tools/ci/release_truth_gate.py"),
        "--root", ".", "--tree-label", args.tree_label, "--with-device-selftest",
        "--json", "--out", str(out / "truth_gate.json"), "--md", str(out / "truth_gate.md"),
    ], root, out, args.timeout)
    commands.append(tg)

    p30 = run_cmd("verify_p30_reference", [
        py, str(root / "tools/ps4/release_gate/verify_p30_release.py"),
        "--reference-dir", "analysis/bundle_v2",
        "--json-out", str(out / "p30_reference_verify.json"),
    ], root, out, args.timeout)
    commands.append(p30)

    ph = run_cmd("check_wave5_no_placeholders", [
        py, str(root / "tools/ci/check_wave5_no_placeholders.py"),
        "--root", ".", "--strict", "--json-out", str(out / "wave5_no_placeholders.json"),
    ], root, out, args.timeout)
    commands.append(ph)

    doc_tool = root / "tools/ps4/release_gate/doc_claim_audit_agent8.py"
    if doc_tool.is_file():
        doc = run_cmd("doc_claim_audit_agent8", [
            py, str(doc_tool), "--repo-root", ".", "--out", str(out / "doc_audit_agent8.json"), "--strict",
        ], root, out, args.timeout)
        commands.append(doc)

    build = None
    if args.run_host_build:
        build_dir = args.build_dir or str(out.parent / f"build-{root.name}")
        pwsh = shutil.which("pwsh") or "pwsh"
        build = run_cmd("host_build_ctest", [
            pwsh, "-NoProfile", "-File", "scripts/build_host.ps1",
            "-Clean", "-Config", "Release", "-CxxStandard", "20", "-Generator", "Ninja",
            "-BuildDir", build_dir,
        ], root, out, args.timeout)
        commands.append(build)

    final_checks = final_package_checks(args, root)
    tree_after = git_state(root)

    gate_rcs = {"release_gate": rg["exit_code"], "release_truth_gate": tg["exit_code"],
                "verify_p30_reference": p30["exit_code"],
                "check_wave5_no_placeholders": ph["exit_code"]}
    if build is not None:
        gate_rcs["host_build_ctest"] = build["exit_code"]
    # doc audit is recorded but not the release-gate authority
    final_ok = final_checks["ok"]
    gates_all_zero = all(v == 0 for v in gate_rcs.values())
    if rg["exit_code"] == 0 and gates_all_zero and final_ok and not tree_before["dirty"] and not tree_after["dirty"]:
        status, exit_code = "RELEASE_READY", 0
    elif rg["exit_code"] == 3 and gates_all_zero and final_ok and not tree_after["dirty"]:
        status, exit_code = "PENDING_CONSOLE", 3
    elif any(v not in (0,) for k, v in gate_rcs.items() if k != "release_gate") and rg["exit_code"] == 0:
        status, exit_code = "BLOCKED", 2
    elif rg["exit_code"] == 2 or (args.require_final_package and not final_ok):
        status, exit_code = "BLOCKED", 2
    elif rg["exit_code"] == 3:
        status, exit_code = "PENDING_CONSOLE", 3
    else:
        status, exit_code = "BLOCKED", 2

    def sha_out(name: str):
        p = out / name
        return {"file": name, "bytes": p.stat().st_size, "sha256": sha256_file(p)} if p.is_file() else None

    summary = {
        "schema": "dgps4.p95.final-gate-rerun.agent60/1",
        "generated_utc": utcnow(),
        "tool": "tools/ps4/p95/agent60/rerun_final_gate.py",
        "repo_root": str(root),
        "evidence_dir": args.evidence_dir,
        "tree_label": args.tree_label,
        "tree_before": tree_before,
        "tree_after": tree_after,
        "commands": commands,
        "gate_exit_codes": gate_rcs,
        "doc_claim_audit_exit_code": next((c["exit_code"] for c in commands if c["name"] == "doc_claim_audit_agent8"), None),
        "outputs": {n: sha_out(n) for n in (
            "final_verdict.json", "truth_gate.json", "truth_gate.md", "p30_reference_verify.json",
            "wave5_no_placeholders.json", "doc_audit_agent8.json")},
        "final_package_checks": final_checks,
        "require_final_package": args.require_final_package,
        "verdict": {"status": status, "exit_code": exit_code,
                    "release_ready": status == "RELEASE_READY",
                    "truthful_note": "exit 0 only when all gates pass AND supplied final-package pins verify; console PASS must come from real device run evidence"},
    }
    (out / "rerun_summary.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8", newline="\n")
    print(f"RERUN status={status} exit={exit_code} head={tree_before['head'][:8]} dirty={tree_before['dirty']}/{tree_after['dirty']}")
    for k, v in gate_rcs.items():
        print(f"  {k}: exit {v}")
    print(f"  doc_claim_audit: exit {summary['doc_claim_audit_exit_code']}")
    print(f"  final_package_checks: provided={final_checks['provided']} ok={final_checks['ok']}")
    for c in final_checks["checks"]:
        if not c["ok"]:
            print(f"    FAIL {c['id']}: {json.dumps(c['detail'])[:220]}")
    print(f"  summary: {out / 'rerun_summary.json'}")
    return exit_code


if __name__ == "__main__":
    sys.exit(main())
