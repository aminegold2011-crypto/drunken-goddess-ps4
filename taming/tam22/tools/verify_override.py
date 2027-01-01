#!/usr/bin/env python3
"""Owner independent verification of tam22 overrides against the wave-3 baseline.

Usage:
  python verify_override.py --name <tag> --override <relpath=file> [--override ...] [--keep]
Builds work/tam22/runs/<tag> = baseline_w3 + overrides, compiles with compile_real.py,
and emits JSON with per-target before/after errors+markers, regressions in any other
file, conservation and hard-marker counts.
"""
import argparse, hashlib, json, os, shutil, subprocess, sys
from pathlib import Path

W = Path(r"C:\dgps4-a57\work\tam22")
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


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--name", required=True)
    ap.add_argument("--override", action="append", required=True, help="relpath=file")
    ap.add_argument("--base-json", default=str(W / "baseline_w3.json"))
    ap.add_argument("--expect", default="", help="optional comma list of relpaths expected clean")
    args = ap.parse_args()

    base = json.load(open(args.base_json))
    b_err = norm(base["per_file_errors"], "baseline_w3")
    b_mk = norm(base["per_file_markers"], "baseline_w3")

    run = W / "runs" / args.name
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

    log = W / "runs" / (args.name + ".log")
    js = W / "runs" / (args.name + ".json")
    proc = subprocess.run([sys.executable, str(COMPILE), "--src", str(run), "--log", str(log), "--json", str(js)],
                          capture_output=True, text=True)
    print(proc.stdout.strip())
    after = json.load(open(js))
    a_err = norm(after["per_file_errors"], "runs/" + args.name)
    a_mk = norm(after["per_file_markers"], "runs/" + args.name)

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
        print("TARGET %-55s err %4d -> %3d  mk %4d -> %3d  clean=%s" % (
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
    out = {"name": args.name, "targets": targets, "totals": tot, "hard_markers_by_file_count": len(hard_by_file)}
    outdir = W / "evidence"
    outdir.mkdir(exist_ok=True)
    (outdir / (args.name + ".json")).write_text(json.dumps(out, indent=1))
    print("TOTALS base=%s after=%s" % (tot["baseline"], tot["after"]))
    print("regressions=%d improvements=%d hard_markers=%d all_clean=%s" % (
        len(regressions), len(improvements), hard_total, tot["all_targets_clean"]))
    for r in regressions[:10]:
        print("REGRESSION", r)


if __name__ == "__main__":
    main()
