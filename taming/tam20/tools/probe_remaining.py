#!/usr/bin/env python3
"""Owner probe compiles for the 3 remaining cluster-F files (blocker evidence)."""
import json, shutil, subprocess, sys
from pathlib import Path

WS = Path(r"C:\dgps4-a59")
W = WS / "work" / "tam20"
BASE = Path(r"C:\taming\baseline_wave3")
COMP = Path(r"C:\taming\tools\compile_real.py")
ILSPY = Path(r"C:\taming\ilspy_all")
OUT = W / "out" / "probes"
TREES = W / "trees" / "probes"
OUT.mkdir(parents=True, exist_ok=True)
TREES.mkdir(parents=True, exist_ok=True)

A47_FC = W / "helpers" / "a47" / "FaceController.cs"
A49_BP = W / "helpers" / "a49" / "BodyPoseController.cs"

variants = {
    "fresh_rage": [("RageReaction.cs", ILSPY / "RageReaction.cs")],
    "fresh_fert": [("WRMY/Lobby/FertilityPage.cs", ILSPY / "WRMY.Lobby" / "FertilityPage.cs")],
    "fresh_body": [("BodyPoseController.cs", ILSPY / "BodyPoseController.cs")],
    "wip_body": [("BodyPoseController.cs", A49_BP)],
    "wip_body_fc": [("BodyPoseController.cs", A49_BP), ("FaceController.cs", A47_FC)],
    "fc_only": [("FaceController.cs", A47_FC)],
}

procs = {}
for name, repl in variants.items():
    tree = TREES / name
    if tree.exists():
        shutil.rmtree(tree)
    shutil.copytree(BASE, tree)
    for rel, src in repl:
        dst = tree / rel
        if not dst.exists():
            print("MISSING TARGET", dst)
        shutil.copyfile(src, dst)
    log = OUT / f"{name}.log"
    js = OUT / f"{name}.json"
    p = subprocess.Popen([sys.executable, str(COMP), "--src", str(tree), "--log", str(log), "--json", str(js)],
                         stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, cwd=str(W / "out"))
    procs[name] = (p, js)

for name, (p, js) in procs.items():
    out, _ = p.communicate()
    print("==", name, (out or "").strip().splitlines()[0] if out else "")
    if js.exists():
        d = json.loads(js.read_text(encoding="utf-8"))
        line = {f: (d["per_file_errors"].get(f, 0), d["per_file_markers"].get(f, 0))
                for f in ["RageReaction.cs", "WRMY/Lobby/FertilityPage.cs", "BodyPoseController.cs", "FaceController.cs"]}
        print("   ", line, "tree", d["errors"], d["files_with_errors"], d.get("files_zero_error_zero_markers"))
