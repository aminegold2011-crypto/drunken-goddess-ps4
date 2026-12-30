#!/usr/bin/env python3
"""Deterministic U13 vectors + optional exe anchor test (p06 helper agent-55).

Runs with either unittest or pytest:
  python -m unittest discover -s tests/rev -p "test_p06_agent55_u13.py" -v
  python tests/rev/test_p06_agent55_u13.py
"""

from __future__ import annotations

import importlib.util
import json
import struct
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
PROBE_PATH = REPO / "tools" / "rev" / "p06_agent55_probe.py"
EVIDENCE_PATH = REPO / "analysis" / "rev" / "p06_agent55_u13.json"

_spec = importlib.util.spec_from_file_location("p06_agent55_probe", PROBE_PATH)
probe = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(probe)


def hex32(value: float) -> str:
    return "0x%08x" % struct.unpack("<I", struct.pack("<f", value))[0]


class QuantizerVectorsTest(unittest.TestCase):
    """0x144db7d20 / 0x144db8d30 with shipping dev defaults 50..130 step 10."""

    def test_default_vectors(self):
        expected = {
            -100: 50, 0: 50, 49: 50, 50: 50, 54: 50, 55: 60, 56: 60, 57: 60,
            58: 60, 59: 60, 60: 60, 64: 60, 65: 70, 74: 70, 75: 80, 84: 80,
            85: 90, 94: 90, 95: 100, 99: 100, 100: 100, 104: 100, 105: 110,
            106: 110, 109: 110, 110: 110, 114: 110, 115: 120, 116: 120,
            124: 120, 125: 130, 126: 130, 129: 130, 130: 130, 131: 130,
            200: 130, 999: 130,
        }
        for value, want in expected.items():
            self.assertEqual(
                probe.quantize_search_move_speed_percent(value), want,
                msg=f"quantize({value})")

    def test_alt_config_vectors(self):
        expected = {-5: 0, 0: 0, 12: 0, 13: 25, 37: 25, 50: 50, 62: 50, 63: 75,
                    87: 75, 88: 100, 100: 100, 150: 100}
        for value, want in expected.items():
            self.assertEqual(
                probe.quantize_search_move_speed_percent(value, 0, 100, 25),
                want, msg=f"quantize({value}, 0, 100, 25)")

    def test_interval_clamped_to_one(self):
        # Assembly does I=max(1, interval); with Min=50, Max=130 this yields
        # steps=80 and an identity mapping for in-range values.
        for interval in (0, -5):
            for value in (50, 73, 100, 130):
                self.assertEqual(
                    probe.quantize_search_move_speed_percent(value, 50, 130, interval),
                    value)

    def test_half_step_ties_round_up(self):
        for value in (55, 65, 75, 85, 95, 105, 115, 125):
            self.assertEqual(
                probe.quantize_search_move_speed_percent(value), value + 5)


class WalkSpeedVectorsTest(unittest.TestCase):
    """actor+0x69c(1.0f) * actor+0x698(base) * (float(pct) * 0.01f), float32."""

    CASES = {
        280.0: {
            50: (140.0, "0x430c0000"),
            60: (167.99998474121094, "0x4327ffff"),
            70: (196.0, "0x43440000"),
            80: (223.99998474121094, "0x435fffff"),
            90: (252.0, "0x437c0000"),
            100: (280.0, "0x438c0000"),
            110: (308.0, "0x439a0000"),
            120: (335.9999694824219, "0x43a7ffff"),
            130: (364.0, "0x43b60000"),
        },
        150.0: {
            50: (75.0, "0x42960000"),
            60: (89.99999237060547, "0x42b3ffff"),
            70: (105.0, "0x42d20000"),
            80: (119.99999237060547, "0x42efffff"),
            90: (135.0, "0x43070000"),
            100: (150.0, "0x43160000"),
            110: (165.0, "0x43250000"),
            120: (179.99998474121094, "0x4333ffff"),
            130: (195.0, "0x43430000"),
        },
        105.0: {
            50: (52.5, "0x42520000"),
            60: (62.999996185302734, "0x427bffff"),
            70: (73.5, "0x42930000"),
            80: (83.99999237060547, "0x42a7ffff"),
            90: (94.5, "0x42bd0000"),
            100: (105.0, "0x42d20000"),
            110: (115.5, "0x42e70000"),
            120: (125.99999237060547, "0x42fbffff"),
            130: (136.5, "0x43088000"),
        },
    }

    def test_walk_speed_vectors(self):
        for base, rows in self.CASES.items():
            for pct, (want, want_hex) in rows.items():
                got = probe.walk_speed(base, pct)
                self.assertEqual(got, want, msg=f"base={base} pct={pct}")
                self.assertEqual(hex32(got), want_hex, msg=f"base={base} pct={pct}")

    def test_default_asset_and_percent_identity(self):
        # Data_PlayerSearch MoveSpeed=280.0f and default percent=100 -> 280.
        self.assertEqual(hex32(probe.walk_speed(280.0, 100)), "0x438c0000")
        # Multiplier actor+0x69c defaults to 1.0f (ctor 0x144dc1f70).
        self.assertEqual(probe.walk_speed(280.0, 100, 1.0), 280.0)
        self.assertEqual(hex32(probe.walk_speed(150.0, 100, 1.0)), "0x43160000")


class EvidenceConsistencyTest(unittest.TestCase):
    def test_committed_evidence_matches_probe_constants(self):
        doc = json.loads(EVIDENCE_PATH.read_text(encoding="utf-8"))
        self.assertEqual(doc["schema"], "dgps4.p06.agent55.u13/1")
        self.assertTrue(doc["exe"]["all_ok"])
        by_va = {f["va"]: f["expected"] for f in doc["exe"]["functions"]}
        for _name, va, _size, expected in probe.FUNC_SHA256:
            self.assertEqual(by_va[va], expected)
        # Serialized recipe payload for Data_PlayerSearch.
        self.assertEqual(doc["model"]["quantizer_defaults"],
                         {"min": 50, "max": 130, "interval": 10, "default": 100})

    @unittest.skipUnless(probe.DEFAULT_EXE.exists(), "original shipping exe not present")
    def test_live_exe_anchors(self):
        data = probe.DEFAULT_EXE.read_bytes()
        result = probe.check_exe(data)
        self.assertTrue(result["size_ok"])
        self.assertTrue(result["sha256_ok"])
        self.assertTrue(result["all_ok"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
