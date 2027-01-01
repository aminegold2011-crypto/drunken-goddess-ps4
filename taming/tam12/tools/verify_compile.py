#!/usr/bin/env python3
"""Fresh full-tree Roslyn compile verification with per-file conservation checks.

Builds two 388-source trees under --work:
  before = raw388 + optional --fixture-dir + optional --baseline overrides (applied to BOTH trees)
  after  = before + --wave2 overrides (later source wins) + optional --marker-dir

Two useful configurations:
  * clean merged tree: --fixture-dir C:\\taming\\parse_fixtures (only the 4 parse-only syntax
    fixes borrowed from tam02 wip_partial), --baseline tam02=<clean overrides>,
    --wave2 tam09=... tam10=... tam11=... --marker-dir <tam12 markers>
    -> before is raw388 + 4 parse fixtures + tam02 clean overrides (228 files);
       after is the merged tree (24 wave2 + 4 tam12 marker files on top).
  * legacy tam09/10/11 fixture: --fixture-dir <tam02 wip_partial Assembly-CSharp>
    (110 partial files, never promoted to the candidate) with --wave2 tam09/10/11
    -> reproduces the tam09/tam10/tam11 validation baseline.

For every file: Roslyn errors, decompiler markers (//IL_, NoteDecompilerIssue,
Method not found @), hard markers (same 4 patterns validate_taming_project.py rejects:
/*Error, Error near IL_, Stack underflow, void x =). Checks per-file conservation,
zero error/marker/hard regressions, and classifies applied targets:
  wave2 clean targets (24)  -> reported individually (0/0 or cascade CS0122 errors)
  marker-fix targets (4)    -> hard markers removed, no regression; raw decompiler
                               markers/errors may remain (targeted fixes, not full files)
"""
import argparse
import hashlib
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

MARKERS = ("//IL_", "NoteDecompilerIssue", "Method not found @")


def sha256_file(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def resolve_cs_root(root_s):
    root = Path(root_s).resolve()
    if (root / "Assets" / "Scripts" / "Assembly-CSharp").is_dir():
        return root / "Assets" / "Scripts" / "Assembly-CSharp"
    return root


def apply_cs_tree(src_root, dst_root):
    """Copy every .cs under src_root into dst_root, only overwriting existing files
    (keeps the 388-source set fixed). Returns sorted list of relative paths applied."""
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
    ap.add_argument("--fixture-dir", default=None,
                    help="optional Assembly-CSharp override root applied to BOTH trees (parse fixtures or legacy wip fixture)")
    ap.add_argument("--fixture-label", default="none")
    ap.add_argument("--baseline", action="append", default=[], metavar="NAME=ROOT",
                    help="override applied to BOTH trees after --fixture-dir (e.g. tam02 clean overrides)")
    ap.add_argument("--wave2", action="append", default=[], metavar="NAME=ROOT",
                    help="override root applied only to the after tree (later wins)")
    ap.add_argument("--marker-dir", default=None, help="optional Assembly-CSharp marker-fix override root")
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

    nfix = 0
    if args.fixture_dir:
        nfix = len(apply_cs_tree(resolve_cs_root(args.fixture_dir), before_src))
    baseline_applied = {}
    for item in args.baseline:
        if "=" not in item:
            raise SystemExit("--baseline must be NAME=ROOT")
        name, root_s = item.split("=", 1)
        for rel in apply_cs_tree(resolve_cs_root(root_s), before_src):
            baseline_applied[rel] = name
    shutil.copytree(before_src, after_src)
    print("baseline tree: 388 sources, fixture=%s (%d files), baseline overrides=%d" % (
        args.fixture_label, nfix, len(baseline_applied)))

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
    print("after tree: overrides=%d" % len(applied))

    b = compile_tree(args.compile_script, before_src, work / "before.log", out_dir / "compile_before.json",
                     args.refs, args.real_unsafe)
    a = compile_tree(args.compile_script, after_src, work / "after.log", out_dir / "compile_after.json",
                     args.refs, args.real_unsafe)
    shutil.copyfile(work / "before.log", out_dir / "compile_before.log")
    shutil.copyfile(work / "after.log", out_dir / "compile_after.log")

    def metrics(j):
        return {
            "rc": j["rc"], "sources": j["sources"], "refs": j["refs"],
            "errors": j["errors"], "files_with_errors": j["files_with_errors"],
            "files_zero_error": j["files_zero_error"],
            "files_zero_error_zero_markers": j["files_zero_error_zero_markers"],
            "files_zero_error_zero_markers_zero_hard": j["files_zero_error_zero_markers_zero_hard"],
            "markers_total": sum(j["per_file_markers"].values()),
            "hard_markers_total": j.get("hard_markers_total", sum(j.get("per_file_hard_markers", {}).values())),
            "hard_marker_files": j.get("hard_marker_files", []),
            "per_code_top": dict(list(j["per_code"].items())[:12]),
        }

    def hard(j, rel):
        return j.get("per_file_hard_markers", {}).get(rel, 0)

    mb, ma = metrics(b), metrics(a)
    all_keys = sorted(set(b["per_file_errors"]) | set(a["per_file_errors"]) |
                      set(b["per_file_markers"]) | set(a["per_file_markers"]) |
                      set(b.get("per_file_hard_markers", {})) | set(a.get("per_file_hard_markers", {})))
    targets = {}
    regressions = []
    marker_regressions = []
    hard_regressions = []
    non_target_changes = []
    non_target_marker_changes = []
    non_target_hard_changes = []
    for rel in all_keys:
        be = b["per_file_errors"].get(rel, 0)
        ae = a["per_file_errors"].get(rel, 0)
        bm = b["per_file_markers"].get(rel, 0)
        am = a["per_file_markers"].get(rel, 0)
        bh = hard(b, rel)
        ah = hard(a, rel)
        if rel in applied:
            targets[rel] = {
                "source": applied[rel], "before_errors": be, "after_errors": ae,
                "before_markers": bm, "after_markers": am,
                "before_hard": bh, "after_hard": ah,
                "delta_errors": ae - be, "delta_markers": am - bm, "delta_hard": ah - bh,
            }
        else:
            if ae > be:
                regressions.append({"path": rel, "before_errors": be, "after_errors": ae, "delta": ae - be})
            elif ae < be:
                non_target_changes.append({"path": rel, "before_errors": be, "after_errors": ae, "delta": ae - be})
            if am > bm:
                marker_regressions.append({"path": rel, "before_markers": bm, "after_markers": am, "delta": am - bm})
            elif am < bm:
                non_target_marker_changes.append({"path": rel, "before_markers": bm, "after_markers": am, "delta": am - bm})
            if ah > bh:
                hard_regressions.append({"path": rel, "before_hard": bh, "after_hard": ah, "delta": ah - bh})
            elif ah < bh:
                non_target_hard_changes.append({"path": rel, "before_hard": bh, "after_hard": ah, "delta": ah - bh})

    def sum_delta(key):
        return sum(t[key] for t in targets.values())

    total_err_delta = ma["errors"] - mb["errors"]
    total_mk_delta = ma["markers_total"] - mb["markers_total"]
    total_hard_delta = ma["hard_markers_total"] - mb["hard_markers_total"]
    sum_nt_err = sum(c["delta"] for c in non_target_changes)
    sum_nt_mk = sum(c["delta"] for c in non_target_marker_changes)
    sum_nt_hard = sum(c["delta"] for c in non_target_hard_changes)
    sum_t_err, sum_t_mk, sum_t_hard = sum_delta("delta_errors"), sum_delta("delta_markers"), sum_delta("delta_hard")
    conservation = {
        "total_error_delta": total_err_delta,
        "sum_target_error_delta": sum_t_err,
        "sum_non_target_error_delta": sum_nt_err,
        "error_delta_conserved": total_err_delta == sum_t_err + sum_nt_err,
        "total_marker_delta": total_mk_delta,
        "sum_target_marker_delta": sum_t_mk,
        "sum_non_target_marker_delta": sum_nt_mk,
        "marker_delta_conserved": total_mk_delta == sum_t_mk + sum_nt_mk,
        "total_hard_marker_delta": total_hard_delta,
        "sum_target_hard_marker_delta": sum_t_hard,
        "sum_non_target_hard_marker_delta": sum_nt_hard,
        "hard_marker_delta_conserved": total_hard_delta == sum_t_hard + sum_nt_hard,
        "zero_regressions": not regressions,
        "zero_marker_regressions": not marker_regressions,
        "zero_hard_marker_regressions": not hard_regressions,
    }
    conservation["all_deltas_conserved_with_0_regressions"] = bool(
        conservation["error_delta_conserved"] and conservation["marker_delta_conserved"]
        and conservation["hard_marker_delta_conserved"]
        and conservation["zero_regressions"] and conservation["zero_marker_regressions"]
        and conservation["zero_hard_marker_regressions"])

    wave2_targets = {k: t for k, t in targets.items() if t["source"] != "tam12-markers"}
    marker_targets = {k: t for k, t in targets.items() if t["source"] == "tam12-markers"}
    clean_wave2 = sorted(k for k, t in wave2_targets.items()
                         if t["after_errors"] == 0 and t["after_markers"] == 0 and t["after_hard"] == 0)
    marker_clean_but_cascade_errors = {
        k: {"after_errors": t["after_errors"], "after_markers": t["after_markers"], "after_hard": t["after_hard"],
            "delta_errors": t["delta_errors"], "delta_markers": t["delta_markers"]}
        for k, t in wave2_targets.items()
        if t["after_errors"] > 0 and t["after_markers"] == 0 and t["after_hard"] == 0
    }
    marker_fix_ok = all(
        t["after_hard"] == 0 and t["delta_hard"] < 0
        and t["delta_errors"] <= 0 and t["delta_markers"] <= 0
        for t in marker_targets.values())

    verification = {
        "schema": "tam12-roslyn-verification/3",
        "harness": {
            "compile_script": str(args.compile_script),
            "refs": args.refs, "refs_count": b["refs"],
            "real_unsafe": args.real_unsafe,
            "real_unsafe_sha256": sha256_file(args.real_unsafe) if os.path.isfile(args.real_unsafe) else None,
            "fixture_label": args.fixture_label,
            "fixture_files": nfix,
            "baseline_override_counts": {name: sum(1 for v in baseline_applied.values() if v == name)
                                         for name in sorted(set(baseline_applied.values()))},
            "baseline_tree": "raw388 + fixture (if any) + --baseline overrides (both trees), 388 sources",
            "after_tree": "baseline + wave2 overrides (later wins) + optional tam12 marker overrides",
        },
        "before": mb,
        "after": ma,
        "delta": {
            "errors": total_err_delta,
            "files_with_errors": ma["files_with_errors"] - mb["files_with_errors"],
            "files_zero_error": ma["files_zero_error"] - mb["files_zero_error"],
            "files_zero_error_zero_markers": ma["files_zero_error_zero_markers"] - mb["files_zero_error_zero_markers"],
            "files_zero_error_zero_markers_zero_hard": ma["files_zero_error_zero_markers_zero_hard"] - mb["files_zero_error_zero_markers_zero_hard"],
            "markers": total_mk_delta,
            "hard_markers": total_hard_delta,
        },
        "applied_overrides": len(applied),
        "applied_by_source": {name: sum(1 for v in applied.values() if v == name) for name in sorted(set(applied.values()))},
        "wave2_overrides": len(wave2_targets),
        "wave2_targets_clean_zero_err_zero_markers_zero_hard": len(clean_wave2),
        "wave2_targets_clean_zero_err_list": clean_wave2,
        "wave2_targets_marker_clean_with_cascade_errors": marker_clean_but_cascade_errors,
        "marker_fix_targets": len(marker_targets),
        "marker_fix_targets_hard_cleared_no_regression": marker_fix_ok,
        "targets": targets,
        "error_regressions": regressions,
        "marker_regressions": marker_regressions,
        "hard_marker_regressions": hard_regressions,
        "non_target_error_improvements": non_target_changes,
        "non_target_marker_improvements": non_target_marker_changes,
        "non_target_hard_marker_improvements": non_target_hard_changes,
        "conservation": conservation,
    }
    (out_dir / "verification.json").write_text(json.dumps(verification, indent=1), encoding="utf-8")
    print("BEFORE:", json.dumps(mb))
    print("AFTER: ", json.dumps(ma))
    print("DELTA: ", json.dumps(verification["delta"]))
    print("CONSERVATION:", json.dumps(conservation))
    print("WAVE2 clean 0/0/0:", len(clean_wave2), "/", len(wave2_targets),
          "| cascade-errors:", sorted(marker_clean_but_cascade_errors))
    print("MARKER-FIX targets ok:", marker_fix_ok, "hard", mb["hard_markers_total"], "->", ma["hard_markers_total"])
    for rel, t in sorted(targets.items()):
        if t["delta_errors"] > 0 or t["delta_markers"] > 0 or t["delta_hard"] > 0:
            print("  REGRESSION:", rel, t)
    for rel, t in sorted(marker_targets.items()):
        print("  MARKER:", rel, "hard", t["before_hard"], "->", t["after_hard"],
              "markers", t["before_markers"], "->", t["after_markers"],
              "errors", t["before_errors"], "->", t["after_errors"])


if __name__ == "__main__":
    main()
