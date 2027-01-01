#!/usr/bin/env python3
"""Unit and evidence consistency tests for p18 helper agent-36 flow golden capture.

Run from the repository root::

  python tests/ui/test_p18_agent36_flow_golden.py -v
  python -m unittest discover -s tests/ui -p "test_p18_agent36_flow_golden.py" -v

The default suite is fully offline: it reads only committed repository files
(bindings, font manifest, golden evidence JSON). Set ``DG_P18_LIVE_FLOW_GOLDEN=1``
(with a built ``dg_ui_real_flow_demo.exe``, local bundle and font atlas pages)
to also run the live single-scenario reproduction test.
"""
from __future__ import annotations

import importlib.util
import json
import os
import re
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO_ROOT = HERE.parents[1]
TOOL_PATH = REPO_ROOT / "tools" / "ui" / "p18_agent36_flow_golden.py"
EVIDENCE_PATH = REPO_ROOT / "analysis" / "ui" / "runtime" / "p18_agent36_flow_golden.json"
BINDINGS_PATH = REPO_ROOT / "analysis" / "ui" / "runtime" / "p18_flow_bindings.json"
FONT_MANIFEST_PATH = REPO_ROOT / "data" / "ui" / "font_manifest.json"

_spec = importlib.util.spec_from_file_location("p18_agent36_flow_golden", TOOL_PATH)
assert _spec is not None and _spec.loader is not None
golden = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(golden)

_CACHE = {}


def _load(path: Path):
    key = str(path)
    if key not in _CACHE:
        with path.open("r", encoding="utf-8") as fh:
            _CACHE[key] = json.load(fh)
    return _CACHE[key]


def _evidence():
    return _load(EVIDENCE_PATH)


def _bindings():
    return _load(BINDINGS_PATH)


def _fonts():
    return _load(FONT_MANIFEST_PATH)


class ToolUnitTests(unittest.TestCase):

    def test_matte_metrics_synthetic(self):
        # Pixel 0: opaque exact/near (max channel diff 2).
        # Pixel 1: opaque changed (max channel diff 100).
        # Pixel 2: 50% translucent (black-white mean difference 128 -> alpha 127).
        # Pixel 3: fully transparent (white - black = 255 -> alpha 0).
        black = bytes([10, 20, 30, 100, 0, 0, 0, 0, 0, 0, 0, 0])
        white = bytes([10, 20, 30, 100, 0, 0, 128, 128, 128, 255, 255, 255])
        ref = bytes([12, 22, 30, 200, 50, 0, 1, 2, 3, 4, 5, 6])
        metrics = golden.compute_matte_metrics(black, white, ref, 4, 1)
        self.assertEqual(metrics["pixels_total"], 4)
        self.assertEqual(metrics["transparent_pixels"], 1)
        self.assertEqual(metrics["translucent_pixels"], 1)
        self.assertEqual(metrics["opaque_pixels"], 2)
        self.assertEqual(metrics["ui_pixels"], 3)
        self.assertEqual(metrics["opaque_exact_pixels"], 1)
        self.assertEqual(metrics["opaque_near_pixels"], 1)
        self.assertEqual(metrics["opaque_changed_pixels"], 1)
        self.assertEqual(metrics["non_monotonic_pixels"], 0)
        self.assertAlmostEqual(metrics["opaque_mae"], 154.0 / 6.0, places=4)
        self.assertAlmostEqual(metrics["opaque_fraction"], 0.5, places=6)
        self.assertAlmostEqual(metrics["translucent_fraction"], 0.25, places=6)
        self.assertAlmostEqual(metrics["transparent_fraction"], 0.25, places=6)
        self.assertAlmostEqual(metrics["ui_fraction"], 0.75, places=6)
        self.assertAlmostEqual(metrics["opaque_near_fraction"], 0.5, places=6)
        self.assertAlmostEqual(metrics["opaque_changed_fraction"], 0.5, places=6)

    def test_matte_metrics_counts_non_monotonic(self):
        black = bytes([200, 0, 0])
        white = bytes([100, 0, 0])
        ref = bytes([150, 0, 0])
        metrics = golden.compute_matte_metrics(black, white, ref, 1, 1)
        self.assertEqual(metrics["non_monotonic_pixels"], 1)
        # Negative difference clamps to zero -> opaque; abs diffs 50,0,0.
        self.assertEqual(metrics["opaque_pixels"], 1)
        self.assertAlmostEqual(metrics["opaque_mae"], 50.0 / 3.0, places=4)

    def test_matte_metrics_rejects_bad_buffer_length(self):
        with self.assertRaises(golden.ToolError):
            golden.compute_matte_metrics(b"\x00" * 3, b"\x00" * 3, b"\x00" * 6, 1, 1)

    def test_inputs_digest_keys_and_format(self):
        inputs = golden.compute_inputs(REPO_ROOT)
        expected_keys = {
            "bindings", "font_manifest", "font_atlas_manifest",
            "ui_texture_index", "localization", "widget_layouts", "text_tables",
        }
        self.assertEqual(set(inputs), expected_keys)
        for key, entry in inputs.items():
            self.assertRegex(entry["sha256"], r"^[0-9a-f]{64}$", key)
        self.assertGreater(inputs["widget_layouts"]["files"], 50)
        self.assertGreater(inputs["text_tables"]["files"], 0)

    def test_resolve_p02_reference_accepts_root_or_shots_dir(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            shot = root / "analysis" / "rev" / "captures" / "shots" / "002_probe_02.png"
            shot.parent.mkdir(parents=True)
            shot.write_bytes(b"x")
            self.assertEqual(golden.resolve_p02_reference(root, "analysis/rev/captures/shots/002_probe_02.png"), shot)
            self.assertEqual(golden.resolve_p02_reference(shot.parent, "analysis/rev/captures/shots/002_probe_02.png"), shot)
            with self.assertRaises(golden.ToolError):
                golden.resolve_p02_reference(root, "analysis/rev/captures/shots/missing.png")

    def test_alignment_notes_cover_bindings_p02_scenarios(self):
        binding_p02 = {s["id"] for s in _bindings()["scenarios"] if s.get("p02_shot")}
        self.assertEqual(binding_p02, set(golden.P02_ALIGNMENT_NOTES))
        for note in golden.P02_ALIGNMENT_NOTES.values():
            self.assertIn(note["mapping"], {"aligned", "aligned_partial", "mismatch"})
            self.assertTrue(note["note"])


class EvidenceTests(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.evidence = _evidence()
        cls.bindings = _bindings()
        cls.font_manifest = _fonts()
        cls.scenarios = cls.evidence["scenarios"]
        cls.by_id = {s["id"]: s for s in cls.scenarios}
        cls.locales = cls.evidence["locales"]
        cls.locale_by_id = {l["id"]: l for l in cls.locales}
        cls.pairs = cls.evidence["p02_parity"]["pairs"]
        cls.pair_by_id = {p["scenario"]: p for p in cls.pairs}

    def test_schema_generator_viewport(self):
        ev = self.evidence
        self.assertEqual(ev["schema"], golden.SCHEMA)
        self.assertEqual(ev["generator"], golden.GENERATOR)
        self.assertEqual(ev["viewport"], [golden.FRAME_W, golden.FRAME_H])
        self.assertEqual(ev["backend"], golden.BACKEND)
        self.assertEqual(ev["clear_colors"], {
            "golden": golden.CLEAR_DEFAULT,
            "matte_black": golden.CLEAR_BLACK,
            "matte_white": golden.CLEAR_WHITE,
        })
        self.assertRegex(ev["renderer"]["sha256"], r"^[0-9a-f]{64}$")
        self.assertGreater(ev["renderer"]["bytes"], 0)

    def test_check_evidence_passes_offline(self):
        ok, errors, invariants = golden.check_evidence(self.evidence, REPO_ROOT)
        self.assertTrue(ok, "\n".join(errors))
        self.assertEqual(errors, [])
        stored = self.evidence["invariants"]
        self.assertEqual([i["id"] for i in invariants], [i["id"] for i in stored])
        self.assertTrue(all(i["ok"] for i in invariants))
        summary = self.evidence["summary"]
        self.assertTrue(summary["all_invariants_ok"])
        self.assertEqual(summary["invariant_count"], len(invariants))
        self.assertEqual(summary["invariants_failed"], 0)

    def test_golden_scenarios_match_bindings(self):
        binding_ids = [s["id"] for s in self.bindings["scenarios"]]
        self.assertEqual([s["id"] for s in self.scenarios], binding_ids)
        self.assertEqual(len(self.scenarios), 28)
        fnv_re = re.compile(r"^0x[0-9A-F]{16}$")
        sha_re = re.compile(r"^[0-9a-f]{64}$")
        integer_fields = [
            "visited", "texture_quads", "solid_quads", "glyph_quads",
            "shadow_glyph_quads", "text_blocks", "default_texts_skipped",
            "focus_outlines", "placeholders", "unresolved", "video_brushes",
            "material_brushes", "sprite_brushes", "upload_failures",
            "texture_lookups", "glyph_page_failures", "glyph_quads_skipped",
            "text_missing_glyphs", "text_replacement_glyphs", "text_missing_boxes",
        ]
        for record in self.scenarios:
            sid = record["id"]
            self.assertRegex(record["fnv1a64"], fnv_re, sid)
            self.assertRegex(record["png_sha256"], sha_re, sid)
            self.assertGreater(record["png_bytes"], 1000, sid)
            self.assertTrue(record["description"], sid)
            self.assertTrue(record["stack_screens"], sid)
            self.assertEqual(len(record["screens"]), len(record["stack_screens"]), sid)
            self.assertEqual(record["determinism"], {
                "runs": 2, "identical_fnv1a64": True,
                "identical_png_sha256": True, "identical_stats": True,
            }, sid)
            stats = record["stats"]
            for field in integer_fields:
                self.assertIsInstance(stats.get(field), int, f"{sid}.{field}")
            self.assertEqual(record["last_errors"], [], sid)
            self.assertFalse(record["quit_requested"], sid)
            for key in ("placeholders", "unresolved", "upload_failures",
                        "glyph_page_failures", "text_missing_glyphs",
                        "text_replacement_glyphs", "text_missing_boxes"):
                self.assertEqual(stats[key], 0, f"{sid}.{key}")
            self.assertEqual(record["unresolved_resources"], [], sid)
            expected_fonts_pages = record["fonts"]["pages_loaded"]
            if stats["glyph_quads"] > 0:
                self.assertGreater(expected_fonts_pages, 0, sid)
            self.assertEqual(record["fonts"]["page_failures"], 0, sid)

    def test_findings_match_golden_hashes(self):
        findings = self.evidence["findings"]
        by_fnv = {}
        by_png = {}
        for record in self.scenarios:
            by_fnv.setdefault(record["fnv1a64"], []).append(record["id"])
            by_png.setdefault(record["png_sha256"], []).append(record["id"])
        self.assertEqual(findings["unique_golden_frames"], len(by_fnv))
        expected_groups = sorted(
            [ids for ids in by_fnv.values() if len(ids) > 1]
        )
        self.assertEqual(
            sorted(g["scenarios"] for g in findings["identical_golden_frame_groups"]),
            expected_groups,
        )
        expected_png_groups = sorted(
            [ids for ids in by_png.values() if len(ids) > 1]
        )
        self.assertEqual(
            sorted(g["scenarios"] for g in findings["identical_golden_png_groups"]),
            expected_png_groups,
        )
        td = self.by_id["title_default"]["fnv1a64"]
        ts = self.by_id["title_has_save"]["fnv1a64"]
        self.assertEqual(findings["title_has_save_visual_change"], td != ts)

    def test_resource_findings_match_golden(self):
        findings = self.evidence["findings"]
        for key, field in (
            ("material_brush_scenarios", "material_brush_resources"),
            ("video_brush_scenarios", "video_brush_resources"),
            ("sprite_brush_scenarios", "sprite_brush_resources"),
        ):
            expected = {
                s["id"]: s[field] for s in self.scenarios if s[field]
            }
            self.assertEqual(findings[key], expected, key)

    def test_locale_sweep_complete_and_clean(self):
        self.assertEqual(len(self.locales), 15)
        manifest = sorted(self.font_manifest["languages"], key=lambda l: int(l["order"]))
        self.assertEqual([l["id"] for l in self.locales], [l["id"] for l in manifest])
        self.assertEqual([l["order"] for l in self.locales], [int(l["order"]) for l in manifest])
        scenario_ids = [s["id"] for s in self.scenarios]
        en = self.locale_by_id["en"]
        self.assertEqual(en["scenario_fnv1a64"], {s["id"]: s["fnv1a64"] for s in self.scenarios})
        for loc in self.locales:
            lid = loc["id"]
            self.assertEqual(loc["scenarios_rendered"], 28, lid)
            self.assertEqual(sorted(loc["scenario_fnv1a64"]), sorted(scenario_ids), lid)
            self.assertEqual(loc["errors"], [], lid)
            for sid, fnv in loc["scenario_fnv1a64"].items():
                self.assertRegex(fnv, r"^0x[0-9A-F]{16}$", f"{lid}/{sid}")
            totals = loc["totals"]
            for key in ("text_missing_glyphs", "text_replacement_glyphs",
                        "text_missing_boxes", "glyph_page_failures",
                        "texture_upload_failures", "unresolved", "placeholders"):
                self.assertEqual(totals[key], 0, f"{lid}.{key}")
            self.assertGreater(totals["glyph_quads"], 0, lid)
            expected_changed = sum(
                1 for sid in scenario_ids
                if loc["scenario_fnv1a64"][sid] != en["scenario_fnv1a64"][sid]
            )
            self.assertEqual(loc["scenarios_changed_from_en"], expected_changed, lid)
        self.assertEqual(en["scenarios_changed_from_en"], 0)
        summary = self.evidence["summary"]
        self.assertEqual(summary["locale_count"], 15)
        self.assertEqual(summary["locale_render_count"], 15 * 28)
        for key in ("text_missing_glyphs", "text_replacement_glyphs",
                    "text_missing_boxes", "glyph_page_failures",
                    "texture_upload_failures", "unresolved", "placeholders"):
            self.assertEqual(summary["locale_totals"][key], 0, key)
            self.assertEqual(
                summary["locale_totals"][key],
                sum(l["totals"][key] for l in self.locales),
                key,
            )

    def test_locale_findings_match_hashes(self):
        findings = self.evidence["findings"]
        scenario_ids = [s["id"] for s in self.scenarios]
        for sid in scenario_ids:
            groups = {}
            for loc in self.locales:
                groups.setdefault(loc["scenario_fnv1a64"][sid], []).append(loc["id"])
            self.assertEqual(findings["scenario_distinct_locale_hashes"][sid], len(groups))
            dupes = sorted(ids for ids in groups.values() if len(ids) > 1)
            if dupes:
                self.assertEqual(findings["duplicate_locale_hash_groups"][sid], dupes)
            else:
                self.assertNotIn(sid, findings["duplicate_locale_hash_groups"])

    def test_p02_pairs_complete_and_consistent(self):
        binding_pairs = {
            s["id"]: s for s in self.bindings["scenarios"] if s.get("p02_shot")
        }
        self.assertEqual(len(self.pairs), 10)
        self.assertEqual({p["scenario"] for p in self.pairs}, set(binding_pairs))
        n = golden.FRAME_W * golden.FRAME_H
        for pair in self.pairs:
            sid = pair["scenario"]
            binding = binding_pairs[sid]
            self.assertEqual(pair["reference"], binding["p02_shot"], sid)
            self.assertEqual(pair["p02_parity_expected"], binding.get("p02_parity_expected", False), sid)
            self.assertEqual(pair["candidate_stack_screens"], self.by_id[sid]["stack_screens"], sid)
            self.assertEqual((pair["reference_width"], pair["reference_height"]),
                             (golden.FRAME_W, golden.FRAME_H), sid)
            self.assertRegex(pair["reference_sha256"], r"^[0-9a-f]{64}$", sid)
            self.assertRegex(pair["black_fnv1a64"], r"^0x[0-9A-F]{16}$", sid)
            self.assertRegex(pair["white_fnv1a64"], r"^0x[0-9A-F]{16}$", sid)
            self.assertEqual(pair["clear_frames_identical"],
                             pair["black_fnv1a64"] == pair["white_fnv1a64"], sid)
            self.assertEqual(pair["pixels_total"], n, sid)
            t = pair["transparent_pixels"]
            tr = pair["translucent_pixels"]
            op = pair["opaque_pixels"]
            self.assertEqual(t + tr + op, n, sid)
            self.assertGreater(op, 0, sid)
            if pair["clear_frames_identical"]:
                # Opaque UI covers the whole frame: clear colour never shows.
                self.assertEqual(op, n, sid)
                self.assertEqual(t, 0, sid)
                self.assertEqual(tr, 0, sid)
            else:
                self.assertGreater(t + tr, 0, sid)
            ex = pair["opaque_exact_pixels"]
            ne = pair["opaque_near_pixels"]
            ch = pair["opaque_changed_pixels"]
            self.assertTrue(0 <= ex <= ne <= op, sid)
            self.assertEqual(ne + ch, op, sid)
            self.assertEqual(pair["ui_pixels"], op + tr, sid)
            self.assertEqual(pair["non_monotonic_pixels"], 0, sid)
            self.assertAlmostEqual(pair["opaque_exact_fraction"], round(ex / op, 6), places=6)
            self.assertAlmostEqual(pair["opaque_near_fraction"], round(ne / op, 6), places=6)
            self.assertAlmostEqual(pair["opaque_changed_fraction"], round(ch / op, 6), places=6)
            self.assertAlmostEqual(pair["opaque_fraction"], round(op / n, 6), places=6)
            self.assertAlmostEqual(pair["translucent_fraction"], round(tr / n, 6), places=6)
            self.assertAlmostEqual(pair["transparent_fraction"], round(t / n, 6), places=6)
            self.assertGreaterEqual(pair["opaque_mae"], 0.0, sid)
            self.assertLessEqual(pair["opaque_mae"], 255.0, sid)
            self.assertEqual(pair["mapping"], golden.P02_ALIGNMENT_NOTES[sid]["mapping"], sid)
            self.assertTrue(pair["alignment_note"], sid)

    def test_p02_summary_consistent(self):
        summary = self.evidence["p02_parity"]["summary"]
        self.assertEqual(summary["pair_count"], len(self.pairs))
        self.assertEqual(summary["pixels_per_frame"], golden.FRAME_W * golden.FRAME_H)
        self.assertEqual(summary["total_opaque_pixels"],
                         sum(p["opaque_pixels"] for p in self.pairs))
        self.assertEqual(summary["total_translucent_pixels"],
                         sum(p["translucent_pixels"] for p in self.pairs))
        self.assertAlmostEqual(
            summary["opaque_mae_mean"],
            round(sum(p["opaque_mae"] for p in self.pairs) / len(self.pairs), 4),
            places=4,
        )
        self.assertAlmostEqual(
            summary["opaque_near_fraction_mean"],
            round(sum(p["opaque_near_fraction"] for p in self.pairs) / len(self.pairs), 6),
            places=6,
        )
        self.assertAlmostEqual(
            self.evidence["summary"]["p02_opaque_mae_mean"],
            summary["opaque_mae_mean"], places=4,
        )
        self.assertAlmostEqual(
            self.evidence["summary"]["p02_opaque_near_fraction_mean"],
            summary["opaque_near_fraction_mean"], places=6,
        )

    def test_backend_smoke_clean_and_consistent(self):
        smoke = self.evidence["backend_smoke"]
        self.assertEqual(smoke["scenario"], "language_select")
        self.assertEqual(smoke["backend"], "d04")
        self.assertRegex(smoke["fnv1a64"], r"^0x[0-9A-F]{16}$")
        golden_record = self.by_id["language_select"]
        self.assertEqual(smoke["quad_golden_fnv1a64"], golden_record["fnv1a64"])
        self.assertEqual(smoke["same_fn_as_quad"], smoke["fnv1a64"] == golden_record["fnv1a64"])
        self.assertGreater(smoke["draw_calls"], 0)
        self.assertGreater(smoke["live_textures"], 0)
        stats = smoke["stats"]
        self.assertEqual(stats["visited"], golden_record["stats"]["visited"])
        self.assertEqual(stats["glyph_quads"], golden_record["stats"]["glyph_quads"])
        self.assertEqual(stats["texture_quads"], golden_record["stats"]["texture_quads"])
        for key in ("placeholders", "unresolved", "upload_failures",
                    "glyph_page_failures", "text_missing_glyphs",
                    "text_replacement_glyphs", "text_missing_boxes"):
            self.assertEqual(stats[key], 0, key)

    def test_summary_aggregates_match_scenarios(self):
        summary = self.evidence["summary"]
        self.assertEqual(summary["scenario_count"], len(self.scenarios))
        self.assertEqual(summary["golden_deterministic_scenarios"], len(self.scenarios))
        self.assertEqual(summary["unique_golden_frames"],
                         len({s["fnv1a64"] for s in self.scenarios}))
        aggregate = summary["aggregate_stats"]
        for key, value in aggregate.items():
            self.assertEqual(value, sum(s["stats"][key] for s in self.scenarios), key)
        for key in ("placeholders", "unresolved", "upload_failures",
                    "glyph_page_failures", "text_missing_glyphs",
                    "text_replacement_glyphs", "text_missing_boxes"):
            self.assertEqual(aggregate[key], 0, key)
        self.assertGreater(summary["aggregate_stats"]["glyph_quads"], 0)
        self.assertGreater(summary["aggregate_stats"]["texture_quads"], 0)


def _live_env():
    return os.environ.get("DG_P18_LIVE_FLOW_GOLDEN") == "1"


class LiveGoldenTests(unittest.TestCase):

    @unittest.skipUnless(_live_env(), "set DG_P18_LIVE_FLOW_GOLDEN=1 to run live render checks")
    def test_live_single_scenario_reproduces_golden(self):
        demo = Path(os.environ.get(
            "DG_P18_DEMO",
            str(REPO_ROOT / "build" / "bin" / "dg_ui_real_flow_demo.exe"),
        ))
        bundle = Path(os.environ.get("DG_P18_BUNDLE", "C:/dgps4-cache/bundle"))
        pages = Path(os.environ.get(
            "DG_P18_ATLAS_PAGES", "C:/dgps4-cache/analysis/fonts/atlas"))
        self.assertTrue(demo.is_file(), f"missing demo {demo}")
        self.assertTrue(bundle.is_dir(), f"missing bundle {bundle}")
        self.assertTrue(pages.is_dir(), f"missing atlas pages {pages}")
        evidence = _evidence()
        record = next(s for s in evidence["scenarios"] if s["id"] == "language_select")
        with tempfile.TemporaryDirectory() as tmp:
            png = Path(tmp) / "live.png"
            js = Path(tmp) / "live.json"
            golden._run_demo(
                demo, REPO_ROOT, "language_select",
                width=golden.FRAME_W, height=golden.FRAME_H,
                out_png=png, json_path=js, bundle=bundle, pages_dir=pages,
                bindings=BINDINGS_PATH,
            )
            data = golden.load_json(js)
            self.assertEqual(data["fnv1a64"], record["fnv1a64"])
            self.assertEqual(golden.sha256_file(png), record["png_sha256"])
            self.assertEqual(png.stat().st_size, record["png_bytes"])
            self.assertEqual(data["stats"], record["stats"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
