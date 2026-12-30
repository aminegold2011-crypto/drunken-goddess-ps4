#!/usr/bin/env python3
"""Unit tests for tools/ps4/p93/agent30/verify_v21_repack.py (task p93 helper).

Synthetic, tiny fixtures only; no original game content is read or produced.
Tests cover the deterministic parsers, the Checks helper (including the
``ok=`` keyword regression that collided with the ``ok`` positional parameter),
fail-closed behavior on empty inputs, and the pinned v2.1 shader/extras sets.

Run from the repository root:
    python tests/ps4/test_verify_v21_repack_agent30.py -v
    python -m unittest tests.ps4.test_verify_v21_repack_agent30 -v
"""
from __future__ import annotations

import contextlib
import io
import json
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO_ROOT = HERE.parents[1]
TOOL_DIR = REPO_ROOT / "tools" / "ps4" / "p93" / "agent30"
if str(TOOL_DIR) not in sys.path:
    sys.path.insert(0, str(TOOL_DIR))

import verify_v21_repack as vr  # noqa: E402


class ChecksTests(unittest.TestCase):
    def test_add_accepts_ok_keyword_in_data(self) -> None:
        # Regression: Checks.add's second positional parameter must not be
        # named ``ok`` because callers pass ok=<count> in **data.
        checks = vr.Checks()
        self.assertTrue(checks.add("pkg.validate", True, "28 OK", ok=28, fail=0))
        self.assertFalse(checks.add("pkg.validate.bad", False, "bad", ok=1, fail=2))
        summary = checks.summary()
        self.assertEqual(summary, {"total": 2, "passed": 1, "failed": 1, "ok": False})
        self.assertEqual(checks.items[0]["data"], {"ok": 28, "fail": 0})

    def test_empty_checks_not_ok(self) -> None:
        self.assertFalse(vr.Checks().summary()["ok"])


class ParserTests(unittest.TestCase):
    def test_parse_pkg_listentries_with_optional_enc_column(self) -> None:
        text = "\n".join(
            [
                "Offset      Size      Flags      Index Enc? Name",
                "0x2C40      0x1C0     40000000   0          DIGESTS",
                "0x2800      0x100     E0000000   2     3    IMAGE_KEY",
                "0x29D50     0x434     00000000   9          PARAM_SFO",
                "0x2C190     0x954D    00000000   13         ICON0_PNG",
                "",
            ]
        )
        entries = vr.parse_pkg_listentries(text)
        names = [e["name"] for e in entries]
        self.assertEqual(names, ["DIGESTS", "IMAGE_KEY", "PARAM_SFO", "ICON0_PNG"])

    def test_parse_sha256sums_ignores_comment_lines_and_stars(self) -> None:
        digest_a = "a" * 64
        digest_b = "b" * 64
        text = "\n".join(
            [
                "# full_package=x.pkg bytes=10 sha256=deadbeef",
                "# split parts concatenate in listed order",
                f"{digest_a}  file-a.bin",
                f"{digest_b} *dir/file-b.bin",
                "not-a-hash  something.txt",
                "",
            ]
        )
        sums = vr.parse_sha256sums_text(text)
        self.assertEqual(sums, {"file-a.bin": digest_a, "dir/file-b.bin": digest_b})

    def test_parse_pkg_validate_log_counts(self) -> None:
        text = "\n".join(
            [
                "[OK]    (Hash) A",
                "[OK]    (Hash) B",
                "[FAIL]  (Signature) C",
                "  [OK] indented not counted",
                "",
            ]
        )
        self.assertEqual(vr.parse_pkg_validate_log(text), (2, 1))


class PinnedSetTests(unittest.TestCase):
    def test_v21_shader_set_equals_baseline_plus_scene3d_pair(self) -> None:
        self.assertEqual(set(vr.EXPECTED_SHADERS_V21), set(vr.BASELINE_SHADERS) | set(vr.SCENE3D_SHADERS))
        self.assertEqual(
            set(vr.EXPECTED_SHADERS_V21) - set(vr.BASELINE_SHADERS),
            {"dg_scene3d.frag.sb", "dg_scene3d.vert.sb"},
        )
        self.assertEqual(len(vr.EXPECTED_SHADERS_V21), 7)

    def test_expected_extras_v21_has_7_shaders_and_prepared_manifest(self) -> None:
        extras = vr.expected_extras_v21()
        paths = [e["path"] for e in extras]
        self.assertEqual(len(extras), 8)
        self.assertEqual(paths, sorted(paths))
        self.assertIn("assets/prepared_movies_manifest.json", paths)
        self.assertEqual(
            sum(1 for e in extras if e["path"].startswith("assets/shaders/")), 7
        )
        total = sum(e["bytes"] for e in extras)
        self.assertEqual(
            total,
            vr.PREPARED_MANIFEST_BYTES + sum(size for size, _ in vr.EXPECTED_SHADERS_V21.values()),
        )


class FailClosedTests(unittest.TestCase):
    def test_v21_verify_missing_inputs_returns_2(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            argv = [
                "v21-verify",
                "--elf", str(root / "missing.elf"),
                "--expected-elf-sha256", "0" * 64,
                "--expected-elf-bytes", "123",
                "--shader-manifest", str(root / "missing-shader-manifest.json"),
                "--shader-dir", str(root / "missing-shaders"),
                "--reference-dir", str(root / "missing-reference"),
                "--bundle-dir", str(root / "missing-bundle"),
                "--independent-out", str(root / "missing-indep-out"),
                "--independent-extract", str(root / "missing-indep-extract"),
                "--owner-assets-dir", str(root / "missing-owner-assets"),
                "--owner-joined-pkg", str(root / "missing-owner.pkg"),
                "--owner-extract", str(root / "missing-owner-extract"),
                "--owner-release-json", str(root / "missing-gh.json"),
                "--pkgtool", str(root / "missing-pkgtool.exe"),
                "--p30-verifier", str(root / "missing-p30.py"),
                "--json-out", str(root / "out.json"),
            ]
            buf = io.StringIO()
            with contextlib.redirect_stdout(buf):
                rc = vr.main(argv)
            self.assertEqual(rc, 2)
            payload = json.loads((root / "out.json").read_text(encoding="utf-8"))
            self.assertEqual(payload["schema"], vr.SCHEMA)
            self.assertGreater(payload["summary"]["total"], 0)
            self.assertGreater(payload["summary"]["failed"], 0)
            # Only the static shader-set property can pass without inputs.
            self.assertLessEqual(payload["summary"]["passed"], 1)
            self.assertFalse(payload["summary"]["ok"])

    def test_v20_control_missing_inputs_returns_2(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            assets = root / "assets"
            assets.mkdir()
            argv = [
                "v20-control",
                "--assets-dir", str(assets),
                "--joined-pkg", str(root / "missing.pkg"),
                "--extract-dir", str(root / "missing-extract"),
                "--reference-dir", str(root / "missing-reference"),
                "--pkgtool", str(root / "missing-pkgtool.exe"),
                "--p30-verifier", str(root / "missing-p30.py"),
                "--json-out", str(root / "out.json"),
            ]
            buf = io.StringIO()
            with contextlib.redirect_stdout(buf):
                rc = vr.main(argv)
            self.assertEqual(rc, 2)
            payload = json.loads((root / "out.json").read_text(encoding="utf-8"))
            self.assertEqual(payload["schema"], vr.CONTROL_SCHEMA)
            self.assertFalse(payload["summary"]["ok"])
            self.assertGreater(payload["summary"]["total"], 0)

    def test_verify_reference_dir_rejects_wrong_label(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            files = {
                "manifest.json": b"m",
                "bundle_lock.json": b"l",
                "sha256_index.json": b"s",
                "SHA256SUMS": b"x",
            }
            for name, data in files.items():
                (root / name).write_bytes(data)
            # Hash pins fail first, so additionally assert the caller gets FAIL.
            (root / "reference.json").write_text(
                json.dumps({"label": "wrong", "schema": "x"}), encoding="utf-8"
            )
            checks = vr.Checks()
            vr.verify_reference_dir(checks, "ref", root)
            self.assertFalse(checks.summary()["ok"])
            ids = {i["id"] for i in checks.items}
            self.assertIn("ref.reference_label", ids)
            self.assertIn("ref.reference_label", {i["id"] for i in checks.failed})


if __name__ == "__main__":
    unittest.main(verbosity=2)
