#!/usr/bin/env python3
"""Tests for the p16 agent-10 B_LP_START probe and evidence.

Run with stdlib unittest or pytest:
    python -m unittest tests/gameplay/test_p16_agent10_lp_start_probe.py -v
    python -m pytest tests/gameplay/test_p16_agent10_lp_start_probe.py -q

The evidence/model tests always run (no original exe required). The native-exe
test runs only when the original Windows shipping exe is present at the
standard cache path or DG_P16_AGENT10_EXE is set.
"""
from __future__ import annotations

import importlib.util
import json
import os
import sys
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
PROBE_PATH = REPO_ROOT / "tools" / "rev" / "p16_agent10_lp_start_probe.py"
EVIDENCE_PATH = REPO_ROOT / "analysis" / "gameplay" / "p16_agent10_lp_start_evidence.json"
DT_PATH = REPO_ROOT / "analysis" / "gameplay" / "extracted" / "data" / "tables" / "DT_PlayerLevelStatus.json"


def load_probe():
    spec = importlib.util.spec_from_file_location("p16_agent10_probe", PROBE_PATH)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


class LpStartEvidenceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.probe = load_probe()
        cls.evidence = json.loads(EVIDENCE_PATH.read_text(encoding="utf-8"))
        cls.dt_doc = json.loads(DT_PATH.read_text(encoding="utf-8"))
        cls.rows = cls.probe.dt_rows_ordered(cls.dt_doc)

    def test_evidence_schema_and_key_anchors(self) -> None:
        ev = self.evidence
        self.assertEqual(ev["schema"], "p16-agent10-lp-start-evidence-v1")
        self.assertEqual(ev["task"], "p16")
        self.assertEqual(ev["helper"], "agent-10")
        self.assertEqual(ev["original_exe"]["sha256"], self.probe.EXPECTED_EXE_SHA256)
        self.assertEqual(ev["original_exe"]["size"], self.probe.EXPECTED_EXE_SIZE)
        self.assertEqual(ev["datatable"]["sha256"], self.probe.EXPECTED_DT_SHA256)
        self.assertEqual(ev["datatable"]["row_count"], 20)
        self.assertEqual(ev["datatable"]["row_1"], {
            "XPToThisLevel": 0, "XPToThisLevelHard": 0, "AlcoholMax": 15,
            "TrickCount": 0, "HandLimit": 2, "LP": 0, "SoulCapacity": 3,
            "SoulVariety": 7,
        })
        self.assertGreaterEqual(len(ev["instruction_anchors"]), 55)
        apply_anchors = [a for a in ev["instruction_anchors"]
                         if a["name"] in ("apply_sets_MaxLP_248", "apply_sets_LP_244")]
        self.assertEqual([a["bytes"] for a in apply_anchors],
                         ["898348020000", "898344020000"])
        ctor_lp = next(a for a in ev["instruction_anchors"]
                       if a["name"] == "ctor_zeros_244_qword_LP_and_MaxLP")
        self.assertEqual(ctor_lp["bytes"], "4889bb44020000")

    def test_fresh_new_game_vectors_lp_zero(self) -> None:
        vectors = self.evidence["vectors"]
        self.assertEqual(len(vectors["fresh_new_game"]), 4)
        for v in vectors["fresh_new_game"]:
            self.assertEqual((v["level"], v["lp"], v["max_lp"], v["xp"]), (1, 0, 0, 0), v)
            self.assertTrue(v["table_present"])
        self.assertEqual({v["difficulty"] for v in vectors["fresh_new_game"]}, {0, 1, 2, 255})
        for v in vectors["fresh_new_game_no_table"]:
            self.assertEqual((v["level"], v["lp"], v["max_lp"]), (1, 0, 0), v)
            self.assertFalse(v["table_present"])
        self.assertEqual(vectors["reset_from_old_level_5"]["level"], 1)
        self.assertEqual(vectors["reset_from_old_level_5"]["lp"], 0)

    def test_lp_bands_from_datatable(self) -> None:
        bands = self.evidence["vectors"]["lp_bands"]
        self.assertEqual(bands, {
            "0": [1, 2],
            "1": [3, 4, 5],
            "2": [6, 7, 8, 9],
            "3": list(range(10, 21)),
        })
        lp_by_level = self.evidence["vectors"]["lp_by_level"]
        self.assertEqual(len(lp_by_level), 20)
        for lvl, lp in lp_by_level.items():
            self.assertEqual(lp, self.rows[lvl]["LP"])

    def test_derived_model_matches_stored_evidence(self) -> None:
        recomputed = self.probe.derive_vectors(self.rows)
        self.assertEqual(recomputed, self.evidence["vectors"])

    def test_model_fresh_variants(self) -> None:
        for diff in (0, 1, 2, 127, 255):
            for final_hard in (False, True):
                v = self.probe.fresh_new_game(diff, self.rows, final_level_hard_override=final_hard)
                self.assertEqual((v["level"], v["lp"], v["max_lp"]), (1, 0, 0), (diff, final_hard, v))
        no_dt = self.probe.fresh_new_game(0, None)
        self.assertEqual((no_dt["level"], no_dt["lp"], no_dt["max_lp"]), (1, 0, 0))
        # Reset from an existing level 5/XP 0 state: reset path recomputes level from XP 0 -> 1.
        old = self.probe.fresh_new_game(0, self.rows, old_level=5, old_xp=0)
        self.assertEqual((old["level"], old["lp"], old["max_lp"]), (1, 0, 0))

    def test_model_lp_comes_from_row_not_constant(self) -> None:
        synthetic = {k: dict(v) for k, v in self.rows.items()}
        synthetic["1"]["LP"] = 3
        v = self.probe.fresh_new_game(0, synthetic)
        self.assertEqual((v["level"], v["lp"], v["max_lp"]), (1, 3, 3))
        synthetic["1"]["LP"] = 7
        synthetic["2"]["LP"] = 1
        self.assertEqual(self.probe.fresh_new_game(1, synthetic)["lp"], 7)

    def test_calc_level_for_xp_boundaries(self) -> None:
        calc = self.probe.calc_level_for_xp
        normal = [(0, 1), (29, 1), (30, 2), (62, 2), (63, 3), (100, 4)]
        hard = [(32, 1), (33, 2), (70, 2), (71, 3)]
        for xp, lvl in normal:
            self.assertEqual(calc(xp, 0, self.rows), lvl, ("normal", xp))
        for xp, lvl in hard:
            self.assertEqual(calc(xp, 1, self.rows), lvl, ("hard", xp))
        # Any difficulty byte other than 1 selects the Normal XP column.
        self.assertEqual(calc(30, 2, self.rows), 2)
        self.assertEqual(calc(30, 255, self.rows), 2)
        # Null DataTable short-circuits to level 1.
        self.assertEqual(calc(999, 0, None), 1)

    def test_effective_total_xp_floor_and_fresh_zero(self) -> None:
        fn = self.probe.get_effective_total_xp
        self.assertEqual(fn(0, 1.0), 0)
        self.assertEqual(fn(0, 1.5), 0)
        # roundpd imm8[1:0]=01 is round toward -infinity (floor), not nearest-even.
        self.assertEqual(fn(29, 1.5), 43)   # 43.5 -> 43 (floor)
        self.assertEqual(fn(31, 1.5), 46)   # 46.5 -> 46 (floor)
        # Non-finite/negative multiplier falls back to 1.0f.
        self.assertEqual(fn(29, float("nan")), 29)
        self.assertEqual(fn(29, -2.0), 29)
        self.assertEqual(fn(29, float("inf")), 29)
        # Demo flag forces Normal rule (default multiplier 1.0).
        self.assertEqual(fn(29, 1.5, demo_flag=True), 29)
        # Negative XP clamps to 0.
        self.assertEqual(fn(-5, 1.5), 0)

    def test_proposed_updates_are_exact_and_present(self) -> None:
        updates = self.evidence["proposed_p07_updates"]
        docs = updates["docs/gameplay/scoring_recovered.md"]
        self.assertIn("StartNewGameWithDifficulty", docs["h5_block_new"])
        self.assertIn("LP = MaxLP = row 1 LP = 0", docs["h5_block_new"])
        self.assertIn("resolved (static)", docs["u05_table_row_new"])
        self.assertEqual(docs["blocker_table_row_old"],
                         "| `B_LP_START` | H5/U05 | Decompile `StartNewGameWithDifficulty`; capture fresh-save LP |")
        model = updates["tools/gameplay/p07_scoring_model.py"]
        self.assertIn("StartNewGameWithDifficulty_exec", model["FUNCTION_FINGERPRINTS"])
        self.assertIn("No additive base exists in this path.", model["BLOCKERS.B_LP_START"]["replacement"]["detail"])
        # Owner applied the proposed p07 updates: B_LP_START removed, H5/U05 resolved.
        model_path = REPO_ROOT / "tools" / "gameplay" / "p07_scoring_model.py"
        spec = importlib.util.spec_from_file_location("p07_scoring_model", model_path)
        mod = importlib.util.module_from_spec(spec)
        assert spec.loader is not None
        sys.modules.setdefault("p07_scoring_model", mod)
        spec.loader.exec_module(mod)
        self.assertNotIn("B_LP_START", mod.BLOCKERS)
        self.assertIn("StartNewGameWithDifficulty_exec", mod.FUNCTION_FINGERPRINTS)
        dossier = json.loads((REPO_ROOT / "analysis" / "gameplay" / "scoring_recovered.json").read_text(encoding="utf-8"))
        self.assertNotIn("B_LP_START", dossier["blocker_catalog"])
        self.assertNotIn("B_LP_START", dossier["global_blockers"])
        self.assertEqual(dossier["items"]["H5"]["status"], "resolved")
        self.assertEqual(dossier["items"]["U05"]["status"], "resolved")

    def test_adjacent_rounding_observation(self) -> None:
        obs = self.evidence["adjacent_observations"]["GetEffectiveTotalXP_rounding_observation"]
        self.assertEqual(obs["bytes"], "660f3a09da01")
        self.assertIn("floor", obs["semantics"])
        self.assertEqual(obs["examples_with_hard_multiplier_1_5"], {
            "xp_29_x_1_5 = 43.5 -> floor": 43,
            "xp_31_x_1_5 = 46.5 -> floor": 46,
        })

    def test_native_exe_probe_when_available(self) -> None:
        exe = Path(os.environ.get("DG_P16_AGENT10_EXE", str(self.probe.DEFAULT_EXE)))
        if not exe.exists():
            self.skipTest(f"original exe not available: {exe}")
        ok, failures, info = self.probe.run_checks(exe, DT_PATH, quiet=True)
        self.assertTrue(ok, failures)
        self.assertEqual(failures, [])
        if exe == self.probe.DEFAULT_EXE:
            self.assertEqual(info["evidence"], self.evidence,
                             "stored evidence JSON is stale; regenerate with --write-evidence")


if __name__ == "__main__":
    unittest.main()
