#!/usr/bin/env python3
"""Tests for tools/ps4/release_gate/verify_live_release_agent51.py (agent-51, p85).

Covers the pure parsers/verifiers with positive and fail-closed negative
controls; the full real-release run is documented in
reports/helpers/p85-agent-51.md.
"""

from __future__ import annotations

import hashlib
import struct
import sys
import tempfile
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
TOOLS_DIR = REPO_ROOT / "tools" / "ps4" / "release_gate"
if str(TOOLS_DIR) not in sys.path:
    sys.path.insert(0, str(TOOLS_DIR))

import verify_live_release_agent51 as v  # noqa: E402

H = "a" * 64


def sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def make_psf(fields: dict[str, bytes]) -> bytes:
    """Build a minimal PSF with UTF-8 string fields."""
    keys = b""
    index = b""
    data = b""
    key_off = 20 + 16 * len(fields)
    data_off = key_off + sum(len(k) + 1 for k in fields)
    for key, val in fields.items():
        kb = key.encode("utf-8") + b"\x00"
        k_off = len(keys)
        keys += kb
        d_off = len(data)
        padded = val + b"\x00" * ((4 - len(val) % 4) % 4)
        data += padded
        index += struct.pack("<HHIII", k_off, 0x0204, len(val), len(padded), d_off)
    header = b"\x00PSF" + struct.pack("<IIII", 0x101, key_off, data_off, len(fields))
    return header + index + keys + data


class SumsAndBuildInfoTests(unittest.TestCase):
    def test_sums_valid(self) -> None:
        res = v.parse_sha256sums(f"{H}  one.bin\n{H} *two.bin\n# note\n")
        self.assertEqual(res["errors"], [])
        self.assertEqual([n for _, n in res["entries"]], ["one.bin", "two.bin"])
        self.assertEqual(res["comments"], ["# note"])

    def test_sums_malformed(self) -> None:
        res = v.parse_sha256sums("XYZ  one.bin\n")
        self.assertTrue(res["errors"])

    def test_sums_duplicate(self) -> None:
        res = v.parse_sha256sums(f"{H}  one.bin\n{H}  one.bin\n")
        self.assertTrue(any("duplicate" in e for e in res["errors"]))

    def test_sums_traversal_rejected(self) -> None:
        self.assertTrue(v.parse_sha256sums(f"{H}  ../evil\n")["errors"])
        self.assertTrue(v.parse_sha256sums(f"{H}  /abs\n")["errors"])
        self.assertTrue(v.parse_sha256sums(f"{H}  a\\b\n")["errors"])

    def test_build_info(self) -> None:
        info = v.parse_build_info("mode=full\nelf_sha256=" + H + "\n# c\n")
        self.assertEqual(info["mode"], "full")
        self.assertEqual(info["elf_sha256"], H)
        self.assertNotIn("# c", info)


class PkgToolParserTests(unittest.TestCase):
    def _log(self) -> str:
        return "\n".join(
            ["[OK]    (Limit) PKG Size @ 0x418"]
            + [f"[OK]    (Hash) X{i} @ 0x{i:X}" for i in range(25)]
            + ["[OK]    (Signature) A @ 0x1000", "[OK]    (Signature) Debug RIF Signature @ 0x29A50"]
        )

    def test_validate_counts(self) -> None:
        pv = v.parse_pkgtool_validate(self._log())
        self.assertEqual((pv["ok"], pv["fail"]), (28, 0))
        self.assertTrue(pv["has_hash_25"] and pv["has_limit_1"] and pv["has_signature_2"])
        self.assertTrue(pv["has_debug_rif"] and pv["has_pkg_size"])
        self.assertIn("Debug RIF Signature @ 0x29A50", pv["last_line"])

    def test_validate_detects_fail(self) -> None:
        pv = v.parse_pkgtool_validate(self._log() + "\n[FAIL]  (Hash) Bad @ 0x1")
        self.assertEqual(pv["fail"], 1)

    def test_listentries(self) -> None:
        lines = ["Offset Size Flags Index Enc? Name"]
        lines += [f"0x{i:X} 0x10 40000000 {i} NAME_{i}" for i in range(12)]
        lines += ["0x2A80 0x1C0 60000000 12 METAS", "0x29D50 0x434 00000000 13 PARAM_SFO",
                  "0x2C190 0x954D 00000000 14 ICON0_PNG"]
        le = v.parse_pkgtool_listentries("\n".join(lines) + "\n")
        self.assertEqual(le["count"], 15)
        self.assertTrue(le["has_param_sfo"] and le["has_icon0_png"])
        self.assertFalse(le["has_digests"])


class PsfAndReleaseApiTests(unittest.TestCase):
    def test_psf_roundtrip(self) -> None:
        blob = make_psf({"TITLE": b"Drunken Goddess Reflux", "APP_VER": b"1.00"})
        psf = v.parse_psf(blob)
        self.assertTrue(psf["ok"], psf["errors"])
        self.assertEqual(psf["fields"]["TITLE"], "Drunken Goddess Reflux")
        self.assertEqual(psf["fields"]["APP_VER"], "1.00")
        self.assertEqual(psf["count"], 2)

    def test_psf_bad_magic(self) -> None:
        psf = v.parse_psf(b"NOPE" + b"\x00" * 40)
        self.assertFalse(psf["ok"])

    def test_release_api_valid(self) -> None:
        raw = {
            "tag_name": v.PKG_TAG, "id": 504042956, "draft": False, "prerelease": True,
            "target_commitish": v.TARGET_COMMIT, "published_at": "2026-12-30T14:24:03Z",
            "assets": [{"name": "a.bin", "size": 3, "digest": "sha256:" + H, "state": "uploaded", "id": 1}],
        }
        meta = v.parse_release_api(raw, v.PKG_TAG, 504042956)
        self.assertEqual(meta["errors"], [])
        self.assertEqual(meta["asset_count"], 1)
        self.assertEqual(meta["total_bytes"], 3)

    def test_release_api_rejects_draft_and_bad_digest(self) -> None:
        raw = {
            "tag_name": v.PKG_TAG, "id": 504042956, "draft": True, "prerelease": False,
            "target_commitish": "deadbeef",
            "assets": [
                {"name": "a.bin", "size": 3, "digest": "sha256:xyz", "state": "starter"},
                {"name": "../b.bin", "size": 1, "digest": "sha256:" + H, "state": "uploaded"},
                {"name": "a.bin", "size": 1, "digest": "sha256:" + H, "state": "uploaded"},
                {"name": "a.bin", "size": 1, "digest": "sha256:" + H, "state": "uploaded"},
            ],
        }
        meta = v.parse_release_api(raw, v.PKG_TAG, 504042956)
        self.assertTrue(meta["errors"])


class JoinAndManifestTests(unittest.TestCase):
    def test_join_and_tamper(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            d = Path(td)
            (d / "p1").write_bytes(b"abc")
            (d / "p2").write_bytes(b"def")
            j = v.join_and_hash([d / "p1", d / "p2"], d / "out.bin")
            self.assertEqual(j["sha256"], sha(b"abcdef"))
            self.assertEqual(j["bytes"], 6)
            self.assertEqual(j["magic"], "61626364")
            (d / "p2").write_bytes(b"xyz")
            j2 = v.join_and_hash([d / "p1", d / "p2"], d / "out2.bin")
            self.assertNotEqual(j2["sha256"], j["sha256"])

    def test_manifest_rejects_bogus(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            res = v.verify_bundle_manifest({"schema": "bogus", "packs": [], "entries": []}, Path(td), {})
            self.assertFalse(res["ok"])
            self.assertGreaterEqual(len(res["errors"]), 3)

    def test_manifest_detects_pinned_pack_mismatch(self) -> None:
        pack = {"id": "core", "path": "packs/core.dgpack", "bytes": 1, "sha256": "b" * 64}
        man = {"schema": "dg.asset-manifest/1", "build_id": "game-bundle-v2",
               "packs": [pack] * 10, "entries": [{}] * 2681}
        with tempfile.TemporaryDirectory() as td:
            res = v.verify_bundle_manifest(man, Path(td), {})
            self.assertFalse(res["ok"])
            self.assertTrue(any("pinned" in e for e in res["errors"]))

    def test_checks_counter(self) -> None:
        c = v.Checks()
        c.add("a", True, "ok")
        c.eq("b", 1, 2)
        self.assertEqual(c.summary(), {"total": 2, "passed": 1, "failed": 1})
        self.assertEqual(len(c.failures()), 1)

    def test_sha256_file(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / "f.bin"
            p.write_bytes(b"hello")
            self.assertEqual(v.sha256_file(p), sha(b"hello"))


if __name__ == "__main__":
    unittest.main()
