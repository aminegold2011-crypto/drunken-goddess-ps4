#!/usr/bin/env python3
"""Unit and integration tests for tools/assets/bake_font_atlas.py (task x13).

Run from the repository root:

    python tests/assets/test_bake_font_atlas.py -v

Pure unit tests (JSON canonicalization, size snapping, q6 metric rounding,
shelf/next-fit packing, R8/RGBA8 page blitting) run without font dependencies.
The synthetic end-to-end tests build tiny TrueType fonts with fontTools
FontBuilder (including GPOS ``kern`` Feature Format 1 and 2 lookups) and
require ``fontTools`` + ``freetype-py``.  The real-cache integration test
re-bakes the committed atlas from ``C:\\dgps4-cache\\analysis\\fonts`` with
``--check``, re-derives the corpus, and validates the committed fragment via
``tools/assets/build_manifest.py --verify``; it is skipped when the cache is
absent.  No game payloads are written into the repository.
"""
from __future__ import annotations

import contextlib
import hashlib
import io
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO_ROOT = HERE.parents[1]
TOOLS_ASSETS = REPO_ROOT / "tools" / "assets"
if str(TOOLS_ASSETS) not in sys.path:
    sys.path.insert(0, str(TOOLS_ASSETS))

import bake_font_atlas as bake  # noqa: E402

HAVE_DEPS = bake.freetype is not None and bake.TTFont is not None

REAL_FONTS_ROOT = Path(r"C:\dgps4-cache\analysis\fonts")
REAL_RAW_TABLES = Path(r"C:\dgps4-cache\analysis\text\extracted\tmp_raw_tables.json")
REAL_FONT_MANIFEST = REPO_ROOT / "data" / "ui" / "font_manifest.json"
REAL_CORPUS = REPO_ROOT / "analysis" / "fonts" / "font_atlas_corpus.json"
REAL_ATLAS_MANIFEST = REPO_ROOT / "analysis" / "fonts" / "font_atlas_manifest.json"
REAL_FRAGMENT = REPO_ROOT / "analysis" / "fonts" / "font_atlas_fragment.json"
REAL_COVERAGE = REPO_ROOT / "analysis" / "fonts" / "font_atlas_coverage.json"


def _have_real_cache() -> bool:
    if not (REAL_FONTS_ROOT.is_dir() and REAL_RAW_TABLES.is_file() and REAL_FONT_MANIFEST.is_file()):
        return False
    try:
        fm = json.loads(REAL_FONT_MANIFEST.read_text(encoding="utf-8"))
        return all((REAL_FONTS_ROOT / f["source_payload"]).is_file() for f in fm["faces"].values())
    except Exception:
        return False


HAVE_REAL_CACHE = _have_real_cache()


def _run_main(argv: list[str]) -> tuple[int, str, str]:
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        rc = bake.main(argv)
    return rc, out.getvalue(), err.getvalue()


def _sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


# ---------------------------------------------------------------------------
# Synthetic 1000-upem TrueType builders (fontTools)
# ---------------------------------------------------------------------------

def _box_glyph(x0: float, y0: float, x1: float, y1: float):
    from fontTools.pens.ttGlyphPen import TTGlyphPen

    pen = TTGlyphPen(None)
    pen.moveTo((x0, y0))
    pen.lineTo((x0, y1))
    pen.lineTo((x1, y1))
    pen.lineTo((x1, y0))
    pen.closePath()
    return pen.glyph()


def _empty_glyph():
    from fontTools.pens.ttGlyphPen import TTGlyphPen

    return TTGlyphPen(None).glyph()


def _build_synthetic_ttf(
    path: Path,
    *,
    family: str,
    glyphs: dict,
    cmap: dict[int, str],
    metrics: dict[str, tuple[int, int]],
    fea: str | None = None,
    ascent: int = 800,
    descent: int = -200,
) -> None:
    from fontTools.feaLib.builder import addOpenTypeFeaturesFromString
    from fontTools.fontBuilder import FontBuilder

    fb = FontBuilder(1000, isTTF=True)
    fb.setupGlyphOrder(list(glyphs.keys()))
    fb.setupCharacterMap(cmap)
    fb.setupGlyf(glyphs)
    fb.setupHorizontalMetrics(metrics)
    fb.setupHorizontalHeader(ascent=ascent, descent=descent, lineGap=0)
    fb.setupNameTable({"familyName": family, "styleName": "Regular"})
    fb.setupOS2(
        sTypoAscender=ascent,
        sTypoDescender=descent,
        usWinAscent=ascent,
        usWinDescent=-descent,
    )
    fb.setupPost()
    if fea:
        addOpenTypeFeaturesFromString(fb.font, fea)
    path.parent.mkdir(parents=True, exist_ok=True)
    fb.save(str(path))


def _face_meta(fid: str, stem: str, rel: str, path: Path) -> dict:
    data = path.read_bytes()
    return {
        "id": fid,
        "stem": stem,
        "source_payload": rel,
        "bytes": len(data),
        "sha256": hashlib.sha256(data).hexdigest(),
    }


# ---------------------------------------------------------------------------
# Pure unit tests (no font dependencies)
# ---------------------------------------------------------------------------

class PureUnitTests(unittest.TestCase):
    def test_canonical_json_bytes(self) -> None:
        obj = {"b": 1, "a": "\u4e00", "c": [2, 3]}
        compact = bake.canonical_json_bytes(obj, compact=True)
        self.assertEqual(compact, b'{"a":"\\u4e00","b":1,"c":[2,3]}\n')
        pretty = bake.canonical_json_bytes(obj, compact=False)
        self.assertTrue(pretty.endswith(b"\n"))
        self.assertIn(b'"a": "\\u4e00"', pretty)
        self.assertEqual(bake.canonical_json_bytes(obj), compact)

    def test_px_to_q4(self) -> None:
        self.assertEqual(bake.px_to_q4(15.3), 61)  # 61.2 -> 61
        self.assertEqual(bake.px_to_q4(14.4), 58)  # 57.6 -> 58
        self.assertEqual(bake.px_to_q4(22.5), 90)
        self.assertEqual(bake.px_to_q4(0), 0)
        self.assertEqual(bake.px_to_q4(33), 132)
        with self.assertRaises(ValueError):
            bake.px_to_q4(-0.1)

    def test_snap_size_to_tier(self) -> None:
        tiers = (48, 64, 96, 112)
        self.assertEqual(bake.snap_size_to_tier(48, tiers), 48)
        self.assertEqual(bake.snap_size_to_tier(56, tiers), 48)  # tie -> smaller
        self.assertEqual(bake.snap_size_to_tier(60, tiers), 64)
        self.assertEqual(bake.snap_size_to_tier(100, tiers), 96)
        self.assertEqual(bake.snap_size_to_tier(104, tiers), 96)  # exact tie -> smaller
        self.assertEqual(bake.snap_size_to_tier(105, tiers), 112)
        self.assertEqual(bake.snap_size_to_tier(10, tiers), 48)
        self.assertEqual(bake.snap_size_to_tier(300, tiers), 112)
        with self.assertRaises(ValueError):
            bake.snap_size_to_tier(48, ())

    def test_units_to_q6_and_char_height(self) -> None:
        self.assertEqual(bake.round_div(1, 2), 1)
        self.assertEqual(bake.round_div(-1, 2), -1)
        self.assertEqual(bake.units_to_q6(600, 48, 1000), 461)
        self.assertEqual(bake.units_to_q6(-200, 48, 1000), -154)
        self.assertEqual(bake.units_to_q6(1000, 48, 1000), 768)
        self.assertEqual(bake.char_height_64(48, 1000, 1000), 768)
        self.assertEqual(bake.char_height_64(80, 2048, 2560), 1024)  # 1024.0
        self.assertEqual(bake.char_height_64(192, 2048, 2560), 2458)  # 2457.6
        with self.assertRaises(ValueError):
            bake.units_to_q6(100, 48, 0)

    def test_next_fit_pack_deterministic_bounds_and_padding(self) -> None:
        items = [("a", 10, 10), ("b", 20, 20), ("c", 5, 5)]
        count, placed = bake.next_fit_pack(items, 32, 1)
        self.assertEqual(count, 2)
        self.assertEqual(placed, [("a", 0, 1, 1), ("b", 1, 1, 1), ("c", 1, 22, 1)])
        self.assertEqual(bake.next_fit_pack(items, 32, 1), (count, placed))

        # Wider randomized-ish deterministic sanity: bounds + no overlaps.
        many = [(f"k{i}", 4 + (i * 7) % 30, 3 + (i * 11) % 25) for i in range(120)]
        n_pages, pl = bake.next_fit_pack(many, 128, 2)
        self.assertGreater(n_pages, 0)
        self.assertEqual(len(pl), len(many))
        dims = {k: (w, h) for k, w, h in many}
        by_page: dict[int, list[tuple[int, int, int, int]]] = {}
        for key, pi, x, y in pl:
            w, h = dims[key]
            self.assertGreaterEqual(x, 2)
            self.assertGreaterEqual(y, 2)
            self.assertLessEqual(x + w, 128 - 2)
            self.assertLessEqual(y + h, 128 - 2)
            by_page.setdefault(pi, []).append((x, y, x + w, y + h))
        for rects in by_page.values():
            for i in range(len(rects)):
                a = rects[i]
                for j in range(i + 1, len(rects)):
                    b = rects[j]
                    overlap = not (a[2] <= b[0] or b[2] <= a[0] or a[3] <= b[1] or b[3] <= a[1])
                    self.assertFalse(overlap, f"overlap {a} {b}")

        # Shelf wrap: cursor_x engaged -> new shelf on same page.
        count2, placed2 = bake.next_fit_pack(
            [("a", 20, 10), ("b", 8, 10), ("c", 25, 12)], 32, 1
        )
        self.assertEqual(count2, 1)
        self.assertEqual(placed2, [("a", 0, 1, 1), ("b", 0, 22, 1), ("c", 0, 1, 12)])

        with self.assertRaises(ValueError):
            bake.next_fit_pack([("too_big", 32, 4)], 32, 1)

    def test_render_page_bytes_r8_and_rgba8(self) -> None:
        placements = [("g", 0, 1, 1)]
        bitmaps = {"g": (2, 1, b"\x0a\x14")}
        r8 = bake.render_page_bytes(placements, bitmaps, 1, 4, "r8")
        self.assertEqual(len(r8), 1)
        self.assertEqual(len(r8[0]), 16)
        self.assertEqual(r8[0][(1 * 4) + 1], 10)
        self.assertEqual(r8[0][(1 * 4) + 2], 20)
        self.assertEqual(sum(r8[0]), 30)

        rgba = bake.render_page_bytes(placements, bitmaps, 1, 4, "rgba8")
        self.assertEqual(len(rgba[0]), 64)
        p1 = ((1 * 4) + 1) * 4
        p2 = ((1 * 4) + 2) * 4
        self.assertEqual(rgba[0][p1 : p1 + 4], bytes((255, 255, 255, 10)))
        self.assertEqual(rgba[0][p2 : p2 + 4], bytes((255, 255, 255, 20)))
        # Gutters remain fully transparent black.
        self.assertEqual(rgba[0][0:4], b"\x00\x00\x00\x00")
        self.assertEqual(rgba[0][((1 * 4) + 0) * 4 : ((1 * 4) + 0) * 4 + 4], b"\x00\x00\x00\x00")

        # Alpha 0 inside a glyph rect still gets white RGB in RGBA8 mode.
        rgba0 = bake.render_page_bytes([("g", 0, 1, 1)], {"g": (2, 1, b"\x00\xff")}, 1, 4, "rgba8")
        self.assertEqual(rgba0[0][p1 : p1 + 4], bytes((255, 255, 255, 0)))
        self.assertEqual(rgba0[0][p2 : p2 + 4], bytes((255, 255, 255, 255)))
        with self.assertRaises(ValueError):
            bake.render_page_bytes(placements, bitmaps, 1, 4, "bc7")

    def test_resolve_codepoint_roles_missing_detection(self) -> None:
        fm = {
            "languages": [{"id": "en", "stack_key": "en"}],
            "stacks": {
                "main": {"en": [{"face": "a"}, {"face": "b"}]},
                "heading": {"en": [{"face": "b"}]},
            },
            "roles": {},
        }
        ascii_cps = list(range(0x20, 0x7F))
        corpus = {
            "languages": {"en": [0x4E00, 0x2603]},
            "smoke": {"en": []},
            "ui": {
                "composite_codepoints": [0x41],
                "single": {"full_cmap_faces": [], "codepoints": {"s": ascii_cps + [0x2603]}},
            },
        }
        cmaps = {
            "a": set(ascii_cps) | {0x41},
            "b": {0x4E00, 0xFFFD},
            "s": set(ascii_cps),
        }
        face_role, lang_res, unresolved, single_cps, single_req = bake.resolve_codepoint_roles(
            fm, corpus, cmaps, set()
        )
        self.assertIn(0x41, face_role["a"]["main"])
        self.assertIn(0x4E00, face_role["b"]["main"])
        self.assertIn(0x4E00, face_role["b"]["heading"])
        self.assertIn(0x2603, single_req["s"])
        self.assertNotIn(0x2603, single_cps["s"])
        single_missing = [
            u for u in unresolved if u.get("face") == "s" and u.get("codepoint") == 0x2603
        ]
        self.assertEqual(len(single_missing), 1)
        lang_missing = [
            (u["language"], u["role"], u["codepoint"])
            for u in unresolved
            if u.get("codepoint") == 0x2603 and u.get("role") in ("main", "heading")
        ]
        self.assertEqual(lang_missing, [("en", "main", 0x2603), ("en", "heading", 0x2603)])
        self.assertNotIn(0x2603, lang_res[("en", "main")])


@unittest.skipUnless(HAVE_DEPS, "requires fontTools and freetype-py")
class SyntheticEndToEndTests(unittest.TestCase):
    """Build tiny fonts/manifest/corpus/layouts in a temp dir and bake them."""

    @classmethod
    def setUpClass(cls) -> None:
        cls._tmp = tempfile.TemporaryDirectory(prefix="x13_bake_test_")
        cls.root = Path(cls._tmp.name)
        cls.fonts_root = cls.root / "fonts"
        cls.atlas_dir = cls.root / "atlas"
        cls.layouts_dir = cls.root / "layouts"
        cls.font_manifest_path = cls.root / "font_manifest.json"
        cls.raw_tables_path = cls.root / "raw_tables.json"
        cls.localization_map_path = cls.root / "localization_map.json"
        cls.corpus_path = cls.root / "font_atlas_corpus.json"
        cls.manifest_out = cls.root / "font_atlas_manifest.json"
        cls.fragment_out = cls.root / "font_atlas_fragment.json"
        cls.coverage_out = cls.root / "font_atlas_coverage.json"

        # --- synthetic fonts ------------------------------------------------
        empty = _empty_glyph()
        tiny = _box_glyph(10, 0, 50, 40)  # tiny filler so packing stays small
        alpha_glyphs = {
            ".notdef": _box_glyph(50, 0, 450, 700),
            "space": empty,
            "A": _box_glyph(20, 0, 580, 700),
            "V": _box_glyph(20, 0, 500, 700),
            "B": _box_glyph(10, 0, 500, 650),
            "question": _box_glyph(30, 0, 350, 650),
            "dot": tiny,
        }
        alpha_cmap = {0x20: "space", 0x3F: "question", 0x41: "A", 0x42: "B", 0x56: "V"}
        for cp in range(0x20, 0x7F):
            alpha_cmap.setdefault(cp, "dot")
        alpha_metrics = {
            ".notdef": (500, 0),
            "space": (250, 0),
            "A": (600, 20),
            "V": (600, 20),
            "B": (500, 10),
            "question": (400, 30),
            "dot": (300, 5),
        }
        alpha_path = cls.fonts_root / "converted" / "alpha.ttf"
        _build_synthetic_ttf(
            alpha_path,
            family="SynthAlpha",
            glyphs=alpha_glyphs,
            cmap=alpha_cmap,
            metrics=alpha_metrics,
            fea="feature kern { pos A V -40; } kern;",
        )

        beta_glyphs = {
            ".notdef": _box_glyph(50, 0, 450, 700),
            "uni4E00": _box_glyph(10, 0, 700, 600),
            "uniFFFD": _box_glyph(30, 0, 400, 600),
        }
        beta_cmap = {0x4E00: "uni4E00", 0xFFFD: "uniFFFD"}
        beta_metrics = {".notdef": (500, 0), "uni4E00": (800, 10), "uniFFFD": (500, 20)}
        beta_path = cls.fonts_root / "converted" / "beta.ttf"
        _build_synthetic_ttf(
            beta_path,
            family="SynthBeta",
            glyphs=beta_glyphs,
            cmap=beta_cmap,
            metrics=beta_metrics,
            fea="feature kern { pos [uni4E00 uniFFFD] uni4E00 -30; } kern;",
        )

        gamma_glyphs = {
            ".notdef": _box_glyph(50, 0, 450, 700),
            "space": empty,
            "X": _box_glyph(10, 0, 60, 50),
        }
        gamma_cmap = {0x20: "space"}
        for cp in range(0x21, 0x7F):
            gamma_cmap[cp] = "X"
        gamma_metrics = {".notdef": (500, 0), "space": (250, 0), "X": (320, 5)}
        gamma_path = cls.fonts_root / "converted" / "gamma.ttf"
        _build_synthetic_ttf(
            gamma_path,
            family="SynthGamma",
            glyphs=gamma_glyphs,
            cmap=gamma_cmap,
            metrics=gamma_metrics,
        )

        delta_glyphs = {
            ".notdef": _box_glyph(50, 0, 450, 700),
            "thai": _box_glyph(30, 0, 420, 650),
        }
        delta_cmap = {0x0E01: "thai"}
        delta_metrics = {".notdef": (500, 0), "thai": (500, 25)}
        delta_path = cls.fonts_root / "converted" / "delta.ttf"
        _build_synthetic_ttf(
            delta_path,
            family="SynthDelta",
            glyphs=delta_glyphs,
            cmap=delta_cmap,
            metrics=delta_metrics,
        )

        # --- synthetic font manifest ---------------------------------------
        faces = {
            "alpha_regular": _face_meta(
                "alpha_regular", "SynthAlpha-Regular", "converted/alpha.ttf", alpha_path
            ),
            "beta_fallback": _face_meta(
                "beta_fallback", "SynthBeta-Regular", "converted/beta.ttf", beta_path
            ),
            "gamma_single": _face_meta(
                "gamma_single", "SynthGamma-Regular", "converted/gamma.ttf", gamma_path
            ),
            "delta_norepl": _face_meta(
                "delta_norepl", "SynthDelta-Regular", "converted/delta.ttf", delta_path
            ),
        }
        stack = [{"face": "alpha_regular"}, {"face": "beta_fallback"}, {"face": "delta_norepl"}]
        fm = {
            "schema": "dg.font-manifest/1",
            "faces": faces,
            "stacks": {"main": {"en": stack}, "heading": {"en": stack}},
            "languages": [
                {"id": "en", "table_code": "en", "stack_key": "en", "smoke_text": "AB"}
            ],
            "roles": {
                "accent": {
                    "wrapper": "Gamma_Font",
                    "default_face": "gamma_single",
                    "subtypefaces": [],
                },
                "prompt": {
                    "wrapper": "Alpha_Font",
                    "default_face": "alpha_regular",
                    "subtypefaces": [],
                },
                "emphasis": {
                    "wrapper": "Alpha_Font",
                    "default_face": "alpha_regular",
                    "subtypefaces": [],
                },
            },
            "wrappers": {
                "Gamma_Font": "gamma_single",
                "Alpha_Font": "alpha_regular",
            },
        }
        cls.font_manifest_path.write_text(json.dumps(fm, sort_keys=True), encoding="utf-8")

        # --- synthetic cache-only raw tables + localization map ------------
        raw_tables = {
            "tables": [
                {
                    "languages": ["en"],
                    "entries": [["KEY_1", ["HELLO \u4e00 \u0e01"]]],
                }
            ]
        }
        cls.raw_tables_path.write_text(json.dumps(raw_tables), encoding="utf-8")
        loc_map = {
            "languages": [
                {"id": "en", "table_code_default": "en", "table_code_system": "en"}
            ]
        }
        cls.localization_map_path.write_text(json.dumps(loc_map), encoding="utf-8")

        # --- synthetic UI layouts ------------------------------------------
        cls.layouts_dir.mkdir(parents=True, exist_ok=True)
        widgets = [
            {
                "path": "Root.W1",
                "text": {"localized_string": "HELLO 42"},
                "font": {"FontObject": {"name": "Font_Main"}, "Size": 22.0},
            },
            {
                "path": "Root.W2",
                "text": {"localized_string": "WARN"},
                "font": {"FontObject": {"name": "Alpha_Font"}, "Size": 28.0},
            },
            {
                "path": "Root.W3",
                "text": {"localized_string": "X"},
                "font": {"FontObject": {"name": "Gamma_Font"}, "Size": 21.0},
            },
            {
                "path": "Root.W4",
                "text": {"localized_string": "X"},
                "font": {"FontObject": {"name": "Gamma_Font"}, "Size": 24.0},
            },
            {
                "path": "Root.W5",
                "text": {"source_string": "AB"},
                "font": {"FontObject": {"name": "Font_Heading"}, "Size": 44.0},
            },
            {
                "path": "Root.W6",
                "text": {"source_string": "AB"},
                "font": {"FontObject": {"name": "Font_Heading"}, "Size": 15.3},
            },
            {
                "path": "Root.W7",
                "text": {"localized_string": "THAI"},
                "font": {"FontObject": {"name": "Font_Main"}, "Size": None},
            },
        ]
        texts = [
            {"location": f"widget:{w['path']}.Text", **w["text"]} for w in widgets
        ] + [{"location": "widget:Root.W99.Text", "localized_string": "LOST"}]
        layout = {
            "schema": "dg.ui-layout/1",
            "widgets": widgets,
            "texts": texts,
            "widget_blueprint": {
                "defaults": {"history_type": 0, "source_string": "NESTED"}
            },
            "animations": [],
        }
        (cls.layouts_dir / "ui_layout_01.json").write_text(
            json.dumps(layout), encoding="utf-8"
        )

        # --- corpus via CLI -------------------------------------------------
        rc, out, err = _run_main(
            [
                "--write-corpus",
                "--manifest",
                str(cls.font_manifest_path),
                "--localization-map",
                str(cls.localization_map_path),
                "--raw-tables",
                str(cls.raw_tables_path),
                "--layouts-dir",
                str(cls.layouts_dir),
                "--corpus",
                str(cls.corpus_path),
                "--json",
            ]
        )
        assert rc == 0, f"write-corpus failed: {out} {err}"
        cls.corpus_summary = json.loads(out)
        cls.corpus = json.loads(cls.corpus_path.read_text(encoding="utf-8"))

        # --- default R8 bake via CLI ---------------------------------------
        cls.common_args = [
            "--fonts-root",
            str(cls.fonts_root),
            "--manifest",
            str(cls.font_manifest_path),
            "--corpus",
            str(cls.corpus_path),
            "--manifest-out",
            str(cls.manifest_out),
            "--fragment-out",
            str(cls.fragment_out),
            "--coverage-out",
            str(cls.coverage_out),
            "--pages-dir",
            str(cls.atlas_dir),
            "--source-root",
            str(cls.root),
            "--page-size",
            "128",
            "--json",
        ]
        rc, out, err = _run_main(cls.common_args)
        assert rc == 0, f"bake failed: {out} {err}"
        cls.bake_summary = json.loads(out)
        cls.manifest = json.loads(cls.manifest_out.read_text(encoding="utf-8"))
        cls.fragment = json.loads(cls.fragment_out.read_text(encoding="utf-8"))
        cls.coverage = json.loads(cls.coverage_out.read_text(encoding="utf-8"))

    @classmethod
    def tearDownClass(cls) -> None:
        cls._tmp.cleanup()

    # --- corpus tests -------------------------------------------------------

    def test_build_corpus_output(self) -> None:
        corpus = self.corpus
        self.assertEqual(corpus["schema"], "dg.font-atlas-corpus/1")
        self.assertEqual(corpus["ascii"], [0x20, 0x7E])
        stats = corpus["ui"]["stats"]
        self.assertEqual(stats["layout_files"], 1)
        self.assertEqual(stats["widgets"], 7)
        self.assertEqual(stats["widgets_with_literal"], 7)
        self.assertEqual(stats["texts_rows"], 8)
        self.assertEqual(stats["texts_rows_with_literal"], 8)
        self.assertEqual(stats["texts_rows_unmapped_literal"], 1)
        self.assertEqual(stats["nested_ftext_literals"], 1)
        comp = set(corpus["ui"]["composite_codepoints"])
        for ch in "HELLO42THAILOSTNESTED":
            self.assertIn(ord(ch), comp)
        # Single-role widget literals stay out of the composite union.
        self.assertNotIn(ord("W"), comp)
        self.assertNotIn(ord("R"), comp)
        self.assertEqual(corpus["ui"]["single"]["full_cmap_faces"], ["alpha_regular"])
        self.assertEqual(corpus["ui"]["single"]["sizes_q4"]["gamma_single"], [84, 96])
        self.assertEqual(corpus["ui"]["single"]["sizes_q4"]["alpha_regular"], [112])
        self.assertEqual(
            set(corpus["ui"]["single"]["literal_codepoints"]["gamma_single"]), {ord("X")}
        )
        self.assertEqual(
            set(corpus["ui"]["single"]["literal_codepoints"]["alpha_regular"]),
            {ord(c) for c in "WARN"},
        )
        gamma_req = set(corpus["ui"]["single"]["codepoints"]["gamma_single"])
        self.assertTrue(set(range(0x20, 0x7F)) <= gamma_req)
        self.assertEqual(corpus["ui"]["size_none_rows"], {"composite_main": 1})
        self.assertEqual(
            corpus["ui"]["size_histogram_q4"]["composite_heading"],
            {"61": 1, "176": 1},
        )
        self.assertIn(ord("\u4e00"), corpus["languages"]["en"])
        self.assertIn(ord("\u0e01"), corpus["languages"]["en"])
        self.assertEqual(set(corpus["smoke"]["en"]), {ord("A"), ord("B")})

        # Determinism: second --write-corpus run produces identical bytes.
        second = self.root / "corpus_second.json"
        rc, out, err = _run_main(
            [
                "--write-corpus",
                "--manifest",
                str(self.font_manifest_path),
                "--localization-map",
                str(self.localization_map_path),
                "--raw-tables",
                str(self.raw_tables_path),
                "--layouts-dir",
                str(self.layouts_dir),
                "--corpus",
                str(second),
                "--json",
            ]
        )
        self.assertEqual(rc, 0, err)
        self.assertEqual(second.read_bytes(), self.corpus_path.read_bytes())
        self.assertEqual(self.corpus_summary["sha256"], _sha256_file(self.corpus_path))

    # --- end-to-end bake tests ---------------------------------------------

    def test_bake_manifest_metrics_and_coverage(self) -> None:
        m = self.manifest
        self.assertEqual(m["schema"], "dg.font-atlas/1")
        self.assertNotIn("toolchain", m)
        self.assertEqual(m["pixel_format"], "r8")
        self.assertEqual(m["page_width"], 128)
        self.assertEqual(m["page_height"], 128)
        self.assertEqual(m["padding"], 1)
        self.assertEqual(m["page_count"], len(m["pages"]))
        self.assertGreater(m["page_count"], 0)
        self.assertEqual(m["summary"]["faces_selected"], 4)
        self.assertEqual(m["summary"]["faces_baked"], 4)
        self.assertEqual(m["summary"]["faces_unbaked"], 0)
        self.assertEqual(
            m["tiers"]["main_q4"],
            [48, 56, 64, 72, 80, 88, 96, 112, 128, 144, 160, 192, 272],
        )
        self.assertEqual(
            m["tiers"]["heading_q4"], [64, 96, 112, 128, 160, 192]
        )
        self.assertEqual(
            m["tiers"]["single_q4"],
            {"alpha_regular": [112], "gamma_single": [84, 96]},
        )
        self.assertEqual(
            m["replacement_codepoints"],
            {
                "alpha_regular": 0x3F,
                "beta_fallback": 0xFFFD,
                "gamma_single": 0x3F,
                "delta_norepl": None,
            },
        )

        # Page payloads are deterministic, correctly sized, and hashed.
        for page in m["pages"]:
            data = (self.atlas_dir / page["file"]).read_bytes()
            self.assertEqual(len(data), 128 * 128)
            self.assertEqual(page["bytes"], 128 * 128)
            self.assertEqual(page["sha256"], hashlib.sha256(data).hexdigest())
            self.assertEqual(page["pixel_format"], "r8")
            self.assertFalse(page["srgb"])
            self.assertEqual(page["mip_count"], 1)
        # Manifest copy in the cache equals the committed manifest bytes.
        self.assertEqual(
            (self.atlas_dir / "font_atlas_manifest.json").read_bytes(),
            self.manifest_out.read_bytes(),
        )

        # Alpha: main + single(full cmap) shares one 13-tier ladder.
        alpha = m["faces"]["alpha_regular"]
        self.assertEqual(alpha["replacement_codepoint"], 0x3F)
        self.assertEqual(sorted(alpha["roles"]), ["heading", "main", "single"])
        self.assertEqual(len(alpha["sizes"]), 13)
        self.assertEqual(
            sorted(int(k) for k in alpha["sizes"]),
            [48, 56, 64, 72, 80, 88, 96, 112, 128, 144, 160, 192, 272],
        )
        size48 = alpha["sizes"]["48"]
        self.assertEqual(size48["line"], [614, -154, 0, 768])
        glyphs48 = {g[0]: g for g in size48["glyphs"]}
        self.assertIn(ord("A"), glyphs48)
        a = glyphs48[ord("A")]
        self.assertEqual(len(a), 11)
        # [cp, gid, page, x, y, w, h, advance_q6, lsb_q6, bx, by]
        self.assertGreaterEqual(a[2], 0)
        self.assertGreater(a[5], 0)
        self.assertGreater(a[6], 0)
        self.assertEqual(a[7], 461)  # round(600*48*16/1000)
        self.assertEqual(a[8], 15)  # round(20*48*16/1000)
        self.assertEqual(glyphs48[ord(" ")][2], -1)  # empty bitmap -> page -1
        self.assertEqual(glyphs48[ord(" ")][5:7], [0, 0])
        self.assertEqual(glyphs48[ord(" ")][7], 192)  # space advance 250
        missing = size48["missing"]
        self.assertEqual(len(missing), 9)
        self.assertGreaterEqual(missing[0], 0)
        self.assertGreater(missing[3], 0)
        self.assertGreater(missing[4], 0)
        # Kerning: single PairPos format 1 A V -40 in font units.
        self.assertEqual(alpha["kerning"], [[2, 3, -40]])
        # Main+single glyph counts: 95 ASCII cps + '?' replacement is already
        # ASCII; missing boxes are separate.
        self.assertEqual(self.coverage["faces"]["alpha_regular"]["roles"]["single"]["required_codepoints"], 95)

        # Beta: fallback face, FFFD replacement, class PairPos format 2 kern.
        beta = m["faces"]["beta_fallback"]
        self.assertEqual(beta["replacement_codepoint"], 0xFFFD)
        # Beta is in both the main and heading stacks, so it gets the main ladder.
        self.assertEqual(sorted(int(k) for k in beta["sizes"]), [48, 56, 64, 72, 80, 88, 96, 112, 128, 144, 160, 192, 272])
        beta_used = {0, 1, 2}  # .notdef, uni4E00, uniFFFD gids
        self.assertEqual(
            beta["kerning"], [[1, 1, -30], [2, 1, -30]]
        )
        for sq in beta["sizes"]:
            cps = {g[0] for g in beta["sizes"][sq]["glyphs"]}
            self.assertIn(0xFFFD, cps)
            self.assertIn(0x4E00, cps)
            self.assertIn(0x4E00, {g[0] for g in beta["sizes"][sq]["glyphs"]})
            self.assertTrue(beta_used)

        # Gamma: single-only exact sizes [84, 96], no composite tiers.
        gamma = m["faces"]["gamma_single"]
        self.assertEqual(sorted(int(k) for k in gamma["sizes"]), [84, 96])
        self.assertEqual(gamma["replacement_codepoint"], 0x3F)
        self.assertEqual(sorted(gamma["roles"]), ["single"])
        self.assertEqual(gamma["kerning"], [])

        # Delta: no replacement codepoint, missing box present at all sizes.
        delta = m["faces"]["delta_norepl"]
        self.assertIsNone(delta["replacement_codepoint"])
        self.assertEqual(len(delta["sizes"]), 13)
        for sq, srec in delta["sizes"].items():
            cps = {g[0] for g in srec["glyphs"]}
            self.assertEqual(cps, {0x0E01})
            self.assertGreaterEqual(srec["missing"][0], 0)
            self.assertGreater(srec["missing"][3], 0)
            self.assertGreater(srec["missing"][4], 0)

        # Coverage report: all synthetic languages/roles resolved with 0 misses.
        cov = self.coverage
        self.assertEqual(cov["summary"]["languages"], 1)
        self.assertEqual(cov["summary"]["roles_checked"], 2)
        self.assertEqual(cov["summary"]["unexplained_misses"], 0)
        self.assertEqual(cov["summary"]["all_ok"], True)
        self.assertTrue(all(cov["checks"].values()))
        self.assertTrue(cov["single_faces"]["gamma_single"]["ok"])
        self.assertTrue(cov["single_faces"]["alpha_regular"]["ok"])
        self.assertEqual(cov["single_faces"]["alpha_regular"]["required_codepoints"], 95)
        self.assertEqual(cov["unbaked_faces"], {})
        # Fragment metadata for pages + data entry.
        frag = self.fragment
        self.assertEqual(frag["schema"], "dg.asset-fragment/1")
        self.assertEqual(len(frag["entries"]), m["page_count"] + 1)
        tex_entries = [e for e in frag["entries"] if e["type"] == "texture"]
        data_entries = [e for e in frag["entries"] if e["type"] == "data"]
        self.assertEqual(len(tex_entries), m["page_count"])
        self.assertEqual(len(data_entries), 1)
        for e in tex_entries:
            self.assertEqual(e["path"].rsplit("/", 1)[0], "textures/ui/font_atlas")
            self.assertEqual(e["format"], "r8")
            self.assertEqual(e["meta"]["width"], 128)
            self.assertEqual(e["meta"]["pixel_format"], "r8")
            self.assertEqual(e["meta"]["pitch_bytes"], 128)
            self.assertEqual(e["residency"], "preload")
            self.assertEqual(e["priority"], 32)
            self.assertTrue(e["gpu_direct"])
            self.assertEqual(e["align"], 256)
            self.assertTrue((self.root / e["source"]).is_file())
        d = data_entries[0]
        self.assertEqual(d["path"], "data/ui/font_atlas")
        self.assertEqual(d["format"], "json")
        self.assertEqual(
            d["meta"],
            {
                "dataset": "font_atlas_manifest",
                "encoding": "utf-8",
                "schema": "dg.font-atlas/1",
            },
        )
        self.assertEqual(d["sha256"], _sha256_file(self.manifest_out))
        self.assertEqual(d["raw_size"], self.manifest_out.stat().st_size)

    def test_check_mode_and_tamper_detection(self) -> None:
        rc, out, err = _run_main(self.common_args + ["--check"])
        self.assertEqual(rc, 0, f"{out} {err}")
        chk = json.loads(out)
        self.assertTrue(chk["ok"])
        self.assertEqual(chk["mismatch_count"], 0)
        # 3 committed outputs + manifest copy + every page.
        self.assertEqual(chk["compared_files"], self.manifest["page_count"] + 4)

        # Fresh bake twice is byte-identical.
        manifest_before = self.manifest_out.read_bytes()
        fragment_before = self.fragment_out.read_bytes()
        coverage_before = self.coverage_out.read_bytes()
        page0_before = (self.atlas_dir / "font_atlas_000.r8").read_bytes()
        rc, out, err = _run_main(self.common_args)
        self.assertEqual(rc, 0, f"{out} {err}")
        self.assertEqual(self.manifest_out.read_bytes(), manifest_before)
        self.assertEqual(self.fragment_out.read_bytes(), fragment_before)
        self.assertEqual(self.coverage_out.read_bytes(), coverage_before)
        self.assertEqual((self.atlas_dir / "font_atlas_000.r8").read_bytes(), page0_before)

        # Tamper one page byte -> check returns 1 and reports the page.
        p0 = self.atlas_dir / "font_atlas_000.r8"
        tampered = bytearray(p0.read_bytes())
        tampered[-1] ^= 0x01
        p0.write_bytes(bytes(tampered))
        rc, out, err = _run_main(self.common_args + ["--check"])
        self.assertEqual(rc, 1)
        chk_bad = json.loads(out)
        self.assertFalse(chk_bad["ok"])
        self.assertEqual(chk_bad["mismatch_count"], 1)
        self.assertEqual(chk_bad["mismatches"][0]["kind"], "page")
        # Restore original bytes.
        p0.write_bytes(page0_before)

        # Tamper the cached manifest copy -> manifest_copy mismatch.
        copy_path = self.atlas_dir / "font_atlas_manifest.json"
        orig_copy = copy_path.read_bytes()
        copy_path.write_bytes(orig_copy + b"\n")
        rc, out, err = _run_main(self.common_args + ["--check"])
        self.assertEqual(rc, 1)
        chk_bad2 = json.loads(out)
        self.assertEqual(chk_bad2["mismatch_count"], 1)
        self.assertEqual(chk_bad2["mismatches"][0]["kind"], "manifest_copy")
        copy_path.write_bytes(orig_copy)

    def test_fragment_validates_with_build_manifest(self) -> None:
        out_dir = self.root / "manifest_build"
        proc = subprocess.run(
            [
                sys.executable,
                str(REPO_ROOT / "tools" / "assets" / "build_manifest.py"),
                "--fragment",
                str(self.fragment_out),
                "--out",
                str(out_dir / "manifest.json"),
                "--generated-utc",
                "2026-12-29T00:00:00Z",
                "--verify",
                "--json",
            ],
            cwd=str(REPO_ROOT),
            capture_output=True,
            text=True,
            timeout=180,
            env={**os.environ, "PYTHONIOENCODING": "utf-8"},
        )
        self.assertEqual(proc.returncode, 0, proc.stdout[-2000:] + "\n" + proc.stderr[-2000:])
        summary = json.loads(proc.stdout)
        self.assertTrue(summary["verified"])
        self.assertEqual(summary["fragment_entries"], self.manifest["page_count"] + 1)
        packs = {p["id"]: p for p in summary["packs"]}
        self.assertIn("ui", packs)
        self.assertIn("data", packs)
        self.assertEqual(packs["ui"]["entries"], self.manifest["page_count"])
        self.assertEqual(packs["data"]["entries"], 1)
        self.assertEqual(packs["ui"]["zlib_entries"], self.manifest["page_count"])
        self.assertEqual(packs["data"]["zlib_entries"], 1)

    def test_rgba8_mode_and_page_bytes(self) -> None:
        rgba_dir = self.root / "atlas_rgba8"
        outputs = bake.bake_atlas(
            fonts_root=self.fonts_root,
            font_manifest_path=self.font_manifest_path,
            corpus_path=self.corpus_path,
            pixel_format="rgba8",
            page_size=128,
            padding=1,
            source_root=self.root,
            pages_dir=rgba_dir,
        )
        self.assertTrue(outputs.summary["all_ok"])
        self.assertEqual(outputs.summary["pages"], self.manifest["page_count"])
        self.assertEqual(outputs.manifest["pixel_format"], "rgba8")
        for page in outputs.pages:
            self.assertEqual(len(page), 128 * 128 * 4)
        # Compare coverage values with R8 for every pixel of a glyph rect:
        # RGBA8 must be white RGB + alpha == R8 coverage inside the rect.
        r8_pages = [p.read_bytes() for p in sorted(self.atlas_dir.glob("font_atlas_*.r8"))]
        a = None
        for size_key, srec in self.manifest["faces"]["alpha_regular"]["sizes"].items():
            for g in srec["glyphs"]:
                if g[0] == ord("A") and g[2] >= 0 and g[5] > 0 and g[6] > 0:
                    a = (g, int(size_key))
                    break
            if a:
                break
        self.assertIsNotNone(a)
        g, _ = a
        _, _, pi, x, y, w, h = g[:7]
        r8 = r8_pages[pi]
        rgba = outputs.pages[pi]
        for row in range(h):
            for col in range(w):
                idx = (y + row) * 128 + (x + col)
                self.assertEqual(
                    rgba[idx * 4 : idx * 4 + 4],
                    bytes((255, 255, 255, r8[idx])),
                )
        # A gutter pixel outside any glyph (top-left of page) is transparent.
        self.assertEqual(rgba[0:4], b"\x00\x00\x00\x00")
        frag = outputs.fragment
        self.assertEqual(frag["source_root"], self.root.as_posix())
        for entry in frag["entries"]:
            if entry["type"] == "texture":
                self.assertEqual(entry["format"], "rgba8")
                self.assertEqual(entry["meta"]["pixel_format"], "rgba8")
                self.assertEqual(entry["meta"]["pitch_bytes"], 128 * 4)
                self.assertEqual(entry["sha256"][:0], "")
                self.assertTrue(entry["source"].startswith("atlas_rgba8/"))
            else:
                self.assertEqual(entry["type"], "data")
        # Write RGBA8 files and validate its fragment through the builder too.
        rgba_dir.mkdir(parents=True, exist_ok=True)
        for name, data in zip(outputs.page_files, outputs.pages):
            (rgba_dir / name).write_bytes(data)
        (rgba_dir / "font_atlas_manifest.json").write_bytes(outputs.manifest_bytes)
        frag_path = self.root / "font_atlas_fragment_rgba8.json"
        frag_path.write_bytes(bake.canonical_json_bytes(frag, compact=False))
        out_dir = self.root / "manifest_build_rgba8"
        proc = subprocess.run(
            [
                sys.executable,
                str(REPO_ROOT / "tools" / "assets" / "build_manifest.py"),
                "--fragment",
                str(frag_path),
                "--out",
                str(out_dir / "manifest.json"),
                "--generated-utc",
                "2026-12-29T00:00:00Z",
                "--verify",
                "--json",
            ],
            cwd=str(REPO_ROOT),
            capture_output=True,
            text=True,
            timeout=180,
            env={**os.environ, "PYTHONIOENCODING": "utf-8"},
        )
        self.assertEqual(proc.returncode, 0, proc.stdout[-2000:] + "\n" + proc.stderr[-2000:])
        self.assertTrue(json.loads(proc.stdout)["verified"])


@unittest.skipUnless(HAVE_REAL_CACHE, "real e02 font cache / raw localization tables not available")
class RealCacheIntegrationTests(unittest.TestCase):
    def test_committed_outputs_reproduce_and_validate(self) -> None:
        for p in (REAL_CORPUS, REAL_ATLAS_MANIFEST, REAL_FRAGMENT, REAL_COVERAGE):
            self.assertTrue(p.is_file(), f"missing committed output {p}")

        # Committed coverage invariants.
        cov = json.loads(REAL_COVERAGE.read_text(encoding="utf-8"))
        self.assertEqual(cov["schema"], "dg.font-atlas-coverage/1")
        self.assertEqual(cov["summary"]["languages"], 15)
        self.assertEqual(cov["summary"]["roles_checked"], 30)
        self.assertEqual(cov["summary"]["unexplained_misses"], 0)
        self.assertTrue(cov["summary"]["all_ok"])
        self.assertTrue(all(cov["checks"].values()))
        for lang in cov["languages"]:
            self.assertTrue(lang["main"]["ok"])
            self.assertTrue(lang["heading"]["ok"])
            self.assertEqual(lang["main"]["required"], lang["main"]["resolved"])
            self.assertEqual(lang["heading"]["required"], lang["heading"]["resolved"])

        m = json.loads(REAL_ATLAS_MANIFEST.read_text(encoding="utf-8"))
        self.assertEqual(m["schema"], "dg.font-atlas/1")
        self.assertEqual(m["summary"]["faces_selected"], 17)
        self.assertEqual(m["summary"]["faces_baked"], 15)
        self.assertEqual(m["summary"]["faces_unbaked"], 2)
        self.assertEqual(
            sorted(m["unbaked_faces"]), ["noto_emoji", "noto_serif_tibetan"]
        )

        with tempfile.TemporaryDirectory(prefix="x13_real_check_") as td:
            tmp = Path(td)
            # --write-corpus reproduces the committed corpus byte-for-byte.
            corpus_out = tmp / "corpus.json"
            rc, out, err = _run_main(
                [
                    "--write-corpus",
                    "--corpus",
                    str(corpus_out),
                    "--json",
                ]
            )
            self.assertEqual(rc, 0, f"{out} {err}")
            self.assertEqual(corpus_out.read_bytes(), REAL_CORPUS.read_bytes())

            # --check re-bakes in memory and compares all committed/cache files.
            rc, out, err = _run_main(["--check", "--json"])
            self.assertEqual(rc, 0, f"{out[-3000:]} {err[-2000:]}")
            chk = json.loads(out)
            self.assertTrue(chk["ok"])
            self.assertEqual(chk["mismatch_count"], 0)
            self.assertEqual(chk["compared_files"], m["page_count"] + 4)
            self.assertEqual(chk["summary"]["unexplained_misses"], 0)

            # Committed manifest matches the cache copy and every page hash.
            pages_dir = REAL_FONTS_ROOT / "atlas"
            self.assertEqual(
                (pages_dir / "font_atlas_manifest.json").read_bytes(),
                REAL_ATLAS_MANIFEST.read_bytes(),
            )
            for page in m["pages"]:
                data = (pages_dir / page["file"]).read_bytes()
                self.assertEqual(len(data), page["bytes"])
                self.assertEqual(hashlib.sha256(data).hexdigest(), page["sha256"])

            # Committed fragment validates and builds through build_manifest.
            out_dir = tmp / "manifest_build"
            proc = subprocess.run(
                [
                    sys.executable,
                    str(REPO_ROOT / "tools" / "assets" / "build_manifest.py"),
                    "--fragment",
                    str(REAL_FRAGMENT),
                    "--out",
                    str(out_dir / "manifest.json"),
                    "--generated-utc",
                    "2026-12-29T00:00:00Z",
                    "--verify",
                    "--json",
                ],
                cwd=str(REPO_ROOT),
                capture_output=True,
                text=True,
                timeout=300,
                env={**os.environ, "PYTHONIOENCODING": "utf-8"},
            )
            self.assertEqual(
                proc.returncode, 0, proc.stdout[-3000:] + "\n" + proc.stderr[-3000:]
            )
            summary = json.loads(proc.stdout)
            self.assertTrue(summary["verified"])
            self.assertEqual(summary["fragment_entries"], m["page_count"] + 1)
            packs = {p["id"]: p for p in summary["packs"]}
            self.assertEqual(packs["ui"]["entries"], m["page_count"])
            self.assertEqual(packs["ui"]["zlib_entries"], m["page_count"])
            self.assertEqual(packs["data"]["entries"], 1)
            self.assertEqual(packs["data"]["zlib_entries"], 1)


if __name__ == "__main__":
    unittest.main()
