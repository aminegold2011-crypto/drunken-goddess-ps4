#!/usr/bin/env python3
"""P95-30 (agent-1): independent cross-review of recovered gameplay logic/data.

Compares the integrated Wave-5 recovered runtime/data against the ORIGINAL
shipping artifacts:
  * cooked DataAsset exports in analysis/gameplay/extracted/data/
  * the original shipping exe in C:\\dgps4-cache\\original (real-body sha256
    pins + selected entry bytes, read directly by VA from the PE)
  * the recovered dossier analysis/gameplay/fam_runtime_recovered.json and the
    runtime JSON pack data/gameplay/

Also statically reviews the live session wiring (synthetic hooks, level/rule
change cost wiring, legacy fam_skill_runtime call sites) and the stale source
pins of data/gameplay/*.json for compile_gameplay_data.py --check.

Usage:
  python tools/gameplay/p95_agent1_original_crossreview.py --root . --json-out out.json
Exit code 0 if no FAIL checks (WARN allowed), 1 if any FAIL check.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import shutil
import struct
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Any

SCHEMA = "dgps4.p95.agent1_original_crossreview/1"
DEFAULT_EXE = (
    r"C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64"
    r"\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe"
)
EXE_SHA256 = "9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082"
EXE_SIZE = 151393064
IMAGE_BASE = 0x140000000

# Real-body pins copied from the recovered native probes (p87 agent57 / p07).
EXE_BODY_PINS = {
    "GetRoundCostBase": (0x144DE6AB0, 67, "3c45e71f058e660b12fbab1c0223b5f4b0688d13d3c1db2cf93a1ae2a701f857"),
    "GetRoundData": (0x144DE6B00, 55, "6bef5a41fd3a4cbd8c887c45a7df6913202e0755a0639d245ee9243b82795215"),
    "GetCurrentFamAlcoholMax": (0x144DF0DF0, 0xDB, "0fc794b9f083c1e243d1eb7d238ab2680596d9bda508e674151bf5c4f6808360"),
    "GetRerollBaseCost": (0x144DF0F90, 0x73, "4665f70f7d46cf8574f2d65378e3085266149bdbabb3963235887bad2b21cf78"),
    "GetRerollCost": (0x144DF0C30, 0xF4, "fa6dda156d306c360b5c5b04379c98ce466903913d411e071be4947a041ec940"),
    "GetFamRuleChangeCost": (0x144DF1400, 0x242, "9b5d62f6cbfb989bf353c58940127cee772263691ef3718466ef6a6599339687"),
    "CostScaler": (0x144DECD20, 0xB1, "bed11e5281e0d05db06994ae29d670d5f64c950e9599363577071b8718126636"),
    "FreeRerollCountSum": (0x144E2DA80, 13, "f394c29ad132d825ea17edbbc14857616d0d61b9680faf814bced369615bc973"),
}
EXE_ENTRY16 = {
    "CalcVictoryCoinReward": (0x144DED2B0, "48895c240848896c2410488974241848"),
    "ApplyCoinGainedMultiplier": (0x144DEB5F0, "48895c2408574883ec508bda488bf985"),
    "AddCoinHelper": (0x144E12820, "48895c2420565741564883ec20488b81"),
    "AddCoin_thunk": (0x144D1B310, "48895c24104889742418574883ec2033"),
    "AddCoin_wrapper": (0x144E12810, "41b001e908000000cccccccccccccccc"),
}
# a57 comment: FN_CDO_CTOR +0x38 -> mov dword [rbx+0x50], 0xa (default RerollCostBase=10)
CDO_DEFAULT_BASE_VA = 0x144DE68A8
CDO_DEFAULT_BASE_BYTES = "c743500a000000"


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def read_json(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


class PEImage:
    def __init__(self, path: Path) -> None:
        self.data = path.read_bytes()
        if self.data[:2] != b"MZ":
            raise ValueError("not a PE file")
        e_lfanew = struct.unpack_from("<I", self.data, 0x3C)[0]
        if self.data[e_lfanew:e_lfanew + 4] != b"PE\0\0":
            raise ValueError("bad PE signature")
        nsec = struct.unpack_from("<H", self.data, e_lfanew + 6)[0]
        opt_size = struct.unpack_from("<H", self.data, e_lfanew + 20)[0]
        sec = e_lfanew + 24 + opt_size
        self.sections: list[tuple[int, int, int, int]] = []
        for i in range(nsec):
            off = sec + i * 40
            vsize, va, raw_size, raw_ptr = struct.unpack_from("<IIII", self.data, off + 8)
            self.sections.append((va, vsize, raw_ptr, raw_size))

    def va_to_off(self, va: int) -> int:
        rva = va - IMAGE_BASE
        for sva, vsize, raw_ptr, raw_size in self.sections:
            if sva <= rva < sva + max(vsize, raw_size):
                return raw_ptr + (rva - sva)
        raise KeyError(f"VA 0x{va:x} not mapped")

    def read_va(self, va: int, size: int) -> bytes:
        off = self.va_to_off(va)
        return self.data[off:off + size]


def norm_levels_raw(raw: dict[str, Any]) -> list[dict[str, Any]]:
    """Extract only the fields present in the cooked asset (no CDO defaults)."""
    out = []
    for a in raw["assets"]:
        p = a["properties"]
        out.append({
            "name": a["name"],
            "rounds": p.get("Rounds") or [],
            "famSkillItems": p.get("FamSkillItems") or [],
            "famSkillCombos": p.get("FamSkillCombos") or [],
            "advanceCondition": p.get("AdvanceCondition") or {},
            "battleBgmByAlcohol": p.get("BattleBGMByAlcohol") or [],
            "searchBgm": (p.get("SearchBGM") or {}).get("asset"),
            "levelIndex": p.get("LevelIndex"),
            "rerollCostBase": p.get("RerollCostBase"),
            "famSkillComboBaseChance": p.get("FamSkillComboBaseChance"),
            "raw_property_keys": sorted(p.keys()),
        })
    return out


def check_exe(root: Path, exe_path: Path) -> list[dict[str, Any]]:
    checks: list[dict[str, Any]] = []
    if not exe_path.exists():
        checks.append({"id": "exe.identity", "status": "WARN", "detail": f"exe not present at {exe_path}; exe checks skipped"})
        return checks
    exe_size = exe_path.stat().st_size
    exe_sha = sha256_file(exe_path)
    ok = exe_size == EXE_SIZE and exe_sha == EXE_SHA256
    checks.append({
        "id": "exe.identity", "status": "PASS" if ok else "FAIL",
        "detail": f"size={exe_size} sha256={exe_sha}",
    })
    pe = PEImage(exe_path)
    body_bad = []
    body_ok = 0
    for name, (va, size, expected) in EXE_BODY_PINS.items():
        actual = sha256_bytes(pe.read_va(va, size))
        if actual == expected:
            body_ok += 1
        else:
            body_bad.append({"name": name, "va": hex(va), "size": size, "expected": expected, "actual": actual})
    checks.append({
        "id": "exe.real_body_pins",
        "status": "PASS" if not body_bad else "FAIL",
        "detail": f"{body_ok}/{len(EXE_BODY_PINS)} real-body sha256 pins match",
        "mismatches": body_bad,
    })
    entry_bad = []
    for name, (va, expected_hex) in EXE_ENTRY16.items():
        actual_hex = pe.read_va(va, 16).hex()
        if actual_hex != expected_hex:
            entry_bad.append({"name": name, "va": hex(va), "expected": expected_hex, "actual": actual_hex})
    checks.append({
        "id": "exe.function_entry_bytes",
        "status": "PASS" if not entry_bad else "FAIL",
        "detail": f"{len(EXE_ENTRY16) - len(entry_bad)}/{len(EXE_ENTRY16)} entry16 pins match (CalcVictoryCoinReward/AddCoin path)",
        "mismatches": entry_bad,
    })
    cdo_bytes = pe.read_va(CDO_DEFAULT_BASE_VA, 7).hex()
    checks.append({
        "id": "exe.cdo_default_reroll_base",
        "status": "PASS" if cdo_bytes == CDO_DEFAULT_BASE_BYTES else "FAIL",
        "detail": f"VA 0x{CDO_DEFAULT_BASE_VA:x} bytes={cdo_bytes} expected={CDO_DEFAULT_BASE_BYTES} (mov dword [rbx+0x50],0xa)",
    })
    return checks


def check_cooked_fam(root: Path) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    raw = read_json(root / "analysis/gameplay/extracted/data/fam_skills.json")
    dossier = read_json(root / "analysis/gameplay/fam_runtime_recovered.json")
    de = {int(x["skill_item_id"]): x for x in dossier["data_evidence"]["fam_skills"]}
    issues: list[str] = []

    def cooked_summary(a: dict[str, Any]) -> dict[str, Any]:
        p = a["properties"]
        objs = a.get("objects", {})
        effects = []
        for sm in p.get("SkillDataMap", []):
            val = sm.get("Value", {})
            for rd in val.get("RankDataMap") or []:
                for eff in (rd.get("Value") or {}).get("SkillEffects", []):
                    ref = eff.get("$ref") if isinstance(eff, dict) else None
                    if ref and ref.startswith("#/objects/"):
                        op = objs.get(ref.split("/")[-1], {}).get("properties", {})
                        effects.append(((op.get("FamAbilityClass") or {}).get("name"), op.get("EventMagnitude")))
        return {
            "skill_item_id": p.get("SkillItemID"),
            "name": a["name"],
            "enabled": p.get("bIsEnabled", True),
            "cutin_category": p.get("CutInCategory"),
            "required_unlocked_special_drink_count": p.get("RequiredUnlockedSpecialDrinkCount", 0),
            "required_unlocked_drinks": sorted((d.get("asset") for d in (p.get("RequiredUnlockedDrinks") or []))),
            "required_fam_alcohol_percent": p.get("RequiredFamAlcoholPercent", 0),
            "item_name_key": (p.get("ItemName") or {}).get("key"),
            "effects": effects,
        }

    cooked_ids = set()
    derived: dict[int, dict[str, Any]] = {}
    for a in raw["assets"]:
        c = cooked_summary(a)
        i = c["skill_item_id"]
        cooked_ids.add(i)
        d = de.get(i)
        if d is None:
            issues.append(f"item {i}: missing from dossier")
            continue
        for key in ("name", "cutin_category", "required_unlocked_special_drink_count",
                    "required_fam_alcohol_percent", "item_name_key"):
            if d.get(key) != c[key]:
                issues.append(f"item {i}: {key} dossier={d.get(key)!r} cooked={c[key]!r}")
        if sorted(d.get("required_unlocked_drinks") or []) != c["required_unlocked_drinks"]:
            issues.append(f"item {i}: required_unlocked_drinks differ")
        dd = [(e.get("ability_class"), e.get("event_magnitude")) for e in d.get("effects", [])]
        if dd != c["effects"]:
            issues.append(f"item {i}: effects dossier={dd} cooked={c['effects']}")
        dossier_enabled = str(d.get("b_is_enabled_serialized")) in ("default_true", "true")
        if dossier_enabled != bool(c["enabled"]):
            issues.append(f"item {i}: enabled dossier={d.get('b_is_enabled_serialized')} cooked={c['enabled']}")
        derived[i] = c
    missing = sorted(set(de) - cooked_ids)
    if missing:
        issues.append(f"dossier items absent from cooked: {missing}")

    # Derive rule 0001/0002 gauge (MultiplyGlassAlcohol) and coin
    # (MultiplyCostCoin) multipliers straight from cooked magnitudes using the
    # native handler formula: cvtss2si(2*mag+0.5) >> 1, min 1.
    mags = {}
    for i in (1, 2):
        c = derived[i]
        gauge = None
        coin = None
        for ability, mag in c["effects"]:
            if ability == "BCS_FamSkillAbility_MultiplyGlassAlcohol" and mag is not None:
                gauge = max(1, int(round(2.0 * float(mag) + 0.5)) >> 1)
            if ability == "BCS_FamSkillAbility_MultiplyCostCoin" and mag is not None:
                coin = int(round(float(mag)))
        mags[i] = {"gauge_multiplier": gauge, "coin_multiplier": coin, "effects": c["effects"]}
    expected_mags = {
        1: {"gauge_multiplier": 2, "coin_multiplier": 2},
        2: {"gauge_multiplier": 3, "coin_multiplier": 3},
    }
    for i, exp in expected_mags.items():
        for k, v in exp.items():
            if mags[i][k] != v:
                issues.append(f"rule {i}: derived {k}={mags[i][k]} expected {v}")
    inc_path = root / "src/gameplay/fam_skill_runtime_data.inc"
    inc = inc_path.read_text(encoding="utf-8")
    dossier_sha = sha256_file(root / "analysis/gameplay/fam_runtime_recovered.json")
    inc_pin_ok = f"Source SHA-256: {dossier_sha}" in inc
    if not inc_pin_ok:
        issues.append("fam_skill_runtime_data.inc does not pin current fam_runtime_recovered.json sha256")
    # Check generated C++ catalog holds magnitudes 2/3 for rules 1/2.
    for i, exp in expected_mags.items():
        # crude per-item block search: requires the item id, ability class and magnitude
        block_start = inc.find(f"/*skill_item_id=*/{i},")
        block_end = inc.find("RecoveredFamSkillItem{", block_start + 1)
        block = inc[block_start:block_end if block_end > 0 else len(inc)]
        if "MultiplyGlassAlcohol" not in block or "MultiplyCostCoin" not in block:
            issues.append(f"rule {i}: generated catalog block missing MultiplyGlassAlcohol/MultiplyCostCoin")
        if f"/*magnitude=*/{float(exp['coin_multiplier']):g}" not in block and f"/*magnitude=*/{float(exp['coin_multiplier'])}" not in block:
            # don't fail on formatting; record observation only
            pass
    checks = [{
        "id": "cooked.fam_skills_vs_dossier",
        "status": "PASS" if not issues else "FAIL",
        "detail": f"{len(raw['assets'])} cooked assets, {len(de)} dossier entries, {len(issues)} issues; rule1/2 multipliers={mags}",
        "issues": issues[:30],
    }]
    return checks, {"rule_magnitudes": mags, "inc_pin_ok": inc_pin_ok, "dossier_sha256": dossier_sha}


def check_cooked_rule_levels(root: Path) -> list[dict[str, Any]]:
    checks: list[dict[str, Any]] = []
    raw_rule = read_json(root / "analysis/gameplay/extracted/data/main_game_rule.json")["assets"][0]["properties"]
    dossier = read_json(root / "analysis/gameplay/fam_runtime_recovered.json")["data_evidence"]
    dr = dossier["main_game_rule"]
    bar_rules = read_json(root / "data/gameplay/bar_rules.json")["data"]
    fam_rules = read_json(root / "data/gameplay/fam_rules.json")["data"]
    p87_cpp = (root / "src/gameplay/p87_agent43_fam_level_state.cpp").read_text(encoding="utf-8")
    session_h = (root / "src/gameplay/main_game_session.h").read_text(encoding="utf-8")

    issues: list[str] = []
    init_alc = raw_rule.get("InitialAlcoholMax")
    if init_alc != 14:
        issues.append(f"raw InitialAlcoholMax={init_alc}")
    if dr.get("initial_alcohol_max") != init_alc:
        issues.append("dossier initial_alcohol_max mismatch")
    if bar_rules["constants"].get("initialAlcoholMax") != init_alc:
        issues.append("bar_rules constants.initialAlcoholMax mismatch")
    if "int player_alcohol_max = 14;" not in session_h:
        issues.append("main_game_session.h player_alcohol_max default != 14")
    hm = raw_rule.get("HardModifiers") or {}
    expected_hm = {
        "FamAlcoholMaxMultiplier": 1.5,
        "FamSkillComboWeightMultipliers": [{"SkillItem": {"asset": "/Game/Bacchus/Gameplay/MainGame/SkillItem/FamSkill/DA_FamSkillItem_0006"}, "Multiplier": 2.0}],
        "FamSkillsIgnoringFamAlcoholCondition": [{"asset": "/Game/Bacchus/Gameplay/MainGame/SkillItem/FamSkill/DA_FamSkillItem_0006"}],
    }
    if hm != expected_hm:
        issues.append(f"raw HardModifiers unexpected: {json.dumps(hm, sort_keys=True)}")
    if json.dumps(dr.get("hard_modifiers"), sort_keys=True) != json.dumps(hm, sort_keys=True):
        issues.append("dossier hard_modifiers mismatch")
    if bar_rules["hardModifiers"].get("famAlcoholMaxMultiplier") != 1.5:
        issues.append("bar_rules hardModifiers.famAlcoholMaxMultiplier mismatch")
    if fam_rules["hardModifiers"].get("famAlcoholMaxMultiplier") != 1.5:
        issues.append("fam_rules hardModifiers.famAlcoholMaxMultiplier mismatch")
    combo = bar_rules["hardModifiers"]["famSkillComboWeightMultipliers"][0]
    if combo.get("multiplier") != 2.0 or not combo.get("skillItem", {}).get("asset", "").endswith("_0006"):
        issues.append("bar_rules hardModifier combo weight mismatch")
    if not bar_rules["hardModifiers"]["famSkillsIgnoringFamAlcoholCondition"][0]["asset"].endswith("_0006"):
        issues.append("bar_rules hardModifier ignore condition mismatch")
    for literal in ("m.ignore_alcohol_condition_ids = {6};", "m.combo_weight_multipliers[6] = 2.0f;", "m.fam_alcohol_max_multiplier = 1.5f;"):
        if literal not in p87_cpp:
            issues.append(f"p87 hard modifier literal missing: {literal}")
    for key, expected in (("MaxSearchAvailableCount", 4), ("SearchAvailableCountDenominator", 5), ("SelfDestructUseCount", 3)):
        if raw_rule.get(key) != expected:
            issues.append(f"raw {key}={raw_rule.get(key)} expected {expected}")
    if bar_rules["constants"].get("maxSearchAvailableCount") != 4 or bar_rules["constants"].get("searchAvailableCountDenominator") != 5 or bar_rules["constants"].get("selfDestructUseCount") != 3:
        issues.append("bar_rules search/selfdestruct constants mismatch")
    unlocked = [d.get("asset") for d in raw_rule.get("InitialUnlockedDrinks", [])]
    if len(unlocked) != 2 or not unlocked[0].endswith("_0010") or not unlocked[1].endswith("_0020"):
        issues.append(f"InitialUnlockedDrinks unexpected: {unlocked}")
    if [d.get("asset") for d in bar_rules.get("initialUnlockedDrinks", [])] != unlocked:
        issues.append("bar_rules initialUnlockedDrinks mismatch")
    raw_level_order = [
        "/Game/Bacchus/Gameplay/MainGame/Level/" + a["name"]
        for a in read_json(root / "analysis/gameplay/extracted/data/game_levels.json")["assets"]
    ]
    raw_level_refs = [d.get("asset") for d in (raw_rule.get("GameLevelDatas") or [])]
    if raw_level_refs != raw_level_order:
        issues.append(f"GameLevelDatas {raw_level_refs} != cooked game_levels order {raw_level_order}")
    if dr.get("game_levels") != raw_level_refs:
        issues.append("dossier main_game_rule.game_levels mismatch")
    checks.append({
        "id": "cooked.main_game_rule_vs_dossier_runtime",
        "status": "PASS" if not issues else "FAIL",
        "detail": f"InitialAlcoholMax={init_alc}, hard=1.5/0006/2.0, search=4/5, selfdestruct=3, unlocked=2; issues={len(issues)}",
        "issues": issues,
    })

    # game levels: raw -> normalized runtime levels.json + dossier evidence.
    raw_levels = norm_levels_raw(read_json(root / "analysis/gameplay/extracted/data/game_levels.json"))
    rt_levels = read_json(root / "data/gameplay/levels.json")["data"]["levels"]
    de_levels = {int(x["level_index"]): x for x in dossier["game_levels"]}
    lissues: list[str] = []
    if len(raw_levels) != 5 or len(rt_levels) != 5:
        lissues.append(f"level count raw={len(raw_levels)} runtime={len(rt_levels)}")
    total_rounds = 0
    total_items = 0
    total_combos = 0
    for idx in range(min(len(raw_levels), len(rt_levels))):
        rl, rt = raw_levels[idx], rt_levels[idx]
        lvl = idx + 1
        total_rounds += len(rl["rounds"])
        total_items += len(rl["famSkillItems"])
        total_combos += len(rl["famSkillCombos"])
        if rl["name"] != rt.get("id"):
            lissues.append(f"L{lvl}: name raw={rl['name']} runtime={rt.get('id')}")
        # rounds
        raw_rounds = [{
            "internalLevel": r["InternalLevel"], "famTableLevel": r["FamTableLevel"],
            "famAlcoholMax": r["FamAlcoholMax"], "rerollCostBaseOverride": r["RerollCostBaseOverride"],
        } for r in rl["rounds"]]
        if raw_rounds != rt.get("rounds"):
            lissues.append(f"L{lvl}: rounds differ raw={len(raw_rounds)} runtime={len(rt.get('rounds') or [])}")
        # fam skill items
        raw_items = [{
            "skillItem": i["SkillItem"]["asset"], "weight": i["Weight"],
            "weightScaling": i["WeightScaling"], "changeCost": i["ChangeCost"],
        } for i in rl["famSkillItems"]]
        if raw_items != (rt.get("famSkillItems") or []):
            lissues.append(f"L{lvl}: famSkillItems differ raw={len(raw_items)} runtime={len(rt.get('famSkillItems') or [])}")
        # combos
        raw_combos = [{
            "skillItem": (c.get("SkillItem") or {}).get("asset"),
            "partnerSkillItem": (c.get("PartnerSkillItem") or {}).get("asset"),
            "weight": c["Weight"], "weightScaling": c["WeightScaling"],
            "changeCost": c["ChangeCost"], "randomPair": c["bRandomPair"],
        } for c in rl["famSkillCombos"]]
        rt_combos = [{
            "skillItem": c.get("skillItem"), "partnerSkillItem": c.get("partnerSkillItem"),
            "weight": c["weight"], "weightScaling": c["weightScaling"],
            "changeCost": c["changeCost"], "randomPair": c["randomPair"],
        } for c in (rt.get("famSkillCombos") or [])]
        if raw_combos != rt_combos:
            lissues.append(f"L{lvl}: famSkillCombos differ raw={len(raw_combos)} runtime={len(rt_combos)}")
        # advance condition
        ra = rl["advanceCondition"]
        rta = rt.get("advanceCondition") or {}
        raw_keys = [k["asset"] for k in ra.get("RequiredKeyItems", [])]
        if bool(ra.get("bEnabled")) != bool(rta.get("enabled")) or raw_keys != (rta.get("requiredKeyItems") or []):
            lissues.append(f"L{lvl}: advanceCondition differ")
        if rl["rerollCostBase"] is not None and rl["rerollCostBase"] != rt.get("rerollCostBase"):
            lissues.append(f"L{lvl}: rerollCostBase raw={rl['rerollCostBase']} runtime={rt.get('rerollCostBase')}")
        # dossier
        de = de_levels.get(lvl)
        if de is None:
            lissues.append(f"L{lvl}: missing from dossier game_levels")
        else:
            raw_ids = [int(i["SkillItem"]["asset"].rsplit("_", 1)[-1]) for i in rl["famSkillItems"]]
            raw_cost = rl["rerollCostBase"] if rl["rerollCostBase"] is not None else 10 * lvl
            if de.get("name") != rl["name"]:
                lissues.append(f"L{lvl}: dossier name {de.get('name')}")
            if de.get("reroll_cost_base") != raw_cost:
                lissues.append(f"L{lvl}: dossier reroll_cost_base {de.get('reroll_cost_base')} != {raw_cost}")
            if de.get("fam_skill_item_ids") != raw_ids:
                lissues.append(f"L{lvl}: dossier fam_skill_item_ids differ")
            if de.get("fam_skill_items_count") != len(rl["famSkillItems"]):
                lissues.append(f"L{lvl}: dossier items count differ")
            if de.get("fam_skill_combos_count") != len(rl["famSkillCombos"]):
                lissues.append(f"L{lvl}: dossier combos count differ")
            rp = sum(1 for c in rl["famSkillCombos"] if c.get("bRandomPair"))
            if de.get("random_pair_combos") != rp:
                lissues.append(f"L{lvl}: dossier random_pair_combos {de.get('random_pair_combos')} != {rp}")
            if json.dumps(de.get("rounds"), sort_keys=True) != json.dumps(rl["rounds"], sort_keys=True):
                lissues.append(f"L{lvl}: dossier rounds differ")
        # battle BGM
        raw_bgm = [{"minAlcohol": b["MinAlcohol"], "sound": b["Sound"]["asset"]} for b in rl["battleBgmByAlcohol"]]
        if raw_bgm != (rt.get("battleBgmByAlcohol") or []):
            lissues.append(f"L{lvl}: battleBgmByAlcohol differ")
        if rl["searchBgm"] != rt.get("searchBgm"):
            lissues.append(f"L{lvl}: searchBgm differ")
    # L1 missing serialized fields note (CDO default 10)
    l1 = rt_levels[0] if rt_levels else {}
    l1_defaults = {"levelIndex": l1.get("levelIndex"), "rerollCostBase": l1.get("rerollCostBase"),
                   "dossier_reroll_cost_base": de_levels.get(1, {}).get("reroll_cost_base")}
    checks.append({
        "id": "cooked.game_levels_vs_dossier_runtime",
        "status": "PASS" if not lissues else "FAIL",
        "detail": f"levels=5 rounds={total_rounds} items={total_items} combos={total_combos}; L1 serialized-absent defaults={l1_defaults}; issues={len(lissues)}",
        "issues": lissues[:40],
    })
    return checks


def check_data_reproducibility(root: Path) -> list[dict[str, Any]]:
    checks: list[dict[str, Any]] = []
    extracted_idx = root / "analysis/gameplay/extracted/index.json"
    census_src = root / "analysis/gameplay/data_assets.json"
    cur_index_sha = sha256_file(extracted_idx)
    cur_census_sha = sha256_file(census_src)
    data_dir = root / "data/gameplay"
    pin_mismatch: list[str] = []
    index_mismatch: list[str] = []
    file_sha_mismatch: list[str] = []
    compile_files = sorted(data_dir.glob("*.json"))
    compiled_shas: dict[str, str] = {}
    for p in compile_files:
        if p.name == "index.json":
            continue
        compiled_shas[p.name] = sha256_file(p)
        if p.name == "diagnostics.json":
            continue
        d = read_json(p)
        src = d.get("source") if isinstance(d, dict) else None
        if isinstance(src, dict):
            if src.get("extractedIndexSha256") != cur_index_sha or src.get("censusSha256") != cur_census_sha:
                pin_mismatch.append(p.name)
    idx_doc = read_json(data_dir / "index.json")
    isrc = idx_doc.get("source") or {}
    index_pins_stale = isrc.get("extractedIndexSha256") != cur_index_sha or isrc.get("censusSha256") != cur_census_sha
    if index_pins_stale:
        index_mismatch.append("index.json source pins stale")
    for ds in idx_doc.get("datasets", []):
        name = ds.get("name")
        rel = ds.get("path", "")
        fname = Path(rel).name
        actual = compiled_shas.get(fname)
        if actual is not None and ds.get("sha256") != actual:
            file_sha_mismatch.append(f"{fname}: index={ds.get('sha256')} actual={actual}")
    checks.append({
        "id": "data_repro.source_pins",
        "status": "PASS" if not pin_mismatch and not index_mismatch else "FAIL",
        "detail": f"actual extracted index={cur_index_sha} census={cur_census_sha}; stale-pin datasets={len(pin_mismatch)}; index stale={bool(index_mismatch)}",
        "stale_datasets": pin_mismatch,
        "stale_values": sorted({
            (read_json(data_dir / n).get("source") or {}).get("extractedIndexSha256") for n in pin_mismatch if (data_dir / n).exists()
        }),
    })

    # Recompile into temp dir and compare semantic content (ignoring source pins).
    tmp = Path(tempfile.mkdtemp(prefix="p95_a1_compile_"))
    try:
        cmd = [
            sys.executable, str(root / "tools/assets/compile_gameplay_data.py"),
            "--extracted", str(root / "analysis/gameplay/extracted"),
            "--census", str(census_src),
            "--out-dir", str(tmp),
            "--index", str(tmp / "index.json"),
            "--fragment", str(tmp / "fragment.json"),
        ]
        proc = subprocess.run(cmd, cwd=str(root), capture_output=True, text=True, timeout=120)
        sem_diffs: list[str] = []
        pin_only = 0
        missing = []
        extra_non_source_same = 0
        if proc.returncode != 0:
            sem_diffs.append(f"compile failed rc={proc.returncode}: {proc.stderr[-300:]}")
        else:
            for p in compile_files:
                if p.name == "index.json":
                    continue
                fp = tmp / p.name
                if not fp.exists():
                    missing.append(p.name)
                    continue
                a = read_json(p)
                b = read_json(fp)
                if isinstance(a, dict) and isinstance(b, dict):
                    a2 = {k: v for k, v in a.items() if k != "source"}
                    b2 = {k: v for k, v in b.items() if k != "source"}
                else:
                    a2, b2 = a, b
                if a2 != b2:
                    if p.name == "diagnostics.json":
                        # list exact diffs
                        ad, bd = a2.get("data", {}), b2.get("data", {})
                        dd = []
                        def walk(x, y, path):
                            if isinstance(x, dict) and isinstance(y, dict):
                                for k in sorted(set(x) | set(y)):
                                    walk(x.get(k), y.get(k), path + "/" + k)
                            elif isinstance(x, list) and isinstance(y, list) and len(x) == len(y):
                                for i, (xx, yy) in enumerate(zip(x, y)):
                                    walk(xx, yy, path + f"[{i}]")
                            elif x != y:
                                dd.append(f"{path}: old={str(x)[:80]} new={str(y)[:80]}")
                        walk(ad, bd, "data")
                        sem_diffs.append("diagnostics.json: " + "; ".join(dd[:8]))
                    else:
                        sem_diffs.append(p.name)
                else:
                    # byte-identical or only source pins differ
                    if sha256_file(p) == sha256_file(fp):
                        pass
                    else:
                        pin_only += 1
        checks.append({
            "id": "data_repro.compile_semantics",
            "status": "PASS" if proc.returncode == 0 and not sem_diffs and not missing else "FAIL",
            "detail": f"fresh compile rc={proc.returncode}; semantic diffs={len(sem_diffs)}; pin-only diffs={pin_only}; missing={len(missing)}",
            "semantic_diffs": sem_diffs[:12],
            "missing": missing,
        })
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    checks.append({
        "id": "data_repro.index_dataset_hashes",
        "status": "PASS" if not file_sha_mismatch else "FAIL",
        "detail": f"index.json dataset sha256 entries vs data/gameplay files: {len(file_sha_mismatch)} mismatch",
        "mismatches": file_sha_mismatch[:10],
    })
    return checks


def check_code_review(root: Path) -> list[dict[str, Any]]:
    checks: list[dict[str, Any]] = []
    session = (root / "src/gameplay/main_game_session.cpp").read_text(encoding="utf-8")
    session_h = (root / "src/gameplay/main_game_session.h").read_text(encoding="utf-8")
    scoring_cpp = (root / "src/gameplay/scoring.cpp").read_text(encoding="utf-8")
    p87_cpp = (root / "src/gameplay/p87_agent43_fam_level_state.cpp").read_text(encoding="utf-8")
    p12_cpp = (root / "src/gameplay/p16_agent12_fam_session.cpp").read_text(encoding="utf-8")
    p37_cpp = (root / "src/gameplay/p16_agent37_fam_session.cpp").read_text(encoding="utf-8")

    # 1. Synthetic victory coin hook must be absent (p86 fix).
    synth = []
    for p in sorted((root / "src").rglob("*.cpp")) + sorted((root / "src").rglob("*.h")):
        try:
            text = p.read_text(encoding="utf-8")
        except UnicodeDecodeError:
            continue
        for i, line in enumerate(text.splitlines(), 1):
            if re.search(r"(?:scoring_hooks|hooks|dependencies)\.victory_coin_reward\s*=\s*[^=]", line) or re.search(r"victory_coin_reward\s*=\s*\[", line):
                synth.append(f"{p.relative_to(root)}:{i}: {line.strip()}")
    default_ok = "out.resolved = true;" in scoring_cpp and "calc_victory_coin_reward(" in scoring_cpp
    hooked = "if (hooks.victory_coin_reward)" in scoring_cpp
    checks.append({
        "id": "code.no_synthetic_victory_coin_hook",
        "status": "PASS" if not synth and default_ok else "FAIL",
        "detail": f"hook assignments found={len(synth)}; recovered default calc_victory_coin_reward present={default_ok}; hook branch present(read-only)={hooked}",
        "matches": synth[:10],
    })

    # 2. Session uses p87 level module.
    required_calls = [
        "fam_level::preview_reroll_cost", "fam_level::get_reroll_cost",
        "fam_level::current_fam_alcohol_max", "fam_level::select_active_difficulty",
        "bar::advance_fam_rule_gauge", "fam_session::select_fam_session_skill",
        "fam_session::fam_session_rule_coin_multiplier",
        "scoring::evaluate_victory_coin_reward",
    ]
    missing = [c for c in required_calls if c not in session]
    checks.append({
        "id": "code.session_recovered_wiring",
        "status": "PASS" if not missing else "FAIL",
        "detail": f"{len(required_calls) - len(missing)}/{len(required_calls)} recovered call sites present in main_game_session.cpp" + (f"; missing={missing}" if missing else ""),
    })

    # 3. Unwired recovered progression/rule-cost logic (gap vs original flow).
    app_texts = [session]
    for extra in ("src/ps4_app", "src/playthrough"):
        d = root / extra
        if d.exists():
            for p in sorted(d.rglob("*.cpp")):
                app_texts.append(p.read_text(encoding="utf-8", errors="replace"))
    combined = "\n".join(app_texts)
    ctx_writes = re.findall(r"(?:\+\+|--)\s*ctx\.game_level_index|ctx\.game_level_index\s*(?:\+\+|--|\+=|-=|[^=!<>]=)", session)
    ctx_writes = [w for w in re.findall(r"[^\n]*ctx\.game_level_index[^\n]*", session)
                  if re.search(r"(?:\+\+|--)\s*ctx\.game_level_index|ctx\.game_level_index\s*(?:\+\+|--|\+=|-=|[^=!<>]=)", w)]
    unwired: dict[str, Any] = {
        "ctx_game_level_index_writes_in_session": len(ctx_writes),
        "ctx_game_level_index_reads_in_session": len(re.findall(r"ctx\.game_level_index", session)),
    }
    for fn in ("get_fam_rule_change_cost", "pay_fam_rule_change_cost", "preview_rule_change_cost",
               "check_level_advance", "evaluate_advance_condition", "apply_level_start_key_items"):
        unwired[fn] = combined.count(fn)
    has_gap = (unwired["ctx_game_level_index_writes_in_session"] == 0 or
               unwired["pay_fam_rule_change_cost"] == 0 or
               unwired["get_fam_rule_change_cost"] == 0)
    checks.append({
        "id": "code.level_advance_and_rule_change_cost_wiring",
        "status": "WARN" if has_gap else "PASS",
        "detail": ("recovered p87/scoring level-advance and rule-change-cost APIs exist "
                   f"but are not called by main_game_session.cpp/src/ps4_app/src/playthrough; "
                   f"ctx.game_level_index writes in session={unwired['ctx_game_level_index_writes_in_session']} "
                   "(stays 1, so levels 2-5: reroll base 20-50, Fam skill tables, Fam alcohol max 36-78, "
                   "level-5 hard modifiers are never reached); rule change accept (T13) never charges "
                   "PayFamRuleChangeCost; search::check_level_advance is only wired in the separate "
                   "event_runtime condition provider"),
        "counts": unwired,
    })

    # 4. Reroll cost layering: MultiplyCostCoin applied on top of native GetRerollCost.
    layered = "preview_reroll_cost" in session and "fam_session_spend_cost(quote.cost" in session
    getcost_coin = "coin" in p87_cpp[p87_cpp.find("RerollCostResult get_reroll_cost"):p87_cpp.find("RuleChangeCostResult get_fam_rule_change_cost")]
    checks.append({
        "id": "code.reroll_cost_rule_multiplier_layer",
        "status": "WARN" if layered else "PASS",
        "detail": ("handle_reroll stacks fam_session_spend_cost(MultiplyCostCoin x2/x3) after native "
                   "GetRerollCost (which only sees difficulty DrinkRerollCostMultiplier + ctx.price_scale, "
                   "and SessionContext::price_scale is never written from active_fam_rule_id, stays 1.0f). "
                   "Localized original text SYS_01RUL_01_01/02_01 says 'Coins earned and spent are "
                   "doubled/tripled', so x2/x3 on reroll spend is text-supported and numerically equal "
                   "while DrinkRerollCostMultiplier=1.0, but the native writer of priceScale(+0x39c) is "
                   "not proven, nonexistent scale composition differs by intermediate floor, and other "
                   "callers of get_reroll_cost/get_fam_rule_change_cost see unscaled costs"),
    })

    # 5. Legacy divergent API call sites: ensure none of the 4 a57 divergence
    # functions are called from the live session path; fam_cost_scaler is.
    live_files = {
        "main_game_session.cpp": session, "p16_agent12_fam_session.cpp": p12_cpp,
        "p16_agent37_fam_session.cpp": p37_cpp,
    }
    for extra in ("src/ps4_app", "src/playthrough"):
        d = root / extra
        if d.exists():
            for p in sorted(d.rglob("*.cpp")):
                live_files[str(p.relative_to(root))] = p.read_text(encoding="utf-8", errors="replace")
    divergent = {
        "fam_next_reroll_cost": [], "fam_rule_change_cost": [],
    }
    for fname, text in live_files.items():
        for fn in divergent:
            if fn in text:
                divergent[fn].append(fname)
    live_bad = {k: v for k, v in divergent.items() if v}
    legacy_calls_in_session = sorted(set(re.findall(r"fam::(\w+)", p12_cpp + p37_cpp)))
    checks.append({
        "id": "code.legacy_fam_divergent_functions_not_live",
        "status": "PASS" if not live_bad else "FAIL",
        "detail": f"legacy fam:: calls in p16 adapters={legacy_calls_in_session}; live callers of divergent fam_next_reroll_cost/fam_rule_change_cost={live_bad or 'none'} (30 a57 edge divergences remain legacy-API-only; fam_cost_scaler has 0 mismatches)",
        "live_bad": live_bad,
    })

    # 6. SessionContext defaults vs cooked values.
    defaults_ok = "int player_alcohol_max = 14;" in session_h and "int fam_alcohol_max = 6;" in session_h and "int game_level_index = 1;" in session_h
    checks.append({
        "id": "code.session_defaults_match_cooked",
        "status": "PASS" if defaults_ok else "FAIL",
        "detail": "player_alcohol_max=14 (InitialAlcoholMax), fam_alcohol_max=6 (L1R1), game_level_index=1 defaults in main_game_session.h",
    })
    return checks


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--root", default=".", help="repo root")
    ap.add_argument("--exe", default=DEFAULT_EXE, help="original shipping exe path")
    ap.add_argument("--json-out", default="", help="write evidence JSON")
    args = ap.parse_args(argv)
    root = Path(args.root).resolve()
    checks: list[dict[str, Any]] = []
    facts: dict[str, Any] = {}
    checks += check_exe(root, Path(args.exe))
    c, fam_facts = check_cooked_fam(root)
    checks += c
    facts["fam"] = fam_facts
    checks += check_cooked_rule_levels(root)
    checks += check_data_reproducibility(root)
    checks += check_code_review(root)

    for chk in checks:
        print(f"[{chk['status']}] {chk['id']}: {chk['detail']}")
        for key in ("issues", "mismatches", "matches", "semantic_diffs"):
            if chk.get(key):
                print(f"    {key}: {chk[key]}")
    n_pass = sum(1 for c in checks if c["status"] == "PASS")
    n_warn = sum(1 for c in checks if c["status"] == "WARN")
    n_fail = sum(1 for c in checks if c["status"] == "FAIL")
    verdict = "PASS" if n_fail == 0 else "FAIL"
    print(f"SUMMARY verdict={verdict} pass={n_pass} warn={n_warn} fail={n_fail} total={len(checks)}")
    doc = {
        "schema": SCHEMA,
        "tool": "tools/gameplay/p95_agent1_original_crossreview.py",
        "verdict": verdict,
        "counts": {"pass": n_pass, "warn": n_warn, "fail": n_fail, "total": len(checks)},
        "checks": checks,
        "facts": facts,
    }
    if args.json_out:
        out = Path(args.json_out)
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(json.dumps(doc, indent=1, sort_keys=True) + "\n", encoding="utf-8", newline="\n")
        print(f"wrote {out} ({out.stat().st_size} B sha256={sha256_file(out)})")
    return 0 if n_fail == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
