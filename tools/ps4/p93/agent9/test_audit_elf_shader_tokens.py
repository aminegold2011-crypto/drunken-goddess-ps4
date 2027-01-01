#!/usr/bin/env python3
"""Unit tests for audit_elf_shader_tokens.py (no game binaries required)."""
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import audit_elf_shader_tokens as tool  # noqa: E402


class ShaderTokenAuditTest(unittest.TestCase):
    def test_clean_elf_passes(self):
        blob = b"\x7fELF\x00" * 4 + b"\x00/app0/assets/shaders\x00ps4"
        r = tool.audit_bytes(blob)
        self.assertEqual(r["verdict"], "PASS", r["failures"])
        self.assertEqual(r["count_clean_nul_wrapped"], 1)

    def test_host_mangled_fails_even_though_substring_present(self):
        blob = b"\x7fELF\x00C:/Program Files/Git/app0/assets/shaders\x00"
        r = tool.audit_bytes(blob)
        self.assertEqual(r["verdict"], "FAIL")
        self.assertEqual(r["count_clean_nul_wrapped"], 0)
        self.assertEqual(r["count_host_mangled_shader_dir"], 1)
        self.assertGreaterEqual(r["count_clean_substring"], 1)  # substring trap

    def test_missing_clean_token_fails(self):
        r = tool.audit_bytes(b"\x7fELF" + b"\x00" * 32)
        self.assertEqual(r["verdict"], "FAIL")

    def test_duplicate_clean_token_fails(self):
        blob = b"\x7fELF\x00/app0/assets/shaders\x00x\x00/app0/assets/shaders\x00"
        r = tool.audit_bytes(blob)
        self.assertEqual(r["verdict"], "FAIL")
        self.assertEqual(r["count_clean_nul_wrapped"], 2)

    def test_fself_meta_allowed(self):
        blob = (b"O\x15=\x1d\x00\x00/app0/assets/shaders\x00"
                b"C:/dgps4-a30/work/out/drunken_goddess.elf\x00")
        self.assertEqual(tool.audit_bytes(blob, allow_self_meta=True)["verdict"], "PASS")
        self.assertEqual(tool.audit_bytes(blob)["verdict"], "FAIL")

    def test_selftest_cli(self):
        p = subprocess.run([sys.executable, str(HERE / "audit_elf_shader_tokens.py"), "--selftest"],
                           capture_output=True, text=True)
        self.assertEqual(p.returncode, 0, p.stdout + p.stderr)

    def test_expect_sha_mismatch_fails(self):
        with tempfile.TemporaryDirectory() as d:
            f = Path(d) / "x.elf"
            f.write_bytes(b"\x7fELF\x00/app0/assets/shaders\x00")
            r = tool.audit_file(f, expect_sha256="0" * 64)
            self.assertEqual(r["verdict"], "FAIL")


if __name__ == "__main__":
    unittest.main()
