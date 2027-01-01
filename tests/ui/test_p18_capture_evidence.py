#!/usr/bin/env python3
"""Unit tests for the owner p18 golden-frame capture evidence tool.

Run from the repository root:

    python tests/ui/test_p18_capture_evidence.py -v

Reads only committed repository files.  When
``analysis/ui/runtime/p18_capture_evidence.json`` exists the committed evidence
is cross-checked for schema, scenario/pair coverage, clean counters and
absence of machine-specific paths.
"""
from __future__ import annotations

import importlib.util
import json
import re
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO_ROOT = HERE.parents[1]
TOOL = REPO_ROOT / "tools" / "ui" / "p18_capture_evidence.py"
BINDINGS = REPO_ROOT / "analysis" / "ui" / "runtime" / "p18_flow_bindings.json"
GOLDEN = REPO_ROOT / "analysis" / "rev" / "captures" / "golden_manifest.json"
EVIDENCE = REPO_ROOT / "analysis" / "ui" / "runtime" / "p18_capture_evidence.json"


def load_tool():
    spec = importlib.util.spec_from_file_location("p18_capture_evidence", TOOL)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


class P18CaptureEvidenceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tool = load_tool()
        cls.bindings = json.loads(BINDINGS.read_text(encoding="utf-8"))
        cls.golden = json.loads(GOLDEN.read_text(encoding="utf-8"))
        cls.scenarios = {s["id"]: s for s in cls.bindings["scenarios"]}
        cls.manifest = {}
        for shot in cls.golden["curated_screenshots"]:
            name = str(shot.get("file", "")).split("/")[-1]
            cls.manifest[name] = shot

    def test_pair_table_matches_bindings_and_golden_manifest(self):
        pairs = self.tool.PAIRS
        self.assertGreaterEqual(len(pairs), 10)
        self.assertEqual(len({p["id"] for p in pairs}), len(pairs))
        allowed = {"aligned", "aligned_partial", "mismatch"}
        binding_refs = {}
        for sid, scenario in self.scenarios.items():
            shot = scenario.get("p02_shot")
            if shot:
                binding_refs[sid] = str(shot).split("/")[-1]
        pair_scenarios: dict[str, set[str]] = {}
        for pair in pairs:
            pair_scenarios.setdefault(pair["scenario"], set()).add(pair["reference"])
        # Every scenario with a p02_shot in the bindings is paired with that
        # exact reference screenshot (a scenario may also have a supplementary
        # second p02 capture, e.g. settings_basic vs 129_ingame_settings2).
        for sid, ref in binding_refs.items():
            self.assertIn(sid, pair_scenarios, sid)
            self.assertIn(ref, pair_scenarios[sid], sid)
        for pair in pairs:
            self.assertIn(pair["scenario"], self.scenarios, pair["id"])
            self.assertIn(pair["mapping"], allowed, pair["id"])
            self.assertTrue(pair["mapping_note"].strip(), pair["id"])
            self.assertIn(pair["reference"], self.manifest, pair["id"])
            self.assertEqual(self.manifest[pair["reference"]]["width"], 960)
            self.assertEqual(self.manifest[pair["reference"]]["height"], 540)
        # The owner baseline screens are all covered.
        for sid in ("title_default", "title_has_save", "language_select",
                    "difficulty_select", "settings_basic", "settings_language",
                    "game_menu", "game_menu_title_confirm", "main_hud",
                    "bar_hud", "search_mode", "game_over"):
            self.assertIn(sid, pair_scenarios, sid)

    def test_flow_sequences_use_recovered_events(self):
        known_events = set()
        for rule in self.bindings["dispatch_rules"]:
            for event in rule.get("events", []):
                known_events.add(event)
        self.assertGreaterEqual(len(known_events), 50)
        self.assertEqual(len({s["id"] for s in self.tool.FLOW_SEQUENCES}),
                         len(self.tool.FLOW_SEQUENCES))
        for seq in self.tool.FLOW_SEQUENCES:
            self.assertIn(seq["scenario"], self.scenarios, seq["id"])
            self.assertTrue(seq["expected_final_stack"], seq["id"])
            self.assertTrue(seq["description"].strip(), seq["id"])
            tokens = [t for t in seq["events"].split(",") if t]
            self.assertGreaterEqual(len(tokens), 2, seq["id"])
            for token in tokens:
                event = token.split("@", 1)[0]
                self.assertIn(event, known_events, "%s: %s" % (seq["id"], event))

    def test_bindings_inventory_and_screen_coverage(self):
        summary = self.bindings["summary"]
        self.assertEqual(summary["scenarios"], 28)
        self.assertEqual(summary["screens"], 18)
        ids = self.tool.scenario_ids(self.bindings)
        self.assertEqual(len(ids), 28)
        self.assertEqual(len(set(ids)), 28)
        self.assertEqual(len(self.bindings["screens"]), 18)
        self.assertEqual(len(self.golden["curated_screenshots"]), 32)
        self.assertEqual(len(self.tool.D04_CROSS_CHECK),
                         len(set(self.tool.D04_CROSS_CHECK)))

    def test_pure_helpers(self):
        tool = self.tool
        self.assertEqual(tool.SCHEMA, "dgps4.p18_capture_evidence/1")
        self.assertEqual((tool.FRAME_W, tool.FRAME_H), (960, 540))
        stats = {"visited": 5, "placeholders": 0, "unrelated": 99}
        self.assertEqual(tool.summarize_stats(stats),
                         {"visited": 5, "placeholders": 0})
        by_id = tool.scenario_by_id(self.bindings)
        self.assertEqual(by_id["title_default"]["description"],
                         self.scenarios["title_default"]["description"])
        unique = tool.unique_pair_scenarios()
        self.assertEqual(len(unique), len(set(unique)))
        self.assertEqual(set(unique), {p["scenario"] for p in tool.PAIRS})
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "x.bin"
            path.write_bytes(b"p18")
            self.assertEqual(
                tool.sha256_file(path),
                "f58f9349cec93ac8f0c239992e21b1d6ef06b65d35519c970aef6e6fddfaf3da")

    def test_committed_evidence_when_present(self):
        if not EVIDENCE.is_file():
            self.skipTest("owner evidence not generated yet")
        raw = EVIDENCE.read_text(encoding="utf-8")
        data = json.loads(raw)
        self.assertEqual(data["schema"], "dgps4.p18_capture_evidence/1")
        summary = data["summary"]
        self.assertEqual(summary["scenarios_total"], 28)
        self.assertEqual(summary["scenarios_rendered"], 28)
        self.assertEqual(len(data["golden_frames"]), 28)
        self.assertEqual(len(data["pairs"]), len(self.tool.PAIRS))
        self.assertEqual(len(data["flow_sequences"]), len(self.tool.FLOW_SEQUENCES))
        self.assertEqual(len(data["quad_vs_d04"]), len(self.tool.D04_CROSS_CHECK))
        self.assertEqual(summary["replacement_glyph_scenarios"], [])
        self.assertEqual(summary["clean_scenarios"],
                         [s["id"] for s in self.bindings["scenarios"]])
        totals = summary["totals"]
        for key in ("placeholders", "unresolved", "unresolved_sprite_brushes",
                    "upload_failures", "glyph_page_failures",
                    "text_missing_glyphs", "text_missing_boxes",
                    "text_replacement_glyphs", "lookup_misses", "page_failures"):
            self.assertEqual(totals[key], 0, key)
        self.assertGreater(totals["texture_quads"], 0)
        self.assertGreater(totals["glyph_quads"], 0)

        hex64 = re.compile(r"^[0-9a-f]{64}$")
        hex64_or_0x = re.compile(r"^0x[0-9A-F]{16}$")
        frame_by_scenario = {f["scenario"]: f for f in data["golden_frames"]}
        for frame in data["golden_frames"]:
            self.assertEqual(frame["viewport"], [960, 540])
            self.assertRegex(frame["png_sha256"], hex64)
            self.assertRegex(frame["json_sha256"], hex64)
            self.assertRegex(frame["fnv1a64"], hex64_or_0x)
            self.assertGreater(frame["png_bytes"], 0)
            self.assertTrue(frame["stack_screens"])
            self.assertTrue(frame["layers"])
            self.assertEqual(frame["stats"]["placeholders"], 0)
            self.assertEqual(frame["stats"]["unresolved"], 0)
            self.assertEqual(frame["library"]["lookup_misses"], 0)
            self.assertEqual(frame["fonts"]["page_failures"], 0)

        ref_info = {r["reference"]: r for r in data["inputs"]["p02_references"]}
        for pair in data["pairs"]:
            self.assertIn(pair["reference"], ref_info)
            self.assertTrue(ref_info[pair["reference"]]["golden_manifest_sha256_match"])
            self.assertIn(pair["full_frame"]["verdict"], ("PASS", "FAIL"))
            self.assertIn(pair["ui_only"]["verdict"],
                          ("UI_NEAR_MATCH", "UI_RESIDUAL"))
            frame = frame_by_scenario[pair["scenario"]]
            self.assertEqual(pair["candidate_info"]["png_sha256"],
                             frame["png_sha256"])
            self.assertEqual(pair["candidate_info"]["fnv1a64"],
                             frame["fnv1a64"])
            self.assertIsNotNone(pair["ui_layer"]["opaque"]["mae_rgb"])

        for seq in data["flow_sequences"]:
            self.assertTrue(seq["all_events_accepted"], seq["id"])
            self.assertTrue(seq["stack_matches_expected"], seq["id"])
            self.assertTrue(seq["dispatch"])
            self.assertTrue(all(e["accepted"] for e in seq["dispatch"]), seq["id"])
            self.assertEqual(seq["stats"]["placeholders"], 0, seq["id"])
            self.assertEqual(seq["stats"]["unresolved"], 0, seq["id"])
        self.assertEqual(summary["flow_sequences_failed"], [])

        # The quad sink and the independent d04 software renderer share the
        # same renderer/asset path; they differ only in rasterizer edge
        # coverage/rounding on a small fraction of pixels (imgdiff PASS,
        # MAE <= 0.05, >= 96% bit-exact pixels).
        for check in data["quad_vs_d04"]:
            self.assertEqual(check["verdict"], "PASS", check["scenario"])
            self.assertGreaterEqual(check["exact_rgb_match_fraction"], 0.96,
                                    check["scenario"])
            self.assertLessEqual(check["metrics"]["mae_rgb"], 0.05,
                                 check["scenario"])
            self.assertEqual(check["quad_stats"]["placeholders"], 0, check["scenario"])
            self.assertEqual(check["quad_stats"]["unresolved"], 0, check["scenario"])
            self.assertEqual(check["d04_stats"]["placeholders"], 0, check["scenario"])
            self.assertEqual(check["d04_stats"]["unresolved"], 0, check["scenario"])
        self.assertEqual(summary["quad_vs_d04_fail"], [])

        # Evidence must not embed machine-specific paths.
        for needle in ("C:\\", "C:/", "/Users/", "dgps4-a32", "dgps4-a17",
                       "dgps4-cache"):
            self.assertNotIn(needle, raw, needle)


if __name__ == "__main__":
    unittest.main(verbosity=2)
