#!/usr/bin/env python3
"""Unit and consistency tests for task p18 agent-29 UI-only parity analysis.

Run from the repository root::

    python tests/ui/test_p18_agent29_parity.py -v

No game assets, captures or network are required: the tests exercise the pure
matte/metric/verdict helpers on synthetic pixels and, when the committed
evidence JSON is present, verify its schema, pair table and internal
consistency (verdicts recomputed from stored metrics, matte pixel sums, no
machine-specific paths).
"""
from __future__ import annotations

import json
import sys
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO_ROOT = HERE.parents[1]
sys.path.insert(0, str(REPO_ROOT / "tools" / "ui"))

import p18_agent29_parity as P  # noqa: E402

EVIDENCE = REPO_ROOT / "analysis" / "ui" / "runtime" / "p18_agent29_parity.json"
GOLDEN_MANIFEST = REPO_ROOT / "analysis" / "rev" / "captures" / "golden_manifest.json"
SCREENS = REPO_ROOT / "analysis" / "ui" / "layouts" / "screens.json"
P22 = REPO_ROOT / "tools" / "ui" / "p22_capture_evidence.py"


def rgb(*pixels: tuple[int, int, int]) -> bytes:
    out = bytearray()
    for r, g, b in pixels:
        out.extend((r, g, b))
    return bytes(out)


class PairTableTests(unittest.TestCase):
    def test_pair_ids_and_names_unique(self) -> None:
        ids = [p["id"] for p in P.PAIRS]
        self.assertEqual(len(ids), len(set(ids)))
        self.assertGreaterEqual(len(P.PAIRS), 10)

    def test_pair_fields_valid(self) -> None:
        valid_tiers = {"owner_baseline", "supplementary"}
        valid_mappings = {"aligned", "aligned_partial", "mismatch"}
        for p in P.PAIRS:
            for key in ("id", "tier", "screen", "candidate", "reference",
                        "mapping", "mapping_note"):
                self.assertIn(key, p, p.get("id"))
                self.assertTrue(str(p[key]).strip(), p.get("id"))
            self.assertIn(p["tier"], valid_tiers, p["id"])
            self.assertIn(p["mapping"], valid_mappings, p["id"])
            self.assertTrue(p["reference"].endswith(".png"), p["id"])
            self.assertTrue(p["candidate"].endswith("_960"), p["id"])

    def test_owner_baseline_matches_p22_pairs(self) -> None:
        spec = {}
        exec(compile(P22.read_text(encoding="utf-8"), str(P22), "exec"),
             {"__name__": "p22_reference"}, spec)
        p22_pairs = {(name, ref, cand) for name, ref, cand in spec["PARITY_PAIRS"]}
        ours = {
            (p["id"], p["reference"], p["candidate"] + ".png")
            for p in P.PAIRS if p["tier"] == "owner_baseline"
        }
        self.assertEqual(ours, p22_pairs)

    def test_references_exist_in_golden_manifest(self) -> None:
        manifest = json.loads(GOLDEN_MANIFEST.read_text(encoding="utf-8"))
        curated = {str(s["file"]).split("/")[-1]
                   for s in manifest["curated_screenshots"]}
        for p in P.PAIRS:
            self.assertIn(p["reference"], curated, p["id"])

    def test_screens_or_assets_resolve_in_layout_catalog(self) -> None:
        screens_doc = json.loads(SCREENS.read_text(encoding="utf-8"))
        screen_ids = {s["id"] for s in screens_doc["screens"]}
        assets = set()
        for s in screens_doc["screens"]:
            for pkg in s.get("primary_packages", []):
                assets.add(pkg.get("asset_name"))
        unmapped = sorted({p["screen"] for p in P.PAIRS
                           if p["screen"] not in screen_ids and p["screen"] not in assets})
        self.assertEqual(unmapped, [])

    def test_mismatch_pairs_have_explanatory_notes(self) -> None:
        for p in P.PAIRS:
            if p["mapping"] == "mismatch":
                self.assertGreater(len(p["mapping_note"]), 40, p["id"])


class MatteTests(unittest.TestCase):
    def test_classification_thresholds(self) -> None:
        # 5 pixels: opaque (black==white), none (0 vs 255), translucent mid,
        # boundary opaque (delta 2), boundary none (delta 254).
        black = rgb((10, 20, 30), (0, 0, 0), (40, 40, 40), (100, 100, 100), (0, 0, 0))
        white = rgb((10, 20, 30), (255, 255, 255), (100, 100, 100), (102, 102, 102), (254, 254, 254))
        classes, spread = P.matte_from_clears(black, white, 5, 1)
        self.assertEqual(list(classes), [1, 0, 2, 1, 0])
        self.assertEqual(spread, 0)

    def test_channel_spread_counter(self) -> None:
        black = rgb((0, 0, 0),)
        white = rgb((200, 100, 50),)
        classes, spread = P.matte_from_clears(black, white, 1, 1)
        self.assertEqual(list(classes), [2])
        self.assertEqual(spread, 1)

    def test_real_frame_class_shape(self) -> None:
        # All-zero black, all-255 white: every pixel is none.
        n = 12
        classes, spread = P.matte_from_clears(bytes(n * 3), b"\xff" * (n * 3), 4, 3)
        self.assertEqual(len(classes), n)
        self.assertEqual(list(classes), [0] * n)
        self.assertEqual(spread, 0)


class ClassAccTests(unittest.TestCase):
    def test_identical_pixels(self) -> None:
        acc = P._ClassAcc()
        for _ in range(4):
            acc.add(50, 100, 150, 50, 100, 150)
        s = acc.summary()
        self.assertEqual(s["pixels"], 4)
        self.assertEqual(s["mae_rgb"], 0.0)
        self.assertEqual(s["rmse_rgb"], 0.0)
        self.assertIsNone(s["psnr_db"])
        self.assertEqual(s["changed_pixel_fraction"], 0.0)
        self.assertEqual(s["exact_match_fraction"], 1.0)
        self.assertEqual(s["content_pixels"], 4)
        self.assertEqual(s["content_changed_fraction"], 0.0)
        self.assertIsNone(s["luma_correlation"])  # constant luma

    def test_changed_and_exact_thresholds(self) -> None:
        acc = P._ClassAcc()
        acc.add(100, 100, 100, 100, 100, 102)   # max delta 2 -> exact
        acc.add(100, 100, 100, 84, 100, 100)    # max delta 16 -> not changed
        acc.add(100, 100, 100, 83, 100, 100)    # max delta 17 -> changed
        s = acc.summary()
        self.assertEqual(s["pixels"], 3)
        self.assertEqual(s["exact_match_pixels"], 1)
        self.assertEqual(s["changed_pixels"], 1)
        self.assertEqual(s["max_abs_diff"], 17)
        self.assertAlmostEqual(s["changed_pixel_fraction"], 1 / 3, places=5)
        self.assertEqual(s["content_pixels"], 3)
        self.assertEqual(s["content_changed_pixels"], 1)
        self.assertEqual(s["content_only_reference_pixels"], 0)
        self.assertEqual(s["content_only_candidate_pixels"], 0)

    def test_content_threshold_and_only_counts(self) -> None:
        acc = P._ClassAcc()
        acc.add(10, 10, 10, 10, 10, 10)      # dark, neither content
        acc.add(20, 20, 20, 0, 0, 0)         # luma 20 <= 24 -> not content
        acc.add(30, 30, 30, 0, 0, 0)         # ref-only content (delta 30)
        acc.add(0, 0, 0, 40, 40, 40)         # cand-only content (delta 40)
        acc.add(60, 60, 60, 60, 60, 60)      # both content, unchanged
        s = acc.summary()
        self.assertEqual(s["content_pixels"], 3)
        self.assertEqual(s["content_only_reference_pixels"], 1)
        self.assertEqual(s["content_only_candidate_pixels"], 1)
        self.assertEqual(s["content_both_pixels"], 1)
        self.assertEqual(s["content_changed_pixels"], 2)

    def test_empty_summary(self) -> None:
        s = P._ClassAcc().summary()
        self.assertEqual(s["pixels"], 0)
        self.assertIsNone(s["mae_rgb"])
        self.assertIsNone(s["luma_correlation"])
        self.assertEqual(s["content_changed_fraction"], 0.0)

    def test_psnr_and_correlation(self) -> None:
        acc = P._ClassAcc()
        for i in range(10):
            acc.add(100 + i * 5, 100 + i * 5, 100 + i * 5,
                    100 + i * 5 + (10 if i % 2 else -10),
                    100 + i * 5 + (10 if i % 2 else -10),
                    100 + i * 5 + (10 if i % 2 else -10))
        s = acc.summary()
        self.assertAlmostEqual(s["mae_rgb"], 10.0, places=5)
        self.assertAlmostEqual(s["rmse_rgb"], 10.0, places=5)
        self.assertIsNotNone(s["psnr_db"])
        self.assertGreater(s["luma_correlation"], 0.8)

    def test_negative_zero_rounding(self) -> None:
        self.assertEqual(P._round(-0.0), 0.0)
        self.assertEqual(P._round(0.0000001), 0.0)
        self.assertIsNone(P._round(None))


class AnalyzeFramesTests(unittest.TestCase):
    def _synthetic(self):
        # 3x3 frame: col 0 opaque, col 1 translucent, col 2 none.
        w = h = 3
        black = []
        white = []
        ref = []
        default = []
        classes = bytearray()
        for y in range(h):
            for x in range(w):
                if x == 0:
                    classes.append(1)
                    b = (100, 50, 25)
                    wh = b
                    r = (100, 50, 25) if y < 2 else (200, 50, 25)
                    d = b  # default clear composite equals opaque over black
                elif x == 1:
                    classes.append(2)
                    b = (40, 20, 10)
                    wh = (140, 120, 110)
                    r = (60, 60, 60)
                    d = (56, 44, 38)  # not used for ui metrics
                else:
                    classes.append(0)
                    b = (0, 0, 0)
                    wh = (255, 255, 255)
                    r = (200, 100, 50)
                    d = (16, 16, 24)
                black.extend(b)
                white.extend(wh)
                ref.extend(r)
                default.extend(d)
        return classes, bytes(black), bytes(ref), bytes(default), w, h

    def test_counts_regions_and_decomposition(self) -> None:
        classes, black, ref, default, w, h = self._synthetic()
        out = P.analyze_frames(classes, black, ref, default, w, h)
        matte = out["matte"]
        self.assertEqual(matte["opaque_pixels"], 3)
        self.assertEqual(matte["translucent_pixels"], 3)
        self.assertEqual(matte["none_pixels"], 3)
        self.assertEqual(matte["opaque_fraction"], round(3 / 9, 6))
        opaque = out["ui_layer"]["opaque"]
        self.assertEqual(opaque["pixels"], 3)
        self.assertEqual(opaque["changed_pixels"], 1)
        self.assertEqual(out["ui_layer"]["translucent"]["excluded_from_verdict"], True)
        self.assertEqual(out["ui_layer"]["none_excluded"]["pixels"], 3)
        self.assertEqual(out["ui_layer"]["none_excluded"]["reference_mean_rgb"],
                         [200.0, 100.0, 50.0])
        self.assertEqual(out["opaque_bbox_xyxy"], [0, 0, 1, 3])
        self.assertEqual(len(out["regions_opaque"]), 9)
        # Only the top-left cell (r0c0) has an opaque pixel; r0c1/r0c2 have none.
        self.assertEqual(out["regions_opaque"][0]["opaque_pixels"], 1)
        self.assertIsNone(out["regions_opaque"][1]["mae_rgb"])
        # default vs ref changed: col1 3 pixels, col2 3 pixels, plus opaque row 2
        # (ref 200 vs default 100) -> 7 total.
        dec = out["changed_decomposition"]
        self.assertEqual(dec["changed_pixels_by_mask"],
                         {"none": 3, "opaque": 1, "translucent": 3})
        self.assertEqual(dec["total_changed_pixels"], 7)

    def test_verdict_integration(self) -> None:
        classes, black, ref, default, w, h = self._synthetic()
        out = P.analyze_frames(classes, black, ref, default, w, h)
        v = P.ui_verdict(out["ui_layer"]["opaque"])
        # One of three opaque pixels changed by 100 -> MAE 33.3, chg 0.333,
        # content changed 1/3 -> residual.
        self.assertEqual(v["verdict"], "UI_RESIDUAL")
        self.assertIn("opaque_mae_above_threshold", v["reasons"])
        self.assertIn("opaque_changed_fraction_above_threshold", v["reasons"])
        self.assertIn("opaque_content_changed_fraction_above_threshold", v["reasons"])


class VerdictTests(unittest.TestCase):
    def _summary(self, **kw):
        base = {
            "pixels": 1000,
            "mae_rgb": 2.0,
            "changed_pixel_fraction": 0.02,
            "content_changed_fraction": 0.03,
        }
        base.update(kw)
        return base

    def test_near_match(self) -> None:
        v = P.ui_verdict(self._summary())
        self.assertEqual(v["verdict"], "UI_NEAR_MATCH")
        self.assertEqual(v["reasons"], [])

    def test_each_threshold_triggers(self) -> None:
        v = P.ui_verdict(self._summary(mae_rgb=8.01))
        self.assertEqual(v["reasons"], ["opaque_mae_above_threshold"])
        v = P.ui_verdict(self._summary(changed_pixel_fraction=0.061))
        self.assertEqual(v["reasons"], ["opaque_changed_fraction_above_threshold"])
        v = P.ui_verdict(self._summary(content_changed_fraction=0.101))
        self.assertEqual(v["reasons"], ["opaque_content_changed_fraction_above_threshold"])

    def test_no_pixels(self) -> None:
        v = P.ui_verdict({"pixels": 0, "mae_rgb": None,
                          "changed_pixel_fraction": 0.0,
                          "content_changed_fraction": 0.0})
        self.assertEqual(v["verdict"], "UI_RESIDUAL")
        self.assertEqual(v["reasons"], ["no_opaque_ui_pixels"])

    def test_boundary_values_pass(self) -> None:
        v = P.ui_verdict(self._summary(
            mae_rgb=P.UI_NEAR_MATCH_MAX_OPAQUE_MAE,
            changed_pixel_fraction=P.UI_NEAR_MATCH_MAX_OPAQUE_CHANGED_FRACTION,
            content_changed_fraction=P.UI_NEAR_MATCH_MAX_OPAQUE_CONTENT_CHANGED_FRACTION,
        ))
        self.assertEqual(v["verdict"], "UI_NEAR_MATCH")


class SummaryHelperTests(unittest.TestCase):
    def test_summarize_full_frame_selects_keys(self) -> None:
        report = {
            "verdict": "FAIL",
            "profile": "default",
            "failure_reasons": ["global_ssim_below_tolerance"],
            "metrics": {
                "ssim_luma": 0.5,
                "mae_rgb": 12.0,
                "psnr_db": 15.0,
                "changed_pixel_fraction": 0.4,
                "max_abs_diff": 255,
                "failing_tiles": 100,
                "hard_fail_tiles": 50,
                "failing_tile_fraction": 0.01,
                "edge_ratio": 0.9,
                "tile_reason_counts": {"color_mismatch": 1},
                "not_selected": 123,
            },
        }
        s = P.summarize_full_frame(report)
        self.assertEqual(s["verdict"], "FAIL")
        self.assertEqual(s["profile"], "default")
        self.assertEqual(s["metrics"]["mae_rgb"], 12.0)
        self.assertNotIn("not_selected", s["metrics"])

    def test_summarize_capture_json(self) -> None:
        data = {
            "screen": "title", "asset": "WB_Title", "backend": "quad",
            "viewport": [960, 540], "nodes": 73, "drawn": 54,
            "focus": 29, "focus_path": "Root/X", "draw_calls": 131,
            "live_textures": 8, "fnv1a64": "0xCBEC7AA0624A2798",
            "stats": {"placeholders": 0, "unresolved": 0,
                      "unused_stat": 3},
            "library": {"index_entries": 91, "lookups": 13,
                        "lookup_misses": 0, "uploads": 6,
                        "uploaded_bytes": 100, "read_failures": 0,
                        "decode_failures": 0, "upload_failures": 0},
            "fonts": {"pages_requested": 1, "pages_loaded": 1,
                      "page_failures": 0, "page_bytes_loaded": 1024},
            "texture_paths_used": ["textures/a"],
            "font_stacks_used": ["main"],
            "unresolved_resources": [],
            "video_brush_resources": ["/Game/V"],
            "material_brush_resources": [],
            "sprite_brush_resources": [],
        }
        s = P.summarize_capture_json(data, "abc", "def", 1234)
        self.assertEqual(s["png_sha256"], "abc")
        self.assertEqual(s["json_sha256"], "def")
        self.assertEqual(s["png_bytes"], 1234)
        self.assertEqual(s["stats"], {"placeholders": 0, "unresolved": 0})
        self.assertEqual(s["video_brush_resources"], ["/Game/V"])
        self.assertEqual(s["library"]["lookups"], 13)
        self.assertEqual(s["fonts"]["pages_loaded"], 1)


class CommittedEvidenceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        if not EVIDENCE.is_file():
            raise unittest.SkipTest("committed evidence JSON not present")
        cls.raw = EVIDENCE.read_text(encoding="utf-8")
        cls.doc = json.loads(cls.raw)

    def test_schema_and_generator(self) -> None:
        self.assertEqual(self.doc["schema"], P.SCHEMA)
        self.assertEqual(self.doc["generator"], "tools/ui/p18_agent29_parity.py")

    def test_no_machine_specific_paths(self) -> None:
        for needle in ("C:/", "C:\\", "dgps4-a", "AppData", "Temp"):
            self.assertNotIn(needle, self.raw, needle)

    def test_summary_matches_pairs(self) -> None:
        s = self.doc["summary"]
        pairs = self.doc["pairs"]
        self.assertEqual(s["pairs_total"], len(pairs))
        self.assertEqual(s["owner_baseline_pairs"],
                         sum(1 for p in pairs if p["tier"] == "owner_baseline"))
        self.assertEqual(s["supplementary_pairs"],
                         sum(1 for p in pairs if p["tier"] == "supplementary"))
        self.assertEqual(s["full_frame_fail"],
                         sum(1 for p in pairs if p["full_frame"]["verdict"] != "PASS"))
        self.assertEqual(set(s["ui_near_match_pairs"]) | set(s["ui_residual_pairs"]),
                         {p["id"] for p in pairs})
        self.assertFalse(set(s["ui_near_match_pairs"]) & set(s["ui_residual_pairs"]))
        for mapping in ("aligned", "aligned_partial", "mismatch"):
            self.assertEqual(s["screen_mapping"][mapping],
                             sum(1 for p in pairs if p["mapping"] == mapping))
        cross = s["p22_cross_check"]
        self.assertEqual(cross["capture_sha256_total"], 10)
        self.assertEqual(cross["capture_sha256_matched"], 10)
        self.assertEqual(cross["capture_sha256_mismatches"], [])
        self.assertEqual(cross["full_frame_metrics_total"], 10)
        self.assertEqual(cross["full_frame_metrics_matched"], 10)

    def test_pair_math_and_verdicts(self) -> None:
        n = P.FRAME_W * P.FRAME_H
        for p in self.doc["pairs"]:
            m = p["matte"]
            self.assertEqual(m["none_pixels"] + m["opaque_pixels"]
                             + m["translucent_pixels"], n, p["id"])
            self.assertEqual(m["alpha_channel_spread_gt2_pixels"], 0, p["id"])
            self.assertAlmostEqual(
                m["none_fraction"] + m["opaque_fraction"] + m["translucent_fraction"],
                1.0, places=5)
            op = p["ui_layer"]["opaque"]
            self.assertEqual(op["pixels"], m["opaque_pixels"], p["id"])
            self.assertEqual(len(p["regions_opaque"]), 9, p["id"])
            self.assertEqual(sum(r["opaque_pixels"] for r in p["regions_opaque"]),
                             m["opaque_pixels"], p["id"])
            self.assertEqual(p["reference_info"]["golden_manifest_sha256_match"], True,
                             p["id"])
            recomputed = P.ui_verdict(op)
            self.assertEqual(recomputed["verdict"], p["ui_only"]["verdict"], p["id"])
            self.assertEqual(recomputed["reasons"], p["ui_only"]["reasons"], p["id"])
            self.assertIn(p["full_frame"]["verdict"], ("PASS", "FAIL"), p["id"])
            dec = p["changed_decomposition"]
            self.assertEqual(sum(dec["changed_pixels_by_mask"].values()),
                             dec["total_changed_pixels"], p["id"])
            self.assertEqual(p["capture"]["stats"]["placeholders"], 0, p["id"])
            self.assertEqual(p["capture"]["stats"]["unresolved"], 0, p["id"])

    def test_expected_ui_verdicts(self) -> None:
        by_id = {p["id"]: p for p in self.doc["pairs"]}
        self.assertEqual(sorted(self.doc["summary"]["ui_near_match_pairs"]),
                         ["result_level", "title", "title_default"])
        for pid in ("title", "result_level", "title_default"):
            self.assertEqual(by_id[pid]["ui_only"]["verdict"], "UI_NEAR_MATCH")
            self.assertEqual(by_id[pid]["mapping"], "aligned")
        for pid in ("settings", "pause_menu", "bar_idle", "search_bar",
                    "drink_choose", "language_select", "settings_ingame"):
            self.assertEqual(by_id[pid]["ui_only"]["verdict"], "UI_RESIDUAL")
            self.assertNotEqual(by_id[pid]["mapping"], "mismatch")
        for pid in ("settings_language", "result_gauge", "search_talk"):
            self.assertEqual(by_id[pid]["mapping"], "mismatch")
        self.assertEqual(by_id["language_select"]["ui_only"]["reasons"],
                         ["opaque_mae_above_threshold",
                          "opaque_changed_fraction_above_threshold",
                          "opaque_content_changed_fraction_above_threshold"])
        self.assertEqual(by_id["result_gauge"]["ui_only"]["reasons"],
                         ["opaque_content_changed_fraction_above_threshold"])


if __name__ == "__main__":
    unittest.main()
