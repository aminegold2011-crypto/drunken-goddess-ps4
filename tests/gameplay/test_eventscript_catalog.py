#!/usr/bin/env python3
"""Tests for the p54 EventScript opcode/handler catalog and validator.

Run from the repository root:
    python -m unittest tests.gameplay.test_eventscript_catalog -v

Stdlib only.  Reads only committed derived artifacts under analysis/gameplay/
and docs/gameplay/; never requires the original game binaries.
"""
from __future__ import annotations

import contextlib
import copy
import hashlib
import io
import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO_ROOT = HERE.parents[1]
TOOLS_GAMEPLAY = REPO_ROOT / "tools" / "gameplay"
if str(TOOLS_GAMEPLAY) not in sys.path:
    sys.path.insert(0, str(TOOLS_GAMEPLAY))

import event_script_decoder as decoder  # noqa: E402
import validate_eventscript_catalog as vec  # noqa: E402

CATALOG_PATH = REPO_ROOT / "analysis" / "gameplay" / "eventscript_catalog.json"
DOCS_PATH = REPO_ROOT / "docs" / "gameplay" / "eventscript_catalog.md"
INVENTORY_PATH = REPO_ROOT / "analysis" / "gameplay" / "event_scripts.json"
SCHEMA_PATH = REPO_ROOT / "analysis" / "gameplay" / "event_command_schema.json"
DECODED_PATH = REPO_ROOT / "analysis" / "gameplay" / "event_scripts_decoded.json"
BUILDER_PATH = TOOLS_GAMEPLAY / "build_eventscript_catalog.py"
VALIDATOR_PATH = TOOLS_GAMEPLAY / "validate_eventscript_catalog.py"

CATALOG_SHA256 = "d095c8ce26bb6ffb6b80d722bfbe68397e4f39d6d31dbc7ca2353be02d222d96"
DOCS_SHA256 = "102d7407b1a20da8f304f1d643ccdb62bd5420baafdfbb9c7a755dce1efe693f"
INVENTORY_SHA256 = "8ddfa40b39a76dd3b8d1e843cb7d64b1ec053c4fae9b189fd402b48ad3fbe69c"
SCHEMA_SHA256 = "d53eb1efd5288e851e36fd23f90c570bae8dbea51630879dee8689a80b257ed2"
DECODED_SHA256 = "4033434e0ee73f341e68dfb9763e86ad9f560c735302889e9608a86a394dd52c"
UNKNOWN_NAMES = [
    "BP_ChobiCommand_AddCoinBattleWin_C",
    "BP_ChobiCommand_HideCoinUI_C",
    "BP_ChobiCommand_HideSelectGlassGuide_C",
    "BP_ChobiCommand_ShowSelectGlassGuide_C",
]


def load_json(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def run_validator_main(argv):
    out = io.StringIO()
    err = io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        code = vec.main(argv)
    return code, out.getvalue(), err.getvalue()


def copy_artifacts(dst: Path) -> None:
    for rel in vec.PATHS.values():
        src = REPO_ROOT / rel
        target = dst / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src, target)


class CatalogBaselineTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.catalog = load_json(CATALOG_PATH)
        cls.markdown = DOCS_PATH.read_text(encoding="utf-8")
        # Reuse one validating pass for the structural tests (validator is independent of the builder).
        cls.validator = vec.validate_repo(REPO_ROOT)

    def test_committed_hashes_and_builder_check(self):
        self.assertEqual(sha256_file(CATALOG_PATH), CATALOG_SHA256)
        self.assertEqual(sha256_file(DOCS_PATH), DOCS_SHA256)
        self.assertEqual(sha256_file(INVENTORY_PATH), INVENTORY_SHA256)
        self.assertEqual(sha256_file(SCHEMA_PATH), SCHEMA_SHA256)
        self.assertEqual(sha256_file(DECODED_PATH), DECODED_SHA256)
        proc = subprocess.run(
            [sys.executable, str(BUILDER_PATH), "--check"],
            cwd=str(REPO_ROOT), capture_output=True, text=True, encoding="utf-8", timeout=120,
        )
        self.assertEqual(proc.returncode, 0, msg=f"builder --check failed:\n{proc.stdout}\n{proc.stderr}")
        self.assertIn("CHECK OK", proc.stdout)
        self.assertIn(CATALOG_SHA256, proc.stdout)
        self.assertIn(DOCS_SHA256, proc.stdout)

    def test_validator_passes_and_flags_known_anomalies(self):
        v = self.validator
        self.assertEqual(v.failures, [])
        res = v.result()
        self.assertTrue(res["ok"])
        self.assertEqual(res["failures"], [])
        self.assertEqual(res["summary_counts"]["decoded_assets"], 126)
        self.assertEqual(res["summary_counts"]["decoded_exports"], 6547)
        self.assertEqual(res["summary_counts"]["decoded_properties"], 6541)
        self.assertEqual(res["summary_counts"]["decoded_exports_failed"], 0)
        self.assertEqual(res["summary_counts"]["decoded_errors"], 0)
        self.assertEqual(res["summary_counts"]["oracle_mismatches"], 0)
        self.assertEqual(len(res["unknown_occurrences"]), 17)
        self.assertEqual(len(res["flagged_unknown_scripts"]), 10)
        self.assertEqual(len(res["unresolved_run_scripts"]), 1)
        self.assertEqual(len(res["backward_jumps"]), 2)
        self.assertEqual(len(res["script_reports"]), 126)
        self.assertTrue(all(not r["errors"] for r in res["script_reports"]))
        text = v.render_text()
        self.assertTrue(text.startswith("PASS EventScript catalog validation"))
        self.assertIn("FAILED scripts: none (126/126 independently re-decoded with zero decode errors)", text)
        self.assertIn("FLAGGED unknown-command scripts: 10 (occurrences=17)", text)
        self.assertIn("FLAGGED unresolved RunScript: 1", text)
        self.assertIn("UNRESOLVED_RUNSCRIPT script=Search/CS_Serach_ConfirmFinishSearch export=44", text)
        self.assertIn("FLAGGED backward jumps: 2", text)
        self.assertIn("FAILURES: 0", text)
        self.assertEqual(text.count("\nUNKNOWN "), 17)
        # Explicit unknown-command evidence lines.
        self.assertIn(
            "UNKNOWN script=Battle/CS_Battle_Draw export=26 name=BP_ChobiCommand_AddCoinBattleWin_C_1 "
            "outer=63 top_level=26 class=BP_ChobiCommand_AddCoinBattleWin_C schema_mapped=false "
            "handler=generic_unknown serialized_props=0 native_handler=none "
            "bp_package=PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/EventScript/Command/"
            "BP_ChobiCommand_AddCoinBattleWin.uasset",
            text,
        )
        # Deterministic output across fresh runs.
        self.assertEqual(text, vec.validate_repo(REPO_ROOT).render_text())

    def test_validator_cli_exit_zero_json(self):
        code, out, err = run_validator_main(["--repo", str(REPO_ROOT), "--json"])
        self.assertEqual(code, 0)
        self.assertEqual(err, "")
        payload = json.loads(out)
        self.assertTrue(payload["ok"])
        self.assertEqual(payload["failures"], [])
        self.assertEqual(payload["catalog_sha256"], CATALOG_SHA256)
        self.assertEqual(payload["docs_sha256"], DOCS_SHA256)
        self.assertEqual(len(payload["flagged_unknown_scripts"]), 10)

    def test_catalog_shape_and_counts(self):
        c = self.catalog
        self.assertEqual(c["schema"], "dgps4.eventscript_catalog/1")
        self.assertEqual(c["generator"], "tools/gameplay/build_eventscript_catalog.py")
        self.assertEqual(
            list(c.keys()),
            [
                "schema", "generator", "description", "sources", "summary",
                "property_type_system", "command_schema", "execution_order_integrity",
                "references", "localization", "scripts", "command_classes",
                "condition_classes", "unknown_command_classes", "unused_cooked_bp_packages",
                "missing_targets", "defaults_and_omissions", "anomalies", "exe_evidence",
                "validation",
            ],
        )
        s = c["summary"]
        self.assertEqual(s["scripts"], 126)
        self.assertEqual(s["exports_total"], 6547)
        self.assertEqual(s["root_exports"], 126)
        self.assertEqual(s["properties_total"], 6541)
        self.assertEqual(s["top_level_nodes"], 3057)
        self.assertEqual(s["subobjects"], 3364)
        self.assertEqual(s["command_classes"], 173)
        self.assertEqual(s["command_exports"], 6054)
        self.assertEqual(s["condition_classes"], 41)
        self.assertEqual(s["condition_exports"], 367)
        self.assertEqual(s["schema_classes_total"], 215)
        self.assertEqual(s["schema_properties"], 1098)
        self.assertEqual(s["schema_class_properties"], 1074)
        self.assertEqual(s["schema_struct_properties"], 24)
        self.assertEqual(c["schema"], "dgps4.eventscript_catalog/1")
        self.assertEqual(c["command_schema"]["schema_id"], "dgps4.event_command_schema/1")
        self.assertEqual(c["command_schema"]["counts"]["properties"], 1098)
        self.assertEqual(s["command_families"], {
            "BCS": {"classes": 157, "exports": 2854},
            "BP": {"classes": 4, "exports": 17},
            "CBS": {"classes": 12, "exports": 3183},
        })
        self.assertEqual(s["condition_families"], {
            "BCS": {"classes": 38, "exports": 237},
            "CBS": {"classes": 3, "exports": 130},
        })
        self.assertEqual(s["handler_status_classes"], {
            "generic_unknown": 4, "silent_control": 4, "typed_event": 165})
        self.assertEqual(s["handler_status_exports"], {
            "generic_unknown": 17, "silent_control": 2311, "typed_event": 3726})
        self.assertEqual(s["unknown_command_classes"], 4)
        self.assertEqual(s["unknown_command_exports"], 17)
        self.assertEqual(s["unused_bp_packages"], 2)
        self.assertEqual(s["object_reference_instances"], 6421)
        self.assertEqual(s["object_reference_resolved"], 6421)
        self.assertEqual(s["run_script_exports"], 153)
        self.assertEqual(s["run_script_resolved"], 152)
        self.assertEqual(s["run_script_unresolved"], 1)
        self.assertEqual(s["run_script_distinct_targets"], 49)
        self.assertEqual(s["text_occurrences"], 1108)
        self.assertEqual(s["text_distinct_table_key_pairs"], 773)
        self.assertEqual(s["text_tables"], 9)
        self.assertEqual(s["scripts_with_unknown_bp"], 10)
        self.assertEqual(s["scripts_with_unresolved_run_script"], 1)
        self.assertEqual(s["scripts_with_backward_jump"], 1)

        scripts = c["scripts"]
        self.assertEqual(len(scripts), 126)
        self.assertEqual([x["relative_path"] for x in scripts],
                         sorted(x["relative_path"] for x in scripts))
        self.assertEqual(len({x["asset_path"] for x in scripts}), 126)
        for sc in scripts:
            self.assertTrue(0 <= sc["root_export_index"] < sc["export_count"])
            self.assertEqual(sc["export_count"], len(sc["exports"]))
            self.assertEqual(sc["export_count"], 1 + sc["non_root_export_count"])
            self.assertEqual(sc["non_root_export_count"], sc["top_level_node_count"] + sc["subobject_count"])
            self.assertEqual(sc["property_count"], sum(e["property_count"] for e in sc["exports"]))
            self.assertEqual([e["position"] for e in sc["execution_order"]],
                             list(range(sc["top_level_node_count"])))
            self.assertEqual([e["export_index"] for e in sc["execution_order"]],
                             [e["export_index"] for e in sorted(
                                 (e for e in sc["exports"] if e["top_level_order"] is not None),
                                 key=lambda e: e["top_level_order"])])
            self.assertFalse(set(sc["flags"]) - {
                "contains_unknown_bp_command", "contains_unresolved_run_script", "contains_backward_jump"})

        cmds = c["command_classes"]
        conds = c["condition_classes"]
        self.assertEqual(len(cmds), 173)
        self.assertEqual(len(conds), 41)
        self.assertEqual([x["name"] for x in cmds], sorted(x["name"] for x in cmds))
        self.assertEqual([x["name"] for x in conds], sorted(x["name"] for x in conds))
        self.assertEqual(len({x["name"] for x in cmds + conds}), 214)
        self.assertTrue(all(x["kind"] == "command" for x in cmds))
        self.assertTrue(all(x["kind"] == "condition" for x in conds))
        unknown = c["unknown_command_classes"]
        self.assertEqual([x["name"] for x in unknown], UNKNOWN_NAMES)
        for u in unknown:
            self.assertFalse(u["schema_mapped"])
            self.assertEqual(u["handler_status"], "generic_unknown")
            self.assertEqual(u["serialized_property_count"], 0)
            self.assertIsNone(u["native_handler"])
            self.assertEqual(len(u["occurrences"]), u["observed_export_count"])
            self.assertEqual(u["confidence"], "bytecode_inspection_only")
        self.assertEqual([x["package"] for x in c["unused_cooked_bp_packages"]], [
            "BP_ChobiCommand_HideLetterBox.uasset",
            "BP_ChobiCommand_ShowLetterBox.uasset",
        ])
        # Unknown BP classes have zero serialized properties in the actual scripts.
        unknown_occurrences = [
            (sc["relative_path"], e)
            for sc in scripts for e in sc["exports"] if e["class_name"] in UNKNOWN_NAMES
        ]
        self.assertEqual(len(unknown_occurrences), 17)
        self.assertTrue(all(e["property_count"] == 0 for _, e in unknown_occurrences))

    def test_decoder_redecode_and_schema_hash_equivalence(self):
        inv = load_json(INVENTORY_PATH)
        schema = load_json(SCHEMA_PATH)
        oracle = load_json(DECODED_PATH)
        fresh = decoder.decode_inventory(inv, schema)
        self.assertEqual(fresh["counts"]["assets"], 126)
        self.assertEqual(fresh["counts"]["exports_total"], 6547)
        self.assertEqual(fresh["counts"]["exports_decoded"], 6547)
        self.assertEqual(fresh["counts"]["exports_failed"], 0)
        self.assertEqual(fresh["counts"]["properties_decoded"], 6541)
        self.assertEqual(fresh["counts"]["trailing_4_zero_bytes_ok"], 6547)
        self.assertEqual(fresh["counts"]["trailing_bytes_stripped"], 26188)
        self.assertEqual(fresh["errors"], [])
        self.assertEqual(fresh["counts"], oracle["counts"])
        self.assertEqual(fresh["stats"], oracle["stats"])
        self.assertEqual(oracle["errors"], [])
        fresh_by = {a["asset_path"]: a for a in fresh["assets"]}
        oracle_by = {a["asset_path"]: a for a in oracle["assets"]}
        self.assertEqual(sorted(fresh_by), sorted(oracle_by))
        for ap in sorted(fresh_by):
            self.assertIsNone(
                decoder.values_equal(fresh_by[ap], oracle_by[ap], fresh_by[ap]["event_script_relative_path"]),
                msg=ap,
            )
        # Oracle was produced with CRLF-normalized schema bytes; the LF committed schema decodes identically.
        raw = SCHEMA_PATH.read_bytes()
        self.assertEqual(oracle["source_schema_sha256"],
                         hashlib.sha256(raw.replace(b"\r\n", b"\n").replace(b"\n", b"\r\n")).hexdigest())
        self.assertEqual(hashlib.sha256(raw).hexdigest(), SCHEMA_SHA256)

    def test_unknown_command_and_run_script_evidence(self):
        c = self.catalog
        # Unknown command occurrences recomputed from decoded scripts.
        decoded = load_json(DECODED_PATH)
        found = []
        for asset in decoded["assets"]:
            rel = asset["event_script_relative_path"]
            for e in asset["exports"]:
                if e["class_name"] in UNKNOWN_NAMES:
                    found.append((rel, e["export_index"], e["name"], e["class_name"]))
                    self.assertEqual(e["properties"], [])
        expected = sorted(
            (o["script"], o["export_index"], o["name"], u["name"])
            for u in c["unknown_command_classes"] for o in u["occurrences"]
        )
        self.assertEqual(sorted(found), expected)
        self.assertEqual(len(found), 17)

        # Unresolved RunScript exact evidence (export 44 nested under outer 20).
        mt = c["missing_targets"]
        self.assertEqual(mt["run_script_export_count"], 153)
        self.assertEqual(mt["resolved_count"], 152)
        self.assertEqual(mt["unresolved_count"], 1)
        self.assertEqual(mt["distinct_target_assets"], 49)
        self.assertEqual(mt["distinct_resolved_target_assets"], 48)
        self.assertEqual(mt["sub_commands_serialized_total"], 0)
        self.assertEqual(len(mt["unresolved"]), 1)
        u = mt["unresolved"][0]
        self.assertEqual(u["script"], "Search/CS_Serach_ConfirmFinishSearch")
        self.assertEqual(u["export_index"], 44)
        self.assertEqual(u["name"], "CBS_Command_RunScript_0")
        self.assertEqual(u["outer_export_index"], 20)
        self.assertIsNone(u["top_level_order"])
        self.assertFalse(u["resolved"])
        self.assertEqual(u["target_asset_path"],
                         "/Game/Bacchus/EventScript/Event/EVENT_060/CS_EVENT_060_00")
        self.assertEqual(u["target_path"],
                         "/Game/Bacchus/EventScript/Event/EVENT_060/CS_EVENT_060_00.CS_EVENT_060_00")
        self.assertEqual(mt["similar_existing_assets"],
                         ["/Game/Bacchus/EventScript/Event/EVENT_060/CS_EVENT_060_01"])
        self.assertEqual(mt["similar_existing_asset_referenced_by"],
                         ["Event/EVENT_070/CS_EVENT_070_00"])
        self.assertEqual(mt["native_missing_target_behavior"]["confidence"],
                         "confirmed_against_decompiled_handler")
        self.assertIn("0x144484390", mt["native_missing_target_behavior"]["behavior"])
        self.assertIn("UNK_14756c310", mt["native_missing_target_behavior"]["behavior"])
        # Backward jumps exact evidence.
        self.assertEqual(c["anomalies"]["backward_jumps"], [
            {"script": "Event/EVENT_230/CS_EVENT_230_00", "export_index": 126,
             "label": "\u904b\u547d\u306e\u9078\u629e", "target_path": [{"Section": "None", "Index": 75}],
             "bBackward": True},
            {"script": "Event/EVENT_230/CS_EVENT_230_00", "export_index": 127,
             "label": "\u904b\u547d\u306e\u9078\u629e", "target_path": [{"Section": "None", "Index": 75}],
             "bBackward": True},
        ])

    def test_exe_evidence_and_defaults_summary(self):
        c = self.catalog
        ex = c["exe_evidence"]["sidecar"]
        self.assertEqual(ex["schema"], "dgps4.eventscript_exe_links/1")
        val = ex["validation"]
        self.assertEqual(val["slot84_checked"], 255)
        self.assertEqual(val["slot84_matches_handler_index"], 255)
        self.assertEqual(val["slot84_mismatches"], [])
        self.assertEqual(val["ctor_vtable_lea_matches"], 255)
        self.assertEqual(val["registration_matches_classes_json"], 255)
        p09 = val["p09_interim_comparison"]
        self.assertEqual(p09["classes_in_both"], 255)
        self.assertEqual(p09["execute_va_agree"], 249)
        self.assertEqual(p09["execute_va_differ"], 6)
        self.assertEqual(len(p09["disagreements"]), 6)
        self.assertEqual({d["name"] for d in p09["disagreements"]}, {
            "BCS_ChobiCommand_BoardFaceToCamera",
            "BCS_ChobiCommand_Dialogue",
            "BCS_ChobiCommand_DialogueNoVoice",
            "BCS_ChobiCommand_ShowOverkillBonus",
            "BCS_ChobiCommand_ShowTutorial",
            "BCS_ChobiCommand_SubLevelBase",
        })
        self.assertEqual(len(c["exe_evidence"]["vm_core"]), 13)
        self.assertEqual(c["exe_evidence"]["constructor_defaults_summary"]["classes_with_ctor_defaults"], 18)
        cmd_exe = {x["name"]: x["exe"] for x in c["command_classes"]}
        cond_exe = {x["name"]: x["exe"] for x in c["condition_classes"]}
        self.assertEqual(sum(1 for x in cmd_exe.values() if x["status"] == "native_handler"), 169)
        self.assertEqual(sum(1 for x in cmd_exe.values() if x["status"] == "no_native_handler"), 4)
        self.assertEqual(sum(1 for x in cond_exe.values() if x["status"] == "native_handler"), 41)
        for name in UNKNOWN_NAMES:
            self.assertEqual(cmd_exe[name]["status"], "no_native_handler")
        ds = c["defaults_and_omissions"]
        self.assertEqual(len(ds["native_ctor_defaults"]), 18)
        self.assertEqual(len(ds["case_studies"]), 11)
        self.assertEqual(len(ds["never_serialized_by_class"]), 210)
        self.assertEqual(len(ds["serialization_model"]), 4)
        self.assertEqual(ds["observed_literal_counts"], {
            "int_zero": 8, "float_zero": 99, "bool_false": 645,
            "empty_string": 0, "empty_list": 0,
        })
        self.assertIn("Weight", ds["ctor_correction_note"])
        self.assertIn("Wait", ds["ctor_correction_note"])
        self.assertIn("0x14448f210", ds["ctor_correction_note"])
        self.assertIn("0x14448f1b0", ds["ctor_correction_note"])
        self.assertEqual(len(ds["hide_comic_blackout_wait_true_exports"]), 4)
        ctor_fields = {
            (cc["class"], fld["property"]): fld
            for cc in ds["native_ctor_defaults"] for fld in cc["fields"]
        }
        # Enum defaults compare by ordinal; raw struct dwords are explicitly uncomparable.
        self.assertTrue(ctor_fields[("CBS_Command_Log", "Verbosity")]["default_comparison_supported"])
        self.assertEqual(ctor_fields[("CBS_Command_Log", "Verbosity")]["explicit_present_equals_default"], 0)
        self.assertTrue(ctor_fields[("CBS_Condition_ArgInt", "Op")]["default_comparison_supported"])
        self.assertEqual(ctor_fields[("CBS_Condition_ArgInt", "Op")]["explicit_present_equals_default"], 0)
        self.assertFalse(ctor_fields[("BCS_ChobiCommand_FadeOut", "Color")]["default_comparison_supported"])
        self.assertIsNone(ctor_fields[("BCS_ChobiCommand_FadeOut", "Color")]["explicit_present_equals_default"])
        self.assertTrue(all(
            fld["omission_consistent_with_ctor_default"]
            for cc in ds["native_ctor_defaults"] for fld in cc["fields"]
        ))

    def test_bp_bytecode_summary_and_switch_patterns(self):
        c = self.catalog
        unknown = {u["name"]: u for u in c["unknown_command_classes"]}
        addcoin = unknown["BP_ChobiCommand_AddCoinBattleWin_C"]["bp_package"]
        addcoin_funcs = {f["name"]: f for f in addcoin["functions"]}
        self.assertEqual(addcoin_funcs["Execute"]["int_constants"], [182])
        self.assertEqual(addcoin_funcs["Execute"]["execute_ubergraph_entry_offset"], 182)
        self.assertIn("Class'BCS_PlayerProgressSubsystem:AddCoin'",
                      addcoin_funcs["ExecuteUbergraph_BP_ChobiCommand_AddCoinBattleWin"]["calls"])
        self.assertEqual(addcoin_funcs["ExecuteUbergraph_BP_ChobiCommand_AddCoinBattleWin"]
                         ["local_virtual_calls"], ["Pop Coin UI"])
        hide = unknown["BP_ChobiCommand_HideSelectGlassGuide_C"]["bp_package"]
        hide_uber = hide["functions"][1]
        self.assertEqual(hide_uber["local_virtual_calls"], ["StartOut"])
        self.assertEqual(hide_uber["execute_ubergraph_entry_offset"], None)
        self.assertEqual(hide_uber["instance_variable_refs"], [{
            "property": "SelectGlassGuide",
            "owner": "WidgetBlueprintGeneratedClass'WB_MainGame_C'",
            "property_class": "WidgetBlueprintGeneratedClass'WB_MainGame_SelectGlassGuide_C'",
        }])
        self.assertEqual(
            [f["name"] for f in unknown["BP_ChobiCommand_HideCoinUI_C"]["bp_package"]["functions"]],
            ["Execute", "ExecuteUbergraph_BP_ChobiCommand_HideCoinUI"],
        )
        switches = c["anomalies"]["switch_case_anomalies"]
        self.assertEqual(len(switches), 10)
        by_key = {(sw["script"], sw["switch_export_index"]): sw for sw in switches}
        self.assertEqual(
            by_key[("Event/EVENT_220/CS_EVENT_220_00", 70)]["pattern"],
            "result_index_with_default",
        )
        self.assertEqual(
            by_key[("Search/CS_Search_FamTalk_Normal", 263)]["pattern"],
            "other_conditions_with_default",
        )
        self.assertFalse(by_key[("Search/CS_Search_FamTalk_Normal", 263)]
                         ["mixes_result_index_with_other_conditions"])
        for idx in (265, 266, 267, 268):
            sw = by_key[("Search/CS_Search_FamTalk_Normal", idx)]
            self.assertEqual(sw["pattern"], "mixed_result_index_and_other_conditions")
            self.assertTrue(sw["mixes_result_index_with_other_conditions"])
        for idx in (269, 270):
            sw = by_key[("Search/CS_Search_FamTalk_Normal", idx)]
            self.assertEqual(sw["pattern"], "result_index_only")
            self.assertFalse(sw["mixes_result_index_with_other_conditions"])


class CatalogNegativeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.catalog = load_json(CATALOG_PATH)
        cls.markdown = DOCS_PATH.read_text(encoding="utf-8")

    def _expect_failure(self, mutate_catalog=None, markdown_override=None, needle=None):
        cat = copy.deepcopy(self.catalog)
        if mutate_catalog is not None:
            mutate_catalog(cat)
        v = vec.validate_repo(REPO_ROOT, catalog_override=cat, markdown_override=markdown_override)
        self.assertTrue(v.failures, msg="expected validation failures")
        if needle is not None:
            joined = "\n".join(v.failures)
            self.assertIn(needle, joined)
        return v

    def test_corrupt_summary_count(self):
        v = self._expect_failure(lambda c: c["summary"].__setitem__("scripts", 125), needle="catalog.summary")
        self.assertNotIn("markdown", "\n".join(v.failures))

    def test_corrupt_script_and_flag_failing_script_output(self):
        v = self._expect_failure(lambda c: c["scripts"][0].__setitem__("export_count", 43),
                                 needle="script Battle/CS_Battle_Bottle_Cancel.export_count")
        text = v.render_text()
        self.assertTrue(text.startswith("FAIL EventScript catalog validation"))
        self.assertIn("FAILED scripts: 1", text)
        self.assertIn("FAIL script=Battle/CS_Battle_Bottle_Cancel", text)

        v2 = self._expect_failure(lambda c: c["scripts"][0]["flags"].append("bogus_flag"),
                                  needle="script Battle/CS_Battle_Bottle_Cancel.flags")
        self.assertIn("FAILED scripts: 1", v2.render_text())

    def test_remove_script(self):
        v = self._expect_failure(lambda c: c["scripts"].pop(0), needle="catalog.scripts length")
        joined = "\n".join(v.failures)
        self.assertIn("catalog.scripts missing Battle/CS_Battle_Bottle_Cancel", joined)
        self.assertTrue(v.render_text().startswith("FAIL"))

    def test_corrupt_class_observations_and_unknown(self):
        def mutate_obs(c):
            c["command_classes"][0]["observed"]["export_count"] = 99
        self._expect_failure(mutate_obs, needle="command_classes[BCS_ChobiCommand_AcceptDialogue].observed")

        def mutate_unknown(c):
            c["unknown_command_classes"][0]["observed_export_count"] = 0
        self._expect_failure(mutate_unknown,
                             needle="unknown_command_classes[BP_ChobiCommand_AddCoinBattleWin_C].observed_export_count")

        def mutate_unknown_count(c):
            c["anomalies"]["unknown_bp_command_exports"] = 16
        self._expect_failure(mutate_unknown_count, needle="catalog.anomalies")

        def mutate_unknown_schema(c):
            c["unknown_command_classes"][0]["schema_mapped"] = True
        self._expect_failure(mutate_unknown_schema,
                             needle="unknown_command_classes[BP_ChobiCommand_AddCoinBattleWin_C].schema_mapped")

    def test_corrupt_references_missing_target_and_anomalies(self):
        def mutate_refs(c):
            c["references"]["total_reference_instances"] = 0
        self._expect_failure(mutate_refs, needle="catalog.references")

        def mutate_missing(c):
            c["missing_targets"]["unresolved_count"] = 0
        self._expect_failure(mutate_missing, needle="catalog.missing_targets")

        def mutate_unresolved_script(c):
            c["scripts"][0]["unresolved"] = []
        # Unknown extra field on a script entry is rejected too.
        self._expect_failure(mutate_unresolved_script, needle="unexpected fields")

        def mutate_backward(c):
            c["anomalies"]["backward_jumps"] = []
        self._expect_failure(mutate_backward, needle="catalog.anomalies")

        def mutate_switch(c):
            c["anomalies"]["switch_case_anomalies"][0]["case_count"] = 1
        self._expect_failure(mutate_switch, needle="catalog.anomalies")

    def test_corrupt_schema_or_bp_summary(self):
        def mutate_class_schema(c):
            c["command_classes"][0]["schema"]["properties"][0]["type"]["kind"] = "BogusProperty"
        self._expect_failure(mutate_class_schema, needle="command_classes[BCS_ChobiCommand_AcceptDialogue].schema")

        def mutate_bp(c):
            c["unknown_command_classes"][0]["bp_package"]["function_count"] = 1
        self._expect_failure(mutate_bp,
                             needle="unknown_command_classes[BP_ChobiCommand_AddCoinBattleWin_C].bp_package")

        def mutate_unknown_missing(c):
            c["unknown_command_classes"].pop(0)
        self._expect_failure(mutate_unknown_missing, needle="catalog unknown_command_classes length")

    def test_corrupt_markdown(self):
        old = "| 1 | `Battle/CS_Battle_Bottle_Cancel` | Battle | 42 |"
        new = "| 1 | `Battle/CS_Battle_Bottle_Cancel` | Battle | 43 |"
        self.assertIn(old, self.markdown)
        bad_md = self.markdown.replace(old, new, 1)
        v = vec.validate_repo(REPO_ROOT, markdown_override=bad_md)
        self.assertIn("markdown script row 1 mismatch", "\n".join(v.failures))

        bad_md2 = self.markdown.replace("### `BP_ChobiCommand_HideCoinUI_C`", "### `BP_Wrong_C`", 1)
        v2 = vec.validate_repo(REPO_ROOT, markdown_override=bad_md2)
        self.assertIn("markdown unknown BP heading missing for BP_ChobiCommand_HideCoinUI_C",
                      "\n".join(v2.failures))
        # A missing section is reported too.
        bad_md3 = self.markdown.replace("## Validation", "## Not Validation", 1)
        v3 = vec.validate_repo(REPO_ROOT, markdown_override=bad_md3)
        self.assertIn("markdown missing section '## Validation'", "\n".join(v3.failures))

    def test_missing_and_malformed_artifacts_exit_2(self):
        with tempfile.TemporaryDirectory(prefix="p54-missing-") as td:
            root = Path(td)
            # Copy only the catalog; the docs artifact is absent.
            cat_path = root / vec.PATHS["catalog"]
            cat_path.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(CATALOG_PATH, cat_path)
            code, out, err = run_validator_main(["--repo", str(root)])
            self.assertEqual(code, 2)
            self.assertIn("ERROR missing/unreadable required artifact", out)
            self.assertEqual(err, "")

        with tempfile.TemporaryDirectory(prefix="p54-malformed-") as td:
            root = Path(td)
            copy_artifacts(root)
            (root / vec.PATHS["schema"]).write_text("{not valid json", encoding="utf-8")
            code, out, err = run_validator_main(["--repo", str(root)])
            self.assertEqual(code, 2)
            self.assertIn("ERROR malformed JSON artifact", out)
            code, out, err = run_validator_main(["--repo", str(root), "--json"])
            self.assertEqual(code, 2)
            payload = json.loads(out)
            self.assertFalse(payload["ok"])
            self.assertIn("artifact_error", payload)

    def test_cli_exit_1_on_corrupted_catalog(self):
        with tempfile.TemporaryDirectory(prefix="p54-corrupt-") as td:
            root = Path(td)
            copy_artifacts(root)
            cat_path = root / vec.PATHS["catalog"]
            cat = json.loads(cat_path.read_text(encoding="utf-8"))
            cat["summary"]["exports_total"] = 0
            cat_path.write_text(json.dumps(cat, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
            code, out, err = run_validator_main(["--repo", str(root)])
            self.assertEqual(code, 1)
            self.assertTrue(out.startswith("FAIL EventScript catalog validation"))
            self.assertIn("catalog.summary", out)
            self.assertIn("FAILURES (", out)
            self.assertEqual(err, "")
            code, out, err = run_validator_main(["--repo", str(root), "--json"])
            self.assertEqual(code, 1)
            payload = json.loads(out)
            self.assertFalse(payload["ok"])
            self.assertTrue(any("catalog.summary" in f for f in payload["failures"]))

    def test_bad_usage_exit_2(self):
        with contextlib.redirect_stderr(io.StringIO()), contextlib.redirect_stdout(io.StringIO()):
            with self.assertRaises(SystemExit) as cm:
                vec.main(["--not-a-real-flag"])
        self.assertEqual(cm.exception.code, 2)


if __name__ == "__main__":
    unittest.main()
