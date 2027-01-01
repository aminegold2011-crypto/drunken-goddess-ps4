#!/usr/bin/env python3
"""Unit tests for tools/ps4/release_gate/verify_full_file_delivery_agent58.py.

Run:
  python -m unittest discover -s tests/ps4 -p "test_verify_full_file_delivery_agent58.py"

All fixtures are synthetic bytes; no game payload.
"""

from __future__ import annotations

import hashlib
import json
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
GATE_DIR = REPO_ROOT / "tools" / "ps4" / "release_gate"
if str(GATE_DIR) not in sys.path:
    sys.path.insert(0, str(GATE_DIR))

import verify_full_file_delivery_agent58 as d  # noqa: E402


class DeliveryToolTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = Path(tempfile.mkdtemp(prefix="dg_a58_delivery_"))
        self.payload = d.PKG_MAGIC + b"synthetic-interim-payload" * 10
        self.name = "TEST-INCOMPLETE-NOT-RELEASE-interim-deadbeef.pkg"
        self.pkg = self.tmp / self.name
        self.pkg.write_bytes(self.payload)
        self.sha = hashlib.sha256(self.payload).hexdigest()
        self.md5 = hashlib.md5(self.payload).hexdigest()
        self.size = len(self.payload)
        self.meta = self.tmp / "delivery.json"
        self._write_meta()
        self._saved = {
            k: getattr(d, k)
            for k in ("INTERIM_PKG_SHA256", "INTERIM_PKG_BYTES", "INTERIM_PKG_MD5",
                      "INTERIM_DELIVERY_NAME")
        }
        d.INTERIM_PKG_SHA256 = self.sha
        d.INTERIM_PKG_BYTES = self.size
        d.INTERIM_PKG_MD5 = self.md5
        d.INTERIM_DELIVERY_NAME = self.name

    def tearDown(self) -> None:
        for k, v in self._saved.items():
            setattr(d, k, v)
        shutil.rmtree(self.tmp, ignore_errors=True)

    def _write_meta(self, **overrides) -> None:
        meta = {
            "downloadPage": "https://gofile.io/d/izfkEH6A",
            "contentCode": "QvtaBV7M",
            "name": self.name,
            "size": self.size,
            "md5": self.md5,
            "sha256": self.sha,
            "label": "TEST-INCOMPLETE-NOT-RELEASE",
        }
        meta.update(overrides)
        self.meta.write_text(json.dumps(meta), encoding="utf-8")

    def run_tool(self, *extra: str, mode: str = "interim", use_meta: bool = True) -> tuple[int, dict]:
        out = self.tmp / "out.json"
        argv = ["--mode", mode, "--file", str(self.pkg), "--json-out", str(out)]
        if use_meta:
            argv += ["--delivery-json", str(self.meta)]
        argv += list(extra)
        rc = d.main(argv)
        return rc, json.loads(out.read_text(encoding="utf-8"))

    def test_interim_pass(self) -> None:
        rc, data = self.run_tool()
        self.assertEqual(rc, 0, data.get("failures"))
        self.assertEqual(data["verdict"], "FULL_FILE_DELIVERY_PASS")
        self.assertEqual(data["observed"]["sha256"], self.sha)
        self.assertEqual(data["observed"]["md5"], self.md5)
        self.assertEqual(data["summary"]["failed"], 0)

    def test_wrong_expected_sha_fails(self) -> None:
        d.INTERIM_PKG_SHA256 = "0" * 64
        rc, data = self.run_tool()
        self.assertEqual(rc, 1)
        self.assertEqual(data["verdict"], "FULL_FILE_DELIVERY_FAIL")
        self.assertTrue(any(f["name"] == "file.sha256" for f in data["failures"]))

    def test_missing_label_in_filename_fails(self) -> None:
        plain = self.tmp / "renamed.pkg"
        plain.write_bytes(self.payload)
        d.INTERIM_PKG_SHA256 = self.sha
        self._write_meta(name=plain.name)
        out = self.tmp / "out.json"
        rc = d.main(["--mode", "interim", "--file", str(plain),
                     "--delivery-json", str(self.meta), "--json-out", str(out)])
        self.assertEqual(rc, 1)
        data = json.loads(out.read_text(encoding="utf-8"))
        self.assertTrue(any(f["name"] == "label.filename" for f in data["failures"]))

    def test_metadata_md5_mismatch_fails(self) -> None:
        self._write_meta(md5="0" * 32)
        rc, data = self.run_tool()
        self.assertEqual(rc, 1)
        self.assertTrue(any(f["name"] == "delivery.md5" for f in data["failures"]))

    def test_metadata_page_must_be_gofile(self) -> None:
        self._write_meta(downloadPage="https://example.invalid/file")
        rc, data = self.run_tool()
        self.assertEqual(rc, 1)
        self.assertTrue(any(f["name"] == "delivery.downloadPage" for f in data["failures"]))

    def test_non_pkg_magic_fails(self) -> None:
        bad = b"NOPE" + self.payload[4:]
        self.pkg.write_bytes(bad)
        d.INTERIM_PKG_SHA256 = hashlib.sha256(bad).hexdigest()
        d.INTERIM_PKG_BYTES = len(bad)
        self.md5 = hashlib.md5(bad).hexdigest()
        d.INTERIM_PKG_MD5 = self.md5
        self._write_meta(md5=self.md5, sha256=d.INTERIM_PKG_SHA256, size=len(bad))
        rc, data = self.run_tool()
        self.assertEqual(rc, 1)
        self.assertTrue(any(f["name"] == "file.magic" for f in data["failures"]))

    def test_missing_file_fails(self) -> None:
        self.pkg.unlink()
        rc, data = self.run_tool()
        self.assertEqual(rc, 1)
        self.assertTrue(any(f["name"] == "file.exists" for f in data["failures"]))

    def test_generic_requires_expectations(self) -> None:
        rc = d.main(["--mode", "generic", "--file", str(self.pkg)])
        self.assertEqual(rc, 2)

    def test_generic_pass(self) -> None:
        rc, data = self.run_tool("--expected-sha256", self.sha,
                                 "--expected-bytes", str(self.size),
                                 mode="generic", use_meta=False)
        self.assertEqual(rc, 0, data.get("failures"))
        self.assertEqual(data["verdict"], "FULL_FILE_DELIVERY_PASS")

    def _final_fixture(self) -> tuple[Path, str]:
        final_name = "IV0000-DGOD00001_00-DRUNKENGODDESS00.pkg"
        final_pkg = self.tmp / final_name
        self.pkg.rename(final_pkg)
        self.pkg = final_pkg
        self._write_meta(name=final_name, downloadPage="https://gofile.io/d/mIkbc6ge",
                         contentCode="mIkbc6ge",
                         label="final single-file release (official link)")
        return final_pkg, final_name

    def test_generic_final_metadata_pass(self) -> None:
        self._final_fixture()
        rc, data = self.run_tool("--expected-sha256", self.sha,
                                 "--expected-bytes", str(self.size),
                                 mode="generic")
        self.assertEqual(rc, 0, data.get("failures"))
        self.assertEqual(data["verdict"], "FULL_FILE_DELIVERY_PASS")
        names = {c["name"] for c in data["checks"] if c["ok"]}
        self.assertIn("delivery.contentCode", names)
        self.assertIn("delivery.sha256", names)
        self.assertIn("delivery.md5", names)
        self.assertIn("delivery.name_not_interim", names)

    def test_generic_final_rejects_interim_label_or_name(self) -> None:
        self._final_fixture()
        self._write_meta(name=self.pkg.name, downloadPage="https://gofile.io/d/mIkbc6ge",
                         contentCode="mIkbc6ge", label="TEST-INCOMPLETE-NOT-RELEASE (bad)")
        rc, data = self.run_tool("--expected-sha256", self.sha,
                                 "--expected-bytes", str(self.size),
                                 mode="generic")
        self.assertEqual(rc, 1)
        self.assertTrue(any(f["name"] == "delivery.label_metadata" for f in data["failures"]))
        self._write_meta(name="TEST-INCOMPLETE-NOT-RELEASE-x.pkg",
                         downloadPage="https://gofile.io/d/mIkbc6ge",
                         contentCode="mIkbc6ge", label="final")
        rc, data = self.run_tool("--expected-sha256", self.sha,
                                 "--expected-bytes", str(self.size),
                                 mode="generic")
        self.assertEqual(rc, 1)
        self.assertTrue(any(f["name"] == "delivery.name_not_interim"
                            for f in data["failures"]))

    def test_generic_final_rejects_hash_mismatch(self) -> None:
        self._final_fixture()
        self._write_meta(name=self.pkg.name, downloadPage="https://gofile.io/d/mIkbc6ge",
                         contentCode="mIkbc6ge", label="final",
                         sha256="0" * 64, md5="0" * 32)
        rc, data = self.run_tool("--expected-sha256", self.sha,
                                 "--expected-bytes", str(self.size),
                                 mode="generic")
        self.assertEqual(rc, 1)
        names = {f["name"] for f in data["failures"]}
        self.assertIn("delivery.sha256", names)
        self.assertIn("delivery.md5", names)


if __name__ == "__main__":
    unittest.main()
