#!/usr/bin/env python3
"""Unit and CLI tests for tools/assets/dgpack.py (.dgpack v1.0).

Run from the repository root:
  python -m unittest discover -s tests/assets -p "test_*.py" -v
  python tests/assets/test_dgpack.py
"""

from __future__ import annotations

import copy
import hashlib
import json
import shutil
import struct
import subprocess
import sys
import tempfile
import unittest
import zlib
from pathlib import Path

TESTS_DIR = Path(__file__).resolve().parent
REPO_ROOT = TESTS_DIR.parents[1]
TOOLS_DIR = REPO_ROOT / "tools" / "assets"
for p in (str(TOOLS_DIR), str(TESTS_DIR)):
    if p not in sys.path:
        sys.path.insert(0, p)

import dgpack  # noqa: E402
import synthetic_fixture  # noqa: E402

FIXTURE_PACK = TESTS_DIR / "fixtures" / "synthetic.dgpack"
CLI = TOOLS_DIR / "dgpack.py"


def run_cli(*args, timeout=60):
    return subprocess.run(
        [sys.executable, str(CLI)] + [str(a) for a in args],
        capture_output=True,
        text=True,
        encoding="utf-8",
        timeout=timeout,
    )


def write_json(path: Path, doc) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(doc, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return path


def pack_from_doc(tmp: Path, doc, **kwargs):
    manifest = write_json(tmp / "manifest.json", doc)
    out = tmp / "test.dgpack"
    result = dgpack.pack(manifest, out, **kwargs)
    return manifest, out, result


def base_manifest(assets=None):
    return {
        "format": "dgpack-manifest/1",
        "assets": assets if assets is not None else [{"path": "a.txt", "type": "text", "text": "hello"}],
    }


def resign_index(data: bytearray) -> bytes:
    """Recompute header.index_crc32 after a test mutation of the metadata region."""
    string_table_offset = struct.unpack_from("<Q", data, 48)[0]
    string_table_size = struct.unpack_from("<I", data, 56)[0]
    metadata_end = string_table_offset + string_table_size
    data[60:64] = b"\x00\x00\x00\x00"
    crc = zlib.crc32(bytes(data[:metadata_end])) & 0xFFFFFFFF
    struct.pack_into("<I", data, 60, crc)
    return bytes(data)


class CommittedFixtureTests(unittest.TestCase):
    def test_committed_fixture_exists_and_verifies(self):
        self.assertTrue(FIXTURE_PACK.is_file(), f"missing fixture pack {FIXTURE_PACK}")
        proc = run_cli("verify", FIXTURE_PACK, "--json")
        self.assertEqual(proc.returncode, 0, proc.stderr + proc.stdout)
        doc = json.loads(proc.stdout)
        self.assertTrue(doc["ok"])
        self.assertEqual(doc["errors"], [])
        self.assertEqual(doc["asset_count"], 14)
        self.assertEqual(doc["chunk_count"], 21)
        self.assertEqual(doc["logical_bytes"], 46718)
        self.assertEqual(doc["stored_bytes"], 17458)
        self.assertEqual(doc["chunk_size"], 4096)
        self.assertEqual(doc["alignment"], 4096)
        self.assertEqual(doc["compressed_chunks"], 12)
        self.assertEqual(doc["stored_chunks"], 9)
        self.assertEqual(doc["file_size"], FIXTURE_PACK.stat().st_size)
        self.assertTrue(doc["index_crc32"].startswith("0x"))
        # Human output path.
        proc2 = run_cli("verify", FIXTURE_PACK)
        self.assertEqual(proc2.returncode, 0)
        self.assertTrue(proc2.stdout.startswith("OK "), proc2.stdout)

    def test_list_matches_synthetic_assets(self):
        proc = run_cli("list", FIXTURE_PACK, "--json")
        self.assertEqual(proc.returncode, 0, proc.stderr)
        doc = json.loads(proc.stdout)
        self.assertEqual(doc["format"], "dgpack")
        self.assertEqual(doc["version"], "1.0")
        self.assertEqual(doc["asset_count"], 14)
        self.assertEqual(doc["chunk_count"], 21)
        entries = synthetic_fixture.build_fixture_entries()
        expected_paths = [e["path"] for e in entries]
        self.assertEqual([a["path"] for a in doc["assets"]], expected_paths)
        self.assertEqual(expected_paths, sorted(expected_paths, key=lambda s: s.encode("utf-8")))
        by_path = {a["path"]: a for a in doc["assets"]}
        for entry in entries:
            data = entry["data"]
            asset = by_path[entry["path"]]
            expected_type = entry["type"] if isinstance(entry["type"], str) else f"ext_0x{entry['type']:04X}"
            self.assertEqual(asset["type"], expected_type, entry["path"])
            self.assertEqual(asset["logical_size"], len(data))
            self.assertEqual(asset["content_sha256"], hashlib.sha256(data).hexdigest())
            self.assertEqual(asset["content_crc32_value"], zlib.crc32(data) & 0xFFFFFFFF)
            self.assertEqual(asset["content_crc32"], f"0x{zlib.crc32(data) & 0xFFFFFFFF:08X}")
            self.assertEqual(asset["codec"], entry["codec"])
            self.assertEqual(asset["load_align"], entry["load_align"])
            self.assertEqual(asset["flags"], ["has_sha256"] + list(entry["flags"]))
            expected_chunks = (len(data) + 4095) // 4096 if data else 0
            self.assertEqual(asset["chunk_count"], expected_chunks)
            if entry["codec"] == "store":
                self.assertEqual(asset["stored_size"], len(data))
        # Incompressible assets under zlib fall back to store chunks per chunk.
        chunks_doc = json.loads(run_cli("list", FIXTURE_PACK, "--json", "--chunks").stdout)
        self.assertEqual(len(chunks_doc["chunks"]), 21)
        title = by_path["textures/ui/title.rgba"]
        title_chunks = chunks_doc["chunks"][title["first_chunk"] : title["first_chunk"] + title["chunk_count"]]
        self.assertEqual([c["codec"] for c in title_chunks], ["store", "store", "store"])
        audio = by_path["audio/bgm/theme_pcm.s16le"]
        audio_chunks = chunks_doc["chunks"][audio["first_chunk"] : audio["first_chunk"] + audio["chunk_count"]]
        self.assertEqual([c["codec"] for c in audio_chunks], ["zlib", "zlib", "zlib"])
        self.assertEqual(audio_chunks[-1]["uncompressed_size"], 10000 - 2 * 4096)
        empty = by_path["bin/empty.bin"]
        self.assertEqual(empty["chunk_count"], 0)
        self.assertEqual(empty["stored_size"], 0)
        self.assertEqual(empty["content_sha256"], hashlib.sha256(b"").hexdigest())
        # Human table output includes all asset paths.
        human = run_cli("list", FIXTURE_PACK, "--chunks")
        self.assertEqual(human.returncode, 0, human.stderr)
        for path in expected_paths:
            self.assertIn(path, human.stdout)
        self.assertIn("CHUNKS", human.stdout)

    def test_extract_matches_synthetic_bytes(self):
        expected = synthetic_fixture.fixture_data_map()
        with tempfile.TemporaryDirectory() as td:
            out_dir = Path(td) / "out"
            proc = run_cli("extract", FIXTURE_PACK, "--out", out_dir)
            self.assertEqual(proc.returncode, 0, proc.stderr)
            self.assertIn("extracted 14 asset(s)", proc.stdout)
            for rel, data in expected.items():
                dest = out_dir.joinpath(*rel.split("/"))
                self.assertTrue(dest.is_file(), rel)
                self.assertEqual(dest.read_bytes(), data, rel)
        # Single-asset filter.
        with tempfile.TemporaryDirectory() as td:
            out_dir = Path(td) / "out"
            proc = run_cli("extract", FIXTURE_PACK, "--out", out_dir, "--path", "loc/ja.json")
            self.assertEqual(proc.returncode, 0, proc.stderr)
            self.assertEqual((out_dir / "loc" / "ja.json").read_bytes(), expected["loc/ja.json"])
            self.assertFalse((out_dir / "loc" / "en.json").exists())
        # Unknown path errors out.
        with tempfile.TemporaryDirectory() as td:
            proc = run_cli("extract", FIXTURE_PACK, "--out", Path(td) / "out", "--path", "nope.bin")
            self.assertEqual(proc.returncode, 1)
            self.assertIn("not found in pack", proc.stderr)

    def test_binary_offsets_match_documented_spec(self):
        raw = FIXTURE_PACK.read_bytes()
        self.assertGreaterEqual(len(raw), 64)
        self.assertEqual(raw[0:4], b"DGPK")
        self.assertEqual(struct.unpack_from("<I", raw, 0)[0], 0x4B504744)
        self.assertEqual(struct.unpack_from("<H", raw, 4)[0], 1)
        self.assertEqual(struct.unpack_from("<H", raw, 6)[0], 0)
        self.assertEqual(struct.unpack_from("<I", raw, 8)[0], 64)
        self.assertEqual(struct.unpack_from("<I", raw, 12)[0], 1)
        asset_count, chunk_count, chunk_size, alignment = struct.unpack_from("<IIII", raw, 16)
        self.assertEqual((asset_count, chunk_count, chunk_size, alignment), (14, 21, 4096, 4096))
        asset_off, chunk_off, string_off = struct.unpack_from("<QQQ", raw, 32)
        string_size, index_crc = struct.unpack_from("<II", raw, 56)
        self.assertEqual(asset_off, 64)
        self.assertEqual(chunk_off, 64 + 14 * 80)
        self.assertEqual(string_off, chunk_off + 21 * 32)
        metadata_end = string_off + string_size
        self.assertGreater(metadata_end, chunk_off)
        # index_crc covers [0, metadata_end) with bytes 60..63 zeroed.
        zeroed = bytearray(raw[:metadata_end])
        zeroed[60:64] = b"\x00\x00\x00\x00"
        self.assertEqual(zlib.crc32(bytes(zeroed)) & 0xFFFFFFFF, index_crc)
        # First chunk starts at align_up(metadata_end, 4096); chunks are aligned/ascending.
        first_chunk_offset = struct.unpack_from("<Q", raw, chunk_off)[0]
        self.assertEqual(first_chunk_offset, (metadata_end + 4095) & ~4095)
        prev_end = 0
        for i in range(chunk_count):
            off, stored, uncomp, stored_crc, codec, cflags, uncomp_crc, reserved = dgpack.CHUNK_STRUCT.unpack_from(
                raw, chunk_off + i * 32
            )
            self.assertEqual(off % alignment, 0)
            self.assertGreaterEqual(off, first_chunk_offset)
            self.assertGreaterEqual(off, prev_end)
            self.assertGreater(stored, 0)
            self.assertGreater(uncomp, 0)
            self.assertIn(codec, (0, 1))
            self.assertEqual(cflags, 0)
            self.assertEqual(reserved, 0)
            if codec == 0:
                self.assertEqual(stored, uncomp)
                self.assertEqual(stored_crc, uncomp_crc)
            prev_end = off + stored
        self.assertEqual(prev_end, len(raw))
        # First asset record layout.
        path_off, path_len, type_id, a_flags, a_codec, align_log2, first_chunk, n_chunks, logical, stored, crc, rsv, sha = (
            dgpack.ASSET_STRUCT.unpack_from(raw, asset_off)
        )
        self.assertEqual(path_off, 0)
        self.assertEqual((type_id, a_flags, a_codec, align_log2, first_chunk, rsv), (dgpack.TYPE_AUDIO, 5, 1, 12, 0, 0))
        self.assertEqual(chunk_off + 0, chunk_off)
        self.assertEqual(raw[string_off : string_off + path_len].decode(), "audio/bgm/theme_pcm.s16le")
        self.assertEqual(n_chunks, 3)
        self.assertEqual(logical, 10000)
        self.assertEqual(sha, hashlib.sha256(synthetic_fixture.fixture_data_map()["audio/bgm/theme_pcm.s16le"]).digest())


class PackRoundTripTests(unittest.TestCase):
    def test_pack_reproducible_and_matches_committed_logical_content(self):
        with tempfile.TemporaryDirectory() as td:
            tmp = Path(td)
            manifest = synthetic_fixture.write_fixture(tmp / "fixture")
            out1 = tmp / "one.dgpack"
            out2 = tmp / "two.dgpack"
            res1 = dgpack.pack(manifest, out1)
            res2 = dgpack.pack(manifest, out2)
            self.assertEqual(res1["asset_count"], 14)
            self.assertEqual(res1["chunk_count"], 21)
            self.assertEqual(out1.read_bytes(), out2.read_bytes(), "packer output must be deterministic")
            self.assertEqual(res1["index_crc32"], res2["index_crc32"])
            ok, errors, summary = dgpack.verify_pack(out1)
            self.assertTrue(ok, errors)
            self.assertEqual(summary["logical_bytes"], 46718)
            # Compare logical digests with the committed synthetic fixture pack.
            committed = dgpack.read_pack(FIXTURE_PACK)
            fresh = dgpack.read_pack(out1)
            self.assertEqual(
                [(a.path, a.type_id, a.flags, a.codec, a.load_align_log2, a.logical_size, a.content_crc32, a.content_sha256.hex()) for a in committed.assets],
                [(a.path, a.type_id, a.flags, a.codec, a.load_align_log2, a.logical_size, a.content_crc32, a.content_sha256.hex()) for a in fresh.assets],
            )
            self.assertEqual([a.path for a in fresh.assets], [a.path for a in committed.assets])

    def test_pack_cli_overrides_store_chunk_size_and_alignment(self):
        with tempfile.TemporaryDirectory() as td:
            tmp = Path(td)
            big = synthetic_fixture.seeded_bytes("override-big", 9000)
            small = synthetic_fixture.repeated_pattern(b"abc123", 300)
            (tmp / "big.bin").write_bytes(big)
            (tmp / "small.bin").write_bytes(small)
            manifest = write_json(
                tmp / "manifest.json",
                {
                    "format": "dgpack-manifest/1",
                    "assets": [
                        {"path": "z/big.bin", "type": "binary", "file": "big.bin", "flags": ["stream"], "load_align": 8192},
                        {"path": "a/small.bin", "type": "binary", "file": "small.bin", "flags": ["prefetch"]},
                    ],
                },
            )
            out = tmp / "override.dgpack"
            proc = run_cli(
                "pack", "--manifest", manifest, "--out", out,
                "--chunk-size", "8k", "--align", "16k", "--codec", "store", "--json",
            )
            self.assertEqual(proc.returncode, 0, proc.stderr)
            summary = json.loads(proc.stdout)
            self.assertEqual(summary["asset_count"], 2)
            self.assertEqual(summary["chunk_count"], 3)
            self.assertEqual(summary["compressed_chunks"], 0)
            self.assertEqual(summary["stored_chunks"], 3)
            self.assertEqual(summary["chunk_size"], 8192)
            self.assertEqual(summary["alignment"], 16384)
            pack = dgpack.read_pack(out)
            self.assertEqual(pack.header.chunk_size, 8192)
            self.assertEqual(pack.header.alignment, 16384)
            self.assertEqual([a.path for a in pack.assets], ["a/small.bin", "z/big.bin"])
            self.assertEqual(pack.payload_offset, dgpack.align_up(pack.metadata_end, 16384))
            for a in pack.assets:
                self.assertEqual(a.codec, dgpack.CODEC_STORE)
            for c in pack.chunks:
                self.assertEqual(c.codec, dgpack.CODEC_STORE)
                self.assertEqual(c.stored_size, c.uncompressed_size)
                self.assertEqual(c.file_offset % 16384, 0)
            out_dir = tmp / "out"
            proc2 = run_cli("verify", out, "--json")
            self.assertEqual(proc2.returncode, 0, proc2.stderr)
            self.assertTrue(json.loads(proc2.stdout)["ok"])
            dgpack.extract_pack(out, out_dir)
            self.assertEqual((out_dir / "z" / "big.bin").read_bytes(), big)
            self.assertEqual((out_dir / "a" / "small.bin").read_bytes(), small)

    def test_inline_text_utf8_path_zero_length_and_entry_order(self):
        with tempfile.TemporaryDirectory() as td:
            tmp = Path(td)
            doc = {
                "format": "dgpack-manifest/1",
                "description": "inline text test",
                "chunk_size": 4096,
                "alignment": 4096,
                "assets": [
                    {"path": "日本語/ファイル.json", "type": "localization", "text": "{\"key\":\"値\"}\n", "flags": ["prefetch"]},
                    {"path": "zeta.txt", "type": "text", "text": "zeta\n"},
                    {"path": "alpha/empty.txt", "type": "text", "text": ""},
                    {"path": "numeric_ext.bin", "type": 0x8001, "text": "ext", "codec": "store", "load_align": 64},
                ],
            }
            manifest, out, result = pack_from_doc(tmp, doc)
            self.assertEqual(result["asset_count"], 4)
            self.assertEqual(result["chunk_count"], 3)
            pack = dgpack.read_pack(out)
            expected_order = sorted([a["path"] for a in doc["assets"]], key=lambda s: s.encode("utf-8"))
            self.assertEqual([a.path for a in pack.assets], expected_order)
            self.assertEqual(expected_order[0], "alpha/empty.txt")
            self.assertEqual(expected_order[-2:], ["zeta.txt", "日本語/ファイル.json"])
            empty = pack.asset_by_path("alpha/empty.txt")
            self.assertEqual(empty.chunk_count, 0)
            self.assertEqual(empty.logical_size, 0)
            ext = pack.asset_by_path("numeric_ext.bin")
            self.assertEqual((ext.type_id, ext.type_name, ext.codec, ext.load_align), (0x8001, "ext_0x8001", 0, 64))
            proc = run_cli("verify", out)
            self.assertEqual(proc.returncode, 0, proc.stderr)
            out_dir = tmp / "extracted"
            dgpack.extract_pack(out, out_dir)
            self.assertEqual(
                (out_dir / "日本語" / "ファイル.json").read_text(encoding="utf-8"),
                "{\"key\":\"値\"}\n",
            )
            self.assertEqual((out_dir / "alpha" / "empty.txt").read_bytes(), b"")
            listed = json.loads(run_cli("list", out, "--json").stdout)
            by_path = {a["path"]: a for a in listed["assets"]}
            self.assertEqual(by_path["alpha/empty.txt"]["type"], "text")
            self.assertEqual(by_path["numeric_ext.bin"]["type"], "ext_0x8001")
            self.assertIn("prefetch", by_path["日本語/ファイル.json"]["flags"])

    def test_empty_pack_is_valid(self):
        with tempfile.TemporaryDirectory() as td:
            tmp = Path(td)
            manifest, out, result = pack_from_doc(tmp, {"format": "dgpack-manifest/1", "assets": []})
            self.assertEqual(out.stat().st_size, 64)
            self.assertEqual(result["asset_count"], 0)
            self.assertEqual(result["chunk_count"], 0)
            ok, errors, summary = dgpack.verify_pack(out)
            self.assertTrue(ok, errors)
            self.assertEqual(summary["asset_count"], 0)
            pack = dgpack.read_pack(out)
            self.assertEqual(pack.payload_offset, None)
            self.assertEqual(pack.metadata_end, 64)
            self.assertEqual(dgpack.extract_pack(out, tmp / "out"), [])
            self.assertEqual(json.loads(run_cli("list", out, "--json").stdout)["asset_count"], 0)

    def test_pack_cli_invalid_overrides_rejected(self):
        with tempfile.TemporaryDirectory() as td:
            tmp = Path(td)
            manifest = write_json(tmp / "manifest.json", base_manifest())
            for args in (
                ["--chunk-size", "5000"],
                ["--chunk-size", "2048"],
                ["--align", "2048"],
                ["--align", "2m"],
                ["--chunk-size", "32m"],
            ):
                out = tmp / "bad.dgpack"
                proc = run_cli("pack", "--manifest", manifest, "--out", out, *args)
                self.assertEqual(proc.returncode, 1, f"expected failure for {args}")
                self.assertIn("dgpack: error:", proc.stderr)
                self.assertFalse(out.exists())


class CorruptionAndVerificationTests(unittest.TestCase):
    def _fixture_bytes(self) -> bytearray:
        return bytearray(FIXTURE_PACK.read_bytes())

    def _write_mutant(self, tmp: Path, data: bytes) -> Path:
        path = tmp / "mutant.dgpack"
        path.write_bytes(data)
        return path

    def _assert_invalid(self, path: Path, expected_substr: str):
        ok, errors, _ = dgpack.verify_pack(path)
        self.assertFalse(ok, f"expected verification failure containing {expected_substr!r}")
        joined = "\n".join(errors)
        self.assertIn(expected_substr, joined)
        proc = run_cli("verify", path, "--json")
        self.assertEqual(proc.returncode, 1)
        doc = json.loads(proc.stdout)
        self.assertFalse(doc["ok"])
        self.assertTrue(any(expected_substr in e for e in doc["errors"]), doc["errors"])

    def test_payload_bitflip_detected(self):
        with tempfile.TemporaryDirectory() as td:
            tmp = Path(td)
            data = self._fixture_bytes()
            chunk_off = struct.unpack_from("<Q", data, 40)[0]
            first_payload = struct.unpack_from("<Q", data, chunk_off)[0]
            data[first_payload + 3] ^= 0x40
            path = self._write_mutant(tmp, bytes(data))
            self._assert_invalid(path, "stored CRC32 mismatch")

    def test_truncation_and_appended_bytes_detected(self):
        with tempfile.TemporaryDirectory() as td:
            tmp = Path(td)
            data = self._fixture_bytes()
            trunc = self._write_mutant(tmp, bytes(data[:-7]))
            self._assert_invalid(trunc, "beyond EOF")
            extra = self._write_mutant(tmp, bytes(data) + b"JUNK")
            self._assert_invalid(extra, "file size is")

    def test_bad_magic_and_version(self):
        with tempfile.TemporaryDirectory() as td:
            tmp = Path(td)
            data = self._fixture_bytes()
            data[0:4] = b"NOPE"
            self._assert_invalid(self._write_mutant(tmp, bytes(data)), "bad magic")
            data = self._fixture_bytes()
            struct.pack_into("<H", data, 4, 2)
            self._assert_invalid(self._write_mutant(tmp, bytes(data)), "unsupported format version")

    def test_index_crc_detects_string_and_header_tamper(self):
        with tempfile.TemporaryDirectory() as td:
            tmp = Path(td)
            data = self._fixture_bytes()
            string_off, string_size = struct.unpack_from("<QI", data, 48)
            data[string_off + string_size - 1] ^= 0x01
            self._assert_invalid(self._write_mutant(tmp, bytes(data)), "index CRC32 mismatch")
            data = self._fixture_bytes()
            struct.pack_into("<I", data, 16, 13)  # asset_count breaks table offsets before CRC
            self._assert_invalid(self._write_mutant(tmp, bytes(data)), "chunk_table_offset is")
            data = self._fixture_bytes()
            struct.pack_into("<I", data, 24, 8192)  # valid power-of-two chunk_size, stale index CRC
            self._assert_invalid(self._write_mutant(tmp, bytes(data)), "index CRC32 mismatch")

    def test_resigned_manifest_tamper_cases(self):
        cases = []

        # Unknown asset flag bit.
        data = self._fixture_bytes()
        struct.pack_into("<H", data, 64 + 10, 0x0010)
        cases.append(("resigned_flags", resign_index(data), "unknown flag bits"))

        # Non-zero asset reserved field.
        data = self._fixture_bytes()
        struct.pack_into("<I", data, 64 + 44, 1)
        cases.append(("resigned_reserved", resign_index(data), "reserved0"))

        # Reserved/unregistered type ID.
        data = self._fixture_bytes()
        struct.pack_into("<H", data, 64 + 8, 0x0002)
        cases.append(("resigned_type", resign_index(data), "unregistered type ID"))

        # Reserved chunk codec.
        data = self._fixture_bytes()
        chunk_off = struct.unpack_from("<Q", data, 40)[0]
        struct.pack_into("<H", data, chunk_off + 20, 7)
        cases.append(("resigned_codec", resign_index(data), "invalid codec"))

        # Misaligned/moved chunk offset.
        data = self._fixture_bytes()
        chunk_off = struct.unpack_from("<Q", data, 40)[0]
        first_off = struct.unpack_from("<Q", data, chunk_off)[0]
        struct.pack_into("<Q", data, chunk_off + 32, first_off + 1)
        cases.append(("resigned_offset", resign_index(data), "file_offset is"))

        # Chunk stored_size beyond EOF (no integer overflow).
        data = self._fixture_bytes()
        chunk_off = struct.unpack_from("<Q", data, 40)[0]
        struct.pack_into("<I", data, chunk_off + 8, 0xFFFFFFFF)
        cases.append(("resigned_size", resign_index(data), "beyond EOF"))

        # Non-ascending path bytes (unused path -> ordering failure).
        data = self._fixture_bytes()
        string_off = struct.unpack_from("<Q", data, 48)[0]
        data[string_off] = ord("z")
        cases.append(("resigned_order", resign_index(data), "strictly ascending"))

        # Wrong chunk_count for an asset (asset[0] has 3 chunks; declare 2).
        data = self._fixture_bytes()
        struct.pack_into("<I", data, 64 + 20, 2)
        cases.append(("resigned_count", resign_index(data), "chunk_count is"))

        # Wrong stored_size sum in asset record.
        data = self._fixture_bytes()
        struct.pack_into("<Q", data, 64 + 32, 1)
        cases.append(("resigned_stored_sum", resign_index(data), "chunk stored sizes sum to"))

        for name, blob, needle in cases:
            with self.subTest(name=name):
                with tempfile.TemporaryDirectory() as td:
                    path = self._write_mutant(Path(td), blob)
                    self._assert_invalid(path, needle)

    def test_resigned_checksum_and_digest_mismatches(self):
        # Corrupt stored_crc32 in chunk record, resign index: payload verify catches.
        with tempfile.TemporaryDirectory() as td:
            tmp = Path(td)
            data = self._fixture_bytes()
            chunk_off = struct.unpack_from("<Q", data, 40)[0]
            old_crc = struct.unpack_from("<I", data, chunk_off + 16)[0]
            struct.pack_into("<I", data, chunk_off + 16, old_crc ^ 0xDEADBEEF)
            path = self._write_mutant(tmp, resign_index(data))
            self._assert_invalid(path, "stored CRC32 mismatch")
        # Corrupt asset content_sha256, resign index: payload verify catches SHA mismatch.
        with tempfile.TemporaryDirectory() as td:
            tmp = Path(td)
            data = self._fixture_bytes()
            data[64 + 48] ^= 0xFF
            path = self._write_mutant(tmp, resign_index(data))
            self._assert_invalid(path, "content SHA-256 mismatch")
        # Corrupt asset content_crc32, resign index.
        with tempfile.TemporaryDirectory() as td:
            tmp = Path(td)
            data = self._fixture_bytes()
            crc_old = struct.unpack_from("<I", data, 64 + 40)[0]
            struct.pack_into("<I", data, 64 + 40, crc_old ^ 1)
            path = self._write_mutant(tmp, resign_index(data))
            self._assert_invalid(path, "content CRC32 mismatch")

    def test_corrupt_zlib_stream_with_updated_stored_crc(self):
        with tempfile.TemporaryDirectory() as td:
            tmp = Path(td)
            data = self._fixture_bytes()
            chunk_off = struct.unpack_from("<Q", data, 40)[0]
            off, stored, uncomp, stored_crc, codec, cflags, uncomp_crc, rsv = dgpack.CHUNK_STRUCT.unpack_from(
                data, chunk_off
            )
            self.assertEqual(codec, dgpack.CODEC_ZLIB)
            data[off + 2] ^= 0xFF  # corrupt deflate stream header/body
            new_crc = zlib.crc32(bytes(data[off : off + stored])) & 0xFFFFFFFF
            struct.pack_into("<I", data, chunk_off + 16, new_crc)
            path = self._write_mutant(tmp, resign_index(data))
            ok, errors, _ = dgpack.verify_pack(path)
            self.assertFalse(ok)
            self.assertTrue(
                any(("zlib" in e) for e in errors),
                errors,
            )

    def test_nonexistent_and_tiny_files(self):
        with tempfile.TemporaryDirectory() as td:
            tmp = Path(td)
            ok, errors, summary = dgpack.verify_pack(tmp / "missing.dgpack")
            self.assertFalse(ok)
            self.assertIsNone(summary)
            self.assertIn("cannot stat pack", errors[0])
            tiny = tmp / "tiny.dgpack"
            tiny.write_bytes(b"DGPK")
            self._assert_invalid(tiny, "smaller than the 64-byte header")
            bad_path = run_cli("list", tmp / "missing.dgpack")
            self.assertEqual(bad_path.returncode, 1)
            self.assertIn("dgpack: error:", bad_path.stderr)


class ManifestValidationTests(unittest.TestCase):
    def _assert_rejected(self, doc, needle: str, files=None):
        with tempfile.TemporaryDirectory() as td:
            tmp = Path(td)
            for rel, content in (files or {}).items():
                p = tmp / rel
                p.parent.mkdir(parents=True, exist_ok=True)
                p.write_bytes(content)
            manifest = write_json(tmp / "manifest.json", doc)
            out = tmp / "out.dgpack"
            with self.assertRaises(dgpack.DgpackError) as ctx:
                dgpack.pack(manifest, out)
            self.assertIn(needle, str(ctx.exception))
            self.assertFalse(out.exists())
            proc = run_cli("pack", "--manifest", manifest, "--out", out)
            self.assertEqual(proc.returncode, 1)
            self.assertIn("dgpack: error:", proc.stderr)
            self.assertFalse(out.exists())

    def test_invalid_manifests_rejected(self):
        def mut(fn, base=None):
            d = copy.deepcopy(base if base is not None else base_manifest())
            fn(d)
            return d

        def set_file(d, target):
            d["assets"][0].pop("text", None)
            d["assets"][0]["file"] = target

        self._assert_rejected("not a dict", "must be a JSON object")
        self._assert_rejected(mut(lambda d: d.update(format="dgpack-manifest/2")), "unsupported manifest format")
        self._assert_rejected(mut(lambda d: d.update(extra=1)), "unknown key")
        self._assert_rejected(mut(lambda d: d.pop("assets")), "missing required 'assets'")
        self._assert_rejected(mut(lambda d: d.update(assets={})), "must be an array")
        self._assert_rejected(mut(lambda d: d.update(assets=["x"])), "must be an object")
        self._assert_rejected(mut(lambda d: d["assets"][0].pop("path")), "missing 'path'")
        self._assert_rejected(mut(lambda d: d["assets"][0].pop("type")), "missing 'type'")
        self._assert_rejected(
            mut(lambda d: d.update(assets=[{"path": "a.txt", "type": "text", "text": "x"}, {"path": "a.txt", "type": "text", "text": "y"}])),
            "duplicate asset path",
        )
        self._assert_rejected(mut(lambda d: d["assets"][0].update(type="widget")), "unknown asset type")
        self._assert_rejected(mut(lambda d: d["assets"][0].update(type=0x0002)), "not registered")
        self._assert_rejected(mut(lambda d: d["assets"][0].update(type=True)), "not bool")
        self._assert_rejected(mut(lambda d: d["assets"][0].update(file="a.txt")), "exactly one of 'file' or 'text'")
        self._assert_rejected(mut(lambda d: d["assets"][0].pop("text")), "exactly one of 'file' or 'text'")
        self._assert_rejected(mut(lambda d: d["assets"][0].update(text=123)), "must be a string")
        self._assert_rejected(mut(lambda d: d["assets"][0].update(text="x", file="missing.bin")), "exactly one")
        self._assert_rejected(mut(lambda d: set_file(d, "missing.bin")), "does not exist")
        self._assert_rejected(
            mut(lambda d: set_file(d, "adir")),
            "not a regular file",
            files={"adir/keep.txt": b"x"},
        )
        self._assert_rejected(mut(lambda d: d["assets"][0].update(codec="lz4")), "unknown codec")
        self._assert_rejected(mut(lambda d: d["assets"][0].update(flags=["bogus"])), "unknown asset flag")
        self._assert_rejected(mut(lambda d: d["assets"][0].update(flags=["prefetch", "prefetch"])), "duplicate asset flag")
        self._assert_rejected(mut(lambda d: d["assets"][0].update(flags="prefetch")), "must be a list")
        self._assert_rejected(mut(lambda d: d["assets"][0].update(load_align=3000)), "load_align must be a power of two")
        self._assert_rejected(mut(lambda d: d["assets"][0].update(load_align=0)), "load_align must be a power of two")
        self._assert_rejected(mut(lambda d: d["assets"][0].update(load_align=4 * 1024 * 1024)), "load_align must be a power of two")
        self._assert_rejected(mut(lambda d: d.update(chunk_size=5000)), "chunk_size must be a power of two")
        self._assert_rejected(mut(lambda d: d.update(chunk_size=2048)), "chunk_size must be a power of two")
        self._assert_rejected(mut(lambda d: d.update(chunk_size=True)), "must be an integer")
        self._assert_rejected(mut(lambda d: d.update(alignment=2048)), "alignment must be a power of two")
        self._assert_rejected(mut(lambda d: d.update(alignment=2 * 1024 * 1024)), "alignment must be a power of two")
        self._assert_rejected(mut(lambda d: d.update(description=5)), "description must be a string")
        self._assert_rejected(mut(lambda d: d["assets"][0].update(comment=5)), "comment must be a string")

    def test_invalid_logical_paths_rejected(self):
        bad_paths = [
            "",
            "/abs.txt",
            "trailing/",
            "../escape.txt",
            "a/../b.txt",
            "a/./b.txt",
            "a//b.txt",
            "a\\b.txt",
            "bad?.txt",
            "bad*.txt",
            "bad<.txt",
            'bad".txt',
            "bad|.txt",
            "ctrl\x01.txt",
            "CON",
            "con.txt",
            "dir/NUL.bin",
            "trailing-dot.",
            "trailing-space ",
            "a/" + ("b" * 1024) + ".txt",
        ]
        for path in bad_paths:
            with self.subTest(path=path):
                self._assert_rejected(base_manifest([{"path": path, "type": "text", "text": "x"}]), "asset path")
        # Valid tricky paths are accepted.
        with tempfile.TemporaryDirectory() as td:
            tmp = Path(td)
            good = [
                "unicode/日本語.json",
                "spaces are ok/file name.txt",
                "dash_under.score-v2.dat",
                "deep/a/b/c/file.bin",
            ]
            doc = base_manifest([{"path": p, "type": "text", "text": p} for p in good])
            manifest = write_json(tmp / "manifest.json", doc)
            out = tmp / "ok.dgpack"
            dgpack.pack(manifest, out)
            ok, errors, _ = dgpack.verify_pack(out)
            self.assertTrue(ok, errors)

    def test_file_directory_path_conflict_rejected(self):
        doc = base_manifest(
            [
                {"path": "dir", "type": "text", "text": "file"},
                {"path": "dir/child.txt", "type": "text", "text": "child"},
            ]
        )
        self._assert_rejected(doc, "conflicts with file path")

    def test_invalid_json_manifest(self):
        with tempfile.TemporaryDirectory() as td:
            tmp = Path(td)
            manifest = tmp / "manifest.json"
            manifest.write_text("{ not json", encoding="utf-8")
            with self.assertRaises(dgpack.DgpackError):
                dgpack.pack(manifest, tmp / "x.dgpack")
            proc = run_cli("pack", "--manifest", manifest, "--out", tmp / "x.dgpack")
            self.assertEqual(proc.returncode, 1)
            self.assertIn("dgpack: error:", proc.stderr)


if __name__ == "__main__":
    unittest.main(verbosity=2)
