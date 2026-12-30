#!/usr/bin/env python3
"""Tests for the p16 agent-39 level-data / interact-enum static probe.

Run directly (stdlib only):
  python tests/rev/test_p16_agent39_level_data_probe.py
or:
  python -m unittest discover -s tests/rev -p 'test_p16_agent39*.py' -v

The committed evidence JSON is always validated. When the original shipping
executable is present locally, the probe is also re-run in --check mode to
prove the evidence is byte-for-byte reproducible from the exe + cooked exports.
"""
from __future__ import annotations

import json
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
PROBE = ROOT / "tools/rev/p16_agent39_level_data_probe.py"
EVIDENCE = ROOT / "analysis/gameplay/p16_agent39_level_data_evidence.json"
DEFAULT_EXE = Path(
    r"C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64"
    r"\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe"
)

EXPECTED_NAMES = [
    "None",
    "BarEntrance",
    "BackRoomDoor",
    "Gramophone",
    "GramophoneBox",
    "BookPile",
    "WallMirror",
    "PaintingRight",
    "PaintingLeft",
    "Armor",
    "CounterShelf",
    "FamWallet",
    "ToiletMirror",
    "Stool",
    "DoorToToilet",
    "DoorToBar",
    "KeyItemSpot00",
    "KeyItemSpot01",
    "SpecialPoint00",
    "ToiletPainting",
    "RabbitBarTable",
    "RabbitBox",
    "RabbitFamRoomSide",
    "RabbitUnderFamTable",
    "RabbitToilet",
    "RabbitTreasureBox",
    "FamRoomDoorInside",
    "FamRoomDocuments",
    "RabbitFamRoomChair",
    "FamRoomMemo",
    "RabbitArmorStool",
    "BarPainting",
    "FamRoomPainting",
    "ToiletPaintingDoorSide",
]
NO_SPOT_VALUES = [0, 1, 27, 29, 33]
EXPECTED_ASSET_SUFFIXES = {
    2: "BackRoomDoor",
    5: "BookPile",
    13: "Stool",
    14: "DoorToToilet",
    15: "DoorToBar",
    16: "KeySilver",
    17: "KeyGold",
    18: "KeyGoddessFragment",
    19: "ToiletPainting",
    26: "FamRoomDoorInside",
    27: "FamRoomDocuments",
    29: "FamRoomMemo",
    31: "BarPainting",
    32: "FamRoomPainting",
}


class P16Agent39LevelDataProbeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.evidence = json.loads(EVIDENCE.read_text(encoding="utf-8"))

    def test_schema_and_all_checks_pass(self) -> None:
        e = self.evidence
        self.assertEqual(e["schema"], "dgps4.p16.agent39_level_data_probe.v1")
        self.assertEqual(e["task"], "p16")
        self.assertEqual(e["agent"], "agent-39")
        self.assertEqual(e["generator"], "tools/rev/p16_agent39_level_data_probe.py")
        self.assertEqual(e["exe"]["size"], 151393064)
        self.assertEqual(
            e["exe"]["sha256"],
            "9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082",
        )
        checks = e["checks"]
        self.assertTrue(checks["all_ok"])
        self.assertEqual(checks["errors"], [])
        self.assertEqual(checks["total"], 122)
        self.assertEqual(checks["passed"], 122)
        for entry in checks["entries"]:
            self.assertTrue(entry.get("ok"), entry)

    def test_enum_table_exact_34_values(self) -> None:
        table = self.evidence["enum_table"]
        self.assertEqual(table["enum_name"], "EBCS_SearchModeInteractPointID")
        self.assertEqual(table["count"], 34)
        self.assertEqual(table["array_va"], "0x1478d6e30")
        self.assertEqual(table["descriptor_count_field_raw"], "0x02000022")
        self.assertEqual(table["singleton_global_va"], "0x148afdaf0")
        entries = table["entries"]
        self.assertEqual(len(entries), 34)
        self.assertEqual([x["value"] for x in entries], list(range(34)))
        self.assertEqual([x["name"] for x in entries], EXPECTED_NAMES)
        for entry in entries:
            self.assertEqual(
                entry["full_name"],
                "EBCS_SearchModeInteractPointID::" + entry["name"],
            )

    def test_enum_spot_mapping_and_unmapped_controls(self) -> None:
        mapping = self.evidence["spot_mapping"]
        self.assertEqual(mapping["interact_point_asset_count"], 14)
        self.assertEqual(mapping["map_actor_total"], 30)
        self.assertEqual(mapping["map_actor_with_spot_count"], 29)
        self.assertEqual(mapping["enum_spot_short_count"], 29)
        self.assertEqual(mapping["enum_with_interact_point_asset_count"], 14)
        self.assertEqual(mapping["enum_without_spot_nonzero"], [1, 27, 29, 33])
        entries = mapping["entries"]
        self.assertEqual(len(entries), 34)
        for entry in entries:
            if entry["value"] in NO_SPOT_VALUES:
                self.assertIsNone(entry["spot_short"])
                self.assertFalse(entry["has_map_actor"])
                self.assertIsNone(entry["spot_short_source"])
            else:
                self.assertEqual(entry["spot_short"], entry["name"])
                self.assertTrue(entry["has_map_actor"])
                self.assertEqual(entry["spot_short_source"], "map_actor")
            asset = entry["interact_point_asset"]
            if entry["value"] in EXPECTED_ASSET_SUFFIXES:
                self.assertTrue(entry["has_interact_point_asset"])
                self.assertEqual(
                    asset,
                    "/Game/Bacchus/Gameplay/MainGame/InteractPoint/"
                    f"DA_InteractPoint_{EXPECTED_ASSET_SUFFIXES[entry['value']]}",
                )
            else:
                self.assertFalse(entry["has_interact_point_asset"])
                self.assertIsNone(asset)

    def test_default_candidates_and_requested_bytes(self) -> None:
        mapping = self.evidence["spot_mapping"]
        self.assertEqual(
            [(x["byte"], x["name"], x["spot_short"])
             for x in mapping["default_candidates_resolved"]],
            [
                (8, "PaintingLeft", "PaintingLeft"),
                (7, "PaintingRight", "PaintingRight"),
                (3, "Gramophone", "Gramophone"),
                (9, "Armor", "Armor"),
            ],
        )
        requested = mapping["placement_mapping_requested"]
        for value, name in ((8, "PaintingLeft"), (7, "PaintingRight"),
                            (3, "Gramophone"), (9, "Armor"),
                            (12, "ToiletMirror"), (6, "WallMirror")):
            row = requested[str(value)]
            self.assertEqual(row["name"], name)
            self.assertEqual(row["spot_short"], name)
            self.assertTrue(row["has_map_actor"])
        # All four default candidates are reward actors without DA assets.
        for value in (8, 7, 3, 9):
            self.assertIsNone(requested[str(value)]["interact_point_asset"])

    def test_cdo_defaults_and_draw_field_reads(self) -> None:
        rd = self.evidence["recovered_level_data"]
        self.assertEqual(rd["asset_class"], "BCS_GameLevelDataAsset")
        self.assertEqual(rd["field_offsets"], {
            "LevelIndex": 0x28,
            "SoulDropCount": 0x58,
            "UniqueSoulDrawRate": 0x5C,
            "SoulSpotCandidates_ptr": 0x60,
            "SoulSpotCandidates_count": 0x68,
        })
        self.assertEqual(rd["cdo_defaults"], {
            "SoulDropCount": 3,
            "UniqueSoulDrawRate": 80,
            "SoulSpotCandidates": [8, 7, 3, 9],
        })
        ctor = self.evidence["cdo_constructor"]
        self.assertEqual(ctor["va"], "0x144de6870")
        self.assertEqual(ctor["end_va"], "0x144de6ab0")
        self.assertEqual(ctor["size"], 0x240)
        self.assertEqual(ctor["class_name"], "BCS_GameLevelDataAsset")
        self.assertEqual(ctor["defaults"]["SoulDropCount"], 3)
        self.assertEqual(ctor["defaults"]["UniqueSoulDrawRate"], 80)
        self.assertEqual(ctor["defaults"]["SoulSpotCandidates"], [8, 7, 3, 9])
        gld = rd["get_level_data"]
        self.assertEqual(gld["va"], "0x144e0aec0")
        self.assertEqual(gld["index_base"], 1)
        self.assertEqual(gld["failure_va"], "0x144e0af74")
        fields = {x["name"]: x["field_offset"] for x in self.evidence["draw_field_reads"]}
        self.assertEqual(fields["draw_soul_spot_candidates_ptr"], "+0x60")
        self.assertEqual(fields["draw_soul_spot_candidates_count"], "+0x68")
        self.assertEqual(fields["draw_soul_drop_count_compare"], "+0x58")
        self.assertEqual(fields["draw_soul_drop_count_clamp"], "+0x58")
        self.assertEqual(fields["draw_unique_rate_compare"], "+0x5c")
        self.assertEqual(fields["draw_unique_rate_clamp"], "+0x5c")

    def test_reflection_offsets(self) -> None:
        offsets = {row["name"]: row["offset_int"]
                   for row in self.evidence["reflection_properties"]}
        self.assertEqual(offsets, {
            "LevelIndex": 0x28,
            "Rounds": 0x30,
            "ChallengeSkipOptions": 0x40,
            "RerollCostBase": 0x50,
            "VictoryCoinMultiplier": 0x54,
            "SoulDropCount": 0x58,
            "UniqueSoulDrawRate": 0x5C,
            "SoulSpotCandidates": 0x60,
        })

    def test_cooked_levels_omit_draw_fields(self) -> None:
        cooked = self.evidence["cooked_levels"]
        self.assertEqual(cooked["asset_count"], 5)
        tracked = ["SoulDropCount", "UniqueSoulDrawRate", "SoulSpotCandidates"]
        self.assertEqual(cooked["tracked_fields"], tracked)
        self.assertTrue(cooked["fields_omitted_in_all_levels"])
        self.assertEqual(len(cooked["levels"]), 5)
        for i, row in enumerate(cooked["levels"], start=1):
            self.assertEqual(row["asset_name"], f"DA_GameLevel_{i:02d}")
            self.assertEqual(row["class_name"], "BCS_GameLevelDataAsset")
            self.assertEqual(row["level_index"], i)
            self.assertEqual(row["level_index_serialized"], i != 1)
            self.assertEqual(row["draw_fields_present"], [])
            self.assertEqual(row["draw_fields_omitted"], tracked)
            self.assertEqual(row["effective_draw"], {
                "soul_drop_count": 3,
                "unique_soul_draw_rate": 80,
                "soul_spot_candidates": [8, 7, 3, 9],
            })

    def test_probe_evidence_is_reproducible(self) -> None:
        if not DEFAULT_EXE.is_file():
            self.skipTest(f"original exe not present at {DEFAULT_EXE}")
        proc = subprocess.run(
            [sys.executable, str(PROBE), "--check", "--quiet"],
            cwd=str(ROOT),
            capture_output=True,
            text=True,
            timeout=120,
        )
        self.assertEqual(proc.returncode, 0, proc.stderr + proc.stdout)


if __name__ == "__main__":
    unittest.main(verbosity=2)
