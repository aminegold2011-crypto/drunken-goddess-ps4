#!/usr/bin/env python3
"""Compile a candidate overlay on top of C:\\taming\\baseline_wave3 and report per-file errors."""
import argparse, json, shutil, subprocess, sys
from pathlib import Path

BASE = Path(r"C:\taming\baseline_wave3")
WORK = Path(r"C:\dgps4-a58\work\tam16")
COMPILE = Path(r"C:\taming\tools\compile_real.py")

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--label", required=True)
    ap.add_argument("--override", action="append", default=[], help="REL=LOCALPATH or LOCALPATH (rel inferred if path contains Assets/Scripts/Assembly-CSharp/)")
    ap.add_argument("--keep", action="store_true")
    args = ap.parse_args()
    tree = (WORK / ("tree_" + args.label)).resolve()
    if tree.exists():
        shutil.rmtree(tree)
    shutil.copytree(BASE, tree)
    applied = []
    for spec in args.override:
        if "=" in spec:
            rel, local = spec.split("=", 1)
        else:
            p = Path(spec)
            marker = "Assets/Scripts/Assembly-CSharp/"
            parts = str(p).replace("\\", "/")
            if marker in parts:
                rel = parts.split(marker, 1)[1]
            else:
                raise SystemExit("cannot infer rel for " + spec)
            local = spec
        dst = tree / rel
        dst.parent.mkdir(parents=True, exist_ok=True)
        if not Path(local).exists():
            raise SystemExit("missing override " + local)
        shutil.copyfile(local, dst)
        applied.append(rel)
    log = WORK / ("compile_" + args.label + ".log")
    js = WORK / ("compile_" + args.label + ".json")
    r = subprocess.run([sys.executable, str(COMPILE), "--src", str(tree), "--log", str(log), "--json", str(js)])
    d = json.loads(js.read_text())
    print("applied:", applied)
    print("summary:", {k: d[k] for k in ("errors", "files_with_errors", "files_zero_error", "files_zero_error_zero_markers")}, "markers_total:", sum(d["per_file_markers"].values()))
    for rel in applied:
        print("target:", rel, "errors=", d["per_file_errors"].get(rel, 0), "markers=", d["per_file_markers"].get(rel, 0))
    if not args.keep:
        shutil.rmtree(tree, ignore_errors=True)

if __name__ == "__main__":
    main()
