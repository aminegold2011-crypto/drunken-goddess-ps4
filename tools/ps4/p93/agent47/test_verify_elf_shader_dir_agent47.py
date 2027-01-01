#!/usr/bin/env python3
"""Unit tests (positive + negative controls) for verify_elf_shader_dir_agent47.

Synthetic byte blobs are used so no game binary is committed to git; the real
ELF/eboot verification evidence lives in
analysis/release_gate/p93_agent47_shader_dir_verification.json.
"""

from __future__ import annotations

import hashlib
import struct
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
TOOL = HERE / "verify_elf_shader_dir_agent47.py"
sys.path.insert(0, str(HERE))

import verify_elf_shader_dir_agent47 as verifier  # noqa: E402


def make_elf(suffix: bytes) -> bytes:
    """Minimal ELF64 x86-64 header + NUL-separated string blob."""
    header = bytearray(0x40)
    header[0:4] = b"\x7fELF"
    header[4] = 2  # ELFCLASS64
    header[5] = 1  # little endian
    header[6] = 1  # version
    struct.pack_into("<H", header, 18, 62)  # EM_X86_64
    return bytes(header) + suffix


def make_self(suffix: bytes) -> bytes:
    return verifier.SELF_MAGIC + b"\x00" * 16 + suffix


GOOD_ELF_STRINGS = (
    b"\x00/app0/assets/shaders\x00"
    b"DG_PS4_SHADER_DIR\x00"
    b"/clear.frag.sb\x00"
    b"/dg_2d.vert.sb\x00"
    b"/dg_2d.frag.sb\x00"
)

BAD_ELF_STRINGS = (
    b"\x00C:/Program Files/Git/app0/assets/shaders\x00"
    b"DG_PS4_SHADER_DIR\x00"
    b"/clear.frag.sb\x00"
    b"/dg_2d.vert.sb\x00"
    b"/dg_2d.frag.sb\x00"
)


class VerifyElfTests(unittest.TestCase):
    def test_good_elf_passes(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "good.elf"
            data = make_elf(GOOD_ELF_STRINGS)
            path.write_bytes(data)
            res = verifier.verify_file(path, [], False)
            self.assertTrue(res["passed"], res["failures"])
            self.assertEqual(res["kind"], "elf")
            self.assertEqual(res["sha256"], hashlib.sha256(data).hexdigest())

    def test_msys_mangled_elf_fails(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "bad.elf"
            path.write_bytes(make_elf(BAD_ELF_STRINGS))
            res = verifier.verify_file(path, [], False)
            self.assertFalse(res["passed"])
            joined = "\n".join(res["failures"])
            self.assertIn("shader_dir_token", joined)
            self.assertIn("no_msys_program_files", joined)
            self.assertIn("no_host_drive_paths", joined)

    def test_substring_not_accepted_as_exact_token(self) -> None:
        # A mangled path still contains the substring /app0/assets/shaders;
        # the verifier must require the exact NUL-delimited token.
        strings = (
            b"\x00X:/x/app0/assets/shaders/extra\x00"
            b"DG_PS4_SHADER_DIR\x00"
            b"/clear.frag.sb\x00"
            b"/dg_2d.vert.sb\x00"
            b"/dg_2d.frag.sb\x00"
        )
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "sub.elf"
            path.write_bytes(make_elf(strings))
            res = verifier.verify_file(path, [], False)
            self.assertFalse(res["passed"])
            self.assertIn("shader_dir_token", "\n".join(res["failures"]))

    def test_missing_stage_shader_fails(self) -> None:
        strings = (
            b"\x00/app0/assets/shaders\x00"
            b"DG_PS4_SHADER_DIR\x00"
            b"/clear.frag.sb\x00"
        )
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "nos.elf"
            path.write_bytes(make_elf(strings))
            res = verifier.verify_file(path, [], False)
            self.assertFalse(res["passed"])
            self.assertIn("stage_shader_tokens", "\n".join(res["failures"]))

    def test_expected_sha_mismatch_fails_and_match_passes(self) -> None:
        data = make_elf(GOOD_ELF_STRINGS)
        digest = hashlib.sha256(data).hexdigest()
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "good.elf"
            path.write_bytes(data)
            bad = verifier.verify_file(path, ["00" * 32], False)
            self.assertFalse(bad["passed"])
            self.assertIn("expected_sha256", "\n".join(bad["failures"]))
            good = verifier.verify_file(path, [digest], False)
            self.assertTrue(good["passed"], good["failures"])

    def test_known_bad_denylist_fails_even_if_requested(self) -> None:
        bad_hash = sorted(verifier.KNOWN_BAD_ELF_SHA256)[0]
        data = make_elf(GOOD_ELF_STRINGS)  # structurally good blob
        real_digest = hashlib.sha256(data).hexdigest()
        # Temporarily register this blob's hash as known-bad to exercise the
        # denylist branch deterministically.
        verifier.KNOWN_BAD_ELF_SHA256[real_digest] = "synthetic bad pin"
        try:
            with tempfile.TemporaryDirectory() as tmp:
                path = Path(tmp) / "pinned.elf"
                path.write_bytes(data)
                res = verifier.verify_file(path, [real_digest], False)
                self.assertFalse(res["passed"])
                self.assertIn("denylist", "\n".join(res["failures"]))
        finally:
            del verifier.KNOWN_BAD_ELF_SHA256[real_digest]
            self.assertIn(bad_hash, verifier.KNOWN_BAD_ELF_SHA256)

    def test_host_drive_token_in_elf_fails(self) -> None:
        strings = GOOD_ELF_STRINGS + b"C:/dgps4-a30/work/out.elf\x00"
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "leak.elf"
            path.write_bytes(make_elf(strings))
            res = verifier.verify_file(path, [], False)
            self.assertFalse(res["passed"])
            self.assertIn("no_host_drive_paths", "\n".join(res["failures"]))

    def test_unknown_magic_fails(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "junk.bin"
            path.write_bytes(b"not an elf or self")
            res = verifier.verify_file(path, [], False)
            self.assertFalse(res["passed"])
            self.assertEqual(res["kind"], "unknown")


class VerifySelfTests(unittest.TestCase):
    def test_good_self_with_benign_in_path_passes_with_warning(self) -> None:
        blob = make_self(
            GOOD_ELF_STRINGS
            + b"C:/dgps4-a30/work/out/drunken_goddess.elf\x00"
        )
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "eboot.bin"
            path.write_bytes(blob)
            res = verifier.verify_file(path, [], False)
            self.assertTrue(res["passed"], res["failures"])
            self.assertTrue(res["warnings"])
            strict = verifier.verify_file(path, [], True)
            self.assertFalse(strict["passed"])
            self.assertIn("no_host_drive_paths", "\n".join(strict["failures"]))

    def test_bad_self_with_mangled_path_fails(self) -> None:
        blob = make_self(
            BAD_ELF_STRINGS
            + b"C:/dgps4-a30/work/p93_a48/final_a50_out/drunken_goddess.elf\x00"
        )
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "eboot.bin"
            path.write_bytes(blob)
            res = verifier.verify_file(path, [], False)
            self.assertFalse(res["passed"])
            joined = "\n".join(res["failures"])
            self.assertIn("no_msys_program_files", joined)
            self.assertIn("no_mangled_app0_paths", joined)
            self.assertIn("shader_dir_token", joined)

    def test_self_expected_sha(self) -> None:
        blob = make_self(GOOD_ELF_STRINGS)
        digest = hashlib.sha256(blob).hexdigest()
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "eboot.bin"
            path.write_bytes(blob)
            self.assertTrue(verifier.verify_file(path, [digest], False)["passed"])
            self.assertFalse(verifier.verify_file(path, ["11" * 32], False)["passed"])


class CliTests(unittest.TestCase):
    def test_cli_exit_codes_and_json(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            good = Path(tmp) / "good.elf"
            bad = Path(tmp) / "bad.elf"
            out_json = Path(tmp) / "report.json"
            good.write_bytes(make_elf(GOOD_ELF_STRINGS))
            bad.write_bytes(make_elf(BAD_ELF_STRINGS))
            r_good = subprocess.run(
                [sys.executable, str(TOOL), str(good), "--json", str(out_json)],
                capture_output=True,
                text=True,
            )
            self.assertEqual(r_good.returncode, 0, r_good.stdout + r_good.stderr)
            self.assertIn("RESULT: PASS", r_good.stdout)
            self.assertTrue(out_json.is_file())
            r_bad = subprocess.run(
                [sys.executable, str(TOOL), str(bad)],
                capture_output=True,
                text=True,
            )
            self.assertEqual(r_bad.returncode, 1, r_bad.stdout + r_bad.stderr)
            self.assertIn("RESULT: FAIL", r_bad.stdout)

    def test_cli_missing_file_fails(self) -> None:
        r = subprocess.run(
            [sys.executable, str(TOOL), "definitely-not-a-file.bin"],
            capture_output=True,
            text=True,
        )
        self.assertEqual(r.returncode, 1)
        self.assertIn("file not found", r.stdout)


if __name__ == "__main__":
    unittest.main(verbosity=2)
