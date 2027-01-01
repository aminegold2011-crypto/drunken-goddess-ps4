#!/usr/bin/env python3
"""P03-E edge probe (agent-57): independently test a520f1f1 for the defect
classes agent-43 reported as requiring inputs outside p07's vector corpus:

- M1: difficulty is read by the exe as an 8-bit argument/stored byte
  (0x101 -> 1, 0xFFFFFF01 -> 1), while the Python model may use the full int.
- M6: CalcDrinkDeckBonus tests only the low byte of is_special
  (`cmp byte ptr [rsi+0x48],0`), so is_special=256 acts as 0.

Uses only this helper's own Unicorn emulation (emu_scoring.py) of the
unmodified original exe and the pinned candidate model a520f1f1.
"""
from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from emu_scoring import ScoringEmu  # noqa: E402

MODEL_PATH = Path(r"C:\dgps4-a57\work\cand_par03e2\tools\gameplay\p07_scoring_model.py")
spec = importlib.util.spec_from_file_location("p07_model", MODEL_PATH)
model = importlib.util.module_from_spec(spec)
spec.loader.exec_module(model)

OUT = HERE / "edge_probe_results.json"
se = ScoringEmu()
rows = model.load_level_rows()
rows_synth = [
    {"XPToThisLevel": 10, "XPToThisLevelHard": 12, "AlcoholMax": 5, "TrickCount": 0,
     "HandLimit": 2, "LP": 0, "SoulCapacity": 0, "SoulVariety": 0},
    {"XPToThisLevel": 20, "XPToThisLevelHard": 35, "AlcoholMax": 6, "TrickCount": 0,
     "HandLimit": 2, "LP": 0, "SoulCapacity": 0, "SoulVariety": 0},
    {"XPToThisLevel": 30, "XPToThisLevelHard": 0, "AlcoholMax": 7, "TrickCount": 0,
     "HandLimit": 2, "LP": 0, "SoulCapacity": 0, "SoulVariety": 0},
]

cases = []


def add(group, label, vec, model_val, emu_val, note):
    cases.append({
        "group": group, "label": label, "vec": vec,
        "model": model_val, "emu": emu_val,
        "match": model_val == emu_val, "note": note,
    })


# ---- M1: difficulty uint8 truncation --------------------------------------
diff_edges = (0x101, 0x102, 0x1FE, 0x1FF, 0xFFFFFF01, 0xFFFFFF02, -1, 256, 258)
for diff in diff_edges:
    # EffectiveTotalXP: Hard=1 in model; exe sees only the low byte in dl.
    for mult in (1.0, 1.5):
        rule = model.Rule({0x84: mult})
        m = model.effective_total_xp(37, diff, rule)
        e = se.effective_total_xp(37, diff, rule_present=True, xp_mult=mult)
        add("effective_total_xp", f"xp37_diff{diff}_mult{mult}", [37, diff, mult], m, e,
            "exe takes difficulty in dl/r8b (8-bit); model compares full int to HARD=1")
for diff in diff_edges:
    for rname, rset in (("rows20", rows), ("synth", rows_synth)):
        m = model.calc_level_for_xp(30, diff, rset, model.Rule({0x180: 0}))
        e = se.calc_level_for_xp(30, diff, rset, rule_override=0, rule_present=True)
        add("calc_level_for_xp", f"xp30_diff{diff:#x}_{rname}", [30, diff, rname], m, e,
            "exe passes difficulty in r8b (8-bit)")
        m = model.get_cumulative_xp_table(rset, diff, model.Rule({0x180: 0}))
        e = se.get_cumulative_xp_table(rset, diff, rule_override=0, rule_present=True)
        add("get_cumulative_xp_table", f"diff{diff:#x}_{rname}", [diff, rname], m, e,
            "exe passes difficulty in r8b (8-bit)")

# in-range control (difficulty 1 = Normal)
m = model.effective_total_xp(37, 1, model.Rule({0x84: 1.5}))
e = se.effective_total_xp(37, 1, rule_present=True, xp_mult=1.5)
add("control", "effective_total_xp_diff1_mult1.5", [37, 1, 1.5], m, e, "in-range control")
m = model.calc_drink_deck_bonus([{"alcohol": 10}, {"alcohol": 20, "is_special": 1}], 1.0, 1.0)
e = se.calc_drink_deck_bonus([{"alcohol": 10}, {"alcohol": 20, "is_special": 1}], 1.0, 1.0)
add("control", "deck_is_special_1", [10, 20, 1], m, e, "in-range control")

# ---- M6: CalcDrinkDeckBonus is_special low-byte read ---------------------
for spec in (256, 512, 0x101, 0x1FF, 255):
    comps = [{"alcohol": 10}, {"alcohol": 20, "is_special": spec}]
    m = model.calc_drink_deck_bonus(comps, 1.0, 1.0)
    e = se.calc_drink_deck_bonus(comps, 1.0, 1.0)
    add("calc_drink_deck_bonus", f"is_special_{spec}", [10, (20, spec)], m, e,
        "exe cmp byte ptr [rsi+0x48],0 tests low byte only")

summary = {
    "schema": "dgps4.par03e.edge_probe/1",
    "candidate_pin": "a520f1f10b4615923f5560f90e2937974afea171",
    "model_sha256": __import__("hashlib").sha256(MODEL_PATH.read_bytes()).hexdigest(),
    "total": len(cases),
    "match": sum(1 for c in cases if c["match"]),
    "mismatch": sum(1 for c in cases if not c["match"]),
    "by_group": {},
    "cases": cases,
}
for c in cases:
    g = summary["by_group"].setdefault(c["group"], {"n": 0, "match": 0, "mismatch": 0})
    g["n"] += 1
    g["match" if c["match"] else "mismatch"] += 1

OUT.write_text(json.dumps(summary, indent=1), encoding="utf-8")
print("total", summary["total"], "match", summary["match"], "mismatch", summary["mismatch"])
for g, v in summary["by_group"].items():
    print(" ", g, v)
for c in cases:
    if not c["match"]:
        print("  MISMATCH", c["group"], c["label"], "model=", c["model"], "emu=", c["emu"])
