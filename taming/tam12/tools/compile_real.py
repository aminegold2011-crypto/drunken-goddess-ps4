#!/usr/bin/env python3
"""Compile an Assembly-CSharp source tree with Roslyn csc against Unity 6000.0.85f1
reference assemblies (unityrefs/refs2) + the real System.Runtime.CompilerServices.Unsafe.dll.

This is the tam12 copy of the tam02/tam09/tam10/tam11 full-tree harness. It emits a
compact JSON summary with per-file error and marker counts so before/after waves can
be compared with per-file conservation and zero-regression checks.
"""
import argparse
import collections
import glob
import json
import os
import re
import subprocess
from pathlib import Path


def _find_csc() -> str:
    cands = sorted(glob.glob(r"C:\Program Files\dotnet\sdk\*\Roslyn\bincore\csc.dll"), reverse=True)
    if not cands:
        cands = sorted(glob.glob(r"C:\Program Files\dotnet\sdk\*\Roslyn\bincore\csc.exe"), reverse=True)
    return cands[0] if cands else "csc.dll"


CSC = _find_csc()
REFS_DIR = Path(r"C:\taming\unityrefs\refs2")
REAL_UNSAFE = Path(r"C:\taming\System.Runtime.CompilerServices.Unsafe.dll")
FLAGS = ("-nologo -noconfig -nostdlib+ -target:library -langversion:latest -unsafe+ "
         "-deterministic+ -debug- -optimize- "
         "-nowarn:CS0436,CS0618,CS0649,CS0169,CS0414,CS0219,CS0162,CS0168,CS1998,CS0108,CS0109,"
         "CS0114,CS0660,CS0661,CS0472,CS0252,CS0253,CS1701,CS1702").split()
RX = re.compile(r"^(.*?)\((\d+),(\d+)\): error (CS\d+): (.*?)(?: \[.*\])?$")
MARKERS = ("//IL_", "NoteDecompilerIssue", "Method not found @")
# Same hard blockers validate_taming_project.py rejects before Unity import.
HARD_MARKER = re.compile(r"/\*Error\b|Error near IL_|Stack underflow|^\s*void\s+\w+\s*=", re.MULTILINE)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--src", required=True)
    ap.add_argument("--log", required=True)
    ap.add_argument("--json", default="")
    ap.add_argument("--out-dll", default="")
    ap.add_argument("--refs", default=str(REFS_DIR))
    ap.add_argument("--real-unsafe", default=str(REAL_UNSAFE))
    ap.add_argument("--csc", default=CSC)
    args = ap.parse_args()

    src = Path(args.src).resolve()
    files = sorted(str(p) for p in src.rglob("*.cs"))
    refs = []
    for p in sorted(Path(args.refs).glob("*.dll")):
        if p.name == "System.Runtime.CompilerServices.Unsafe.dll":
            continue
        refs.append(str(p))
    if Path(args.real_unsafe).exists():
        refs.append(args.real_unsafe)
    out_dll = args.out_dll or str(Path(args.log).with_suffix(".dll"))
    rsp = FLAGS + ["-out:" + out_dll] + ["-r:" + r for r in refs] + files
    rsp_path = Path(args.log).with_suffix(".rsp")
    rsp_path.write_text("\n".join(rsp), encoding="utf-8")
    with open(args.log, "w", encoding="utf-8", errors="replace") as lf:
        csc_cmd = ["dotnet", args.csc] if args.csc.lower().endswith(".dll") else [args.csc]
        proc = subprocess.run(csc_cmd + ["@" + str(rsp_path)], stdout=lf, stderr=subprocess.STDOUT)

    lines = Path(args.log).read_text(encoding="utf-8", errors="replace").splitlines()
    errs = [l for l in lines if ": error CS" in l]
    per_file = collections.Counter()
    per_code = collections.Counter()
    for l in errs:
        m = RX.match(l)
        if m:
            rel = os.path.relpath(m.group(1), src).replace("\\", "/") if os.path.isabs(m.group(1)) else m.group(1)
            per_file[rel] += 1
            per_code[m.group(4)] += 1

    file_markers = {}
    file_hard = {}
    marker_parts = {m: 0 for m in MARKERS}
    for f in files:
        txt = Path(f).read_text(encoding="utf-8", errors="replace")
        c = sum(txt.count(m) for m in MARKERS)
        for m in MARKERS:
            marker_parts[m] += txt.count(m)
        rel = os.path.relpath(f, src).replace("\\", "/")
        file_markers[rel] = c
        file_hard[rel] = len(HARD_MARKER.findall(txt))

    summary = {
        "rc": proc.returncode,
        "sources": len(files),
        "refs": len(refs),
        "errors": len(errs),
        "files_with_errors": len(per_file),
        "files_zero_error": len(files) - len(per_file),
        "files_zero_error_zero_markers": sum(
            1 for k in file_markers if per_file.get(k, 0) == 0 and file_markers[k] == 0
        ),
        "files_zero_error_zero_markers_zero_hard": sum(
            1 for k in file_markers
            if per_file.get(k, 0) == 0 and file_markers[k] == 0 and file_hard.get(k, 0) == 0
        ),
        "markers_total": sum(file_markers.values()),
        "marker_parts": marker_parts,
        "hard_markers_total": sum(file_hard.values()),
        "hard_marker_files": sorted(k for k, v in file_hard.items() if v),
        "per_code": dict(per_code.most_common()),
        "per_file_errors": dict(sorted(per_file.items(), key=lambda kv: kv[1])),
        "per_file_markers": file_markers,
        "per_file_hard_markers": file_hard,
    }
    print(json.dumps({k: summary[k] for k in (
        "rc", "sources", "refs", "errors", "files_with_errors",
        "files_zero_error", "files_zero_error_zero_markers", "markers_total", "hard_markers_total")}))
    print("top codes:", per_code.most_common(12))
    if args.json:
        Path(args.json).write_text(json.dumps(summary, indent=1), encoding="utf-8")


if __name__ == "__main__":
    main()
