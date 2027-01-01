#!/usr/bin/env python3
"""Unit tests for tools/input/verify_ps4_pad_nids.py."""

from __future__ import annotations

import io
import unittest
from contextlib import redirect_stdout

import verify_ps4_pad_nids as padnids


class PadNidsTest(unittest.TestCase):
    def test_known_reference_values(self) -> None:
        self.assertEqual(padnids.compute_nid("scePadInit")[:2],
                         ("hv1luiJrqQM", 0x86FD65BA226BA903))
        self.assertEqual(padnids.compute_nid("scePadOpen")[:2],
                         ("xk0AcarP3V4", 0xC64D0071AACFDD5E))
        self.assertEqual(padnids.compute_nid("scePadReadState")[:2],
                         ("YndgXqQVV7c", 0x6277605EA41557B7))
        self.assertEqual(padnids.compute_nid("scePadRead")[:2],
                         ("q1cHNfGycLI", 0xAB570735F1B270B2))
        self.assertEqual(padnids.compute_nid("scePadClose")[:2],
                         ("6ncge5+l5Qs", 0xEA77207B9FA5E50B))
        self.assertEqual(
            padnids.compute_nid("scePadGetControllerInformation")[:2],
            ("gjP9-KQzoUk", 0x8233FDFCA433A149),
        )

    def test_all_required_and_optional_rows_match(self) -> None:
        buffer = io.StringIO()
        with redirect_stdout(buffer):
            failures = padnids.verify_rows(padnids.REQUIRED, "REQUIRED")
            failures += padnids.verify_rows(padnids.OPTIONAL, "OPTIONAL")
        self.assertEqual(failures, 0)
        self.assertIn("scePadInit", buffer.getvalue())
        self.assertIn("scePadGetControllerInformation", buffer.getvalue())

    def test_full_shadps4_table_matches(self) -> None:
        self.assertEqual(len(padnids.SHADPS4_PAD_FULL), 89)
        buffer = io.StringIO()
        with redirect_stdout(buffer):
            failures = padnids.verify_full()
        self.assertEqual(failures, 0)
        self.assertIn("89/89 matched", buffer.getvalue())

    def test_verify_all_passes(self) -> None:
        buffer = io.StringIO()
        with redirect_stdout(buffer):
            failures = padnids.verify_all()
        self.assertEqual(failures, 0)
        self.assertEqual(len(padnids.REQUIRED), 6)
        self.assertEqual(len(padnids.OPTIONAL), 5)


if __name__ == "__main__":
    unittest.main()
