#!/usr/bin/env python3
"""Generate p87 agent-43 Fam/level runtime-state vectors from cooked data.

Scope (p87 split 3/3, additive slice): the level/round/cost runtime state read
by the session from BCS_PlayerProgressSubsystem + BCS_GameManager +
BCS_GameLevelDataAsset, recovered from the original Win64 shipping executable
(SHA-256 9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082):

  ResolveGameLevelByIndex        0x144e0aec0
  GetCurrentGameLevel            0x144e0a880
  GetRoundData                   0x144de6b00
  GetRoundCostBase               0x144de6ab0
  GetCurrentFamTableLevel        0x144e0add0
  ResolveCurrentFamTableLevel    0x144e0b900
  GetActiveDifficultyModifiers   0x144e0ab30
  GetCurrentFamAlcoholMax        0x144df0df0
  GetRerollCost                  0x144df0c30
  GetFamRuleChangeCost           0x144df1400
  PayFamRuleChangeCost           0x144df3310
  GetSingleChangeCost            0x144df0840
  GetComboChangeCost             0x144df0940

Native details deliberately pinned by the vectors:

  D1  GetRerollCost 0x144df0c67..0x144df0c8a writes +0x670 (cached max) only
      when the epoch mismatches or count < cached max. When epoch matches and
      count >= cached max, native leaves +0x670 unchanged and computes the
      cost for (count - cached max). The module under test keeps the native
      write-back (parity-checked against fam::fam_reroll_cost on owner head
      4f5336d, where the old p08 helper/dossier behavior was corrected) so
      repeated calls charge the same delta until the epoch changes or count
      drops below the baseline.
  D2  ResolveCurrentFamTableLevel 0x144e0b96f reads dword [round+0], which is
      InternalLevel, not FamTableLevel (+4). It returns 4 when the current
      level is the final level, the round is not the end round, and
      InternalLevel >= 2 && InternalLevel > [Ctx+0x1d8].
  D3  GetFamRuleChangeCost 0x144df1400 first tries the combo branch (only when
      (isCombo || partner != null) && selectionLevel && CombosCount != 0) via
      combo cache + GetComboChangeCost, else GetSingleChangeCost over
      FAMSkillItems. If the combo branch is taken and returns -1 it falls
      straight to base escalation (it does NOT try the single lookup). Lookup
      hits are fixed costs (no (changeCount+1) multiplication); only the base
      fallback escalates.
  D4  The selection lookup level is ResolveGameLevelByIndex(
      GetCurrentFamTableLevel(Ctx)); the base escalation and GetRerollCost use
      GetCurrentGameLevel (Ctx+0x19c). On DA_GameLevel_05 the selection level
      can therefore be level 1/2/3 while the base cost comes from level 5.

Sources (committed, read-only, hash-pinned):
  analysis/gameplay/extracted/data/game_levels.json
      raw cooked DA_GameLevel_01..05 (items, combos, rounds, costs/chances).
  analysis/gameplay/fam_runtime_recovered.json
      p08 dossier: defaults for fields not serialized on DA_GameLevel_01,
      HardModifiers, state layout, source exe hash.
  data/gameplay/levels.json
      normalized gameplay-data export; cross-checked field-for-field against
      the raw asset export (null/absent fields resolve via the dossier defaults).

Usage:
  python tools/gameplay/p87_agent43_level_state_vectors.py           # check
  python tools/gameplay/p87_agent43_level_state_vectors.py --write   # rewrite
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import re
import struct
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
RAW_REL = "analysis/gameplay/extracted/data/game_levels.json"
DOSSIER_REL = "analysis/gameplay/fam_runtime_recovered.json"
NORMALIZED_REL = "data/gameplay/levels.json"
OUT_REL = "analysis/gameplay/p87_agent43_level_state_vectors.json"

RAW_SHA256 = "d832d43a6ab688ceb538ecfe373c031c0de91a09dcf0be8ca9e6f120937bb705"
DOSSIER_SHA256 = "cd39ced13bc5c26ed248797dcca064a42fcd7532c30b2a8f3abff810648f34e8"
NORMALIZED_SHA256 = "a5c8bc3e6fb672ba6434ef4bc20efdaa4a59e3b43028192cad366db1f4f0c72c"
EXE_SHA256 = "9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082"
EXE_BYTES = 151393064
EXPECTED_LEVELS = 5
EXPECTED_ROUNDS = 111
EXPECTED_ITEMS = 51
EXPECTED_COMBOS = 30
EXPECTED_RANDOM_PAIR_COMBOS = 3
EXPECTED_OVERRIDE_ROUNDS = 89
INT32_MIN = -2147483648
INT32_MAX = 2147483647


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def f32(value: float) -> float:
    return struct.unpack("<f", struct.pack("<f", float(value)))[0]


def i32(value: int) -> int:
    value &= 0xFFFFFFFF
    return value - 0x100000000 if value >= 0x80000000 else value


def asset_id(ref) -> int:
    if not ref:
        return 0
    if isinstance(ref, dict):
        ref = ref.get("asset")
    if not ref:
        return 0
    m = re.search(r"(\d+)$", str(ref).rsplit("/", 1)[-1])
    if not m:
        raise ValueError(f"no numeric asset suffix in {ref!r}")
    return int(m.group(1))


def load_sources():
    raw_path = ROOT / RAW_REL
    dossier_path = ROOT / DOSSIER_REL
    normalized_path = ROOT / NORMALIZED_REL
    raw_sha = sha256_file(raw_path)
    if raw_sha != RAW_SHA256:
        raise SystemExit(
            f"{RAW_REL} hash changed: {raw_sha} != {RAW_SHA256}")
    dossier_sha = sha256_file(dossier_path)
    if dossier_sha != DOSSIER_SHA256:
        raise SystemExit(
            f"{DOSSIER_REL} hash changed: {dossier_sha} != {DOSSIER_SHA256}")
    normalized_sha = sha256_file(normalized_path)
    if normalized_sha != NORMALIZED_SHA256:
        raise SystemExit(
            f"{NORMALIZED_REL} hash changed: {normalized_sha} != {NORMALIZED_SHA256}")
    raw = json.loads(raw_path.read_text(encoding="utf-8"))
    dossier = json.loads(dossier_path.read_text(encoding="utf-8"))
    normalized = json.loads(normalized_path.read_text(encoding="utf-8"))
    source_exe = dossier["source_exe"]
    if source_exe["sha256"] != EXE_SHA256 or int(source_exe["bytes"]) != EXE_BYTES:
        raise SystemExit("p08 dossier source_exe disagrees with pinned exe")
    return raw, dossier, normalized, raw_sha, dossier_sha, normalized_sha


# ---------------------------------------------------------------------------
# Reference model (native-address notes on each function; see header)
# ---------------------------------------------------------------------------


def fam_cost_scaler(value: int, mult_b: float, mult_c: float) -> int:
    # 0x144decd20 via p08 fam_skill_runtime.cpp: b/c are native float32.
    b = f32(mult_b)
    c = f32(mult_c)
    if not math.isfinite(b) or b < 0.0:
        b = 1.0
    if not math.isfinite(c) or c < 0.0:
        c = 1.0
    # p08 C++: const double product = (b * static_cast<double>(value)) * c;
    product = (float(b) * float(value)) * float(c)
    result = math.floor(product)
    if not (result < 2147483647.0):
        result = 2147483647.0
    if not (result > 0.0):
        result = 0.0
    return int(result)


def fam_current_alcohol_max(base: int | None, mult: float) -> int:
    # 0x144df0df0 arithmetic tail via p08 fam_skill_runtime.cpp.
    if base is None:
        return 12
    m = f32(mult)
    if not math.isfinite(m) or m < 0.0:
        m = 1.0
    doubled = float(m) + float(m)
    product = doubled * float(i32(base))
    shifted = product - 0.5
    rounded = round(shifted)  # Python round() is ties-to-even like cvtsd2si
    rounded >>= 1
    if rounded < 1:
        return 1
    return i32(rounded)


def build_levels(raw: dict, dossier: dict, normalized: dict):
    dossier_levels = dossier["data_evidence"]["game_levels"]
    if len(dossier_levels) != EXPECTED_LEVELS:
        raise SystemExit("unexpected dossier level count")
    by_name = {entry["name"]: entry for entry in dossier_levels}
    raw_assets = raw.get("assets", [])
    if len(raw_assets) != EXPECTED_LEVELS:
        raise SystemExit("unexpected raw level count")
    normalized_counts = normalized.get("counts", {})
    if (normalized_counts.get("levels") != EXPECTED_LEVELS or
            normalized_counts.get("rounds") != EXPECTED_ROUNDS or
            normalized_counts.get("famSkillItems") != EXPECTED_ITEMS or
            normalized_counts.get("famSkillCombos") != EXPECTED_COMBOS):
        raise SystemExit("data/gameplay/levels.json counts disagree with pins")
    normalized_levels = normalized.get("data", {}).get("levels", [])
    if len(normalized_levels) != EXPECTED_LEVELS:
        raise SystemExit("unexpected normalized level count")
    normalized_by_id = {str(entry["id"]): entry for entry in normalized_levels}

    levels = []
    cooked = []
    defaults_used = []
    total_items = total_combos = total_random = total_rounds = total_overrides = 0
    for asset in raw_assets:
        name = str(asset["name"])
        props = asset.get("properties", {})
        evidence = by_name[name]

        def pick(field, dossier_key, default):
            if field in props and props[field] is not None:
                value = props[field]
                if value != evidence.get(dossier_key, value):
                    raise SystemExit(
                        f"{name}.{field}={value!r} disagrees with dossier")
                return value
            defaults_used.append(f"{name}.{field}")
            return evidence.get(dossier_key, default)

        level_index = int(pick("LevelIndex", "level_index", 0))
        reroll_base = int(pick("RerollCostBase", "reroll_cost_base", 0))
        combo_chance = float(pick(
            "FamSkillComboBaseChance", "fam_skill_combo_base_chance", 0.0))
        pair_pct = int(pick(
            "RandomFamSkillPairCostPercent",
            "random_fam_skill_pair_cost_percent", 100))

        raw_items = props.get("FamSkillItems", [])
        raw_combos = props.get("FamSkillCombos", [])
        items = []
        for entry in raw_items:
            items.append({
                "item_id": asset_id(entry["SkillItem"]),
                "change_cost": int(entry["ChangeCost"]),
            })
        combos = []
        for combo in raw_combos:
            random_pair = bool(combo.get("bRandomPair"))
            combos.append({
                "random_pair": random_pair,
                "item_id": asset_id(combo.get("SkillItem")),
                "partner_id": asset_id(combo.get("PartnerSkillItem")),
                "change_cost": int(combo["ChangeCost"]),
            })

        # Cross-check normalized data/gameplay/levels.json field-by-field.
        nlevel = normalized_by_id.get(name)
        if nlevel is None:
            raise SystemExit(f"{name} missing from {NORMALIZED_REL}")
        for nkey, rkey in (("levelIndex", "LevelIndex"),
                           ("rerollCostBase", "RerollCostBase"),
                           ("famSkillComboBaseChance",
                            "FamSkillComboBaseChance")):
            if nlevel.get(nkey) != props.get(rkey):
                raise SystemExit(
                    f"{name} normalized {nkey}={nlevel.get(nkey)!r} "
                    f"!= raw {rkey}={props.get(rkey)!r}")
        nitems = nlevel.get("famSkillItems") or []
        if len(nitems) != len(items):
            raise SystemExit(f"{name} normalized item count mismatch")
        for nentry, rentry in zip(nitems, raw_items):
            if (asset_id(nentry.get("skillItem")) != asset_id(rentry["SkillItem"])
                    or int(nentry["changeCost"]) != int(rentry["ChangeCost"])):
                raise SystemExit(f"{name} normalized item mismatch: {nentry!r}")
        ncombos = nlevel.get("famSkillCombos") or []
        if len(ncombos) != len(raw_combos):
            raise SystemExit(f"{name} normalized combo count mismatch")
        for ncombo, rcombo in zip(ncombos, raw_combos):
            if (bool(ncombo.get("randomPair")) != bool(rcombo.get("bRandomPair"))
                    or asset_id(ncombo.get("skillItem")) != asset_id(rcombo.get("SkillItem"))
                    or asset_id(ncombo.get("partnerSkillItem")) != asset_id(rcombo.get("PartnerSkillItem"))
                    or int(ncombo["changeCost"]) != int(rcombo["ChangeCost"])):
                raise SystemExit(f"{name} normalized combo mismatch: {ncombo!r}")
        nrounds = nlevel.get("rounds") or []
        if len(nrounds) != len(props.get("Rounds", [])):
            raise SystemExit(f"{name} normalized round count mismatch")
        for nrnd, rrnd in zip(nrounds, props.get("Rounds", [])):
            for nkey, rkey in (("internalLevel", "InternalLevel"),
                               ("famTableLevel", "FamTableLevel"),
                               ("famAlcoholMax", "FamAlcoholMax"),
                               ("rerollCostBaseOverride",
                                "RerollCostBaseOverride")):
                if int(nrnd.get(nkey, 0)) != int(rrnd.get(rkey, 0)):
                    raise SystemExit(
                        f"{name} normalized round {nkey} mismatch")
        item_ids = [it["item_id"] for it in items]
        if item_ids != list(evidence.get("fam_skill_item_ids", [])):
            raise SystemExit(f"{name} item ids disagree with dossier")
        if len(combos) != int(evidence.get("fam_skill_combos_count", -1)):
            raise SystemExit(f"{name} combo count disagrees with dossier")
        random_pairs = sum(1 for c in combos if c["random_pair"])
        if random_pairs != int(evidence.get("random_pair_combos", -1)):
            raise SystemExit(f"{name} random-pair count disagrees with dossier")

        rounds = []
        for rnd in props.get("Rounds", []):
            rounds.append({
                "internal_level": int(rnd.get("InternalLevel", 0)),
                "fam_table_level": int(rnd.get("FamTableLevel", 0)),
                "fam_alcohol_max": int(rnd.get("FamAlcoholMax", 0)),
                "reroll_cost_base_override": int(
                    rnd.get("RerollCostBaseOverride", 0)),
            })
            if int(rnd.get("RerollCostBaseOverride", 0)) > 0:
                total_overrides += 1

        total_items += len(items)
        total_combos += len(combos)
        total_random += random_pairs
        total_rounds += len(rounds)
        levels.append({
            "name": name,
            "level_index": level_index,
            "reroll_cost_base": reroll_base,
            "fam_skill_combo_base_chance": combo_chance,
            "fam_skill_item_ids": item_ids,
            "fam_skill_combos_count": len(combos),
            "random_pair_combos": random_pairs,
            "random_fam_skill_pair_cost_percent": pair_pct,
            "round_count": len(rounds),
            "rounds": rounds,
        })
        cooked.append({
            "level_index": level_index,
            "name": name,
            "items": items,
            "combos": combos,
        })

    levels.sort(key=lambda lv: lv["level_index"])
    cooked.sort(key=lambda lv: lv["level_index"])
    if [lv["level_index"] for lv in levels] != [1, 2, 3, 4, 5]:
        raise SystemExit("unexpected level indices")
    checks = [
        ("rounds", total_rounds, EXPECTED_ROUNDS),
        ("items", total_items, EXPECTED_ITEMS),
        ("combos", total_combos, EXPECTED_COMBOS),
        ("random_pair_combos", total_random, EXPECTED_RANDOM_PAIR_COMBOS),
        ("override_rounds", total_overrides, EXPECTED_OVERRIDE_ROUNDS),
    ]
    for label, got, want in checks:
        if got != want:
            raise SystemExit(f"unexpected {label}: {got} != {want}")

    hard_raw = dossier["data_evidence"]["main_game_rule"]["hard_modifiers"]
    hard = {
        "drink_reroll_cost_multiplier": 1.0,
        "fam_rule_change_cost_multiplier": 1.0,
        "trick_use_coin_cost_multiplier": 1.0,
        "fam_alcohol_max_multiplier": f32(
            float(hard_raw["FamAlcoholMaxMultiplier"])),
        "ignore_alcohol_condition_ids": sorted(
            asset_id(entry)
            for entry in hard_raw.get(
                "FamSkillsIgnoringFamAlcoholCondition", [])),
        "combo_weight_multipliers": sorted(
            (
                asset_id(entry["SkillItem"]),
                f32(float(entry["Multiplier"])),
            )
            for entry in hard_raw.get("FamSkillComboWeightMultipliers", [])),
    }
    default = {
        "drink_reroll_cost_multiplier": 1.0,
        "fam_rule_change_cost_multiplier": 1.0,
        "trick_use_coin_cost_multiplier": 1.0,
        "fam_alcohol_max_multiplier": 1.0,
        "ignore_alcohol_condition_ids": [],
        "combo_weight_multipliers": [],
    }
    return levels, cooked, {"default": default, "hard": hard}, defaults_used


class Model:
    def __init__(self, levels, cooked, difficulty):
        self.levels = levels
        self.by_index = {lv["level_index"]: lv for lv in levels}
        self.costs = {lv["level_index"]: lv for lv in cooked}
        self.difficulty = difficulty

    # 0x144e0aec0
    def get_level(self, state, one_based_index):
        if not state["manager_present"]:
            return None
        if one_based_index < 1 or one_based_index > state["manager_level_count"]:
            return None
        return self.by_index.get(one_based_index)

    def get_current_level(self, state):
        return self.get_level(state, state["game_level_index"])

    # 0x144de6b00
    def get_round(self, level, requested):
        rounds = level["rounds"]
        count = len(rounds)
        if count <= 0:
            # Static default round at 0x14793b880: dwords [0, 0, 0xa, 0].
            return {"internal_level": 0, "fam_table_level": 0,
                    "fam_alcohol_max": 10, "reroll_cost_base_override": 0}
        ecx = i32(count - 1)
        eax = i32(requested - 1)
        if eax < ecx:
            r8 = requested
        else:
            r8 = count
        candidate = i32(r8 - 1)
        slot = candidate if candidate > 0 else 0
        # A negative count does not occur for cooked assets; native would still
        # index slot 0. Assert we stay inside cooked bounds here.
        if slot >= count:
            raise SystemExit(f"round slot {slot} out of range for count {count}")
        return rounds[slot]

    # 0x144de6ab0
    def get_round_cost_base(self, level, requested):
        rnd = self.get_round(level, requested)
        if rnd["reroll_cost_base_override"] > 0:
            return rnd["reroll_cost_base_override"]
        return level["reroll_cost_base"]

    # 0x144e0ab30 (shipping probe 0x144480680 is constant false)
    def active_difficulty(self, state):
        hard = bool(state["manager_present"]) and (
            (state["manager_level_count"] > 1 and
             state["game_level_index"] == state["manager_level_count"]) or
            bool(state["hard_flag"]))
        return ("hard", self.difficulty["hard"]) if hard else (
            "default", self.difficulty["default"])

    # 0x144e0add0
    def get_fam_table_level(self, state):
        idx = state["game_level_index"]
        count = state["manager_level_count"]
        if (not state["manager_present"] or count <= 1 or idx != count):
            return idx
        rn = i32(i32(state["round_index"]) + 1)
        if rn == state["end_round_one_based"] and state["end_round_flag"]:
            return 4
        level = self.get_level(state, idx)
        if level is not None:
            rnd = self.get_round(level, rn)
            if rnd["fam_table_level"] > 0:
                return rnd["fam_table_level"]
        return idx

    # 0x144e0b900 (D2: reads round.InternalLevel at +0)
    def resolve_current_fam_table_level(self, state):
        if (state["manager_present"] and
                state["manager_level_count"] > 1 and
                state["game_level_index"] == state["manager_level_count"]):
            rn = i32(i32(state["round_index"]) + 1)
            if rn != state["end_round_one_based"]:
                level = self.get_level(state, state["game_level_index"])
                if level is not None:
                    rnd = self.get_round(level, rn)
                    il = rnd["internal_level"]
                    if il >= 2 and il > state["table_level_threshold"]:
                        return 4
        return self.get_fam_table_level(state)

    # 0x144df0df0
    def current_fam_alcohol_max(self, state):
        level = self.get_current_level(state)
        if level is None:
            return 12
        rn = i32(i32(state["round_index"]) + 1)
        rnd = self.get_round(level, rn)
        _, diff = self.active_difficulty(state)
        return fam_current_alcohol_max(
            rnd["fam_alcohol_max"], diff["fam_alcohol_max_multiplier"])

    def free_reroll_count(self, state):
        total = i32(i32(state["free_reroll_base"]) +
                    i32(state["free_reroll_bonus"]))
        return total if total > 0 else 0

    # 0x144df0c30 (D1 native write-back)
    def get_reroll_cost(self, state, reroll_count):
        level = self.get_current_level(state)
        if level is not None:
            base = self.get_round_cost_base(
                level, i32(i32(state["round_index"]) + 1))
        else:
            base = 10
        if base < 0:
            base = 0
        count = reroll_count if reroll_count > 0 else 0
        epoch = state["epoch"]
        if (state["reroll_epoch_cache"] != epoch or
                count < state["reroll_cached_max"]):
            state["reroll_epoch_cache"] = epoch
            state["reroll_cached_max"] = count
            delta = 0
        else:
            delta = i32(count - state["reroll_cached_max"])
        if delta < 0:
            delta = 0
        free = self.free_reroll_count(state)
        effective = i32(delta - free)
        if effective < 0:
            effective = 0
        _, diff = self.active_difficulty(state)
        mult = diff["drink_reroll_cost_multiplier"]
        cost = fam_cost_scaler(effective * base, state["price_scale"], mult)
        return {
            "cost": cost,
            "base_cost": base,
            "count": count,
            "delta": delta,
            "free_count": free,
            "effective_count": effective,
            "epoch_cache_after": state["reroll_epoch_cache"],
            "cached_max_after": state["reroll_cached_max"],
            "reroll_multiplier": f32(mult),
        }

    def single_change_cost(self, level, item_id):
        if level is None or item_id == 0:
            return -1
        table = self.costs.get(level["level_index"])
        if table is None:
            return -1
        for item in table["items"]:
            if item["item_id"] == item_id:
                return item["change_cost"]
        return -1

    def combo_change_cost(self, level, item_id, partner_id):
        if level is None or item_id == 0:
            return -1
        table = self.costs.get(level["level_index"])
        if table is None:
            return -1
        for combo in table["combos"]:
            if combo["random_pair"]:
                continue
            if (combo["item_id"] == item_id and
                    combo["partner_id"] == partner_id):
                return combo["change_cost"]
        return -1

    # 0x144df1400
    def get_fam_rule_change_cost(self, state):
        out = {
            "cost": 0,
            "used_combo_branch": False,
            "used_combo_lookup": False,
            "used_single_lookup": False,
            "used_base_escalation": False,
            "lookup_cost": -1,
            "base_cost": 0,
            "escalation_count": 0,
            "change_count_after": 0,
            "change_epoch_after": 0,
            "level_index_used": 0,
            "price_scale": f32(state["price_scale"]),
            "change_multiplier": 1.0,
        }
        if state["change_epoch_cache"] != state["epoch"]:
            state["change_count"] = 0
            state["change_epoch_cache"] = state["epoch"]
        out["change_count_after"] = state["change_count"]
        out["change_epoch_after"] = state["change_epoch_cache"]
        _, diff = self.active_difficulty(state)
        mult = diff["fam_rule_change_cost_multiplier"]
        out["change_multiplier"] = f32(mult)

        table_level = self.get_fam_table_level(state)
        selection_level = self.get_level(state, table_level)
        if selection_level is not None:
            out["level_index_used"] = selection_level["level_index"]
        combo_or_partner = (bool(state["selected_is_combo"]) or
                            state["selected_partner_id"] != 0)
        level_has_combos = (selection_level is not None and
                            selection_level["fam_skill_combos_count"] != 0)
        if combo_or_partner and selection_level is not None and level_has_combos:
            out["used_combo_branch"] = True
            candidate = state["selected_combo_cost"]
            if candidate == -1:
                candidate = self.combo_change_cost(
                    selection_level, state["selected_item_id"],
                    state["selected_partner_id"])
                if candidate != -1:
                    out["used_combo_lookup"] = True
            out["lookup_cost"] = candidate
            if candidate != -1:
                out["cost"] = fam_cost_scaler(
                    max(candidate, 0), state["price_scale"], mult)
                return out
        else:
            candidate = self.single_change_cost(
                selection_level, state["selected_item_id"])
            out["lookup_cost"] = candidate
            if candidate != -1:
                out["used_single_lookup"] = True
                out["cost"] = fam_cost_scaler(
                    max(candidate, 0), state["price_scale"], mult)
                return out

        out["used_base_escalation"] = True
        game_level = self.get_current_level(state)
        if game_level is not None:
            base = self.get_round_cost_base(
                game_level, i32(i32(state["round_index"]) + 1))
        else:
            base = 10
        if base < 0:
            base = 0
        escalation = i32(i32(state["change_count"]) + 1)
        if escalation < 0:
            escalation = 0
        out["base_cost"] = base
        out["escalation_count"] = escalation
        out["cost"] = fam_cost_scaler(
            escalation * base, state["price_scale"], mult)
        return out

    # 0x144df3310
    def pay_fam_rule_change_cost(self, state, coin_before):
        quote = self.get_fam_rule_change_cost(state)
        coin_after = coin_before
        if quote["cost"] > 0:
            combined = coin_before - quote["cost"]
            if combined < INT32_MIN:
                combined = INT32_MIN
            elif combined > INT32_MAX:
                combined = INT32_MAX
            coin_after = combined
        state["change_count"] = i32(i32(state["change_count"]) + 1)
        quote["coin_before"] = coin_before
        quote["coin_after"] = coin_after
        quote["change_count_after"] = state["change_count"]
        return quote

    def hud_snapshot(self, state, reroll_count):
        level = self.get_current_level(state)
        rn = i32(i32(state["round_index"]) + 1)
        if level is not None:
            rnd = self.get_round(level, rn)
            base = self.get_round_cost_base(level, rn)
        else:
            rnd = {"internal_level": 0, "fam_table_level": 0,
                   "fam_alcohol_max": 10, "reroll_cost_base_override": 0}
            base = 10
        preview_state = dict(state)
        reroll_preview = self.get_reroll_cost(preview_state, reroll_count)
        change_preview = self.get_fam_rule_change_cost(dict(state))
        hard = self.active_difficulty(state)[0] == "hard"
        return {
            "game_level_index": state["game_level_index"],
            "round_index": state["round_index"],
            "round_number": rn,
            "level_round_count": len(level["rounds"]) if level else 0,
            "level_name": level["name"] if level else "",
            "internal_level": rnd["internal_level"],
            "fam_table_level": self.get_fam_table_level(state),
            "resolved_fam_table_level": self.resolve_current_fam_table_level(
                state),
            "fam_alcohol_max": self.current_fam_alcohol_max(state),
            "hard_modifiers_active": hard,
            "reroll_cost_base": base,
            "reroll_count": reroll_count,
            "reroll_cost_preview": reroll_preview["cost"],
            "change_count": state["change_count"],
            "rule_change_cost_preview": change_preview["cost"],
            "free_reroll_count": self.free_reroll_count(state),
        }


DEFAULT_STATE = {
    "game_level_index": 1,
    "round_index": 0,
    "end_round_one_based": 3,
    "end_round_flag": False,
    "table_level_threshold": 0,
    "hard_flag": False,
    "epoch": 0,
    "price_scale": 1.0,
    "selected_item_id": 0,
    "selected_partner_id": 0,
    "selected_is_combo": False,
    "selected_combo_cost": -1,
    "change_epoch_cache": 0,
    "change_count": 0,
    "reroll_epoch_cache": 0,
    "reroll_cached_max": 0,
    "free_reroll_base": 0,
    "free_reroll_bonus": 0,
    "manager_present": True,
    "manager_level_count": 5,
}


def mk_state(**overrides):
    state = dict(DEFAULT_STATE)
    state.update(overrides)
    return state


REROLL_STATE_FIELDS = [
    "game_level_index", "round_index", "end_round_one_based", "end_round_flag",
    "table_level_threshold", "hard_flag", "epoch", "price_scale",
    "reroll_epoch_cache", "reroll_cached_max", "free_reroll_base",
    "free_reroll_bonus", "manager_present", "manager_level_count",
]
RULE_STATE_FIELDS = [
    "game_level_index", "round_index", "end_round_one_based", "end_round_flag",
    "table_level_threshold", "hard_flag", "epoch", "price_scale",
    "selected_item_id", "selected_partner_id", "selected_is_combo",
    "selected_combo_cost", "change_epoch_cache", "change_count",
    "manager_present", "manager_level_count",
]


def pick_state(state, fields):
    return {key: state[key] for key in fields}


def build_vectors(model, levels, cooked, difficulty):
    vec = {}

    # -- GetRoundData static default row (0x14793b880) ---------------------
    vec["default_round"] = [{
        "label": "static_default_row_0x14793b880",
        "expected_internal_level": 0,
        "expected_fam_table_level": 0,
        "expected_fam_alcohol_max": 10,
        "expected_reroll_cost_base_override": 0,
        "expected_alcohol_max_mult_1_0": 10,
        "expected_alcohol_max_mult_1_5": 15,
    }]

    # -- difficulty metadata + selection -----------------------------------
    vec["difficulty_selection"] = []
    diff_states = [
        (True, 5, 1, False), (True, 5, 2, False), (True, 5, 3, False),
        (True, 5, 4, False), (True, 5, 5, False),
        (True, 5, 1, True), (True, 5, 5, True),
        (False, 5, 5, False), (False, 5, 5, True),
        (True, 1, 1, False), (True, 1, 1, True),
        (True, 0, 0, False), (True, 0, 0, True),
        (True, 4, 5, False), (True, 6, 5, False),
    ]
    for mgr, count, idx, hard_flag in diff_states:
        state = mk_state(manager_present=mgr, manager_level_count=count,
                         game_level_index=idx, hard_flag=hard_flag)
        hard = model.active_difficulty(state)[0] == "hard"
        vec["difficulty_selection"].append({
            "manager_present": mgr,
            "manager_level_count": count,
            "game_level_index": idx,
            "hard_flag": hard_flag,
            "expected_hard": hard,
        })

    # -- level resolution ---------------------------------------------------
    vec["level_data"] = []
    level_cases = []
    for idx in [INT32_MIN, -1, 0, 1, 2, 3, 4, 5, 6, INT32_MAX]:
        level_cases.append((True, 5, idx))
    for idx in [0, 1, 2, 3, 4, 5, 6]:
        level_cases.append((False, 5, idx))
    for count in [0, 1, 6]:
        for idx in [0, 1, 2, 5, 6]:
            level_cases.append((True, count, idx))
    for mgr, count, idx in level_cases:
        state = mk_state(manager_present=mgr, manager_level_count=count)
        lv = model.get_level(state, idx)
        vec["level_data"].append({
            "manager_present": mgr,
            "manager_level_count": count,
            "one_based_index": idx,
            "expected_level_index": lv["level_index"] if lv else 0,
        })

    # -- round clamp + base cost -------------------------------------------
    vec["round_selection"] = []
    for level in levels:
        count = level["round_count"]
        requests = [INT32_MIN, -5, -1, 0, 1, 2, 3, count, count + 1, 99, 100,
                    INT32_MAX]
        seen = set()
        for req in requests:
            if req in seen:
                continue
            seen.add(req)
            rnd = model.get_round(level, req)
            vec["round_selection"].append({
                "level_index": level["level_index"],
                "requested_round": req,
                "expected_internal_level": rnd["internal_level"],
                "expected_fam_table_level": rnd["fam_table_level"],
                "expected_fam_alcohol_max": rnd["fam_alcohol_max"],
                "expected_reroll_cost_base_override":
                    rnd["reroll_cost_base_override"],
                "expected_cost_base": model.get_round_cost_base(level, req),
            })

    # -- lookup tables ------------------------------------------------------
    vec["single_lookup"] = []
    for level_index in [0, 1, 2, 3, 4, 5, 6]:
        level = model.by_index.get(level_index)
        for item_id in list(range(0, 20)) + [-1]:
            vec["single_lookup"].append({
                "level_index": level_index,
                "item_id": item_id,
                "expected": model.single_change_cost(level, item_id),
            })
    vec["combo_lookup"] = []
    for level_index in [0, 1, 2, 3, 4, 5, 6]:
        level = model.by_index.get(level_index)
        pairs = []
        if level is not None:
            for combo in model.costs[level_index]["combos"]:
                if combo["random_pair"]:
                    continue
                pairs.append((combo["item_id"], combo["partner_id"]))
                pairs.append((combo["partner_id"], combo["item_id"]))
                pairs.append((combo["item_id"], 0))
        pairs.extend([(0, 0), (0, 1), (8, 9), (1, 2), (14, 19)])
        seen = set()
        for item_id, partner_id in pairs:
            if (item_id, partner_id) in seen:
                continue
            seen.add((item_id, partner_id))
            vec["combo_lookup"].append({
                "level_index": level_index,
                "item_id": item_id,
                "partner_id": partner_id,
                "expected": model.combo_change_cost(
                    level, item_id, partner_id),
            })

    # -- alcohol max --------------------------------------------------------
    vec["alcohol_max"] = []
    for level in levels:
        idx = level["level_index"]
        for r in range(level["round_count"]):
            state = mk_state(
                game_level_index=idx, round_index=r,
                end_round_one_based=level["round_count"],
                end_round_flag=False, table_level_threshold=0,
                hard_flag=False)
            vec["alcohol_max"].append({
                "label": f"L{idx}_R{r + 1}_natural",
                "game_level_index": idx,
                "round_index": r,
                "manager_present": True,
                "manager_level_count": 5,
                "hard_flag": False,
                "expected": model.current_fam_alcohol_max(state),
            })
    for idx in [1, 2, 3, 4]:
        state = mk_state(game_level_index=idx, round_index=1,
                         end_round_one_based=3, hard_flag=True)
        vec["alcohol_max"].append({
            "label": f"L{idx}_R2_hard_flag",
            "game_level_index": idx, "round_index": 1,
            "manager_present": True, "manager_level_count": 5,
            "hard_flag": True,
            "expected": model.current_fam_alcohol_max(state),
        })
    extra_alc = [
        ("L5_R99_hard_flag", mk_state(game_level_index=5, round_index=98,
                                     end_round_one_based=99,
                                     hard_flag=True)),
        ("manager_missing", mk_state(game_level_index=1, round_index=0,
                                     manager_present=False)),
        ("count_below_index", mk_state(game_level_index=5, round_index=0,
                                       manager_level_count=4)),
        ("index_zero", mk_state(game_level_index=0, round_index=0)),
        ("index_six", mk_state(game_level_index=6, round_index=0)),
        ("round_negative_clamps_first",
         mk_state(game_level_index=1, round_index=INT32_MIN, end_round_one_based=3)),
        ("round_high_clamps_last",
         mk_state(game_level_index=1, round_index=99, end_round_one_based=3)),
        ("limit_round_1", mk_state(game_level_index=5, round_index=0,
                                   end_round_one_based=99)),
    ]
    for label, state in extra_alc:
        vec["alcohol_max"].append({
            "label": label,
            "game_level_index": state["game_level_index"],
            "round_index": state["round_index"],
            "manager_present": state["manager_present"],
            "manager_level_count": state["manager_level_count"],
            "hard_flag": state["hard_flag"],
            "expected": model.current_fam_alcohol_max(state),
        })

    # -- table level resolution --------------------------------------------
    vec["table_level"] = []
    table_cases = []
    for level in levels:
        idx = level["level_index"]
        rounds = ([0, 1, level["round_count"] - 1]
                  if idx != 5 else list(range(level["round_count"])))
        for r in sorted(set(rounds)):
            table_cases.append((
                f"L{idx}_R{r + 1}_default",
                mk_state(game_level_index=idx, round_index=r,
                         end_round_one_based=level["round_count"],
                         end_round_flag=False, table_level_threshold=0)))
    # L5 table-2 and table-3 boundaries and every distinct InternalLevel.
    l5 = model.by_index[5]
    seen_internal = set()
    for r, rnd in enumerate(l5["rounds"]):
        if rnd["internal_level"] not in seen_internal:
            seen_internal.add(rnd["internal_level"])
            table_cases.append((
                f"L5_R{r + 1}_internal_{rnd['internal_level']}",
                mk_state(game_level_index=5, round_index=r,
                         end_round_one_based=99, end_round_flag=False,
                         table_level_threshold=0)))
    for r in [0, 8, 26, 50, 98]:
        if r < 99:
            for end_flag in [False, True]:
                for end_one_based in [r + 1, 99, 1]:
                    table_cases.append((
                        f"L5_R{r + 1}_end{end_one_based}_flag{int(end_flag)}",
                        mk_state(game_level_index=5, round_index=r,
                                 end_round_one_based=end_one_based,
                                 end_round_flag=end_flag,
                                 table_level_threshold=0)))
    for threshold in [0, 1, 2, 3, 10, 11, 12]:
        for r in [0, 8, 26, 50, 98]:
            table_cases.append((
                f"L5_R{r + 1}_threshold_{threshold}",
                mk_state(game_level_index=5, round_index=r,
                         end_round_one_based=99, end_round_flag=False,
                         table_level_threshold=threshold)))
    for label, state in [
        ("manager_missing_L5", mk_state(manager_present=False,
                                         game_level_index=5, round_index=0,
                                         end_round_one_based=99)),
        ("manager_missing_L1", mk_state(manager_present=False,
                                         game_level_index=1, round_index=0)),
        ("count4_index5", mk_state(manager_level_count=4,
                                    game_level_index=5, round_index=0,
                                    end_round_one_based=99)),
        ("count1_index1", mk_state(manager_level_count=1,
                                    game_level_index=1, round_index=2,
                                    end_round_one_based=3)),
        ("L4_end_flag_not_last_level",
         mk_state(game_level_index=4, round_index=0, end_round_one_based=1,
                  end_round_flag=True, table_level_threshold=10)),
        ("L5_end_flag_wrong_round",
         mk_state(game_level_index=5, round_index=0, end_round_one_based=99,
                  end_round_flag=True, table_level_threshold=0)),
    ]:
        table_cases.append((label, state))
    for label, state in table_cases:
        vec["table_level"].append({
            "label": label,
            "game_level_index": state["game_level_index"],
            "round_index": state["round_index"],
            "manager_present": state["manager_present"],
            "manager_level_count": state["manager_level_count"],
            "end_round_one_based": state["end_round_one_based"],
            "end_round_flag": state["end_round_flag"],
            "table_level_threshold": state["table_level_threshold"],
            "expected_fam_table_level": model.get_fam_table_level(state),
            "expected_resolved_fam_table_level":
                model.resolve_current_fam_table_level(state),
        })

    # -- reroll cost sequences ---------------------------------------------
    vec["reroll_sequences"] = []

    def add_reroll(name, overrides, calls):
        initial = mk_state(**overrides)
        initial_json = pick_state(initial, REROLL_STATE_FIELDS)
        state = dict(initial)
        expected = []
        for count in calls:
            expected.append(model.get_reroll_cost(state, count))
        vec["reroll_sequences"].append({
            "name": name,
            "state": initial_json,
            "calls": calls,
            "expected": expected,
        })

    add_reroll("d1_native_cached_max_unchanged",
               dict(epoch=7, reroll_epoch_cache=-1, reroll_cached_max=0),
               [0, 1, 1, 2, 3])
    add_reroll("d1_count_below_cached_resets_baseline",
               dict(epoch=3, reroll_epoch_cache=3, reroll_cached_max=3),
               [2, 2, 3, 4, 5])
    add_reroll("free_rerolls_subtracted",
               dict(epoch=1, reroll_epoch_cache=1, reroll_cached_max=0,
                    free_reroll_base=2, free_reroll_bonus=1),
               [0, 1, 3, 4, 5])
    add_reroll("free_negative_sum_clamped",
               dict(epoch=1, reroll_epoch_cache=1, reroll_cached_max=0,
                    free_reroll_base=-5, free_reroll_bonus=2),
               [1, 2])
    add_reroll("free_sum_wraps_negative_clamped",
               dict(epoch=1, reroll_epoch_cache=1, reroll_cached_max=0,
                    free_reroll_base=INT32_MAX, free_reroll_bonus=1),
               [1])
    add_reroll("epoch_change_resets_baseline",
               dict(epoch=2, reroll_epoch_cache=1, reroll_cached_max=10),
               [2, 5])
    add_reroll("epoch_mismatch_initial_count",
               dict(epoch=9, reroll_epoch_cache=8, reroll_cached_max=0),
               [1, 2])
    add_reroll("negative_cached_max_delta_offset",
               dict(epoch=1, reroll_epoch_cache=1, reroll_cached_max=-5),
               [0, 1])
    add_reroll("negative_count_clamped_zero",
               dict(epoch=1, reroll_epoch_cache=1, reroll_cached_max=0),
               [-5, -1, 0, 1])
    add_reroll("level1_base10_hard_flag_mult_still_1",
               dict(game_level_index=1, round_index=0, epoch=1,
                    reroll_epoch_cache=1, hard_flag=True),
               [1, 2])
    add_reroll("level2_base20",
               dict(game_level_index=2, round_index=2,
                    end_round_one_based=3, epoch=1,
                    reroll_epoch_cache=1),
               [1, 2])
    add_reroll("level4_base40",
               dict(game_level_index=4, round_index=1,
                    end_round_one_based=3, epoch=1,
                    reroll_epoch_cache=1),
               [1, 2])
    add_reroll("level5_round1_base50_hard_natural",
               dict(game_level_index=5, round_index=0,
                    end_round_one_based=99, epoch=4,
                    reroll_epoch_cache=4),
               [1, 2])
    add_reroll("level5_round11_override60_hard_natural",
               dict(game_level_index=5, round_index=10,
                    end_round_one_based=99, epoch=4,
                    reroll_epoch_cache=4),
               [1, 2])
    add_reroll("level5_round99_override60",
               dict(game_level_index=5, round_index=98,
                    end_round_one_based=99, epoch=4,
                    reroll_epoch_cache=4),
               [1, 2])
    add_reroll("price_scale_half",
               dict(epoch=1, reroll_epoch_cache=1, price_scale=0.5),
               [1, 2, 3])
    add_reroll("price_scale_float32_0_9",
               dict(epoch=1, reroll_epoch_cache=1,
                    price_scale=f32(0.9)),
               [1])
    add_reroll("price_scale_1_25",
               dict(game_level_index=2, round_index=0,
                    end_round_one_based=3, epoch=1,
                    reroll_epoch_cache=1, price_scale=1.25),
               [1, 2])
    add_reroll("manager_missing_fallback_base10",
               dict(manager_present=False, epoch=1,
                    reroll_epoch_cache=1),
               [1, 2])
    add_reroll("level_index_out_of_range_fallback_base10",
               dict(game_level_index=6, epoch=1, reroll_epoch_cache=1),
               [1])
    add_reroll("round_clamped_high_override60",
               dict(game_level_index=5, round_index=999,
                    end_round_one_based=99, epoch=4,
                    reroll_epoch_cache=4),
               [1])
    add_reroll("decrement_below_baseline_then_charge",
               dict(epoch=5, reroll_epoch_cache=5, reroll_cached_max=4),
               [5, 2, 3, 4, 5])

    # -- rule change sequences ---------------------------------------------
    vec["rule_change_sequences"] = []

    def add_rule(name, overrides, steps):
        initial = mk_state(**overrides)
        initial_json = pick_state(initial, RULE_STATE_FIELDS)
        state = dict(initial)
        expected = []
        for step in steps:
            op = step["op"]
            if op == "quote":
                expected.append(model.get_fam_rule_change_cost(state))
            elif op == "pay":
                expected.append(model.pay_fam_rule_change_cost(
                    state, int(step["coin_before"])))
            else:
                raise SystemExit(f"unknown op {op}")
        vec["rule_change_sequences"].append({
            "name": name,
            "state": initial_json,
            "steps": steps,
            "expected": expected,
        })

    add_rule("l1_single_lookup_repeat_pay_no_escalation",
             dict(game_level_index=1, round_index=0,
                  end_round_one_based=3, epoch=1, change_epoch_cache=1,
                  selected_item_id=3),
             [{"op": "pay", "coin_before": 1000},
              {"op": "pay", "coin_before": 950},
              {"op": "quote"}])
    add_rule("l1_missing_item_base_escalation",
             dict(game_level_index=1, round_index=0,
                  end_round_one_based=3, epoch=1, change_epoch_cache=1,
                  selected_item_id=14),
             [{"op": "pay", "coin_before": 500},
              {"op": "quote"},
              {"op": "pay", "coin_before": 490},
              {"op": "quote"}])
    add_rule("l2_combo_lookup_then_pay",
             dict(game_level_index=2, round_index=1,
                  end_round_one_based=3, epoch=5, change_epoch_cache=5,
                  change_count=3, selected_item_id=8,
                  selected_partner_id=9, selected_is_combo=True,
                  selected_combo_cost=-1),
             [{"op": "quote"},
              {"op": "pay", "coin_before": 1000},
              {"op": "quote"}])
    add_rule("l2_combo_cached_cost_used_without_lookup",
             dict(game_level_index=2, round_index=0,
                  end_round_one_based=3, epoch=5, change_epoch_cache=5,
                  selected_item_id=3, selected_partner_id=19,
                  selected_is_combo=False, selected_combo_cost=777),
             [{"op": "quote"},
              {"op": "pay", "coin_before": 1000}])
    add_rule("l2_combo_miss_falls_to_base_not_single",
             dict(game_level_index=2, round_index=0,
                  end_round_one_based=3, epoch=5, change_epoch_cache=5,
                  selected_item_id=1, selected_partner_id=8,
                  selected_is_combo=False),
             [{"op": "pay", "coin_before": 100},
              {"op": "quote"}])
    add_rule("single_branch_item_lookup_without_combo_or_partner",
             dict(game_level_index=2, round_index=0,
                  end_round_one_based=3, epoch=5, change_epoch_cache=5,
                  selected_item_id=3, selected_partner_id=0,
                  selected_is_combo=False),
             [{"op": "quote"}])
    add_rule("partner_only_combo_miss_falls_to_base_not_single",
             dict(game_level_index=2, round_index=0,
                  end_round_one_based=3, epoch=5, change_epoch_cache=5,
                  selected_item_id=3, selected_partner_id=1,
                  selected_is_combo=False),
             [{"op": "pay", "coin_before": 500},
              {"op": "quote"}])
    add_rule("l1_no_combos_combo_flag_falls_to_single_lookup",
             dict(game_level_index=1, round_index=0,
                  end_round_one_based=3, epoch=1, change_epoch_cache=1,
                  selected_item_id=1, selected_partner_id=3,
                  selected_is_combo=True),
             [{"op": "quote"}])
    add_rule("l5_table2_combo_hit_uses_level2_table",
             dict(game_level_index=5,
                  round_index=next(i for i, r in enumerate(l5["rounds"])
                                   if r["fam_table_level"] == 2),
                  end_round_one_based=99, epoch=7, change_epoch_cache=7,
                  selected_item_id=8, selected_partner_id=9,
                  selected_is_combo=True),
             [{"op": "quote"},
              {"op": "pay", "coin_before": 1000}])
    add_rule("l5_table2_combo_miss_base_uses_level5_override60",
             dict(game_level_index=5,
                  round_index=next(i for i, r in enumerate(l5["rounds"])
                                   if r["fam_table_level"] == 2),
                  end_round_one_based=99, epoch=7, change_epoch_cache=7,
                  selected_item_id=2, selected_partner_id=12,
                  selected_is_combo=True),
             [{"op": "pay", "coin_before": 1000},
              {"op": "quote"}])
    add_rule("l5_table3_combo_hit_uses_level3_table",
             dict(game_level_index=5,
                  round_index=next(i for i, r in enumerate(l5["rounds"])
                                   if r["fam_table_level"] == 3),
                  end_round_one_based=99, epoch=7, change_epoch_cache=7,
                  selected_item_id=13, selected_partner_id=6,
                  selected_is_combo=True),
             [{"op": "quote"}])
    add_rule("l5_table3_combo_reversed_miss_base60",
             dict(game_level_index=5,
                  round_index=next(i for i, r in enumerate(l5["rounds"])
                                   if r["fam_table_level"] == 3),
                  end_round_one_based=99, epoch=7, change_epoch_cache=7,
                  selected_item_id=6, selected_partner_id=13,
                  selected_is_combo=True),
             [{"op": "quote"}])
    add_rule("l5_table1_selection_level1_single_hit",
             dict(game_level_index=5, round_index=0,
                  end_round_one_based=99, epoch=7, change_epoch_cache=7,
                  selected_item_id=3, selected_partner_id=7,
                  selected_is_combo=True),
             [{"op": "quote"}])
    add_rule("l5_table1_selection_level1_single_miss_base50",
             dict(game_level_index=5, round_index=0,
                  end_round_one_based=99, epoch=7, change_epoch_cache=7,
                  selected_item_id=8, selected_partner_id=9,
                  selected_is_combo=True),
             [{"op": "quote"}])
    add_rule("l5_table3_single_lookup_level3",
             dict(game_level_index=5,
                  round_index=next(i for i, r in enumerate(l5["rounds"])
                                   if r["fam_table_level"] == 3),
                  end_round_one_based=99, epoch=7, change_epoch_cache=7,
                  selected_item_id=8, selected_partner_id=0,
                  selected_is_combo=False),
             [{"op": "quote"}])
    add_rule("epoch_reset_keeps_combo_cache_555",
             dict(game_level_index=2, round_index=0,
                  end_round_one_based=3, epoch=9, change_epoch_cache=3,
                  change_count=7, selected_item_id=1,
                  selected_partner_id=19, selected_is_combo=True,
                  selected_combo_cost=555),
             [{"op": "quote"},
              {"op": "pay", "coin_before": 1000}])
    add_rule("epoch_reset_then_escalation",
             dict(game_level_index=2, round_index=0,
                  end_round_one_based=3, epoch=9, change_epoch_cache=3,
                  change_count=7, selected_item_id=1,
                  selected_partner_id=8, selected_is_combo=False),
             [{"op": "quote"},
              {"op": "pay", "coin_before": 100},
              {"op": "quote"}])
    add_rule("zero_lookup_cost_pay_skips_coin",
             dict(game_level_index=2, round_index=0,
                  end_round_one_based=3, epoch=5, change_epoch_cache=5,
                  selected_item_id=3, selected_partner_id=19,
                  selected_is_combo=True, selected_combo_cost=-5),
             [{"op": "pay", "coin_before": 100},
              {"op": "quote"}])
    add_rule("manager_missing_base_fallback10",
             dict(game_level_index=2, round_index=0,
                  manager_present=False, epoch=1, change_epoch_cache=1,
                  selected_item_id=3),
             [{"op": "quote"},
              {"op": "pay", "coin_before": 50}])
    add_rule("price_scale_half_lookup",
             dict(game_level_index=1, round_index=0,
                  end_round_one_based=3, epoch=1, change_epoch_cache=1,
                  selected_item_id=3, price_scale=0.5),
             [{"op": "quote"}])
    add_rule("price_scale_0_9_lookup_and_base",
             dict(game_level_index=1, round_index=0,
                  end_round_one_based=3, epoch=1, change_epoch_cache=1,
                  selected_item_id=1, price_scale=f32(0.9)),
             [{"op": "quote"}])
    add_rule("price_scale_0_9_base_escalation",
             dict(game_level_index=1, round_index=0,
                  end_round_one_based=3, epoch=1, change_epoch_cache=1,
                  selected_item_id=14, price_scale=f32(0.9)),
             [{"op": "quote"}])
    add_rule("coin_clamp_and_negative_coin_allowed",
             dict(game_level_index=1, round_index=0,
                  end_round_one_based=3, epoch=1, change_epoch_cache=1,
                  selected_item_id=3),
             [{"op": "pay", "coin_before": INT32_MAX},
              {"op": "pay", "coin_before": INT32_MIN},
              {"op": "pay", "coin_before": 10}])
    add_rule("change_count_overflow_to_zero",
             dict(game_level_index=1, round_index=0,
                  end_round_one_based=3, epoch=1, change_epoch_cache=1,
                  change_count=INT32_MAX, selected_item_id=14),
             [{"op": "quote"}])
    add_rule("scaler_clamps_int32_max",
             dict(game_level_index=1, round_index=0,
                  end_round_one_based=3, epoch=1, change_epoch_cache=1,
                  change_count=INT32_MAX - 1, selected_item_id=14),
             [{"op": "quote"}])
    add_rule("negative_change_count_pay_increments_to_zero",
             dict(game_level_index=1, round_index=0,
                  end_round_one_based=3, epoch=1, change_epoch_cache=1,
                  change_count=-1, selected_item_id=3),
             [{"op": "pay", "coin_before": 200}])
    add_rule("hard_level_round_cost_multiplier_still_1",
             dict(game_level_index=5, round_index=98,
                  end_round_one_based=99, epoch=2, change_epoch_cache=2,
                  selected_item_id=14, selected_partner_id=0,
                  selected_is_combo=False),
             [{"op": "quote"}])

    # -- HUD snapshots ------------------------------------------------------
    vec["hud_snapshots"] = []
    hud_cases = [
        ("l1_default", mk_state(game_level_index=1, round_index=0,
                                epoch=0, reroll_epoch_cache=0,
                                change_epoch_cache=0, selected_item_id=3),
         1),
        ("l5_round99_end_flag_table4", mk_state(
            game_level_index=5, round_index=98, end_round_one_based=99,
            end_round_flag=True, table_level_threshold=0, epoch=5,
            reroll_epoch_cache=4, reroll_cached_max=3,
            free_reroll_base=1, free_reroll_bonus=2,
            selected_item_id=13, selected_partner_id=6,
            selected_is_combo=True, change_epoch_cache=5), 5),
        ("l5_round99_end_flag_false_table3", mk_state(
            game_level_index=5, round_index=98, end_round_one_based=99,
            end_round_flag=False, table_level_threshold=0, epoch=5,
            reroll_epoch_cache=5, reroll_cached_max=0,
            selected_item_id=13, selected_partner_id=6,
            selected_is_combo=True, change_epoch_cache=5), 4),
        ("l5_round9_internal2_resolved4", mk_state(
            game_level_index=5, round_index=8, end_round_one_based=99,
            end_round_flag=False, table_level_threshold=0, epoch=3,
            reroll_epoch_cache=3, reroll_cached_max=0, hard_flag=True,
            selected_item_id=8, selected_partner_id=0,
            selected_is_combo=False, change_epoch_cache=3), 2),
        ("l2_hard_flag", mk_state(
            game_level_index=2, round_index=1, end_round_one_based=3,
            hard_flag=True, epoch=4, reroll_epoch_cache=3,
            reroll_cached_max=1, free_reroll_base=1,
            selected_item_id=8, selected_partner_id=9,
            selected_is_combo=True, change_epoch_cache=4,
            change_count=2), 3),
        ("manager_missing", mk_state(
            game_level_index=1, round_index=0, manager_present=False,
            epoch=1, reroll_epoch_cache=1, change_epoch_cache=1,
            selected_item_id=3), 1),
    ]
    for name, state, reroll_count in hud_cases:
        state_json = pick_state(state, RULE_STATE_FIELDS + [
            "reroll_epoch_cache", "reroll_cached_max",
            "free_reroll_base", "free_reroll_bonus"])
        vec["hud_snapshots"].append({
            "name": name,
            "state": state_json,
            "reroll_count": reroll_count,
            "expected": model.hud_snapshot(dict(state), reroll_count),
        })

    return vec


def build_document(raw, dossier, normalized, raw_sha, dossier_sha,
                   normalized_sha):
    levels, cooked, difficulty, defaults_used = build_levels(
        raw, dossier, normalized)
    model = Model(levels, cooked, difficulty)
    vectors = build_vectors(model, levels, cooked, difficulty)
    return {
        "schema": "p87_agent43_level_state_vectors/v1",
        "task": "p87",
        "agent": "agent-43",
        "source": {
            "exe_sha256": EXE_SHA256,
            "exe_bytes": EXE_BYTES,
            "level_data_path": RAW_REL,
            "level_data_sha256": raw_sha,
            "levels_data_path": NORMALIZED_REL,
            "levels_data_sha256": normalized_sha,
            "dossier_path": DOSSIER_REL,
            "dossier_sha256": dossier_sha,
            "level_count": len(levels),
            "round_count": sum(lv["round_count"] for lv in levels),
            "item_count": sum(len(lv["items"]) for lv in cooked),
            "combo_count": sum(len(lv["combos"]) for lv in cooked),
            "random_pair_combo_count": sum(
                1 for lv in cooked for c in lv["combos"]
                if c["random_pair"]),
            "override_round_count": sum(
                1 for lv in levels for r in lv["rounds"]
                if r["reroll_cost_base_override"] > 0),
            "dossier_defaults_used": defaults_used,
            "native_functions": {
                "ResolveGameLevelByIndex": "0x144e0aec0",
                "GetCurrentGameLevel": "0x144e0a880",
                "GetRoundData": "0x144de6b00",
                "GetRoundCostBase": "0x144de6ab0",
                "GetCurrentFamTableLevel": "0x144e0add0",
                "ResolveCurrentFamTableLevel": "0x144e0b900",
                "GetActiveDifficultyModifiers": "0x144e0ab30",
                "GetCurrentFamAlcoholMax": "0x144df0df0",
                "GetRerollCost": "0x144df0c30",
                "GetFamRuleChangeCost": "0x144df1400",
                "PayFamRuleChangeCost": "0x144df3310",
                "GetSingleChangeCost": "0x144df0840",
                "GetComboChangeCost": "0x144df0940",
            },
        },
        "difficulty": difficulty,
        "levels": levels,
        "cooked_costs": cooked,
        "vectors": vectors,
    }


def render(doc) -> bytes:
    return (json.dumps(doc, indent=2, ensure_ascii=True) + "\n").encode("utf-8")


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write", action="store_true",
                        help="write the vector JSON instead of checking")
    args = parser.parse_args(argv)

    raw, dossier, normalized, raw_sha, dossier_sha, normalized_sha = load_sources()
    doc = build_document(raw, dossier, normalized, raw_sha, dossier_sha,
                         normalized_sha)
    payload = render(doc)
    out_path = ROOT / OUT_REL

    if args.write:
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_bytes(payload)
        print(f"wrote {OUT_REL}: {len(payload)} bytes "
              f"sha256={hashlib.sha256(payload).hexdigest()}")
    else:
        if not out_path.exists():
            print(f"missing {OUT_REL}; run with --write", file=sys.stderr)
            return 1
        existing = out_path.read_bytes()
        if existing != payload:
            print(f"{OUT_REL} is stale; run with --write", file=sys.stderr)
            return 1
        print(f"{OUT_REL} up to date: {len(payload)} bytes "
              f"sha256={hashlib.sha256(payload).hexdigest()}")

    groups = doc["vectors"]
    counts = ", ".join(f"{k}={len(v)}" for k, v in groups.items())
    print(f"levels={len(doc['levels'])} "
          f"rounds={doc['source']['round_count']} "
          f"items={doc['source']['item_count']} "
          f"combos={doc['source']['combo_count']} "
          f"overrides={doc['source']['override_round_count']}")
    print(f"groups: {counts}")
    print(f"total vector entries: {sum(len(v) for v in groups.values())}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
