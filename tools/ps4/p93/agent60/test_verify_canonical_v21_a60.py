#!/usr/bin/env python3
"""Unit + local-artifact regression tests for verify_canonical_v21_a60.py.

Run:
  python -m unittest discover -s tools/ps4/p93/agent60 -p "test_*.py" -v

The synthetic tests need no artifacts.  The real-artifact tests run only when
the local work copies exist (A60_PKG_DIR or C:/dgps4-a60/work/a60-pkg).
"""

from __future__ import annotations

import hashlib
import os
import random
import struct
import sys
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import verify_canonical_v21_a60 as V  # noqa: E402

CLEAN_TOKEN = b"\x00/app0/assets/shaders\x00"
ENV_NAME = b"DG_PS4_SHADER_DIR\x00"


def varied_bytes(n: int, seed: int) -> bytes:
    # Deterministic non-periodic bytes so 64-byte probes stay unique.
    return random.Random(seed).randbytes(n)


def make_elf64(segs: list[tuple[int, bytes]]) -> bytes:
    """Minimal ELF64 LE with the given PT_LOAD (offset, data) segments."""
    phoff = 0x40
    phentsize = 56
    phnum = len(segs)
    size = max(off + len(data) for off, data in segs + [(phoff + phnum * 56, b"")])
    buf = bytearray(size)
    buf[0:4] = b"\x7fELF"
    buf[4] = 2  # ELFCLASS64
    buf[5] = 1  # ELFDATA2LSB
    struct.pack_into("<H", buf, 0x10, V.ELF_E_TYPE)
    struct.pack_into("<H", buf, 0x12, V.ELF_E_MACHINE)
    struct.pack_into("<Q", buf, 0x20, phoff)
    struct.pack_into("<H", buf, 0x36, phentsize)
    struct.pack_into("<H", buf, 0x38, phnum)
    for i, (off, data) in enumerate(segs):
        struct.pack_into(
            "<IIQQQQQQ",
            buf,
            phoff + i * phentsize,
            1,  # PT_LOAD
            5,  # PF_R|PF_X
            off,
            off,
            off,
            len(data),
            len(data),
            0x1000,
        )
        buf[off : off + len(data)] = data
    return bytes(buf)


def make_embed_fixture() -> tuple[bytes, bytes]:
    """Synthetic canonical-shaped ELF+eboot with 4 PT_LOADs and ORBI block."""
    s0 = varied_bytes(0x200, 1)
    s1 = varied_bytes(0x100, 2)
    s2 = varied_bytes(0x80, 3)
    orbi_len = len(V.ORBI_BLOCK_MAGIC)
    s3 = varied_bytes(0x4000, 4) + V.ORBI_BLOCK_MAGIC + varied_bytes(64, 5)
    # Keep 0x4000 prefix length exact: ORBI magic starts at +0x4000.
    assert len(s3) == 0x4000 + orbi_len + 64
    segs = [(0x4000, s0), (0x4200, s1), (0x4300, s2), (0x4380, s3)]
    elf = make_elf64(segs)
    # Place segments into an fSELF-style eboot with non-uniform deltas.
    placements = [(0x3940, s0), (0x3B40, s1), (0x3D60, s2), (0x3DE0, s3[:0x4000])]
    e_size = 0x3DE0 + 0x4000 + 0x20 + orbi_len + 0x80
    eb = bytearray(e_size)
    eb[0:4] = bytes.fromhex(V.EBOOT_MAGIC)
    for eoff, data in placements:
        eb[eoff : eoff + len(data)] = data
    # Last segment: 0x4000 prefix, 0x20 fSELF metadata bytes, ORBI at +0x4020.
    eb[0x3DE0 + 0x4000 : 0x3DE0 + 0x4000 + 0x20] = b"\xAA" * 0x20
    eb[0x3DE0 + 0x4020 : 0x3DE0 + 0x4020 + orbi_len] = V.ORBI_BLOCK_MAGIC
    tail = 0x3DE0 + 0x4020 + orbi_len
    eb[tail : tail + 0x20] = b"\xBB" * 0x20
    return elf, bytes(eb)


class TokenScanTests(unittest.TestCase):
    def test_clean_elf_token_passes(self) -> None:
        data = b"\x01\x02" + CLEAN_TOKEN + ENV_NAME + b"\x00"
        scan = V.scan_binary_tokens(data, "elf")
        self.assertEqual(scan["shader_token_plain_count"], 1)
        self.assertEqual(scan["shader_token_nulwrapped_count"], 1)
        self.assertEqual(scan["shader_token_nul_bounded_count"], 1)
        self.assertEqual(V.token_violations(scan), [])

    def test_host_mangled_shader_path_is_rejected_though_plain_substring_matches(self) -> None:
        # This is the exact interim/bad-ELF failure shape:
        #   ...on-zero\0C:/Program Files/Git/app0/assets/shaders\0...
        data = (
            b"\x00on-zero\x00"
            b"C:/Program Files/Git/app0/assets/shaders\x00"
            + ENV_NAME
        )
        # A naive substring check is fooled:
        self.assertEqual(data.count(b"/app0/assets/shaders"), 1)
        scan = V.scan_binary_tokens(data, "elf")
        self.assertEqual(scan["shader_token_plain_count"], 1)
        self.assertEqual(scan["shader_token_nulwrapped_count"], 0)
        self.assertEqual(scan["shader_token_nul_bounded_count"], 0)
        self.assertGreaterEqual(scan["program_files_count"], 1)
        viol = V.token_violations(scan)
        self.assertTrue(any("NUL-wrapped" in x for x in viol), viol)
        self.assertTrue(any("Program Files" in x for x in viol), viol)
        self.assertTrue(any("drive-letter" in x for x in viol), viol)

    def test_token_not_nul_terminated_is_rejected(self) -> None:
        data = b"\x00/app0/assets/shadersX" + ENV_NAME
        scan = V.scan_binary_tokens(data, "elf")
        self.assertEqual(scan["shader_token_plain_count"], 1)
        self.assertEqual(scan["shader_token_nulwrapped_count"], 0)
        self.assertTrue(V.token_violations(scan))

    def test_token_inside_longer_host_path_without_program_files_rejected(self) -> None:
        data = b"\x00D:/x/app0/assets/shaders\x00" + ENV_NAME
        scan = V.scan_binary_tokens(data, "elf")
        self.assertEqual(scan["shader_token_plain_count"], 1)
        self.assertEqual(scan["shader_token_nulwrapped_count"], 0)
        viol = V.token_violations(scan)
        self.assertTrue(any("NUL-wrapped" in x for x in viol), viol)

    def test_extra_drive_token_in_elf_rejected(self) -> None:
        data = CLEAN_TOKEN + ENV_NAME + b"C:/Users/rdp/secret\x00"
        scan = V.scan_binary_tokens(data, "elf")
        viol = V.token_violations(scan)
        self.assertTrue(any("drive-letter" in x for x in viol), viol)

    def test_eboot_requires_exact_create_fself_path_only(self) -> None:
        good = CLEAN_TOKEN + ENV_NAME + V.EBOOT_CREATE_FSELF_INPUT.encode() + b"\x00tail"
        scan = V.scan_binary_tokens(good, "eboot")
        self.assertEqual(V.token_violations(scan), [])
        text = scan["drive_tokens"][0]["text"]
        self.assertEqual(text, V.EBOOT_CREATE_FSELF_INPUT)

        bad = (
            CLEAN_TOKEN
            + ENV_NAME
            + V.EBOOT_CREATE_FSELF_INPUT.encode()
            + b"\x00C:/Users/rdp/other\x00"
        )
        self.assertTrue(V.token_violations(V.scan_binary_tokens(bad, "eboot")))

        wrong = CLEAN_TOKEN + ENV_NAME + b"C:/other/out/drunken_goddess.elf\x00"
        self.assertTrue(V.token_violations(V.scan_binary_tokens(wrong, "eboot")))

    def test_program_files_banned_even_when_token_is_clean(self) -> None:
        data = CLEAN_TOKEN + ENV_NAME + b"Program Files"
        scan = V.scan_binary_tokens(data, "elf")
        self.assertTrue(any("Program Files" in x for x in V.token_violations(scan)))

    def test_missing_shader_dir_env_name_rejected(self) -> None:
        scan = V.scan_binary_tokens(CLEAN_TOKEN, "elf")
        self.assertTrue(any("DG_PS4_SHADER_DIR" in x for x in V.token_violations(scan)))

    def test_machine_code_like_backslash_bytes_do_not_form_drive_token(self) -> None:
        # canonical ELF has byte pairs like "F:\\" followed by non-path bytes
        data = CLEAN_TOKEN + ENV_NAME + b"\x46\x3a\x5c\x01\xff\x00"
        scan = V.scan_binary_tokens(data, "elf")
        self.assertEqual(scan["drive_tokens"], [])
        self.assertEqual(V.token_violations(scan), [])

    def test_noncanonical_drive_path_in_machine_code_is_rejected(self) -> None:
        data = CLEAN_TOKEN + ENV_NAME + b"\x43\x3a\x5c\x31\xff\x00"
        scan = V.scan_binary_tokens(data, "elf")
        self.assertTrue(scan["drive_tokens"])
        self.assertTrue(V.token_violations(scan))

    def test_unknown_role_rejected(self) -> None:
        scan = V.scan_binary_tokens(CLEAN_TOKEN + ENV_NAME, "exe")
        self.assertTrue(V.token_violations(scan))


class EmbeddedElfProofTests(unittest.TestCase):
    def test_synthetic_fixture_proof_passes(self) -> None:
        elf, eb = make_embed_fixture()
        proof = V.verify_embedded_elf(elf, eb)
        self.assertEqual(len(proof["segments"]), 4)
        self.assertEqual(proof["segments"][0]["mode"], "exact")
        self.assertEqual(proof["segments"][2]["mode"], "exact")
        self.assertEqual(proof["segments"][3]["mode"], "prefix+ORBI(+0x20)")
        self.assertEqual(sum(s["matched_bytes"] for s in proof["segments"]), proof["matched_bytes"])

    def test_corrupted_exact_segment_rejected(self) -> None:
        elf, eb = make_embed_fixture()
        eb = bytearray(eb)
        eb[0x3940 + 100] ^= 0xFF
        with self.assertRaises(V.VerifyError):
            V.verify_embedded_elf(elf, bytes(eb))

    def test_corrupted_middle_segment_rejected(self) -> None:
        elf, eb = make_embed_fixture()
        eb = bytearray(eb)
        eb[0x3B40 + 7] ^= 0x01
        with self.assertRaises(V.VerifyError):
            V.verify_embedded_elf(elf, bytes(eb))

    def test_corrupted_last_segment_prefix_rejected(self) -> None:
        elf, eb = make_embed_fixture()
        eb = bytearray(eb)
        eb[0x3DE0 + 0x1234] ^= 0x01
        with self.assertRaises(V.VerifyError):
            V.verify_embedded_elf(elf, bytes(eb))

    def test_missing_orbi_at_shifted_position_rejected(self) -> None:
        elf, eb = make_embed_fixture()
        eb = bytearray(eb)
        n = len(V.ORBI_BLOCK_MAGIC)
        eb[0x3DE0 + 0x4020 : 0x3DE0 + 0x4020 + n] = b"\x00" * n
        with self.assertRaises(V.VerifyError):
            V.verify_embedded_elf(elf, bytes(eb))

    def test_unaligned_orbi_not_shifted_rejected(self) -> None:
        # if the ORBI block were placed back at +0x4000 (not +0x4020) the
        # proof must reject because eboot[+0x4020..] != ORBI magic
        elf, eb = make_embed_fixture()
        eb = bytearray(eb)
        n = len(V.ORBI_BLOCK_MAGIC)
        eb[0x3DE0 + 0x4000 : 0x3DE0 + 0x4000 + n] = V.ORBI_BLOCK_MAGIC
        eb[0x3DE0 + 0x4020 : 0x3DE0 + 0x4020 + n] = b"\x00" * n
        with self.assertRaises(V.VerifyError):
            V.verify_embedded_elf(elf, bytes(eb))

    def test_wrong_load_count_rejected(self) -> None:
        segs = [(0x4000, varied_bytes(0x200, 9))]
        elf = make_elf64(segs)
        eb = b"\x00" * 0x4000 + segs[0][1]
        with self.assertRaises(V.VerifyError):
            V.verify_embedded_elf(elf, eb)


class ExpectedPayloadManifestTests(unittest.TestCase):
    def test_expected_payload_tsv_pin_and_rows(self) -> None:
        p = HERE / V.EXPECTED_PAYLOAD_TSV
        raw = p.read_bytes()
        self.assertEqual(hashlib.sha256(raw).hexdigest(), V.EXPECTED_PAYLOAD_SHA256)
        rows = [ln.split("\t") for ln in raw.decode("utf-8").splitlines() if ln]
        self.assertEqual(len(rows), V.PAYLOAD_FILE_COUNT)
        self.assertEqual(sum(int(r[1]) for r in rows), V.PAYLOAD_TOTAL_BYTES)
        self.assertEqual([r[0] for r in rows], sorted(r[0] for r in rows))
        for rel, _b, h in rows:
            self.assertEqual(len(h), 64)
            self.assertNotIn("\\", rel)

    def test_pins_are_self_consistent(self) -> None:
        self.assertEqual(len(V.SHADER_PINS), 7)
        self.assertEqual(len(V.BOOT_PINS), 3)
        self.assertEqual(len(V.MANIFEST_COPIES), 3)
        self.assertEqual(len(V.EBOOT_CREATE_FSELF_INPUT), len(V.EBOOT_CREATE_FSELF_INPUT.strip()))
        self.assertEqual(V.BUNDLE_BUDGET_BYTES - V.BUNDLE_TOTAL_BYTES, V.BUNDLE_HEADROOM_BYTES)
        self.assertEqual(V.BUNDLE_PACK_BYTES + V.BUNDLE_LOOSE_BYTES, V.BUNDLE_TOTAL_BYTES)


def _artifact_dir() -> Path:
    return Path(os.environ.get("A60_PKG_DIR", r"C:\dgps4-a60\work\a60-pkg"))


class LocalArtifactTests(unittest.TestCase):
    """Runs only where the local canonical/control copies exist."""

    def setUp(self) -> None:
        self.dir = _artifact_dir()
        self.elf = self.dir / "canon_a1b86d9f.elf"
        self.eboot = self.dir / "canon_eboot.bin"
        if not (self.elf.is_file() and self.eboot.is_file()):
            self.skipTest("local canonical ELF/eboot copies not present")

    def test_canonical_sha_and_token_scan_pass(self) -> None:
        elf = self.elf.read_bytes()
        eb = self.eboot.read_bytes()
        self.assertEqual(len(elf), V.ELF_BYTES)
        self.assertEqual(hashlib.sha256(elf).hexdigest(), V.ELF_SHA256)
        self.assertEqual(len(eb), V.EBOOT_BYTES)
        self.assertEqual(hashlib.sha256(eb).hexdigest(), V.EBOOT_SHA256)
        es = V.scan_binary_tokens(elf, "elf")
        bs = V.scan_binary_tokens(eb, "eboot")
        self.assertEqual(V.token_violations(es), [])
        self.assertEqual(V.token_violations(bs), [])
        self.assertEqual(es["shader_token_positions"], ["0x5459b5"])
        self.assertEqual(bs["shader_token_positions"], ["0x5452f5"])
        self.assertEqual([t["offset_hex"] for t in bs["drive_tokens"]], ["0x65c1a9"])
        self.assertEqual(bs["drive_tokens"][0]["text"], V.EBOOT_CREATE_FSELF_INPUT)

    def test_canonical_embedded_proof(self) -> None:
        proof = V.verify_embedded_elf(self.elf.read_bytes(), self.eboot.read_bytes())
        self.assertEqual(len(proof["segments"]), 4)
        self.assertEqual(
            [(s["eboot_offset"], s["filesz"], s["mode"]) for s in proof["segments"]],
            [
                (0x3940, 5001232, "exact"),
                (0x4C8950, 1491400, "exact"),
                (0x637A60, 116304, "exact"),
                (0x657A60, 17496, "prefix+ORBI(+0x20)"),
            ],
        )

    def test_bad_elf_controls_are_rejected(self) -> None:
        ctrl = self.dir / "controls"
        if not ctrl.is_dir():
            self.skipTest("controls dir not present")
        for name, role in (
            ("d6942f9a.elf", "elf"),
            ("d6942f9a.eboot.bin", "eboot"),
            ("be81fbd2.elf", "elf"),
            ("be81fbd2.eboot.bin", "eboot"),
        ):
            fp = ctrl / name
            if not fp.is_file():
                continue
            with self.subTest(control=name):
                scan = V.scan_binary_tokens(fp.read_bytes(), role)
                viol = V.token_violations(scan)
                self.assertTrue(viol, f"{name} was not rejected")
                self.assertEqual(scan["shader_token_nulwrapped_count"], 0)
                self.assertGreaterEqual(scan["program_files_count"], 1)

    def test_canonical_eboot_with_mangled_shader_string_rejected(self) -> None:
        # Fail-closed mutation test on the real eboot: replace the clean
        # NUL-bounded token with the exact mangled host string.  A plain
        # substring count is unchanged (still 1) yet the scanner must reject.
        eb = bytearray(self.eboot.read_bytes())
        pos = eb.find(b"\x00/app0/assets/shaders\x00")
        self.assertGreater(pos, 0)
        mangled = b"C:/Program Files/Git/app0/assets/shaders"
        # Keep the surrounding NUL bytes; overwrite the token area.
        region = b"\x00" + mangled + b"\x00"
        if pos + len(region) <= len(eb):
            eb[pos : pos + len(region)] = region
        scan = V.scan_binary_tokens(bytes(eb), "eboot")
        self.assertEqual(scan["shader_token_plain_count"], 1)  # fooled substring
        self.assertEqual(scan["shader_token_nulwrapped_count"], 0)
        self.assertGreaterEqual(scan["program_files_count"], 1)
        self.assertTrue(V.token_violations(scan))


if __name__ == "__main__":
    unittest.main(verbosity=2)
