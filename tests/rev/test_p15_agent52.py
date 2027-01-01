#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Regression tests for p15 helper agent-52 RE evidence.

Covers:
  * B-UFS-STARTSEARCHMODE-COMMAND resolution (Win -> arg1, EventScene -> arg2)
  * B-Q3-EXTERNAL-CALLERS full-package scan + NextStateAbilityClass offset 0x490
  * p05 native anchor / Kismet citation verification record

Run from the repository root:

  python tests/rev/test_p15_agent52.py -v
  python -m unittest discover -s tests/rev -p "test_p15_agent52.py" -v

Offline tests read committed derived artifacts only. When the original shipping
exe + pefile/capstone are available, the extractor is re-run and compared
byte-for-byte against the committed evidence JSON.
"""
from __future__ import annotations

import hashlib
import json
import sys
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO_ROOT = HERE.parents[1]
REV_DIR = REPO_ROOT / "analysis" / "rev"
EVIDENCE_PATH = REV_DIR / "p15_agent52_startsearchmode_q3.json"
SCAN_PATH = REV_DIR / "p15_agent52_q3_scan.json"
CDO_PATH = REV_DIR / "p15_agent52_cdo_evidence.json"
EXE = Path(
    r"C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64"
    r"\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe"
)

EXPECTED_EXE_SIZE = 151393064
EXPECTED_EXE_SHA256 = "9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082"
EXPECTED_SCAN_SHA256 = "4ba717889ef253cf5aeaf7ae8d2c31fd1289098b08093004f714cfbefc79b170"
EXPECTED_EVIDENCE_SHA256 = "b2c230f6d393f0c43c3fb183b9c5af3fee1b04e7b8bf6cd427c3560c1dcba5d8"


def load_json(path: Path):
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


class P15Agent52EvidenceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.doc = load_json(EVIDENCE_PATH)
        cls.scan = load_json(SCAN_PATH)
        cls.cdo = load_json(CDO_PATH)

    def test_schema_and_exe_provenance(self):
        self.assertEqual(self.doc["schema"], "dgps4.p15_agent52_re/1")
        self.assertEqual(self.doc["task"], "p15")
        self.assertEqual(self.doc["agent"], 52)
        self.assertEqual(self.doc["role"], "helper")
        prov = self.doc["provenance"]
        self.assertIs(prov["ios_port_used"], False)
        self.assertIs(prov["original_game_files_committed"], False)
        self.assertIs(prov["derived_metadata_only"], True)
        exe = prov["exe"]
        self.assertEqual(exe["size"], EXPECTED_EXE_SIZE)
        self.assertEqual(exe["sha256"], EXPECTED_EXE_SHA256)
        self.assertEqual(exe["image_base"], "0x140000000")
        self.assertEqual(
            [s["name"] for s in exe["sections"]],
            [".text", ".rdata", ".data", ".pdata", ".msvcjmc", "_RDATA", ".rsrc", ".reloc"],
        )
        self.assertEqual(sha256_file(SCAN_PATH), EXPECTED_SCAN_SHA256)
        self.assertEqual(sha256_file(EVIDENCE_PATH), EXPECTED_EVIDENCE_SHA256)
        self.assertGreaterEqual(self.doc["assertions_checked"], 200)

    def test_startsearchmode_command_and_mapping(self):
        b = self.doc["blockers"]["B-UFS-STARTSEARCHMODE-COMMAND"]
        self.assertEqual(b["status"], "resolved")
        self.assertEqual(b["confidence"], "high")
        cmd = b["command_class"]
        self.assertEqual(cmd["name"], "BCS_ChobiCommand_StartSearchMode")
        self.assertEqual(cmd["name_string_va"], "0x14788f2b0")
        self.assertEqual(cmd["name_encoding"], "utf-16le")
        self.assertEqual(cmd["vtable_va"], "0x14788efc0")
        self.assertEqual(cmd["vtable_slot"], "0x2a0")
        self.assertEqual(cmd["vtable_slot_va"], "0x14788f260")
        self.assertEqual(cmd["vtable_slot_value"], "0x144d74b00")
        impl = cmd["impl"]
        self.assertEqual(impl["va"], "0x144d74b00")
        self.assertEqual(impl["pdata_begin"], "0x144d74b00")
        self.assertEqual(impl["pdata_end"], "0x144d74b47")
        self.assertEqual(impl["size_bytes"], 71)
        self.assertEqual(impl["instruction_count"], 20)
        self.assertEqual(len(impl["instructions"]), 20)
        self.assertEqual(
            impl["instructions"][12], "0x144d74b28 movzx r8d, byte ptr [rbx + 0x99]"
        )
        self.assertEqual(
            impl["instructions"][14], "0x144d74b33 movzx edx, byte ptr [rbx + 0x98]"
        )
        self.assertEqual(impl["instructions"][15], "0x144d74b3a call 0x144e200f0 ; ->0x144e200f0")
        mapping = cmd["mapping"]
        self.assertEqual(mapping["arg1_edx"]["property"], "Win")
        self.assertEqual(mapping["arg1_edx"]["source"], "cmd+0x98")
        self.assertEqual(mapping["arg1_edx"]["load_va"], "0x144d74b33")
        self.assertEqual(mapping["arg2_r8d"]["property"], "EventScene")
        self.assertEqual(mapping["arg2_r8d"]["source"], "cmd+0x99")
        self.assertEqual(mapping["arg2_r8d"]["load_va"], "0x144d74b28")
        self.assertEqual(mapping["target"]["va"], "0x144e200f0")
        self.assertEqual(mapping["target"]["call_va"], "0x144d74b3a")
        self.assertEqual(
            cmd["helpers"]["world_getter"]["instructions"][0],
            "0x144d56740 jmp 0x144d616a0 ; ->0x144d616a0",
        )
        self.assertEqual(
            cmd["helpers"]["subsystem_weakptr_getter"]["instructions"],
            ["0x144d56dc0 add rcx, 0x1e8", "0x144d56dc7 jmp 0x141504aa0 ; ->0x141504aa0"],
        )
        ctor = cmd["constructor"]
        self.assertEqual(ctor["va"], "0x144d74ad0")
        self.assertEqual(ctor["default_word_at_0x98"], "0x0001")
        self.assertEqual(ctor["defaults"], {"Win": True, "EventScene": False})
        self.assertIn("0x144d74ae5 mov word ptr [rbx + 0x98], 1", ctor["instructions"])
        self.assertIn("0x144d74ade lea rax, [rip + 0x2b1a4db] ; ->0x14788efc0", ctor["instructions"])
        self.assertEqual(cmd["registration"]["name_lea_at"], "0x144cde56f")
        self.assertEqual(cmd["registration"]["ctor_thunk"], "0x144ce1a30")
        self.assertEqual(cmd["registration"]["register_call"], "0x1413ec640")
        self.assertEqual(cmd["registration"]["package_string"], "/Script/Bacchus")
        self.assertEqual(cmd["registration"]["module_string"], "Engine")
        # The command is registered against its own class name string.
        reg = cmd["registration"]["function"]
        self.assertEqual(reg["va"], "0x144cde530")
        self.assertEqual(reg["pdata_end"], "0x144cde60d")

    def test_searchmode_subsystem_start(self):
        b = self.doc["blockers"]["B-UFS-STARTSEARCHMODE-COMMAND"]
        s = b["searchmode_subsystem_start"]
        self.assertEqual(s["va"], "0x144e200f0")
        self.assertEqual(s["pdata_end"], "0x144e20403")
        self.assertEqual(
            s["pdata_chunks"],
            [
                {"begin": "0x144e200f0", "end": "0x144e20307"},
                {"begin": "0x144e20307", "end": "0x144e203b7"},
                {"begin": "0x144e203b7", "end": "0x144e20403"},
            ],
        )
        self.assertEqual(len(s["instructions"]), s["instruction_count"])
        joined = "\n".join(s["instructions"])
        for line in [
            "0x144e200fa cmp byte ptr [rcx + 0x1f1], 0",
            "0x144e20101 movzx ebx, r8b",
            "0x144e20105 movzx esi, dl",
            "0x144e2012e mov byte ptr [rax + 0x41c], bl",
            "0x144e20134 mov byte ptr [rdi + 0xc8], bl",
            "0x144e20147 mov byte ptr [rdi + 0x70], sil",
            "0x144e2017b lea rdx, [rip + 0x2b1cd46] ; ->0x14793cec8",
            "0x144e2019f lea rdx, [rip + 0x2b1cd42] ; ->0x14793cee8",
            "0x144e20296 call 0x144e20da0",
            "0x144e203b7 lea rdx, [rip + 0x2b1ca42] ; ->0x14793ce00",
            "0x144e203c3 call 0x141304350",
            "0x144e203d1 call 0x144c9b3c0",
            "0x144e203e5 jmp qword ptr [rax + 0x2f0]",
            "0x144e203ec mov byte ptr [rdi + 0xc8], bl",
        ]:
            self.assertIn(line, joined)
        tags = s["tags"]
        self.assertEqual(tags["SEARCH_COUNT"]["va"], "0x14793cec8")
        self.assertEqual(tags["SEARCH_COUNT"]["encoding"], "utf-16le")
        self.assertEqual(tags["TOILET_SEARCH"]["va"], "0x14793cee8")
        self.assertEqual(tags["TOILET_SEARCH"]["encoding"], "utf-16le")
        self.assertEqual(tags["OnUpdateAlcohol"]["va"], "0x14793ce00")
        self.assertEqual(tags["OnUpdateAlcohol"]["encoding"], "ascii")
        self.assertEqual(
            s["direct_call_xrefs"],
            [
                {"call_site": "0x144d2a60a", "container_function_va": "0x144d2a550"},
                {"call_site": "0x144d74b3a", "container_function_va": "0x144d74b00"},
                {"call_site": "0x144e1e302", "container_function_va": "0x144e1e040"},
            ],
        )

    def test_decoded_event_script_instances(self):
        b = self.doc["blockers"]["B-UFS-STARTSEARCHMODE-COMMAND"]
        got = [
            (i["asset"], i["export_index"], i["properties"])
            for i in b["decoded_event_script_instances"]
        ]
        self.assertEqual(
            got,
            [
                ("Battle/CS_Battle_Lose", 24, {"Win": False}),
                ("Battle/CS_Battle_Win", 70, {}),
                ("Battle/CS_Battle_Win", 71, {}),
                ("Battle/CS_Battle_Win", 72, {}),
                ("Event/EVENT_000/CS_EVENT_000_00", 29, {"EventScene": True}),
                ("Event/EVENT_010/CS_EVENT_010_00", 28, {}),
            ],
        )

    def test_q3_scan_artifact(self):
        self.assertEqual(self.scan["schema"], "dgps4.p15_agent52_scan/1")
        self.assertEqual(
            self.scan["targets"],
            [
                "GA_MainGameState_CoinFlip",
                "GA_MainGameState_CustomDeck",
                "GA_MainGameState_1stCheers",
                "GA_MainGameState_ReduceAlcohol",
            ],
        )
        self.assertEqual(
            self.scan["mapping_sha256"],
            "d43af4f51953947968efc9240a9eb132e35e58495910d6eb671f879fc08ad0de",
        )
        self.assertEqual(self.scan["packages_scanned"], 3672)
        self.assertEqual(self.scan["packages_failed"], 0)
        self.assertEqual(self.scan["matching_packages"], 5)
        self.assertEqual(self.scan["errors"], [])
        self.assertEqual(self.scan["unresolved_import_samples"], [])
        self.assertEqual(
            self.scan["totals"],
            {
                "name_entries": 33536,
                "import_entries": 37984,
                "resolved_import_paths": 32899,
                "unresolved_nonnull_imports": 0,
                "null_import_slots": 5085,
                "export_entries": 17575,
                "resolved_export_class_paths": 17575,
            },
        )
        stats = self.scan["target_stats"]
        for target in (
            "GA_MainGameState_CoinFlip",
            "GA_MainGameState_CustomDeck",
            "GA_MainGameState_ReduceAlcohol",
        ):
            self.assertEqual(stats[target]["name_hits"], 4, target)
            self.assertEqual(stats[target]["import_hits"], 0, target)
            self.assertEqual(stats[target]["export_hits"], 3, target)
            self.assertEqual(
                stats[target]["import_hit_packages"], [], target
            )
        s1 = stats["GA_MainGameState_1stCheers"]
        self.assertEqual(s1["name_hits"], 6)
        self.assertEqual(s1["import_hits"], 2)
        self.assertEqual(s1["export_hits"], 3)
        self.assertEqual(
            s1["import_hit_packages"],
            ["Bacchus/Gameplay/MainGame/State/GA_MainGameState_CustomDeck.uasset"],
        )
        self.assertEqual(
            s1["name_hit_packages"],
            [
                "Bacchus/Art/PostProcess/LevelLook/DA_LevelLook_L4.uasset",
                "Bacchus/Gameplay/MainGame/State/GA_MainGameState_1stCheers.uasset",
            ],
        )
        by_file = {m["file"]: m for m in self.scan["matches"]}
        self.assertEqual(len(by_file), 5)
        self.assertEqual(
            sorted(by_file),
            [
                "Bacchus/Art/PostProcess/LevelLook/DA_LevelLook_L4.uasset",
                "Bacchus/Gameplay/MainGame/State/GA_MainGameState_1stCheers.uasset",
                "Bacchus/Gameplay/MainGame/State/GA_MainGameState_CoinFlip.uasset",
                "Bacchus/Gameplay/MainGame/State/GA_MainGameState_CustomDeck.uasset",
                "Bacchus/Gameplay/MainGame/State/GA_MainGameState_ReduceAlcohol.uasset",
            ],
        )
        custom = by_file["Bacchus/Gameplay/MainGame/State/GA_MainGameState_CustomDeck.uasset"]
        self.assertEqual(
            custom["matched_imports"],
            [
                {
                    "import_index": 1,
                    "raw_type": "PackageImport",
                    "resolved": "GA_MainGameState_1stCheers_C",
                    "outer_chain": ["/Game/Bacchus/Gameplay/MainGame/State/GA_MainGameState_1stCheers"],
                },
                {
                    "import_index": 15,
                    "raw_type": "PackageImport",
                    "resolved": "Default__GA_MainGameState_1stCheers_C",
                    "outer_chain": ["/Game/Bacchus/Gameplay/MainGame/State/GA_MainGameState_1stCheers"],
                },
            ],
        )
        da = by_file["Bacchus/Art/PostProcess/LevelLook/DA_LevelLook_L4.uasset"]
        self.assertEqual(da["matched_imports"], [])
        self.assertEqual(da["matched_exports"], [])
        self.assertEqual(
            da["matched_names"],
            [
                "/Game/Bacchus/Gameplay/MainGame/State/GA_MainGameState_1stCheers",
                "GA_MainGameState_1stCheers_C",
            ],
        )
        # Evidence doc mirrors the scan.
        q = self.doc["blockers"]["B-Q3-EXTERNAL-CALLERS"]
        self.assertEqual(q["status"], "resolved")
        self.assertEqual(q["scan"]["sha256"], EXPECTED_SCAN_SHA256)
        self.assertEqual(q["scan"]["packages_scanned"], 3672)
        self.assertEqual(q["scan"]["packages_failed"], 0)
        self.assertEqual(
            q["scan"]["external_import_edges"][0]["from_package"],
            "Bacchus/Gameplay/MainGame/State/GA_MainGameState_CustomDeck.uasset",
        )

    def test_next_state_ability_class_property_layout(self):
        q = self.doc["blockers"]["B-Q3-EXTERNAL-CALLERS"]
        layout = q["property_layout"]
        self.assertEqual(layout["class"], "BCS_MainGameStateAbility")
        self.assertEqual(layout["table_va"], "0x1478d3300")
        records = layout["records"]
        self.assertEqual(len(records), 8)
        self.assertEqual(
            [(r["name"], r["offset"]) for r in records],
            [
                ("StateName", "0x480"),
                ("NextStateAbilityClass", "0x490"),
                ("TransitionInputLockSeconds", "0x498"),
                ("bBlocksGameMenu", "0x4c8"),
                ("UnderlyingType", "0x0"),
                ("StatusCheckPhase", "0x49d"),
                ("AchievementStatOnActivate", "0x4a0"),
                ("bEndsFamSkillOnBegin", "0x4c8"),
            ],
        )
        nxt = layout["next_state_ability_class"]
        self.assertEqual(nxt["property"], "NextStateAbilityClass")
        self.assertEqual(nxt["type"], "ClassProperty")
        self.assertEqual(nxt["record_va"], "0x1478d2dd0")
        self.assertEqual(nxt["name_va"], "0x1478d3960")
        self.assertEqual(nxt["offset"], "0x490")
        self.assertEqual(nxt["offset_field_va"], "0x1478d2e02")
        self.assertEqual(nxt["offset_field_u16"], "0x490")
        self.assertEqual(records[1]["record_va"], "0x1478d2dd0")
        self.assertEqual(records[1]["name_va"], "0x1478d3960")
        self.assertEqual(records[1]["field_0x32_u16"], "0x490")
        self.assertEqual(records[1]["field_0x34_u32"], "0x0")

    def test_transition_to_next_state_and_resolver(self):
        q = self.doc["blockers"]["B-Q3-EXTERNAL-CALLERS"]
        t = q["transition_to_next_state"]
        self.assertEqual(t["va"], "0x144e03940")
        self.assertEqual(t["pdata_end"], "0x144e03a6b")
        self.assertEqual(t["instruction_count"], 70)
        joined = "\n".join(t["instructions"])
        for line in [
            "0x144e039a9 mov rcx, qword ptr [rbx + 0x490]",
            "0x144e039b0 lea rax, [rip + 0x28a15f9] ; ->0x1476a4fb0",
            "0x144e039b9 mov qword ptr [rbp - 0x31], rax",
            "0x144e03a0b mov dword ptr [rbp + 0x53], 1",
            "0x144e03a12 mov qword ptr [rbp + 0x6f], rcx",
            "0x144e03a25 call 0x14487b540",
            "0x144e03a45 call 0x144d38f20",
            "0x144e03a64 jmp qword ptr [rax + 0x430]",
        ]:
            self.assertIn(line, joined)
        self.assertEqual(
            t["resolver_call"]["args"]["r8"], "&[rbx+0x490] at [rbp+0x6f]"
        )
        r = q["resolver_0x144d38f20"]
        self.assertEqual(r["va"], "0x144d38f20")
        self.assertEqual(r["pdata_end"], "0x144d39048")
        self.assertEqual(r["instruction_count"], 76)
        self.assertEqual(
            r["pdata_chunks"],
            [
                {"begin": "0x144d38f20", "end": "0x144d38f77"},
                {"begin": "0x144d38f77", "end": "0x144d38fc0"},
                {"begin": "0x144d38fc0", "end": "0x144d39048"},
            ],
        )
        rj = "\n".join(r["instructions"])
        for line in [
            "0x144d38f41 mov r14d, dword ptr [rsp + 0x1b0]",
            "0x144d38f4c mov r15d, dword ptr [rsp + 0x1b8]",
            "0x144d38f5f mov dword ptr [rcx], 0xffffffff",
            "0x144d38f84 mov rbp, qword ptr [rax + 0x790]",
            "0x144d38fac call rbp",
            "0x144d38ff2 test eax, 0x10200000",
            "0x144d39007 call 0x1448dee70",
            "0x144d39019 call 0x144863ab0",
            "0x144d39021 call 0x144863fd0",
            "0x144d39047 ret",
        ]:
            self.assertIn(line, rj)
        self.assertEqual(
            r["direct_call_xrefs"],
            [
                {"call_site": "0x144ccec85", "container_function_va": "0x144ccea50"},
                {"call_site": "0x144e03a45", "container_function_va": "0x144e03940"},
            ],
        )
        self.assertEqual(r["vtable_note"]["vtable_va"], "0x1476a4fb0")
        self.assertEqual(r["vtable_note"]["slot_0x790"], "0x14113caa0")

    def test_give_ability_table_and_cdo_evidence(self):
        q = self.doc["blockers"]["B-Q3-EXTERNAL-CALLERS"]
        entries = q["give_ability_name_table"]["entries"]
        self.assertEqual(
            [(e["name"], e["func_va"]) for e in entries],
            [
                ("CancelFamSkillAbilities", "0x144ccd810"),
                ("GetMainGameDirectorAbilitySystem", "0x144cce4d0"),
                ("GiveAbilityAndActivateOnceOnDirector", "0x144cce810"),
                ("GiveAbilityAndActivateOnceWithEventData", "0x144ccea50"),
            ],
        )
        self.assertEqual(q["give_ability_name_table"]["table_va"], "0x1478521f0")
        caller = q["caller_0x144ccea50"]
        self.assertEqual(caller["va"], "0x144ccea50")
        self.assertEqual(caller["resolver_call_site"], "0x144ccec85")
        self.assertIn("0x144ccec85 call 0x144d38f20", caller["key_instructions"])
        self.assertEqual(caller["pdata_end"], "0x144cced28")

        self.assertEqual(self.cdo["schema"], "dgps4.p15_agent52_cdo_evidence/1")
        self.assertEqual(
            self.cdo["asset"],
            "Bacchus/Gameplay/MainGame/State/GA_MainGameState_CustomDeck.uasset",
        )
        self.assertEqual(
            self.cdo["source"]["probe_sha256"],
            "e0263a9e875672823c62416d6359909cc3e2e6afa4454c90cfc752be3bd25fed",
        )
        cdo_export = [e for e in self.cdo["exports"] if e["export_index"] == 3][0]
        self.assertEqual(cdo_export["name"], "Default__GA_MainGameState_CustomDeck_C")
        props = {p["name"]: p for p in cdo_export["properties"]}
        self.assertEqual(props["NextStateAbilityClass"]["type"], "ClassProperty")
        self.assertEqual(
            props["NextStateAbilityClass"]["value"],
            "BlueprintGeneratedClass'/Game/Bacchus/Gameplay/MainGame/State/GA_MainGameState_1stCheers.GA_MainGameState_1stCheers_C'",
        )
        self.assertEqual(props["RerollCost"]["value"], 10)
        ub = [e for e in self.cdo["exports"] if e["export_index"] == 1][0]
        self.assertIn(
            "Class'/Script/Bacchus.BCS_MainGameStateAbility:TransitionToNextState'",
            ub["calls"],
        )

    def test_p05_verification_record(self):
        p = self.doc["p05_verification"]
        ra = p["recovered_artifact"]
        self.assertEqual(ra["transitions"], 42)
        self.assertEqual(ra["native_functions"], 30)
        self.assertEqual(ra["kismet_citations"], 153)
        self.assertEqual(ra["unique_cited_assets"], 27)
        self.assertEqual(ra["event_scripts"], 29)
        self.assertEqual(ra["event_commands"], 774)
        self.assertEqual(ra["sha256"], sha256_file(
            REPO_ROOT / "analysis" / "gameplay" / "bar_state_machine_recovered.json"
        ))
        rc = p["exe_anchor_recheck"]
        self.assertEqual((rc["checked"], rc["ok"], rc["failures"]), (30, 30, []))
        obs = p["observed_validator_run"]
        self.assertEqual(obs["probe"]["loaded_count"], 27)
        self.assertEqual(obs["probe"]["failed_count"], 0)
        self.assertEqual(
            obs["probe"]["sha256"],
            "b8f6d88d3e4af2235c2260a83f779f94682b68eda5efa0ecd0276aaaad0ca605",
        )
        res = obs["result"]
        self.assertEqual(res["checks"], 870)
        self.assertEqual(res["failures"], 0)
        self.assertEqual(res["citations"], 153)
        self.assertEqual(res["native_anchors"], 30)
        self.assertEqual(res["vectors_ok"], 46)
        self.assertEqual(res["external_probe_checked"], 153)
        self.assertEqual(res["external_probe_ok"], 153)
        self.assertEqual(res["external_exe_checked"], 30)
        self.assertEqual(res["external_exe_ok"], 30)
        self.assertEqual(res["verdict"], "PASS")

    def test_p05_validator_offline_and_exe(self):
        sys.path.insert(0, str(REPO_ROOT / "tools" / "gameplay" / "bar_state_machine"))
        import validate_bar_state_machine as vbsm

        exe = EXE if EXE.is_file() else None
        res = vbsm.validate(REPO_ROOT, probe=None, exe=exe)
        self.assertEqual(res["failures"], [])
        self.assertEqual(res["transitions"], 42)
        self.assertEqual(res["vectors_ok"], 46)
        self.assertEqual(res["citations"], 153)
        self.assertEqual(res["native_anchors"], 30)
        self.assertEqual(res["event_scripts"], 29)
        self.assertEqual(res["event_commands"], 774)
        if exe:
            self.assertEqual(res["external"]["exe"]["checked"], 30)
            self.assertEqual(res["external"]["exe"]["ok"], 30)

    @unittest.skipUnless(EXE.is_file(), "shipping exe not present on this host")
    def test_reproducible_from_exe(self):
        try:
            import capstone  # noqa: F401
            import pefile  # noqa: F401
        except Exception as exc:  # pragma: no cover
            self.skipTest(f"pefile/capstone unavailable: {exc}")
        sys.path.insert(0, str(REPO_ROOT / "tools" / "gameplay"))
        import p15_agent52_re

        doc = p15_agent52_re.build_evidence(EXE, SCAN_PATH, REPO_ROOT)
        self.assertEqual(doc, self.doc)
        text = json.dumps(doc, indent=2, ensure_ascii=False) + "\n"
        self.assertEqual(
            hashlib.sha256(text.encode("utf-8")).hexdigest(),
            EXPECTED_EVIDENCE_SHA256,
        )


if __name__ == "__main__":
    unittest.main(verbosity=2)
