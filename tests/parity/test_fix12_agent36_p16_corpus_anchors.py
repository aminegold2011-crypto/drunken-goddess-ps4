#!/usr/bin/env python3
"""Tests for the fix12 agent-36 original-exe anchors + p16_agent38 corpus pins.

The optional real-exe test skips cleanly when the original cache is absent
(CI hosts without the shipped executable); the synthetic-PE and model/corpus
tests always run.
"""
from __future__ import annotations

import json
import struct
import subprocess
import sys
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from tools.parity import fix12_agent36_p16_corpus_anchors as probe  # noqa: E402

SCRIPT = (
    REPO_ROOT
    / "tools"
    / "parity"
    / "fix12_agent36_p16_corpus_anchors.py"
)


def make_synthetic_pe(text: bytes, va: int = 0x1000, raw_ptr: int = 0x200) -> bytes:
    data = bytearray(raw_ptr + len(text))
    data[0:2] = b"MZ"
    struct.pack_into("<I", data, 0x3C, 0x80)
    pe = 0x80
    data[pe : pe + 4] = b"PE\0\0"
    struct.pack_into("<H", data, pe + 6, 1)  # NumberOfSections
    struct.pack_into("<H", data, pe + 20, 0xF0)  # SizeOfOptionalHeader
    table = pe + 24 + 0xF0
    data[table : table + 8] = b".text\0\0\0"
    struct.pack_into(
        "<IIII", data, table + 8, len(text), va, len(text), raw_ptr
    )
    data[raw_ptr : raw_ptr + len(text)] = text
    return bytes(data)


class SyntheticPeAnchorTests(unittest.TestCase):
    def test_section_mapping_and_bounds(self) -> None:
        image = make_synthetic_pe(bytes(range(0x20, 0x50)))
        sections = probe.parse_pe_sections(image)
        self.assertEqual(len(sections), 1)
        self.assertEqual(sections[0]["name"], ".text")
        self.assertEqual(sections[0]["va"], 0x140001000)
        self.assertEqual(
            probe.read_va(image, sections, 0x140001002, 4),
            bytes([0x22, 0x23, 0x24, 0x25]),
        )
        with self.assertRaises(probe.AnchorError):
            probe.read_va(image, sections, 0x140002000, 1)
        with self.assertRaises(probe.AnchorError):
            probe.read_va(image, sections, 0x140001000, 0x100)
        with self.assertRaises(probe.AnchorError):
            probe.parse_pe_sections(b"not a pe")

    def test_anchor_table_has_unique_expected_bytes(self) -> None:
        names = [row[0] for row in probe.ANCHORS]
        self.assertEqual(len(names), len(set(names)))
        self.assertGreaterEqual(len(names), 7)
        for name, va, expected_hex, meaning in probe.ANCHORS:
            self.assertEqual(bytes.fromhex(expected_hex).hex(), expected_hex)
            self.assertTrue(name and meaning)
            self.assertGreaterEqual(va, 0x140000000)


class ModelAndCorpusPinTests(unittest.TestCase):
    def test_recovered_models_match_anchor_semantics(self) -> None:
        result = probe.check_models()
        self.assertTrue(result["pass"])
        challenge = result["challenge"]
        self.assertEqual(challenge["first_skip"]["ok"], True)
        self.assertEqual(challenge["second_skip"]["ok"], False)
        self.assertEqual(
            challenge["second_skip"]["reason"], "exceeds_required_wins"
        )
        self.assertEqual(challenge["state_after_second"]["coins"], 600)
        self.assertEqual(challenge["state_after_second"]["win_count"], 5)
        self.assertEqual(
            result["reroll"]["match_count2_free1"]["new_cached_max"], 0
        )
        self.assertEqual(
            result["reroll"]["mismatch_count5_free1"]["new_cached_max"], 5
        )

    def test_committed_corpus_matches_refreshed_pins(self) -> None:
        result = probe.check_corpus()
        self.assertTrue(result["pass"])
        self.assertEqual(
            result["manifest_sha256"],
            probe.EXPECTED_MANIFEST_SHA256,
        )
        self.assertEqual(result["search_challenge_advances_counter"], 1)
        self.assertEqual(result["search_challenge_score_rows"], 2)

    def test_cli_skip_exe_mode(self) -> None:
        proc = subprocess.run(
            [sys.executable, str(SCRIPT), "--skip-exe"],
            cwd=str(REPO_ROOT),
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=60,
            check=False,
        )
        self.assertEqual(proc.returncode, 0, proc.stderr)
        payload = json.loads(proc.stdout)
        self.assertEqual(payload["status"], "pass")
        self.assertEqual(payload["exe"], {"skipped": True})

    def test_original_exe_anchors_when_cached(self) -> None:
        if not probe.DEFAULT_EXE.is_file():
            self.skipTest(
                f"original exe not cached at {probe.DEFAULT_EXE}; "
                "run bin/ps4-fetch.py ensure on a host with the original"
            )
        result = probe.check_exe(probe.DEFAULT_EXE)
        self.assertEqual(result["sha256"], probe.EXPECTED_EXE_SHA256)
        self.assertEqual(len(result["anchors"]), len(probe.ANCHORS))
        for anchor in result["anchors"]:
            self.assertTrue(anchor["match"], anchor["name"])


if __name__ == "__main__":
    unittest.main()
