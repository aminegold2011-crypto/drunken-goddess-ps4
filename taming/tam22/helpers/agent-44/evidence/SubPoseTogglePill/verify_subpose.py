#!/usr/bin/env python3
"""Reproduce agent-44 tam22 SubPoseTogglePill.cs verification on this RDP.

1. Fresh full-tree baseline compile of {work}/baseline_w3.
2. Copy baseline_w3 -> runs/agent44_subpose and replace SubPoseTogglePill.cs
   with the canonical override.
3. Full-tree after compile.
4. Build evidence JSON/txt into the repo evidence + helper mirror directories.
"""
import shutil
import subprocess
import sys
from pathlib import Path

W = Path(r"C:\dgps4-a44\work\tam22")
BASE = W / "baseline_w3"
RUN = W / "runs" / "agent44_subpose"
OUT = W / "out"
COMPILE = Path(r"C:\taming\tools\compile_real.py")
OVERRIDE = Path(r"C:\dgps4-a44\repo\taming\tam22\overrides\Assets\Scripts\Assembly-CSharp\SubPoseTogglePill.cs")


def run(cmd):
    print("+", " ".join(str(c) for c in cmd))
    subprocess.run(cmd, check=True)


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    if RUN.exists():
        shutil.rmtree(RUN)
    shutil.copytree(BASE, RUN)
    assert (RUN / "SubPoseTogglePill.cs").is_file()
    shutil.copyfile(OVERRIDE, RUN / "SubPoseTogglePill.cs")
    run([sys.executable, str(COMPILE), "--src", str(BASE),
         "--log", str(OUT / "baseline.log"), "--json", str(OUT / "baseline.json")])
    run([sys.executable, str(COMPILE), "--src", str(RUN),
         "--log", str(OUT / "after_subpose.log"), "--json", str(OUT / "after_subpose.json")])
    run([sys.executable, str(W / "build_evidence_round2.py")])


if __name__ == "__main__":
    main()
