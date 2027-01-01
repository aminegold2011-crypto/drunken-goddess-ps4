#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Deterministic checks for the p15 typed-rank-map source fix in
tools/gameplay/gen_bar_rules_data.py and the committed
src/gameplay/bar_rules_data.inc.

Run from anywhere:
  python tests/gameplay/test_bar_rules_data_typed.py -v
  python -m unittest discover -s tests/gameplay -p "test_bar_rules_data_typed.py" -v

Offline and standard-library only. The committed .inc must be generated from
the typed DA_SkillItemV2 rank maps (analysis/gameplay/bar_rules_blueprints.json)
for the 9 skills present in da_rank_maps, with raw b09 payloads used only for
skills outside da_rank_maps and for GiveDeltaAlcohol (no typed property
override; p04 U05 schema prop 1 value 1).
"""
from __future__ import annotations

import copy
import hashlib
import importlib.util
import json
import re
import sys
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO_ROOT = HERE.parents[1]
GEN_PATH = REPO_ROOT / "tools" / "gameplay" / "gen_bar_rules_data.py"
INC_PATH = REPO_ROOT / "src" / "gameplay" / "bar_rules_data.inc"
BLUEPRINTS_PATH = REPO_ROOT / "analysis" / "gameplay" / "bar_rules_blueprints.json"
SKILL_DATA_PATH = REPO_ROOT / "analysis" / "gameplay" / "extracted" / "data" / "skill_items.json"

TYPED_CLASSES = {
    "BP_SkillEffect_SelectGlass_CheckGlassAlcohol_C": "CheckGlassAlcohol",
    "BP_SkillEffect_SelectGlassTwice_C": "SelectGlassTwice",
    "BP_SkillEffect_ReduceAlcoholResultRandom_C": "ReduceAlcoholResultRandom",
    "BP_SkillEffect_AddAlcoholToPlayer_C": "AddAlcoholToPlayer",
    "BP_SkillEffect_AddAlcoholMax_C": "AddAlcoholMax",
    "BP_SkillEffect_SelectGlass_MultiplyAlcohol_C": "MultiplyAlcohol",
    "BP_SkillEffect_SelectGlassTwice_Fam_C": "SelectGlassTwiceFam",
    "BP_SkillEffect_RemoveGlass_C": "RemoveGlass",
    "BP_SkillEffect_AddDrawCard_C": "AddDrawCard",
    "BP_SkillEffect_AddDrawCardByAlcoh_C": "AddDrawCardByAlcohol",
    "BP_SkillEffect_SelectGlass_ChangeDrink_CoinFlip_C": "ChangeDrinkCoinFlip",
    "BP_SkillEffect_GiveDeltaAlcohol_C": "GiveDeltaAlcohol",
    "BP_SkillEffect_ClearCards_C": "ClearCards",
    "BP_SkillEffect_ChangeOtherCardRandom_C": "ChangeOtherCardRandom",
    "BP_SkillEffect_OffsetAlcoholResult_C": "OffsetAlcoholResult",
}


def load_generator():
    spec = importlib.util.spec_from_file_location("gen_bar_rules_data_typed", GEN_PATH)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


def parse_inc_skills(text: str) -> dict:
    start = text.index("// ---- Skill items")
    end = text.index("// ---- Fam rules")
    section = text[start:end]
    skills = {}
    for block in re.split(r"(?=    SkillItemDef s;)", section)[1:]:
        sid = int(re.search(r"s\.skill_id = (\d+);", block).group(1))
        kind = re.search(r"s\.kind = SkillKind::(\w+);", block).group(1)
        ranks = []
        for rblock in re.split(r"(?=      SkillRankDef r;)", block)[1:]:
            rank = int(re.search(r"r\.rank = (\d+);", rblock).group(1))
            effects = []
            for eblock in re.split(r"(?=        SkillEffectRef e;)", rblock)[1:]:
                effects.append(
                    {
                        "effect": re.search(
                            r"e\.effect = EffectClass::(\w+);", eblock
                        ).group(1),
                        "class_name": re.search(
                            r'e\.class_name = "([^"]+)";', eblock
                        ).group(1),
                        "param": int(re.search(r"e\.param = (-?\d+);", eblock).group(1)),
                        "param2": int(re.search(r"e\.param2 = (-?\d+);", eblock).group(1)),
                        "has_param": re.search(
                            r"e\.has_param = (true|false);", eblock
                        ).group(1)
                        == "true",
                    }
                )
            ranks.append({"rank": rank, "effects": effects})
        if kind != "Legacy":
            skills[sid] = {"kind": kind, "ranks": sorted(ranks, key=lambda r: r["rank"])}
    return skills


def expected_typed_param(effect_name: str, props: dict, rank: int, blueprints: dict):
    """Independent statement of the typed rank-map semantics (p04 U15/U22)."""
    if effect_name == "CheckGlassAlcohol":
        return int(props.get("RandomAdditionlalChance", 0)), 0
    if effect_name == "SelectGlassTwice":
        return 0, 0
    if effect_name == "ReduceAlcoholResultRandom":
        return int(props["RandomPercent"]), 0
    if effect_name in ("AddAlcoholToPlayer", "AddAlcoholMax"):
        return int(props["Value"]), 0
    if effect_name == "MultiplyAlcohol":
        cdo = blueprints["blueprints"]["BP_SkillEffect_SelectGlass_MultiplyAlcohol"][
            "cdo_properties"
        ]["Multiply"]
        return int(props.get("Multiply", cdo)), 0
    if effect_name == "SelectGlassTwiceFam":
        return int(props["RandomPercent"]), 0
    if effect_name == "RemoveGlass":
        return 0, 0
    if effect_name == "AddDrawCard":
        extra = props["Additional Skill Item Data Assets"]
        assert extra["count"] == len(extra["items"])
        return int(props["RandomPercent"]), int(extra["count"])
    if effect_name == "AddDrawCardByAlcohol":
        ref = props["Additional Skill Item Data Asset"]
        asset_id = int(ref.split(".", 1)[0].rsplit("_", 1)[-1])
        tier = asset_id - 100
        assert 1 <= tier <= 4
        return -tier, 0
    if effect_name == "ChangeDrinkCoinFlip":
        cdo = blueprints["blueprints"][
            "BP_SkillEffect_SelectGlass_ChangeDrink_CoinFlip"
        ]["cdo_properties"]["RotateSpeedPercent"]
        return int(props.get("RotateSpeedPercent", cdo)), 0
    if effect_name == "ClearCards":
        repl = props.get("ReplacementSkillItems") or {}
        count = int(repl.get("count", 0))
        assert count == len(repl.get("items") or [])
        return count, 0
    raise AssertionError(f"no expectation for {effect_name}")


class BarRulesDataTypedTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.gen = load_generator()
        cls.inc_bytes = INC_PATH.read_bytes()
        cls.inc_text = cls.inc_bytes.decode("utf-8")
        cls.skills = parse_inc_skills(cls.inc_text)
        cls.blueprints = json.loads(BLUEPRINTS_PATH.read_text(encoding="utf-8"))
        cls.da_maps = cls.blueprints["da_rank_maps"]

    def test_build_matches_committed_inc_and_source_hashes(self):
        built = self.gen.build().encode("utf-8")
        self.assertEqual(self.gen.build().encode("utf-8"), self.inc_bytes)
        self.assertEqual(
            hashlib.sha256(self.inc_bytes).hexdigest(),
            hashlib.sha256(built).hexdigest(),
        )
        header_sources = re.findall(r"//   ([0-9a-f]{64})  (\S+)", self.inc_text)
        self.assertEqual(len(header_sources), 10)
        self.assertIn(
            "analysis/gameplay/bar_rules_blueprints.json",
            [rel for _, rel in header_sources],
        )
        for digest, rel in header_sources:
            path = REPO_ROOT / rel
            self.assertTrue(path.is_file(), rel)
            self.assertEqual(
                hashlib.sha256(path.read_bytes()).hexdigest(),
                digest,
                f"source hash drift for {rel}",
            )

    def test_typed_maps_cover_nine_skills(self):
        expected_assets = [f"DA_SkillItemV2_{i:04d}" for i in range(1, 10)]
        self.assertEqual(sorted(self.da_maps), expected_assets)
        for asset_name in expected_assets:
            sid = int(asset_name.rsplit("_", 1)[-1])
            self.assertIn(sid, self.skills, asset_name)
            self.assertEqual(self.skills[sid]["kind"], "Active")
            self.assertEqual(len(self.skills[sid]["ranks"]), 4, asset_name)

    def test_all_typed_rank_effects_match_committed_inc(self):
        checked = 0
        for asset_name, entry in sorted(self.da_maps.items()):
            sid = int(asset_name.rsplit("_", 1)[-1])
            inc_ranks = {r["rank"]: r for r in self.skills[sid]["ranks"]}
            self.assertEqual(len(entry["ranks"]), 4, asset_name)
            for typed_rank in sorted(entry["ranks"], key=lambda r: r["rank"]):
                rank = int(typed_rank["rank"])
                inc_effects = inc_ranks[rank]["effects"]
                typed_classes = [TYPED_CLASSES[e["class"]] for e in typed_rank["effects"]]
                self.assertEqual(
                    sorted(typed_classes),
                    sorted(e["effect"] for e in inc_effects),
                    f"{asset_name} rank {rank} class set",
                )
                # Per-rank instance order must be preserved in the generated table
                # so runtime dataset bridging keys stay aligned.
                self.assertEqual(
                    typed_classes,
                    [e["effect"] for e in inc_effects],
                    f"{asset_name} rank {rank} effect order",
                )
                for typed_eff, inc_eff in zip(typed_rank["effects"], inc_effects):
                    effect_name = TYPED_CLASSES[typed_eff["class"]]
                    props = typed_eff.get("properties") or {}
                    if effect_name == "GiveDeltaAlcohol":
                        # Typed instances carry no override; p04 U05 records the
                        # serialized schema prop 1 value 1 for all exports.
                        self.assertEqual((inc_eff["param"], inc_eff["param2"]), (1, 0))
                    else:
                        self.assertEqual(
                            (inc_eff["param"], inc_eff["param2"]),
                            expected_typed_param(effect_name, props, rank, self.blueprints),
                            f"{asset_name} rank {rank} {typed_eff['instance']}",
                        )
                    self.assertTrue(inc_eff["has_param"])
                    checked += 1
        self.assertEqual(checked, 50)

    def test_regression_values_for_previous_semantic_drifts(self):
        # 0004 Demon's Blessing: rank0 omits Multiply -> BP CDO default 2.
        s4 = self.skills[4]
        self.assertEqual(
            [r["effects"][0]["param"] for r in s4["ranks"]], [2, 3, 4, 5]
        )
        # 0008 Heaven or Hell: rank0 omits RotateSpeedPercent -> CDO default 100.
        s8 = self.skills[8]
        self.assertEqual(
            [r["effects"][0]["param"] for r in s8["ranks"]], [100, 50, 25, 10]
        )
        # 0009 Pukey Kiss: typed ClearCards ReplacementSkillItems counts 0/1/2/3.
        s9 = self.skills[9]
        clear = [
            next(e for e in r["effects"] if e["effect"] == "ClearCards")
            for r in s9["ranks"]
        ]
        self.assertEqual([e["param"] for e in clear], [0, 1, 2, 3])
        self.assertEqual([e["param2"] for e in clear], [0, 0, 0, 0])
        # GiveDeltaAlcohol presence preserved on every rank.
        for r in s9["ranks"]:
            self.assertTrue(any(e["effect"] == "GiveDeltaAlcohol" for e in r["effects"]))
        # 0007 Doping: typed per-rank asset refs 0101..0104 -> -tier -1..-4;
        # runtime rank_parameters() yields liver_card_id 100 + (-param) = 101..104.
        s7 = self.skills[7]
        doping = [r["effects"][0] for r in s7["ranks"]]
        self.assertEqual([e["param"] for e in doping], [-1, -2, -3, -4])
        self.assertEqual([100 - e["param"] for e in doping], [101, 102, 103, 104])
        # 0006 Breakthrough: typed AddDrawCard chance/count pairs.
        s6 = self.skills[6]
        add = []
        for r in s6["ranks"]:
            e = next((x for x in r["effects"] if x["effect"] == "AddDrawCard"), None)
            add.append((e["param"], e["param2"]) if e else None)
        self.assertEqual(add, [None, (50, 1), (100, 1), (100, 2)])

    def test_untyped_skills_keep_b3_raw_source_and_values(self):
        # 0010 Resetting Shot has no typed da_rank_maps entry: raw payload kept.
        s10 = self.skills[10]
        for r in s10["ranks"]:
            self.assertTrue(
                any(e["effect"] == "ChangeOtherCardRandom" for e in r["effects"])
            )
        bonus = []
        for r in s10["ranks"]:
            e = next((x for x in r["effects"] if x["effect"] == "AddDrawCard"), None)
            bonus.append((e["param"], e["param2"]) if e else None)
        self.assertEqual(bonus, [None, (25, 1), (50, 1), (100, 1)])
        # Buff card 0101 (Demon's Liver Lv.1) keeps raw OffsetAlcoholResult -1.
        self.assertEqual(
            self.skills[101]["ranks"][0]["effects"][0]["effect"],
            "OffsetAlcoholResult",
        )
        self.assertEqual(self.skills[101]["ranks"][0]["effects"][0]["param"], -1)

    def test_generator_fails_closed_on_typed_integrity_errors(self):
        with self.assertRaises(SystemExit):
            self.gen.typed_effect_param(
                "MultiplyAlcohol",
                "BP_SkillEffect_SelectGlass_MultiplyAlcohol_C",
                {},
                {"blueprints": {}, "da_rank_maps": {}},
                "DA_SkillItemV2_0004",
                0,
                "inst",
            )
        with self.assertRaises(SystemExit):
            self.gen.typed_effect_param(
                "AddDrawCardByAlcohol",
                "BP_SkillEffect_AddDrawCardByAlcoh_C",
                {"Additional Skill Item Data Asset": "DA_SkillItemV2_0205.DA_SkillItemV2_0205"},
                self.blueprints,
                "DA_SkillItemV2_0007",
                0,
                "inst",
            )
        with self.assertRaises(SystemExit):
            self.gen.typed_effect_param(
                "ClearCards",
                "BP_SkillEffect_ClearCards_C",
                {
                    "ReplacementSkillItems": {
                        "count": 2,
                        "items": ["DA_SkillItemV2_0001.DA_SkillItemV2_0001"],
                    }
                },
                self.blueprints,
                "DA_SkillItemV2_0009",
                1,
                "inst",
            )
        with self.assertRaises(SystemExit):
            self.gen.typed_effect_param(
                "ClearCards",
                "BP_SkillEffect_ClearCards_C",
                {
                    "ReplacementSkillItems": {
                        "count": 1,
                        "items": ["DA_SkillItemV2_0201.DA_SkillItemV2_0201"],
                    }
                },
                self.blueprints,
                "DA_SkillItemV2_0009",
                1,
                "inst",
            )
        # Missing typed effect instance in the rank map vs extracted RankDataMap.
        skill_item = {
            "name": "DA_SkillItemV2_9999",
            "properties": {
                "SkillDataMap": [
                    {
                        "Key": "EBCS_SkillType::ActiveSkill",
                        "Value": {
                            "RankDataMap": [
                                {
                                    "Key": "0",
                                    "Value": {
                                        "SkillEffects": [{"$ref": "#/objects/1"}],
                                        "SkillDescriptionMain": {"key": "K"},
                                    },
                                }
                            ]
                        },
                    }
                ]
            },
            "objects": {
                "1": {
                    "name": "E_1",
                    "className": "BP_SkillEffect_SelectGlass_MultiplyAlcohol_C",
                }
            },
        }
        bad_blueprints = copy.deepcopy(self.blueprints)
        bad_blueprints["da_rank_maps"] = {
            "DA_SkillItemV2_9999": {"ranks": [{"rank": 0, "effects": []}]}
        }
        with self.assertRaises(SystemExit):
            self.gen.extract_skill_effects(skill_item, None, bad_blueprints)


if __name__ == "__main__":
    unittest.main(verbosity=2)
