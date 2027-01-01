#!/usr/bin/env python3
"""Unit and fixture tests for tools/assets/dgpack.py + make_fixture.py.

Run standalone or via CTest:
  python tools/assets/test_dgpack.py [--fixture-dir tests/fixtures/dgpack]
"""
from __future__ import annotations

import argparse
import hashlib
import json
import struct
import subprocess
import sys
import tempfile
import unittest
import zlib
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import dgpack  # noqa: E402
import make_fixture  # noqa: E402

DG_TOOL = HERE / "dgpack.py"
MAKE_TOOL = HERE / "make_fixture.py"
REPO_ROOT = HERE.parent.parent
FIXTURE_DIR = REPO_ROOT / "tests" / "fixtures" / "dgpack"

FORBIDDEN_SUFFIXES = (
    ".ucas", ".utoc", ".pak", ".rar", ".zip", ".7z", ".tar", ".gz",
    ".exe", ".dll", ".pdb", ".wem", ".bnk", ".mp4", ".bk2", ".usm",
    ".png", ".jpg", ".jpeg", ".webp", ".gif", ".tga", ".bmp", ".dds",
    ".ttf", ".otf", ".ufont", ".wav", ".ogg", ".mp3", ".flac",
)


def refresh_crcs(data: bytes) -> bytes:
    """Recompute index CRC and header CRC after a deliberate index mutation."""
    b = bytearray(data)
    idx_off = struct.unpack_from("<Q", b, 24)[0]
    idx_size = struct.unpack_from("<Q", b, 32)[0]
    struct.pack_into("<I", b, 48, dgpack.crc32_ieee(bytes(b[idx_off:idx_off + idx_size])))
    struct.pack_into("<I", b, 60, dgpack.crc32_ieee(bytes(b[:60])))
    return bytes(b)


def entry_record_offset(data: bytes, index: int) -> int:
    idx_off = struct.unpack_from("<Q", data, 24)[0]
    return idx_off + dgpack.INDEX_HEADER_SIZE + index * dgpack.ENTRY_SIZE


def find_entry_index(data: bytes, path: str) -> int:
    idx_off = struct.unpack_from("<Q", data, 24)[0]
    count = struct.unpack_from("<I", data, 20)[0]
    for i in range(count):
        rec = entry_record_offset(data, i)
        path_off, path_len = struct.unpack_from("<II", data, rec)
        text = data[idx_off + path_off:idx_off + path_off + path_len].decode("ascii")
        if text == path:
            return i
    raise AssertionError(f"entry not found: {path}")


class DgpackUnitTests(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory(prefix="dgpack_test_")
        self.root = Path(self._tmp.name)

    def tearDown(self) -> None:
        self._tmp.cleanup()

    # -- helpers ---------------------------------------------------------

    def _pack_simple(self, entries_data: dict[str, tuple[str, bytes]], **pack_kwargs):
        """entries_data: path -> (type, bytes); returns (manifest_path, sources, pack_bytes)."""
        entries = []
        for path, (type_name, payload) in entries_data.items():
            src_rel = f"src/{path}"
            src = self.root / src_rel
            src.parent.mkdir(parents=True, exist_ok=True)
            src.write_bytes(payload)
            entries.append({
                "path": path,
                "type": type_name,
                "source": src_rel,
                "compression": "auto",
            })
        manifest = self.root / "manifest.json"
        manifest.write_text(json.dumps({
            "format": dgpack.MANIFEST_FORMAT,
            "alignment": 16,
            "entries": entries,
        }, indent=2), encoding="utf-8")
        data, summary = dgpack.build_pack_bytes(manifest, **pack_kwargs)
        return manifest, {p: payload for p, (_t, payload) in entries_data.items()}, data, summary

    # -- tests -----------------------------------------------------------

    def test_crc_and_normalize_paths(self) -> None:
        self.assertEqual(dgpack.crc32_ieee(b"123456789"), 0xCBF43926)
        self.assertEqual(dgpack.crc32_ieee(b"hello"), 0x3610A686)
        self.assertEqual(dgpack.crc32_ieee(b""), 0)
        self.assertEqual(
            dgpack.normalize_path("Textures\\UI\\Foo.BIN"), "textures/ui/foo.bin"
        )
        self.assertEqual(dgpack.normalize_path("//a//b///c/"), "a/b/c")
        for bad in ("", "/", "\\", "a/../b", "../a", "./a", "a/./b", "a b",
                    "a:b", "a*b", "caf\u00e9", "a" * 1025):
            with self.assertRaises(dgpack.DgpackError, msg=repr(bad)) as cm:
                dgpack.normalize_path(bad)
            self.assertEqual(cm.exception.code, "bad_path")
        self.assertTrue(dgpack.is_canonical_path("textures/checker_rgba.bin"))
        self.assertTrue(dgpack.is_canonical_path("a" * 1024))
        for bad in ("Textures/a.bin", "a//b", "/a.bin", "a.bin/", "a/../b",
                    "a\\b", "", "a" * 1025):
            self.assertFalse(dgpack.is_canonical_path(bad), msg=repr(bad))

    def test_pack_layout_and_roundtrip(self) -> None:
        entries = {
            "audio/beep.bin": ("audio", bytes(range(256)) * 4),
            "data/config.json": ("data", (b'{"synthetic": true}\n' * 20)),
            "misc/empty.bin": ("other", b""),
            "misc/random.bin": ("other", make_fixture._synthetic_random(1024, "t")),
            "misc/repetitive.bin": ("other", b"abcd1234" * 1024),
            "text/ui.txt": ("text", "hello dgpack \u2603\n".encode("utf-8") * 5),
            "textures/grad.bin": ("texture", bytes((i * 7) & 0xFF for i in range(512))),
            "fonts/glyphs.bin": ("font", bytes((i * 13 + 5) & 0xFF for i in range(300))),
            "video/intro.bin": ("video", bytes((i ^ (i >> 3)) & 0xFF for i in range(2048))),
        }
        manifest, sources, data, summary = self._pack_simple(entries)
        self.assertEqual(summary["entry_count"], len(entries))

        # Manual, independent header checks against the documented layout.
        self.assertEqual(data[:8], b"DGPACK\r\n")
        fields = dgpack.HEADER_STRUCT.unpack_from(data, 0)
        (magic, major, minor, header_size, flags, entry_count, index_offset,
         index_size, total_size, index_crc, alignment, reserved, header_crc) = fields
        self.assertEqual(magic, b"DGPACK\r\n")
        self.assertEqual((major, minor), (1, 0))
        self.assertEqual(header_size, 64)
        self.assertEqual(flags, dgpack.FLAG_SORTED)
        self.assertEqual(entry_count, len(entries))
        self.assertEqual(index_offset, 64)
        self.assertEqual(total_size, len(data))
        self.assertEqual(alignment, 16)
        self.assertEqual(reserved, 0)
        self.assertEqual(index_crc, zlib.crc32(data[64:64 + index_size]) & 0xFFFFFFFF)
        self.assertEqual(header_crc, zlib.crc32(data[:60]) & 0xFFFFFFFF)
        self.assertEqual(index_size, 16 + 48 * len(entries) + sum(len(p) for p in entries))

        # Manual index walk.
        idx = data[index_offset:index_offset + index_size]
        count, path_blob_size, entry_size, idx_reserved = dgpack.INDEX_HEADER_STRUCT.unpack_from(idx, 0)
        self.assertEqual((count, entry_size, idx_reserved), (len(entries), 48, 0))
        self.assertEqual(path_blob_size, index_size - 16 - 48 * len(entries))
        paths_seen = []
        data_start = dgpack.align_up(index_offset + index_size, alignment)
        self.assertTrue(all(b == 0 for b in data[64 + index_size:data_start]))
        prev_end = data_start
        for i in range(count):
            rec = dgpack.ENTRY_STRUCT.unpack_from(idx, 16 + i * 48)
            (path_off, path_len, type_id, comp, eflags, offset, stored_size,
             raw_size, crc, ereserved) = rec
            self.assertEqual((eflags, ereserved), (0, 0))
            path = idx[path_off:path_off + path_len].decode("ascii")
            paths_seen.append(path)
            self.assertGreaterEqual(offset, prev_end)
            self.assertEqual(offset % alignment, 0)
            self.assertLessEqual(offset + stored_size, total_size)
            self.assertEqual(crc, zlib.crc32(sources[path]) & 0xFFFFFFFF)
            self.assertEqual(raw_size, len(sources[path]))
            prev_end = offset + stored_size
        self.assertEqual(paths_seen, sorted(entries))
        self.assertEqual(prev_end, total_size)

        result = dgpack.verify_pack(data)
        self.assertEqual(result["summary"]["entry_count"], len(entries))
        self.assertEqual(result["summary"]["raw_bytes"],
                         sum(len(v) for _t, v in entries.values()))

        # Decode every entry and compare with the source bytes.
        parsed_data = data
        for entry in result["entries"]:
            stored = parsed_data[entry["offset"]:entry["offset"] + entry["stored_size"]]
            decoded = dgpack._decode_payload(stored, entry)
            self.assertEqual(decoded, sources[entry["path"]])
        # Auto compression heuristics: repetitive -> zlib, random/empty -> stored.
        by_path = {e["path"]: e for e in result["entries"]}
        self.assertEqual(by_path["misc/repetitive.bin"]["compression"], "zlib")
        self.assertEqual(by_path["misc/random.bin"]["compression"], "stored")
        self.assertEqual(by_path["misc/empty.bin"]["compression"], "stored")

        # Extraction round-trip, including subset extraction via alternate path spelling.
        out_dir = self.root / "extracted"
        written = dgpack.extract_pack(data, out_dir)
        self.assertEqual(sorted(written), sorted(entries))
        for path, expected in sources.items():
            self.assertEqual((out_dir / path).read_bytes(), expected)
        subset_dir = self.root / "subset"
        written = dgpack.extract_pack(
            data, subset_dir, paths=["MISC\\Random.bin", "data//config.json"]
        )
        self.assertEqual(sorted(written), ["data/config.json", "misc/random.bin"])
        self.assertFalse((subset_dir / "misc/empty.bin").exists())
        with self.assertRaises(dgpack.DgpackError) as cm:
            dgpack.extract_pack(data, subset_dir, paths=["no/such.bin"])
        self.assertEqual(cm.exception.code, "not_found")

    def test_alignment_and_compression_modes(self) -> None:
        manifest, sources, base_data, _ = self._pack_simple({
            "a/rep.bin": ("other", b"repeat-me-" * 500),
            "b/rand.bin": ("other", make_fixture._synthetic_random(1536, "align")),
            "c/empty.bin": ("data", b""),
        })
        for alignment in (1, 16, 64, 4096):
            data, _ = dgpack.build_pack_bytes(manifest, align=alignment)
            parsed = dgpack.verify_pack(data)
            self.assertEqual(parsed["header"]["alignment"], alignment)
            for entry in parsed["entries"]:
                self.assertEqual(entry["offset"] % alignment, 0)
                self.assertEqual(entry["offset"] >= dgpack.align_up(
                    parsed["header"]["index_offset"] + parsed["header"]["index_size"],
                    alignment), True)
            for entry in parsed["entries"]:
                stored = data[entry["offset"]:entry["offset"] + entry["stored_size"]]
                self.assertEqual(dgpack._decode_payload(stored, entry),
                                 sources[entry["path"]])
        # Deterministic output.
        data1, _ = dgpack.build_pack_bytes(manifest, align=64)
        data2, _ = dgpack.build_pack_bytes(manifest, align=64)
        self.assertEqual(data1, data2)

        stored_data, _ = dgpack.build_pack_bytes(manifest, compression_override="stored")
        stored_parsed = dgpack.verify_pack(stored_data)
        self.assertTrue(all(e["compression"] == "stored" for e in stored_parsed["entries"]))
        self.assertEqual(stored_parsed["summary"]["zlib_entries"], 0)
        for entry in stored_parsed["entries"]:
            self.assertEqual(entry["stored_size"], entry["raw_size"])
        zlib_data, _ = dgpack.build_pack_bytes(manifest, compression_override="zlib")
        zlib_parsed = dgpack.verify_pack(zlib_data)
        self.assertTrue(all(e["compression"] == "zlib" for e in zlib_parsed["entries"]))
        self.assertEqual(zlib_parsed["summary"]["stored_entries"], 0)

    def test_zlib_variants_and_multiblock(self) -> None:
        # Exercise zlib stored blocks (level 0), fixed Huffman, dynamic Huffman,
        # empty stream and a larger multi-block payload.
        specs = {
            "z/empty.bin": {"bytes": b"", "level": 6},
            "z/level0.bin": {"bytes": bytes((i * 17) & 0xFF for i in range(9000)),
                             "level": 0},
            "z/fixed.bin": {"bytes": (b"fixed-huffman-test-" * 300) + bytes(range(256)),
                            "level": 6, "strategy": "fixed"},
            "z/large.bin": {"bytes": (b"multi-block-large-" * 3000 +
                                      bytes(range(256)) * 200 +
                                      make_fixture._synthetic_random(2048, "big-tail")),
                            "level": 9},
            "z/rle.bin": {"bytes": b"A" * 5000 + b"B" * 5000 + b"AB" * 2000,
                          "level": 9, "strategy": "rle"},
        }
        entries = []
        for path, spec in specs.items():
            source_rel = f"src/{path.split('/', 1)[1]}"
            source_file = self.root / source_rel
            source_file.parent.mkdir(parents=True, exist_ok=True)
            source_file.write_bytes(spec["bytes"])
            item = {"path": path, "type": "other", "source": source_rel,
                    "compression": "zlib", "level": spec["level"]}
            if "strategy" in spec:
                item["strategy"] = spec["strategy"]
            entries.append(item)
        manifest = self.root / "manifest_z.json"
        manifest.write_text(json.dumps({
            "format": dgpack.MANIFEST_FORMAT, "alignment": 16, "entries": entries
        }), encoding="utf-8")
        data, summary = dgpack.build_pack_bytes(manifest)
        result = dgpack.verify_pack(data)
        self.assertEqual(result["summary"]["zlib_entries"], len(entries))
        for entry in result["entries"]:
            stored = data[entry["offset"]:entry["offset"] + entry["stored_size"]]
            decoded = dgpack._decode_payload(stored, entry)
            expected_path = self.root / "src" / entry["path"].split("/", 1)[1]
            self.assertEqual(decoded, expected_path.read_bytes(), msg=entry["path"])
        by_path = {e["path"]: e for e in result["entries"]}
        self.assertEqual(by_path["z/empty.bin"]["stored_size"], 8)
        self.assertGreater(by_path["z/level0.bin"]["stored_size"], 9000)
        self.assertLess(by_path["z/fixed.bin"]["stored_size"],
                        by_path["z/fixed.bin"]["raw_size"])
        self.assertLess(by_path["z/large.bin"]["stored_size"], 10000)
        self.assertLess(by_path["z/rle.bin"]["stored_size"], 1000)

    def test_empty_pack(self) -> None:
        manifest = self.root / "empty.json"
        manifest.write_text(json.dumps({
            "format": dgpack.MANIFEST_FORMAT, "alignment": 16, "entries": []
        }), encoding="utf-8")
        data, summary = dgpack.build_pack_bytes(manifest)
        self.assertEqual(len(data), 80)
        self.assertEqual(summary["entry_count"], 0)
        result = dgpack.verify_pack(data)
        self.assertEqual(result["entries"], [])
        self.assertEqual(result["header"]["total_size"], 80)
        out = self.root / "empty_out"
        self.assertEqual(dgpack.extract_pack(data, out), [])
        self.assertEqual(list(out.iterdir()), [])

    def test_manifest_validation_errors(self) -> None:
        def write_doc(doc, name="bad_manifest.json"):
            path = self.root / name
            path.write_text(json.dumps(doc), encoding="utf-8")
            return path

        def doc_with_entry(**overrides):
            entry = {"path": "a/file.bin", "type": "other", "source": "src/a.bin"}
            entry.update(overrides)
            return {"format": dgpack.MANIFEST_FORMAT, "entries": [entry]}

        src = self.root / "src" / "a.bin"
        src.parent.mkdir(parents=True, exist_ok=True)
        src.write_bytes(b"x" * 32)

        cases = [
            ({"entries": [{"path": "a/file.bin", "type": "other", "source": "src/a.bin"},
                          {"path": "a/file.bin", "type": "data", "source": "src/a.bin"}]},
             "duplicate_path"),
            (doc_with_entry(path="A/File.bin"), "bad_path"),
            (doc_with_entry(path="../escape.bin"), "bad_path"),
            (doc_with_entry(type="mesh"), "bad_manifest"),
            (doc_with_entry(compression="lz4"), "bad_manifest"),
            (doc_with_entry(level=10), "bad_manifest"),
            (doc_with_entry(strategy="bogus"), "bad_manifest"),
            (doc_with_entry(source="src/missing.bin"), "io_error"),
            (doc_with_entry(source="src"), "io_error"),
            ({"format": "other-format", "entries": []}, "bad_manifest"),
            ({"entries": "not-a-list"}, "bad_manifest"),
            ({"format": dgpack.MANIFEST_FORMAT, "alignment": 3, "entries": []}, "bad_header"),
            ({"format": dgpack.MANIFEST_FORMAT, "alignment": 131072, "entries": []}, "bad_header"),
            ({"format": dgpack.MANIFEST_FORMAT, "zlib_level": 12, "entries": []}, "bad_manifest"),
        ]
        for index, (doc, expected_code) in enumerate(cases):
            path = write_doc(doc, f"bad_{index}.json")
            with self.assertRaises(dgpack.DgpackError, msg=f"case {index}") as cm:
                dgpack.build_pack_bytes(path)
            self.assertEqual(cm.exception.code, expected_code, msg=f"case {index}: {cm.exception}")
        bad_json = self.root / "not_json.json"
        bad_json.write_text("{not valid json", encoding="utf-8")
        with self.assertRaises(dgpack.DgpackError) as cm:
            dgpack.build_pack_bytes(bad_json)
        self.assertEqual(cm.exception.code, "bad_manifest")
        with self.assertRaises(dgpack.DgpackError) as cm:
            dgpack.build_pack_bytes(self.root / "does_not_exist.json")
        self.assertEqual(cm.exception.code, "io_error")

    def test_parse_rejects_corruption(self) -> None:
        manifest, _sources, base, _ = self._pack_simple({
            "a/stored.bin": ("other", make_fixture._synthetic_random(256, "corrupt")),
            "b/zlib.bin": ("data", b"compress me please " * 100),
            "c/empty.bin": ("other", b""),
        })
        self.assertEqual(dgpack.verify_pack(base)["header"]["entry_count"], 3)

        def expect_error(mutated: bytes, code: str, msg: str = "") -> None:
            with self.assertRaises(dgpack.DgpackError, msg=msg) as cm:
                dgpack.verify_pack(mutated)
            self.assertEqual(cm.exception.code, code, msg=f"{msg}: {cm.exception}")

        # Truncation / trailing / magic / version / header invariants.
        for length in (0, 1, 8, 32, 63, len(base) - 1):
            expect_error(base[:length], "truncated", f"prefix {length}")
        expect_error(base + b"\x00", "bad_header", "trailing")
        b = bytearray(base); b[0] ^= 1
        expect_error(bytes(b), "bad_magic")
        b = bytearray(base); struct.pack_into("<H", b, 8, 2)
        expect_error(bytes(b), "unsupported_version")
        b = bytearray(base); b[12] = 63
        expect_error(bytes(b), "bad_header", "header_size")
        b = bytearray(base); b[60] ^= 1
        expect_error(bytes(b), "bad_header_checksum")
        b = bytearray(base); struct.pack_into("<I", b, 56, 1)
        b = bytearray(refresh_crcs(bytes(b)))
        expect_error(bytes(b), "bad_header", "reserved")
        b = bytearray(base); struct.pack_into("<I", b, 16, 0x2)
        expect_error(refresh_crcs(bytes(b)), "bad_header", "flags")
        b = bytearray(base); struct.pack_into("<I", b, 52, 3)
        expect_error(refresh_crcs(bytes(b)), "bad_header", "alignment")
        b = bytearray(base); struct.pack_into("<Q", b, 40, len(base) + 1)
        expect_error(refresh_crcs(bytes(b)), "truncated", "total larger")
        b = bytearray(base); struct.pack_into("<Q", b, 40, len(base) - 1)
        expect_error(refresh_crcs(bytes(b)), "bad_header", "total smaller")

        def mutate_rec(data: bytes, path: str, fmt: str, off: int, value) -> bytes:
            b = bytearray(data)
            rec = entry_record_offset(b, find_entry_index(b, path))
            struct.pack_into(fmt, b, rec + off, value)
            return refresh_crcs(bytes(b))

        # Index checksum + structural mutations.
        b = bytearray(base); b[64 + 20] ^= 1  # inside index header/records
        expect_error(bytes(b), "bad_index_checksum")
        b = bytearray(base); struct.pack_into("<I", b, 48,
                                               struct.unpack_from("<I", b, 48)[0] ^ 1)
        struct.pack_into("<I", b, 60, dgpack.crc32_ieee(bytes(b[:60])))
        expect_error(bytes(b), "bad_index_checksum", "wrong index crc")
        b = bytearray(base); struct.pack_into("<I", b, 64, 4)
        expect_error(refresh_crcs(bytes(b)), "bad_index", "index count")
        b = bytearray(base); struct.pack_into("<I", b, 72, 47)
        expect_error(refresh_crcs(bytes(b)), "bad_index", "entry size")
        expect_error(mutate_rec(base, "a/stored.bin", "<I", 0, 0), "bad_index", "path offset")
        expect_error(mutate_rec(base, "a/stored.bin", "<I", 4, 0), "bad_path", "path len")
        expect_error(mutate_rec(base, "a/stored.bin", "<I", 12, 1), "bad_index", "flags")
        expect_error(mutate_rec(base, "a/stored.bin", "<H", 8, 99), "bad_index", "type")
        expect_error(mutate_rec(base, "a/stored.bin", "<H", 10, 2), "unsupported_compression")
        expect_error(mutate_rec(base, "a/stored.bin", "<Q", 24, 257), "bad_index", "stored size")
        expect_error(mutate_rec(base, "a/stored.bin", "<Q", 16,
                                struct.unpack_from("<Q", base, entry_record_offset(base, find_entry_index(base, "a/stored.bin")) + 16)[0] + 1),
                     "bad_index", "misaligned offset")
        expect_error(mutate_rec(base, "b/zlib.bin", "<Q", 32, dgpack.MAX_RAW_SIZE + 1),
                     "entry_too_large")
        expect_error(mutate_rec(base, "b/zlib.bin", "<Q", 24, 10 ** 9),
                     "out_of_bounds")
        # Overlap: point b/zlib.bin at a/stored.bin's payload.
        stored_off = struct.unpack_from(
            "<Q", base, entry_record_offset(base, find_entry_index(base, "a/stored.bin")) + 16
        )[0]
        expect_error(mutate_rec(base, "b/zlib.bin", "<Q", 16, stored_off),
                     "bad_index", "overlap")
        # Duplicate path in sorted table.
        rec0 = entry_record_offset(base, 0)
        rec1 = entry_record_offset(base, 1)
        path0 = struct.unpack_from("<II", base, rec0)
        b = bytearray(base)
        struct.pack_into("<II", b, rec1, *path0)
        expect_error(refresh_crcs(bytes(b)), "duplicate_path")
        # Non-canonical path bytes.
        idx_off = struct.unpack_from("<Q", base, 24)[0]
        path_off0 = struct.unpack_from("<I", base, rec0)[0]
        b = bytearray(base)
        b[idx_off + path_off0] = ord("A")
        expect_error(refresh_crcs(bytes(b)), "bad_path", "uppercase")

        # Payload corruption (structure stays valid).
        entries = dgpack.parse_pack(base)["entries"]
        by_path = {e["path"]: e for e in entries}
        b = bytearray(base)
        b[by_path["a/stored.bin"]["offset"]] ^= 0xFF
        expect_error(bytes(b), "checksum_mismatch", "stored payload flip")
        b = bytearray(base)
        b[by_path["b/zlib.bin"]["offset"] + 4] ^= 0xFF
        with self.assertRaises(dgpack.DgpackError) as cm:
            dgpack.verify_pack(bytes(b))
        self.assertIn(cm.exception.code, ("decompress_failed", "checksum_mismatch", "size_mismatch"))
        b = bytearray(base)
        b[by_path["b/zlib.bin"]["offset"] + by_path["b/zlib.bin"]["stored_size"] - 1] ^= 0xFF
        expect_error(bytes(b), "decompress_failed", "zlib adler flip")
        raw = struct.unpack_from(
            "<Q", base, entry_record_offset(base, find_entry_index(base, "b/zlib.bin")) + 32
        )[0]
        expect_error(mutate_rec(base, "b/zlib.bin", "<Q", 32, raw + 1),
                     "size_mismatch", "raw_size +1")
        expect_error(mutate_rec(base, "b/zlib.bin", "<Q", 32, raw - 1),
                     "size_mismatch", "raw_size -1")
        expect_error(mutate_rec(base, "b/zlib.bin", "<Q", 32, 0),
                     "size_mismatch", "raw_size 0")

    def test_cli_commands(self) -> None:
        src = self.root / "cli_src.bin"
        src.write_bytes(b"cli payload " * 50)
        manifest = self.root / "cli_manifest.json"
        manifest.write_text(json.dumps({
            "format": dgpack.MANIFEST_FORMAT,
            "entries": [{"path": "data/cli.bin", "type": "data",
                         "source": "cli_src.bin", "compression": "auto"}],
        }), encoding="utf-8")
        out_pack = self.root / "out" / "cli.dgpack"
        proc = subprocess.run(
            [sys.executable, str(DG_TOOL), "pack", str(manifest), "-o", str(out_pack), "--json"],
            capture_output=True, text=True, check=False,
        )
        self.assertEqual(proc.returncode, 0, proc.stderr)
        summary = json.loads(proc.stdout)
        self.assertEqual(summary["entry_count"], 1)
        self.assertEqual(summary["zlib_entries"], 1)
        self.assertTrue(out_pack.exists())

        proc = subprocess.run([sys.executable, str(DG_TOOL), "list", str(out_pack), "--json"],
                              capture_output=True, text=True, check=False)
        self.assertEqual(proc.returncode, 0, proc.stderr)
        listing = json.loads(proc.stdout)
        self.assertEqual(listing["entries"][0]["path"], "data/cli.bin")
        self.assertEqual(listing["entries"][0]["raw_size"], len(b"cli payload " * 50))

        proc = subprocess.run([sys.executable, str(DG_TOOL), "verify", str(out_pack)],
                              capture_output=True, text=True, check=False)
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertTrue(proc.stdout.startswith("OK "))

        extract_dir = self.root / "cli_extract"
        proc = subprocess.run(
            [sys.executable, str(DG_TOOL), "extract", str(out_pack), str(extract_dir)],
            capture_output=True, text=True, check=False,
        )
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertEqual((extract_dir / "data" / "cli.bin").read_bytes(), b"cli payload " * 50)

        proc = subprocess.run(
            [sys.executable, str(DG_TOOL), "pack", str(self.root / "missing.json"), "-o",
             str(self.root / "x.dgpack")], capture_output=True, text=True, check=False,
        )
        self.assertEqual(proc.returncode, 1)
        self.assertIn("ERROR", proc.stderr)

        damaged = bytearray(out_pack.read_bytes())
        damaged[-1] ^= 0xFF
        damaged_path = self.root / "damaged.dgpack"
        damaged_path.write_bytes(bytes(damaged))
        proc = subprocess.run([sys.executable, str(DG_TOOL), "verify", str(damaged_path)],
                              capture_output=True, text=True, check=False)
        self.assertEqual(proc.returncode, 1)
        self.assertIn("ERROR", proc.stderr)


class FixtureTests(unittest.TestCase):
    fixture_dir = FIXTURE_DIR

    def test_committed_fixture(self) -> None:
        fixture_dir = Path(self.fixture_dir)
        pack_path = fixture_dir / "sample.dgpack"
        manifest_path = fixture_dir / "manifest.json"
        self.assertTrue(pack_path.is_file(), f"missing {pack_path}")
        self.assertTrue(manifest_path.is_file(), f"missing {manifest_path}")

        data = pack_path.read_bytes()
        result = dgpack.verify_pack(data)
        summary = result["summary"]
        self.assertEqual(summary["entry_count"], make_fixture.FIXTURE_ENTRY_COUNT)
        self.assertEqual(result["header"]["alignment"], 16)
        self.assertEqual(result["header"]["version"], "1.0")
        self.assertTrue(result["header"]["sorted"])
        types = {e["type_id"] for e in result["entries"]}
        self.assertEqual(types, set(range(1, 8)))  # texture..other all present

        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        manifest_by_path = {e["path"]: e for e in manifest["entries"]}
        self.assertEqual(len(manifest_by_path), make_fixture.FIXTURE_ENTRY_COUNT)
        paths = [e["path"] for e in result["entries"]]
        self.assertEqual(paths, sorted(manifest_by_path))

        for entry in result["entries"]:
            self.assertEqual(entry["path"] in manifest_by_path, True)
            manifest_entry = manifest_by_path[entry["path"]]
            self.assertEqual(entry["type"], manifest_entry["type"])
            source = (fixture_dir / manifest_entry["source"]).read_bytes()
            stored = data[entry["offset"]:entry["offset"] + entry["stored_size"]]
            decoded = dgpack._decode_payload(stored, entry)
            self.assertEqual(decoded, source, msg=entry["path"])
            self.assertEqual(entry["crc32"], zlib.crc32(source) & 0xFFFFFFFF)

        # Explicit compression expectations in the fixture.
        by_path = {e["path"]: e for e in result["entries"]}
        self.assertEqual(by_path["misc/empty.bin"]["compression"], "stored")
        self.assertEqual(by_path["misc/random_2k.bin"]["compression"], "stored")
        self.assertEqual(by_path["misc/empty_zlib.bin"]["compression"], "zlib")
        self.assertEqual(by_path["misc/empty_zlib.bin"]["stored_size"], 8)
        self.assertEqual(by_path["misc/mixed_8k_lvl0.bin"]["compression"], "zlib")
        self.assertGreater(by_path["misc/mixed_8k_lvl0.bin"]["stored_size"], 8192)
        self.assertEqual(by_path["misc/mixed_8k_fixed.bin"]["compression"], "zlib")
        self.assertEqual(by_path["misc/repetitive_48k.bin"]["compression"], "zlib")
        self.assertLess(by_path["misc/repetitive_48k.bin"]["stored_size"], 1000)

        # Fixture must never contain forbidden raw/game asset extensions.
        bad_files = [
            str(p.relative_to(fixture_dir))
            for p in fixture_dir.rglob("*")
            if p.is_file() and p.name.lower().endswith(FORBIDDEN_SUFFIXES)
        ]
        self.assertEqual(bad_files, [])

        # Source extraction round-trip.
        with tempfile.TemporaryDirectory(prefix="dgpack_extract_") as tmp:
            written = dgpack.extract_pack(data, tmp)
            self.assertEqual(sorted(written), sorted(manifest_by_path))
            for rel, entry in manifest_by_path.items():
                self.assertEqual(
                    (Path(tmp) / rel).read_bytes(),
                    (fixture_dir / entry["source"]).read_bytes(),
                )

        # Regenerating the fixture must reproduce it semantically.
        with tempfile.TemporaryDirectory(prefix="dgpack_regen_") as tmp:
            regen = make_fixture.generate_fixture(tmp, extra=False, quiet=True)
            self.assertEqual(regen["packs"]["sample.dgpack"]["entry_count"],
                             make_fixture.FIXTURE_ENTRY_COUNT)
            diffs = make_fixture.compare_fixtures(fixture_dir, tmp)
            self.assertEqual(diffs, [])
            proc = subprocess.run(
                [sys.executable, str(MAKE_TOOL), "--check", str(fixture_dir), "--quiet"],
                capture_output=True, text=True, check=False,
            )
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)

        # CLI verify/list on the committed fixture.
        proc = subprocess.run([sys.executable, str(DG_TOOL), "verify", str(pack_path)],
                              capture_output=True, text=True, check=False)
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertIn("entries=13", proc.stdout)


def main() -> int:
    global FIXTURE_DIR
    parser = argparse.ArgumentParser(add_help=False)
    parser.add_argument("--fixture-dir", default=str(FIXTURE_DIR))
    args, remaining = parser.parse_known_args()
    FIXTURE_DIR = Path(args.fixture_dir).resolve()
    FixtureTests.fixture_dir = FIXTURE_DIR
    program = unittest.main(argv=[sys.argv[0]] + remaining, exit=False, verbosity=2)
    return 0 if program.result.wasSuccessful() else 1


if __name__ == "__main__":
    sys.exit(main())
