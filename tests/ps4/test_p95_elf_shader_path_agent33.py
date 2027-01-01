"""Unit tests for agent-33 p95 helper ELF shader-path audit tool."""
from __future__ import annotations

import importlib.util
import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
TOOL = ROOT / "tools" / "ps4" / "p95" / "agent33" / "audit_elf_shader_path.py"


def load_module():
    spec = importlib.util.spec_from_file_location("p95_elf_shader_path_a33", TOOL)
    mod = importlib.util.module_from_spec(spec)
    sys.modules["p95_elf_shader_path_a33"] = mod
    spec.loader.exec_module(mod)
    return mod


mod = load_module()

CLEAN_ELF = b"\x7fELF\x02\x01\x01" + b"\x00" * 40 + b"\x00/app0/assets/shaders\x00" + b"\x00" * 16
MANGLED_ELF = (b"\x7fELF\x02\x01\x01" + b"\x00" * 40
               + b"\x00C:/Program Files/Git/app0/assets/shaders\x00" + b"\x00" * 16)


class ElfShaderPathAuditTests(unittest.TestCase):
    def test_clean_elf_passes(self):
        res = mod.audit_bytes(CLEAN_ELF)
        self.assertTrue(res["ok"])
        self.assertEqual(res["clean_app0_shader_dir_count"], 1)
        self.assertEqual(res["banned_token_total"], 0)
        self.assertEqual(res["app0_substring_count"], 1)

    def test_mangled_elf_fails_even_though_substring_present(self):
        res = mod.audit_bytes(MANGLED_ELF)
        self.assertFalse(res["ok"])
        self.assertEqual(res["app0_substring_count"], 1)  # tail substring present
        self.assertEqual(res["clean_app0_shader_dir_count"], 0)  # but not NUL-bounded
        self.assertEqual(res["banned_token_counts"]["program_files_git"], 1)
        self.assertEqual(res["banned_token_counts"]["c_forward_slash"], 1)
        failed = {c["id"] for c in res["checks"] if not c["ok"]}
        self.assertEqual(failed, {"zero_host_path_tokens",
                                  "clean_nul_bounded_app0_shader_dir"})

    def test_missing_token_fails(self):
        res = mod.audit_bytes(b"\x7fELF" + b"\x00" * 64)
        self.assertFalse(res["ok"])
        failed = {c["id"] for c in res["checks"] if not c["ok"]}
        self.assertEqual(failed, {"clean_nul_bounded_app0_shader_dir"})

    def test_bad_magic_fails(self):
        data = b"MZ\x90\x00" + CLEAN_ELF[4:]
        res = mod.audit_bytes(data)
        self.assertFalse(res["ok"])

    def test_cli_exit_codes_and_json(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            good = root / "good.elf"
            bad = root / "bad.elf"
            good.write_bytes(CLEAN_ELF)
            bad.write_bytes(MANGLED_ELF)
            out = root / "audit.json"
            rc = mod.main([str(good), str(bad), "--json-out", str(out)])
            self.assertEqual(rc, 1)
            data = json.loads(out.read_text(encoding="utf-8"))
            self.assertFalse(data["ok"])
            self.assertEqual(len(data["files"]), 2)
            self.assertTrue(data["files"][0]["ok"])
            self.assertFalse(data["files"][1]["ok"])
            rc_ok = mod.main([str(good), "--expect-sha256",
                              mod.sha256_bytes(CLEAN_ELF)])
            self.assertEqual(rc_ok, 0)
            rc_pin = mod.main([str(good), "--expect-sha256", "0" * 64])
            self.assertEqual(rc_pin, 1)

    def test_missing_file_returns_2(self):
        with tempfile.TemporaryDirectory() as td:
            rc = mod.main([str(Path(td) / "absent.elf")])
            self.assertEqual(rc, 2)


if __name__ == "__main__":
    unittest.main()
