#!/usr/bin/env python3
"""tam13 fresh full-tree Roslyn compile verification with per-file conservation.

Builds two 388-source trees under --work:
  before = raw388 + --fixture-dir (parse-only fixtures) + --baseline overrides
           (tam02 clean, tam09, tam10, tam11, tam12 candidate) in order,
           reproducing the wave-2 calibrated baseline (13389 errors / 122 files /
           24393 markers / 249 zero-error+zero-marker).
  after  = before + tam13 override root (taming/overrides/Assets/Scripts/Assembly-CSharp).

Compiles both with Roslyn (compile_real.py) against Unity refs2 + real Unsafe.dll,
then computes per-file error/marker/hard-marker deltas. Reports targets, non-target
improvements, regressions, and exact delta conservation.
"""
import argparse
import gzip
import hashlib
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

MARKERS = ("//IL_", "NoteDecompilerIssue", "Method not found @")
HARD_MARKERS = ("/*Error", "Error near IL_", "Stack underflow", "void x =")


def sha256_file(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def resolve_cs_root(root_s):
    root = Path(root_s).resolve()
    cand = root / "Assets" / "Scripts" / "Assembly-CSharp"
    if cand.is_dir():
        return cand
    # extracted override branches keep a taming/... prefix above Assets/Scripts/Assembly-CSharp
    for sub in sorted(root.rglob("Assembly-CSharp")):
        if sub.is_dir() and sub.parent.name == "Scripts" and sub.parent.parent.name == "Assets":
            return sub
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


def normalize_error_keys(js, src):
    """csc emits paths relative to the harness cwd; normalize them to tree-relative posix."""
    name = Path(src).name
    fixed = {}
    for k, v in js.get("per_file_errors", {}).items():
        kk = k.replace("\\", "/")
        if kk.startswith(name + "/"):
            kk = kk[len(name) + 1:]
        elif "/" + name + "/" in kk:
            kk = kk.split("/" + name + "/", 1)[1]
        fixed[kk] = v
    js["per_file_errors"] = fixed
    return js


def add_hard_markers(js, src):
    """compile_real.py does not count hard markers; scan the same tree here."""
    per_file = {}
    total = 0
    for p in sorted(Path(src).rglob("*.cs")):
        txt = p.read_text(encoding="utf-8", errors="replace")
        c = sum(txt.count(m) for m in HARD_MARKERS)
        if c:
            rel = p.relative_to(src).as_posix()
            per_file[rel] = c
            total += c
    js["per_file_hard_markers"] = per_file
    js["hard_markers_total"] = total
    js["hard_marker_files"] = sorted(per_file)
    return js


def main():
    here = Path(__file__).resolve().parent
    ap = argparse.ArgumentParser()
    ap.add_argument("--raw388", required=True)
    ap.add_argument("--fixture-dir", default=None)
    ap.add_argument("--baseline", action="append", default=[], metavar="NAME=ROOT")
    ap.add_argument("--tam13-overrides", required=True)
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
    print("baseline tree: 388 sources, fixture=%d, baseline overrides=%d (%s)" % (
        nfix, len(baseline_applied), ", ".join(
            "%s=%d" % (n, sum(1 for v in baseline_applied.values() if v == n))
            for n in sorted(set(baseline_applied.values())))))

    shutil.copytree(before_src, after_src)
    applied = {}
    for rel in apply_cs_tree(resolve_cs_root(args.tam13_overrides), after_src):
        applied[rel] = "tam13"
    print("after tree: tam13 overrides=%d" % len(applied))

    b = compile_tree(args.compile_script, before_src, work / "before.log", out_dir / "compile_before.json",
                     args.refs, args.real_unsafe)
    a = compile_tree(args.compile_script, after_src, work / "after.log", out_dir / "compile_after.json",
                     args.refs, args.real_unsafe)
    for side in ("before", "after"):
        with open(work / (side + ".log"), "rb") as fi, \
                gzip.GzipFile(filename=str(out_dir / ("compile_" + side + ".log.gz")),
                              mode="wb", compresslevel=9, mtime=0) as fo:
            shutil.copyfileobj(fi, fo)
    b = normalize_error_keys(b, before_src)
    a = normalize_error_keys(a, after_src)
    b = add_hard_markers(b, before_src)
    a = add_hard_markers(a, after_src)
    # rewrite the evidence JSONs with normalized keys so peers get identical paths
    (out_dir / "compile_before.json").write_text(json.dumps(b, indent=1), encoding="utf-8")
    (out_dir / "compile_after.json").write_text(json.dumps(a, indent=1), encoding="utf-8")

    def metrics(j):
        return {
            "rc": j["rc"], "sources": j["sources"], "refs": j["refs"],
            "errors": j["errors"], "files_with_errors": j["files_with_errors"],
            "files_zero_error": j["files_zero_error"],
            "files_zero_error_zero_markers": j["files_zero_error_zero_markers"],
            "markers_total": sum(j["per_file_markers"].values()),
            "hard_markers_total": j["hard_markers_total"],
            "hard_marker_files": j["hard_marker_files"],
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

    clean_targets = sorted(k for k, t in targets.items()
                           if t["after_errors"] == 0 and t["after_markers"] == 0 and t["after_hard"] == 0)
    targets_with_remaining = {
        k: t for k, t in targets.items()
        if not (t["after_errors"] == 0 and t["after_markers"] == 0 and t["after_hard"] == 0)
    }

    verification = {
        "schema": "tam13-roslyn-verification/1",
        "harness": {
            "compile_script": str(args.compile_script),
            "refs": args.refs, "refs_count": b["refs"],
            "real_unsafe": args.real_unsafe,
            "real_unsafe_sha256": sha256_file(args.real_unsafe) if os.path.isfile(args.real_unsafe) else None,
            "fixture_files": nfix,
            "baseline_override_counts": {name: sum(1 for v in baseline_applied.values() if v == name)
                                         for name in sorted(set(baseline_applied.values()))},
            "baseline_tree": "raw388 + parse fixtures + --baseline overrides (both trees), 388 sources",
            "after_tree": "baseline + tam13 overrides",
        },
        "before": mb,
        "after": ma,
        "delta": {
            "errors": total_err_delta,
            "files_with_errors": ma["files_with_errors"] - mb["files_with_errors"],
            "files_zero_error": ma["files_zero_error"] - mb["files_zero_error"],
            "files_zero_error_zero_markers": ma["files_zero_error_zero_markers"] - mb["files_zero_error_zero_markers"],
            "markers": total_mk_delta,
            "hard_markers": total_hard_delta,
        },
        "applied_overrides": len(applied),
        "applied_list": sorted(applied),
        "targets": targets,
        "targets_clean_zero_err_zero_markers_zero_hard": len(clean_targets),
        "targets_clean_list": clean_targets,
        "targets_with_remaining": targets_with_remaining,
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
    print("CLEAN targets:", len(clean_targets), "/", len(targets),
          "| remaining:", sorted(targets_with_remaining))
    for rel, t in sorted(targets.items()):
        if t["delta_errors"] > 0 or t["delta_markers"] > 0 or t["delta_hard"] > 0:
            print("  REGRESSION:", rel, t)


if __name__ == "__main__":
    main()
