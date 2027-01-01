#!/usr/bin/env python3
"""Extract compact per-file before/after compiler-log excerpts for tam11.

Reads the harness outputs in C:\\taming (out_base.json / out_combo10.json and the
compile logs) and writes taming/tam11/BEFORE_AFTER_LOGS.txt.  The full logs are
2.1-2.2 MB each and are intentionally not committed; this excerpt keeps every
baseline error line for the 10 target files and confirms the after state.
"""
import json
import re
from pathlib import Path

ROOT = Path(r"C:\taming")
OUT = Path(r"C:\dgps4-a18\repo\taming\tam11")
TARGETS = [
    "GambleRoulette.cs",
    "LockerMiniGame/LockerHotspot.cs",
    "LockerMiniGame/LockerCutscene.cs",
    "Reception/Controllers/TouchMenuBuilder.cs",
    "Reception/UI/HeartGauge.cs",
    "Reception/UI/StatusHeartsUI.cs",
    "WRMY/Lobby/HintTooltip.cs",
    "WRMY/Lobby/LobbyEasterEggs.cs",
    "WRMY/VersionLabel.cs",
    "PoseChangeTalk.cs",
]
SUMMARY_KEYS = ("rc", "sources", "refs", "errors", "files_with_errors",
                "files_zero_error", "files_zero_error_zero_markers")


def norm(d, prefix):
    out = {}
    for k, v in d.items():
        k2 = k.replace("\\", "/")
        if k2.startswith(prefix):
            k2 = k2[len(prefix):]
        out[k2] = v
    return out


def load(name):
    return json.loads((ROOT / f"out_{name}.json").read_text(encoding="utf-8"))


def log_lines(name):
    return (ROOT / f"out_{name}.log").read_text(encoding="utf-8", errors="replace").splitlines()


def rel_delta(base, new, new_prefix):
    bfe = norm(base["per_file_errors"], "combined/")
    nfe = norm(new["per_file_errors"], new_prefix)
    bfm = base["per_file_markers"]
    nfm = new["per_file_markers"]
    reg, mreg = [], []
    for f in sorted(set(bfe) | set(nfe) | set(bfm) | set(nfm)):
        if nfe.get(f, 0) > bfe.get(f, 0):
            reg.append((f, bfe.get(f, 0), nfe.get(f, 0)))
        if nfm.get(f, 0) > bfm.get(f, 0):
            mreg.append((f, bfm.get(f, 0), nfm.get(f, 0)))
    return bfe, nfe, bfm, nfm, reg, mreg


base = load("base")
out = []
out.append("tam11 per-file before/after compiler-log excerpts")
out.append("Harness: C:\\taming\\tools\\compile_real.py (Roslyn csc 4.14.0-3.26064.1, 388 sources, 167 refs)")
out.append("Full logs are out_base.log (2,166,640 B) and out_combo10.log (2,213,344 B) on the owner RDP; not committed.")
out.append("")

for name, prefix in (("pc2", "trees/pc2/"), ("vl1", "trees/vl1/"), ("combo10", "trees/combo10/")):
    new = load(name)
    bfe, nfe, bfm, nfm, reg, mreg = rel_delta(base, new, prefix)
    out.append(f"=== run out_{name}.json ===")
    out.append("BASE: " + json.dumps({k: base[k] for k in SUMMARY_KEYS}))
    out.append("NEW : " + json.dumps({k: new[k] for k in SUMMARY_KEYS}))
    out.append(f"regressions: {reg}")
    out.append(f"marker_regressions: {mreg}")
    for t in TARGETS:
        out.append(f"  {t:45s} err {bfe.get(t,0):3d}->{nfe.get(t,0):<3d} markers {bfm.get(t,0):3d}->{nfm.get(t,0):<3d}")
    out.append("")

out.append("=== per-target baseline compile errors (from out_base.log) ===")
base_log = log_lines("base")
for t in TARGETS:
    needle = t.replace("/", "\\")
    lines = [l for l in base_log if needle in l and ": error " in l]
    out.append(f"--- {t}: {len(lines)} baseline error line(s)")
    out.extend("  " + l for l in lines)
    out.append("")

out.append("=== per-target after compile errors/warnings (from out_combo10.log) ===")
combo_log = log_lines("combo10")
for t in TARGETS:
    needles = (t, t.replace("/", "\\"))
    lines = [l for l in combo_log if any(n in l for n in needles)]
    out.append(f"--- {t}: {len(lines)} after line(s) (errors or warnings)")
    out.extend("  " + l for l in lines)
    out.append("")

text = "\n".join(out) + "\n"
(OUT / "BEFORE_AFTER_LOGS.txt").write_text(text, encoding="utf-8")
print("wrote", OUT / "BEFORE_AFTER_LOGS.txt", len(text), "bytes", text.count("\n"), "lines")
