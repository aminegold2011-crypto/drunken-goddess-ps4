#!/usr/bin/env python3
"""Unit tests for the PS4 GNM shader-binary gate (P12-B).

These tests build synthetic seven-shader ``.sb`` sets in a temporary directory
(matching the opengnm-psbc container layout documented in
``opengnm-psbc/include/pssl_types.h`` and ``gnm_shaderbinary.h``) and verify
that ``scripts/ps4/opengnm/validate_sb.py``:

* accepts the canonical seven-shader GNM set (including the dg_scene3d pair);
* rejects the stale pre-p23 five-shader set (missing dg_scene3d.vert/frag);
* writes the manifest with deterministic CRLF bytes on every host;
* rejects corruption in the PSSL header, GNM shader file header and OrbShdr
  trailer that the legacy CRC-only check did not cover.

Run:
    python -m unittest discover -s tests/ps4 -p "test_validate_sb.py" -v
"""
from __future__ import annotations

import hashlib
import importlib.util
import json
import struct
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
VALIDATOR = REPO_ROOT / "scripts/ps4/opengnm/validate_sb.py"
COMPILE_SHADERS = REPO_ROOT / "src/render/ps4/scripts/compile_shaders.py"
SHADER_SRC_DIR = REPO_ROOT / "src/render/ps4/shaders"

GNM_SHADER_VERTEX = 1
GNM_SHADER_PIXEL = 2
GNM_SHB_PS = 0
GNM_SHB_VS_VS = 1

OLD_FIVE = [
    "clear.frag.sb",
    "dg_2d.vert.sb",
    "dg_2d.frag.sb",
    "tri_static.vert.sb",
    "tri_static.frag.sb",
]


def load_module(path: Path, name: str):
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


validate_sb = load_module(VALIDATOR, "validate_sb_under_test")


def make_sb(stage: int, target: int = 1, code_size: int = 68) -> bytes:
    """Build a synthetic .sb container with a valid PS4 CRC32."""
    pssl = bytearray(0x24)
    pssl[0] = 0
    pssl[1] = 4
    pssl[12] = 0 if stage == GNM_SHADER_VERTEX else 1
    pssl[13] = 1
    shspecific_size = 64
    gnm = struct.pack(
        "<IHHBBBBI",
        0x72646853,  # GNM_SHADER_FILE_HEADER_ID "Shdr"
        7,
        2,
        stage,
        shspecific_size // 4,
        0,
        target,
        0,
    )
    code = bytes((i * 7 + 3) & 0xFF for i in range(code_size))
    pssl_codesize = len(gnm) + shspecific_size + code_size + 0x1C
    struct.pack_into("<I", pssl, 16, pssl_codesize)
    orb = bytearray(0x1C)
    orb[0:7] = b"OrbShdr"
    orb[7] = 7
    binary_type = GNM_SHB_VS_VS if stage == GNM_SHADER_VERTEX else GNM_SHB_PS
    flags = 1 | (binary_type << 2) | (code_size << 8)
    struct.pack_into("<I", orb, 8, flags)
    struct.pack_into("<I", orb, 16, 0x383D5214)
    struct.pack_into("<I", orb, 20, 0x16E03E8C)
    pad = bytes((-code_size) & 7)
    crc = validate_sb.ps4_crc32(code + pad + bytes(orb[:24]))
    struct.pack_into("<I", orb, 24, crc)
    return (
        bytes(pssl)
        + gnm
        + bytes(shspecific_size)
        + code
        + bytes(orb)
        + bytes(0x1C)
    )


class ValidateSbTests(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.tmp = Path(self._tmp.name)

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def make_dir(self, label: str, names: list[str] | None = None) -> Path:
        d = self.tmp / label
        d.mkdir()
        for name in names if names is not None else list(validate_sb.REQUIRED_SHADERS):
            (d / name).write_bytes(make_sb(validate_sb.REQUIRED_SHADERS[name]))
        return d

    def run_validator(
        self, sb_dir: Path, manifest: Path | None = None, extra: list[str] | None = None
    ) -> subprocess.CompletedProcess:
        cmd = [sys.executable, str(VALIDATOR), "--sb-dir", str(sb_dir)]
        if manifest is not None:
            cmd += ["--manifest", str(manifest)]
        if extra:
            cmd += extra
        return subprocess.run(cmd, capture_output=True, text=True)

    def test_valid_seven_shader_set_writes_deterministic_crlf_manifest(self) -> None:
        sb_dir = self.make_dir("valid7")
        manifest = self.tmp / "manifest.json"
        proc = self.run_validator(sb_dir, manifest)
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertIn("7 shader binary(ies) valid", proc.stdout)

        data = manifest.read_bytes()
        self.assertTrue(data.startswith(b"{\r\n"))
        self.assertTrue(data.endswith(b"\r\n"))
        stripped = data.replace(b"\r\n", b"")
        self.assertNotIn(b"\n", stripped, "manifest must use CRLF on every host")
        self.assertNotIn(b"\r", stripped, "manifest must not contain lone CR bytes")

        parsed = json.loads(data.decode("utf-8"))
        self.assertEqual(parsed["schema"], 1)
        self.assertEqual(parsed["target"], "base")
        self.assertEqual(parsed["gnm_target_mode"], 1)
        files = [entry["file"] for entry in parsed["shaders"]]
        self.assertEqual(files, sorted(validate_sb.REQUIRED_SHADERS))
        for entry in parsed["shaders"]:
            actual = hashlib.sha256((sb_dir / entry["file"]).read_bytes()).hexdigest()
            self.assertEqual(entry["sha256"], actual)

        manifest2 = self.tmp / "manifest2.json"
        proc2 = self.run_validator(sb_dir, manifest2)
        self.assertEqual(proc2.returncode, 0, proc2.stderr)
        self.assertEqual(manifest.read_bytes(), manifest2.read_bytes())

    def test_stale_five_shader_set_is_rejected(self) -> None:
        self.assertTrue(set(OLD_FIVE) < set(validate_sb.REQUIRED_SHADERS))
        sb_dir = self.make_dir("stale5", OLD_FIVE)
        manifest = self.tmp / "stale5.json"
        proc = self.run_validator(sb_dir, manifest)
        self.assertNotEqual(proc.returncode, 0)
        self.assertIn("missing required shader", proc.stderr)
        self.assertIn("dg_scene3d.frag.sb", proc.stderr)
        self.assertIn("dg_scene3d.vert.sb", proc.stderr)
        self.assertFalse(manifest.exists())

    def test_stale_five_only_passes_with_explicit_opt_out(self) -> None:
        sb_dir = self.make_dir("stale5_optout", OLD_FIVE)
        manifest = self.tmp / "stale5_optout.json"
        proc = self.run_validator(sb_dir, manifest, ["--allow-missing-required"])
        self.assertEqual(proc.returncode, 0, proc.stderr)
        parsed = json.loads(manifest.read_text(encoding="utf-8"))
        self.assertEqual(len(parsed["shaders"]), 5)

    def test_stale_extra_shader_blob_is_rejected(self) -> None:
        for extra_name in ("old_blob.frag.sb", "legacy.unknown.sb"):
            with self.subTest(extra=extra_name):
                sb_dir = self.make_dir(f"extra_{extra_name.replace('.', '_')}")
                (sb_dir / extra_name).write_bytes(
                    make_sb(GNM_SHADER_PIXEL)
                )
                manifest = self.tmp / f"extra_{extra_name.replace('.', '_')}.json"
                proc = self.run_validator(sb_dir, manifest)
                self.assertNotEqual(proc.returncode, 0, proc.stdout)
                self.assertIn("unexpected shader", proc.stderr)
                self.assertIn(extra_name, proc.stderr)
                self.assertFalse(manifest.exists())

    def test_pssl_header_corruption_is_rejected(self) -> None:
        cases = [
            ("pssl_vermajor", 0x00, "PSSL version"),
            ("pssl_verminor", 0x01, "PSSL version"),
            ("pssl_shadertype", 0x0C, "PSSL shader type"),
            ("pssl_codetype", 0x0D, "PSSL code type"),
            ("pssl_codesize", 0x10, "PSSL codesize"),
            ("pssl_stageinfo", 0x14, "PSSL stage/system attributes"),
            ("pssl_sysattr_0x20", 0x20, "PSSL stage/system attributes"),
        ]
        for label, offset, expected in cases:
            with self.subTest(label=label):
                sb_dir = self.make_dir(label)
                target = sb_dir / "clear.frag.sb"
                data = bytearray(target.read_bytes())
                data[offset] ^= 0x01
                target.write_bytes(bytes(data))
                proc = self.run_validator(sb_dir)
                self.assertNotEqual(proc.returncode, 0, proc.stdout)
                self.assertIn(expected, proc.stderr)

    def test_gnm_header_corruption_is_rejected(self) -> None:
        cases = [
            ("gnm_vermajor", 0x24 + 4, "GNM shader file header version"),
            ("gnm_verminor", 0x24 + 6, "GNM shader file header version"),
            ("gnm_auxdata", 0x24 + 10, "auxdata/unused"),
            ("gnm_unused", 0x24 + 12, "auxdata/unused"),
        ]
        for label, offset, expected in cases:
            with self.subTest(label=label):
                sb_dir = self.make_dir(label)
                target = sb_dir / "dg_2d.vert.sb"
                data = bytearray(target.read_bytes())
                data[offset] ^= 0x01
                target.write_bytes(bytes(data))
                proc = self.run_validator(sb_dir)
                self.assertNotEqual(proc.returncode, 0, proc.stdout)
                self.assertIn(expected, proc.stderr)

    def test_orbshdr_trailer_corruption_is_rejected(self) -> None:
        # Synthetic file: 0x24 PSSL + 0x10 GNM + 64 shader hdr + 68 code + 28 OrbShdr + 28 param
        orb_off = 0x24 + 0x10 + 64 + 68
        cases = [
            ("orb_version", orb_off + 7, "OrbShdr version"),
            ("orb_ispsslcg", orb_off + 8, "ispsslcg flag"),
            ("orb_binary_type", orb_off + 8, "OrbShdr binary type"),
        ]
        for label, offset, expected in cases:
            with self.subTest(label=label):
                sb_dir = self.make_dir(label)
                target = sb_dir / "dg_2d.vert.sb"
                data = bytearray(target.read_bytes())
                if label == "orb_binary_type":
                    # Flip bit 2 (type field is bits 2..5): VS_VS(1) -> PS(0)
                    data[offset] ^= 0x04
                else:
                    data[offset] ^= 0x01
                target.write_bytes(bytes(data))
                proc = self.run_validator(sb_dir)
                self.assertNotEqual(proc.returncode, 0, proc.stdout)
                self.assertIn(expected, proc.stderr)

    def test_trailing_bytes_after_param_block_are_rejected(self) -> None:
        sb_dir = self.make_dir("trailing")
        target = sb_dir / "clear.frag.sb"
        target.write_bytes(target.read_bytes() + b"\x00\x00\x00\x00")
        proc = self.run_validator(sb_dir)
        self.assertNotEqual(proc.returncode, 0)
        self.assertTrue(
            "PSSL codesize" in proc.stderr or "OrbShdr" in proc.stderr,
            proc.stderr,
        )

    def test_compile_shaders_gnm_set_matches_validator_and_sources(self) -> None:
        compile_shaders = load_module(COMPILE_SHADERS, "compile_shaders_under_test")
        gnm = [entry for entry in compile_shaders.SHADERS if entry[3]]
        gnm_sb_names = {f"{stem}.sb" for stem, _, _, _ in gnm}
        self.assertEqual(gnm_sb_names, set(validate_sb.REQUIRED_SHADERS))
        for stem, _glsl_stage, _psbc_stage, _is_gnm in gnm:
            self.assertTrue(
                (SHADER_SRC_DIR / f"{stem}.glsl").is_file(),
                f"missing GLSL source for {stem}",
            )


if __name__ == "__main__":
    unittest.main(verbosity=2)
