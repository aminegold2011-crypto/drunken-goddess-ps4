#!/usr/bin/env python3
"""agent-43 tam24 independent compile audit for wave-3 overrides.

Uses the calibrated tam13 compile_real.py (unmodified) with a neutral cwd so
Roslyn emits absolute paths and per-file error/marker keys overlap correctly
(fixes the cwd-relative path mismatch and the resulting wrong
files_zero_error_zero_markers scalar in compile_real.py).
"""
import concurrent.futures as cf
import hashlib
import json
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(r"C:\dgps4-a43\work\tam24_a43")
BASE = Path(r"C:\taming\baseline_wave3")
COMPILE = Path(r"C:\taming\tools\compile_real.py")
NEUTRAL = Path(r"C:\taming\runs\_neutral_cwd")
RUNS = Path(r"C:\taming\runs\tam24_a43")
HARD_MARKERS = ("/*Error", "Error near IL_", "Stack underflow", "void x =")


def sha256(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for c in iter(lambda: f.read(1 << 20), b""):
            h.update(c)
    return h.hexdigest()


def compile_tree(src, tag):
    out = RUNS / tag
    out.mkdir(parents=True, exist_ok=True)
    log = out / "compile.log"
    js = out / "compile.json"
    if js.exists():
        return json.loads(js.read_text(encoding="utf-8"))
    r = subprocess.run(
        [sys.executable, str(COMPILE), "--src", str(src), "--log", str(log), "--json", str(js)],
        cwd=str(NEUTRAL), capture_output=True, text=True,
    )
    if not js.exists():
        raise RuntimeError(f"compile failed tag={tag} rc={r.returncode} {r.stdout} {r.stderr}")
    return json.loads(js.read_text(encoding="utf-8"))


def hard_markers(src):
    per = {}
    for p in sorted(Path(src).rglob("*.cs")):
        txt = p.read_text(encoding="utf-8", errors="replace")
        c = sum(txt.count(m) for m in HARD_MARKERS)
        if c:
            per[p.relative_to(src).as_posix()] = c
    return per


def check_and_fix(js, src, tag):
    """Return normalized summary; fail loudly if key spaces still mismatch."""
    n_src = Path(src).resolve()
    files = sorted(p.relative_to(n_src).as_posix() for p in n_src.rglob("*.cs"))
    fileset = set(files)
    errs = {}
    bad = []
    for k, v in js.get("per_file_errors", {}).items():
        kk = k.replace("\\", "/")
        if kk not in fileset:
            bad.append(k)
        errs[kk] = errs.get(kk, 0) + v
    mks = {}
    for k, v in js.get("per_file_markers", {}).items():
        kk = k.replace("\\", "/")
        if kk not in fileset:
            bad.append("mk:" + k)
        mks[kk] = v
    if bad:
        raise RuntimeError(f"key mismatch in {tag}: {bad[:3]}")
    hms = hard_markers(n_src)
    zero_err = [f for f in files if errs.get(f, 0) == 0]
    zero_both = [f for f in zero_err if mks.get(f, 0) == 0]
    summary = {
        "tag": tag,
        "src_sha": hashlib.sha256("\n".join(files).encode()).hexdigest(),
        "rc": js.get("rc"),
        "sources": len(files),
        "refs": js.get("refs"),
        "errors": sum(errs.values()),
        "files_with_errors": len([f for f in files if errs.get(f, 0) > 0]),
        "files_zero_error": len(zero_err),
        "files_zero_error_zero_markers": len(zero_both),
        "markers_total": sum(mks.values()),
        "markers_files": len([f for f in files if mks.get(f, 0) > 0]),
        "hard_markers_total": sum(hms.values()),
        "hard_markers_files": len(hms),
        "per_code": js.get("per_code", {}),
        "per_file_errors": {f: errs[f] for f in sorted(errs) if errs[f] > 0},
        "per_file_markers": {f: mks[f] for f in sorted(mks) if mks[f] > 0},
        "per_file_hard_markers": hms,
        "compile_real_raw": {
            "rc": js.get("rc"), "errors": js.get("errors"),
            "files_with_errors": js.get("files_with_errors"),
            "files_zero_error": js.get("files_zero_error"),
            "files_zero_error_zero_markers": js.get("files_zero_error_zero_markers"),
        },
    }
    return summary


def build_solo(rel, task, override_path, dst):
    if dst.exists():
        shutil.rmtree(dst)
    shutil.copytree(BASE, dst)
    shutil.copyfile(override_path, dst / rel)


def build_marginal(rel, override_path, dst):
    if dst.exists():
        shutil.rmtree(dst)
    shutil.copytree(ROOT / "merged", dst)
    # revert target override to baseline (baseline itself may already be an earlier wave override)
    shutil.copyfile(BASE / rel, dst / rel)


def job(args):
    kind, rel, task = args
    slug = rel.replace("/", "__")
    if kind == "solo":
        dst = ROOT / "trees_solo" / slug
        build_solo(rel, task, ROOT / "overrides" / task / rel, dst)
    else:
        dst = ROOT / "trees_marginal" / slug
        build_marginal(rel, ROOT / "overrides" / task / rel, dst)
    tag = f"{kind}/{slug}"
    js = compile_tree(dst, tag)
    s = check_and_fix(js, dst, tag)
    shutil.rmtree(dst, ignore_errors=True)
    return kind, rel, s


def main():
    mode = sys.argv[1] if len(sys.argv) > 1 else "all"
    NEUTRAL.mkdir(parents=True, exist_ok=True)
    RUNS.mkdir(parents=True, exist_ok=True)
    outdir = ROOT / "compile_audit"
    outdir.mkdir(parents=True, exist_ok=True)
    t0 = time.time()
    if mode in ("all", "base"):
        b = check_and_fix(compile_tree(BASE, "baseline"), BASE, "baseline")
        (outdir / "baseline.json").write_text(json.dumps(b, indent=1), encoding="utf-8")
        print("BASE", {k: b[k] for k in ("sources", "refs", "errors", "files_with_errors", "files_zero_error", "files_zero_error_zero_markers", "markers_total", "markers_files", "hard_markers_total")}, "raw=", b["compile_real_raw"], f"{time.time()-t0:.1f}s", flush=True)
        m = check_and_fix(compile_tree(ROOT / "merged", "merged"), ROOT / "merged", "merged")
        (outdir / "merged.json").write_text(json.dumps(m, indent=1), encoding="utf-8")
        print("MERGED", {k: m[k] for k in ("sources", "refs", "errors", "files_with_errors", "files_zero_error", "files_zero_error_zero_markers", "markers_total", "markers_files", "hard_markers_total")}, "raw=", m["compile_real_raw"], f"{time.time()-t0:.1f}s", flush=True)
    if mode in ("all", "solo", "marginal"):
        idx = json.loads((ROOT / "override_index.json").read_text())
        kinds = ["solo", "marginal"] if mode == "all" else [mode]
        jobs = [(kind, rel, tasks[0]) for kind in kinds for rel, tasks in sorted(idx.items())]
        res = {kind: {} for kind in kinds}
        with cf.ThreadPoolExecutor(max_workers=3) as ex:
            for kind, rel, s in ex.map(job, jobs):
                res[kind][rel] = s
                tag = f"{kind}/{rel.replace('/', '__')}"
                (RUNS / tag / "summary.json").write_text(json.dumps(s), encoding="utf-8")
        for kind in kinds:
            (outdir / f"{kind}.json").write_text(json.dumps(res[kind], indent=1), encoding="utf-8")
        print("done", kinds, f"{time.time()-t0:.1f}s", flush=True)


if __name__ == "__main__":
    main()
