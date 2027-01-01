#!/usr/bin/env python3
"""Fresh full-tree Roslyn compile verification with per-file conservation checks.

Builds two identical 388-source trees:
  before = raw388 + tam02 delivered clean overrides + tam02 wip_partial compile fixture
           (the tam02 pass5 integrated baseline used by tam09/tam10/tam11: 13,968 errors at
           167 refs / 13,934 at the tam12 271-ref set)
  after  = before + wave-2 clean overrides (tam09, tam10, tam11, later wins) + optional
           tam12 marker-file overrides.

Compiles both with tools/compile_real.py, writes JSON summary + logs to --out-dir and
checks per-file conservation and zero regressions. Nothing from wip_partial is ever
placed in the MDRG candidate; it is only a compile fixture to avoid the pristine raw
FertilityCycle.cs syntax error suppressing all method-body diagnostics.
"""
import argparse
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

MARKERS = ("//IL_", "NoteDecompilerIssue", "Method not found @")


def sha256_file(p):
    import hashlib
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def apply_cs_tree(src_root, dst_root):
    """Copy every .cs under src_root (an Assembly-CSharp override root) into dst_root,
    only overwriting existing files (keeps the 388-source set fixed)."""
    src_root = Path(src_root)
    dst_root = Path(dst_root)
    applied = []
    if not src_root.is_dir():
        return applied
    for p in sorted(src_root.rglob("*.cs")):
        rel = p.relative_to(src_root).as_posix()
        dst = dst_root / rel
        if not dst.exists():
            print("WARN skip extra file not in baseline tree:", rel)
            continue
        shutil.copyfile(p, dst)
        applied.append(rel)
    return applied


def compile_tree(script, src, log, js, refs, real_unsafe):
    cmd = [sys.executable, str(script), "--src", str(src), "--log", str(log),
           "--json", str(js), "--refs", refs, "--real-unsafe", real_unsafe]
    r = subprocess.run(cmd, capture_output=True, text=True)
    print(r.stdout.strip())
    if r.returncode not in (0, 1) or not js.exists():
        raise SystemExit("compile harness failed: rc=%s\n%s\n%s" % (r.returncode, r.stdout, r.stderr))
    return json.loads(js.read_text(encoding="utf-8"))


def main():
    here = Path(__file__).resolve().parent
    ap = argparse.ArgumentParser()
    ap.add_argument("--raw388", required=True)
    ap.add_argument("--tam02-overrides", required=True, help="Assembly-CSharp clean override dir (tam02)")
    ap.add_argument("--tam02-wip", required=True, help="Assembly-CSharp wip_partial dir (compile fixture only)")
    ap.add_argument("--wave2", action="append", default=[], metavar="NAME=ROOT",
                    help="ASSEMBLY-CSHARP override dir (or override root with Assets/...) ; later wins")
    ap.add_argument("--marker-dir", default=None, help="optional Assembly-CSharp marker-fix override dir")
    ap.add_argument("--work", required=True)
    ap.add_argument("--out-dir", required=True)
    ap.add_argument("--refs", default=r"C:\taming\unityrefs\refs2")
    ap.add_argument("--real-unsafe", default=r"C:\taming\System.Runtime.CompilerServices.Unsafe.dll")
    ap.add_argument("--compile-script", default=str(here / "compile_real.py"))
    args = ap.parse_args()

    raw = Path(args.raw388).resolve()
    work = Path(args.work).resolve()
    out_dir = Path(args.out_dir).resolve()
    out_dir.mkdir(parents=True, exist_ok=True)
    if work.exists():
        shutil.rmtree(work)
    before_src = work / "before_src"
    after_src = work / "after_src"
    shutil.copytree(raw, before_src)
    shutil.copytree(raw, after_src)

    def resolve_cs_root(root_s):
        root = Path(root_s).resolve()
        if (root / "Assets" / "Scripts" / "Assembly-CSharp").is_dir():
            return root / "Assets" / "Scripts" / "Assembly-CSharp"
        return root

    n2 = apply_cs_tree(resolve_cs_root(args.tam02_overrides), before_src)
    nw = apply_cs_tree(resolve_cs_root(args.tam02_wip), before_src)
    shutil.rmtree(after_src)
    shutil.copytree(before_src, after_src)
    print("baseline tree: 388 sources, tam02 overrides=%d, wip fixture=%d" % (len(n2), len(nw)))

    applied = {}
    for item in args.wave2:
        if "=" not in item:
            raise SystemExit("--wave2 must be NAME=ROOT")
        name, root_s = item.split("=", 1)
        for rel in apply_cs_tree(resolve_cs_root(root_s), after_src):
            applied[rel] = name
    if args.marker_dir:
        for rel in apply_cs_tree(resolve_cs_root(args.marker_dir), after_src):
            applied[rel] = "tam12-markers"
    print("after tree: wave2+marker overrides=%d" % len(applied))

    b = compile_tree(args.compile_script, before_src, work / "before.log", out_dir / "compile_before.json",
                     args.refs, args.real_unsafe)
    a = compile_tree(args.compile_script, after_src, work / "after.log", out_dir / "compile_after.json",
                     args.refs, args.real_unsafe)
    shutil.copyfile(work / "before.log", out_dir / "compile_before.log")
    shutil.copyfile(work / "after.log", out_dir / "compile_after.log")

    def metrics(j):
        total_markers = sum(j["per_file_markers"].values())
        return {
            "rc": j["rc"], "sources": j["sources"], "refs": j["refs"],
            "errors": j["errors"], "files_with_errors": j["files_with_errors"],
            "files_zero_error": j["files_zero_error"],
            "files_zero_error_zero_markers": j["files_zero_error_zero_markers"],
            "markers_total": total_markers,
            "per_code_top": dict(list(j["per_code"].items())[:12]),
        }

    mb, ma = metrics(b), metrics(a)
    all_keys = sorted(set(b["per_file_errors"]) | set(a["per_file_errors"]) |
                      set(b["per_file_markers"]) | set(a["per_file_markers"]))
    targets = {}
    regressions = []
    marker_regressions = []
    for rel in all_keys:
        be = b["per_file_errors"].get(rel, 0)
        ae = a["per_file_errors"].get(rel, 0)
        bm = b["per_file_markers"].get(rel, 0)
        am = a["per_file_markers"].get(rel, 0)
        if rel in applied:
            targets[rel] = {
                "source": applied[rel], "before_errors": be, "after_errors": ae,
                "before_markers": bm, "after_markers": am,
                "delta_errors": ae - be, "delta_markers": am - bm,
            }
        else:
            if ae != be:
                regressions.append({"path": rel, "before_errors": be, "after_errors": ae,
                                    "delta": ae - be})
            if am != bm:
                marker_regressions.append({"path": rel, "before_markers": bm, "after_markers": am,
                                           "delta": am - bm})

    sum_target_err_delta = sum(t["delta_errors"] for t in targets.values())
    sum_target_mk_delta = sum(t["delta_markers"] for t in targets.values())
    total_err_delta = ma["errors"] - mb["errors"]
    total_mk_delta = ma["markers_total"] - mb["markers_total"]
    targets_clean = all(t["after_errors"] == 0 and t["after_markers"] == 0 for t in targets.values())
    conservation = {
        "total_error_delta": total_err_delta,
        "sum_target_error_delta": sum_target_err_delta,
        "error_delta_conserved": total_err_delta == sum_target_err_delta and not regressions,
        "total_marker_delta": total_mk_delta,
        "sum_target_marker_delta": sum_target_mk_delta,
        "marker_delta_conserved": total_mk_delta == sum_target_mk_delta and not marker_regressions,
        "error_identical_before": total_err_delta == sum_target_err_delta,
        "marker_identical_before": total_mk_delta == sum_target_mk_delta,
        "zero_regressions": not regressions,
        "zero_marker_regressions": not marker_regressions,
    }
    verification = {
        "schema": "tam12-roslyn-verification/1",
        "harness": {
            "compile_script": str(args.compile_script),
            "refs": args.refs, "refs_count": b["refs"],
            "real_unsafe": args.real_unsafe,
            "real_unsafe_sha256": sha256_file(args.real_unsafe) if os.path.isfile(args.real_unsafe) else None,
            "baseline_tree": "raw388 + tam02 delivered clean overrides + tam02 wip_partial compile fixture (tam02 pass5 integrated baseline, 388 sources)",
            "after_tree": "baseline + tam09/tam10/tam11 clean overrides (latest clean wins) + optional tam12 marker overrides",
        },
        "before": mb,
        "after": ma,
        "delta": {
            "errors": total_err_delta,
            "files_with_errors": ma["files_with_errors"] - mb["files_with_errors"],
            "files_zero_error": ma["files_zero_error"] - mb["files_zero_error"],
            "files_zero_error_zero_markers": ma["files_zero_error_zero_markers"] - mb["files_zero_error_zero_markers"],
            "markers": total_mk_delta,
        },
        "applied_overrides": len(applied),
        "targets": targets,
        "targets_all_zero_err_zero_markers": targets_clean,
        "error_regressions": regressions,
        "marker_regressions": marker_regressions,
        "conservation": conservation,
    }
    (out_dir / "verification.json").write_text(json.dumps(verification, indent=1), encoding="utf-8")
    print("BEFORE:", json.dumps(mb))
    print("AFTER: ", json.dumps(ma))
    print("DELTA: ", json.dumps(verification["delta"]))
    print("CONSERVATION:", json.dumps(conservation))
    print("TARGETS 0/0:", targets_clean, "count", len(targets))
    for rel, t in sorted(targets.items()):
        if t["after_errors"] or t["after_markers"]:
            print("  NOT CLEAN:", rel, t)


if __name__ == "__main__":
    main()
