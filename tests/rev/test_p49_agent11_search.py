#!/usr/bin/env python3
"""Offline unit tests for the agent-11 p49 search-branch capture tool.

Covers the pure-Python parts of ``tools/rev/capture/p49_agent11_search.py``:
PNG decode (filters 0-4), the 4x4 block-luma signature, frame stats,
``sig_diff`` threshold semantics, the reference-signature cache/table, the
base64 text bundle encoding, and the ``selftest`` / ``verify`` CLI paths.

No game binary, save file or golden reference PNG is needed (an optional
golden-refs comparison runs only when ``P49_AGENT11_P02_REFS`` points at the
32 p02 reference PNGs).

Run:
    python -m unittest tests.rev.test_p49_agent11_search -v
    python tests/rev/test_p49_agent11_search.py
"""
from __future__ import annotations

import base64
import contextlib
import importlib.util
import io
import json
import os
import struct
import sys
import tempfile
import unittest
import zlib
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
TOOL = REPO_ROOT / "tools" / "rev" / "capture" / "p49_agent11_search.py"


def load_tool():
    spec = importlib.util.spec_from_file_location("p49_agent11_search", TOOL)
    mod = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(mod)
    return mod


M = load_tool()


def png_chunk(typ: bytes, data: bytes) -> bytes:
    return struct.pack(">I", len(data)) + typ + data + struct.pack(">I", zlib.crc32(typ + data) & 0xFFFFFFFF)


def encode_png(w: int, h: int, rgb_rows: list[bytes], filter_type: int = 0) -> bytes:
    """Encode 8-bit RGB rows with the given PNG filter type (0-4)."""
    assert len(rgb_rows) == h and all(len(r) == w * 3 for r in rgb_rows)
    raw = bytearray()
    prev = bytes(w * 3)
    for row in rgb_rows:
        raw.append(filter_type)
        if filter_type == 0:
            raw.extend(row)
        elif filter_type == 1:
            out = bytearray(len(row))
            for i, v in enumerate(row):
                left = row[i - 3] if i >= 3 else 0
                out[i] = (v - left) & 255
            raw.extend(out)
        elif filter_type == 2:
            out = bytearray(len(row))
            for i, v in enumerate(row):
                out[i] = (v - prev[i]) & 255
            raw.extend(out)
        elif filter_type == 3:
            out = bytearray(len(row))
            for i, v in enumerate(row):
                left = row[i - 3] if i >= 3 else 0
                out[i] = (v - ((left + prev[i]) >> 1)) & 255
            raw.extend(out)
        elif filter_type == 4:
            out = bytearray(len(row))
            for i, v in enumerate(row):
                a = row[i - 3] if i >= 3 else 0
                b = prev[i]
                c = prev[i - 3] if i >= 3 else 0
                pa, pb, pc = abs(b - c), abs(a - c), abs(a + b - 2 * c)
                pr = a if (pa <= pb and pa <= pc) else (b if pb <= pc else c)
                out[i] = (v - pr) & 255
            raw.extend(out)
        else:
            raise ValueError(filter_type)
        prev = row
    ihdr = struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0)
    return (b"\x89PNG\r\n\x1a\n" + png_chunk(b"IHDR", ihdr)
            + png_chunk(b"IDAT", zlib.compress(bytes(raw))) + png_chunk(b"IEND", b""))


def quad_png() -> bytes:
    """8x8 PNG whose four 4x4 blocks are (255,255,0), (0,255,0), (255,0,0), (0,0,0)."""
    rows = []
    for y in range(8):
        row = bytearray()
        for x in range(8):
            top = y < 4
            left = x < 4
            if top and left:
                row.extend((255, 255, 0))
            elif top:
                row.extend((0, 255, 0))
            elif left:
                row.extend((255, 0, 0))
            else:
                row.extend((0, 0, 0))
        rows.append(bytes(row))
    return encode_png(8, 8, rows, 0)


class MetricTests(unittest.TestCase):
    def test_block_sig_and_stats(self):
        an = M.analyze_png_bytes(quad_png())
        self.assertEqual((an["width"], an["height"]), (8, 8))
        # (255,255,0) luma 225.93 -> 225; (0,255,0) 149.68 -> 149;
        # (255,0,0) 76.24 -> 76; black -> 0 (int truncation per block).
        self.assertEqual(an["sig"], [225, 149, 76, 0])
        self.assertEqual(an["nonblack_pct"], 75.0)  # R+G+B > 24: 3 of 4 pixels
        self.assertAlmostEqual(an["luma"], (225 + 149 + 76 + 0) / 4, places=3)
        self.assertEqual(an["bytes"], len(quad_png()))
        self.assertEqual(an["sha256"], M.sha256_bytes(quad_png()))

    def test_png_filter_types_decode_identically(self):
        rows = []
        for y in range(8):
            row = bytearray()
            for x in range(8):
                row.extend(((x * 31 + y * 7) & 255, (x * 13 + y * 29) & 255, (x * y * 5) & 255))
            rows.append(bytes(row))
        sigs = []
        for ft in range(5):
            an = M.analyze_png_bytes(encode_png(8, 8, rows, ft))
            sigs.append((an["sig"], an["luma"], an["nonblack_pct"]))
        for ft in range(1, 5):
            self.assertEqual(sigs[ft], sigs[0], f"filter {ft} differs from filter 0")

    def test_sig_diff_threshold_semantics(self):
        self.assertEqual(M.sig_diff([0] * 10, [0] * 10), 0.0)
        # |delta| == DIFF_LUMA (12) is NOT different; 13 IS different.
        self.assertEqual(M.sig_diff([0] * 10, [12] * 10), 0.0)
        self.assertEqual(M.sig_diff([0] * 10, [13] * 10), 1.0)
        self.assertEqual(M.sig_diff([0, 0, 0, 0], [13, 0, 0, 0]), 0.25)
        self.assertEqual(M.sig_diff([0, 0], [0, 0, 0]), 1.0)  # length mismatch
        self.assertEqual(M.sig_diff([], []), 1.0)  # empty signature

    def test_rejects_non_png_and_bad_size(self):
        with self.assertRaises(ValueError):
            M.analyze_png_bytes(b"not a png at all")
        bad = bytearray(quad_png())
        i = bad.find(b"IHDR")
        bad[i + 4 + 8] = 4  # IHDR data byte 8 = bit depth -> 4 (unsupported)
        with self.assertRaises(ValueError):
            M.analyze_png_bytes(bytes(bad))

    def test_fast_analyzer_matches_pure_when_pillow_available(self):
        try:
            import PIL  # noqa: F401
        except Exception:
            self.skipTest("Pillow not installed")
        with tempfile.TemporaryDirectory() as td:
            refs = Path(td)
            (refs / "quad.png").write_bytes(quad_png())
            (refs / "black.png").write_bytes(encode_png(8, 8, [bytes(24) for _ in range(8)], 0))
            bank = M.RefBank(refs, cache_path=None)
            probe = refs / "probe.png"
            prows = []
            for y in range(8):
                row = bytearray()
                for x in range(8):
                    row.extend((250 if x < 4 else 0, 250 if y < 4 else 0, 0))
                prows.append(bytes(row))
            probe.write_bytes(encode_png(8, 8, prows, 0))
            fast = M.analyze_png_fast(probe, bank)
            self.assertIsNotNone(fast)
            pure = M.analyze_png(probe)
            ranked = bank.classify(pure["sig"])
            self.assertEqual(fast["nearest"], ranked[0][1])
            self.assertLessEqual(abs(fast["score"] - round(ranked[0][0], 4)), 0.001)
            self.assertEqual((fast["width"], fast["height"]), (8, 8))
            self.assertGreater(fast["luma_approx"], 0.0)


class RefBankTests(unittest.TestCase):
    def test_refbank_cache_and_table_roundtrip(self):
        with tempfile.TemporaryDirectory() as td:
            refs = Path(td) / "refs"
            refs.mkdir()
            for name, ft in (("a_ref.png", 0), ("b_ref.png", 1), ("c_ref.png", 2)):
                rows = []
                for y in range(8):
                    row = bytearray()
                    for x in range(8):
                        row.extend(((x * 17 + y * 3 + ft * 80) & 255,
                                    (x * 5 + y * 19 + ft * 40) & 255,
                                    (9 + ft * 60) & 255))
                    rows.append(bytes(row))
                (refs / name).write_bytes(encode_png(8, 8, rows, 0))
            cache = Path(td) / "cache.json"
            bank = M.RefBank(refs, cache_path=cache)
            self.assertEqual(sorted(bank.sigs), ["a_ref.png", "b_ref.png", "c_ref.png"])
            self.assertTrue(cache.exists())
            # self classification is exact 0.0
            for name in bank.sigs:
                ranked = bank.classify(bank.sigs[name])
                self.assertEqual(ranked[0], (0.0, name))
            # second load reads cache and recomputes nothing
            cache_doc = json.loads(cache.read_text(encoding="utf-8"))
            self.assertEqual(set(cache_doc), set(bank.sigs))
            bank2 = M.RefBank(refs, cache_path=cache)
            self.assertEqual(bank2.sigs, bank.sigs)
            # export/load table preserves every signature
            doc = bank.export_table()
            self.assertEqual(doc["schema"], M.SCHEMA_REFS)
            self.assertEqual(doc["ref_count"], 3)
            table = M.RefBank.load_table(doc)
            self.assertEqual(table, bank.sigs)
            # exported sigs are clamped into one byte per block
            raw = zlib.decompress(base64.b64decode(doc["refs"][0]["sig_zlib_b64"]))
            self.assertEqual(len(raw), len(bank.sigs["a_ref.png"]))

    def test_refbank_empty_dir_raises(self):
        with tempfile.TemporaryDirectory() as td:
            with self.assertRaises(ValueError):
                M.RefBank(Path(td))


class BundleEncodingTests(unittest.TestCase):
    def test_b64_lines_roundtrip(self):
        blob = bytes(range(256)) * 3
        txt = M.b64_lines(blob)
        self.assertTrue(txt.endswith("\n"))
        self.assertTrue(all(len(line) <= 76 for line in txt.splitlines()))
        self.assertEqual(base64.b64decode(txt), blob)
        self.assertEqual(M.b64_lines(b""), "\n")

    def test_write_lf_normalizes_crlf(self):
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / "sub" / "x.txt"
            M.write_lf(p, "a\r\nb\r\nc\n")
            self.assertEqual(p.read_bytes(), b"a\nb\nc\n")


class CliTests(unittest.TestCase):
    def test_selftest_cli(self):
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            rc = M.main(["selftest"])
        self.assertEqual(rc, 0)
        out = json.loads(buf.getvalue())
        self.assertEqual(out["schema"], "dgps4.p49_agent11_selftest/1")
        self.assertTrue(out["ok"])
        self.assertGreaterEqual(out["checks"], 8)

    @unittest.skipUnless(os.environ.get("P49_AGENT11_P02_REFS")
                         and (Path(os.environ["P49_AGENT11_P02_REFS"]) / "139_title_after_save_b.png").exists(),
                         "P49_AGENT11_P02_REFS not set to the 32 p02 golden PNGs")
    def test_selftest_against_real_refs(self):
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            rc = M.main(["selftest", "--refs", os.environ["P49_AGENT11_P02_REFS"]])
        self.assertEqual(rc, 0)
        self.assertTrue(json.loads(buf.getvalue())["ok"])

    def test_verify_missing_manifest_fails(self):
        with tempfile.TemporaryDirectory() as td:
            with self.assertRaises(FileNotFoundError):
                M.main(["verify", "--bundle", td])

    def test_constants_are_pinned(self):
        # The driver must not silently drift from the original exe / golden set.
        self.assertEqual(len(M.EXE_SHA256), 64)
        self.assertEqual(len(M.GOLDEN_MANIFEST_SHA256), 64)
        self.assertEqual(len(M.SEED_GAME_SHA256), 64)
        self.assertEqual(len(M.SEED_SYSTEM_SHA256), 64)
        self.assertEqual(M.SIG_BLOCK * M.SIG_BLOCK * (960 // M.SIG_BLOCK) * (540 // M.SIG_BLOCK), 960 * 540)
        self.assertEqual((M.EXPECTED_W, M.EXPECTED_H), (960, 540))
        self.assertEqual(M.MAX_SHOT_BYTES, 1048576)
        for ref in (M.REF_TITLE_CONTINUE, M.REF_CONTINUE_LOAD, M.REF_EXPLORE_W3, M.REF_PAUSE,
                    M.REF_DECEPTION, M.REF_SEARCH_TALK, M.REF_SEARCH_TALK_C4, M.REF_SEARCH_BAR_RESULT):
            self.assertTrue(ref.endswith(".png"))


if __name__ == "__main__":
    unittest.main(verbosity=2)
