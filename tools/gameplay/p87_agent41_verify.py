#!/usr/bin/env python3
"""p87 agent-41: independent level-data and Fam runtime adapter verifier.

This helper tool is read-only with respect to the repository. It independently
re-derives the expected cooked DA_GameLevel_01..05 data (raw serialized values
plus p08 dossier defaults) and checks it against:

  1. src/gameplay/p16_agent12_fam_levels_data.inc (generated session decks),
  2. src/gameplay/fam_skill_runtime_data.inc (recovered catalog game levels +
     all 111 rounds),
  3. data/gameplay/levels.json (compiled level export),
  4. analysis/gameplay/fam_runtime_recovered.json data_evidence.game_levels.

When a build directory is supplied (or --harness-dir with prebuilt objects),
it compiles a small standalone C++17 harness in a temporary directory against
the repository headers and the existing static library objects (never editing
repo files), then compares the C++ adapters against the Python recovered
reference model tools/gameplay/fam_runtime_model.py:

  * fam::fam_current_alcohol_max over all 111 rounds x {1.0, 1.5} + edges,
  * p16_agent12 cooked decks + build_fam_session_deck joins (5 levels x hard),
  * p16_agent12 select_fam_session_skill over 340 deterministic vectors,
  * p16_agent12 activation/coin multiplier vectors,
  * p16_agent37 gauge/spend/Femme/max-down vectors,
  * fam::fam_rule_change_cost / fam::fam_reroll_cost vectors (111 rounds
    alcohol max included above; cost vectors exercise cache/epoch/free/price),
    including an independent D1 assertion that the native 0x144df0c30
    same-epoch count>=cached_max path leaves cached_max unchanged.

Exit code 0 on PASS, 1 on any mismatch, 2 on usage/setup error. Stdlib only.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import re
import shutil
import struct
import subprocess
import sys
import tempfile
from pathlib import Path

TOOL_DIR = Path(__file__).resolve().parent
REPO_ROOT = TOOL_DIR.parents[1]
if str(TOOL_DIR) not in sys.path:
    sys.path.insert(0, str(TOOL_DIR))
import fam_runtime_model as model  # noqa: E402

RAW_REL = "analysis/gameplay/extracted/data/game_levels.json"
DOSSIER_REL = "analysis/gameplay/fam_runtime_recovered.json"
LEVELS_REL = "data/gameplay/levels.json"
DECK_INC_REL = "src/gameplay/p16_agent12_fam_levels_data.inc"
CATALOG_INC_REL = "src/gameplay/fam_skill_runtime_data.inc"

# Pins recorded by a11's p87 conformance slice and the existing generator.
PINNED_RAW_SHA = "d832d43a6ab688ceb538ecfe373c031c0de91a09dcf0be8ca9e6f120937bb705"
PINNED_DOSSIER_SHA = "cd39ced13bc5c26ed248797dcca064a42fcd7532c30b2a8f3abff810648f34e8"

WEIGHT_SCALING = {
    "EBCS_FamSkillWeightScaling::None": 0,
    "EBCS_FamSkillWeightScaling::FamAlcoholHalfDouble": 2,
}
CUTIN_CATEGORY = {
    None: 0,
    "EBCS_FamTrickCategory::Bottle": 1,
    "EBCS_FamTrickCategory::Rule": 2,
    "EBCS_FamTrickCategory::Card": 3,
}
FULL_DRINKS = [10, 20, 30, 40, 50, 60, 70, 80, 90, 100, 110, 120]
BASE_DRINKS = [10, 20, 30, 40]
# First/last cooked round FamAlcoholMax per level 1..5 (verified against raw).
FIRST_MAX = [6, 36, 66, 108, 6]
LAST_MAX = [18, 48, 78, 168, 258]
RAND_PAIRS = [(0, 0), (16384, 8192), (32767, 16384), (12345, 30000)]


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def f32_bits(value: float) -> int:
    return struct.unpack("<I", struct.pack("<f", float(value)))[0]


def f32_from_bits(bits: int) -> float:
    return struct.unpack("<f", struct.pack("<I", bits & 0xFFFFFFFF))[0]


def llround_positive(value: float) -> int:
    if not math.isfinite(value):
        return 0
    # C++ std::llround: round half away from zero.
    return int(math.floor(value + 0.5)) if value >= 0 else -int(math.floor(-value + 0.5))


def trunc_div(a: int, b: int) -> int:
    q = abs(a) // abs(b)
    return q if (a >= 0) == (b >= 0) else -q


def asset_id(asset) -> int:
    if isinstance(asset, int):
        return asset
    base = str(asset).rsplit("/", 1)[-1]
    m = re.search(r"(\d+)$", base)
    if not m:
        raise ValueError(f"no numeric id in asset {asset!r}")
    return int(m.group(1))


class Verifier:
    def __init__(self) -> None:
        self.checks: list[tuple[str, bool, str]] = []
        self.mismatches: list[str] = []
        self.vec_mismatches: list[str] = []
        self.equal_count = 0
        self.vector_count = 0

    def check(self, name: str, ok: bool, detail: str = "") -> bool:
        self.checks.append((name, bool(ok), detail))
        if not ok:
            self.mismatches.append(f"{name}: {detail}")
        return bool(ok)

    def equal(self, name: str, got, want, context: str = "") -> bool:
        self.equal_count += 1
        if got == want:
            return True
        msg = f"{context} got={got!r} want={want!r}".strip()
        return self.check(name, False, msg)

    def vec(self, name: str, got, want, key: str = "") -> None:
        self.vector_count += 1
        if got != want:
            self.vec_mismatches.append(f"{name}[{key}] got={got!r} want={want!r}")

    def finish(self) -> int:
        shown = self.vec_mismatches[:40]
        for line in shown:
            print(f"FAIL {line}")
        if len(self.vec_mismatches) > len(shown):
            print(f"FAIL ... {len(self.vec_mismatches) - len(shown)} more vector mismatches")
        for name, ok, detail in self.checks:
            if ok:
                print(f"PASS {name}" + (f" {detail}" if detail else ""))
            else:
                print(f"FAIL {name} {detail}")
        failed_checks = sum(1 for _, ok, _ in self.checks if not ok)
        print(
            f"p87_agent41_verify: check_calls={len(self.checks)} equal_assertions={self.equal_count} "
            f"failed_checks={failed_checks} vectors={self.vector_count} "
            f"failed_vectors={len(self.vec_mismatches)}"
        )
        return 0 if failed_checks == 0 and not self.vec_mismatches else 1


# ---------------------------------------------------------------------------
# Raw / dossier / compiled level sources
# ---------------------------------------------------------------------------
def parse_raw_levels(raw_doc: dict) -> list[dict]:
    levels = []
    for asset in raw_doc["assets"]:
        props = asset.get("properties", {})
        items = []
        for entry in props.get("FamSkillItems", []):
            items.append({
                "item_id": asset_id(entry["SkillItem"]["asset"]),
                "weight": float(entry["Weight"]),
                "weight_scaling": WEIGHT_SCALING[entry.get("WeightScaling")],
                "change_cost": int(entry["ChangeCost"]),
            })
        combos = []
        for c in props.get("FamSkillCombos", []):
            it = c.get("SkillItem")
            pt = c.get("PartnerSkillItem")
            combos.append({
                "random_pair": bool(c.get("bRandomPair")),
                "item_id": 0 if it is None else asset_id(it["asset"]),
                "partner_id": 0 if pt is None else asset_id(pt["asset"]),
                "weight": float(c["Weight"]),
                "weight_scaling": WEIGHT_SCALING[c.get("WeightScaling")],
                "change_cost": int(c["ChangeCost"]),
            })
        rounds = []
        for r in props.get("Rounds", []):
            rounds.append({
                "internal": int(r["InternalLevel"]),
                "fam_table": int(r["FamTableLevel"]),
                "alcohol_max": int(r["FamAlcoholMax"]),
                "reroll_override": int(r.get("RerollCostBaseOverride", 0)),
            })
        levels.append({
            "name": asset["name"],
            "raw_level_index": props.get("LevelIndex"),
            "raw_reroll_base": props.get("RerollCostBase"),
            "raw_combo_chance": props.get("FamSkillComboBaseChance"),
            "raw_pair_pct": props.get("RandomFamSkillPairCostPercent"),
            "items": items,
            "combos": combos,
            "rounds": rounds,
        })
    return levels


def parse_dossier_levels(dossier: dict) -> list[dict]:
    return dossier["data_evidence"]["game_levels"]


def expected_levels(raw_levels: list[dict], dossier_levels: list[dict],
                   v: Verifier) -> tuple[list[dict], list[str]]:
    """Resolve raw + dossier defaults and cross-check both sources."""
    by_name = {d["name"]: d for d in dossier_levels}
    v.equal("dossier.levels.count", len(dossier_levels), 5)
    v.equal("raw.levels.count", len(raw_levels), 5)
    out = []
    absent_fields = []
    for raw in raw_levels:
        name = raw["name"]
        v.equal("dossier.level.present", name in by_name, True, f"level={name}")
        if name not in by_name:
            continue
        d = by_name[name]
        pairs = [
            ("LevelIndex", raw["raw_level_index"], "level_index"),
            ("RerollCostBase", raw["raw_reroll_base"], "reroll_cost_base"),
            ("FamSkillComboBaseChance", raw["raw_combo_chance"], "fam_skill_combo_base_chance"),
            ("RandomFamSkillPairCostPercent", raw["raw_pair_pct"], "random_fam_skill_pair_cost_percent"),
        ]
        effective = {}
        for field, raw_val, dkey in pairs:
            dval = d.get(dkey)
            if raw_val is None:
                absent_fields.append(f"{name}.{field}<-dossier")
                effective[dkey] = dval
            else:
                v.equal("dossier.field.agrees_raw", raw_val == dval, True,
                        f"{name}.{field} raw={raw_val!r} dossier={dval!r}")
                effective[dkey] = raw_val
        v.equal("dossier.items.ids", d.get("fam_skill_item_ids"),
                [i["item_id"] for i in raw["items"]], f"level={name}")
        v.equal("dossier.combos.count", d.get("fam_skill_combos_count"),
                len(raw["combos"]), f"level={name}")
        v.equal("dossier.random_pair.count", d.get("random_pair_combos"),
                sum(1 for c in raw["combos"] if c["random_pair"]), f"level={name}")
        dossier_rounds = [
            {
                "internal": int(r.get("InternalLevel", r.get("internalLevel", 0))),
                "fam_table": int(r.get("FamTableLevel", r.get("famTableLevel", 0))),
                "alcohol_max": int(r.get("FamAlcoholMax", r.get("famAlcoholMax", 0))),
                "reroll_override": int(r.get("RerollCostBaseOverride", r.get("rerollCostBaseOverride", 0))),
            }
            for r in d.get("rounds", [])
        ]
        v.equal("dossier.rounds.match_raw", dossier_rounds == raw["rounds"], True, f"level={name}")
        out.append({
            "name": name,
            "level_index": int(effective["level_index"]),
            "reroll_cost_base": int(effective["reroll_cost_base"]),
            "combo_chance": float(effective["fam_skill_combo_base_chance"]),
            "pair_pct": int(effective["random_fam_skill_pair_cost_percent"]),
            "items": raw["items"],
            "combos": raw["combos"],
            "rounds": raw["rounds"],
        })
    out.sort(key=lambda l: l["level_index"])
    v.equal("raw.effective.level_indices", [l["level_index"] for l in out], [1, 2, 3, 4, 5])
    v.equal("raw.totals", (
        sum(len(l["items"]) for l in out),
        sum(len(l["combos"]) for l in out),
        sum(1 for l in out for c in l["combos"] if c["random_pair"]),
        sum(len(l["rounds"]) for l in out),
    ), (51, 30, 3, 111))
    for l in out:
        v.equal("raw.rounds.nonempty", len(l["rounds"]) > 0, True, f"level={l['name']}")
    return out, absent_fields


# ---------------------------------------------------------------------------
# C++ generated include parsers (independent regex parsers, not the generator)
# ---------------------------------------------------------------------------
def parse_cooked_levels_inc(text: str) -> tuple[dict, list[dict]]:
    header = {}
    m = re.search(r"Raw source SHA-256: ([0-9a-f]{64})", text)
    header["raw_sha"] = m.group(1) if m else None
    m = re.search(r"Dossier SHA-256: ([0-9a-f]{64})", text)
    header["dossier_sha"] = m.group(1) if m else None
    m = re.search(r"Levels: (\d+)\s+Items: (\d+)\s+Combos: (\d+)\s+RandomPairCombos: (\d+)", text)
    if m:
        header["counts"] = tuple(int(x) for x in m.groups())
    else:
        header["counts"] = None
    m = re.search(r"// value: ([^\n]*)", text)
    header["absent_fields"] = [s.strip() for s in m.group(1).split(",") if s.strip()] if m else []
    chunks = text.split("CookedFamLevel{")[1:]
    levels = []
    for chunk in chunks:
        m_name = re.search(r'/\*name=\*/"([^"]*)"', chunk)
        if not m_name:
            continue
        m_chance = re.search(r"/\*fam_skill_combo_base_chance=\*/([^,\s]+)", chunk)
        level = {
            "name": m_name.group(1),
            "level_index": int(re.search(r"/\*level_index=\*/(\d+)", chunk).group(1)),
            "combo_chance": float(m_chance.group(1)) if m_chance else None,
            "pair_pct": int(re.search(r"/\*random_fam_skill_pair_cost_percent=\*/(\d+)", chunk).group(1)),
            "items": [],
            "combos": [],
        }
        for body in re.findall(r"CookedFamLevelItem\{([^}]*)\}", chunk):
            parts = [p.strip() for p in body.split(",")]
            level["items"].append({
                "item_id": int(parts[0]),
                "weight": float(parts[1].rstrip("fF")),
                "weight_scaling": int(parts[2]),
                "change_cost": int(parts[3]),
            })
        for body in re.findall(r"CookedFamLevelCombo\{([^}]*)\}", chunk):
            parts = [p.strip() for p in body.split(",")]
            rp = parts[0]
            if rp not in ("true", "false"):
                raise ValueError(f"bad random_pair literal {rp!r}")
            level["combos"].append({
                "random_pair": rp == "true",
                "item_id": int(parts[1]),
                "partner_id": int(parts[2]),
                "weight": float(parts[3].rstrip("fF")),
                "weight_scaling": int(parts[4]),
                "change_cost": int(parts[5]),
            })
        levels.append(level)
    return header, levels


def parse_catalog_levels_inc(text: str) -> list[dict]:
    chunks = text.split("RecoveredGameLevel{")[1:]
    levels = []
    for chunk in chunks:
        m_name = re.search(r'/\*name=\*/"([^"]*)"', chunk)
        if not m_name:
            continue

        def field(name: str, pattern: str) -> str:
            m = re.search(r"/\*" + name + r"=\*/" + pattern, chunk)
            if not m:
                raise ValueError(f"missing {name} in RecoveredGameLevel chunk")
            return m.group(1)

        item_ids = [int(x) for x in field("fam_skill_item_ids", r"\{([^}]*)\}").split(",") if x.strip()]
        rounds = []
        for body in re.findall(r"RecoveredGameLevelRound\{([^}]*)\}", chunk):
            parts = [int(p.strip()) for p in body.split(",")]
            rounds.append({
                "internal": parts[0],
                "fam_table": parts[1],
                "alcohol_max": parts[2],
                "reroll_override": parts[3],
            })
        levels.append({
            "name": m_name.group(1),
            "level_index": int(field("level_index", r"(\d+)")),
            "reroll_cost_base": int(field("reroll_cost_base", r"(\d+)")),
            "combo_chance": float(field("fam_skill_combo_base_chance", r"([^,\s]+)")),
            "fam_skill_item_ids": item_ids,
            "fam_skill_combos_count": int(field("fam_skill_combos_count", r"(\d+)")),
            "random_pair_combos": int(field("random_pair_combos", r"(\d+)")),
            "pair_pct": int(field("random_fam_skill_pair_cost_percent", r"(\d+)")),
            "rounds": rounds,
        })
    return levels


def item_lists_equal(a: list[dict], b: list[dict]) -> bool:
    if len(a) != len(b):
        return False
    for x, y in zip(a, b):
        if x["item_id"] != y["item_id"] or x["weight_scaling"] != y["weight_scaling"] \
                or x["change_cost"] != y["change_cost"]:
            return False
        if f32_bits(x["weight"]) != f32_bits(y["weight"]):
            return False
    return True


def combo_lists_equal(a: list[dict], b: list[dict]) -> bool:
    if len(a) != len(b):
        return False
    for x, y in zip(a, b):
        if (x["random_pair"], x["item_id"], x["partner_id"], x["weight_scaling"], x["change_cost"]) != (
                y["random_pair"], y["item_id"], y["partner_id"], y["weight_scaling"], y["change_cost"]):
            return False
        if f32_bits(x["weight"]) != f32_bits(y["weight"]):
            return False
    return True


def check_static(v: Verifier, repo: Path) -> tuple[dict, dict]:
    raw_path = repo / RAW_REL
    dossier_path = repo / DOSSIER_REL
    levels_path = repo / LEVELS_REL
    deck_inc_path = repo / DECK_INC_REL
    catalog_inc_path = repo / CATALOG_INC_REL
    raw_bytes = raw_path.read_bytes()
    dossier_bytes = dossier_path.read_bytes()
    raw_sha = sha256_bytes(raw_bytes)
    dossier_sha = sha256_bytes(dossier_bytes)
    v.check("source.raw.sha256.pin", raw_sha == PINNED_RAW_SHA, f"actual={raw_sha}")
    v.check("source.dossier.sha256.pin", dossier_sha == PINNED_DOSSIER_SHA, f"actual={dossier_sha}")
    print(f"INFO sha256 {RAW_REL}={raw_sha}")
    print(f"INFO sha256 {DOSSIER_REL}={dossier_sha}")
    for rel in (LEVELS_REL, DECK_INC_REL, CATALOG_INC_REL):
        data = (repo / rel).read_bytes()
        print(f"INFO sha256 {rel}={sha256_bytes(data)} bytes={len(data)}")
        if rel == LEVELS_REL:
            levels_sha = sha256_bytes(data)

    raw_doc = json.loads(raw_bytes.decode("utf-8"))
    dossier = json.loads(dossier_bytes.decode("utf-8"))
    raw_levels = parse_raw_levels(raw_doc)
    dossier_levels = parse_dossier_levels(dossier)
    expected, absent_fields = expected_levels(raw_levels, dossier_levels, v)

    # ---- deck include ----
    deck_text = deck_inc_path.read_text(encoding="utf-8")
    header, inc_levels = parse_cooked_levels_inc(deck_text)
    v.equal("deck_inc.header.raw_sha", header["raw_sha"], raw_sha)
    v.equal("deck_inc.header.dossier_sha", header["dossier_sha"], dossier_sha)
    v.equal("deck_inc.header.counts", header["counts"], (5, 51, 30, 3))
    v.equal("deck_inc.header.absent_fields", header["absent_fields"], absent_fields)
    v.equal("deck_inc.level_count", len(inc_levels), 5)
    for got, want in zip(inc_levels, expected):
        name = want["name"]
        v.equal("deck_inc.level.name", got["name"], name)
        v.equal("deck_inc.level_index", got["level_index"], want["level_index"], name)
        v.equal("deck_inc.combo_chance", got["combo_chance"], want["combo_chance"], name)
        v.equal("deck_inc.pair_pct", got["pair_pct"], want["pair_pct"], name)
        v.equal("deck_inc.items", item_lists_equal(got["items"], want["items"]), True, name)
        v.equal("deck_inc.combos", combo_lists_equal(got["combos"], want["combos"]), True, name)

    # ---- recovered catalog game levels include (111 rounds) ----
    catalog_text = catalog_inc_path.read_text(encoding="utf-8")
    cat_levels = parse_catalog_levels_inc(catalog_text)
    v.equal("catalog_inc.level_count", len(cat_levels), 5)
    v.equal("catalog_inc.total_rounds", sum(len(l["rounds"]) for l in cat_levels), 111)
    for got, want in zip(cat_levels, expected):
        name = want["name"]
        v.equal("catalog_inc.identity", (
            got["name"], got["level_index"], got["reroll_cost_base"], got["combo_chance"],
            got["pair_pct"], got["fam_skill_item_ids"], got["fam_skill_combos_count"],
            got["random_pair_combos"],
        ), (
            name, want["level_index"], want["reroll_cost_base"], want["combo_chance"],
            want["pair_pct"], [i["item_id"] for i in want["items"]], len(want["combos"]),
            sum(1 for c in want["combos"] if c["random_pair"]),
        ), name)
        v.equal("catalog_inc.rounds", got["rounds"], want["rounds"], name)

    # ---- compiled levels.json ----
    lv = json.loads(levels_path.read_text(encoding="utf-8"))
    counts = lv.get("counts", {})
    v.equal("levels_json.counts", (
        counts.get("levels"), counts.get("rounds"),
        counts.get("famSkillItems"), counts.get("famSkillCombos"),
    ), (5, 111, 51, 30))
    lv_levels = lv["data"]["levels"]
    v.equal("levels_json.level_count", len(lv_levels), 5)
    raw_by_name = {l["name"]: l for l in raw_levels}
    for entry in lv_levels:
        name = entry["id"]
        raw = raw_by_name.get(name)
        v.check("levels_json.level_present", raw is not None, name)
        if raw is None:
            continue
        # levels.json is the compiled raw export: absent raw fields stay None.
        v.equal("levels_json.raw_scalar_fields", (
            entry.get("levelIndex"), entry.get("rerollCostBase"),
            entry.get("famSkillComboBaseChance"),
        ), (raw["raw_level_index"], raw["raw_reroll_base"], raw["raw_combo_chance"]), name)
        got_rounds = [
            {
                "internal": int(r["internalLevel"]),
                "fam_table": int(r["famTableLevel"]),
                "alcohol_max": int(r["famAlcoholMax"]),
                "reroll_override": int(r["rerollCostBaseOverride"]),
            }
            for r in entry.get("rounds", [])
        ]
        v.equal("levels_json.rounds", got_rounds, raw["rounds"], name)
        got_items = []
        for it in entry.get("famSkillItems") or []:
            got_items.append({
                "item_id": asset_id(it["skillItem"]),
                "weight": float(it["weight"]),
                "weight_scaling": WEIGHT_SCALING[it["weightScaling"]],
                "change_cost": int(it["changeCost"]),
            })
        v.equal("levels_json.items", item_lists_equal(got_items, raw["items"]), True, name)
        got_combos = []
        for c in entry.get("famSkillCombos") or []:
            si = c.get("skillItem")
            pi = c.get("partnerSkillItem")
            got_combos.append({
                "random_pair": bool(c.get("randomPair")),
                "item_id": 0 if si is None else asset_id(si),
                "partner_id": 0 if pi is None else asset_id(pi),
                "weight": float(c["weight"]),
                "weight_scaling": WEIGHT_SCALING[c["weightScaling"]],
                "change_cost": int(c["changeCost"]),
            })
        v.equal("levels_json.combos", combo_lists_equal(got_combos, raw["combos"]), True, name)

    # ---- independent hard modifier membership from dossier ----
    hard = dossier["data_evidence"]["main_game_rule"]["hard_modifiers"]
    ignore_ids = [asset_id(x["asset"]) for x in hard["FamSkillsIgnoringFamAlcoholCondition"]]
    combo_mult = [(asset_id(x["SkillItem"]["asset"]), float(x["Multiplier"]))
                  for x in hard["FamSkillComboWeightMultipliers"]]
    v.equal("dossier.hard.ignore_ids", ignore_ids, [6])
    v.equal("dossier.hard.combo_mult", combo_mult, [(6, 2.0)])
    v.equal("dossier.hard.alcohol_mult", float(hard["FamAlcoholMaxMultiplier"]), 1.5)
    v.equal("levels_json.level_order", lv["data"].get("levelOrder"),
            ["/Game/Bacchus/Gameplay/MainGame/Level/DA_GameLevel_0%d" % i for i in range(1, 6)])

    return {
        "raw_sha": raw_sha,
        "dossier_sha": dossier_sha,
        "levels_sha": levels_sha,
        "deck_inc_sha": sha256_bytes(deck_text.encode("utf-8")),
        "catalog_inc_sha": sha256_bytes(catalog_text.encode("utf-8")),
    }, {
        "raw_levels": raw_levels,
        "expected": expected,
        "dossier": dossier,
    }


# ---------------------------------------------------------------------------
# Python oracle builders
# ---------------------------------------------------------------------------
def catalog_oracle(dossier: dict) -> tuple[dict[int, dict], list[dict], list[dict]]:
    items = {}
    for entry in dossier["data_evidence"]["fam_skills"]:
        serialized = entry.get("b_is_enabled_serialized", "default_true")
        enabled = not (serialized is False or serialized == "false" or serialized == "False")
        items[int(entry["skill_item_id"])] = {
            "id": int(entry["skill_item_id"]),
            "enabled": enabled,
            "cutin_category": CUTIN_CATEGORY.get(entry.get("cutin_category"), 0),
            "required_unlocked_special_drink_count": int(entry.get("required_unlocked_special_drink_count", 0)),
            "required_unlocked_drink_ids": [asset_id(x) for x in entry.get("required_unlocked_drinks", [])],
            "required_fam_alcohol_percent": int(entry.get("required_fam_alcohol_percent", 0)),
        }
    drinks = []
    for d in dossier["data_evidence"]["drinks"]:
        drinks.append({
            "drink_id": int(d["drink_id"]),
            "enabled": True,
            "is_special": bool(d.get("bIsSpecial", d.get("is_special", False))),
            "draw_only_by_transform": bool(d.get("bDrawOnlyByTransform", d.get("draw_only_by_transform", False))),
        })
    effects = []
    for entry in dossier["data_evidence"]["fam_skills"]:
        effects.append((int(entry["skill_item_id"]), entry))
    return items, drinks, effects


def oracle_deck(level: dict, items_cat: dict[int, dict], hard_active: bool,
                combo_mult: list[tuple[int, float]], ignore_ids: list[int]) -> dict:
    deck_items = []
    index_by_id = {}
    for idx, cooked in enumerate(level["items"]):
        cat = items_cat.get(cooked["item_id"])
        if cat is not None:
            enabled = cat["enabled"]
            cutin = cat["cutin_category"]
            req_pct = cat["required_fam_alcohol_percent"]
            req_special = cat["required_unlocked_special_drink_count"]
            req_drinks = list(cat["required_unlocked_drink_ids"])
        else:
            enabled, cutin, req_pct, req_special, req_drinks = False, 0, 0, 0, []
        item = {
            "id": cooked["item_id"],
            "enabled": enabled,
            "cutin_category": cutin,
            "weight": cooked["weight"],
            "weight_scaling": cooked["weight_scaling"],
            "change_cost": cooked["change_cost"],
            "required_fam_alcohol_percent": req_pct,
            "required_unlocked_special_drink_count": req_special,
            "required_unlocked_drink_ids": req_drinks,
        }
        deck_items.append(item)
        if cooked["item_id"] not in index_by_id:
            index_by_id[cooked["item_id"]] = idx
    deck_combos = []
    for cooked in level["combos"]:
        if cooked["random_pair"]:
            deck_combos.append({
                "b_random_pair": True, "item": {"enabled": False}, "partner": None,
                "weight": cooked["weight"], "weight_scaling": cooked["weight_scaling"],
                "change_cost": cooked["change_cost"],
            })
            continue
        item_index = index_by_id.get(cooked["item_id"], -1) if cooked["item_id"] > 0 else -1
        partner_index = index_by_id.get(cooked["partner_id"], -1) if cooked["partner_id"] > 0 else -1
        deck_combos.append({
            "b_random_pair": False,
            "item": deck_items[item_index] if item_index >= 0 else {"enabled": False},
            "partner": deck_items[partner_index] if partner_index >= 0 else None,
            "weight": cooked["weight"],
            "weight_scaling": cooked["weight_scaling"],
            "change_cost": cooked["change_cost"],
        })
    return {
        "items": deck_items,
        "combos": deck_combos,
        "ignore_ids": set(ignore_ids) if hard_active else set(),
        "item_weight_mult": {},
        "combo_weight_mult": {i: m for i, m in combo_mult} if hard_active else {},
        "combo_chance": level["combo_chance"],
    }


def oracle_unlocked(ids: list[int], drinks_cat: list[dict]) -> list[dict]:
    by_id = {d["drink_id"]: d for d in drinks_cat}
    out = []
    for drink_id in ids:
        d = by_id.get(drink_id)
        if d is not None:
            out.append({"drink_id": drink_id, "enabled": True,
                        "is_special": d["is_special"],
                        "draw_only_by_transform": d["draw_only_by_transform"]})
        else:
            out.append({"drink_id": drink_id, "enabled": True,
                        "is_special": False, "draw_only_by_transform": False})
    return out


def oracle_selection(level: dict, hard_in: bool, alcohol: int, alcohol_max: int,
                     force: bool, rand_combo: int, rand_single: int, unlock_set: int,
                     items_cat: dict[int, dict], drinks_cat: list[dict],
                     combo_mult: list[tuple[int, float]], ignore_ids: list[int]) -> dict:
    hard_active = hard_in or level["level_index"] == len(FIRST_MAX)
    diff = oracle_deck(level, items_cat, hard_active, combo_mult, ignore_ids)
    unlocked = oracle_unlocked(FULL_DRINKS if unlock_set == 0 else BASE_DRINKS, drinks_cat)
    picked = model.select_skill(
        items=diff["items"], combos=diff["combos"], unlocked_drinks=unlocked,
        fam_alcohol=alcohol, fam_alcohol_max=alcohol_max, diff=diff,
        force_combo_attempt=force, rand15_combo=rand_combo, rand15_single=rand_single,
    )
    item = picked.get("item")
    partner = picked.get("partner")
    rule_id = int(item["id"]) if item is not None else 0
    ok = item is not None and rule_id > 0
    return {
        "ok": 1 if ok else 0,
        "rule": rule_id if ok else 0,
        "partner": int(partner["id"]) if (ok and partner is not None) else 0,
        "is_combo": 1 if (ok and picked.get("is_combo")) else 0,
        "combo_cost": int(picked.get("combo_cost", -1)) if ok else -1,
        "error": "" if ok else "no_eligible_rule",
    }


def selection_grid() -> list[tuple[int, int, int, int, int, int, int, int]]:
    """(level, hard_in, alcohol, alcohol_max, force, rand_combo, rand_single, unlock_set)."""
    rows = []
    for li in range(5):
        level = li + 1
        for hard_in in (0, 1):
            for rm in (FIRST_MAX[li], LAST_MAX[li]):
                for alcohol in (0, 1, rm // 2, rm):
                    for rc, rs in RAND_PAIRS:
                        rows.append((level, hard_in, alcohol, rm, 0, rc, rs, 0))
            # Forced combo attempt + base-drink unlock set edge vectors.
            rows.append((level, hard_in, LAST_MAX[li], LAST_MAX[li], 1, 32767, 16384, 0))
            rows.append((level, hard_in, LAST_MAX[li], LAST_MAX[li], 0, 16384, 8192, 1))
    return rows


def coin_multiplier_oracle(rule_id: int, effects: list[tuple[int, dict]]) -> int:
    for entry_id, entry in effects:
        if entry_id != rule_id:
            continue
        serialized = entry.get("b_is_enabled_serialized", "default_true")
        enabled = not (serialized is False or serialized == "false" or serialized == "False")
        if not enabled:
            return 1
        multiplier = 1
        for eff in entry.get("effects", []):
            if eff.get("ability_class") != "BCS_FamSkillAbility_MultiplyCostCoin":
                continue
            mag = eff.get("event_magnitude")
            if mag is None:
                continue
            mag_f = float(mag)
            if not math.isfinite(mag_f):
                continue
            rounded = llround_positive(mag_f)
            if 0 < rounded <= 2147483647:
                multiplier = rounded
        return multiplier
    return 1


def max_down_oracle(base: int, cumulative: int, amount: int) -> int:
    if amount <= 0:
        return base
    total = min(cumulative + amount, 2147483647)
    new_max = base - total
    if new_max <= 0:
        return 0
    if new_max > 2147483647:
        return 2147483647
    return new_max


# ---------------------------------------------------------------------------
# Standalone C++ harness
# ---------------------------------------------------------------------------
HARNESS_CPP = r'''
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <cstring>
#include <limits>
#include <string>
#include <vector>

#include "gameplay/fam_skill_runtime.h"
#include "gameplay/p16_agent12_fam_session.h"
#include "gameplay/p16_agent37_fam_session.h"

namespace fam = dg::gameplay::fam;
namespace a12 = dg::gameplay::session::p16_agent12;
namespace a37 = dg::gameplay::session::p16_agent37;

static unsigned fbits(float f) {
  unsigned u = 0;
  std::memcpy(&u, &f, sizeof(u));
  return u;
}

static unsigned long long dbits(double d) {
  unsigned long long u = 0;
  std::memcpy(&u, &d, sizeof(u));
  return u;
}

static float from_bits(unsigned u) {
  float f = 0.0f;
  std::memcpy(&f, &u, sizeof(f));
  return f;
}

static int trunc_div2(int v) {
  return v / 2;  // C++ integer division truncates toward zero.
}

int main() {
  // 1. Cooked session decks (compiled from the generated include).
  for (const a12::CookedFamLevel& level : a12::cooked_fam_levels()) {
    std::printf("COOKED\t%d\t%s\t%d\t%016llx\t%zu\t%zu\n",
                level.level_index, level.name.c_str(),
                level.random_fam_skill_pair_cost_percent,
                dbits(level.fam_skill_combo_base_chance),
                level.items.size(), level.combos.size());
    for (std::size_t i = 0; i < level.items.size(); ++i) {
      const auto& it = level.items[i];
      std::printf("COOKED_ITEM\t%d\t%zu\t%d\t%u\t%d\t%d\n",
                  level.level_index, i, it.item_id, fbits(it.weight),
                  it.weight_scaling, it.change_cost);
    }
    for (std::size_t i = 0; i < level.combos.size(); ++i) {
      const auto& c = level.combos[i];
      std::printf("COOKED_COMBO\t%d\t%zu\t%d\t%d\t%d\t%u\t%d\t%d\n",
                  level.level_index, i, c.random_pair ? 1 : 0, c.item_id,
                  c.partner_id, fbits(c.weight), c.weight_scaling, c.change_cost);
    }
  }

  // 2. build_fam_session_deck joins (5 levels x hard input false/true).
  for (int level_index = 1; level_index <= 5; ++level_index) {
    for (int hard = 0; hard <= 1; ++hard) {
      const a12::FamSessionDeck deck =
          a12::build_fam_session_deck(level_index, hard != 0);
      std::printf("DECK\t%d\t%d\t%d\t%d\t%016llx\t%d\t%zu\t%zu\t%zu\t%zu\n",
                  level_index, hard, deck.level_found ? 1 : 0, deck.level_index,
                  dbits(deck.combo_chance), deck.random_pair_cost_percent,
                  deck.difficulty.ignore_ids.size(),
                  deck.difficulty.combo_weight_mult.size(),
                  deck.items.size(), deck.combos.size());
      for (int id : deck.difficulty.ignore_ids) {
        std::printf("DECK_IGNORE\t%d\t%d\t%d\n", level_index, hard, id);
      }
      for (const auto& kv : deck.difficulty.combo_weight_mult) {
        std::printf("DECK_COMBO_MULT\t%d\t%d\t%d\t%u\n", level_index, hard,
                    kv.first, fbits(kv.second));
      }
      for (std::size_t i = 0; i < deck.items.size(); ++i) {
        const auto& it = deck.items[i];
        std::printf("DECK_ITEM\t%d\t%d\t%zu\t%d\t%d\t%d\t%d\t%d\t%u\t%d\t%d\t",
                    level_index, hard, i, it.id, it.enabled ? 1 : 0,
                    it.cutin_category, it.required_fam_alcohol_percent,
                    it.required_unlocked_special_drink_count, fbits(it.weight),
                    it.weight_scaling, it.change_cost);
        for (std::size_t d = 0; d < it.required_unlocked_drink_ids.size(); ++d) {
          if (d) std::printf(",");
          std::printf("%d", it.required_unlocked_drink_ids[d]);
        }
        std::printf("\n");
      }
      for (std::size_t i = 0; i < deck.combos.size(); ++i) {
        const auto& c = deck.combos[i];
        std::printf("DECK_COMBO\t%d\t%d\t%zu\t%d\t%d\t%d\t%u\t%d\t%d\n",
                    level_index, hard, i, c.b_random_pair ? 1 : 0,
                    c.item_index, c.partner_index, fbits(c.weight),
                    c.weight_scaling, c.change_cost);
      }
    }
  }

  // 3. select_fam_session_skill vectors.
  static const int kFirstMax[5] = {6, 36, 66, 108, 6};
  static const int kLastMax[5] = {18, 48, 78, 168, 258};
  static const int kRandPairs[4][2] = {{0, 0}, {16384, 8192}, {32767, 16384}, {12345, 30000}};
  const std::vector<int> full_drinks = {10, 20, 30, 40, 50, 60, 70, 80, 90, 100, 110, 120};
  const std::vector<int> base_drinks = {10, 20, 30, 40};
  for (int li = 0; li < 5; ++li) {
    const int level = li + 1;
    for (int hard = 0; hard <= 1; ++hard) {
      for (int pass = 0; pass < 2; ++pass) {
        const int rm = pass == 0 ? kFirstMax[li] : kLastMax[li];
        const int alcohols[4] = {0, 1, rm / 2, rm};
        for (int ai = 0; ai < 4; ++ai) {
          for (int rp = 0; rp < 4; ++rp) {
            a12::FamSessionSelectionInput in;
            in.game_level_index = level;
            in.difficulty_hard = hard != 0;
            in.fam_intoxication = alcohols[ai];
            in.fam_alcohol_max = rm;
            in.unlocked_drink_ids = full_drinks;
            in.rand15_combo = kRandPairs[rp][0];
            in.rand15_single = kRandPairs[rp][1];
            in.force_combo_attempt = false;
            const auto out = a12::select_fam_session_skill(in);
            std::printf("SELECT\t%d\t%d\t%d\t%d\t0\t%d\t%d\t0\t%d\t%d\t%d\t%d\t%d\t%d\t%s\n",
                        level, hard, in.fam_intoxication, in.fam_alcohol_max,
                        in.rand15_combo, in.rand15_single, out.ok ? 1 : 0,
                        out.rule_id, out.partner_id, out.is_combo ? 1 : 0,
                        out.combo_cost, out.level_found ? 1 : 0,
                        out.error.empty() ? "-" : out.error.c_str());
          }
        }
      }
      {
        a12::FamSessionSelectionInput in;
        in.game_level_index = level;
        in.difficulty_hard = hard != 0;
        in.fam_intoxication = kLastMax[li];
        in.fam_alcohol_max = kLastMax[li];
        in.unlocked_drink_ids = full_drinks;
        in.rand15_combo = 32767;
        in.rand15_single = 16384;
        in.force_combo_attempt = true;
        const auto out = a12::select_fam_session_skill(in);
        std::printf("SELECT\t%d\t%d\t%d\t%d\t1\t%d\t%d\t0\t%d\t%d\t%d\t%d\t%d\t%d\t%s\n",
                    level, hard, in.fam_intoxication, in.fam_alcohol_max,
                    in.rand15_combo, in.rand15_single, out.ok ? 1 : 0,
                    out.rule_id, out.partner_id, out.is_combo ? 1 : 0,
                    out.combo_cost, out.level_found ? 1 : 0,
                    out.error.empty() ? "-" : out.error.c_str());
      }
      {
        a12::FamSessionSelectionInput in;
        in.game_level_index = level;
        in.difficulty_hard = hard != 0;
        in.fam_intoxication = kLastMax[li];
        in.fam_alcohol_max = kLastMax[li];
        in.unlocked_drink_ids = base_drinks;
        in.rand15_combo = 16384;
        in.rand15_single = 8192;
        in.force_combo_attempt = false;
        const auto out = a12::select_fam_session_skill(in);
        std::printf("SELECT\t%d\t%d\t%d\t%d\t0\t%d\t%d\t1\t%d\t%d\t%d\t%d\t%d\t%d\t%s\n",
                    level, hard, in.fam_intoxication, in.fam_alcohol_max,
                    in.rand15_combo, in.rand15_single, out.ok ? 1 : 0,
                    out.rule_id, out.partner_id, out.is_combo ? 1 : 0,
                    out.combo_cost, out.level_found ? 1 : 0,
                    out.error.empty() ? "-" : out.error.c_str());
      }
    }
  }

  // 4. Activation vectors.
  const std::vector<int> rules = {0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14,
                                  15, 16, 17, 18, 19, 20, 999, -1};
  const int intoxs[6] = {0, 1, 5, 14, 99, -7};
  for (int rule : rules) {
    for (int intox : intoxs) {
      const auto out = a12::apply_fam_session_rule_activation(rule, intox);
      std::printf("ACTIVATE\t%d\t%d\t0\t%d\t%d\t%d\t%s\n", rule, intox,
                  out.valid ? 1 : 0, out.fam_intoxication_after,
                  out.halved_fam_intoxication ? 1 : 0,
                  out.error.empty() ? "-" : out.error.c_str());
    }
  }
  for (int intox : intoxs) {
    const auto out = a12::apply_fam_session_rule_activation(
        6, intox, [](int before, int divisor) { return before * 2 + divisor - 1; });
    std::printf("ACTIVATE\t6\t%d\t1\t%d\t%d\t%d\t%s\n", intox,
                out.valid ? 1 : 0, out.fam_intoxication_after,
                out.halved_fam_intoxication ? 1 : 0,
                out.error.empty() ? "-" : out.error.c_str());
  }

  // 5. Coin multiplier vectors.
  for (int rule : rules) {
    std::printf("COIN\t%d\t%d\t%d\n", rule,
                a12::fam_session_rule_coin_multiplier(rule),
                a37::fam_session_rule_coin_multiplier(rule));
  }

  // 6. Gauge vectors.
  const int progresses[8] = {-1, 0, 1, 2, 3, 4, 5, 7};
  const int glasses[5] = {0, 1, 2, 3, 5};
  const int gauge_rules[5] = {0, 1, 2, 5, 17};
  for (int progress : progresses) {
    for (int g : glasses) {
      for (int rule : gauge_rules) {
        const auto out = a37::advance_fam_session_gauge(progress, g, rule);
        std::printf("GAUGE\t%d\t%d\t%d\t0\t%d\t%d\t%d\t%d\t%d\t%d\n",
                    progress, g, rule, out.progress_after, out.trigger_due ? 1 : 0,
                    out.forced_next_turn ? 1 : 0, out.step_multiplier,
                    out.gauge_field_after, out.overflow_after);
      }
    }
  }
  const int hook_progress[3] = {0, 2, 4};
  const int hook_glasses[2] = {1, 2};
  const int hook_rules[2] = {0, 1};
  for (int progress : hook_progress) {
    for (int g : hook_glasses) {
      for (int rule : hook_rules) {
        a37::FamGaugeHook hook = [](int, int, int, const a37::FamGaugeReference& ref) {
          a37::FamGaugeReference out;
          out.progress_after = ref.progress_after + 100;
          out.trigger_due = !ref.trigger_due;
          return out;
        };
        const auto out = a37::advance_fam_session_gauge(progress, g, rule, hook);
        std::printf("GAUGE\t%d\t%d\t%d\t1\t%d\t%d\t%d\t%d\t%d\t%d\n",
                    progress, g, rule, out.progress_after, out.trigger_due ? 1 : 0,
                    out.forced_next_turn ? 1 : 0, out.step_multiplier,
                    out.gauge_field_after, out.overflow_after);
      }
    }
  }

  // 7. Spend cost vectors.
  const int bases[9] = {-100, -1, 0, 1, 10, 49, 50, 1000, 2147483647};
  const int spend_rules[7] = {0, 1, 2, 5, 6, 17, 999};
  for (int base : bases) {
    for (int rule : spend_rules) {
      std::printf("SPEND\t%d\t%d\t%d\n", base, rule,
                  a37::fam_session_spend_cost(base, rule));
    }
  }

  // 8. Femme's Blessing vectors.
  const int femme_rules[5] = {0, 5, 16, 17, 99};
  const int abv_pairs[7][2] = {{0, 0}, {1, 1}, {2, 1}, {1, 2}, {-3, -3}, {5, 0}, {0, 5}};
  const int maxes[6] = {0, 5, 9, 10, 14, 100};
  for (int rule : femme_rules) {
    for (int pi = 0; pi < 7; ++pi) {
      for (int maxv : maxes) {
        for (int mode = 0; mode <= 2; ++mode) {
          bool called = false;
          bool ref_seen = false;
          a37::FemmeBlessingOutcome out;
          if (mode == 0) {
            out = a37::evaluate_fam_session_femme_blessing(
                rule, abv_pairs[pi][0], abv_pairs[pi][1], maxv);
          } else {
            const bool forced = mode == 1;
            out = a37::evaluate_fam_session_femme_blessing(
                rule, abv_pairs[pi][0], abv_pairs[pi][1], maxv,
                [&](int, int, bool reference) {
                  called = true;
                  ref_seen = reference;
                  return forced;
                });
          }
          std::printf("FEMME\t%d\t%d\t%d\t%d\t%d\t%d\t%d\t%d\t%d\n",
                      rule, abv_pairs[pi][0], abv_pairs[pi][1], maxv, mode,
                      out.triggered ? 1 : 0, out.player_alcohol_max_after,
                      ref_seen ? 1 : 0, called ? 1 : 0);
        }
      }
    }
  }

  // 9. max-down vectors.
  const int md_bases[7] = {-100, -1, 0, 5, 10, 14, 2147483647};
  const int md_cums[5] = {-5, 0, 1, 10, 2147483647};
  const int md_amounts[5] = {-5, 0, 1, 10, 2147483647};
  for (int base : md_bases) {
    for (int cum : md_cums) {
      for (int amount : md_amounts) {
        std::printf("MAXDOWN\t%d\t%d\t%d\t%d\n", base, cum, amount,
                    a37::fam_femme_max_down(base, cum, amount));
      }
    }
  }

  // 10. current alcohol max: 111 cooked rounds x {1.0,1.5} + edge inputs.
  int seq = 0;
  for (const fam::RecoveredGameLevel& level : fam::recovered_game_levels()) {
    for (std::size_t ri = 0; ri < level.rounds.size(); ++ri) {
      const int base = level.rounds[ri].fam_alcohol_max;
      const unsigned mult_bits[2] = {0x3f800000u, 0x3fc00000u};
      for (unsigned mb : mult_bits) {
        const int result = fam::fam_current_alcohol_max(base, from_bits(mb));
        std::printf("ALCOHOL_MAX\t%d\t1\t%d\t%u\t%d\n", seq, base, mb, result);
        ++seq;
      }
    }
  }
  const unsigned edge_mults[8] = {0x3f800000u, 0xbf800000u, 0x7fc00000u,
                                  0x00000000u, 0x40000000u, 0x7f800000u,
                                  0x3f000000u, 0xff800000u};
  for (unsigned mb : edge_mults) {
    const int result = fam::fam_current_alcohol_max(std::nullopt, from_bits(mb));
    std::printf("ALCOHOL_MAX\t%d\t0\t0\t%u\t%d\n", seq, mb, result);
    ++seq;
  }
  const int edge_bases[11] = {0, 1, 2, 3, 5, 6, 7, 13, 14, 15, 99};
  for (int base : edge_bases) {
    for (unsigned mb : edge_mults) {
      const int result = fam::fam_current_alcohol_max(base, from_bits(mb));
      std::printf("ALCOHOL_MAX\t%d\t1\t%d\t%u\t%d\n", seq, base, mb, result);
      ++seq;
    }
  }

  // 11. GetFamRuleChangeCost 0x144df1400 vectors.
  const int rc_cached[4] = {-1, 0, 5, -5};
  const int rc_lookup[2] = {-10, 250};
  const int rc_counts[4] = {-2, 0, 1, 3};
  const int rc_bases[3] = {-5, 0, 100};
  const unsigned rc_scales[4] = {0x3f800000u, 0x3f666666u, 0xbf800000u, 0x7fc00000u};
  const unsigned rc_mults[4] = {0x3f800000u, 0x40000000u, 0x40400000u, 0x7fc00000u};
  for (int has_combo = 0; has_combo <= 1; ++has_combo) {
    for (int level_combos = 0; level_combos <= 1; ++level_combos) {
      for (int cached : rc_cached) {
        for (int lookup : rc_lookup) {
          for (int count : rc_counts) {
            for (int bcost : rc_bases) {
              for (unsigned sb : rc_scales) {
                for (unsigned mb : rc_mults) {
                  fam::FamRuleChangeCostInput in;
                  in.has_combo_or_partner = has_combo != 0;
                  in.combo_cost_cached = cached;
                  in.level_has_combos = level_combos != 0;
                  in.combo_cost_lookup = lookup;
                  in.change_count = count;
                  in.base_change_cost = bcost;
                  in.price_scale = static_cast<double>(from_bits(sb));
                  in.fam_rule_change_mult = static_cast<double>(from_bits(mb));
                  const int result = fam::fam_rule_change_cost(in);
                  std::printf("RULECHANGE\t%d\t%d\t%d\t%d\t%d\t%d\t%u\t%u\t%d\n",
                              has_combo, cached, level_combos, lookup, count,
                              bcost, sb, mb, result);
                }
              }
            }
          }
        }
      }
    }
  }

  // 12. GetRerollCost 0x144df0c30 vectors.
  const int rr_bases[7] = {-10, 0, 10, 20, 30, 40, 50};
  const int rr_counts[6] = {-1, 0, 1, 2, 3, 5};
  const int rr_epochs[3][2] = {{0, 0}, {1, 1}, {0, 1}};
  const int rr_cached[5] = {-2, 0, 1, 2, 5};
  for (int bcost : rr_bases) {
    for (int count : rr_counts) {
      for (int ei = 0; ei < 3; ++ei) {
        for (int cached : rr_cached) {
          for (int freec = -1; freec <= 3; freec += 2) {
            fam::FamRerollCostInput in;
            in.base_cost = bcost;
            in.change_count = count;
            in.cache_epoch = rr_epochs[ei][0];
            in.current_epoch = rr_epochs[ei][1];
            in.cached_max = cached;
            in.free_count = freec;
            in.price_scale = 1.0;
            in.reroll_mult = 1.0;
            const fam::FamRerollCostResult out = fam::fam_reroll_cost(in);
            std::printf("REROLL\t%d\t%d\t%d\t%d\t%d\t%d\t0x3f800000\t0x3f800000\t%d\t%d\t%d\n",
                        bcost, count, rr_epochs[ei][0], rr_epochs[ei][1], cached,
                        freec, out.cost, out.cached_epoch, out.cached_max);
          }
        }
      }
    }
  }
  const unsigned rr_scales[4] = {0x3f800000u, 0x3fc00000u, 0xbf800000u, 0x7fc00000u};
  const unsigned rr_mults[4] = {0x3f800000u, 0x40000000u, 0x40400000u, 0x7fc00000u};
  const int rr_var_bases[4] = {0, 10, 20, 50};
  const int rr_var_counts[4] = {0, 1, 2, 5};
  const int rr_var_cached[3] = {0, 2, 5};
  for (int bcost : rr_var_bases) {
    for (int count : rr_var_counts) {
      for (int cached : rr_var_cached) {
        for (int freec : {0, 2}) {
          for (unsigned sb : rr_scales) {
            for (unsigned mb : rr_mults) {
              fam::FamRerollCostInput in;
              in.base_cost = bcost;
              in.change_count = count;
              in.cache_epoch = 1;
              in.current_epoch = 1;
              in.cached_max = cached;
              in.free_count = freec;
              in.price_scale = static_cast<double>(from_bits(sb));
              in.reroll_mult = static_cast<double>(from_bits(mb));
              const fam::FamRerollCostResult out = fam::fam_reroll_cost(in);
              std::printf("REROLL\t%d\t%d\t1\t1\t%d\t%d\t%u\t%u\t%d\t%d\t%d\n",
                          bcost, count, cached, freec, sb, mb, out.cost,
                          out.cached_epoch, out.cached_max);
            }
          }
        }
      }
    }
  }
  return 0;
}
'''


def find_object(build_dir: Path, filename: str) -> Path | None:
    for ext in (".obj", ".o"):
        matches = list(build_dir.rglob(filename + ext))
        if matches:
            return matches[0]
    return None


def compile_harness(repo: Path, build_dir: Path, work: Path, gxx: str) -> Path:
    objs = []
    for name in ("fam_skill_runtime.cpp", "p16_agent12_fam_session.cpp",
                 "p16_agent37_fam_session.cpp"):
        obj = find_object(build_dir, name)
        if obj is None:
            raise RuntimeError(f"object for {name} not found under {build_dir}")
        objs.append(str(obj))
    src = work / "p87_agent41_harness.cpp"
    src.write_text(HARNESS_CPP, encoding="utf-8")
    exe = work / "p87_agent41_harness.exe"
    cmd = [gxx, "-std=c++17", "-O2", "-I", str(repo / "src"), str(src), *objs,
           "-o", str(exe)]
    proc = subprocess.run(cmd, capture_output=True, text=True, timeout=300)
    if proc.returncode != 0:
        raise RuntimeError(f"harness compile failed rc={proc.returncode}: {proc.stderr[:2000]}")
    return exe


def parse_tsv(line: str) -> list[str]:
    return line.rstrip("\n").split("\t")


def check_native(v: Verifier, repo: Path, build_dir: Path, gxx: str,
                 ctx: dict) -> str:
    dossier = ctx["dossier"]
    expected_levels = ctx["expected"]
    items_cat, drinks_cat, effects = catalog_oracle(dossier)
    hard = dossier["data_evidence"]["main_game_rule"]["hard_modifiers"]
    ignore_ids = [asset_id(x["asset"]) for x in hard["FamSkillsIgnoringFamAlcoholCondition"]]
    combo_mult = [(asset_id(x["SkillItem"]["asset"]), float(x["Multiplier"]))
                  for x in hard["FamSkillComboWeightMultipliers"]]
    level_by_index = {l["level_index"]: l for l in expected_levels}
    # Verify the selection grid endpoints against raw parsed rounds.
    for l in expected_levels:
        li = l["level_index"] - 1
        v.equal("grid.first_max", l["rounds"][0]["alcohol_max"], FIRST_MAX[li], l["name"])
        v.equal("grid.last_max", l["rounds"][-1]["alcohol_max"], LAST_MAX[li], l["name"])

    work = Path(tempfile.mkdtemp(prefix="p87-agent41-"))
    try:
        exe = compile_harness(repo, build_dir, work, gxx)
        proc = subprocess.run([str(exe)], capture_output=True, text=True, timeout=120)
        if proc.returncode != 0:
            raise RuntimeError(f"harness exited rc={proc.returncode}: {proc.stderr[:1000]}")
        lines = [ln for ln in proc.stdout.splitlines() if ln.strip()]
    finally:
        shutil.rmtree(work, ignore_errors=True)

    transcript_hash = hashlib.sha256("\n".join(lines).encode("utf-8")).hexdigest()
    print(f"INFO native_harness lines={len(lines)} transcript_sha256={transcript_hash}")

    def expect_err(err: str) -> str:
        return err if err else "-"

    counts = {
        "COOKED": 0, "COOKED_ITEM": 0, "COOKED_COMBO": 0,
        "DECK": 0, "DECK_IGNORE": 0, "DECK_COMBO_MULT": 0,
        "DECK_ITEM": 0, "DECK_COMBO": 0,
        "SELECT": 0, "ACTIVATE": 0, "COIN": 0, "GAUGE": 0, "SPEND": 0,
        "FEMME": 0, "MAXDOWN": 0, "ALCOHOL_MAX": 0,
        "RULECHANGE": 0, "REROLL": 0,
    }
    reroll_d1_cases = 0
    reroll_d1_bad = 0
    select_seen = set()
    gauge_seen = set()
    activate_seen = set()
    femme_seen = set()
    maxdown_seen = set()
    alcohol_seen = set()

    # Expected cooked deck & deck join sets.
    cooked_expected = {}
    deck_expected = {}
    for l in expected_levels:
        li = l["level_index"]
        cooked_expected[li] = {
            "name": l["name"], "pair_pct": l["pair_pct"],
            "combo_bits": struct.unpack("<Q", struct.pack("<d", l["combo_chance"]))[0],
            "items": l["items"], "combos": l["combos"],
            "nj": len(l["items"]), "nc": len(l["combos"]),
        }
        for hard_in in (0, 1):
            # build_fam_session_deck takes the effective flag directly; only
            # select_fam_session_skill applies the final-level hard override.
            diff = oracle_deck(l, items_cat, bool(hard_in), combo_mult, ignore_ids)
            deck_expected[(li, hard_in)] = diff

    for line in lines:
        parts = parse_tsv(line)
        kind = parts[0]
        if kind not in counts:
            v.check("native.line.kind", False, line[:120])
            continue
        counts[kind] += 1
        if kind == "COOKED":
            li = int(parts[1]); exp = cooked_expected[li]
            v.vec("cooked.meta", (parts[2], int(parts[3]), int(parts[4], 16), int(parts[5]), int(parts[6])),
                  (exp["name"], exp["pair_pct"], exp["combo_bits"], exp["nj"], exp["nc"]), li)
        elif kind == "COOKED_ITEM":
            li = int(parts[1]); idx = int(parts[2]); exp = cooked_expected[li]["items"][idx]
            got = (int(parts[3]), int(parts[4]), int(parts[5]), int(parts[6]))
            want = (exp["item_id"], f32_bits(exp["weight"]), exp["weight_scaling"], exp["change_cost"])
            v.vec("cooked.item", got, want, f"{li}:{idx}")
        elif kind == "COOKED_COMBO":
            li = int(parts[1]); idx = int(parts[2]); exp = cooked_expected[li]["combos"][idx]
            got = (int(parts[3]), int(parts[4]), int(parts[5]), int(parts[6]), int(parts[7]), int(parts[8]))
            want = (1 if exp["random_pair"] else 0, exp["item_id"], exp["partner_id"],
                    f32_bits(exp["weight"]), exp["weight_scaling"], exp["change_cost"])
            v.vec("cooked.combo", got, want, f"{li}:{idx}")
        elif kind == "DECK":
            li, hard_in = int(parts[1]), int(parts[2])
            exp = deck_expected[(li, hard_in)]
            got = (int(parts[3]), int(parts[4]), parts[5], int(parts[6]), int(parts[7]), int(parts[8]),
                   int(parts[9]), int(parts[10]))
            want = (1, li, f"{struct.unpack('<Q', struct.pack('<d', exp['combo_chance']))[0]:016x}",
                    int(level_by_index[li]["pair_pct"]), len(exp["ignore_ids"]),
                    len(exp["combo_weight_mult"]), len(exp["items"]), len(exp["combos"]))
            # hex compare for double bits
            got = (got[0], got[1], f"{int(got[2], 16):016x}", *got[3:])
            v.vec("deck.meta", got, want, f"{li}:{hard_in}")
        elif kind == "DECK_IGNORE":
            li, hard_in, ident = int(parts[1]), int(parts[2]), int(parts[3])
            v.vec("deck.ignore", ident in deck_expected[(li, hard_in)]["ignore_ids"], True, f"{li}:{hard_in}")
        elif kind == "DECK_COMBO_MULT":
            li, hard_in, ident = int(parts[1]), int(parts[2]), int(parts[3])
            got_bits = int(parts[4])
            want_mult = deck_expected[(li, hard_in)]["combo_weight_mult"].get(ident)
            v.vec("deck.combo_mult", (ident, got_bits),
                  (ident, f32_bits(want_mult)) if want_mult is not None else (ident, None),
                  f"{li}:{hard_in}")
        elif kind == "DECK_ITEM":
            li, hard_in, idx = int(parts[1]), int(parts[2]), int(parts[3])
            exp_item = deck_expected[(li, hard_in)]["items"][idx]
            req = [int(x) for x in parts[12].split(",")] if len(parts) > 12 and parts[12] else []
            got = (int(parts[4]), int(parts[5]), int(parts[6]), int(parts[7]), int(parts[8]),
                   int(parts[9]), int(parts[10]), int(parts[11]), req)
            want = (exp_item["id"], int(exp_item["enabled"]), exp_item["cutin_category"],
                    exp_item["required_fam_alcohol_percent"],
                    exp_item["required_unlocked_special_drink_count"],
                    f32_bits(exp_item["weight"]), exp_item["weight_scaling"],
                    exp_item["change_cost"], exp_item["required_unlocked_drink_ids"])
            v.vec("deck.item", got, want, f"{li}:{hard_in}:{idx}")
        elif kind == "DECK_COMBO":
            li, hard_in, idx = int(parts[1]), int(parts[2]), int(parts[3])
            exp_combo = deck_expected[(li, hard_in)]["combos"][idx]
            # Python oracle stores item/partner dicts; recover expected indices.
            items = deck_expected[(li, hard_in)]["items"]
            def combo_idx(obj):
                if obj is None:
                    return -1
                try:
                    return items.index(obj)
                except ValueError:
                    return -1
            want = (
                1 if exp_combo["b_random_pair"] else 0,
                -1 if exp_combo["b_random_pair"] else combo_idx(exp_combo["item"]),
                -1 if exp_combo["b_random_pair"] else combo_idx(exp_combo["partner"]),
                f32_bits(exp_combo["weight"]), exp_combo["weight_scaling"],
                exp_combo["change_cost"],
            )
            got = (int(parts[4]), int(parts[5]), int(parts[6]), int(parts[7]), int(parts[8]), int(parts[9]))
            v.vec("deck.combo", got, want, f"{li}:{hard_in}:{idx}")
        elif kind == "SELECT":
            (level, hard_in, alcohol, alcohol_max, force, rc, rs, unlock_set) = [int(x) for x in parts[1:9]]
            got = {
                "ok": int(parts[9]), "rule": int(parts[10]), "partner": int(parts[11]),
                "is_combo": int(parts[12]), "combo_cost": int(parts[13]),
                "level_found": int(parts[14]),
                "error": "" if (len(parts) < 16 or parts[15] == "-") else parts[15],
            }
            key = (level, hard_in, alcohol, alcohol_max, force, rc, rs, unlock_set)
            select_seen.add(key)
            want = oracle_selection(level_by_index[level], hard_in != 0, alcohol, alcohol_max,
                                    force != 0, rc, rs, unlock_set, items_cat, drinks_cat,
                                    combo_mult, ignore_ids)
            want["level_found"] = 1
            v.vec("select", got, want, str(key))
        elif kind == "ACTIVATE":
            rule, intox, hook_mode = int(parts[1]), int(parts[2]), int(parts[3])
            got = (int(parts[4]), int(parts[5]), int(parts[6]),
                   "" if (len(parts) < 8 or parts[7] == "-") else parts[7])
            key = (rule, intox, hook_mode)
            activate_seen.add(key)
            cat = items_cat.get(rule)
            if cat is None:
                want = (0, intox, 0, "unknown_rule")
            elif not cat["enabled"]:
                want = (0, intox, 0, "disabled_rule")
            elif rule == 6:
                after = intox * 2 + 1 if hook_mode else trunc_div(intox, 2)
                want = (1, after, 1, "")
            else:
                want = (1, intox, 0, "")
            v.vec("activate", got, want, str(key))
        elif kind == "COIN":
            rule = int(parts[1])
            want = coin_multiplier_oracle(rule, effects)
            v.vec("coin", (int(parts[2]), int(parts[3])), (want, want), rule)
        elif kind == "GAUGE":
            before, g, rule, hook_mode = [int(x) for x in parts[1:5]]
            got = tuple(int(x) for x in parts[5:11])
            key = (before, g, rule, hook_mode)
            gauge_seen.add(key)
            cb = max(before, 0)
            glasses = max(g, 0)
            # p87 owner 0e191f1c: rule 0001/0002 ship MultiplyGlassAlcohol
            # EventMagnitude 2.0/3.0; native 0x144dd4630 installs the gauge
            # multiplier (+0x638) and 0x144df2fa0 scales the non-null drinks count.
            if items_cat.get(rule, {}).get("enabled") and rule in (1, 2):
                mult = 2 if rule == 1 else 3
            else:
                mult = 1
            gs = model.GaugeState(gauge=min(cb, 3), overflow=cb - min(cb, 3), max_field=3)
            gs.add(glasses * mult)
            trigger = gs.is_full()
            progress_after = gs.overflow if trigger else gs.gauge
            if hook_mode:
                progress_after = progress_after + 100
                trigger = not trigger
            forced = bool(rule == 2 and items_cat.get(2, {}).get("enabled"))
            want = (progress_after, 1 if trigger else 0, 1 if forced else 0, mult, gs.gauge, gs.overflow)
            v.vec("gauge", got, want, str(key))
        elif kind == "SPEND":
            base, rule = int(parts[1]), int(parts[2])
            mult = coin_multiplier_oracle(rule, effects)
            want = model.cost_scaler(max(base, 0), 1.0, float(mult))
            v.vec("spend", int(parts[3]), want, f"{base}:{rule}")
        elif kind == "RULECHANGE":
            (has_combo, cached, level_combos, lookup, count, bcost,
             sb, mb) = [int(x) for x in parts[1:9]]
            result = int(parts[9])
            want = model.fam_rule_change_cost(
                has_combo_or_partner=has_combo != 0,
                combo_cost_cached=cached,
                level_has_combos=level_combos != 0,
                combo_cost_lookup=lookup,
                change_count=count,
                base_change_cost=bcost,
                price_scale=f32_from_bits(sb),
                fam_rule_change_mult=f32_from_bits(mb),
            )
            v.vec("rule_change", result, want,
                  f"{has_combo}:{cached}:{level_combos}:{lookup}:{count}:{bcost}:{sb:08x}:{mb:08x}")
        elif kind == "REROLL":
            (bcost, count, ce, ne, cached, freec, sb, mb,
             cost, out_epoch, out_max) = [int(x, 0) for x in parts[1:12]]
            got = (cost, out_epoch, out_max)
            want = model.reroll_cost(
                base_cost=bcost,
                change_count=count,
                cache_epoch=ce,
                current_epoch=ne,
                cached_max=cached,
                free_count=freec,
                price_scale=f32_from_bits(sb),
                reroll_mult=f32_from_bits(mb),
            )
            v.vec("reroll", got, want,
                  f"{bcost}:{count}:{ce}:{ne}:{cached}:{freec}:{sb:08x}:{mb:08x}")
            # Independent D1 oracle from native 0x144df0c30 disassembly
            # (0x144df0c67 jne store / 0x144df0c77 jge skip): same-epoch
            # count>=cached_max keeps +0x670 (cached_max) unchanged; every
            # other path stores count (clamped >=0) and returns current_epoch.
            clamped_count = max(count, 0)
            d1_no_store = ce == ne and clamped_count >= cached
            native_max = cached if d1_no_store else clamped_count
            if d1_no_store:
                reroll_d1_cases += 1
            if out_epoch != ne or out_max != native_max:
                reroll_d1_bad += 1
        elif kind == "FEMME":
            rule, p, f, maxv, mode = [int(x) for x in parts[1:6]]
            got = tuple(int(x) for x in parts[6:10])
            femme_seen.add((rule, p, f, maxv, mode))
            is_rule17 = rule == 17 and bool(items_cat.get(17, {}).get("enabled"))
            if not is_rule17:
                want = (0, maxv, 0, 0)
            else:
                ref = p <= f
                invoked = 1 if mode != 0 else 0
                if mode == 0:
                    triggered = ref
                elif mode == 1:
                    triggered = True
                else:
                    triggered = False
                after = max_down_oracle(maxv, 0, 10) if triggered else maxv
                ref_seen = 1 if (mode != 0 and ref) else 0
                want = (1 if triggered else 0, after, ref_seen, invoked)
            v.vec("femme", got, want, f"{rule}:{p}:{f}:{maxv}:{mode}")
        elif kind == "MAXDOWN":
            base, cum, amount, result = [int(x) for x in parts[1:5]]
            maxdown_seen.add((base, cum, amount))
            v.vec("maxdown", result, max_down_oracle(base, cum, amount), f"{base}:{cum}:{amount}")
        elif kind == "ALCOHOL_MAX":
            seq, has_input, base, mult_bits, result = [int(x) for x in parts[1:6]]
            alcohol_seen.add(seq)
            want = model.current_alcohol_max(
                base if has_input else None, f32_from_bits(mult_bits))
            v.vec("alcohol_max", result, want, f"{seq}:{base}:0x{mult_bits:08x}")

    # Coverage assertions: vector sets must equal the intended grids.
    v.equal("native.counts.cooked", (counts["COOKED"], counts["COOKED_ITEM"], counts["COOKED_COMBO"]),
            (5, 51, 30))
    v.equal("native.counts.deck", (counts["DECK"], counts["DECK_ITEM"], counts["DECK_COMBO"]),
            (10, 2 * 51, 2 * 30))
    grid = selection_grid()
    v.equal("native.select.coverage", select_seen == set(grid), True,
            f"got={len(select_seen)} want={len(grid)}")
    v.vec("select.count", counts["SELECT"], len(grid))
    exp_activate = {(r, i, 0) for r in [0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15, 16, 17, 18, 19, 20, 999, -1]
                    for i in [0, 1, 5, 14, 99, -7]} | {(6, i, 1) for i in [0, 1, 5, 14, 99, -7]}
    v.equal("native.activate.coverage", activate_seen == exp_activate, True,
            f"got={len(activate_seen)} want={len(exp_activate)}")
    v.equal("native.coin.count", counts["COIN"], 23)
    exp_gauge = {(p, g, r, 0) for p in [-1, 0, 1, 2, 3, 4, 5, 7] for g in [0, 1, 2, 3, 5]
                 for r in [0, 1, 2, 5, 17]} | {(p, g, r, 1) for p in [0, 2, 4] for g in [1, 2]
                                                for r in [0, 1]}
    v.equal("native.gauge.coverage", gauge_seen == exp_gauge, True,
            f"got={len(gauge_seen)} want={len(exp_gauge)}")
    v.equal("native.spend.count", counts["SPEND"], 9 * 7)
    exp_femme = {(r, p, f, m, mode) for r in [0, 5, 16, 17, 99]
                 for p, f in [(0, 0), (1, 1), (2, 1), (1, 2), (-3, -3), (5, 0), (0, 5)]
                 for m in [0, 5, 9, 10, 14, 100] for mode in (0, 1, 2)}
    v.equal("native.femme.coverage", femme_seen == exp_femme, True,
            f"got={len(femme_seen)} want={len(exp_femme)}")
    v.equal("native.maxdown.count", counts["MAXDOWN"], 7 * 5 * 5)
    exp_alcohol = 111 * 2 + 8 + 11 * 8
    v.equal("native.alcohol_max.coverage", counts["ALCOHOL_MAX"], exp_alcohol,
            f"got={counts['ALCOHOL_MAX']} want={exp_alcohol}")
    v.check("native.alcohol_max.round_vectors_present",
            len([s for s in alcohol_seen if s < 222]) == 222,
            f"round_vectors={len([s for s in alcohol_seen if s < 222])}")
    v.equal("native.rule_change.count", counts["RULECHANGE"],
            2 * 2 * 4 * 2 * 4 * 3 * 4 * 4)
    v.equal("native.reroll.count", counts["REROLL"],
            7 * 6 * 3 * 5 * 3 + 4 * 4 * 3 * 2 * 4 * 4)
    v.check("reroll.d1_nostore", reroll_d1_bad == 0 and reroll_d1_cases > 0,
            f"d1_cases={reroll_d1_cases} bad={reroll_d1_bad}")
    return transcript_hash


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--repo", type=Path, default=REPO_ROOT)
    parser.add_argument("--build-dir", type=Path, default=None,
                        help="CMake build directory with built adapter objects")
    parser.add_argument("--no-native", action="store_true",
                        help="skip compiling/running the C++ adapter harness")
    parser.add_argument("--gxx", default="g++", help="C++17 compiler for the harness")
    args = parser.parse_args(argv)
    repo = args.repo.resolve()
    v = Verifier()
    try:
        hashes, ctx = check_static(v, repo)
    except Exception as exc:  # noqa: BLE001
        print(f"error: static verification failed to run: {exc}", file=sys.stderr)
        return 2
    if not args.no_native:
        if args.build_dir is None:
            print("FAIL native.build_dir_missing: pass --build-dir or --no-native")
            v.check("native.build_dir", False, "no --build-dir supplied")
        else:
            try:
                transcript = check_native(v, repo, args.build_dir.resolve(), args.gxx, ctx)
                print(f"INFO native.transcript_sha256={transcript}")
            except Exception as exc:  # noqa: BLE001
                v.check("native.harness", False, str(exc))
    for key in ("raw_sha", "dossier_sha", "levels_sha", "deck_inc_sha", "catalog_inc_sha"):
        print(f"INFO {key}={hashes[key]}")
    return v.finish()


if __name__ == "__main__":
    raise SystemExit(main())
