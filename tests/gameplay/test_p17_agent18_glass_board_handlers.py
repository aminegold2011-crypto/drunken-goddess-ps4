#!/usr/bin/env python3
"""Unittest suite for task p17 (agent-18 helper slice): 9 recovered glass/board
BCS_ChobiCommand_* handlers.

Validates the generated artifacts against each other and re-runs the
shipping-exe probe in `--check` mode (266 exe-derived checks + byte-exact
regeneration of both files):

  analysis/gameplay/p17_agent18_glass_board_handlers.json  (9-class manifest)
  tests/vectors/p17_agent18_glass_board_vectors.json       (105 oracle vectors)

The C++ implementation in src/story/src/recovered_bcs_glass_board_handlers.cpp
is replayed against the same vectors by
tests/event_runtime/test_p17_agent18_glass_board_handlers.cpp.

Run from the repository root:
  python -m unittest tests.gameplay.test_p17_agent18_glass_board_handlers -v
"""
from __future__ import annotations

import hashlib
import json
import struct
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
MANIFEST_PATH = ROOT / "analysis/gameplay/p17_agent18_glass_board_handlers.json"
VECTORS_PATH = ROOT / "tests/vectors/p17_agent18_glass_board_vectors.json"
PROBE_PATH = ROOT / "tools/gameplay/p17_agent18_glass_board_probe.py"

MODELED_SHORT = {
    "AddGlass", "ArrangeGlassesSymmetric", "BreakAllGlasses",
    "CountUpFamAlcoholMax", "HideBoard", "RemoveAllGlasses", "SetGlassLabel",
    "ShowBoard", "ShowBoardPlayerAlcoholMaxPreview",
}

EXE_SHA256 = (
    "9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082"
)
MANIFEST_SHA256 = (
    "f86a238f71f5375bfc153cfc5741fdb540cfe5224748b145c15425df2c6208fe"
)
VECTORS_SHA256 = (
    "38c36a023974148ca4176882121322b2a42f550efe1c1a1fb4ae7ef944709ac4"
)


def load(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def parse_int(value) -> int:
    if isinstance(value, str):
        return int(value, 16) if value.lower().startswith("0x") else int(value, 10)
    return int(value)


def apply_cmd_field(data: bytearray, field) -> None:
    off = int(field["offset"], 16)
    kind = field["kind"]
    if kind == "u8":
        data[off] = int(field["value"]) & 0xFF
    elif kind == "i32":
        data[off:off + 4] = struct.pack("<I", int(field["value"]) & 0xFFFFFFFF)
    elif kind == "u64":
        data[off:off + 8] = struct.pack(
            "<Q", parse_int(field["value"]) & 0xFFFFFFFFFFFFFFFF)
    elif kind == "f32":
        data[off:off + 4] = struct.pack("<I", parse_int(field["bits"]) & 0xFFFFFFFF)
    else:
        raise AssertionError("unknown field kind %r" % kind)


def apply_cmd_write(data: bytearray, write) -> None:
    off = int(write["offset"], 16)
    kind = write["kind"]
    raw = parse_int(write["value"])
    if kind == "u8":
        data[off] = raw & 0xFF
    elif kind in ("u32", "i32"):
        data[off:off + 4] = struct.pack("<I", raw & 0xFFFFFFFF)
    elif kind in ("u64", "f64"):
        data[off:off + 8] = struct.pack("<Q", raw & 0xFFFFFFFFFFFFFFFF)
    else:
        raise AssertionError("unknown write kind %r" % kind)


class P17Agent18GlassBoardTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.manifest = load(MANIFEST_PATH)
        cls.vectors_doc = load(VECTORS_PATH)
        cls.handlers = cls.manifest["handlers"]
        cls.by_class = {h["class"]: h for h in cls.handlers}
        cls.vectors = cls.vectors_doc["vectors"]

    def test_manifest_scope_and_counts(self):
        m = self.manifest
        self.assertEqual(m["schema"], "p17_agent18_glass_board_handlers/v1")
        self.assertEqual(m["task"], "p17")
        self.assertEqual(m["agent"], 18)
        scope = m["scope"]
        self.assertEqual(scope["bcs_chobi_command_total"], 157)
        self.assertEqual(scope["modeled"], 9)
        self.assertEqual(scope["ctored"], 9)
        self.assertEqual(len(scope["classes"]), 9)
        self.assertEqual(len(self.handlers), 9)
        self.assertEqual(len(self.by_class), 9)
        self.assertEqual(
            {h["short_name"] for h in self.handlers}, MODELED_SHORT)
        self.assertTrue(all(h["modeled"] for h in self.handlers))
        self.assertEqual(m["source_exe"]["sha256"], EXE_SHA256)
        self.assertEqual(m["source_dossier"]["sha256"],
                         sha256_file(ROOT / "analysis/gameplay/eventscript_vm_recovered.json"))
        self.assertEqual(m["verification"]["failures"], 0)
        self.assertGreaterEqual(m["verification"]["checks_run"], 266)
        self.assertEqual(m["source_dossier"]["path"],
                         "analysis/gameplay/eventscript_vm_recovered.json")

    def test_modeled_entry_contract(self):
        required = (
            "short_name", "semantics_id", "execute_va", "execute_size",
            "p09_execute_size", "p09_size_matches_cfg", "ctor_va",
            "ctor_defaults", "return_contract", "summary", "command_fields",
            "host_fields", "struct_fields", "direct_calls", "virtual_slots",
            "global_accesses", "strings", "immediates", "instruction_count",
            "pdata_first_fragment", "pdata_contiguous_group_end",
        )
        for h in self.handlers:
            for key in required:
                self.assertIn(key, h, f"{h['class']} missing {key}")
            self.assertIn(h["return_contract"],
                          ("constant_false", "conditional_yield"))
            self.assertTrue(h["semantics_id"])
            self.assertTrue(h["short_name"])
            self.assertTrue(h["execute_va"].startswith("0x"))
            self.assertGreater(h["execute_size"], 0)
            self.assertTrue(h["ctor_va"].startswith("0x"))
            # CFG size equals the p09 dossier size for every modeled handler.
            self.assertTrue(h["p09_size_matches_cfg"], h["class"])
            self.assertEqual(h["execute_size"], h["p09_execute_size"])
            self.assertGreater(h["instruction_count"], 0)
            for field in h["command_fields"] + h["host_fields"]:
                self.assertGreaterEqual(int(field, 16), 0)
            for item in h["ctor_defaults"]:
                off = int(item["offset"], 16)
                self.assertGreaterEqual(off, 0x98)
                self.assertEqual(len(item["hex"]) % 2, 0)
                self.assertGreater(len(item["hex"]), 0)
            self.assertGreater(len(h["direct_calls"]), 0)
            for call in h["direct_calls"]:
                self.assertTrue(call.startswith("0x"))
            # Recorded direct calls preserve execution-address order with
            # duplicates kept (e.g. 0x142e45f70 twice in CountUpFamAlcoholMax).
            self.assertNotEqual(h["direct_calls"], sorted(h["direct_calls"]),
                                h["class"])
        self.assertEqual(len({h["execute_va"] for h in self.handlers}), 9)
        self.assertEqual(len({h["ctor_va"] for h in self.handlers}), 9)

    def test_conditional_yield_handlers(self):
        yields = {h["short_name"] for h in self.handlers
                  if h["return_contract"] == "conditional_yield"}
        self.assertEqual(yields, {"CountUpFamAlcoholMax",
                                  "ShowBoardPlayerAlcoholMaxPreview"})
        for h in self.handlers:
            ga = h["global_accesses"]
            self.assertEqual(ga["retain_gate_0x1489189c0"],
                             h["short_name"] in {
                                 "ArrangeGlassesSymmetric", "BreakAllGlasses",
                                 "CountUpFamAlcoholMax", "RemoveAllGlasses",
                                 "SetGlassLabel",
                                 "ShowBoardPlayerAlcoholMaxPreview"})
            self.assertEqual(ga["weak_lookup_0x14891bb00_0x14891bb08"],
                             h["short_name"] in {
                                 "ArrangeGlassesSymmetric", "BreakAllGlasses",
                                 "RemoveAllGlasses", "SetGlassLabel"})

    def test_ascii_board_fname_strings(self):
        hide = self.by_class["BCS_ChobiCommand_HideBoard"]
        show = self.by_class["BCS_ChobiCommand_ShowBoard"]
        self.assertEqual(hide["strings"],
                         [{"va": "0x1478445c0", "text": "ChobiHideBoard"}])
        self.assertEqual(show["strings"],
                         [{"va": "0x1478447e0", "text": "ChobiShowBoard"}])
        self.assertIn("0xe", hide["immediates"])
        self.assertIn("0xe", show["immediates"])

    def test_p09_schema_discrepancies(self):
        discrepancies = self.manifest["p09_schema_discrepancies"]
        self.assertEqual(len(discrepancies), 2)
        by_class = {d["class"]: d for d in discrepancies}
        self.assertEqual(set(by_class), {
            "BCS_ChobiCommand_BreakAllGlasses",
            "BCS_ChobiCommand_CountUpFamAlcoholMax",
        })
        self.assertEqual(by_class["BCS_ChobiCommand_BreakAllGlasses"]["property"],
                         "Scale")
        self.assertEqual(by_class["BCS_ChobiCommand_BreakAllGlasses"]["p09_schema_offset"],
                         "0xb8")
        self.assertEqual(by_class["BCS_ChobiCommand_BreakAllGlasses"]["exe_offset"],
                         "0xc0")
        self.assertEqual(by_class["BCS_ChobiCommand_CountUpFamAlcoholMax"]["property"],
                         "ResolvedStepSound")
        self.assertEqual(by_class["BCS_ChobiCommand_CountUpFamAlcoholMax"]["p09_schema_offset"],
                         "0xb8")
        self.assertEqual(by_class["BCS_ChobiCommand_CountUpFamAlcoholMax"]["exe_offset"],
                         "0xd0")
        break_h = self.by_class["BCS_ChobiCommand_BreakAllGlasses"]
        count_h = self.by_class["BCS_ChobiCommand_CountUpFamAlcoholMax"]
        self.assertIn("0xc0", break_h["command_fields"])
        # 0xb8 is the Vector.z double (Offset.z), not the float Scale.
        self.assertIn("0xb8", break_h["command_fields"])
        self.assertIn("0xd0", count_h["command_fields"])

    def test_host_contract_documented(self):
        hc = self.manifest["host_contract"]
        for key in ("summary", "special_call_returns", "special_call_notes",
                    "retain_gate", "weak_object_valid", "memory_model",
                    "unmodeled", "trace_formats", "invariants"):
            self.assertIn(key, hc)
        self.assertIn("0x144e17910", hc["special_call_notes"])
        self.assertIn("0x144d697b0", hc["special_call_notes"])
        self.assertEqual(hc["special_call_returns"]["0x144e09f50"], "glass")
        self.assertGreaterEqual(len(hc["unmodeled"]), 3)
        self.assertGreaterEqual(len(hc["trace_formats"]), 10)

    def test_vectors_metadata_and_coverage(self):
        doc = self.vectors_doc
        self.assertEqual(doc["schema"], "p17_agent18_glass_board_vectors/v1")
        self.assertEqual(doc["task"], "p17")
        self.assertEqual(doc["agent"], 18)
        self.assertEqual(doc["handler_count"], 9)
        self.assertEqual(doc["count"], len(self.vectors))
        self.assertEqual(len(self.vectors), 105)
        ids = [v["id"] for v in self.vectors]
        self.assertEqual(len(set(ids)), len(ids))
        self.assertEqual(ids, sorted(ids))
        counts = {}
        for v in self.vectors:
            self.assertEqual(v["class"], "BCS_ChobiCommand_" + v["handler"])
            entry = self.by_class[v["class"]]
            self.assertTrue(entry["modeled"])
            self.assertEqual(v["handler"], entry["short_name"])
            self.assertIsInstance(v["expect"]["yield"], bool)
            self.assertIsInstance(v["expect"]["trace"], list)
            self.assertGreater(len(v["expect"]["trace"]), 0, v["id"])
            self.assertEqual(len(v["expect"]["cmd_hex"]), 0x120 * 2)
            self.assertIsInstance(v["expect"]["cmd_writes"], list)
            counts[v["handler"]] = counts.get(v["handler"], 0) + 1
            for field in v["cmd_fields"]:
                self.assertIn(field["kind"], ("u8", "i32", "u64", "f32"))
                self.assertGreaterEqual(int(field["offset"], 16), 0x98)
            if v["expect"]["yield"]:
                self.assertIn(v["handler"], ("CountUpFamAlcoholMax",
                                             "ShowBoardPlayerAlcoholMaxPreview"))
                trace = v["expect"]["trace"]
                self.assertTrue(trace[-2].startswith("call 0x144d563d0 [cmd] ->"))
                self.assertTrue(trace[-1].startswith(("call 0x144d69830 [cmd] ->",
                                                      "call 0x144d71960 [cmd] ->")))
        self.assertEqual(set(counts), MODELED_SHORT)
        for handler, count in counts.items():
            self.assertGreaterEqual(count, 2, handler)

    def test_cmd_writes_reconstruct_cmd_hex(self):
        for v in self.vectors:
            data = bytearray(0x120)
            for field in v["cmd_fields"]:
                apply_cmd_field(data, field)
            for write in v["expect"]["cmd_writes"]:
                apply_cmd_write(data, write)
            self.assertEqual(data.hex(), v["expect"]["cmd_hex"], v["id"])
            # cmd_writes offsets are all inside the command and >= 0x98 for
            # direct field writes (cmd+d0..d4 etc are all >= 0x98).
            for write in v["expect"]["cmd_writes"]:
                self.assertGreaterEqual(int(write["offset"], 16), 0x98, v["id"])
                self.assertIn(write["kind"], ("u8", "u32", "i32", "u64", "f64"))

    def test_required_branch_vectors_exist(self):
        ids = {v["id"] for v in self.vectors}
        required = {
            "AddGlass__root_null", "AddGlass__save_null", "AddGlass__ui_null",
            "AddGlass__glass_null", "AddGlass__selector_0",
            "AddGlass__selector_1_placed2", "AddGlass__selector_1_placed_null",
            "AddGlass__selector_2_placed2", "AddGlass__selector_2_placed_null",
            "AddGlass__unknown_selector_3", "AddGlass__unknown_selector_255",
            "BreakAllGlasses__root_null", "BreakAllGlasses__ui_null",
            "BreakAllGlasses__board_null", "BreakAllGlasses__world_null",
            "BreakAllGlasses__weak_invalid_board",
            "BreakAllGlasses__effect_null",
            "BreakAllGlasses__validation_index_gt_limit",
            "BreakAllGlasses__validation_array_mismatch",
            "BreakAllGlasses__count_zero",
            "BreakAllGlasses__glass_comp_null_spawned",
            "BreakAllGlasses__glass_comp_cache_null",
            "BreakAllGlasses__glass_comp_cache_match",
            "BreakAllGlasses__glass_comp_cache_mismatch",
            "BreakAllGlasses__glass_comp_cache_nan",
            "BreakAllGlasses__spawned_null", "BreakAllGlasses__mixed_snapshot",
            "BreakAllGlasses__snapshot_null_edge",
            "CountUpFamAlcoholMax__world_null_ctx_null",
            "CountUpFamAlcoholMax__scene_null",
            "CountUpFamAlcoholMax__holder_null_scene_min",
            "CountUpFamAlcoholMax__target_null",
            "CountUpFamAlcoholMax__scene_min_neg1",
            "CountUpFamAlcoholMax__min_eq_max",
            "CountUpFamAlcoholMax__min_gt_max",
            "CountUpFamAlcoholMax__success_step_effect_gate_true",
            "CountUpFamAlcoholMax__success_step_effect_gate_false",
            "CountUpFamAlcoholMax__root_flag_cancel",
            "RemoveAllGlasses__gate_true_board_null",
            "RemoveAllGlasses__gate_false_board_null",
            "RemoveAllGlasses__gate_true_weak_invalid",
            "RemoveAllGlasses__mixed_snapshot",
            "RemoveAllGlasses__snapshot_null_edge",
            "SetGlassLabel__gate_true_weak_invalid",
            "SetGlassLabel__count_zero", "SetGlassLabel__multi_mixed",
            "SetGlassLabel__negative_drink_id",
            "HideBoard__ok", "HideBoard__inner_false",
            "ShowBoard__ok", "ShowBoard__inner_false",
            "ShowBoardPlayerAlcoholMaxPreview__preview_not_ok",
            "ShowBoardPlayerAlcoholMaxPreview__min_eq_max",
            "ShowBoardPlayerAlcoholMaxPreview__root_flag_cancel",
            "ShowBoardPlayerAlcoholMaxPreview__duration_zero",
            "ShowBoardPlayerAlcoholMaxPreview__duration_nan_success",
            "ShowBoardPlayerAlcoholMaxPreview__success_step_effect_gate_true",
            "ShowBoardPlayerAlcoholMaxPreview__success_step_effect_gate_false",
            "ShowBoardPlayerAlcoholMaxPreview__step_validation_fail",
        }
        self.assertTrue(required <= ids, sorted(required - ids))
        yield_true = {v["id"] for v in self.vectors if v["expect"]["yield"]}
        yield_handlers = {v["handler"] for v in self.vectors
                          if v["expect"]["yield"]}
        self.assertEqual(yield_handlers, {"CountUpFamAlcoholMax",
                                          "ShowBoardPlayerAlcoholMaxPreview"})
        self.assertIn("CountUpFamAlcoholMax__success_step_effect_gate_true",
                      yield_true)
        self.assertIn(
            "ShowBoardPlayerAlcoholMaxPreview__success_step_effect_gate_true",
            yield_true)
        self.assertNotIn("CountUpFamAlcoholMax__root_flag_cancel", yield_true)
        self.assertNotIn(
            "ShowBoardPlayerAlcoholMaxPreview__root_flag_cancel", yield_true)
        self.assertNotIn("ShowBoardPlayerAlcoholMaxPreview__min_eq_max",
                         yield_true)
        self.assertNotIn("ShowBoardPlayerAlcoholMaxPreview__preview_not_ok",
                         yield_true)

    def test_ctor_default_vectors_exist_for_all_handlers(self):
        ids = {v["id"] for v in self.vectors}
        mapped = {
            "AddGlass__ctor_defaults", "ArrangeGlassesSymmetric__ok_default",
            "BreakAllGlasses__ctor_defaults_spawn",
            "CountUpFamAlcoholMax__ctor_defaults", "HideBoard__ctor_defaults",
            "RemoveAllGlasses__ctor_defaults", "SetGlassLabel__ctor_defaults",
            "ShowBoard__ctor_defaults",
            "ShowBoardPlayerAlcoholMaxPreview__ctor_defaults",
        }
        self.assertTrue(mapped <= ids, sorted(mapped - ids))
        covered = set()
        for vid in mapped:
            v = next(x for x in self.vectors if x["id"] == vid)
            covered.add(v["handler"])
        self.assertEqual(covered, MODELED_SHORT)

    def test_probe_check_regenerates_byte_exact(self):
        proc = subprocess.run(
            [sys.executable, str(PROBE_PATH), "--check"],
            cwd=str(ROOT), capture_output=True, text=True, timeout=300,
        )
        self.assertEqual(proc.returncode, 0, proc.stdout + "\n" + proc.stderr)
        self.assertIn("failures=0", proc.stdout)
        self.assertIn("checks=266 failures=0 handlers=9 vectors=105",
                      proc.stdout)
        for line in proc.stdout.splitlines():
            if line.startswith("OK "):
                self.assertIn("sha256 ", line)
        self.assertEqual(sha256_file(MANIFEST_PATH), MANIFEST_SHA256)
        self.assertEqual(sha256_file(VECTORS_PATH), VECTORS_SHA256)


if __name__ == "__main__":
    unittest.main()
