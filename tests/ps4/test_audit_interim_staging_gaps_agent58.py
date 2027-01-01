#!/usr/bin/env python3
"""Unit tests for tools/ps4/release_gate/audit_interim_staging_gaps_agent58.py.

Run:
  python -m unittest discover -s tests/ps4 -p "test_audit_interim_staging_gaps_agent58.py"

All fixtures are synthetic (tiny generated MP4 boxes / JSON), never game data.
"""

from __future__ import annotations

import hashlib
import json
import shutil
import struct
import sys
import tempfile
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
GATE_DIR = REPO_ROOT / "tools" / "ps4" / "release_gate"
if str(GATE_DIR) not in sys.path:
    sys.path.insert(0, str(GATE_DIR))

import audit_interim_staging_gaps_agent58 as a  # noqa: E402


def make_mp4(width: int, height: int, tag: bytes = b"") -> bytes:
    ftyp_body = b"isom" + tag
    ftyp = struct.pack(">I4s", 8 + len(ftyp_body), b"ftyp") + ftyp_body
    tkhd_body = b"\x00" * 76 + struct.pack(">II", int(width * 65536), int(height * 65536))
    tkhd = struct.pack(">I4s", 8 + len(tkhd_body), b"tkhd") + tkhd_body
    trak = struct.pack(">I4s", 8 + len(tkhd), b"trak") + tkhd
    moov = struct.pack(">I4s", 8 + len(trak), b"moov") + trak
    return ftyp + moov


class Mp4ParserTests(unittest.TestCase):
    def test_find_tkhd_dimensions(self) -> None:
        self.assertEqual(a.mp4_tkhd_dimensions(make_mp4(1280, 720)), (1280.0, 720.0))
        self.assertEqual(a.mp4_tkhd_dimensions(make_mp4(1920, 1080)), (1920.0, 1080.0))
        self.assertIsNone(a.mp4_tkhd_dimensions(b"not an mp4"))
        self.assertIsNone(a.mp4_tkhd_dimensions(b""))


class StagingFixture:
    def __init__(self, root: Path, mismatches: tuple[int, ...] = a.INTERIM_MISMATCH_INDICES,
                 staged_dims: tuple[int, int] = (1280, 720)) -> None:
        self.root = root
        self.mismatches = tuple(mismatches)
        self.manifest_copies: list[Path] = []
        self.expected_total = 0
        self.actual_total = 0
        self._build(staged_dims)

    def _build(self, staged_dims: tuple[int, int]) -> None:
        entries = []
        actual_total = 0
        claimed_total = 0
        for idx in range(85):
            payload = make_mp4(staged_dims[0], staged_dims[1], bytes([idx]))
            rel = f"movies/movie_{idx:02d}.mp4"
            path = self.root / rel
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(payload)
            sha = hashlib.sha256(payload).hexdigest()
            size = len(payload)
            actual_total += size
            if idx in self.mismatches:
                claimed = {
                    "bytes": size + 1000,
                    "sha256": ("%064x" % (idx + 1)),
                    "width": 1920,
                    "height": 1080,
                }
            else:
                claimed = {"bytes": size, "sha256": sha,
                           "width": staged_dims[0], "height": staged_dims[1]}
            claimed_total += claimed["bytes"]
            entries.append({
                "index": idx,
                "filename": f"fake_{idx:02d}.mp4",
                "action": "copy" if idx in self.mismatches else "transcode",
                "output_relpath": rel,
                "output": claimed,
            })
        self.actual_total = actual_total
        self.claimed_total = claimed_total
        manifest = {
            "schema": "dg.video-prepared-manifest/1",
            "policy": "action",
            "summary": {"outputs": 85, "output_bytes": claimed_total},
            "videos": entries,
        }
        data = json.dumps(manifest, indent=1).encode("utf-8")
        for rel in a.MANIFEST_RELPATHS:
            path = self.root / rel
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(data)
            self.manifest_copies.append(path)
        self.manifest_sha = hashlib.sha256(data).hexdigest()
        self.manifest_bytes = len(data)

    def add_boot(self, pins: list[tuple[str, int, str]], contents: dict[str, bytes]) -> None:
        for rel, content in contents.items():
            path = self.root / rel
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(content)


class InterimGapModeTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = Path(tempfile.mkdtemp(prefix="dg_a58_gaps_"))
        self.fixture = StagingFixture(self.tmp / "uroot")
        self._saved = {
            k: getattr(a, k)
            for k in (
                "INTERIM_MANIFEST_SHA256",
                "INTERIM_MANIFEST_BYTES",
                "INTERIM_MANIFEST_OUTPUT_BYTES",
                "INTERIM_ACTUAL_MOVIE_BYTES",
                "INTERIM_MISMATCH_INDICES",
                "BOOT_FILE_PINS",
            )
        }
        a.INTERIM_MANIFEST_SHA256 = self.fixture.manifest_sha
        a.INTERIM_MANIFEST_BYTES = self.fixture.manifest_bytes
        a.INTERIM_MANIFEST_OUTPUT_BYTES = self.fixture.claimed_total
        a.INTERIM_ACTUAL_MOVIE_BYTES = self.fixture.actual_total
        a.INTERIM_MISMATCH_INDICES = a.INTERIM_MISMATCH_INDICES

    def tearDown(self) -> None:
        for k, v in self._saved.items():
            setattr(a, k, v)
        shutil.rmtree(self.tmp, ignore_errors=True)

    def run_audit(self, expect: str = "interim") -> tuple[int, dict]:
        out = self.tmp / "out.json"
        rc = a.main(["--extract-root", str(self.tmp / "uroot"),
                     "--expect-gaps", expect, "--json-out", str(out)])
        return rc, json.loads(out.read_text(encoding="utf-8"))

    def test_interim_baseline_confirms_gaps(self) -> None:
        rc, data = self.run_audit("interim")
        self.assertEqual(rc, 0)
        self.assertEqual(data["verdict"], "INTERIM_STAGING_GAPS_CONFIRMED")
        self.assertEqual(len(data["gaps"]["missing_boot_files"]), 3)
        self.assertEqual(len(data["gaps"]["movies"]["mismatch_indices"]), 19)

    def test_interim_fewer_mismatches_fails(self) -> None:
        fixture = StagingFixture(self.tmp / "uroot2", mismatches=(0, 2))
        a.INTERIM_MANIFEST_SHA256 = fixture.manifest_sha
        a.INTERIM_MANIFEST_BYTES = fixture.manifest_bytes
        a.INTERIM_MANIFEST_OUTPUT_BYTES = fixture.claimed_total
        a.INTERIM_ACTUAL_MOVIE_BYTES = fixture.actual_total
        out = self.tmp / "out2.json"
        rc = a.main(["--extract-root", str(self.tmp / "uroot2"),
                     "--expect-gaps", "interim", "--json-out", str(out)])
        self.assertEqual(rc, 1)
        data = json.loads(out.read_text(encoding="utf-8"))
        self.assertEqual(data["verdict"], "STAGING_GAP_AUDIT_FAIL")

    def test_interim_boot_file_present_breaks_baseline(self) -> None:
        rel = a.BOOT_FILE_PINS[0][0]
        p = self.tmp / "uroot" / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(b"surprise")
        rc, data = self.run_audit("interim")
        self.assertEqual(rc, 1)
        self.assertEqual(len(data["failures"]) >= 1, True)

    def test_manifest_copies_differ_fails(self) -> None:
        p = self.tmp / "uroot" / a.MANIFEST_RELPATHS[2]
        p.write_text(p.read_text(encoding="utf-8") + " ", encoding="utf-8")
        rc, data = self.run_audit("interim")
        self.assertEqual(rc, 1)
        self.assertTrue(any(f["name"] == "manifest.copies_identical"
                            for f in data["failures"]))

    def test_malformed_manifest_fails(self) -> None:
        for rel in a.MANIFEST_RELPATHS:
            (self.tmp / "uroot" / rel).write_text("{not json", encoding="utf-8")
        rc, data = self.run_audit("interim")
        self.assertEqual(rc, 1)
        self.assertTrue(any(f["name"] == "movies.manifest_parse"
                            for f in data["failures"]))


class FinalZeroGapModeTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = Path(tempfile.mkdtemp(prefix="dg_a58_final_"))
        self.fixture = StagingFixture(self.tmp / "uroot", mismatches=())
        self.boot_contents = {
            rel: f"synthetic-boot-{i}".encode()
            for i, (rel, _, _) in enumerate(a.BOOT_FILE_PINS)
        }
        self.new_pins = [
            (rel, len(content), hashlib.sha256(content).hexdigest())
            for (rel, _, _), content in zip(a.BOOT_FILE_PINS, self.boot_contents.values())
        ]
        self.fixture.add_boot(self.new_pins, self.boot_contents)
        self._pins = a.BOOT_FILE_PINS
        a.BOOT_FILE_PINS = tuple(self.new_pins)

    def tearDown(self) -> None:
        a.BOOT_FILE_PINS = self._pins
        shutil.rmtree(self.tmp, ignore_errors=True)

    def run_audit(self, expect: str = "none") -> tuple[int, dict]:
        out = self.tmp / "out.json"
        rc = a.main(["--extract-root", str(self.tmp / "uroot"),
                     "--expect-gaps", expect, "--json-out", str(out)])
        return rc, json.loads(out.read_text(encoding="utf-8"))

    def test_none_mode_complete_staging_passes(self) -> None:
        rc, data = self.run_audit("none")
        self.assertEqual(rc, 0, data.get("failures"))
        self.assertEqual(data["verdict"], "STAGING_COMPLETE_NO_GAPS")
        self.assertEqual(data["gaps"]["movies"]["mismatch_indices"], [])
        self.assertEqual(data["gaps"]["missing_boot_files"], [])

    def test_none_mode_missing_boot_fails(self) -> None:
        rel = self.new_pins[1][0]
        (self.tmp / "uroot" / rel).unlink()
        rc, data = self.run_audit("none")
        self.assertEqual(rc, 1)
        self.assertTrue(any(f["name"] == f"boot.{rel}.present"
                            for f in data["failures"]))

    def test_none_mode_wrong_boot_hash_fails(self) -> None:
        rel = self.new_pins[0][0]
        (self.tmp / "uroot" / rel).write_bytes(b"wrong bytes")
        rc, data = self.run_audit("none")
        self.assertEqual(rc, 1)
        self.assertTrue(any(f["name"] == f"boot.{rel}.sha_bytes"
                            for f in data["failures"]))

    def test_none_mode_non_uniform_dims_fails(self) -> None:
        # Rewrite one staged movie at 1920x1080 without updating the manifest.
        p = self.tmp / "uroot" / "movies" / "movie_10.mp4"
        p.write_bytes(make_mp4(1920, 1080, b"\x0a"))
        rc, data = self.run_audit("none")
        self.assertEqual(rc, 1)
        self.assertTrue(any(f["name"] == "movies.all_staged_uniform720"
                            for f in data["failures"]))

    def test_none_mode_manifest_mismatch_fails(self) -> None:
        p = self.tmp / "uroot" / "movies" / "movie_20.mp4"
        data_bytes = p.read_bytes()
        p.write_bytes(data_bytes + b"\x00")
        rc, data = self.run_audit("none")
        self.assertEqual(rc, 1)
        self.assertTrue(any(f["name"] == "movies.final_mismatch_indices"
                            for f in data["failures"]))

    def test_missing_extract_root_fails(self) -> None:
        out = self.tmp / "out_missing.json"
        rc = a.main(["--extract-root", str(self.tmp / "does_not_exist"),
                     "--expect-gaps", "none", "--json-out", str(out)])
        self.assertEqual(rc, 1)
        data = json.loads(out.read_text(encoding="utf-8"))
        self.assertEqual(data["verdict"], "STAGING_GAP_AUDIT_FAIL")


if __name__ == "__main__":
    unittest.main()
