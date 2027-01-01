#!/usr/bin/env python3
"""Independent helper verification for tam22 override(s) against wave-3 baseline."""
import argparse
import hashlib
import json
import shutil
import subprocess
import sys
from pathlib import Path

W = Path(r"C:\dgps4-a44\work\tam22")
BASE = W / "baseline_w3"
COMPILE = Path(r"C:\taming\compile_real.py")
HARD = ("/*Error", "Error near IL_", "Stack underflow", "void x =")


def sha256(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def norm(d, prefix):
    out = {}
    for k, v in d.items():
        k = k.replace("\\", "/")
        if k.startswith(prefix + "/"):
            k = k[len(prefix) + 1:]
        out[k] = v
    return out


def markers_of(p):
    t = Path(p).read_text(encoding="utf-8", errors="replace")
    return (t.count("//IL_") + t.count("NoteDecompilerIssue") + t.count("Method not found @"),
            sum(t.count(h) for h in HARD))


def run_compile(src, log, js):
    proc = subprocess.run([sys.executable, str(COMPILE), "--src", str(src), "--log", str(log), "--json", str(js)],
                          capture_output=True, text=True)
    print(proc.stdout.strip())
    if proc.stderr.strip():
        print(proc.stderr.strip())
    return json.load(open(js))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--name", required=True)
    ap.add_argument("--override", action="append", required=True, help="relpath=file")
    args = ap.parse_args()

    ev = W / "evidence"
    ev.mkdir(exist_ok=True)
    runs = W / "runs"
    runs.mkdir(exist_ok=True)

    # Fresh baseline compile on this RDP.
    base_json = ev / (args.name + "_baseline.json")
    base_log = ev / (args.name + "_baseline.log")
    print("== fresh baseline compile ==")
    base = run_compile(BASE, base_log, base_json)
    b_err = norm(base["per_file_errors"], "work/tam22/baseline_w3")
    b_mk = norm(base["per_file_markers"], "work/tam22/baseline_w3")
    print("baseline:", {k: base[k] for k in ("sources", "refs", "errors", "files_with_errors", "files_zero_error", "files_zero_error_zero_markers")})

    run = runs / args.name
    if run.exists():
        shutil.rmtree(run)
    shutil.copytree(BASE, run)

    targets = []
    for spec in args.override:
        rel, path = spec.split("=", 1)
        rel = rel.replace("\\", "/")
        path = Path(path)
        assert path.is_file(), path
        dst = run / rel
        assert dst.is_file(), "target not in baseline: " + rel
        before_mk, before_hard = markers_of(dst)
        before_sha = sha256(dst)
        shutil.copyfile(path, dst)
        after_mk, after_hard = markers_of(dst)
        targets.append({
            "path": rel, "override_file": str(path), "override_sha256": sha256(path),
            "baseline_file_sha256": before_sha, "baseline_file_markers": before_mk,
            "override_file_markers": after_mk, "override_hard_markers": after_hard,
            "bytes": path.stat().st_size,
        })

    after_json = ev / (args.name + "_after.json")
    after_log = ev / (args.name + "_after.log")
    print("== after override compile ==")
    after = run_compile(run, after_log, after_json)
    a_err = norm(after["per_file_errors"], "work/tam22/runs/" + args.name)
    a_mk = norm(after["per_file_markers"], "work/tam22/runs/" + args.name)

    tset = {t["path"] for t in targets}
    regressions = []
    improvements = []
    for f in sorted(set(b_err) | set(a_err)):
        be, ae = b_err.get(f, 0), a_err.get(f, 0)
        bm, am = b_mk.get(f, 0), a_mk.get(f, 0)
        if f in tset:
            continue
        if ae > be or am > bm:
            regressions.append({"path": f, "before_errors": be, "after_errors": ae,
                                "before_markers": bm, "after_markers": am})
        elif ae < be or am < bm:
            improvements.append({"path": f, "before_errors": be, "after_errors": ae,
                                 "before_markers": bm, "after_markers": am})

    hard_total = 0
    hard_by_file = {}
    for f in run.rglob("*.cs"):
        rel = str(f.relative_to(run)).replace("\\", "/")
        t = f.read_text(encoding="utf-8", errors="replace")
        h = sum(t.count(x) for x in HARD)
        if h:
            hard_by_file[rel] = h
            hard_total += h

    for t in targets:
        f = t["path"]
        t["before_errors"] = b_err.get(f, 0)
        t["after_errors"] = a_err.get(f, 0)
        t["before_markers"] = b_mk.get(f, 0)
        t["after_markers"] = a_mk.get(f, 0)
        t["clean"] = (a_err.get(f, 0) == 0 and a_mk.get(f, 0) == 0)
        t["errors_delta"] = t["after_errors"] - t["before_errors"]
        t["markers_delta"] = t["after_markers"] - t["before_markers"]
        print("TARGET %-45s err %4d -> %3d  mk %4d -> %3d  clean=%s" % (
            f, t["before_errors"], t["after_errors"], t["before_markers"], t["after_markers"], t["clean"]))

    tot = {
        "baseline": {k: base[k] for k in ("errors", "files_with_errors", "files_zero_error", "files_zero_error_zero_markers")},
        "after": {k: after[k] for k in ("errors", "files_with_errors", "files_zero_error", "files_zero_error_zero_markers")},
        "baseline_markers_total": sum(b_mk.values()),
        "after_markers_total": sum(a_mk.values()),
        "hard_markers_total_after": hard_total,
        "regressions": regressions,
        "non_target_improvements": improvements,
        "all_targets_clean": all(t["clean"] for t in targets),
    }
    out = {"name": args.name, "targets": targets, "totals": tot,
           "hard_markers_by_file_count": len(hard_by_file),
           "baseline_compile": str(base_json), "after_compile": str(after_json)}
    (ev / (args.name + ".json")).write_text(json.dumps(out, indent=1))
    print("TOTALS base=%s after=%s" % (tot["baseline"], tot["after"]))
    print("markers %d -> %d; regressions=%d improvements=%d hard_markers=%d all_clean=%s" % (
        tot["baseline_markers_total"], tot["after_markers_total"], len(regressions),
        len(improvements), hard_total, tot["all_targets_clean"]))
    for r in regressions[:20]:
        print("REGRESSION", r)


if __name__ == "__main__":
    main()
