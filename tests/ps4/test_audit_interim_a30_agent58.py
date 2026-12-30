#!/usr/bin/env python3
"""Unit tests for tools/ps4/release_gate/audit_interim_a30_agent58.py (p93 helper agent-58).

Run:
  python -m unittest discover -s tests/ps4 -p "test_audit_interim_a30_agent58.py"
"""

from __future__ import annotations

import hashlib
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
GATE_DIR = REPO_ROOT / "tools" / "ps4" / "release_gate"
if str(GATE_DIR) not in sys.path:
    sys.path.insert(0, str(GATE_DIR))

import audit_interim_a30_agent58 as a  # noqa: E402


class HelperParsingTests(unittest.TestCase):
    def test_parse_validate_log(self) -> None:
        text = "\n".join([
            "[OK]    (Hash) PFS Image Digest @ 0x440",
            "[OK]    (Hash) Body Digest @ 0x160",
            "[OK]    (Limit) Something",
            "[OK]    (Signature) PKG Header Signature",
            "[FAIL]  (Hash) nope",
        ])
        parsed = a.parse_validate_log(text)
        self.assertEqual(parsed["ok"], 4)
        self.assertEqual(parsed["fail"], 1)
        self.assertEqual(parsed["ok_types"], {"Hash": 2, "Limit": 1, "Signature": 1})

    def test_parse_listentries_log(self) -> None:
        text = "\n".join([
            "Offset      Size      Flags      Index Enc? Name",
            "0x2CF00     0x434     00000000   9          PARAM_SFO",
            "0x2F340     0x954D    00000000   13         ICON0_PNG",
            "0x2C40      0x1C0     40000000   0          DIGESTS",
        ])
        parsed = a.parse_listentries_log(text)
        self.assertEqual(parsed["entries"], 3)
        self.assertIn("PARAM_SFO", parsed["names"])
        self.assertIn("ICON0_PNG", parsed["names"])

    def test_parse_sums_ignores_comments_and_bad_lines(self) -> None:
        h1 = "a" * 64
        h2 = "b" * 64
        text = f"# comment {h1}\n{h1}  part-aa\nnot-a-hash  file\n{h2}  file2\n"
        parsed = a.parse_sums(text)
        self.assertEqual(parsed, {"part-aa": h1, "file2": h2})

    def test_parse_kv(self) -> None:
        parsed = a.parse_kv("# c=1\nelf_bytes=123\nurl=https://x/y?a=b\n")
        self.assertEqual(parsed, {"elf_bytes": "123", "url": "https://x/y?a=b"})

    def test_safe_rel_path(self) -> None:
        self.assertTrue(a.safe_rel_path("analysis/fonts/atlas/font_atlas_000.r8"))
        self.assertFalse(a.safe_rel_path(""))
        self.assertFalse(a.safe_rel_path("/abs/path"))
        self.assertFalse(a.safe_rel_path("a\\b"))
        self.assertFalse(a.safe_rel_path("a/../b"))
        self.assertFalse(a.safe_rel_path("C:/x/y"))
        self.assertFalse(a.safe_rel_path("a//b"))

    def test_checks_summary_and_failures(self) -> None:
        checks = a.Checks()
        checks.add("g", "one", True, "ok")
        checks.add("g", "two", False, "bad")
        summary = checks.summary()
        self.assertEqual(summary["total"], 2)
        self.assertEqual(summary["passed"], 1)
        self.assertEqual(summary["failed"], 1)
        self.assertEqual([f["id"] for f in checks.failures()], ["two"])

    def test_sha256_helpers(self) -> None:
        data = b"abc"
        self.assertEqual(a.sha256_bytes(data), hashlib.sha256(data).hexdigest())
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "f.bin"
            path.write_bytes(data)
            self.assertEqual(a.sha256_file(path), hashlib.sha256(data).hexdigest())


class AuditBehaviorTests(unittest.TestCase):
    def test_audit_joined_rejects_wrong_file(self) -> None:
        checks = a.Checks()
        observed: dict = {}
        with tempfile.TemporaryDirectory() as tmp:
            joined = Path(tmp) / "fake.pkg"
            joined.write_bytes(b"nope")
            a.audit_joined(checks, joined, observed)
        failed = {f["id"] for f in checks.failures()}
        self.assertIn("joined.bytes", failed)
        self.assertIn("joined.sha256", failed)
        self.assertIn("joined.magic", failed)

    def test_audit_joined_missing_file_fails(self) -> None:
        checks = a.Checks()
        observed: dict = {}
        a.audit_joined(checks, Path("does-not-exist-xyz.pkg"), observed)
        self.assertEqual([f["id"] for f in checks.failures()], ["joined.exists"])

    def test_help_exits_zero(self) -> None:
        proc = subprocess.run(
            [sys.executable, str(GATE_DIR / "audit_interim_a30_agent58.py"), "--help"],
            capture_output=True, text=True, timeout=60)
        self.assertEqual(proc.returncode, 0)
        self.assertIn("TEST-ONLY", proc.stdout)


if __name__ == "__main__":
    unittest.main()
