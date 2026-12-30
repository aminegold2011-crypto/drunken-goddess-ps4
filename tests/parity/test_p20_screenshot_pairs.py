#!/usr/bin/env python3
"""Unit + miniature integration tests for tools/parity/p20_screenshot_pairs.py.

Stdlib + repo tools only (no host captures required).  Run from the repo root:

  python tests/parity/test_p20_screenshot_pairs.py -v

Covers the metric/matte helpers, the MSVC states-key-order JSON reorder and
p18 evidence audit, classification, and a synthetic one-pair full build of the
``dgps4.p20_screenshot_pairs/1`` manifest.  When the committed manifest exists
it is also cross-checked against the pinned input files in the repository.
"""

import hashlib
import json
import math
import os
import re
import sys
import tempfile
import unittest

REPO = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
PARITY_DIR = os.path.join(REPO, "tools", "parity")
if PARITY_DIR not in sys.path:
    sys.path.insert(0, PARITY_DIR)

import dgimage  # noqa: E402
import p20_screenshot_pairs as tool  # noqa: E402


def _sha(data):
    return hashlib.sha256(data).hexdigest()


def _states_json(gcc_order=None, values=None):
    """Build demo-shaped JSON with a top-level ``states`` object."""
    order = list(gcc_order) if gcc_order is not None else list(tool.MSVC_STATE_KEY_ORDER)
    vals = values if values is not None else {}
    items = []
    for i, key in enumerate(order):
        value = vals.get(key, i)
        items.append('"%s": %s' % (key, json.dumps(value)))
    return (
        '{\n'
        '  "schema": "dgps4.ui_flow_capture/1",\n'
        '  "states": {' + ", ".join(items) + '},\n'
        '  "stack_screens": ["title"],\n'
        '  "stats": {"placeholders": 0, "unresolved": 0}\n'
        '}\n'
    )


class NativePixelMetricsTests(unittest.TestCase):
    def test_identical_buffers(self):
        rgb = bytes([10, 20, 30, 40, 50, 60, 70, 80, 90, 100, 110, 120])
        m = tool.native_pixel_metrics(rgb, rgb)
        self.assertEqual(m["pixel_count"], 4)
        self.assertEqual(m["channel_count"], 12)
        self.assertEqual(m["mae_rgb"], 0.0)
        self.assertEqual(m["rmse_rgb"], 0.0)
        self.assertIsNone(m["psnr_db"])
        self.assertEqual(m["max_abs_diff"], 0)
        self.assertEqual(m["identical_pixels"], 4)
        self.assertEqual(m["identical_pixel_fraction"], 1.0)
        self.assertEqual(m["changed_pixel_fraction_gt0"], 0.0)
        self.assertEqual(m["changed_pixel_fraction_gt4"], 0.0)
        self.assertEqual(m["changed_pixel_fraction_gt16"], 0.0)
        # identical non-constant buffers have a perfectly correlated luma signal
        self.assertEqual(m["luma_pearson"], 1.0)
        # constant buffers have zero luma variance -> correlation undefined
        const = bytes([7, 8, 9] * 4)
        self.assertIsNone(tool.native_pixel_metrics(const, const)["luma_pearson"])

    def test_known_small_difference(self):
        # pixel 0: diffs (2, 0, 0) -> dmax 2 (not > 4)
        # pixel 1: diffs (0, 4, 0) -> dmax 4 (not > 4, strictly greater)
        ref = bytes([0, 0, 0, 10, 20, 30])
        host = bytes([2, 0, 0, 10, 24, 30])
        m = tool.native_pixel_metrics(ref, host)
        self.assertEqual(m["pixel_count"], 2)
        self.assertAlmostEqual(m["mae_rgb"], 6 / 6.0, places=6)
        self.assertAlmostEqual(m["rmse_rgb"], round(math.sqrt(20 / 6.0), 6), places=6)
        expected_psnr = 10.0 * math.log10((255.0 * 255.0) / (20 / 6.0))
        self.assertAlmostEqual(m["psnr_db"], round(expected_psnr, 6), places=5)
        self.assertEqual(m["max_abs_diff"], 4)
        self.assertEqual(m["identical_pixels"], 0)
        self.assertEqual(m["changed_pixel_fraction_gt0"], 1.0)
        self.assertEqual(m["changed_pixel_fraction_gt4"], 0.0)
        self.assertEqual(m["changed_pixel_fraction_gt16"], 0.0)

    def test_threshold_buckets_and_positive_pearson(self):
        ref = bytes([10, 20, 30, 40, 50, 60, 80, 90, 100])
        # Host is ref + constant 10 on each channel: luma correlation is +1.
        host = bytes(min(255, v + 10) for v in ref)
        m = tool.native_pixel_metrics(ref, host)
        self.assertAlmostEqual(m["luma_pearson"], 1.0, places=6)
        self.assertEqual(m["max_abs_diff"], 10)
        self.assertEqual(m["changed_pixel_fraction_gt4"], 1.0)
        self.assertEqual(m["changed_pixel_fraction_gt16"], 0.0)
        # mean luma shift is +10 at 0..255 scale
        self.assertAlmostEqual(
            m["mean_luma_host_0_255"] - m["mean_luma_ref_0_255"], 10.0, places=5
        )

    def test_gt16_bucket(self):
        ref = bytes([0, 0, 0, 200, 200, 200])
        host = bytes([17, 0, 0, 200, 200, 183])
        m = tool.native_pixel_metrics(ref, host)
        self.assertEqual(m["changed_pixel_fraction_gt16"], 1.0)
        self.assertEqual(m["max_abs_diff"], 17)

    def test_invalid_buffers(self):
        with self.assertRaises(ValueError):
            tool.native_pixel_metrics(b"\x00\x00\x00", b"\x00\x00")
        with self.assertRaises(ValueError):
            tool.native_pixel_metrics(b"", b"")
        with self.assertRaises(ValueError):
            tool.native_pixel_metrics(b"\x00\x00", b"\x00\x00")


class MatteFromClearsTests(unittest.TestCase):
    def test_classification_and_bbox(self):
        # 2x2 pixels: opaque, none, translucent, none
        black = bytes([
            10, 20, 30,      # opaque (same as white)
            0, 0, 0,         # none (full clear delta)
            10, 10, 10,      # translucent (delta 100 per channel)
            0, 0, 0,         # none
        ])
        white = bytes([
            10, 20, 30,
            255, 255, 255,
            110, 110, 110,
            255, 255, 255,
        ])
        m = tool.matte_from_clears(black, white, 2, 2)
        self.assertEqual(m["none_pixels"], 2)
        self.assertEqual(m["opaque_pixels"], 1)
        self.assertEqual(m["translucent_pixels"], 1)
        self.assertEqual(m["none_fraction"], 0.5)
        self.assertEqual(m["opaque_fraction"], 0.25)
        self.assertEqual(m["translucent_fraction"], 0.25)
        self.assertEqual(m["ui_pixels_fraction"], 0.5)
        self.assertEqual(m["alpha_channel_spread_gt2_pixels"], 0)
        # non-none pixels are index 0 (0,0) and index 2 (0,1)
        self.assertEqual(m["ui_bbox_xyxy"], [0, 0, 1, 2])

    def test_all_none_and_spread(self):
        black = bytes([0, 0, 0, 100, 100, 100])
        white = bytes([255, 255, 255, 200, 100, 100])
        m = tool.matte_from_clears(black, white, 2, 1)
        self.assertEqual(m["none_pixels"], 1)
        self.assertEqual(m["translucent_pixels"], 1)
        self.assertEqual(m["alpha_channel_spread_gt2_pixels"], 1)
        self.assertEqual(m["ui_bbox_xyxy"], [1, 0, 2, 1])

        empty_black = bytes([0, 0, 0] * 4)
        empty_white = bytes([255, 255, 255] * 4)
        m2 = tool.matte_from_clears(empty_black, empty_white, 2, 2)
        self.assertEqual(m2["none_pixels"], 4)
        self.assertEqual(m2["ui_pixels_fraction"], 0.0)
        self.assertIsNone(m2["ui_bbox_xyxy"])

    def test_invalid_lengths(self):
        with self.assertRaises(ValueError):
            tool.matte_from_clears(b"\x00" * 3, b"\xff" * 6, 2, 1)


class ReorderStatesJsonTests(unittest.TestCase):
    def test_reorders_only_states_keys(self):
        raw = (
            '{\n'
            '  "states": {"b": 2, "a": 1},\n'
            '  "other": {"b": [1, 2], "a": "x"}\n'
            '}\n'
        ).encode("utf-8")
        out = tool.reorder_states_json(raw, ["a", "b"])
        self.assertIsNotNone(out)
        text = out.decode("utf-8")
        self.assertIn('"states": {"a": 1, "b": 2},\n', text)
        # every other byte is preserved verbatim
        self.assertIn('  "other": {"b": [1, 2], "a": "x"}\n', text)
        self.assertEqual(json.loads(text), json.loads(raw.decode("utf-8")))
        # idempotent
        self.assertEqual(tool.reorder_states_json(out, ["a", "b"]), out)

    def test_rejects_wrong_keyset_and_malformed(self):
        raw = b'{\n  "states": {"a": 1, "b": 2},\n  "x": 1\n}\n'
        self.assertIsNone(tool.reorder_states_json(raw, ["a"]))
        self.assertIsNone(tool.reorder_states_json(raw, ["a", "b", "c"]))
        self.assertIsNone(tool.reorder_states_json(raw, ["a", "a"]))
        self.assertIsNone(tool.reorder_states_json(b'{"no_states": {}}\n', ["a"]))
        self.assertIsNone(tool.reorder_states_json(b"not utf8 \xff", ["a"]))
        bad = b'{\n  "states": {"a" 1, "b": 2},\n  "x": 1\n}\n'
        self.assertIsNone(tool.reorder_states_json(bad, ["a", "b"]))

    def test_msvc_order_has_16_unique_keys(self):
        order = tool.MSVC_STATE_KEY_ORDER
        self.assertEqual(len(order), 16)
        self.assertEqual(len(set(order)), 16)
        # cl 19.44.35230 std::unordered_map iteration order measured from the
        # 16 UiFlowRuntime state keys inserted in sorted order.
        self.assertEqual(
            order,
            [
                "blocks_game_menu",
                "challenge_unlocked",
                "choice_context",
                "choice_outcome",
                "comic_skip_armed",
                "confirm_context",
                "difficulty",
                "difficulty_selected",
                "game_over_choice",
                "has_challenge_save",
                "has_save",
                "quit_requested",
                "language_confirmed",
                "reset_progress",
                "settings_page",
                "tips_page",
            ],
        )
        self.assertEqual(order, list(tool.MSVC_STATE_KEY_ORDER))
        self.assertEqual(order[0], "blocks_game_menu")


class AuditP18JsonSha256Tests(unittest.TestCase):
    def _write(self, root, name, data):
        p = os.path.join(root, name)
        with open(p, "wb") as f:
            f.write(data)
        return p

    def test_states_order_only_diff_detected(self):
        gcc_order = list(reversed(tool.MSVC_STATE_KEY_ORDER))
        raw = _states_json(gcc_order).encode("utf-8")
        committed = _sha(tool.reorder_states_json(raw, tool.MSVC_STATE_KEY_ORDER))
        png = b"\x89PNG\r\n\x1a\nfake-bytes"
        seq_raw = _states_json(gcc_order, {"difficulty": 2}).encode("utf-8")
        seq_committed = _sha(tool.reorder_states_json(seq_raw, tool.MSVC_STATE_KEY_ORDER))
        evidence = {
            "golden_frames": [
                {"id": "boot", "json_sha256": committed, "png_sha256": _sha(png), "png_bytes": len(png)},
            ],
            "flow_sequences": [
                {"id": "seq_title_settings_back", "json_sha256": seq_committed,
                 "png_sha256": _sha(png), "png_bytes": len(png)},
            ],
        }
        with tempfile.TemporaryDirectory() as td:
            self._write(td, "boot.json", raw)
            self._write(td, "boot.png", png)
            self._write(td, "seq_title_settings_back.json", seq_raw)
            self._write(td, "seq_title_settings_back.png", png)
            audit = tool.audit_p18_json_sha256(td, evidence)
        self.assertEqual(audit["audit_conclusion"], "states_key_order_only_cross_compiler_difference")
        self.assertEqual(audit["totals"]["captures"], 2)
        self.assertEqual(audit["totals"]["json_sha256_raw_match"], 0)
        self.assertEqual(audit["totals"]["json_sha256_states_reorder_match"], 2)
        self.assertEqual(audit["totals"]["json_sha256_unexplained_mismatch"], 0)
        self.assertEqual(audit["totals"]["png_sha256_and_bytes_match"], 2)
        self.assertEqual(audit["golden_frames"]["status"], "states_key_order_only_diff")
        self.assertIn("boot", audit["examples"])
        self.assertEqual(audit["examples"]["boot"]["status"], "states_order_only_diff")
        self.assertEqual(audit["examples"]["boot"]["committed_json_sha256"], committed)

    def test_raw_match_and_missing_and_unexplained(self):
        raw = _states_json().encode("utf-8")
        png = b"\x89PNG\r\n\x1a\nother"
        evidence = {
            "golden_frames": [
                {"id": "raw_ok", "json_sha256": _sha(raw), "png_sha256": _sha(png), "png_bytes": len(png)},
            ],
            "flow_sequences": [],
        }
        with tempfile.TemporaryDirectory() as td:
            self._write(td, "raw_ok.json", raw)
            self._write(td, "raw_ok.png", png)
            audit = tool.audit_p18_json_sha256(td, evidence)
        self.assertEqual(audit["audit_conclusion"], "all_committed_json_hashes_reproduce_raw")
        self.assertEqual(audit["totals"]["json_sha256_raw_match"], 1)

        evidence2 = {
            "golden_frames": [
                {"id": "missing", "json_sha256": "0" * 64},
                {"id": "bad", "json_sha256": "1" * 64},
            ],
            "flow_sequences": [],
        }
        with tempfile.TemporaryDirectory() as td:
            self._write(td, "bad.json", raw)
            audit2 = tool.audit_p18_json_sha256(td, evidence2)
        self.assertEqual(audit2["golden_frames"]["json_missing"], 1)
        self.assertEqual(audit2["totals"]["json_sha256_unexplained_mismatch"], 1)
        self.assertEqual(audit2["audit_conclusion"], "mixed_or_unexplained")
        statuses = {e["id"]: e["status"] for e in audit2["golden_frames"]["entries"]}
        self.assertEqual(statuses, {"missing": "missing_json", "bad": "unexplained_mismatch"})


class ClassifyAndWriteTests(unittest.TestCase):
    def test_classify_pair(self):
        self.assertEqual(tool.classify_pair("aligned")[0], "same_screen_ui_layer_only")
        self.assertEqual(tool.classify_pair("aligned_partial")[0], "partial_ui_component_only")
        self.assertEqual(tool.classify_pair("mismatch")[0], "reference_pairing_mismatch")
        for mapping in ("aligned", "aligned_partial", "mismatch"):
            cls, tags = tool.classify_pair(mapping)
            self.assertEqual(tags, sorted(tags))
            self.assertIn("pixel_identity_not_expected_or_claimed", tags)
            self.assertTrue(cls)

    def test_write_json_deterministic(self):
        obj = {"b": 1, "a": [2, 3]}
        with tempfile.TemporaryDirectory() as td:
            out = os.path.join(td, "nested", "dir", "out.json")
            from pathlib import Path
            data1 = tool.write_json(Path(out), obj)
            with open(out, "rb") as f:
                on_disk = f.read()
            data2 = tool.write_json(Path(out), obj)
        self.assertEqual(data1, data2)
        self.assertEqual(data1, on_disk)
        self.assertTrue(data1.endswith(b"\n"))
        self.assertNotIn(b"\r", data1)
        text = data1.decode("utf-8")
        self.assertLess(text.index('"a"'), text.index('"b"'))
        self.assertEqual(json.loads(text), obj)


class MiniatureBuildReportTests(unittest.TestCase):
    SCENARIO = "title_default"

    def _make_fixture(self, td):
        from pathlib import Path

        repo = Path(td) / "repo"
        shots = repo / "shots"
        host = Path(td) / "host"
        shots.mkdir(parents=True)
        host.mkdir(parents=True)

        w, h = 4, 3
        ref_rgb = bytes([10, 20, 30] * (w * h))
        host_rgb = bytes([12, 20, 30, 40, 50, 60] * (w * h // 2))
        black_rgb = bytes([0, 0, 0] * (w * h))
        white_rgb = bytes([255, 255, 255] * (w * h))

        ref_path = shots / "000_ref.png"
        ref_png = dgimage.encode_png(w, h, ref_rgb)
        ref_path.write_bytes(ref_png)

        (host / (self.SCENARIO + ".png")).write_bytes(dgimage.encode_png(w, h, host_rgb))
        (host / (self.SCENARIO + "_black.png")).write_bytes(dgimage.encode_png(w, h, black_rgb))
        (host / (self.SCENARIO + "_white.png")).write_bytes(dgimage.encode_png(w, h, white_rgb))

        gcc_order = list(reversed(tool.MSVC_STATE_KEY_ORDER))
        host_json_raw = _states_json(gcc_order).encode("utf-8")
        (host / (self.SCENARIO + ".json")).write_bytes(host_json_raw)
        committed_json = _sha(tool.reorder_states_json(host_json_raw, tool.MSVC_STATE_KEY_ORDER))

        def hsha(name):
            return _sha((host / name).read_bytes())

        evidence = {
            "pairs": [{
                "id": "title_default",
                "scenario": self.SCENARIO,
                "mapping": "aligned",
                "mapping_note": "test mapping note",
                "candidate_info": {
                    "png_sha256": hsha(self.SCENARIO + ".png"),
                    "black_png_sha256": hsha(self.SCENARIO + "_black.png"),
                    "white_png_sha256": hsha(self.SCENARIO + "_white.png"),
                    "stack_screens": ["title"],
                    "fnv1a64": "0x1234",
                    "stats": {"placeholders": 0},
                },
            }],
            "golden_frames": [{
                "id": self.SCENARIO,
                "json_sha256": committed_json,
                "png_sha256": hsha(self.SCENARIO + ".png"),
                "png_bytes": (host / (self.SCENARIO + ".png")).stat().st_size,
            }],
            "flow_sequences": [],
        }
        evidence_path = repo / "evidence.json"
        evidence_path.write_text(json.dumps(evidence), encoding="utf-8")

        manifest = {
            "curated_screenshots": [{
                "file": "000_ref.png",
                "sha256": _sha(ref_png),
                "description": "unit fixture",
                "segment": "title",
            }]
        }
        manifest_path = repo / "golden_manifest.json"
        manifest_path.write_text(json.dumps(manifest), encoding="utf-8")
        return repo, shots, host, evidence_path, manifest_path

    def test_build_report_one_pair(self):
        from pathlib import Path
        old_defs = tool.PAIR_DEFS
        try:
            with tempfile.TemporaryDirectory() as td:
                repo, shots, host, ev, man = self._make_fixture(td)
                scenario = self.SCENARIO
                tool.PAIR_DEFS = [{
                    "id": "title_default",
                    "scenario": scenario,
                    "reference": "000_ref.png",
                    "expected_mapping": "aligned",
                    "assessment": "synthetic fixture",
                }]
                report = tool.build_report(
                    repo=repo,
                    shots_dir=shots,
                    host_dir=host,
                    evidence_path=ev,
                    golden_manifest_path=man,
                    include_imgdiff=False,
                )
                self.assertEqual(report["schema"], tool.SCHEMA)
                self.assertEqual(report["summary"]["pairs_total"], 1)
                self.assertEqual(report["summary"]["pixel_identical_pairs"], 0)
                self.assertEqual(report["summary"]["dimension_matching_pairs"], 1)
                self.assertEqual(report["summary"]["classification_counts"], {"same_screen_ui_layer_only": 1})
                self.assertEqual(report["summary"]["p18_mapping_counts"], {"aligned": 1})
                self.assertEqual(report["summary"]["host_png_evidence_matches"]["default"], 1)
                self.assertEqual(report["summary"]["host_json_sha256_matches"]["raw_bytes"], 0)
                self.assertEqual(report["summary"]["host_json_sha256_matches"]["after_msvc_states_order_reorder"], 1)
                self.assertEqual(
                    report["p18_evidence_json_sha256_audit"]["audit_conclusion"],
                    "states_key_order_only_cross_compiler_difference",
                )
                pair = report["pairs"][0]
                self.assertEqual(pair["classification"], "same_screen_ui_layer_only")
                self.assertTrue(pair["byte_and_dimension"]["dimensions_identical"])
                self.assertFalse(pair["byte_and_dimension"]["sha256_identical"])
                self.assertIsNone(pair["metrics_imgdiff_default_profile"])
                self.assertEqual(pair["original"]["golden_manifest_sha256_match"], True)
                self.assertEqual(pair["ui_layer_matte_from_white_black_clears"]["none_fraction"], 1.0)
                self.assertEqual(pair["metrics_native_960x540"]["pixel_count"], 12)
                self.assertEqual(report["coverage"]["original_curated_shots_referenced"], ["000_ref.png"])
                self.assertEqual(report["coverage"]["original_curated_shots_unmapped"], [])
                self.assertEqual(report["coverage"]["host_capture_scenarios_unmapped"], [])
                blob = json.dumps(report, sort_keys=True)
                self.assertNotIn(str(repo), blob)
                self.assertNotIn(str(host), blob)
                self.assertNotIn(str(Path.home()), blob)
        finally:
            tool.PAIR_DEFS = old_defs

    def test_missing_host_capture_fails_loudly(self):
        old_defs = tool.PAIR_DEFS
        try:
            with tempfile.TemporaryDirectory() as td:
                repo, shots, host, ev, man = self._make_fixture(td)
                os.remove(str(host / (self.SCENARIO + ".png")))
                tool.PAIR_DEFS = [{
                    "id": "title_default",
                    "scenario": self.SCENARIO,
                    "reference": "000_ref.png",
                    "expected_mapping": "aligned",
                    "assessment": "synthetic fixture",
                }]
                with self.assertRaises(SystemExit) as cm:
                    tool.build_report(
                        repo=repo, shots_dir=shots, host_dir=host,
                        evidence_path=ev, golden_manifest_path=man,
                        include_imgdiff=False,
                    )
                self.assertIn("missing host capture", str(cm.exception))
        finally:
            tool.PAIR_DEFS = old_defs


class CommittedManifestTests(unittest.TestCase):
    MANIFEST = os.path.join(REPO, "analysis", "parity", "p20_screenshot_pairs.json")

    def setUp(self):
        if not os.path.isfile(self.MANIFEST):
            self.skipTest("committed p20_screenshot_pairs.json not present")
        with open(self.MANIFEST, "rb") as f:
            self.raw = f.read()
        self.data = json.loads(self.raw.decode("utf-8"))

    def test_schema_and_pairs(self):
        d = self.data
        self.assertEqual(d["schema"], "dgps4.p20_screenshot_pairs/1")
        self.assertEqual(d["generator"]["name"], "tools/parity/p20_screenshot_pairs.py")
        self.assertEqual(d["summary"]["pairs_total"], 15)
        self.assertEqual([p["id"] for p in d["pairs"]], [p["id"] for p in tool.PAIR_DEFS])
        self.assertEqual(d["summary"]["pixel_identical_pairs"], 0)
        self.assertEqual(d["summary"]["byte_identical_pairs"], 0)
        self.assertEqual(d["summary"]["dimension_matching_pairs"], 15)
        self.assertTrue(d["summary"]["all_pairs_are_960x540"])
        self.assertEqual(
            d["summary"]["classification_counts"],
            {
                "partial_ui_component_only": 4,
                "reference_pairing_mismatch": 2,
                "same_screen_ui_layer_only": 9,
            },
        )
        self.assertEqual(d["summary"]["p18_mapping_counts"], {"aligned": 9, "aligned_partial": 4, "mismatch": 2})
        self.assertEqual(d["summary"]["host_png_evidence_matches"]["default"], 15)
        self.assertEqual(d["summary"]["host_png_evidence_matches"]["black_clear"], 15)
        self.assertEqual(d["summary"]["host_png_evidence_matches"]["white_clear"], 15)
        self.assertEqual(d["summary"]["host_json_sha256_matches"]["raw_bytes"], 0)
        self.assertEqual(d["summary"]["host_json_sha256_matches"]["after_msvc_states_order_reorder"], 15)
        for p in d["pairs"]:
            self.assertFalse(p["pixel_identical_expected"])
            self.assertEqual(p["original"]["width"], 960)
            self.assertEqual(p["original"]["height"], 540)
            self.assertEqual(p["host"]["width"], 960)
            self.assertEqual(p["host"]["height"], 540)
            self.assertTrue(p["host"]["png_sha256_matches_p18_evidence"])
            self.assertTrue(p["host"]["json_sha256"]["matches_committed_after_states_reorder"])
            self.assertFalse(p["host"]["json_sha256"]["matches_committed_raw"])
            self.assertTrue(p["gaps"])
            self.assertIn("pixel_identity_not_expected_and_not_claimed_for_this_pair", p["gaps"])

    def test_p18_evidence_audit(self):
        a = self.data["p18_evidence_json_sha256_audit"]
        self.assertEqual(a["audit_conclusion"], "states_key_order_only_cross_compiler_difference")
        self.assertEqual(a["totals"]["captures"], 33)
        self.assertEqual(a["totals"]["png_sha256_and_bytes_match"], 33)
        self.assertEqual(a["totals"]["json_sha256_raw_match"], 0)
        self.assertEqual(a["totals"]["json_sha256_states_reorder_match"], 33)
        self.assertEqual(a["totals"]["json_sha256_unexplained_mismatch"], 0)
        self.assertEqual(a["totals"]["json_missing"], 0)
        self.assertEqual(a["golden_frames"]["total"], 28)
        self.assertEqual(a["flow_sequences"]["total"], 5)
        for grp in ("golden_frames", "flow_sequences"):
            for rec in a[grp]["entries"]:
                self.assertEqual(rec["status"], "states_order_only_diff")

    def test_committed_hash_matches_recomputed_sha(self):
        # The short hash is pinned in the report; the full hash must be stable.
        self.assertEqual(
            _sha(self.raw),
            "e20836cdc4fe7e3da80bd1bd088766ff3d9cb05e7033ccf86a439653737192d0",
        )
        self.assertEqual(len(self.raw), 146019)
        self.assertTrue(self.raw.endswith(b"\n"))
        self.assertNotIn(b"\r\n", self.raw)

    def test_inputs_pinned_to_repo_files(self):
        inputs = self.data["inputs"]
        for key in ("p02_golden_manifest", "p18_capture_evidence"):
            rel = inputs[key]["file"]
            path = os.path.join(REPO, rel.replace("/", os.sep))
            with open(path, "rb") as f:
                data = f.read()
            self.assertEqual(inputs[key]["sha256"], _sha(data), rel)
            self.assertEqual(inputs[key]["bytes"], len(data), rel)
        shots_dir = os.path.join(REPO, "analysis", "rev", "captures", "shots")
        for name, sha in inputs["p02_shot_sha256"].items():
            path = os.path.join(shots_dir, name)
            with open(path, "rb") as f:
                self.assertEqual(sha, _sha(f.read()), name)
        self.assertGreaterEqual(len(inputs["p02_shot_sha256"]), 15)

    def test_no_machine_specific_paths(self):
        text = self.raw.decode("utf-8")
        self.assertIsNone(re.search(r"[A-Za-z]:\\\\", text))
        self.assertNotIn("/Users/", text)
        self.assertNotIn("AppData", text)
        self.assertNotIn("dgps4-a", text)


if __name__ == "__main__":
    unittest.main()
