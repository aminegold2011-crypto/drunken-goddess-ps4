#!/usr/bin/env python3
"""Unit tests for the agent-46 independent p88 verification helper tool."""
from __future__ import annotations

import sys
import tempfile
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO_ROOT / "tools" / "ui"))

import p88_agent46_verify as V  # noqa: E402


class FnvTests(unittest.TestCase):
    def test_fnv1a64_known_vector(self) -> None:
        # Well-known FNV-1a 64 test vector.
        self.assertEqual(V.fnv1a64_bytes(b"foobar"), 0x85944171F73967E8)

    def test_rgba_opaque_matches_interleaved_alpha(self) -> None:
        rgb = bytes([255, 0, 90, 1, 2, 3])
        self.assertEqual(
            V.fnv1a64_rgba_opaque(rgb),
            V.fnv1a64_bytes(bytes([255, 0, 90, 255, 1, 2, 3, 255])),
        )


class MatteTests(unittest.TestCase):
    def test_spread_counts_only_channel_divergent_pixels(self) -> None:
        # pixel 0: deltas (100,100,100) spread 0
        # pixel 1: deltas (255,250,255) spread 5 -> outlier
        # pixel 2: deltas (100,101,102) spread 2 -> not an outlier (strict > 2)
        black = bytes([10, 10, 10, 0, 0, 0, 5, 5, 5])
        white = bytes([110, 110, 110, 255, 250, 255, 105, 106, 107])
        count, outliers = V.matte_spread(black, white)
        self.assertEqual(count, 1)
        self.assertEqual(len(outliers), 1)
        self.assertEqual(outliers[0]["x"], 1)
        self.assertEqual(outliers[0]["spread"], 5)
        self.assertEqual(outliers[0]["deltas"], [255, 250, 255])

    def test_spread_threshold_is_strictly_greater_than_two(self) -> None:
        black = bytes([0, 0, 0])
        white = bytes([100, 102, 102])  # spread == 2 -> not counted
        count, outliers = V.matte_spread(black, white)
        self.assertEqual(count, 0)
        self.assertEqual(outliers, [])


class ColourCountTests(unittest.TestCase):
    def test_count_exact_and_bbox(self) -> None:
        rgb = bytearray(960 * 3)
        for x in (5, 7, 200):
            rgb[x * 3:x * 3 + 3] = bytes([255, 0, 90])
        count, bbox = V.count_exact(bytes(rgb), (255, 0, 90))
        self.assertEqual(count, 3)
        self.assertEqual(bbox, [5, 0, 200, 0])
        count2, bbox2 = V.count_exact(bytes(rgb), (1, 2, 3))
        self.assertEqual(count2, 0)
        self.assertIsNone(bbox2)


class LabelRegionTests(unittest.TestCase):
    def test_label_region_classification(self) -> None:
        rgb = bytearray(960 * 540 * 3)
        def put(x: int, y: int, c: tuple) -> None:
            i = (y * 960 + x) * 3
            rgb[i:i + 3] = bytes(c)
        put(455, 349, (192, 192, 192))   # inside region, disabled grey
        put(504, 360, (255, 0, 90))      # inside region, enabled pink
        put(500, 355, (139, 22, 66))     # inside region, dimmed pink
        put(454, 349, (255, 0, 90))      # outside region (x0 exclusive)
        put(455, 361, (255, 0, 90))      # outside region (y1 exclusive)
        stats = V.label_region_stats(bytes(rgb), 455, 349, 505, 361)
        self.assertEqual(stats, {"C0C0C0_pixels": 1, "FF005A_pixels": 1, "dimmed_pink_139_22_66_pixels": 1})


class EvidenceCompareTests(unittest.TestCase):
    def _ev(self, mae: float, json_sha: str = "a") -> dict:
        return {
            "summary": {"n": 1},
            "entries": [
                {
                    "id": "e1",
                    "ui_layer": {"opaque": {"mae_rgb": mae}},
                    "port": {"png_sha256": "p", "sidecar_json_sha256": "x", "sidecar_json": "e1.json"},
                }
            ],
        }

    def test_identical_evidence_has_no_diffs(self) -> None:
        res = V.compare_evidence(self._ev(1.234567), self._ev(1.234567))
        self.assertEqual(res["summary_diffs"], [])
        self.assertEqual(res["entry_diff_count"], 0)

    def test_float_tolerance_and_path_dependent_json_sha_ignored(self) -> None:
        res = V.compare_evidence(self._ev(1.234567, "a"), self._ev(1.2345674, "b"))
        self.assertEqual(res["entry_diff_count"], 0)

    def test_real_numeric_difference_detected(self) -> None:
        res = V.compare_evidence(self._ev(1.234567), self._ev(1.3))
        self.assertEqual(res["entry_diff_count"], 1)
        self.assertEqual(res["entry_diffs"][0]["key"], "ui_layer.opaque.mae_rgb")


class ExeDiffTests(unittest.TestCase):
    def test_binary_diff_ranges(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            a = Path(tmp) / "a.exe"
            b = Path(tmp) / "b.exe"
            a.write_bytes(b"HEAD" + b"\x00" * 64 + b"TAIL")
            data = bytearray(a.read_bytes())
            data[4] = 1
            data[5] = 2
            data[60] = 9
            b.write_bytes(bytes(data))
            res = V.compare_exe_bytes(a, b)
            self.assertTrue(res["same_size"])
            self.assertEqual(res["differing_bytes"], 3)
            self.assertEqual(res["differing_ranges"], 2)

    def test_binary_diff_size_mismatch(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            a = Path(tmp) / "a.exe"
            b = Path(tmp) / "b.exe"
            a.write_bytes(b"abc")
            b.write_bytes(b"abcd")
            res = V.compare_exe_bytes(a, b)
            self.assertFalse(res["same_size"])


class DecompositionTests(unittest.TestCase):
    def test_flatten_lists_are_json_strings(self) -> None:
        flat = V.flatten({"a": {"b": [1, 2]}, "c": 3}, "root")
        self.assertEqual(flat["root.c"], 3)
        self.assertEqual(flat["root.a.b"], "[1, 2]")


if __name__ == "__main__":
    unittest.main(verbosity=2)
