#!/usr/bin/env python3
"""Independent wave-3 Roslyn verification on the tam13 calibrated baseline.

Reuses tam13 compile_real.py + marker definitions; generalized from
verify_compile.py: baseline is the already-merged baseline_wave3 tree (388 .cs
= raw388 + parse fixtures + tam02/09/10/11/12/tam13), then applies one or more
override roots (taming-overrides layout) and computes per-file deltas/hashes.

Additional independent checks:
- hard markers per file
- forbidden/placeholder token scan in every override file
- HYPOTHESIS label count in every override file
- sha256 of every applied override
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
FORBIDDEN = (
    "NotImplementedException",
    "NotSupportedException",
    "throw new System.Exception",
    "throw new Exception(",
    "TODO",
    "FIXME",
    "PLACEHOLDER",
    "PLACEHOLDER_",
    "not implemented",
    "NotImplemented",
)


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
    for sub in sorted(root.rglob("Assembly-CSharp")):
        if sub.is_dir() and sub.parent.name == "Scripts" and sub.parent.parent.name == "Assets":
            return sub
    return root


def apply_cs_tree(src_root, dst_root):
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


def strip_prefix(k, src_name):
    kk = k.replace("\\", "/")
    if kk.startswith(src_name + "/"):
        kk = kk[len(src_name) + 1:]
    elif "/" + src_name + "/" in kk:
        kk = kk.split("/" + src_name + "/", 1)[1]
    return kk


def normalize(js, src):
    src_name = Path(src).name
    js["per_file_errors"] = {strip_prefix(k, src_name): v for k, v in js.get("per_file_errors", {}).items()}
    js["per_file_markers"] = {strip_prefix(k, src_name): v for k, v in js.get("per_file_markers", {}).items()}
    # fix derived zero-error-zero-marker count: true intersection
    files = sorted(js["per_file_markers"].keys())
    js["files_zero_error_zero_markers"] = sum(
        1 for k in files if js["per_file_errors"].get(k, 0) == 0 and js["per_file_markers"].get(k, 0) == 0)
    js["files_zero_error"] = sum(1 for k in files if js["per_file_errors"].get(k, 0) == 0)
    js["files_with_errors"] = sum(1 for k in files if js["per_file_errors"].get(k, 0) > 0)
    # hard markers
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


def metrics(j):
    return {
        "rc": j["rc"], "sources": j["sources"], "refs": j["refs"],
        "errors": j["errors"], "files_with_errors": j["files_with_errors"],
        "files_zero_error": j["files_zero_error"],
        "files_zero_error_zero_markers": j["files_zero_error_zero_markers"],
        "markers_total": sum(j["per_file_markers"].values()),
        "hard_markers_total": j["hard_markers_total"],
        "hard_marker_files": j["hard_marker_files"],
        "per_code_top": dict(list(j["per_code"].items())[:15]),
    }


def scan_override(p):
    txt = p.read_text(encoding="utf-8", errors="replace")
    res = {"sha256": sha256_file(p), "bytes": p.stat().st_size, "lines": txt.count("\n") + 1,
           "hypothesis_lines": sum(1 for l in txt.splitlines() if "HYPOTHESIS" in l)}
    for tok in FORBIDDEN:
        c = txt.count(tok)
        if c:
            res.setdefault("forbidden_tokens", {})[tok] = c
    return res


def main():
    here = Path(__file__).resolve().parent
    ap = argparse.ArgumentParser()
    ap.add_argument("--baseline-dir", required=True)
    ap.add_argument("--override", action="append", default=[], metavar="NAME=ROOT")
    ap.add_argument("--work", required=True)
    ap.add_argument("--out-dir", required=True)
    ap.add_argument("--refs", default=r"C:\taming\unityrefs\refs2")
    ap.add_argument("--real-unsafe", default=r"C:\taming\System.Runtime.CompilerServices.Unsafe.dll")
    ap.add_argument("--compile-script", default=r"C:\taming\tools\compile_real.py")
    ap.add_argument("--skip-before", action="store_true")
    args = ap.parse_args()

    base = Path(args.baseline_dir).resolve()
    work = Path(args.work).resolve()
    out_dir = Path(args.out_dir).resolve()
    out_dir.mkdir(parents=True, exist_ok=True)
    if work.exists():
        shutil.rmtree(work)
    before_src = work / "before_src"
    after_src = work / "after_src"
    shutil.copytree(base, before_src)
    shutil.copytree(base, after_src)

    applied = {}
    for item in args.override:
        if "=" not in item:
            raise SystemExit("--override must be NAME=ROOT")
        name, root_s = item.split("=", 1)
        for rel in apply_cs_tree(resolve_cs_root(root_s), after_src):
            applied[rel] = name
    print("after tree overrides=%d (%s)" % (
        len(applied), ", ".join("%s=%d" % (n, sum(1 for v in applied.values() if v == n))
                                for n in sorted(set(applied.values())))))

    b = compile_tree(args.compile_script, before_src, work / "before.log",
                     out_dir / "compile_before.json", args.refs, args.real_unsafe)
    a = compile_tree(args.compile_script, after_src, work / "after.log",
                     out_dir / "compile_after.json", args.refs, args.real_unsafe)
    for side in ("before", "after"):
        with open(work / (side + ".log"), "rb") as fi, \
                gzip.GzipFile(filename=str(out_dir / ("compile_" + side + ".log.gz")),
                              mode="wb", compresslevel=9, mtime=0) as fo:
            shutil.copyfileobj(fi, fo)
    b = normalize(b, before_src)
    a = normalize(a, after_src)
    (out_dir / "compile_before.json").write_text(json.dumps(b, indent=1), encoding="utf-8")
    (out_dir / "compile_after.json").write_text(json.dumps(a, indent=1), encoding="utf-8")

    mb, ma = metrics(b), metrics(a)
    all_keys = sorted(set(b["per_file_errors"]) | set(a["per_file_errors"]) |
                      set(b["per_file_markers"]) | set(a["per_file_markers"]) |
                      set(b.get("per_file_hard_markers", {})) | set(a.get("per_file_hard_markers", {})))
    targets = {}
    regressions, marker_regressions, hard_regressions = [], [], []
    nt_err, nt_mk, nt_hard = [], [], []
    for rel in all_keys:
        be = b["per_file_errors"].get(rel, 0)
        ae = a["per_file_errors"].get(rel, 0)
        bm = b["per_file_markers"].get(rel, 0)
        am = a["per_file_markers"].get(rel, 0)
        bh = b["per_file_hard_markers"].get(rel, 0)
        ah = a["per_file_hard_markers"].get(rel, 0)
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
                nt_err.append({"path": rel, "before_errors": be, "after_errors": ae, "delta": ae - be})
            if am > bm:
                marker_regressions.append({"path": rel, "before_markers": bm, "after_markers": am, "delta": am - bm})
            elif am < bm:
                nt_mk.append({"path": rel, "before_markers": bm, "after_markers": am, "delta": am - bm})
            if ah > bh:
                hard_regressions.append({"path": rel, "before_hard": bh, "after_hard": ah, "delta": ah - bh})
            elif ah < bh:
                nt_hard.append({"path": rel, "before_hard": bh, "after_hard": ah, "delta": ah - bh})

    def sumd(key):
        return sum(t[key] for t in targets.values())

    total_err = ma["errors"] - mb["errors"]
    total_mk = ma["markers_total"] - mb["markers_total"]
    total_hard = ma["hard_markers_total"] - mb["hard_markers_total"]
    s_te, s_tm, s_th = sumd("delta_errors"), sumd("delta_markers"), sumd("delta_hard")
    s_ne = sum(c["delta"] for c in nt_err)
    s_nm = sum(c["delta"] for c in nt_mk)
    s_nh = sum(c["delta"] for c in nt_hard)
    conservation = {
        "total_error_delta": total_err, "sum_target_error_delta": s_te,
        "sum_non_target_error_delta": s_ne, "error_delta_conserved": total_err == s_te + s_ne,
        "total_marker_delta": total_mk, "sum_target_marker_delta": s_tm,
        "sum_non_target_marker_delta": s_nm, "marker_delta_conserved": total_mk == s_tm + s_nm,
        "total_hard_marker_delta": total_hard, "sum_target_hard_marker_delta": s_th,
        "sum_non_target_hard_marker_delta": s_nh, "hard_marker_delta_conserved": total_hard == s_th + s_nh,
        "zero_regressions": not regressions, "zero_marker_regressions": not marker_regressions,
        "zero_hard_marker_regressions": not hard_regressions,
    }
    conservation["all_deltas_conserved_with_0_regressions"] = bool(
        conservation["error_delta_conserved"] and conservation["marker_delta_conserved"]
        and conservation["hard_marker_delta_conserved"] and conservation["zero_regressions"]
        and conservation["zero_marker_regressions"] and conservation["zero_hard_marker_regressions"])

    clean = sorted(k for k, t in targets.items()
                   if t["after_errors"] == 0 and t["after_markers"] == 0 and t["after_hard"] == 0)
    remaining = {k: t for k, t in targets.items() if k not in set(clean)}

    # override file scans
    scan = {}
    for item in args.override:
        name, root_s = item.split("=", 1)
        root = resolve_cs_root(root_s)
        if not root.is_dir():
            continue
        for p in sorted(root.rglob("*.cs")):
            rel = p.relative_to(root).as_posix()
            s = scan_override(p)
            s["owner"] = name
            s["in_baseline"] = rel in targets
            scan[rel] = s

    ver = {
        "schema": "tam24-roslyn-verification/1",
        "baseline_dir": str(base),
        "harness": {"refs_count": b["refs"], "real_unsafe_sha256": sha256_file(args.real_unsafe),
                    "compile_script": args.compile_script},
        "applied_override_sources": {n: sum(1 for v in applied.values() if v == n)
                                     for n in sorted(set(applied.values()))},
        "before": mb, "after": ma,
        "delta": {
            "errors": total_err,
            "files_with_errors": ma["files_with_errors"] - mb["files_with_errors"],
            "files_zero_error": ma["files_zero_error"] - mb["files_zero_error"],
            "files_zero_error_zero_markers": ma["files_zero_error_zero_markers"] - mb["files_zero_error_zero_markers"],
            "markers": total_mk, "hard_markers": total_hard,
        },
        "applied_overrides": len(applied),
        "applied_list": sorted(applied),
        "targets": targets,
        "targets_clean_count": len(clean),
        "targets_clean_list": clean,
        "targets_with_remaining": remaining,
        "error_regressions": regressions,
        "marker_regressions": marker_regressions,
        "hard_marker_regressions": hard_regressions,
        "non_target_error_improvements": nt_err,
        "non_target_marker_improvements": nt_mk,
        "non_target_hard_marker_improvements": nt_hard,
        "conservation": conservation,
        "override_file_scan": scan,
    }
    (out_dir / "verification.json").write_text(json.dumps(ver, indent=1), encoding="utf-8")
    print("BEFORE:", json.dumps(mb))
    print("AFTER: ", json.dumps(ma))
    print("DELTA: ", json.dumps(ver["delta"]))
    print("CONSERVATION:", json.dumps(conservation))
    print("CLEAN targets:", len(clean), "/", len(targets), "| remaining:", sorted(remaining))
    for rel, t in sorted(targets.items()):
        if t["delta_errors"] > 0 or t["delta_markers"] > 0 or t["delta_hard"] > 0:
            print("  REGRESSION:", rel, t)
    for rel, s in scan.items():
        if s.get("forbidden_tokens"):
            print("  FORBIDDEN TOKENS:", rel, s["forbidden_tokens"])
        if s["hypothesis_lines"] == 0:
            print("  NO HYPOTHESIS label:", rel)


if __name__ == "__main__":
    main()
