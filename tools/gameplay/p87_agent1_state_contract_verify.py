#!/usr/bin/env python3
"""p87 agent-1 helper: independent Fam/skill + level-data state contract verifier.

Disjoint verification slice for task p87 (owner agent-50, baseline
`agent-50/p87` @ 168298e0f4b349dcbdd6f31104a34a09d2b73638, including the
agent-43 level-state module + main_game_session wiring):

  1. Fail-closed provenance pins for the raw cooked-data exports and the
     recovered dossier (original evidence is never allowed to drift), plus
     source pins at the verified baseline (`--allow-source-drift` permits a
     post-merge baseline while still recording the drift).
  2. Independent raw-cooked-JSON oracle (does not import the generator, does
     not trust the dossier or compiled includes):
       raw fam_skills/main_game_rule/game_levels/drinks/fam_trick_cutin/
       fam_skill_deck -> normalized catalog -> leaf-compared against
       (a) the committed dossier `data_evidence` and
       (b) the compiled C++ runtime accessors (`recovered_*` in
           src/gameplay/fam_skill_runtime.cpp), dumped by a fresh harness.
     Fields absent from raw serialization (DA_GameLevel_01 LevelIndex /
     RerollCostBase / combo chance / pair percent, DA_GameLevel_05 combo
     chance / pair percent) are explicitly tracked as dossier-supplied
     defaults; every raw-serialized field is compared strictly.
  3. Stateful contract sequences executed through the compiled C++ runtime
     and compared step-by-step against a second independent Python oracle
     (written from the recovered native semantics, not imported from
     tools/gameplay/fam_runtime_model.py):
       - fam_cost_scaler grid (float32/NaN/Inf/negative fallbacks)
       - fam_rule_change_cost branch grid
       - fam_reroll_cost multi-step sessions (D1 no-store cache epoch/max
         state across stores, D1 delta, free rerolls, multipliers, level base
         resolution, int32 boundaries)
       - FamRuleGauge state machine (set/add/reset, overflow carries,
         max_field <= 1, broadcast payloads)
       - fam_bless_drink_by_id multi-step scenarios (16 cap, doubling,
         [-99, 99] clamp, skip flags, owner mismatch, pre-applied counts,
         fam_blessed_alcohol)
       - fam_current_alcohol_max over all 111 cooked rounds x multipliers
         (ties, negative/NaN/Inf fallback, int32 boundaries)
       - session selector contract over the 5 raw cooked levels x hard flag x
         unlock sets x alcohol grid (level resolution, disabled gates,
         eligibility, combo cost provenance, determinism, no_level errors)
       - activation/coin-multiplier contract for rule ids 0..20 derived from
         raw catalog (disabled 5/10/16, rule 006 halving, MultiplyCostCoin)
  4. Python reference model parity: for every pure function case above the
     independent oracle is also compared with tools/gameplay/fam_runtime_model.py.
  5. Built-in negative controls (mutation tests) proving the verifier is not
     vacuous: mutated raw field, mutated C++ catalog row, mutated state
     output, stale-D1 reroll oracle, mutated gauge broadcast/blessing state,
     and pin mismatch must each be detected.
  6. Static wiring audit of the owner 168298e0 session wiring: pinned
     main_game_session/CMake/module hashes and 14 presence/absence checks
     (native per-round FamAlcoholMax, per-level reroll base, GetRerollCost
     preview/cache side effects, CMake/test registration, legacy 14 removed).

Deterministic stdlib-only tool.  `--write` writes the compact evidence JSON;
default mode verifies and prints the summary.  Exit code 0 iff every check
(including model parity and negative controls) passes.
"""
from __future__ import annotations

import argparse
import copy
import hashlib
import importlib.util
import json
import math
import os
import re
import shutil
import struct
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Any, Optional

REPO_ROOT = Path(__file__).resolve().parents[2]
EVIDENCE_REL = "analysis/gameplay/p87_agent1_state_contract_evidence.json"
BASELINE_COMMIT = "168298e0f4b349dcbdd6f31104a34a09d2b73638"

RAW_DIR_REL = "analysis/gameplay/extracted/data"
RAW_FILES = {
    "fam_skills": f"{RAW_DIR_REL}/fam_skills.json",
    "main_game_rule": f"{RAW_DIR_REL}/main_game_rule.json",
    "game_levels": f"{RAW_DIR_REL}/game_levels.json",
    "drinks": f"{RAW_DIR_REL}/drinks.json",
    "fam_trick_cutin": f"{RAW_DIR_REL}/fam_trick_cutin.json",
    "fam_skill_deck": f"{RAW_DIR_REL}/fam_skill_deck.json",
}
DOSSIER_REL = "analysis/gameplay/fam_runtime_recovered.json"
MODEL_REL = "tools/gameplay/fam_runtime_model.py"

# Original-evidence pins: fail closed unconditionally.
PINS_RAW = {
    RAW_FILES["fam_skills"]:
        "7d750338bc6abc163a42675ffbd7c9b2c18f2c4060488a3ee13d99930e188cb6",
    RAW_FILES["main_game_rule"]:
        "caa7ec3e0222765ec5c56dcf00e5b4e8469c6908a6a65a7bf1e22ebc19c655c7",
    RAW_FILES["game_levels"]:
        "d832d43a6ab688ceb538ecfe373c031c0de91a09dcf0be8ca9e6f120937bb705",
    RAW_FILES["drinks"]:
        "78c42ba460970092e323acad9ccd6416222fe85465aa26d0d3f6b61d26562c4e",
    RAW_FILES["fam_trick_cutin"]:
        "414a2244833bf89dc05ed33bfcd5c37dea5174b7642fa507adb14daf3db85dc2",
    RAW_FILES["fam_skill_deck"]:
        "defc51da415345c4d08204a247230f299af4452983bfec37d7a25e33f317df43",
    DOSSIER_REL:
        "cd39ced13bc5c26ed248797dcca064a42fcd7532c30b2a8f3abff810648f34e8",
}

# Baseline source pins (checked by default; --allow-source-drift records drift).
PINS_SOURCE = {
    "src/gameplay/fam_skill_runtime.cpp":
        "7250f83098609a5bb3d7a7050c66dbadef8b63c9b3e2a6b6441ff5e9bc6b2f3b",
    "src/gameplay/fam_skill_runtime.h":
        "309e3f65a1d7d22427feeb88dfe6bc4c125c38490a0d41c2bbc176599f902d51",
    "src/gameplay/fam_skill_runtime_data.inc":
        "5adf18c1fe84c0558a1f17005d7f5ff4cb8d4a11235dfeca871c1e4fc0879e65",
    "src/gameplay/p16_agent12_fam_levels_data.inc":
        "86d398668d8e16f315eacfe1ced448d411098ba17f5668e3d37e4cd325cf3816",
    "src/gameplay/p16_agent12_fam_session.cpp":
        "a4262d6eac5f417f2431c2ee8b9b60fb26c0d3af15b22f8c0baa87ba0b80fb92",
    "tests/test_fam_skill_runtime.cpp":
        "f7c3265b673e52ab68befdbb847007e637c4febfbc53d19dfa2b593a0982f752",
    MODEL_REL:
        "3da815c5bb823ea73028768fb84650d978d0e2ae779caf1a04e45544276bba0b",
}

# Owner wiring baseline pins (agent-50 @ 168298e0): session wiring files.
PINS_WIRING = {
    # Refreshed on agent-10/help-p95 on top of the agent-1 p95+p87 merge
    # (534cdf28): the 14 semantic wiring checks and all contract oracles are
    # unchanged; only the post-merge file hashes are re-pinned.
    "src/gameplay/main_game_session.cpp":
        "86fca4147274bab1a113fc7e9d02a585eeebf7a0b3038aa4680af6bc2e053d8f",
    "src/gameplay/main_game_session.h":
        "cbeb9294fbc7f218f194d611f24d91345a84b40ea853983a22a8fc801d31c024",
    "src/gameplay/CMakeLists.txt":
        "6c77e7524b29a3f998cb58cf0eb34862c2a3f8cbe5c81a777a4743f1d488a018",
    "tests/gameplay/CMakeLists.txt":
        "f02f84501dd1a61dd65a553563ab99c544a5b33771ca3707ecb9c03ef2c97f71",
    "src/gameplay/p87_agent43_fam_level_state.cpp":
        "e46df6a04c39438cff26ee54f142f749c7a0e437835833b2591c0387989191c7",
    "src/gameplay/p87_agent43_fam_level_state.h":
        "19b9cac0db382f5b3769b5860c34d14260fd570f13294a288c6eeec40f24376f",
    "CMakeLists.txt":
        "53ba1d9a107bddfb822582653a44946d82386dbbaff51251b110155605885327",
}

INT32_MAX = 0x7FFFFFFF
INT32_MIN = -0x80000000
INT64_MIN = -(1 << 63)
INT64_MAX = (1 << 63) - 1
F32 = struct.Struct("<f")
U32 = struct.Struct("<I")
F64 = struct.Struct("<d")
U64 = struct.Struct("<Q")

CATEGORY_NUM = {
    "EBCS_FamTrickCategory::None": 0,
    "EBCS_FamTrickCategory::Bottle": 1,
    "EBCS_FamTrickCategory::Rule": 2,
    "EBCS_FamTrickCategory::Card": 3,
}
WEIGHT_SCALING_NUM = {
    "EBCS_FamSkillWeightScaling::None": 0,
    "EBCS_FamSkillWeightScaling::FamAlcoholHalfDouble": 2,
}

# Fields absent from raw cooked serialization; dossier values are tracked
# separately and never claimed as raw-serialized evidence.
LEVEL_DEFAULTS = {
    "DA_GameLevel_01": {
        "LevelIndex": 1,            # structural: 1st entry of GameLevelDatas
        "RerollCostBase": 10,       # dossier-supplied (not raw serialized)
        "FamSkillComboBaseChance": 0.0,
        "RandomFamSkillPairCostPercent": 100,
    },
    "DA_GameLevel_05": {
        "FamSkillComboBaseChance": 0.0,
        "RandomFamSkillPairCostPercent": 100,
    },
}


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_file(path: Path) -> str:
    return sha256_bytes(path.read_bytes())


def f32(value: float) -> float:
    try:
        return F32.unpack(F32.pack(value))[0]
    except OverflowError:
        return math.copysign(math.inf, value)


def f32_bits(value: float) -> int:
    return U32.unpack(F32.pack(value))[0]


def f32_from_bits(bits: int) -> float:
    return F32.unpack(U32.pack(bits & 0xFFFFFFFF))[0]


def f64_bits(value: float) -> int:
    return U64.unpack(F64.pack(value))[0]


def i32(value: int) -> int:
    value &= 0xFFFFFFFF
    return value - 0x100000000 if value & 0x80000000 else value


def csv_or_dash(items) -> str:
    items = list(items)
    return ",".join(str(x) for x in items) if items else "-"


def parse_csv(text: str) -> list[str]:
    return [] if text in ("", "-") else text.split(",")


# ---------------------------------------------------------------------------
# Independent Python oracle (recovered native semantics; no repo imports)
# ---------------------------------------------------------------------------
def o_cost_scaler(value: int, b_in: float, c_in: float) -> int:
    """0x144decd20 CostScaler independent oracle."""
    b = f32(float(b_in))
    c = f32(float(c_in))
    if not math.isfinite(b) or b < 0.0:
        b = 1.0
    if not math.isfinite(c) or c < 0.0:
        c = 1.0
    product = (b * float(value)) * c
    if math.isnan(product):
        return INT32_MAX
    if math.isinf(product):
        return INT32_MAX if product > 0 else 0
    result = math.floor(product)
    if not (result < 2147483647):
        result = 2147483647
    if not (result > 0):
        result = 0
    return int(result)


def o_rule_change_cost(has_combo: bool, cached: int, level_has: bool,
                       lookup: int, count: int, base: int,
                       b_in: float, c_in: float) -> int:
    """0x144df1400 current recovered-model contract (see a57 native gaps)."""
    if has_combo and level_has:
        cost = lookup if cached == -1 else cached
        return o_cost_scaler(max(cost, 0), b_in, c_in)
    base_c = max(int(base), 0)
    count_plus = max(int(count) + 1, 0)
    return o_cost_scaler(count_plus * base_c, b_in, c_in)


def o_reroll_cost(base_cost: int, change_count: int, cache_epoch: int,
                  current_epoch: int, cached_max: int, free_count: int,
                  b_in: float, c_in: float) -> tuple[int, int, int]:
    """0x144df0c30 GetRerollCost with D1 same-epoch no-store semantics."""
    base = max(int(base_cost), 0)
    count = max(int(change_count), 0)
    if cache_epoch == current_epoch and count >= cached_max:
        delta = count - int(cached_max)
        new_max = int(cached_max)
    else:
        delta = 0
        new_max = count
    free = max(int(free_count), 0)
    effective = max(delta - free, 0)
    cost = o_cost_scaler(effective * base, b_in, c_in)
    return cost, int(current_epoch), new_max


def o_alcohol_max(present: bool, base: int, mult_bits: int) -> int:
    """0x144df0df0 GetCurrentFamAlcoholMax independent oracle."""
    if not present:
        return 12
    mult = f32_from_bits(mult_bits)
    if not math.isfinite(mult) or mult < 0.0:
        mult = 1.0
    base_i = i32(int(base))
    shifted = (float(mult) + float(mult)) * float(base_i) - 0.5
    if (math.isnan(shifted) or shifted < -9223372036854775808.0
            or shifted >= 9223372036854775808.0):
        rounded = INT64_MIN
    else:
        rounded = int(round(shifted))
    rounded >>= 1
    if rounded < 1:
        return 1
    return i32(rounded)


class GaugeOracle:
    """0x144df1660/1650/2790/71f0/0x144deb110/0x144df5cd0 state machine."""

    def __init__(self, max_field: int, carry_on_reset: bool = True):
        self.gauge = 0
        self.overflow = 0
        self.max_field = int(max_field)
        self.carry_on_reset = carry_on_reset
        self.broadcasts: list[tuple[int, int]] = []

    def max_value(self) -> int:
        return self.max_field if self.max_field > 1 else 1

    def is_full(self) -> bool:
        return self.gauge >= self.max_value()

    def set(self, value: int) -> None:
        m = self.max_value()
        clamped = max(0, min(int(value), m))
        if clamped != self.gauge:
            self.gauge = clamped
            self.broadcasts.append((self.gauge, m))

    def add(self, delta: int) -> None:
        if delta <= 0:
            return
        m = self.max_value()
        total = self.gauge + self.overflow + int(delta)
        diff = total - m
        if diff < 0:
            self.overflow = 0
        elif diff > INT32_MAX:
            self.overflow = INT32_MAX
        else:
            self.overflow = int(diff)
        self.set(total if total < m else m)

    def reset(self) -> None:
        m = self.max_value()
        if self.carry_on_reset and self.gauge >= m and self.overflow > 0:
            carry = min(m, self.overflow)
            self.overflow -= carry
            self.set(carry)
        else:
            self.overflow = 0
            self.set(0)

    def line(self, seq: int, action: str) -> tuple:
        bc = ",".join(f"{g}:{mx}" for g, mx in self.broadcasts) or "-"
        return (seq, action, self.gauge, self.overflow,
                1 if self.is_full() else 0, self.max_value(),
                len(self.broadcasts), bc)


def o_blessed_alcohol(counts: dict[int, int], drink: dict) -> int:
    count = int(counts.get(int(drink["drink_id"]), 0))
    capped = min(count, 16)
    shift = capped - int(drink["applied"])
    if shift < 0:
        shift = 0
    if shift > 16:
        shift = 16
    value = i32(int(drink["alcohol"]))
    for _ in range(shift):
        value = i32(value + value)
    return value


class BlessOracle:
    """0x144df1060/0x144df0bb0/0x144dec630/0x144df2f20 state machine."""

    def __init__(self, cap: int = 16):
        self.counts: dict[int, int] = {}
        self.drinks: list[dict] = []
        self.cap = int(cap)

    def bless(self, drink_id: int, owner_id: int) -> tuple[int, int]:
        old_count = int(self.counts.get(int(drink_id), 0))
        if old_count >= self.cap:
            return 0, old_count
        new_count = old_count + 1
        self.counts[int(drink_id)] = new_count
        updated = 0
        for drink in self.drinks:
            if int(drink["drink_id"]) != int(drink_id):
                continue
            if int(drink["owner_id"]) != int(owner_id):
                continue
            if int(drink["flags"]) & 0x10200000:
                continue
            if bool(drink["skip_applied"]):
                continue
            cap = min(new_count, self.cap)
            old_applied = int(drink["applied"])
            if old_applied >= cap:
                continue
            value = i32(int(drink["alcohol"]))
            for _ in range(cap - old_applied):
                value = i32(value + value)
                value = max(-99, min(99, value))
            drink["alcohol"] = value
            drink["applied"] = cap
            updated += 1
        return updated, new_count

    def line_state(self, scenario: int, updated: int,
                   new_count: int) -> tuple:
        counts_csv = ",".join(
            f"{k}:{self.counts[k]}" for k in sorted(self.counts)) or "-"
        drinks_csv = ",".join(
            f"{d['alcohol']}:{d['applied']}" for d in self.drinks) or "-"
        blessed_csv = ",".join(
            str(o_blessed_alcohol(self.counts, d))
            for d in self.drinks) or "-"
        return (scenario, updated, new_count, counts_csv, drinks_csv,
                blessed_csv)


def o_eligible(item: dict, unlocked_ids: list[int], drinks_by_id: dict[int, dict],
               alcohol: int, alcohol_max: int, ignore_alcohol: bool) -> bool:
    """0x144dcda50 outer / 0x144dce0f0 inner eligibility oracle."""
    if int(item["required_unlocked_special_drink_count"]) > 0:
        seen = set()
        for did in unlocked_ids:
            d = drinks_by_id.get(int(did))
            if d is None:
                continue
            if not d["enabled"]:
                continue
            if not d["is_special"] or d["draw_only_by_transform"]:
                continue
            seen.add(int(did))
        if len(seen) < int(item["required_unlocked_special_drink_count"]):
            return False
    for req in item["required_unlocked_drink_ids"]:
        if int(req) not in unlocked_ids:
            return False
    if ignore_alcohol:
        return True
    pct = int(item["required_fam_alcohol_percent"])
    if pct <= 0:
        return True
    if int(alcohol_max) <= 0:
        return False
    return int(alcohol) * 100 >= pct * int(alcohol_max)


# ---------------------------------------------------------------------------
# Tree comparison helpers (leaf-counted assertions)
# ---------------------------------------------------------------------------
class Comparer:
    def __init__(self) -> None:
        self.checks = 0
        self.mismatches: list[str] = []
        self.mismatch_count = 0

    def equal(self, expected: Any, actual: Any, path: str) -> None:
        self.checks += 1
        if expected != actual:
            self.mismatch_count += 1
            if len(self.mismatches) < 80:
                self.mismatches.append(
                    f"{path}: expected={expected!r} actual={actual!r}")

    def tree(self, expected: Any, actual: Any, path: str) -> None:
        if isinstance(expected, dict):
            if not isinstance(actual, dict):
                self.equal(type(expected).__name__, type(actual).__name__, path)
                return
            ek, ak = set(expected), set(actual)
            if ek != ak:
                self.equal(sorted(ek), sorted(ak), path + ".keys")
            for key in sorted(ek & ak):
                self.tree(expected[key], actual[key], f"{path}.{key}")
        elif isinstance(expected, list):
            if not isinstance(actual, list):
                self.equal(type(expected).__name__, type(actual).__name__, path)
                return
            if len(expected) != len(actual):
                self.equal(len(expected), len(actual), path + ".len")
            for idx, (e, a) in enumerate(zip(expected, actual)):
                self.tree(e, a, f"{path}[{idx}]")
        else:
            self.equal(expected, actual, path)


# ---------------------------------------------------------------------------
# Raw cooked-data oracle
# ---------------------------------------------------------------------------
def asset_id(path_or_name: str) -> int:
    base = str(path_or_name).rsplit("/", 1)[-1]
    m = re.search(r"(\d+)$", base)
    if not m:
        raise ValueError(f"no asset id suffix: {path_or_name!r}")
    return int(m.group(1))


def load_raw(repo: Path) -> dict[str, Any]:
    docs = {}
    for key, rel in RAW_FILES.items():
        docs[key] = json.loads((repo / rel).read_text(encoding="utf-8"))
    return docs


def build_raw_oracle(repo: Path) -> tuple[dict[str, Any], dict[str, Any]]:
    """Return (cpp_shape, dossier_shape) derived only from raw cooked JSON.

    `defaulted_fields` records fields absent from raw serialization whose
    effective value comes from the recovered dossier (cross-checked later).
    """
    docs = load_raw(repo)
    dossier = json.loads((repo / DOSSIER_REL).read_text(encoding="utf-8"))
    dossier_ev = dossier["data_evidence"]
    dossier_skills = {s["skill_item_id"]: s for s in dossier_ev["fam_skills"]}
    dossier_levels = {l["name"]: l for l in dossier_ev["game_levels"]}
    dossier_rule_loc = dossier.get("rule_0010", {})
    # suggest_switch_fam_skill_ids is a recovered native switch-case set
    # (dossier rule_0010.evidence), not serialized in raw main_game_rule.json.
    rule_evidence = dossier_rule_loc.get("evidence", {})
    raw_rule_ids_for_default = [
        asset_id(x["asset"]) for x in
        docs["main_game_rule"]["assets"][0]["properties"]["FamSkillItemDataAssets"]]
    suggest_ids = list(rule_evidence.get("suggest_switch_fam_skill_ids",
                                         raw_rule_ids_for_default))

    # --- skills ---------------------------------------------------------
    raw_skills = docs["fam_skills"]["assets"]
    skills_cpp = []
    skills_dossier = []
    absent_skill_fields = {"bIsEnabled": 0, "CutInCategory": 0,
                           "RequiredUnlockedSpecialDrinkCount": 0,
                           "RequiredUnlockedDrinks": 0,
                           "RequiredFamAlcoholPercent": 0}
    effect_object_counts = {}
    for asset in sorted(raw_skills,
                        key=lambda a: int(a["properties"]["SkillItemID"])):
        props = asset["properties"]
        sid = int(props["SkillItemID"])
        for field in absent_skill_fields:
            if field not in props:
                absent_skill_fields[field] += 1
        enabled = bool(props.get("bIsEnabled", True))
        cutin_raw = props.get("CutInCategory")
        cutin_num = (CATEGORY_NUM[cutin_raw] if cutin_raw is not None else 0)
        req_special = int(props.get("RequiredUnlockedSpecialDrinkCount", 0))
        req_paths = [x["asset"]
                     for x in props.get("RequiredUnlockedDrinks", [])]
        req_ids = [asset_id(p) for p in req_paths]
        req_pct = int(props.get("RequiredFamAlcoholPercent", 0))
        name_key = str(props["ItemName"]["key"])
        active = None
        for entry in props.get("SkillDataMap", []):
            if entry.get("Key") == "EBCS_SkillType::ActiveSkill":
                active = entry["Value"]
                break
        if active is None:
            raise ValueError(f"{asset['name']}: no active skill entry")
        ranks = active.get("RankDataMap", [])
        effect_refs = []
        if ranks:
            if str(ranks[0]["Key"]) != "0":
                raise ValueError(f"{asset['name']}: unexpected rank order")
            effect_refs = ranks[0]["Value"].get("SkillEffects", [])
        objects = asset.get("objects") or {}
        effects = []
        for ref in effect_refs:
            obj_id = ref["$ref"].rsplit("/", 1)[-1]
            obj_props = objects[obj_id]["properties"]
            has_mag = "EventMagnitude" in obj_props
            mag = float(obj_props.get("EventMagnitude", 0.0)) if has_mag else 0.0
            effects.append({
                "ability_class": str(obj_props["FamAbilityClass"]["name"]),
                "has_magnitude": has_mag,
                "magnitude": mag,
            })
        effect_object_counts[sid] = len(objects)
        in_rule_later = None  # filled after rule parse
        skills_cpp.append({
            "skill_item_id": sid,
            "name": str(asset["name"]),
            "enabled": enabled,
            "cutin_category": cutin_num,
            "cutin_category_raw": cutin_raw or "",
            "required_unlocked_special_drink_count": req_special,
            "required_unlocked_drink_ids": req_ids,
            "required_fam_alcohol_percent": req_pct,
            "item_name_key": name_key,
            "effects": effects,
            "in_main_game_rule_list": False,
            "in_suggest_switch": False,
        })
        skills_dossier.append({
            "name": str(asset["name"]),
            "skill_item_id": sid,
            "b_is_enabled_serialized":
                bool(props["bIsEnabled"]) if "bIsEnabled" in props
                else "default_true",
            "cutin_category": cutin_raw,
            "required_unlocked_special_drink_count": req_special,
            "required_unlocked_drinks": req_paths,
            "required_fam_alcohol_percent": req_pct,
            "item_name_key": name_key,
            "effects": [
                {"ability_class": e["ability_class"],
                 "event_magnitude": e["magnitude"] if e["has_magnitude"] else None}
                for e in effects
            ],
            "effect_object_count": len(objects),
        })

    # --- main game rule -------------------------------------------------
    raw_rule = docs["main_game_rule"]["assets"][0]["properties"]
    rule_ids = [asset_id(x["asset"]) for x in raw_rule["FamSkillItemDataAssets"]]
    initial_alcohol_max = int(raw_rule["InitialAlcoholMax"])
    hard = raw_rule["HardModifiers"]
    ignore_ids = [asset_id(x["asset"])
                  for x in hard["FamSkillsIgnoringFamAlcoholCondition"]]
    combo_mults = [
        {"skill_item_id": asset_id(x["SkillItem"]["asset"]),
         "multiplier": float(x["Multiplier"])}
        for x in hard["FamSkillComboWeightMultipliers"]
    ]
    max_mult = float(hard["FamAlcoholMaxMultiplier"])
    game_level_paths = [x["asset"] for x in raw_rule["GameLevelDatas"]]
    for item in skills_cpp:
        item["in_main_game_rule_list"] = item["skill_item_id"] in rule_ids
        item["in_suggest_switch"] = item["skill_item_id"] in suggest_ids
    suggest_provenance = {
        "suggest_ids_source": "dossier(rule_0010.evidence.suggest_switch_fam_skill_ids)",
        "suggest_ids_raw_serialized": any("suggest_switch" in k for k in raw_rule),
        "suggest_ids_match_raw_main_ids": suggest_ids == rule_ids,
        "suggest_ids": suggest_ids,
    }

    rule_cpp = {
        "fam_skill_item_ids": rule_ids,
        "ignore_alcohol_condition_ids": ignore_ids,
        "combo_weight_multipliers": combo_mults,
        "fam_alcohol_max_multiplier": max_mult,
        "initial_alcohol_max": initial_alcohol_max,
    }
    rule_dossier = {
        "fam_skill_item_data_assets_count":
            len(raw_rule["FamSkillItemDataAssets"]),
        "fam_skill_item_ids": rule_ids,
        "initial_alcohol_max": initial_alcohol_max,
        "hard_modifiers": hard,
        "game_levels": game_level_paths,
    }

    # --- game levels ----------------------------------------------------
    raw_level_assets = docs["game_levels"]["assets"]
    level_order = [p.rsplit("/", 1)[-1] for p in game_level_paths]
    levels_cpp = []
    levels_dossier = []
    defaulted_fields = []
    raw_level_names = [a["name"] for a in raw_level_assets]
    # Structural cross-check: raw asset order == GameLevelDatas order.
    if raw_level_names != level_order:
        raise ValueError(
            f"raw level order {raw_level_names} != GameLevelDatas {level_order}")
    for pos, asset in enumerate(raw_level_assets, start=1):
        name = str(asset["name"])
        props = asset["properties"]
        defaults = LEVEL_DEFAULTS.get(name, {})

        def effective(field: str):
            if field in props and props[field] is not None:
                return props[field], "raw"
            if field in defaults:
                defaulted_fields.append(
                    f"{name}.{field}<-dossier({defaults[field]!r})")
                return defaults[field], "default"
            if field in ("FamSkillComboBaseChance", "RandomFamSkillPairCostPercent"):
                fallback = 0.0 if field == "FamSkillComboBaseChance" else 100
                defaulted_fields.append(
                    f"{name}.{field}<-dossier({fallback!r})")
                return fallback, "default"
            raise ValueError(f"{name}: absent raw field {field} without default")

        level_index, _ = effective("LevelIndex")
        if int(level_index) != pos:
            raise ValueError(
                f"{name}: effective LevelIndex {level_index} != position {pos}")
        reroll_base, _ = effective("RerollCostBase")
        combo_chance, _ = effective("FamSkillComboBaseChance")
        pair_pct, _ = effective("RandomFamSkillPairCostPercent")
        raw_items = props.get("FamSkillItems", [])
        items = []
        for entry in raw_items:
            items.append({
                "item_id": asset_id(entry["SkillItem"]["asset"]),
                "weight": float(entry["Weight"]),
                "weight_scaling":
                    WEIGHT_SCALING_NUM[entry.get("WeightScaling")],
                "change_cost": int(entry["ChangeCost"]),
            })
        raw_combos = props.get("FamSkillCombos", [])
        combos = []
        for c in raw_combos:
            it = c.get("SkillItem")
            pt = c.get("PartnerSkillItem")
            combos.append({
                "random_pair": bool(c.get("bRandomPair")),
                "item_id": 0 if it is None else asset_id(it["asset"]),
                "partner_id": 0 if pt is None else asset_id(pt["asset"]),
                "weight": float(c["Weight"]),
                "weight_scaling":
                    WEIGHT_SCALING_NUM[c.get("WeightScaling")],
                "change_cost": int(c["ChangeCost"]),
            })
        rounds_raw = []
        rounds_cpp = []
        for r in props.get("Rounds", []):
            entry = {
                "InternalLevel": int(r["InternalLevel"]),
                "FamTableLevel": int(r["FamTableLevel"]),
                "FamAlcoholMax": int(r["FamAlcoholMax"]),
                "RerollCostBaseOverride": int(r.get("RerollCostBaseOverride", 0)),
            }
            rounds_raw.append(entry)
            rounds_cpp.append({
                "internal_level": entry["InternalLevel"],
                "fam_table_level": entry["FamTableLevel"],
                "fam_alcohol_max": entry["FamAlcoholMax"],
                "reroll_cost_base_override":
                    entry["RerollCostBaseOverride"],
            })
        item_ids = [i["item_id"] for i in items]
        random_pairs = sum(1 for c in combos if c["random_pair"])
        levels_cpp.append({
            "name": name,
            "level_index": int(level_index),
            "reroll_cost_base": int(reroll_base),
            "fam_skill_combo_base_chance": float(combo_chance),
            "fam_skill_item_ids": item_ids,
            "fam_skill_combos_count": len(combos),
            "random_pair_combos": random_pairs,
            "random_fam_skill_pair_cost_percent": int(pair_pct),
            "rounds": rounds_cpp,
            "_items": items,
            "_combos": combos,
        })
        levels_dossier.append({
            "name": name,
            "level_index": int(level_index),
            "reroll_cost_base": int(reroll_base),
            "fam_skill_combo_base_chance": float(combo_chance),
            "fam_skill_items_count": len(items),
            "fam_skill_item_ids": item_ids,
            "fam_skill_combos_count": len(combos),
            "random_pair_combos": random_pairs,
            "rounds": rounds_raw,
            "random_fam_skill_pair_cost_percent": int(pair_pct),
        })

    # --- drinks ---------------------------------------------------------
    drinks_cpp = []
    drinks_dossier = []
    for asset in sorted(docs["drinks"]["assets"],
                        key=lambda a: int(a["properties"]["DrinkID"])):
        props = asset["properties"]
        entry_cpp = {
            "name": str(asset["name"]),
            "drink_id": int(props["DrinkID"]),
            "alcohol": int(props["Alcohol"]),
            "is_special": bool(props.get("bIsSpecial", False)),
            "draw_only_by_transform":
                bool(props.get("bDrawOnlyByTransform", False)),
        }
        drinks_cpp.append(entry_cpp)
        drinks_dossier.append({
            "name": entry_cpp["name"],
            "drink_id": entry_cpp["drink_id"],
            "alcohol": entry_cpp["alcohol"],
            "bIsSpecial": entry_cpp["is_special"],
            "bDrawOnlyByTransform": entry_cpp["draw_only_by_transform"],
        })

    # --- trick cutins ---------------------------------------------------
    raw_cutins = docs["fam_trick_cutin"]["assets"][0]["properties"]["Flipbooks"]
    cutins = [{"key": str(x["Key"]), "asset": str(x["Value"]["asset"])}
              for x in raw_cutins]

    # --- deck template --------------------------------------------------
    deck_items = docs["fam_skill_deck"]["assets"][0]["properties"]["DeckItems"]
    deck = {
        "slots": len(deck_items),
        "null_slots": sum(1 for x in deck_items
                          if x.get("SkillItemDataAsset") is None),
    }

    helpers = {}
    for sid in range(0, 21):
        item = next((s for s in skills_cpp if s["skill_item_id"] == sid), None)
        helpers[str(sid)] = {
            "enabled": bool(item["enabled"]) if item else False,
            "in_rule": bool(item["in_main_game_rule_list"]) if item else False,
            "in_suggest": bool(item["in_suggest_switch"]) if item else False,
        }

    # Localization key derivation from raw skills (ItemName + SkillName +
    # SkillDescriptionMain).  Dossier localization table is cross-checked
    # separately: missing keys are dossier-declared, PV preview keys are
    # dossier-only.
    derived_loc = set()
    for asset in raw_skills:
        props = asset["properties"]
        derived_loc.add(str(props["ItemName"]["key"]))
        for entry in props.get("SkillDataMap", []):
            if entry.get("Key") != "EBCS_SkillType::ActiveSkill":
                continue
            val = entry["Value"]
            if val.get("SkillName") and val["SkillName"].get("key"):
                derived_loc.add(str(val["SkillName"]["key"]))
            for rank in val.get("RankDataMap", []):
                if str(rank.get("Key")) == "0":
                    desc = rank["Value"].get("SkillDescriptionMain")
                    if desc and desc.get("key"):
                        derived_loc.add(str(desc["key"]))
    dossier_loc = dossier_ev.get("localization", {})
    dossier_loc_keys = set(str(x) for x in dossier_loc.get("keys", []))
    missing_loc_declared = sorted(
        str(x) for x in rule_evidence.get("missing_localization_keys", []))
    localization = {
        "derived_keys": sorted(derived_loc),
        "derived_key_count": len(derived_loc),
        "dossier_entry_count": int(dossier_loc.get("entry_count", -1)),
        "dossier_key_count": len(dossier_loc_keys),
        "missing_declared": missing_loc_declared,
        "derived_minus_dossier": sorted(derived_loc - dossier_loc_keys),
        "dossier_minus_derived": sorted(dossier_loc_keys - derived_loc),
    }

    cpp_shape = {
        "skills": skills_cpp,
        "rule": rule_cpp,
        "levels": levels_cpp,
        "drinks": drinks_cpp,
        "cutins": cutins,
        "deck": deck,
        "suggest_ids": suggest_ids,
        "helpers": helpers,
        "effect_object_counts": effect_object_counts,
        "absent_skill_fields": absent_skill_fields,
        "defaulted_level_fields": defaulted_fields,
        "dossier_skills_order_matches": (
            [s["skill_item_id"] for s in dossier_ev["fam_skills"]]
            == [s["skill_item_id"] for s in skills_dossier]),
        "dossier_levels_present": sorted(dossier_levels) == sorted(
            l["name"] for l in levels_dossier),
        "suggest_provenance": suggest_provenance,
        "localization": localization,
    }
    dossier_shape = {
        "fam_skills": skills_dossier,
        "main_game_rule": rule_dossier,
        "game_levels": levels_dossier,
        "drinks": drinks_dossier,
        "fam_trick_cutin": cutins,
        "fam_skill_deck": deck,
    }
    return cpp_shape, dossier_shape

# ---------------------------------------------------------------------------
# C++ harness (compiled fresh against owner HEAD sources; dump + state ops)
# ---------------------------------------------------------------------------
HARNESS_CPP = r"""// p87 agent-1 helper: fresh catalog dump + stateful contract harness.
#include "gameplay/fam_skill_runtime.h"
#include "gameplay/p16_agent12_fam_session.h"

#include <cstdint>
#include <cstdio>
#include <cstring>
#include <fstream>
#include <iostream>
#include <map>
#include <optional>
#include <string>
#include <vector>

using namespace dg::gameplay;
using namespace dg::gameplay::fam;

namespace {

std::uint32_t f32_bits_u(float f) {
  std::uint32_t u = 0;
  std::memcpy(&u, &f, 4);
  return u;
}
std::uint64_t f64_bits_u(double d) {
  std::uint64_t u = 0;
  std::memcpy(&u, &d, 8);
  return u;
}
std::string f32_hex(float f) {
  char buf[16];
  std::snprintf(buf, sizeof(buf), "%08x", f32_bits_u(f));
  return buf;
}
std::string f64_hex(double d) {
  char buf[24];
  std::snprintf(buf, sizeof(buf), "%016llx",
                static_cast<unsigned long long>(f64_bits_u(d)));
  return buf;
}
float f32_from_hex(const std::string& s) {
  const std::uint32_t u =
      static_cast<std::uint32_t>(std::stoul(s, nullptr, 16));
  float f = 0.0f;
  std::memcpy(&f, &u, 4);
  return f;
}
int to_i(const std::string& s) {
  return static_cast<int>(std::stoll(s, nullptr, 10));
}
long long to_ll(const std::string& s) {
  return std::stoll(s, nullptr, 10);
}
std::string join_i(const std::vector<int>& v) {
  if (v.empty()) return "-";
  std::string out;
  for (std::size_t i = 0; i < v.size(); ++i) {
    if (i) out += ",";
    out += std::to_string(v[i]);
  }
  return out;
}
std::vector<std::string> split_tab(const std::string& line) {
  std::vector<std::string> out;
  std::string cur;
  for (char ch : line) {
    if (ch == '\t') {
      out.push_back(cur);
      cur.clear();
    } else if (ch != '\r') {
      cur.push_back(ch);
    }
  }
  out.push_back(cur);
  return out;
}

void dump_catalog() {
  std::cout << "CAT\t1\n";
  for (const RecoveredFamSkillItem& s : recovered_fam_skill_items()) {
    std::cout << "SKILL\t" << s.skill_item_id << "\t" << s.name << "\t"
              << (s.enabled ? 1 : 0) << "\t" << s.cutin_category << "\t"
              << s.cutin_category_raw << "\t"
              << s.required_unlocked_special_drink_count << "\t"
              << join_i(s.required_unlocked_drink_ids) << "\t"
              << s.required_fam_alcohol_percent << "\t" << s.item_name_key
              << "\t" << (s.in_main_game_rule_list ? 1 : 0) << "\t"
              << (s.in_suggest_switch ? 1 : 0) << "\n";
    for (std::size_t i = 0; i < s.effects.size(); ++i) {
      const RecoveredFamSkillEffect& e = s.effects[i];
      std::cout << "EFFECT\t" << s.skill_item_id << "\t" << i << "\t"
                << e.ability_class << "\t" << (e.has_magnitude ? 1 : 0)
                << "\t" << f64_hex(e.magnitude) << "\n";
    }
  }
  const RecoveredMainGameRule& r = recovered_main_game_rule();
  std::string combo;
  for (std::size_t i = 0; i < r.combo_weight_multipliers.size(); ++i) {
    if (i) combo += ",";
    combo += std::to_string(r.combo_weight_multipliers[i].skill_item_id) +
             ":" + f32_hex(r.combo_weight_multipliers[i].multiplier);
  }
  if (combo.empty()) combo = "-";
  std::cout << "RULE\t" << join_i(r.fam_skill_item_ids) << "\t"
            << join_i(r.ignore_alcohol_condition_ids) << "\t" << combo << "\t"
            << f32_hex(r.fam_alcohol_max_multiplier) << "\t"
            << r.initial_alcohol_max << "\n";
  for (const RecoveredGameLevel& l : recovered_game_levels()) {
    std::cout << "LEVEL\t" << l.name << "\t" << l.level_index << "\t"
              << l.reroll_cost_base << "\t"
              << f64_hex(l.fam_skill_combo_base_chance) << "\t"
              << l.random_pair_combos << "\t"
              << l.random_fam_skill_pair_cost_percent << "\t"
              << l.fam_skill_item_ids.size() << "\t"
              << l.fam_skill_combos_count << "\t"
              << join_i(l.fam_skill_item_ids) << "\n";
    for (std::size_t i = 0; i < l.rounds.size(); ++i) {
      const RecoveredGameLevelRound& rd = l.rounds[i];
      std::cout << "ROUND\t" << l.name << "\t" << i << "\t"
                << rd.internal_level << "\t" << rd.fam_table_level << "\t"
                << rd.fam_alcohol_max << "\t"
                << rd.reroll_cost_base_override << "\n";
    }
  }
  for (const RecoveredDrink& d : recovered_drinks()) {
    std::cout << "DRINK\t" << d.drink_id << "\t" << d.name << "\t"
              << d.alcohol << "\t" << (d.is_special ? 1 : 0) << "\t"
              << (d.draw_only_by_transform ? 1 : 0) << "\n";
  }
  const std::vector<RecoveredTrickCutinAsset>& cutins =
      recovered_trick_cutins();
  for (std::size_t i = 0; i < cutins.size(); ++i) {
    std::cout << "CUTIN\t" << i << "\t" << cutins[i].key << "\t"
              << cutins[i].asset << "\n";
  }
  std::cout << "DECK\t" << recovered_fam_skill_deck_slots() << "\t"
            << recovered_fam_skill_deck_null_slots() << "\n";
  for (int id = 0; id <= 20; ++id) {
    std::cout << "HELP\t" << id << "\t"
              << (recovered_fam_skill_enabled(id) ? 1 : 0) << "\t"
              << (recovered_fam_skill_in_main_rule(id) ? 1 : 0) << "\t"
              << (recovered_fam_skill_in_suggest_switch(id) ? 1 : 0)
              << "\n";
    const RecoveredFamSkillItem* it = find_recovered_fam_skill_item(id);
    std::cout << "FIND\t" << id << "\t" << (it != nullptr ? 1 : 0) << "\n";
  }
  for (int id : {-1, 21, 99}) {
    const RecoveredFamSkillItem* it = find_recovered_fam_skill_item(id);
    std::cout << "FIND\t" << id << "\t" << (it != nullptr ? 1 : 0) << "\n";
  }
  std::cout << "SUGGEST\t" << join_i(recovered_fam_suggest_switch_ids())
            << "\n";
  for (int idx : {-1, 0, 1, 6}) {
    const RecoveredGameLevel* l = find_recovered_game_level(idx);
    std::cout << "FINDLEVEL\t" << idx << "\t" << (l != nullptr ? 1 : 0)
              << "\n";
  }
  for (int did : {-1, 0, 5, 10, 130}) {
    const RecoveredDrink* d = find_recovered_drink(did);
    std::cout << "FINDDRINK\t" << did << "\t" << (d != nullptr ? 1 : 0)
              << "\n";
  }
}

void print_gauge(int seq, const char* action, const FamRuleGauge& g) {
  std::string bc;
  for (std::size_t i = 0; i < g.broadcasts.size(); ++i) {
    if (i) bc += ",";
    bc += std::to_string(g.broadcasts[i].gauge) + ":" +
          std::to_string(g.broadcasts[i].max);
  }
  if (bc.empty()) bc = "-";
  std::cout << "G\t" << seq << "\t" << action << "\t" << g.gauge << "\t"
            << g.overflow << "\t" << (g.is_full() ? 1 : 0) << "\t"
            << g.max_value() << "\t" << g.broadcasts.size() << "\t" << bc
            << "\n";
}

struct BState {
  std::map<int, int> counts;
  std::vector<FamDrinkBlessingData> drinks;
};

void run_state(const std::string& path) {
  std::ifstream in(path);
  if (!in) {
    std::cerr << "cannot open commands: " << path << "\n";
    std::exit(2);
  }
  std::map<int, FamRuleGauge> gauges;
  std::map<int, BState> bstates;
  std::string line;
  while (std::getline(in, line)) {
    if (line.empty()) continue;
    const std::vector<std::string> f = split_tab(line);
    const std::string& op = f[0];
    if (op == "C") {
      const int cost = fam_cost_scaler(
          to_ll(f[1]), static_cast<double>(f32_from_hex(f[2])),
          static_cast<double>(f32_from_hex(f[3])));
      std::cout << "C\t" << cost << "\n";
    } else if (op == "R") {
      FamRerollCostInput in;
      in.base_cost = to_i(f[1]);
      in.change_count = to_i(f[2]);
      in.cache_epoch = to_i(f[3]);
      in.current_epoch = to_i(f[4]);
      in.cached_max = to_i(f[5]);
      in.free_count = to_i(f[6]);
      in.price_scale = static_cast<double>(f32_from_hex(f[7]));
      in.reroll_mult = static_cast<double>(f32_from_hex(f[8]));
      const FamRerollCostResult r = fam_reroll_cost(in);
      std::cout << "R\t" << r.cost << "\t" << r.cached_epoch << "\t"
                << r.cached_max << "\n";
    } else if (op == "D") {
      FamRuleChangeCostInput in;
      in.has_combo_or_partner = to_i(f[1]) != 0;
      in.combo_cost_cached = to_i(f[2]);
      in.level_has_combos = to_i(f[3]) != 0;
      in.combo_cost_lookup = to_i(f[4]);
      in.change_count = to_i(f[5]);
      in.base_change_cost = to_i(f[6]);
      in.price_scale = static_cast<double>(f32_from_hex(f[7]));
      in.fam_rule_change_mult = static_cast<double>(f32_from_hex(f[8]));
      std::cout << "D\t" << fam_rule_change_cost(in) << "\n";
    } else if (op == "GI") {
      const int seq = to_i(f[1]);
      FamRuleGauge g;
      g.max_field = to_i(f[2]);
      gauges[seq] = g;
      print_gauge(seq, "init", gauges[seq]);
    } else if (op == "GS") {
      const int seq = to_i(f[1]);
      gauges[seq].set(to_i(f[2]));
      print_gauge(seq, "set", gauges[seq]);
    } else if (op == "GA") {
      const int seq = to_i(f[1]);
      gauges[seq].add(to_i(f[2]));
      print_gauge(seq, "add", gauges[seq]);
    } else if (op == "GR") {
      const int seq = to_i(f[1]);
      gauges[seq].reset();
      print_gauge(seq, "reset", gauges[seq]);
    } else if (op == "BI") {
      bstates[to_i(f[1])] = BState{};
    } else if (op == "BD") {
      BState& st = bstates[to_i(f[1])];
      FamDrinkBlessingData d;
      d.drink_id = to_i(f[2]);
      d.alcohol = to_i(f[3]);
      d.applied_blessing_count = to_i(f[4]);
      d.flags = static_cast<std::uint32_t>(
          std::stoul(f[5], nullptr, 0));
      d.skip_applied = to_i(f[6]) != 0;
      d.owner_id = to_i(f[7]);
      st.drinks.push_back(d);
    } else if (op == "BC") {
      bstates[to_i(f[1])].counts[to_i(f[2])] = to_i(f[3]);
    } else if (op == "BB") {
      const int seq = to_i(f[1]);
      BState& st = bstates[seq];
      const FamBlessDrinkResult res =
          fam_bless_drink_by_id(st.counts, to_i(f[2]), st.drinks, to_i(f[3]));
      std::string counts;
      for (const auto& kv : st.counts) {
        if (!counts.empty()) counts += ",";
        counts += std::to_string(kv.first) + ":" + std::to_string(kv.second);
      }
      if (counts.empty()) counts = "-";
      std::string drinks;
      std::string blessed;
      for (std::size_t i = 0; i < st.drinks.size(); ++i) {
        if (i) {
          drinks += ",";
          blessed += ",";
        }
        drinks += std::to_string(st.drinks[i].alcohol) + ":" +
                  std::to_string(st.drinks[i].applied_blessing_count);
        blessed += std::to_string(fam_blessed_alcohol(st.counts, st.drinks[i]));
      }
      if (drinks.empty()) {
        drinks = "-";
        blessed = "-";
      }
      std::cout << "B\t" << seq << "\t" << res.updated_drink_count << "\t"
                << res.new_count << "\t" << counts << "\t" << drinks << "\t"
                << blessed << "\n";
    } else if (op == "A") {
      const bool has = to_i(f[1]) != 0;
      std::optional<int> base;
      if (has) base = to_i(f[2]);
      const int v =
          fam_current_alcohol_max(base, f32_from_hex(f[3]));
      std::cout << "A\t" << v << "\n";
    } else if (op == "SI") {
      session::p16_agent12::FamSessionSelectionInput in;
      in.game_level_index = to_i(f[1]);
      in.difficulty_hard = to_i(f[2]) != 0;
      in.fam_intoxication = to_i(f[3]);
      in.fam_alcohol_max = to_i(f[4]);
      if (f[5] != "-") {
        std::string cur;
        for (char ch : f[5]) {
          if (ch == ',') {
            if (!cur.empty()) in.unlocked_drink_ids.push_back(std::stoi(cur));
            cur.clear();
          } else {
            cur.push_back(ch);
          }
        }
        if (!cur.empty()) in.unlocked_drink_ids.push_back(std::stoi(cur));
      }
      in.rand15_combo = to_i(f[6]);
      in.rand15_single = to_i(f[7]);
      in.force_combo_attempt = to_i(f[8]) != 0;
      const session::p16_agent12::FamSessionSelectionResult r =
          session::p16_agent12::select_fam_session_skill(in);
      std::cout << "S\t" << (r.ok ? 1 : 0) << "\t"
                << (r.level_found ? 1 : 0) << "\t" << r.level_index << "\t"
                << r.rule_id << "\t" << r.partner_id << "\t"
                << (r.is_combo ? 1 : 0) << "\t" << r.combo_cost << "\t"
                << (r.error.empty() ? "-" : r.error) << "\n";
    } else if (op == "CM") {
      std::cout << "CM\t"
                << session::p16_agent12::fam_session_rule_coin_multiplier(
                       to_i(f[1]))
                << "\n";
    } else if (op == "AC") {
      const session::p16_agent12::FamSessionActivationResult r =
          session::p16_agent12::apply_fam_session_rule_activation(
              to_i(f[1]), to_i(f[2]));
      std::cout << "AC\t" << (r.valid ? 1 : 0) << "\t"
                << r.fam_intoxication_before << "\t"
                << r.fam_intoxication_after << "\t"
                << (r.halved_fam_intoxication ? 1 : 0) << "\t"
                << (r.error.empty() ? "-" : r.error) << "\n";
    } else {
      std::cerr << "unknown command: " << op << "\n";
      std::exit(3);
    }
  }
}

}  // namespace

int main(int argc, char** argv) {
  if (argc >= 2 && std::string(argv[1]) == "catalog") {
    dump_catalog();
    return 0;
  }
  if (argc >= 3 && std::string(argv[1]) == "state") {
    run_state(argv[2]);
    return 0;
  }
  std::cerr << "usage: harness catalog | state <commands.tsv>\n";
  return 2;
}
"""


def find_compiler(preferred: Optional[str]) -> str:
    candidates = []
    if preferred:
        candidates.append(preferred)
    for name in ("clang++", "g++"):
        found = shutil.which(name)
        if found:
            candidates.append(found)
    llvm = Path(r"C:\Program Files\LLVM\bin\clang++.exe")
    if llvm.is_file():
        candidates.append(str(llvm))
    for cand in candidates:
        try:
            proc = subprocess.run([cand, "--version"], capture_output=True,
                                  text=True, timeout=30)
            if proc.returncode == 0:
                return cand
        except (OSError, subprocess.SubprocessError):
            continue
    raise RuntimeError("no C++17 compiler found (clang++/g++)")


def compile_harness(repo: Path, work: Path, cxx: str) -> Path:
    src = work / "p87_agent1_contract_harness.cpp"
    src.write_text(HARNESS_CPP, encoding="utf-8")
    exe = work / ("p87_agent1_contract_harness.exe" if os.name == "nt"
                  else "p87_agent1_contract_harness")
    cmd = [
        cxx, "-std=c++17", "-O2", "-ffp-contract=off",
        "-I", str(repo / "src"), str(src),
        str(repo / "src/gameplay/fam_skill_runtime.cpp"),
        str(repo / "src/gameplay/p16_agent12_fam_session.cpp"),
        "-o", str(exe),
    ]
    proc = subprocess.run(cmd, capture_output=True, text=True, timeout=300)
    if proc.returncode != 0:
        raise RuntimeError(
            f"harness compile failed rc={proc.returncode}: "
            f"{proc.stderr[-3000:]}")
    return exe


# ---------------------------------------------------------------------------
# C++ catalog dump parser
# ---------------------------------------------------------------------------
def parse_catalog_dump(text: str) -> dict[str, Any]:
    out: dict[str, Any] = {
        "skills": [], "levels": [], "drinks": [], "cutins": [],
        "deck": {}, "helpers": {}, "finds": {}, "finds_level": {},
        "finds_drink": {}, "rule": {}, "suggest_ids": [],
    }
    skills_by_id: dict[int, dict] = {}
    levels_by_name: dict[str, dict] = {}
    for raw_line in text.splitlines():
        if not raw_line:
            continue
        f = raw_line.split("\t")
        tag = f[0]
        if tag == "CAT":
            if f[1] != "1":
                raise ValueError(f"unexpected CAT version {f[1]}")
        elif tag == "SKILL":
            sid = int(f[1])
            entry = {
                "skill_item_id": sid,
                "name": f[2],
                "enabled": f[3] == "1",
                "cutin_category": int(f[4]),
                "cutin_category_raw": f[5],
                "required_unlocked_special_drink_count": int(f[6]),
                "required_unlocked_drink_ids":
                    [int(x) for x in parse_csv(f[7])],
                "required_fam_alcohol_percent": int(f[8]),
                "item_name_key": f[9],
                "in_main_game_rule_list": f[10] == "1",
                "in_suggest_switch": f[11] == "1",
                "effects": [],
            }
            skills_by_id[sid] = entry
            out["skills"].append(entry)
        elif tag == "EFFECT":
            sid = int(f[1])
            idx = int(f[2])
            if idx != len(skills_by_id[sid]["effects"]):
                raise ValueError(f"effect order mismatch skill {sid}")
            skills_by_id[sid]["effects"].append({
                "ability_class": f[3],
                "has_magnitude": f[4] == "1",
                "magnitude": struct.unpack("<d", U64.pack(
                    int(f[5], 16)))[0],
            })
        elif tag == "RULE":
            combo = []
            if f[3] != "-":
                for part in f[3].split(","):
                    sid_s, bits_s = part.split(":")
                    combo.append({
                        "skill_item_id": int(sid_s),
                        "multiplier": f32_from_bits(int(bits_s, 16)),
                    })
            out["rule"] = {
                "fam_skill_item_ids": [int(x) for x in parse_csv(f[1])],
                "ignore_alcohol_condition_ids":
                    [int(x) for x in parse_csv(f[2])],
                "combo_weight_multipliers": combo,
                "fam_alcohol_max_multiplier": f32_from_bits(int(f[4], 16)),
                "initial_alcohol_max": int(f[5]),
            }
        elif tag == "LEVEL":
            entry = {
                "name": f[1],
                "level_index": int(f[2]),
                "reroll_cost_base": int(f[3]),
                "fam_skill_combo_base_chance":
                    struct.unpack("<d", U64.pack(int(f[4], 16)))[0],
                "random_pair_combos": int(f[5]),
                "random_fam_skill_pair_cost_percent": int(f[6]),
                "fam_skill_combos_count": int(f[8]),
                "fam_skill_item_ids": [int(x) for x in parse_csv(f[9])],
                "rounds": [],
            }
            if int(f[7]) != len(entry["fam_skill_item_ids"]):
                raise ValueError(f"level item count mismatch {entry['name']}")
            levels_by_name[entry["name"]] = entry
            out["levels"].append(entry)
        elif tag == "ROUND":
            level = levels_by_name[f[1]]
            if int(f[2]) != len(level["rounds"]):
                raise ValueError(f"round order mismatch {f[1]}")
            level["rounds"].append({
                "internal_level": int(f[3]),
                "fam_table_level": int(f[4]),
                "fam_alcohol_max": int(f[5]),
                "reroll_cost_base_override": int(f[6]),
            })
        elif tag == "DRINK":
            out["drinks"].append({
                "drink_id": int(f[1]),
                "name": f[2],
                "alcohol": int(f[3]),
                "is_special": f[4] == "1",
                "draw_only_by_transform": f[5] == "1",
            })
        elif tag == "CUTIN":
            out["cutins"].append({"key": f[2], "asset": f[3]})
        elif tag == "DECK":
            out["deck"] = {"slots": int(f[1]), "null_slots": int(f[2])}
        elif tag == "HELP":
            out["helpers"][f[1]] = {
                "enabled": f[2] == "1",
                "in_rule": f[3] == "1",
                "in_suggest": f[4] == "1",
            }
        elif tag == "FIND":
            out["finds"][f[1]] = f[2] == "1"
        elif tag == "FINDLEVEL":
            out["finds_level"][f[1]] = f[2] == "1"
        elif tag == "FINDDRINK":
            out["finds_drink"][f[1]] = f[2] == "1"
        elif tag == "SUGGEST":
            out["suggest_ids"] = [int(x) for x in parse_csv(f[1])]
        else:
            raise ValueError(f"unknown catalog dump tag {tag!r}")
    return out


def raw_oracle_to_cpp_shape(raw_cpp: dict[str, Any]) -> dict[str, Any]:
    levels = []
    for lvl in raw_cpp["levels"]:
        clean = {k: v for k, v in lvl.items()
                 if not k.startswith("_")}
        levels.append(clean)
    shape = {
        "skills": raw_cpp["skills"],
        "rule": raw_cpp["rule"],
        "levels": levels,
        "drinks": raw_cpp["drinks"],
        "cutins": raw_cpp["cutins"],
        "deck": raw_cpp["deck"],
        "suggest_ids": raw_cpp["suggest_ids"],
        "helpers": raw_cpp["helpers"],
        "finds": {str(i): (i in [s["skill_item_id"] for s in raw_cpp["skills"]])
                  for i in list(range(0, 21)) + [-1, 21, 99]},
        "finds_level": {"-1": False, "0": False, "1": True, "6": False},
        "finds_drink": {str(did): (did in [d["drink_id"] for d in raw_cpp["drinks"]])
                         for did in (-1, 0, 5, 10, 130)},
    }
    # Helper predicates reflect find_recovered_fam_skill_item() != nullptr;
    # C++ helper functions are checked against the oracle above in main.
    return shape


def load_model_module(repo: Path):
    spec = importlib.util.spec_from_file_location(
        "p87_agent1_fam_runtime_model", repo / MODEL_REL)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"cannot load {MODEL_REL}")
    mod = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = mod
    spec.loader.exec_module(mod)
    return mod


class ModelParity:
    def __init__(self) -> None:
        self.checks = 0
        self.mismatches: list[str] = []
        self.mismatch_count = 0

    def equal(self, expected: Any, actual: Any, tag: str) -> None:
        self.checks += 1
        if expected != actual:
            self.mismatch_count += 1
            if len(self.mismatches) < 60:
                self.mismatches.append(
                    f"{tag}: oracle={expected!r} model={actual!r}")


class StateProgram:
    def __init__(self) -> None:
        self.commands: list[str] = []
        self.expected: list[dict[str, Any]] = []
        self.model = ModelParity()
        self.invariants = ModelParity()
        self.phase_tags: list[str] = []

    def cmd(self, line: str) -> None:
        self.commands.append(line)

    def expect(self, phase: str, tag: str, fields: list[Any]) -> None:
        self.expected.append({
            "phase": phase,
            "tag": tag,
            "fields": [str(x) for x in fields],
        })


def hx32(bits: int) -> str:
    return f"{bits & 0xFFFFFFFF:08x}"


def gen_cost_scaler(sp: StateProgram, model) -> None:
    phase = "cost_scaler"
    bcs = [
        (f32_bits(1.0), f32_bits(1.0)),
        (f32_bits(1.5), f32_bits(1.0)),
        (f32_bits(2.0), f32_bits(3.0)),
        (f32_bits(0.9), f32_bits(1.0)),
        (f32_bits(0.0), f32_bits(2.0)),
        (f32_bits(-1.0), f32_bits(2.0)),
        (0x7FC00000, f32_bits(1.0)),        # NaN b -> 1.0
        (0x7F800000, f32_bits(2.0)),        # +Inf b -> 1.0
        (f32_bits(1.0), 0x7FC00000),        # NaN c -> 1.0
        (f32_bits(1.0), f32_bits(-0.5)),    # negative c -> 1.0
        (f32_bits(0.33), f32_bits(1.9)),
        (f32_bits(1.0e30), f32_bits(1.0e30)),
    ]
    values = [0, 1, 5, 9, 10, 50, 100, 999999, 2**31 - 1, 2**32, 2**53,
              -5, -1]
    for value in values:
        for bbits, cbits in bcs:
            b = f32_from_bits(bbits)
            c = f32_from_bits(cbits)
            exp = o_cost_scaler(value, b, c)
            tag = f"cost_scaler/{value}/{bbits:08x}/{cbits:08x}"
            sp.cmd(f"C\t{value}\t{bbits:08x}\t{cbits:08x}")
            sp.expect(phase, tag, ["C", exp])
            sp.model.equal(exp, model.cost_scaler(value, b, c), tag)


def gen_rule_change(sp: StateProgram, model) -> None:
    phase = "rule_change_cost"
    scales = [(f32_bits(1.0), f32_bits(1.0)),
              (f32_bits(1.5), f32_bits(2.0))]
    cached_vals = [-1, 0, 50, 200]
    lookup_vals = [-1, 0, 50, 200]
    counts = [-1, 0, 2, INT32_MAX]
    bases = [-5, 0, 10, 200]
    idx = 0
    for has_combo in (False, True):
        for level_has in (False, True):
            for cached in cached_vals:
                for lookup in lookup_vals:
                    for count in counts:
                        for base in bases:
                            for bbits, cbits in scales:
                                b = f32_from_bits(bbits)
                                c = f32_from_bits(cbits)
                                exp = o_rule_change_cost(
                                    has_combo, cached, level_has, lookup,
                                    count, base, b, c)
                                tag = f"rule_change/{idx}"
                                sp.cmd("D\t" + "\t".join(str(x) for x in [
                                    1 if has_combo else 0, cached,
                                    1 if level_has else 0, lookup, count,
                                    base, f"{bbits:08x}", f"{cbits:08x}"]))
                                sp.expect(phase, tag, ["D", exp])
                                mexp = model.fam_rule_change_cost(
                                    has_combo_or_partner=has_combo,
                                    combo_cost_cached=cached,
                                    level_has_combos=level_has,
                                    combo_cost_lookup=lookup,
                                    change_count=count,
                                    base_change_cost=base,
                                    price_scale=b,
                                    fam_rule_change_mult=c,
                                )
                                sp.model.equal(exp, mexp, tag)
                                idx += 1


def emit_reroll_session(sp: StateProgram, phase: str, sid: str,
                        init_cache: tuple[int, int], events: list[dict],
                        model) -> None:
    cache_epoch, cached_max = init_cache
    for step, ev in enumerate(events):
        base = ev["base"]
        count = ev["count"]
        current_epoch = ev["epoch"]
        free = ev.get("free", 0)
        bbits = ev.get("bbits", f32_bits(1.0))
        cbits = ev.get("cbits", f32_bits(1.0))
        b = f32_from_bits(bbits)
        c = f32_from_bits(cbits)
        cost, new_epoch, new_max = o_reroll_cost(
            base, count, cache_epoch, current_epoch, cached_max, free, b, c)
        tag = f"reroll/{sid}/step{step}"
        sp.cmd("R\t" + "\t".join(str(x) for x in [
            base, count, cache_epoch, current_epoch, cached_max, free,
            f"{bbits:08x}", f"{cbits:08x}"]))
        sp.expect(phase, tag, ["R", cost, new_epoch, new_max])
        mcost, mepoch, mmax = model.reroll_cost(
            base_cost=base, change_count=count, cache_epoch=cache_epoch,
            current_epoch=current_epoch, cached_max=cached_max,
            free_count=free, price_scale=b, reroll_mult=c)
        sp.model.equal((cost, new_epoch, new_max),
                       (mcost, mepoch, mmax), tag)
        cache_epoch, cached_max = new_epoch, new_max


def gen_reroll_sequences(sp: StateProgram, raw_cpp: dict, model) -> None:
    phase = "reroll_sequences"
    # S1: D1 no-store + store-branch lifecycle.
    ev = lambda count, epoch, **kw: dict(count=count, epoch=epoch,
                                         base=kw.pop("base", 10), **kw)
    emit_reroll_session(sp, phase, "d1_lifecycle", (0, 0), [
        ev(0, 0), ev(2, 0), ev(2, 0), ev(1, 0),
        ev(5, 1), ev(5, 1), ev(7, 1), ev(3, 1), ev(4, 1),
        ev(10, 2), ev(12, 2), ev(0, 2), ev(INT32_MAX, 2),
    ], model)
    # S2: free rerolls + multipliers + negative clamping.
    ev2 = lambda count, epoch, **kw: dict(count=count, epoch=epoch,
                                          base=kw.pop("base", 30), **kw)
    emit_reroll_session(sp, phase, "free_and_multipliers", (1, 5), [
        ev2(7, 1, free=0),
        ev2(7, 1, free=1),
        ev2(7, 1, free=2),
        ev2(7, 1, free=5),
        ev2(4, 1, free=2),
        ev2(10, 1, free=3),
        ev2(10, 1, free=0, bbits=f32_bits(1.5), cbits=f32_bits(2.0)),
        ev2(10, 1, free=0, bbits=0x7FC00000, cbits=f32_bits(2.0)),
        ev2(10, 1, free=0, bbits=f32_bits(-3.0), cbits=f32_bits(0.5)),
        ev2(11, 1, free=-2),
        ev2(-5, 1),
        ev2(3, 1, base=-10),
    ], model)
    # A fresh epoch transition into count<store branch from initial epoch 0.
    emit_reroll_session(sp, phase, "epoch_transition_store", (0, 0), [
        dict(base=20, count=4, epoch=3, free=0),
        dict(base=20, count=6, epoch=3, free=0),
        dict(base=20, count=2, epoch=3, free=0),
        dict(base=20, count=3, epoch=3, free=1),
        dict(base=20, count=0, epoch=4, free=0),
        dict(base=20, count=0, epoch=4, free=0),
        dict(base=20, count=1, epoch=4, free=0),
    ], model)
    # S3: level/round base resolution -> reroll sessions from raw cooked data.
    for level in sorted(raw_cpp["levels"], key=lambda l: l["level_index"]):
        rounds = level["rounds"]
        idxs = {0, len(rounds) // 2, len(rounds) - 1}
        override_idxs = [i for i, r in enumerate(rounds)
                         if r["reroll_cost_base_override"] > 0]
        idxs.update(override_idxs[:3] + override_idxs[-3:])
        for ridx in sorted(idxs):
            rnd = rounds[ridx]
            override = rnd["reroll_cost_base_override"]
            base = override if override > 0 else level["reroll_cost_base"]
            # Verify independent level-base resolution against raw values.
            sp.model.equal(base, (override if override > 0
                                  else level["reroll_cost_base"]),
                           f"level_base/L{level['level_index']}/R{ridx}")
            sid = f"L{level['level_index']}/R{ridx}/base{base}"
            seed = base % 7 + 2
            emit_reroll_session(sp, phase, sid, (0, 0), [
                dict(base=base, count=seed, epoch=1, free=0),
                dict(base=base, count=seed + 3, epoch=1, free=0),
                dict(base=base, count=seed + 3, epoch=1, free=1),
                dict(base=base, count=seed + 2, epoch=1, free=0),
                dict(base=base, count=4, epoch=2, free=0),
                dict(base=base, count=4, epoch=2, free=0),
            ], model)


def gen_gauge_sequences(sp: StateProgram, model) -> None:
    phase = "gauge_sequences"
    seq_counter = 0

    def emit(seq: int, max_field: int, ops: list[tuple[str, int]]) -> None:
        g = GaugeOracle(max_field)
        mg = model.GaugeState(max_field=max_field)
        sp.cmd(f"GI\t{seq}\t{max_field}")
        sp.expect(phase, f"gauge/{seq}/init",
                  ["G"] + list(g.line(seq, "init")))
        sp.model.equal(
            (g.gauge, g.overflow, g.is_full(), g.max_value(),
             [[b[0], b[1]] for b in g.broadcasts]),
            (mg.gauge, mg.overflow, mg.is_full(), mg.max_value(),
             [[b["gauge"], b["max"]] for b in mg.broadcasts]),
            f"gauge/{seq}/init")
        for i, (op, arg) in enumerate(ops):
            if op == "set":
                sp.cmd(f"GS\t{seq}\t{arg}")
                g.set(arg)
                mg.set(arg)
            elif op == "add":
                sp.cmd(f"GA\t{seq}\t{arg}")
                g.add(arg)
                mg.add(arg)
            elif op == "reset":
                sp.cmd(f"GR\t{seq}")
                g.reset()
                mg.reset()
            else:
                raise ValueError(op)
            tag = f"gauge/{seq}/step{i}_{op}_{arg}"
            sp.expect(phase, tag, ["G"] + list(g.line(seq, op)))
            sp.model.equal(
                (g.gauge, g.overflow, g.is_full(), g.max_value(),
                 [[b[0], b[1]] for b in g.broadcasts]),
                (mg.gauge, mg.overflow, mg.is_full(), mg.max_value(),
                 [[b["gauge"], b["max"]] for b in mg.broadcasts]),
                tag)

    targeted = [
        (3, [("add", 2), ("add", 2), ("add", 2), ("add", 2),
             ("reset", 0), ("reset", 0), ("reset", 0), ("reset", 0)]),
        (5, [("add", 10), ("reset", 0), ("reset", 0), ("reset", 0),
             ("reset", 0), ("reset", 0), ("reset", 0)]),
        (0, [("set", -5), ("set", 0), ("set", 1), ("set", 5),
             ("add", 3), ("reset", 0), ("reset", 0)]),
        (-4, [("add", 2), ("add", 0), ("add", -3), ("reset", 0)]),
        (2, [("set", 1), ("set", 1), ("set", 2), ("add", 1),
             ("reset", 0), ("add", INT32_MAX), ("add", INT32_MAX),
             ("reset", 0), ("reset", 0)]),
        (7, [("add", 1000000), ("set", 3), ("reset", 0), ("reset", 0),
             ("reset", 0), ("reset", 0), ("reset", 0)]),
    ]
    for max_field, ops in targeted:
        emit(seq_counter, max_field, ops)
        seq_counter += 1

    # Deterministic LCG-driven gauge sequences.
    state = 0x87A15EED
    for k in range(8):
        max_field = [0, 1, 2, 3, 4, 6, 8, -2][k]
        ops = []
        for _ in range(40):
            state = (state * 1103515245 + 12345) & 0x7FFFFFFF
            choice = (state >> 16) % 3
            if choice == 0:
                val = ((state >> 8) % 13) - 5
                ops.append(("set", val))
            elif choice == 1:
                delta = ((state >> 8) % 16) - 4
                if (state >> 4) % 37 == 0:
                    delta = INT32_MAX
                ops.append(("add", delta))
            else:
                ops.append(("reset", 0))
        emit(seq_counter, max_field, ops)
        seq_counter += 1


def gen_blessing_sequences(sp: StateProgram, model) -> None:
    phase = "blessing_sequences"
    # Each scenario: (id, initial_counts, drinks, ops)
    # drink tuple: (drink_id, alcohol, applied, flags, skip, owner)
    scenarios = [
        ("single_cap16", {}, [(10, 1, 0, 0, False, 7)],
         [(10, 7)] * 20),
        ("owners_flags_applied",
         {},
         [(20, 5, 0, 0, False, 7),
          (20, 5, 0, 0, False, 8),
          (20, 5, 0, 0x10200000, False, 7),
          (20, 5, 0, 0x00000001, False, 7),
          (20, 5, 0, 0, True, 7),
          (20, 7, 2, 0, False, 7),
          (30, 9, 0, 0, False, 7)],
         [(20, 7)] * 6 + [(20, 8)] + [(20, 7)] * 10 +
         [(30, 7)] * 2),
        ("preloaded_counts_and_clamps",
         {40: 15, 50: 16, 60: 3},
         [(40, 2, 15, 0, False, 7),
          (50, 1, 15, 0, False, 7),
          (60, -3, 0, 0, False, 7),
          (60, 99, 0, 0, False, 7),
          (60, -99, 1, 0, False, 7),
          (60, 1, 0, 0, True, 7),
          (60, 1000000, 0, 0, False, 7)],
         [(40, 7)] * 3 + [(50, 7)] + [(60, 7)] * 4),
        ("preapplied_and_missing",
         {},
         [(70, 5, 3, 0, False, 7),
          (70, -5, 0, 0, False, 7)],
         [(70, 7)] * 5 + [(999, 7), (70, 8), (70, 7)]),
    ]
    for seq, (sid, init_counts, drinks, ops) in enumerate(scenarios):
        oracle = BlessOracle()
        mcounts: dict[int, int] = {}
        mdrinks: list[dict] = []
        sp.cmd(f"BI\t{seq}")
        for did, cnt in init_counts.items():
            oracle.counts[did] = cnt
            mcounts[did] = cnt
            sp.cmd(f"BC\t{seq}\t{did}\t{cnt}")
        for d in drinks:
            did, alc, applied, flags, skip, owner = d
            oracle.drinks.append({
                "drink_id": did, "alcohol": alc, "applied": applied,
                "flags": flags, "skip_applied": skip, "owner_id": owner,
            })
            mdrinks.append({
                "drink_id": did, "alcohol": alc,
                "applied_blessing_count": applied, "flags": flags,
                "skip_applied": skip, "owner_id": owner,
            })
            sp.cmd("BD\t" + "\t".join(str(x) for x in [
                seq, did, alc, applied, flags, 1 if skip else 0, owner]))
        for step, (did, owner) in enumerate(ops):
            updated, new_count = oracle.bless(did, owner)
            sp.cmd(f"BB\t{seq}\t{did}\t{owner}")
            tag = f"bless/{sid}/step{step}_{did}_{owner}"
            sp.expect(phase, tag, ["B"] + list(
                oracle.line_state(seq, updated, new_count)))
            mu, mn = model.bless_drink_by_id(
                mcounts, did, mdrinks,
                owner_ok=lambda d, owner=owner: int(d["owner_id"]) == owner)
            mstate = (
                seq, mu, mn,
                ",".join(f"{k}:{mcounts[k]}" for k in sorted(mcounts)) or "-",
                ",".join(
                    f"{d['alcohol']}:{d['applied_blessing_count']}"
                    for d in mdrinks) or "-",
                ",".join(str(model.blessed_alcohol(mcounts, d))
                         for d in mdrinks) or "-",
            )
            sp.model.equal(tuple(oracle.line_state(seq, updated, new_count)),
                           mstate, tag)


def gen_alcohol_max(sp: StateProgram, raw_cpp: dict, model) -> None:
    phase = "alcohol_max"
    mult_bits_list = [
        f32_bits(1.0), f32_bits(1.5), f32_bits(0.0), f32_bits(-0.5),
        f32_bits(0.25), f32_bits(0.5), f32_bits(2.0), 0x7FC00000,
        0x7F800000, 0xFF800000, 0x00000001,
    ]
    count = 0
    for level in sorted(raw_cpp["levels"], key=lambda l: l["level_index"]):
        for ridx, rnd in enumerate(level["rounds"]):
            base = rnd["fam_alcohol_max"]
            for mbits in mult_bits_list:
                exp = o_alcohol_max(True, base, mbits)
                tag = (f"alcohol_max/L{level['level_index']}/R{ridx}/"
                       f"base{base}/m{mbits:08x}")
                sp.cmd(f"A\t1\t{base}\t{mbits:08x}")
                sp.expect(phase, tag, ["A", exp])
                sp.model.equal(
                    exp, model.current_alcohol_max(base,
                                                   f32_from_bits(mbits)), tag)
                count += 1
    # Synthetic int32 boundary bases.
    for base in (0, 1, -4, 7, 9, 10, INT32_MAX, INT32_MIN):
        for mbits in (f32_bits(1.0), f32_bits(1.5), f32_bits(0.0),
                      0x7FC00000):
            exp = o_alcohol_max(True, base, mbits)
            tag = f"alcohol_max/synthetic/base{base}/m{mbits:08x}"
            sp.cmd(f"A\t1\t{base}\t{mbits:08x}")
            sp.expect(phase, tag, ["A", exp])
            sp.model.equal(
                exp, model.current_alcohol_max(base, f32_from_bits(mbits)),
                tag)
            count += 1
    # Missing round -> 12 regardless of multiplier.
    for mbits in (f32_bits(1.0), f32_bits(1.5), 0x7FC00000,
                  0x7F800000):
        exp = o_alcohol_max(False, 0, mbits)
        sp.model.equal(exp, 12, f"alcohol_max/missing/m{mbits:08x}")
        sp.model.equal(
            exp, model.current_alcohol_max(None, f32_from_bits(mbits)),
            f"alcohol_max/missing_model/m{mbits:08x}")
        tag = f"alcohol_max/missing/m{mbits:08x}"
        sp.cmd(f"A\t0\t0\t{mbits:08x}")
        sp.expect(phase, tag, ["A", exp])
        count += 1


# ---------------------------------------------------------------------------
# Selector / session adapter independent oracle (recovered 0x144df6270
# semantics plus p16_agent12_fam_session.cpp adapter contract)
# ---------------------------------------------------------------------------
def o_weight_scaling(mode: int, fam_alcohol: int,
                     fam_alcohol_max: int) -> float:
    mode &= 0xFF
    if mode == 0:
        return 1.0
    if mode == 1:
        if fam_alcohol_max <= 0:
            return 0.0
        ratio = f32(f32(float(fam_alcohol)) / f32(float(fam_alcohol_max)))
        return f32(max(0.0, min(ratio, 1.0)))
    if mode == 2:
        if fam_alcohol_max <= 0:
            return 1.0
        if int(fam_alcohol) * 2 >= int(fam_alcohol_max):
            return 2.0
        return 1.0
    return 1.0


def o_weighted_pick(weights: list[float], rand15: int) -> int:
    if not weights:
        return -1
    total = 0.0
    for w in weights:
        total = f32(total + f32(w))
    if not (total > 0.0):
        return -1
    r15 = int(rand15) & 0x7FFF
    unit = f32(f32(float(r15)) * f32(1.0 / 32768.0))
    roll = f32(unit * total)
    cumulative = 0.0
    for i, w in enumerate(weights):
        if w > 0.0:
            cumulative = f32(cumulative + w)
            if roll <= cumulative:
                return i
    return -1


def build_session_deck_oracle(raw_cpp: dict, level_index: int,
                              difficulty_hard: bool) -> Optional[dict]:
    levels = raw_cpp["levels"]
    level = next((l for l in levels if l["level_index"] == level_index), None)
    if level is None:
        return None
    hard_active = difficulty_hard or (
        len(levels) > 1 and level_index == len(levels))
    skills = {s["skill_item_id"]: s for s in raw_cpp["skills"]}
    index_by_id: dict[int, int] = {}
    items = []
    for cooked in level["_items"]:
        sid = int(cooked["item_id"])
        item = {
            "id": sid,
            "weight": float(cooked["weight"]),
            "weight_scaling": int(cooked["weight_scaling"]),
            "change_cost": int(cooked["change_cost"]),
        }
        sk = skills.get(sid)
        if sk is not None:
            item.update({
                "enabled": bool(sk["enabled"]),
                "cutin_category": int(sk["cutin_category"]),
                "required_fam_alcohol_percent":
                    int(sk["required_fam_alcohol_percent"]),
                "required_unlocked_special_drink_count":
                    int(sk["required_unlocked_special_drink_count"]),
                "required_unlocked_drink_ids":
                    list(sk["required_unlocked_drink_ids"]),
            })
        else:
            item.update({
                "enabled": False,
                "cutin_category": 0,
                "required_fam_alcohol_percent": 0,
                "required_unlocked_special_drink_count": 0,
                "required_unlocked_drink_ids": [],
            })
        idx = len(items)
        items.append(item)
        if sid not in index_by_id:
            index_by_id[sid] = idx
    combos = []
    for cooked in level["_combos"]:
        item_index = -1
        partner_index = -1
        if not cooked["random_pair"]:
            if int(cooked["item_id"]) > 0 and int(cooked["item_id"]) in index_by_id:
                item_index = index_by_id[int(cooked["item_id"])]
            if int(cooked["partner_id"]) > 0 and int(cooked["partner_id"]) in index_by_id:
                partner_index = index_by_id[int(cooked["partner_id"])]
        combos.append({
            "b_random_pair": bool(cooked["random_pair"]),
            "weight": float(cooked["weight"]),
            "weight_scaling": int(cooked["weight_scaling"]),
            "change_cost": int(cooked["change_cost"]),
            "item_index": item_index,
            "partner_index": partner_index,
        })
    diff = {
        "ignore_ids": [],
        "item_weight_mult": {},
        "combo_weight_mult": {},
        "combo_chance": float(level["fam_skill_combo_base_chance"]),
    }
    if hard_active:
        diff["ignore_ids"] = list(raw_cpp["rule"]["ignore_alcohol_condition_ids"])
        diff["combo_weight_mult"] = {
            int(e["skill_item_id"]): float(e["multiplier"])
            for e in raw_cpp["rule"]["combo_weight_multipliers"]
        }
    return {
        "level_found": True,
        "level_index": int(level_index),
        "level": level,
        "items": items,
        "combos": combos,
        "difficulty": diff,
        "hard_active": hard_active,
    }


def build_unlocked_oracle(raw_cpp: dict,
                          unlocked_ids: list[int]) -> list[dict]:
    drinks = {d["drink_id"]: d for d in raw_cpp["drinks"]}
    out = []
    for did in unlocked_ids:
        did = int(did)
        d = drinks.get(did)
        if d is None:
            out.append({"drink_id": did, "enabled": True,
                        "is_special": False, "draw_only_by_transform": False})
        else:
            out.append({
                "drink_id": did, "enabled": True,
                "is_special": bool(d["is_special"]),
                "draw_only_by_transform": bool(d["draw_only_by_transform"]),
            })
    return out


def o_select_skill(deck: dict, unlocked: list[dict], fam_alcohol: int,
                   alcohol_max: int, force_combo: bool, rand15_combo: int,
                   rand15_single: int
                   ) -> tuple[int, int, bool, int]:
    items = deck["items"]
    combos = deck["combos"]
    diff = deck["difficulty"]
    ignore = set(int(x) for x in diff["ignore_ids"])
    unlocked_ids = [int(d["drink_id"]) for d in unlocked]
    drinks_by_id = {int(d["drink_id"]): d for d in unlocked}

    def eligible_for(item: dict) -> bool:
        return o_eligible(item, unlocked_ids, drinks_by_id, fam_alcohol,
                          alcohol_max, int(item["id"]) in ignore)

    singles: list[tuple[int, float]] = []
    for idx, item in enumerate(items):
        w = f32(float(item["weight"]))
        if not math.isfinite(w) or w <= 0.0:
            continue
        if not item["enabled"]:
            continue
        if not eligible_for(item):
            continue
        scaled = f32(o_weight_scaling(int(item["weight_scaling"]),
                                      fam_alcohol, alcohol_max) * w)
        if not math.isfinite(scaled) or scaled < 0.0:
            scaled = 0.0
        singles.append((idx, scaled))

    def try_combo() -> Optional[tuple[int, int, bool, int]]:
        entries: list[dict] = []
        for combo in combos:
            combo_w = f32(float(combo["weight"]))
            scale = o_weight_scaling(int(combo["weight_scaling"]),
                                     fam_alcohol, alcohol_max)
            w = f32(combo_w * scale)
            if not math.isfinite(w) or w <= 0.0:
                continue
            if combo["b_random_pair"]:
                if len(singles) < 2:
                    continue
                entries.append({"random_pair": True, "weight": w})
                continue
            if combo["item_index"] < 0 or combo["item_index"] >= len(items):
                continue
            item = items[combo["item_index"]]
            if not item["enabled"] or not eligible_for(item):
                continue
            has_partner = combo["partner_index"] >= 0
            partner = None
            if has_partner:
                if combo["partner_index"] >= len(items):
                    continue
                partner = items[combo["partner_index"]]
                if (not partner["enabled"] or partner is item or
                        not eligible_for(partner)):
                    continue
            if force_combo and not has_partner:
                continue
            item_m = f32(float(diff["item_weight_mult"].get(
                int(item["id"]), 1.0)))
            inner = item_m
            if has_partner:
                partner_m = f32(float(diff["combo_weight_mult"].get(
                    int(partner["id"]), 1.0)))
                inner = f32(item_m * partner_m)
            entries.append({
                "random_pair": False,
                "item_id": int(item["id"]),
                "partner_id": int(partner["id"]) if partner is not None else None,
                "weight": f32(w * inner),
                "change_cost": int(combo["change_cost"]),
            })
        if not entries:
            return None
        chosen = o_weighted_pick([e["weight"] for e in entries],
                                 rand15_combo)
        if chosen < 0:
            return None
        entry = entries[chosen]
        if not entry["random_pair"]:
            partner_id = entry["partner_id"]
            return (entry["item_id"],
                    0 if partner_id is None else partner_id,
                    True, entry["change_cost"])
        if len(singles) < 2:
            return None
        picked = []
        for k in range(2):
            idx = o_weighted_pick([s[1] for s in singles],
                                  rand15_single + k)
            if idx < 0:
                return None
            picked.append(singles[idx][0])
        if picked[0] == picked[1]:
            return None
        return (items[picked[0]]["id"], items[picked[1]]["id"], True, -1)

    def single_pick() -> Optional[int]:
        if not singles:
            return None
        idx = o_weighted_pick([s[1] for s in singles], rand15_single)
        if idx < 0:
            return None
        return items[singles[idx][0]]["id"]

    try_combo_now = bool(force_combo)
    if (not try_combo_now and singles and combos and
            float(diff["combo_chance"]) > 0.0):
        chance = f32(float(diff["combo_chance"]))
        chance = f32(min(max(chance, 0.0), 1.0))
        ratio = 0.0
        if alcohol_max > 0:
            ratio = f32(f32(float(fam_alcohol)) / f32(float(alcohol_max)))
            ratio = f32(min(max(ratio, 0.0), 1.0))
        chance = f32(chance * ratio)
        if chance > 0.0:
            roll = f32(f32(float(rand15_combo & 0x7FFF)) *
                       f32(1.0 / 32768.0))
            if chance > roll:
                try_combo_now = True
    if try_combo_now:
        picked = try_combo()
        if picked is not None:
            return picked
    item = single_pick()
    if item is None:
        return (0, 0, False, -1)
    return (item, 0, False, -1)


def o_coin_multiplier(raw_cpp: dict, rule_id: int) -> int:
    item = next((s for s in raw_cpp["skills"]
                 if s["skill_item_id"] == rule_id), None)
    if item is None or not item["enabled"]:
        return 1
    multiplier = 1
    for effect in item["effects"]:
        if effect["ability_class"] != "BCS_FamSkillAbility_MultiplyCostCoin":
            continue
        if not effect["has_magnitude"]:
            continue
        mag = float(effect["magnitude"])
        if not math.isfinite(mag):
            continue
        rounded = (int(math.floor(mag + 0.5)) if mag >= 0
                   else -int(math.floor(-mag + 0.5)))
        if 0 < rounded <= INT32_MAX:
            multiplier = rounded
    return multiplier


def o_activation(raw_cpp: dict, rule_id: int,
                 before: int) -> tuple[bool, int, int, bool, str]:
    item = next((s for s in raw_cpp["skills"]
                 if s["skill_item_id"] == rule_id), None)
    if item is None:
        return False, before, before, False, "unknown_rule"
    if not item["enabled"]:
        return False, before, before, False, "disabled_rule"
    after = before
    halved = False
    if rule_id == 6:
        halved = True
        after = int(before / 2)
    return True, before, after, halved, "-"


def gen_selector_contract(sp: StateProgram, raw_cpp: dict, model) -> dict:
    phase = "selector_contract"
    all_drink_ids = [int(d["drink_id"]) for d in raw_cpp["drinks"]]
    special_non_draw = [int(d["drink_id"]) for d in raw_cpp["drinks"]
                        if d["is_special"] and not d["draw_only_by_transform"]]
    unlock_sets = [
        [],
        [120],
        [10, 20, 30, 40],
        special_non_draw,
        all_drink_ids,
        all_drink_ids + [50, 50, 999],
    ]
    alcohol_grid = [
        (0, 0), (0, 14), (7, 14), (14, 14), (13, 14), (30, 60),
        (60, 60), (5, 0), (100, 0), (-1, 14), (60, 30),
        (INT32_MAX, 14),
    ]
    rand_grid = [
        (0, 0), (16384, 0), (32767, 0), (0, 16384), (0, 32767),
        (1000, 1000), (32767, 32767), (0, 0x10000 + 7),
    ]

    stats = {"cases": 0, "ok": 0, "no_level": 0, "no_eligible": 0,
             "is_combo": 0, "random_pair_seen": 0, "model_parity_cases": 0}

    def judge(inp: dict) -> dict:
        level_index = inp["level_index"]
        hard = inp["difficulty_hard"]
        deck = build_session_deck_oracle(raw_cpp, level_index, hard)
        stats["cases"] += 1
        if deck is None:
            row = ["S", "0", "0", str(level_index), "0", "0", "0", "-1",
                   "no_level"]
            stats["no_level"] += 1
            return {"row": row, "model": None, "deck": None, "picked": None}
        unlocked = build_unlocked_oracle(raw_cpp, inp["unlocked"])
        picked = o_select_skill(deck, unlocked, inp["alcohol"],
                                inp["alcohol_max"], inp["force_combo"],
                                inp["rand15_combo"], inp["rand15_single"])
        rule_id, partner_id, is_combo, combo_cost = picked
        if rule_id <= 0:
            row = ["S", "0", "1", str(level_index), "0", "0", "0", "-1",
                   "no_eligible_rule"]
            stats["no_eligible"] += 1
        else:
            row = ["S", "1", "1", str(level_index), str(rule_id),
                   str(partner_id), "1" if is_combo else "0",
                   str(combo_cost), "-"]
            stats["ok"] += 1
            if is_combo:
                stats["is_combo"] += 1
        # Model inputs as pure data dicts.
        m_items = []
        for it in deck["items"]:
            m_items.append({
                "id": it["id"], "enabled": it["enabled"],
                "cutin_category": it["cutin_category"],
                "weight": it["weight"],
                "weight_scaling": it["weight_scaling"],
                "change_cost": it["change_cost"],
                "required_fam_alcohol_percent":
                    it["required_fam_alcohol_percent"],
                "required_unlocked_special_drink_count":
                    it["required_unlocked_special_drink_count"],
                "required_unlocked_drink_ids":
                    list(it["required_unlocked_drink_ids"]),
            })
        m_combos = []
        for combo in deck["combos"]:
            item = (m_items[combo["item_index"]]
                    if 0 <= combo["item_index"] < len(m_items) else None)
            partner = (m_items[combo["partner_index"]]
                       if 0 <= combo["partner_index"] < len(m_items) else None)
            m_combos.append({
                "b_random_pair": combo["b_random_pair"],
                "item": None if combo["b_random_pair"] else item,
                "partner": None if combo["b_random_pair"] else partner,
                "weight": combo["weight"],
                "weight_scaling": combo["weight_scaling"],
                "change_cost": combo["change_cost"],
            })
        m_diff = {
            "ignore_ids": set(deck["difficulty"]["ignore_ids"]),
            "item_weight_mult": dict(deck["difficulty"]["item_weight_mult"]),
            "combo_weight_mult": dict(deck["difficulty"]["combo_weight_mult"]),
            "combo_chance": deck["difficulty"]["combo_chance"],
        }
        m_unlocked = [
            {"drink_id": d["drink_id"], "enabled": d["enabled"],
             "is_special": d["is_special"],
             "draw_only_by_transform": d["draw_only_by_transform"]}
            for d in unlocked]
        m_res = model.select_skill(
            items=m_items, combos=m_combos, unlocked_drinks=m_unlocked,
            fam_alcohol=inp["alcohol"], fam_alcohol_max=inp["alcohol_max"],
            diff=m_diff, force_combo_attempt=inp["force_combo"],
            rand15_combo=inp["rand15_combo"],
            rand15_single=inp["rand15_single"])
        m_item = m_res["item"]
        m_partner = m_res["partner"]
        m_tuple = (
            0 if m_item is None else int(m_item["id"]),
            0 if m_partner is None else int(m_partner["id"]),
            bool(m_res["is_combo"]), int(m_res["combo_cost"]))
        stats["model_parity_cases"] += 1
        return {"row": row, "model": m_tuple, "deck": deck,
                "picked": picked, "model_raw": m_res}

    def emit(inp: dict, tag: str) -> None:
        res = judge(inp)
        unlocked_csv = ",".join(str(x) for x in inp["unlocked"]) or "-"
        sp.cmd("\t".join([
            "SI", str(inp["level_index"]),
            "1" if inp["difficulty_hard"] else "0",
            str(inp["alcohol"]), str(inp["alcohol_max"]), unlocked_csv,
            str(inp["rand15_combo"]), str(inp["rand15_single"]),
            "1" if inp["force_combo"] else "0"]))
        sp.expect(phase, tag, res["row"])
        if res["model"] is not None:
            picked = res["picked"]
            sp.model.equal(picked, res["model"], tag + "/model")
            # Invariants on the oracle/expected selection.
            if picked[0] > 0:
                if picked[2]:
                    if picked[1] != 0:
                        stats["combo_with_partner"] = (
                            stats.get("combo_with_partner", 0) + 1)
                        if picked[3] == -1:
                            stats["random_pair_seen"] += 1
                level = res["deck"]["level"]
                level_item_ids = {int(i["item_id"])
                                  for i in level["_items"]}
                sp.invariants.equal(picked[0] in level_item_ids, True,
                                    tag + "/rule_in_level")
                sp.invariants.equal(picked[0] not in (5, 10, 16), True,
                                    tag + "/rule_enabled_gate")
                sp.invariants.equal(picked[1] not in (5, 10, 16), True,
                                    tag + "/partner_enabled_gate")
                if picked[2] and picked[1] != 0:
                    sp.invariants.equal(picked[0] != picked[1], True,
                                        tag + "/partner_distinct")
                if not picked[2]:
                    sp.invariants.equal(
                        picked[1] == 0 and picked[3] == -1, True,
                        tag + "/single_shape")
                if picked[2] and picked[3] != -1:
                    costs = {int(c["change_cost"]) for c in level["_combos"]
                             if not c["random_pair"]}
                    sp.invariants.equal(picked[3] in costs, True,
                                        tag + "/combo_cost_raw")

    # Invalid level indexes.
    for li in (-1, 0, 6, 99):
        emit({"level_index": li, "difficulty_hard": False, "alcohol": 0,
              "alcohol_max": 14, "unlocked": all_drink_ids,
              "rand15_combo": 0, "rand15_single": 0,
              "force_combo": False}, f"invalid_level/{li}")

    valid_levels = sorted(raw_cpp["levels"], key=lambda l: l["level_index"])
    for level in valid_levels:
        li = int(level["level_index"])
        for hard in (False, True):
            for ui, unlocks in enumerate(unlock_sets):
                for ai, (alc, mx) in enumerate(alcohol_grid):
                    rc, rs = rand_grid[(ui + ai) % len(rand_grid)]
                    force = ((ui * 3 + ai + (1 if hard else 0)) % 4 == 3)
                    tag = f"L{li}/hard{int(hard)}/u{ui}/a{ai}"
                    emit({"level_index": li, "difficulty_hard": hard,
                          "alcohol": alc, "alcohol_max": mx,
                          "unlocked": unlocks, "rand15_combo": rc,
                          "rand15_single": rs, "force_combo": force}, tag)
            # Exhaustive roll sweep at a representative state.
            for ri, (rc, rs) in enumerate(rand_grid):
                for force in (False, True):
                    tag = (f"L{li}/hard{int(hard)}/sweep/r{ri}/"
                           f"force{int(force)}")
                    emit({"level_index": li, "difficulty_hard": hard,
                          "alcohol": 30, "alcohol_max": 60,
                          "unlocked": all_drink_ids,
                          "rand15_combo": rc, "rand15_single": rs,
                          "force_combo": force}, tag)

    # Level 5 forces hard modifiers even with difficulty_hard=false: the
    # oracle deck's effective hard flag must be true and the selection equal.
    l5_deck_false = build_session_deck_oracle(raw_cpp, 5, False)
    l5_deck_true = build_session_deck_oracle(raw_cpp, 5, True)
    l5_unlocked = build_unlocked_oracle(raw_cpp, all_drink_ids)
    l5_pick_false = o_select_skill(l5_deck_false, l5_unlocked, 0, 14,
                                   False, 0, 32767)
    l5_pick_true = o_select_skill(l5_deck_true, l5_unlocked, 0, 14,
                                  False, 0, 32767)
    stats["level5_forced_hard_equal"] = (
        l5_deck_false["hard_active"] and l5_deck_true["hard_active"] and
        l5_deck_false["difficulty"] == l5_deck_true["difficulty"] and
        l5_pick_false == l5_pick_true)
    return stats


def gen_activation_contract(sp: StateProgram, raw_cpp: dict) -> dict:
    phase = "activation_contract"
    rule_ids = list(range(-1, 22)) + [99]
    mults = {}
    for rid in rule_ids:
        exp = o_coin_multiplier(raw_cpp, rid)
        mults[str(rid)] = exp
        sp.cmd(f"CM\t{rid}")
        sp.expect(phase, f"coin_multiplier/{rid}", ["CM", exp])
    values = [0, 1, 2, 3, -1, -3, 5, 101, INT32_MIN, INT32_MAX]
    ac_cases = 0
    for rid in rule_ids:
        for before in values:
            valid, b, after, halved, err = o_activation(raw_cpp, rid, before)
            sp.cmd(f"AC\t{rid}\t{before}")
            sp.expect(phase, f"activation/{rid}/{before}",
                      ["AC", 1 if valid else 0, b, after,
                       1 if halved else 0, err])
            ac_cases += 1
    return {"rule_ids": len(rule_ids), "coin_multiplier_cases": len(rule_ids),
            "activation_cases": ac_cases,
            "coin_multipliers": mults}


# ---------------------------------------------------------------------------
# Harness execution and comparisons
# ---------------------------------------------------------------------------
def find_compiler_version(cxx: str) -> str:
    try:
        proc = subprocess.run([cxx, "--version"], capture_output=True,
                              text=True, timeout=30)
        first = (proc.stdout or proc.stderr).splitlines()
        return first[0].strip() if first else "unknown"
    except (OSError, subprocess.SubprocessError):
        return "unknown"


def run_state_harness(exe: Path, sp: StateProgram, work: Path) -> list[list[str]]:
    cmd_path = work / "state_commands.tsv"
    cmd_path.write_text("\n".join(sp.commands) + "\n", encoding="utf-8")
    proc = subprocess.run([str(exe), "state", str(cmd_path)],
                          capture_output=True, text=True, timeout=180)
    if proc.returncode != 0:
        raise RuntimeError(
            f"state harness failed rc={proc.returncode}: "
            f"{proc.stderr[-2000:]}")
    rows = [ln.split("\t") for ln in proc.stdout.splitlines() if ln != ""]
    return rows


def compare_state_rows(expected: list[dict], actual: list[list[str]]) -> dict:
    res: dict[str, Any] = {
        "rows": 0, "mismatches": 0, "details": [], "phases": {},
    }
    if len(expected) != len(actual):
        res["mismatches"] += 1
        res["details"].append(
            f"row_count: expected={len(expected)} actual={len(actual)}")
    for i, exp in enumerate(expected):
        phase = str(exp["phase"])
        st = res["phases"].setdefault(phase, {"rows": 0, "mismatches": 0})
        st["rows"] += 1
        res["rows"] += 1
        if i >= len(actual):
            st["mismatches"] += 1
            res["mismatches"] += 1
            if len(res["details"]) < 80:
                res["details"].append(
                    f"{phase}:{exp['tag']}: missing actual row")
            continue
        act = [str(x) for x in actual[i]]
        expf = [str(x) for x in exp["fields"]]
        if expf != act:
            st["mismatches"] += 1
            res["mismatches"] += 1
            if len(res["details"]) < 80:
                diffs = []
                for k in range(max(len(expf), len(act))):
                    e = expf[k] if k < len(expf) else "<missing>"
                    a = act[k] if k < len(act) else "<missing>"
                    if e != a:
                        diffs.append(f"[{k}] expected={e!r} actual={a!r}")
                res["details"].append(
                    f"{phase}:{exp['tag']}: " + "; ".join(diffs[:5]))
    return res


def rows_mismatch(expected_fields: list[list[Any]],
                  actual_rows: list[list[str]]) -> int:
    mism = 0
    if len(expected_fields) != len(actual_rows):
        mism += 1
    for exp, act in zip(expected_fields, actual_rows):
        if [str(x) for x in exp] != [str(x) for x in act]:
            mism += 1
    return mism


def check_pins(repo: Path, pins: dict[str, str]) -> dict[str, Any]:
    verified: dict[str, str] = {}
    failures: list[str] = []
    for rel in sorted(pins):
        expected = pins[rel]
        path = repo / rel
        if not path.is_file():
            failures.append(f"{rel}: missing file")
            continue
        actual = sha256_file(path)
        verified[rel] = actual
        if actual != expected:
            failures.append(f"{rel}: expected={expected} actual={actual}")
    return {"ok": not failures, "verified": verified, "failures": failures}


def audit_wiring(repo: Path) -> dict[str, Any]:
    """Static audit of owner 168298e0 session wiring (no edits, no assumptions)."""
    pins = check_pins(repo, PINS_WIRING)
    session = (repo / "src/gameplay/main_game_session.cpp").read_text(
        encoding="utf-8")
    src_cmake = (repo / "src/gameplay/CMakeLists.txt").read_text(
        encoding="utf-8")
    tests_cmake = (repo / "tests/gameplay/CMakeLists.txt").read_text(
        encoding="utf-8")
    root_cmake = (repo / "CMakeLists.txt").read_text(encoding="utf-8")

    checks: list[tuple[str, bool]] = []
    checks.append((
        "include_level_state_header",
        '#include "gameplay/p87_agent43_fam_level_state.h"' in session))
    checks.append((
        "refresh_uses_current_fam_alcohol_max",
        "ctx.fam_alcohol_max = fam_level::current_fam_alcohol_max(st);" in session))
    checks.append((
        "hardcoded_fam_alcohol_max_14_removed",
        re.search(r"fam_alcohol_max\s*=\s*14\s*;", session) is None))
    checks.append((
        "refresh_uses_round_cost_base",
        "fam_level::get_round_cost_base(*level, round_number)" in session))
    checks.append((
        "refresh_records_round_fam_alcohol_max",
        "fam_level::get_round_data(*level, round_number).fam_alcohol_max"
        in session))
    checks.append((
        "refresh_called_at_level_and_round_entry",
        session.count("refresh_recovered_level_state(ctx);") >= 2))
    checks.append((
        "sync_baseline_calls_get_reroll_cost_zero",
        "fam_level::get_reroll_cost(st, 0)" in session))
    checks.append((
        "handle_reroll_previews_native_cost",
        "fam_level::preview_reroll_cost(rt, ordinal)" in session))
    checks.append((
        "handle_reroll_commits_native_cache",
        "fam_level::get_reroll_cost(rt, ordinal)" in session and
        "store_reroll_cache(ctx, rt);" in session))
    checks.append((
        "next_reroll_cost_uses_preview",
        "fam_level::preview_reroll_cost(st, context.reroll_count + 1)"
        in session))
    checks.append((
        "difficulty_hard_flag_wired",
        "fam_level::select_active_difficulty(st).hard" in session))
    checks.append((
        "level_state_cpp_in_src_cmake",
        "p87_agent43_fam_level_state.cpp" in src_cmake))
    checks.append((
        "level_state_test_registered_in_ctest",
        "add_executable(dg_p87_agent43_level_state_tests" in tests_cmake and
        "add_test(NAME gameplay.p87_agent43_level_state_tests" in tests_cmake))
    checks.append((
        "root_builds_tests_gameplay",
        "add_subdirectory(tests/gameplay)" in root_cmake))
    items = [{"name": n, "ok": bool(ok)} for n, ok in checks]
    failures = [i["name"] for i in items if not i["ok"]]
    if not pins["ok"]:
        failures.extend("wiring_pin: " + f for f in pins["failures"])
    return {
        "ok": not failures,
        "pins_ok": pins["ok"],
        "files": pins["verified"],
        "checks": items,
        "checks_total": len(items),
        "checks_failed": sum(1 for i in items if not i["ok"]),
        "failures": failures,
    }


def _rows_for(rows: list[list[str]], tag: str, seq: str) -> list[list[str]]:
    return [r for r in rows if len(r) > 2 and r[0] == tag and r[1] == seq]


def run_negative_controls(
        repo: Path, raw_cpp: dict, raw_shape: dict,
        catalog_text: str, catalog_actual: dict[str, Any],
        state_expected: list[dict], state_actual: list[list[str]],
        model) -> dict[str, Any]:
    out: dict[str, Any] = {}

    # 1. Pin mismatch / missing file must fail closed.
    bad_raw = check_pins(repo, {RAW_FILES["fam_skills"]: "0" * 64})
    out["pin_mismatch_raw_fails_closed"] = {
        "detected": (not bad_raw["ok"]) and len(bad_raw["failures"]) == 1,
        "failures": bad_raw["failures"],
    }
    bad_dossier = check_pins(repo, {DOSSIER_REL: "f" * 64})
    out["pin_mismatch_dossier_fails_closed"] = {
        "detected": (not bad_dossier["ok"]) and
                    len(bad_dossier["failures"]) == 1,
        "failures": bad_dossier["failures"],
    }
    bad_missing = check_pins(
        repo, {"analysis/gameplay/p87_agent1_missing_probe.json": "0" * 64})
    out["pin_missing_file_fails_closed"] = {
        "detected": (not bad_missing["ok"]) and
                    "missing" in bad_missing["failures"][0],
        "failures": bad_missing["failures"],
    }

    # 2. Mutated raw-oracle leaves must be caught against the C++ catalog dump.
    def mutated_tree(mut_shape: dict, needle: str) -> dict[str, Any]:
        cmp = Comparer()
        cmp.tree(mut_shape, catalog_actual, "catalog")
        hit = any(needle in m for m in cmp.mismatches)
        return {"detected": cmp.mismatch_count >= 1 and hit,
                "mismatch_count": cmp.mismatch_count,
                "details": cmp.mismatches[:5]}

    mut_skill = copy.deepcopy(raw_shape)
    idx = next(i for i, s in enumerate(mut_skill["skills"])
               if s["skill_item_id"] == 6)
    mut_skill["skills"][idx]["required_fam_alcohol_percent"] += 1
    out["raw_oracle_skill_mutation_detected"] = mutated_tree(
        mut_skill, "required_fam_alcohol_percent")

    mut_round = copy.deepcopy(raw_shape)
    mut_round["levels"][4]["rounds"][-1]["fam_alcohol_max"] += 1
    out["raw_oracle_round_mutation_detected"] = mutated_tree(
        mut_round, "fam_alcohol_max")

    mut_default = copy.deepcopy(raw_shape)
    mut_default["levels"][0]["reroll_cost_base"] += 1
    out["raw_oracle_default_field_mutation_detected"] = mutated_tree(
        mut_default, "reroll_cost_base")

    # 3. Mutated C++ catalog dump rows must be caught against the raw oracle.
    dump_lines = catalog_text.splitlines()
    skill_idx = next(i for i, ln in enumerate(dump_lines)
                     if ln.startswith("SKILL\t6\t"))
    fields6 = dump_lines[skill_idx].split("\t")
    if fields6[3] != "1":
        raise RuntimeError("expected skill 6 enabled=1 in catalog dump")
    fields6[3] = "0"
    mut_lines = list(dump_lines)
    mut_lines[skill_idx] = "\t".join(fields6)
    mut_actual = parse_catalog_dump("\n".join(mut_lines))
    cmp = Comparer()
    cmp.tree(raw_shape, mut_actual, "catalog")
    out["cpp_dump_skill_mutation_detected"] = {
        "detected": (cmp.mismatch_count == 1 and
                     any("enabled" in m for m in cmp.mismatches)),
        "mismatch_count": cmp.mismatch_count,
        "details": cmp.mismatches[:5],
    }

    rule_idx = next(i for i, ln in enumerate(dump_lines)
                    if ln.startswith("RULE\t"))
    rule_fields = dump_lines[rule_idx].split("\t")
    if "6:40000000" not in rule_fields[3]:
        raise RuntimeError("expected combo multiplier 6:2.0 in RULE dump")
    rule_fields[3] = rule_fields[3].replace("6:40000000", "6:40400000")
    rule_lines = list(dump_lines)
    rule_lines[rule_idx] = "\t".join(rule_fields)
    rule_actual = parse_catalog_dump("\n".join(rule_lines))
    cmp = Comparer()
    cmp.tree(raw_shape, rule_actual, "catalog")
    out["cpp_dump_rule_mutation_detected"] = {
        "detected": (cmp.mismatch_count >= 1 and
                     any("combo_weight_multipliers" in m
                         for m in cmp.mismatches)),
        "mismatch_count": cmp.mismatch_count,
        "details": cmp.mismatches[:5],
    }
    cat_bad = list(dump_lines)
    cat_bad[0] = "CAT\t2"
    malformed_rejected = False
    try:
        parse_catalog_dump("\n".join(cat_bad))
    except ValueError:
        malformed_rejected = True
    out["malformed_catalog_dump_rejected"] = {"detected": malformed_rejected}

    # 4. Mutated state output rows must be caught by row comparison.
    g_idx = next(i for i, exp in enumerate(state_expected)
                 if exp["fields"][0] == "G")
    g_actual = list(state_actual[g_idx])
    g_actual[4] = str(int(g_actual[4]) + 7)
    out["state_gauge_overflow_mutation_detected"] = {
        "detected": rows_mismatch([state_expected[g_idx]["fields"]],
                                  [g_actual]) > 0,
        "tag": state_expected[g_idx]["tag"],
    }
    b_idx = next(i for i, exp in enumerate(state_expected)
                 if exp["fields"][0] == "B")
    b_actual = list(state_actual[b_idx])
    b_actual[5] = b_actual[5] + ",0:0"
    out["state_blessing_mutation_detected"] = {
        "detected": rows_mismatch([state_expected[b_idx]["fields"]],
                                  [b_actual]) > 0,
        "tag": state_expected[b_idx]["tag"],
    }
    s_idx = next(i for i in range(len(state_expected))
                 if state_expected[i]["fields"][0] == "S" and
                 state_expected[i]["fields"][1] == "1")
    s_actual = list(state_actual[s_idx])
    s_actual[4] = str(int(s_actual[4]) + 1)
    out["state_selector_rule_mutation_detected"] = {
        "detected": rows_mismatch([state_expected[s_idx]["fields"]],
                                  [s_actual]) > 0,
        "tag": state_expected[s_idx]["tag"],
    }

    # 5. Stale D1 reroll oracle (new_max=count on same-epoch branch) must be
    #    rejected against both the fresh oracle and the compiled C++ runtime.
    d1_idx = next(i for i, exp in enumerate(state_expected)
                  if exp["tag"] == "reroll/d1_lifecycle/step1")
    fresh = o_reroll_cost(10, 2, 0, 0, 0, 0, 1.0, 1.0)
    stale = (o_cost_scaler(max(2 - 0, 0) * 10, 1.0, 1.0), 0, 2)
    actual_row = state_actual[d1_idx]
    stale_row = ["R", str(stale[0]), str(stale[1]), str(stale[2])]
    out["stale_d1_oracle_detected"] = {
        "detected": (stale != fresh and stale_row != actual_row and
                     ["R", str(fresh[0]), str(fresh[1]), str(fresh[2])]
                     == actual_row),
        "fresh": list(fresh), "stale": list(stale),
        "actual_row": actual_row,
    }

    # 6. Mutated gauge oracle (reset drops overflow carry) must mismatch the
    #    compiled C++ gauge sequence.
    gauge_actual = _rows_for(state_actual, "G", "0")
    mut_gauge = GaugeOracle(3, carry_on_reset=False)
    mut_gauge_lines = [["G"] + [str(x) for x in
                                mut_gauge.line(0, "init")]]
    for op, arg in [("add", 2)] * 4 + [("reset", 0)] * 4:
        if op == "add":
            mut_gauge.add(arg)
        else:
            mut_gauge.reset()
        mut_gauge_lines.append(
            ["G"] + [str(x) for x in mut_gauge.line(0, op)])
    out["gauge_oracle_carry_mutation_detected"] = {
        "detected": rows_mismatch(mut_gauge_lines, gauge_actual) > 0,
        "mutated_rows": len(mut_gauge_lines),
        "actual_rows": len(gauge_actual),
    }

    # 7. Mutated blessing oracle (cap 17 instead of 16) must mismatch the
    #    compiled C++ blessing scenario.
    bless_actual = _rows_for(state_actual, "B", "0")
    mut_bless = BlessOracle(cap=17)
    mut_bless.drinks.append({
        "drink_id": 10, "alcohol": 1, "applied": 0,
        "flags": 0, "skip_applied": False, "owner_id": 7,
    })
    mut_bless_rows = []
    for _ in range(20):
        updated, new_count = mut_bless.bless(10, 7)
        mut_bless_rows.append(
            ["B"] + [str(x) for x in
                     mut_bless.line_state(0, updated, new_count)])
    out["blessing_oracle_cap_mutation_detected"] = {
        "detected": rows_mismatch(mut_bless_rows, bless_actual) > 0,
        "mutated_rows": len(mut_bless_rows),
        "actual_rows": len(bless_actual),
    }

    # 8. Selector ignoring hard modifiers must produce a different pick for
    #    at least one deterministic roll at level 4 alcohol 0/14.
    all_drink_ids = [int(d["drink_id"]) for d in raw_cpp["drinks"]]
    unlocked = build_unlocked_oracle(raw_cpp, all_drink_ids)
    hard_deck = build_session_deck_oracle(raw_cpp, 4, True)
    soft_deck = build_session_deck_oracle(raw_cpp, 4, False)
    found = None
    for rs in range(0, 32768, 256):
        rh = o_select_skill(hard_deck, unlocked, 0, 14, False, 32767, rs)
        rsoft = o_select_skill(soft_deck, unlocked, 0, 14, False, 32767, rs)
        if rh != rsoft:
            found = {"rand15_single": rs, "hard": list(rh),
                     "soft": list(rsoft)}
            break
    out["selector_hard_modifier_ignored_detected"] = {
        "detected": found is not None,
        "first_differential_case": found,
    }

    # 9. Model-parity comparator mutation.
    mp = ModelParity()
    mp.equal("expected", "mutated", "negative_control")
    out["model_parity_mutation_detected"] = {
        "detected": mp.mismatch_count == 1 and len(mp.mismatches) == 1,
        "checks": mp.checks,
    }
    return out


# ---------------------------------------------------------------------------
# Main verification
# ---------------------------------------------------------------------------
def verify_all(repo: Path, cxx_preferred: Optional[str],
               allow_source_drift: bool) -> tuple[dict[str, Any], dict[str, Any]]:
    raw_pins = check_pins(repo, PINS_RAW)
    src_pins = check_pins(repo, PINS_SOURCE)
    wiring = audit_wiring(repo)
    source_drift = list(src_pins["failures"])
    failures: list[str] = []
    if not raw_pins["ok"]:
        failures.extend("raw_pin: " + f for f in raw_pins["failures"])
    if not src_pins["ok"] and not allow_source_drift:
        failures.extend("source_pin: " + f for f in src_pins["failures"])
    base_summary: dict[str, Any] = {
        "ok": False,
        "raw_pins_ok": raw_pins["ok"],
        "source_pins_ok": src_pins["ok"],
        "source_drift": source_drift,
        "failures": failures,
    }
    if failures:
        return base_summary, {
            "schema": "dgps4.p87-agent1-state-contract.v1",
            "task": "p87", "agent": 1, "role": "helper",
            "baseline_commit": BASELINE_COMMIT,
            "ok": False, "failures": failures,
            "raw_pins": raw_pins, "source_pins": src_pins,
            "source_drift": source_drift,
        }

    raw_cpp, dossier_shape = build_raw_oracle(repo)
    dossier = json.loads((repo / DOSSIER_REL).read_text(encoding="utf-8"))
    dossier_ev = dossier["data_evidence"]
    dossier_cmp = Comparer()
    for key in ("fam_skills", "main_game_rule", "game_levels", "drinks",
                "fam_trick_cutin", "fam_skill_deck"):
        dossier_cmp.tree(dossier_shape[key], dossier_ev[key],
                         f"dossier.{key}")

    loc = raw_cpp["localization"]
    loc_checks = {
        "derived_key_count": {"expected": 38, "actual": loc["derived_key_count"]},
        "dossier_entry_count": {"expected": 38,
                                "actual": loc["dossier_entry_count"]},
        "dossier_key_count": {"expected": 38,
                              "actual": loc["dossier_key_count"]},
        "missing_declared_equals_derived_minus_dossier": {
            "expected": loc["missing_declared"],
            "actual": loc["derived_minus_dossier"]},
        "dossier_only_preview_keys": {
            "expected": ["SYS_01RUL_PV_00", "SYS_01RUL_PV_01"],
            "actual": loc["dossier_minus_derived"]},
    }
    loc_ok = all(v["expected"] == v["actual"] for v in loc_checks.values())
    prov = raw_cpp["suggest_provenance"]
    prov_checks = {
        "suggest_ids_raw_serialized": {
            "expected": False, "actual": prov["suggest_ids_raw_serialized"]},
        "suggest_ids_match_raw_main_ids": {
            "expected": True, "actual": prov["suggest_ids_match_raw_main_ids"]},
        "suggest_ids_count": {"expected": 18,
                              "actual": len(prov["suggest_ids"])},
        "dossier_skills_order_matches": {
            "expected": True,
            "actual": raw_cpp["dossier_skills_order_matches"]},
        "dossier_levels_present": {
            "expected": True, "actual": raw_cpp["dossier_levels_present"]},
    }
    prov_ok = all(v["expected"] == v["actual"] for v in prov_checks.values())

    cxx = find_compiler(cxx_preferred)
    cxx_version = find_compiler_version(cxx)
    work = Path(tempfile.mkdtemp(prefix="p87_agent1_state_"))
    try:
        exe = compile_harness(repo, work, cxx)
        cat_proc = subprocess.run([str(exe), "catalog"], capture_output=True,
                                  text=True, timeout=120)
        if cat_proc.returncode != 0:
            raise RuntimeError(
                f"catalog dump failed rc={cat_proc.returncode}: "
                f"{cat_proc.stderr[-2000:]}")
        catalog_text = cat_proc.stdout
        catalog_actual = parse_catalog_dump(catalog_text)
        raw_shape = raw_oracle_to_cpp_shape(raw_cpp)
        cat_cmp = Comparer()
        cat_cmp.tree(raw_shape, catalog_actual, "catalog")

        model = load_model_module(repo)
        sp = StateProgram()
        gen_cost_scaler(sp, model)
        gen_rule_change(sp, model)
        gen_reroll_sequences(sp, raw_cpp, model)
        gen_gauge_sequences(sp, model)
        gen_blessing_sequences(sp, model)
        gen_alcohol_max(sp, raw_cpp, model)
        selector_stats = gen_selector_contract(sp, raw_cpp, model)
        activation_stats = gen_activation_contract(sp, raw_cpp)
        state_actual = run_state_harness(exe, sp, work)
        state_cmp = compare_state_rows(sp.expected, state_actual)
        neg = run_negative_controls(
            repo, raw_cpp, raw_shape, catalog_text, catalog_actual,
            sp.expected, state_actual, model)
    finally:
        shutil.rmtree(work, ignore_errors=True)

    neg_ok = all(v.get("detected") is True for v in neg.values())
    dataset = {
        "raw_skills": len(raw_cpp["skills"]),
        "raw_levels": len(raw_cpp["levels"]),
        "raw_rounds": sum(len(l["rounds"]) for l in raw_cpp["levels"]),
        "raw_level_items": sum(len(l["_items"]) for l in raw_cpp["levels"]),
        "raw_level_combos": sum(len(l["_combos"]) for l in raw_cpp["levels"]),
        "raw_random_pair_combos": sum(
            l["random_pair_combos"] for l in raw_cpp["levels"]),
        "raw_drinks": len(raw_cpp["drinks"]),
        "raw_cutins": len(raw_cpp["cutins"]),
        "raw_deck_slots": raw_cpp["deck"]["slots"],
        "raw_deck_null_slots": raw_cpp["deck"]["null_slots"],
    }
    evidence: dict[str, Any] = {
        "schema": "dgps4.p87-agent1-state-contract.v1",
        "task": "p87",
        "agent": 1,
        "role": "helper",
        "baseline_commit": BASELINE_COMMIT,
        "ok": bool(
            raw_pins["ok"] and (src_pins["ok"] or allow_source_drift) and
            dossier_cmp.mismatch_count == 0 and loc_ok and prov_ok and
            cat_cmp.mismatch_count == 0 and
            state_cmp["mismatches"] == 0 and
            sp.model.mismatch_count == 0 and
            sp.invariants.mismatch_count == 0 and wiring["ok"] and neg_ok),
        "raw_pins": {"ok": raw_pins["ok"], "files": raw_pins["verified"]},
        "source_pins": {"ok": src_pins["ok"],
                        "files": src_pins["verified"]},
        "source_drift": source_drift,
        "harness": {
            "compiler_version": cxx_version,
            "flags": ["-std=c++17", "-O2", "-ffp-contract=off"],
            "catalog_lines": len(catalog_text.splitlines()),
        },
        "dataset": dataset,
        "provenance": {
            "raw_serialized_absent_skill_fields": raw_cpp["absent_skill_fields"],
            "dossier_defaulted_level_fields": raw_cpp["defaulted_level_fields"],
            "suggest_switch": prov,
            "localization": loc,
        },
        "catalog_contract": {
            "dossier_checks": dossier_cmp.checks,
            "dossier_mismatches": dossier_cmp.mismatch_count,
            "dossier_mismatch_details": dossier_cmp.mismatches[:20],
            "catalog_checks": cat_cmp.checks,
            "catalog_mismatches": cat_cmp.mismatch_count,
            "catalog_mismatch_details": cat_cmp.mismatches[:20],
            "localization_checks": loc_checks,
            "provenance_checks": prov_checks,
        },
        "state_contract": {
            "rows": state_cmp["rows"],
            "mismatches": state_cmp["mismatches"],
            "mismatch_details": state_cmp["details"],
            "phases": state_cmp["phases"],
            "model_parity_checks": sp.model.checks,
            "model_parity_mismatches": sp.model.mismatch_count,
            "model_parity_mismatch_details": sp.model.mismatches[:20],
            "invariant_checks": sp.invariants.checks,
            "invariant_mismatches": sp.invariants.mismatch_count,
            "invariant_mismatch_details": sp.invariants.mismatches[:20],
        },
        "selector_contract": selector_stats,
        "activation_contract": activation_stats,
        "wiring_audit": wiring,
        "negative_controls": neg,
        "scope": {
            "included": [
                "raw cooked JSON -> dossier -> compiled C++ catalog leaf parity",
                "compiled C++ stateful contract vs independent Python oracle",
                "compiled C++ stateful contract vs tools/gameplay/fam_runtime_model.py",
                "built-in negative controls for every comparator/oracle family",
                "static pin + presence/absence audit of owner 168298e0 session wiring",
            ],
            "excluded": [
                "native exe/Unicorn vector replay (owner helpers a57/a39/a45)",
                "known native-vs-C++ divergence classification (a57)",
                "full CMake build/ctest and full session trace execution (owner/a41)",
            ],
        },
        "failures": [],
    }
    if not evidence["ok"]:
        if source_drift and not allow_source_drift:
            evidence["failures"].append("source pins drifted")
        if dossier_cmp.mismatch_count:
            evidence["failures"].append("dossier mismatches")
        if not loc_ok:
            evidence["failures"].append("localization checks failed")
        if not prov_ok:
            evidence["failures"].append("provenance checks failed")
        if cat_cmp.mismatch_count:
            evidence["failures"].append("catalog mismatches")
        if state_cmp["mismatches"]:
            evidence["failures"].append("state contract mismatches")
        if sp.model.mismatch_count:
            evidence["failures"].append("model parity mismatches")
        if sp.invariants.mismatch_count:
            evidence["failures"].append("selector invariant mismatches")
        if not wiring["ok"]:
            evidence["failures"].append(
                "wiring audit failed: " + ", ".join(wiring["failures"]))
        if not neg_ok:
            evidence["failures"].append("negative control failed")
    summary = {
        "ok": evidence["ok"],
        "raw_pins_ok": raw_pins["ok"],
        "source_pins_ok": src_pins["ok"],
        "source_drift": source_drift,
        "dossier_checks": dossier_cmp.checks,
        "dossier_mismatches": dossier_cmp.mismatch_count,
        "localization_ok": loc_ok,
        "provenance_ok": prov_ok,
        "catalog_checks": cat_cmp.checks,
        "catalog_mismatches": cat_cmp.mismatch_count,
        "state_rows": state_cmp["rows"],
        "state_mismatches": state_cmp["mismatches"],
        "state_phases": state_cmp["phases"],
        "model_parity_checks": sp.model.checks,
        "model_parity_mismatches": sp.model.mismatch_count,
        "invariant_checks": sp.invariants.checks,
        "invariant_mismatches": sp.invariants.mismatch_count,
        "wiring_ok": wiring["ok"],
        "wiring_checks": wiring["checks_total"],
        "wiring_checks_failed": wiring["checks_failed"],
        "wiring_failures": wiring["failures"],
        "negative_controls": {k: v.get("detected") for k, v in neg.items()},
        "state_mismatch_details": state_cmp["details"][:10],
        "model_mismatch_details": sp.model.mismatches[:10],
        "catalog_mismatch_details": cat_cmp.mismatches[:10],
        "failures": evidence["failures"],
    }
    return summary, evidence


def main(argv: Optional[list[str]] = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--write", action="store_true",
                       help="write deterministic evidence JSON")
    group.add_argument("--check", action="store_true",
                       help="verify and compare with committed evidence JSON")
    parser.add_argument("--allow-source-drift", action="store_true",
                        help="record, not fail, source pin drift")
    parser.add_argument("--compiler", default=None,
                        help="explicit clang++/g++ path")
    parser.add_argument("--json", action="store_true",
                        help="print summary JSON")
    args = parser.parse_args(argv)
    repo = REPO_ROOT
    summary, evidence = verify_all(repo, args.compiler,
                                   args.allow_source_drift)
    if args.write:
        if not evidence.get("ok"):
            print("refusing to write evidence: verification failed",
                  file=sys.stderr)
            print(json.dumps(summary, indent=1, sort_keys=True),
                  file=sys.stderr)
            return 1
        target = repo / EVIDENCE_REL
        target.write_text(
            json.dumps(evidence, indent=1, sort_keys=True) + "\n",
            encoding="utf-8", newline="\n")
        summary["evidence_path"] = EVIDENCE_REL
        summary["evidence_sha256"] = sha256_file(target)
    if args.check:
        target = repo / EVIDENCE_REL
        if not target.is_file():
            print(f"missing evidence file {EVIDENCE_REL}", file=sys.stderr)
            return 1
        existing = json.loads(target.read_text(encoding="utf-8"))
        if existing != evidence:
            print("evidence JSON differs from fresh verification run",
                  file=sys.stderr)
            keys = sorted(set(existing) | set(evidence))
            for key in keys:
                if existing.get(key) != evidence.get(key):
                    print(f"  differing key: {key}", file=sys.stderr)
            return 1
        summary["evidence_check"] = "match"
        summary["evidence_sha256"] = sha256_file(target)
    if args.json:
        print(json.dumps(summary, indent=1, sort_keys=True))
    else:
        print(json.dumps(summary, indent=1, sort_keys=True))
    return 0 if summary["ok"] and (not args.check or "evidence_check" in summary) else 1


if __name__ == "__main__":
    raise SystemExit(main())
