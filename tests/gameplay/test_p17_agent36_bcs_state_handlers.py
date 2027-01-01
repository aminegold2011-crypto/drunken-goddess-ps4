#!/usr/bin/env python3
"""Unittest suite for task p17 (agent-36 slice): 33 recovered BCS state handlers.

Validates the two generated artifacts against each other and re-runs the
shipping-exe probe in `--check` mode (861 exe-derived checks + byte-exact
regeneration of both files):

  analysis/gameplay/p17_agent36_bcs_state_handlers.json  (128-class catalog)
  tests/vectors/p17_agent36_bcs_state_vectors.json       (146 oracle vectors)

The C++ implementation in src/story/src/recovered_bcs_state_handlers.cpp is
replayed against the same vectors by
tests/event_runtime/test_p17_agent36_bcs_state_handlers.cpp.

Run from the repository root:
  python -m unittest tests.gameplay.test_p17_agent36_bcs_state_handlers -v
"""
from __future__ import annotations

import hashlib
import json
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
MANIFEST_PATH = ROOT / "analysis/gameplay/p17_agent36_bcs_state_handlers.json"
VECTORS_PATH = ROOT / "tests/vectors/p17_agent36_bcs_state_vectors.json"
PROBE_PATH = ROOT / "tools/gameplay/p17_agent36_bcs_state_probe.py"

# Agent-39's delivered 29 wait/dialogue/external handlers are outside this slice.
AGENT39_COVERED = {
    "AcceptDialogue", "ChoiceDialogue", "Dialogue", "DialogueNoVoice",
    "FadeIn", "FadeOut", "PlayBGM", "PlayFamAnim", "PlayFamAnimKeepCamera",
    "PlayFamAnimNoVoice", "PlaySE", "PlaySearchFamAnim", "SetBGMVolume",
    "StartMainGame", "StartSearchMode", "StopBGM", "StopSE",
    "VoiceSyncDialogue", "WaitCameraFade", "WaitChoice", "WaitChoiceWithHelp",
    "WaitConfirm", "WaitEvent", "WaitFullscreenMovie", "WaitMovieTime",
    "WaitNext", "WaitPickKeyItems", "WaitScriptTime", "WaitSelectGlass",
}


def load(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


class P17Agent36BcsStateTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.manifest = load(MANIFEST_PATH)
        cls.vectors_doc = load(VECTORS_PATH)
        cls.handlers = cls.manifest["handlers"]
        cls.by_class = {h["class"]: h for h in cls.handlers}
        cls.modeled = [h for h in cls.handlers if h["modeled"]]
        cls.catalog_only = [h for h in cls.handlers if not h["modeled"]]
        cls.vectors = cls.vectors_doc["vectors"]

    def test_manifest_scope_and_counts(self):
        m = self.manifest
        self.assertEqual(m["schema"], "p17_agent36_bcs_state_handlers/v1")
        self.assertEqual(m["task"], "p17")
        self.assertEqual(m["agent"], 36)
        scope = m["scope"]
        self.assertEqual(scope["bcs_chobi_command_total"], 157)
        self.assertEqual(scope["agent39_delivered"], 29)
        self.assertEqual(scope["remaining_after_agent39"], 128)
        self.assertEqual(scope["modeled"], 33)
        self.assertEqual(scope["catalog_only"], 95)
        self.assertEqual(scope["remaining_after_agent39"],
                         scope["modeled"] + scope["catalog_only"])
        self.assertEqual(len(self.handlers), 128)
        self.assertEqual(len(self.by_class), 128)
        self.assertEqual(len(self.modeled), 33)
        self.assertEqual(len(self.catalog_only), 95)
        self.assertEqual(m["source_exe"]["sha256"],
                         "9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082")
        self.assertEqual(m["source_dossier"]["sha256"],
                         "c12451a6f23266ac68e058e393e118b43916abac222693e89b5c2d08f0d66642")
        self.assertEqual(m["verification"]["failures"], 0)
        self.assertGreaterEqual(m["verification"]["checks_run"], 861)

    def test_catalog_classes_disjoint_from_agent39(self):
        names = {h["class"] for h in self.handlers}
        prefix = "BCS_ChobiCommand_"
        for name in names:
            self.assertTrue(name.startswith(prefix), name)
            self.assertNotIn(name[len(prefix):], AGENT39_COVERED)
        # The 29 agent-39 handlers plus our 128 catalog entries must be 157
        # distinct classes in the p09 recovered BCS catalog.
        dossier = load(ROOT / "analysis/gameplay/eventscript_vm_recovered.json")
        self.assertEqual(sha256_file(ROOT / "analysis/gameplay/eventscript_vm_recovered.json"),
                         self.manifest["source_dossier"]["sha256"])
        commands = dossier.get("commands") or dossier.get("classes") or []
        if isinstance(commands, list):
            dossier_classes = {c.get("class") or c.get("name") for c in commands}
            bcs = {c for c in dossier_classes
                   if isinstance(c, str) and c.startswith(prefix)}
            if bcs:
                self.assertEqual(len(bcs), 157)
                self.assertEqual(bcs, names | {prefix + n for n in AGENT39_COVERED})

    def test_modeled_entry_contract(self):
        required = ("short_name", "semantics_id", "execute_va", "execute_size",
                    "ctor_va", "ctor_defaults", "return_contract", "summary",
                    "command_fields", "direct_calls", "virtual_slots", "strings")
        for h in self.modeled:
            for key in required:
                self.assertIn(key, h, f"{h['class']} missing {key}")
            self.assertIn(h["return_contract"],
                          ("constant_false", "conditional_yield", "dynamic_bool"))
            self.assertTrue(h["semantics_id"])
            self.assertTrue(h["short_name"])
            self.assertTrue(h["execute_va"].startswith("0x"))
            self.assertGreater(h["execute_size"], 0)
            self.assertTrue(h["ctor_va"].startswith("0x"))
            self.assertIn("execute_size_basis", h)
            self.assertIn("pdata_first_fragment", h)
            for field in h["command_fields"]:
                self.assertGreaterEqual(int(field, 16), 0x98)
            for item in h["ctor_defaults"]:
                off = int(item["offset"], 16)
                self.assertGreaterEqual(off, 0x98)
                self.assertEqual(len(item["hex"]) % 2, 0)
        self.assertEqual(len({h["class"] for h in self.modeled}), 33)
        self.assertEqual(len({h["execute_va"] for h in self.modeled}), 33)
        self.assertEqual(len({h["ctor_va"] for h in self.modeled}), 33)

    def test_catalog_only_entries_are_not_faked(self):
        for h in self.catalog_only:
            self.assertIsNone(h["return_contract"])
            self.assertIsNone(h["semantics_id"])
            self.assertEqual(h["summary"], "catalog_only: catalogued from p09 "
                                           "dossier and PE; Execute body not "
                                           "modeled in this slice")
            self.assertTrue(h["execute_va"].startswith("0x"))
            self.assertGreater(h["execute_size"], 0)
            self.assertTrue(h["cfg_extent_verified"])
            self.assertEqual(h["execute_size_basis"],
                             "CFG reachable extent from entry")

    def test_p09_size_corrections(self):
        corrections = self.manifest["p09_size_corrections"]
        self.assertEqual(len(corrections), 6)
        for c in corrections:
            entry = self.by_class[c["class"]]
            self.assertEqual(entry["execute_size"], c["verified_execute_size"])
            self.assertEqual(entry["p09_execute_size"], c["p09_execute_size"])
            self.assertNotEqual(c["p09_execute_size"], c["verified_execute_size"])
            self.assertFalse(entry["p09_size_matches_cfg"])
            self.assertLess(c["verified_execute_size"], c["p09_execute_size"])

    def test_vectors_metadata_and_coverage(self):
        doc = self.vectors_doc
        self.assertEqual(doc["schema"], "p17_agent36_bcs_state_vectors/v1")
        self.assertEqual(doc["task"], "p17")
        self.assertEqual(doc["agent"], 36)
        self.assertEqual(doc["handler_count"], 33)
        self.assertEqual(doc["count"], len(self.vectors))
        self.assertEqual(len(self.vectors), 146)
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
            # Only early-exit paths (LockInput with seconds <= 0) have no host
            # calls at all; every other vector must exercise at least one call.
            if not v["expect"]["trace"]:
                self.assertIn(v["id"], ("LockInput__seconds_zero",
                                        "LockInput__seconds_negative"))
            counts[v["handler"]] = counts.get(v["handler"], 0) + 1
            for field in v["cmd_fields"]:
                self.assertIn(field["kind"], ("u8", "i32", "u64", "f32"))
                self.assertGreaterEqual(int(field["offset"], 16), 0x98)
            if v["expect"]["yield"] and v["handler"] == "StartComicNoSkip":
                self.assertTrue(v["expect"]["trace"][0].startswith(
                    "call 0x144d8be60 [cmd] -> 0x"))
                self.assertFalse(v["expect"]["trace"][0].endswith("-> 0x0"))
            elif v["expect"]["yield"]:
                self.assertIn("call 0x144d563d0 [cmd] ->",
                              v["expect"]["trace"][-1])
        self.assertEqual(set(counts), {h["short_name"] for h in self.modeled})
        for handler, count in counts.items():
            self.assertGreaterEqual(count, 2, handler)

    def test_missing_target_and_yield_vectors_exist(self):
        ids = {v["id"] for v in self.vectors}
        required = {
            "AddCoin__overflow_boundary",
            "AddCoin__underflow_boundary",
            "AddCoin__i32_min_plus_max",
            "LockInput__seconds_nan",
            "LockInput__seconds_zero",
            "SetCameraFOV__fov_nan_clamped",
            "SetCameraFOV__weak_false",
            "SetCameraFOV__target_null",
            "ResetDepthOfField__wait_ok",
            "ResetDepthOfField__weak_false",
            "ResetDepthOfField__target_null",
            "ResetScreenDark__wait_ok",
            "ResetVignette__wait_ok",
            "SetScreenDark__wait_ok",
            "SetVignette__wait_ok",
            "StartComicNoSkip__yield_true",
            "StartComicNoSkip__yield_false",
            "UseBarDrink__ui_c8_blocked",
            "UseBarDrink__ui_212_blocked",
            "AdvanceChallengeRounds__count_5_prev_3",
        }
        self.assertTrue(required <= ids, sorted(required - ids))
        yield_true = {v["handler"] for v in self.vectors if v["expect"]["yield"]}
        self.assertEqual(yield_true, {"ResetDepthOfField", "ResetScreenDark",
                                      "ResetVignette", "SetScreenDark",
                                      "SetVignette", "StartComicNoSkip"})

    def test_probe_check_regenerates_byte_exact(self):
        proc = subprocess.run(
            [sys.executable, str(PROBE_PATH), "--check"],
            cwd=str(ROOT), capture_output=True, text=True, timeout=300,
        )
        self.assertEqual(proc.returncode, 0, proc.stdout + "\n" + proc.stderr)
        self.assertIn("failures=0", proc.stdout)
        self.assertIn("handlers=128 modeled=33 catalog_only=95 vectors=146",
                      proc.stdout)
        for line in proc.stdout.splitlines():
            if line.startswith("OK "):
                self.assertIn("sha256 ", line)
        self.assertEqual(
            hashlib.sha256(MANIFEST_PATH.read_bytes()).hexdigest(),
            "7a5d085ff92d99068b714b9831c8addb8bf601c782a114cc2614446d4935ca9b")
        self.assertEqual(
            hashlib.sha256(VECTORS_PATH.read_bytes()).hexdigest(),
            "d7fbc5695aa208d9c25cdf179c28b9aad64cb34368434bf577ecd6e9ab0a3a79")


def sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


if __name__ == "__main__":
    unittest.main()
