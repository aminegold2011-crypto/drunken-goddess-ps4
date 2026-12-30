#!/usr/bin/env python3
"""Unit and integration tests for tools/assets/convert_fonts.py (task x03).

Run from the repository root:

    python tests/assets/test_convert_fonts.py -v

Most tests are synthetic: tiny in-memory sfnt fonts built here with valid
table/whole-font checksums.  One integration test re-runs the converter over
the real e02 extracted payloads in C:\\dgps4-cache\\analysis\\fonts and checks
the committed fragment/runtime manifest byte-for-byte; it is skipped when the
cache is absent.  No game payloads are written into the repository.
"""
from __future__ import annotations

import contextlib
import io
import json
import math
import struct
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO_ROOT = HERE.parents[1]
TOOLS_ASSETS = REPO_ROOT / "tools" / "assets"
if str(TOOLS_ASSETS) not in sys.path:
    sys.path.insert(0, str(TOOLS_ASSETS))

import convert_fonts as cf  # noqa: E402

REAL_INVENTORY = REPO_ROOT / "analysis" / "fonts" / "font_inventory.json"
REAL_LOCALIZATION = REPO_ROOT / "analysis" / "text" / "localization_map.json"
REAL_FRAGMENT = REPO_ROOT / "analysis" / "fonts" / "font_fragment.json"
REAL_RUNTIME = REPO_ROOT / "data" / "ui" / "font_manifest.json"
REAL_FONT_ROOT = Path(r"C:\dgps4-cache\analysis\fonts")
HAVE_REAL_CACHE = (
    REAL_FONT_ROOT.is_dir() and REAL_INVENTORY.is_file() and REAL_LOCALIZATION.is_file()
)


# ---------------------------------------------------------------------------
# Synthetic sfnt builders (valid checksums)
# ---------------------------------------------------------------------------


def _checksum(data: bytes) -> int:
    pad = (-len(data)) % 4
    if pad:
        data = data + b"\x00" * pad
    total = 0
    for (value,) in struct.iter_unpack(">I", data):
        total = (total + value) & 0xFFFFFFFF
    return total


def _build_head(units_per_em: int = 1000, index_to_loc_format: int = 0) -> bytes:
    head = bytearray(54)
    struct.pack_into(">I", head, 0, 0x00010000)
    struct.pack_into(">I", head, 4, 0x00010000)
    struct.pack_into(">I", head, 12, 0x5F0F3CF5)
    struct.pack_into(">H", head, 18, units_per_em)
    struct.pack_into(">H", head, 48, 8)
    struct.pack_into(">h", head, 50, index_to_loc_format)
    return bytes(head)


def _build_hhea(num_hmetrics: int = 1) -> bytes:
    hhea = bytearray(36)
    struct.pack_into(">I", hhea, 0, 0x00010000)
    struct.pack_into(">hhh", hhea, 4, 800, -200, 0)
    struct.pack_into(">H", hhea, 10, 1000)
    struct.pack_into(">h", hhea, 18, 1)
    struct.pack_into(">H", hhea, 34, num_hmetrics)
    return bytes(hhea)


def _build_maxp(num_glyphs: int, *, cff: bool = False) -> bytes:
    if cff:
        return struct.pack(">IH", 0x00005000, num_glyphs)
    return struct.pack(">IH", 0x00010000, num_glyphs) + b"\x00" * 26


def _build_hmtx(num_glyphs: int, num_hmetrics: int = 1) -> bytes:
    out = bytearray()
    for _ in range(num_hmetrics):
        out.extend(struct.pack(">Hh", 600, 0))
    out.extend(b"\x00" * (2 * max(0, num_glyphs - num_hmetrics)))
    return bytes(out)


def build_cmap_format4(mapping: dict[int, int]) -> bytes:
    items = sorted((cp, gid) for cp, gid in mapping.items() if cp <= 0xFFFE and gid != 0)
    seg_count = len(items) + 1
    ends = [cp for cp, _ in items] + [0xFFFF]
    starts = [cp for cp, _ in items] + [0xFFFF]
    deltas = [((gid - cp) & 0xFFFF) for cp, gid in items] + [1]
    seg_x2 = seg_count * 2
    selector = int(math.floor(math.log2(seg_count)))
    search_range = 2 * (1 << selector)
    length = 16 + 8 * seg_count
    parts = [
        struct.pack(">HHHHHHH", 4, length, 0, seg_x2, search_range, selector,
                    seg_x2 - search_range),
        struct.pack(f">{seg_count}H", *ends),
        b"\x00\x00",
        struct.pack(f">{seg_count}H", *starts),
        struct.pack(f">{seg_count}H", *deltas),
        struct.pack(f">{seg_count}H", *([0] * seg_count)),
    ]
    return b"".join(parts)


def build_cmap_format6(first: int, gids: list[int]) -> bytes:
    return struct.pack(">HHHHH", 6, 10 + 2 * len(gids), 0, first, len(gids)) + \
        struct.pack(f">{len(gids)}H", *gids)


def build_cmap_format12(mapping: dict[int, int]) -> bytes:
    items = sorted((cp, gid) for cp, gid in mapping.items() if gid != 0)
    groups: list[list[int]] = []
    for cp, gid in items:
        if groups:
            start, end, start_gid = groups[-1]
            if cp == end + 1 and gid == start_gid + (cp - start):
                groups[-1][1] = cp
                continue
        groups.append([cp, cp, gid])
    length = 16 + 12 * len(groups)
    out = [struct.pack(">HHIII", 12, 0, length, 0, len(groups))]
    for start, end, start_gid in groups:
        out.append(struct.pack(">III", start, end, start_gid))
    return b"".join(out)


def build_cmap_format14(selector: int = 0xFE0F) -> bytes:
    length = 10 + 11
    return struct.pack(">HII", 14, length, 1) + selector.to_bytes(3, "big") + \
        struct.pack(">II", 0, 0)


def build_cmap_table(subtables: list[tuple[int, int, bytes]]) -> bytes:
    header = struct.pack(">HH", 0, len(subtables))
    offset = 4 + 8 * len(subtables)
    records = []
    blobs = []
    for platform, encoding, sub in subtables:
        records.append(struct.pack(">HHI", platform, encoding, offset))
        blobs.append(sub)
        offset += len(sub)
    return header + b"".join(records) + b"".join(blobs)


def build_name_table(names: dict[int, str]) -> bytes:
    storage = bytearray()
    records = []
    for name_id in sorted(names):
        raw = names[name_id].encode("utf-16-be")
        records.append(struct.pack(">HHHHHH", 3, 1, 0x0409, name_id, len(raw), len(storage)))
        storage.extend(raw)
    header = struct.pack(">HHH", 0, len(records), 6 + 12 * len(records))
    return header + b"".join(records) + bytes(storage)


def build_sfnt(
    *,
    kind: str = "truetype",
    family: str = "Test Family",
    style: str = "Regular",
    typo_family: str | None = None,
    typo_style: str | None = None,
    mapping: dict[int, int] | None = None,
    cmap_subtables: list[tuple[int, int, bytes]] | None = None,
    num_glyphs: int = 4,
    drop_tables: tuple[str, ...] = (),
    extra_tables: dict[str, bytes] | None = None,
) -> bytes:
    mapping = mapping if mapping is not None else {0x41: 1, 0x42: 2, 0x20: 3, 0x30: 1}
    names = {1: family, 2: style}
    if typo_family is not None:
        names[16] = typo_family
    if typo_style is not None:
        names[17] = typo_style
    if cmap_subtables is None:
        if kind == "opentype":
            sub = build_cmap_format12(mapping)
            cmap_subtables = [(3, 10, sub)]
        else:
            cmap_subtables = [(3, 1, build_cmap_format4(mapping))]
    cff = kind == "opentype"
    tables: dict[str, bytes] = {
        "head": _build_head(),
        "hhea": _build_hhea(),
        "maxp": _build_maxp(num_glyphs, cff=cff),
        "hmtx": _build_hmtx(num_glyphs),
        "cmap": build_cmap_table(cmap_subtables),
        "name": build_name_table(names),
        "post": struct.pack(">I", 0x00030000) + b"\x00" * 28,
        "OS/2": b"\x00" * 78,
    }
    if cff:
        tables["CFF "] = b"SYNTHETIC-CFF-TABLE"
    else:
        tables["glyf"] = b"\x00" * 8
        tables["loca"] = b"\x00" * (2 * (num_glyphs + 1))
    if extra_tables:
        tables.update(extra_tables)
    for tag in drop_tables:
        tables.pop(tag, None)
    tags = sorted(tables)
    count = len(tags)
    selector = int(math.floor(math.log2(count))) if count else 0
    search_range = 16 * (1 << selector) if count else 0
    version = {"truetype": b"\x00\x01\x00\x00", "true": b"true", "opentype": b"OTTO"}[kind]
    header = version + struct.pack(">HHHH", count, search_range, selector, 16 * count - search_range)
    records = []
    blobs = []
    offset = 12 + 16 * count
    head_offset = None
    for tag in tags:
        raw = tables[tag]
        if tag == "head":
            raw = raw[:8] + b"\x00\x00\x00\x00" + raw[12:]
            head_offset = offset
        records.append(struct.pack(">4sIII", tag.encode("ascii"), _checksum(raw), offset, len(raw)))
        pad = (-len(raw)) % 4
        blobs.append(raw + b"\x00" * pad)
        offset += len(raw) + pad
    font = bytearray(header + b"".join(records) + b"".join(blobs))
    adjustment = (0xB1B0AFBA - _checksum(bytes(font))) & 0xFFFFFFFF
    assert head_offset is not None
    struct.pack_into(">I", font, head_offset + 8, adjustment)
    return bytes(font)


def corrupt_table(data: bytes, tag: str, *, at: int = 0) -> bytes:
    count = struct.unpack_from(">H", data, 4)[0]
    out = bytearray(data)
    for i in range(count):
        rec = 12 + 16 * i
        current = data[rec:rec + 4].decode("ascii")
        if current == tag:
            offset, length = struct.unpack_from(">II", data, rec + 8)
            out[offset + at % max(1, length)] ^= 0x01
            return bytes(out)
    raise AssertionError(f"table {tag!r} not found")


# ---------------------------------------------------------------------------
# Parser tests
# ---------------------------------------------------------------------------


class SfntParserTests(unittest.TestCase):
    def test_parses_valid_truetype(self) -> None:
        data = build_sfnt(
            family="Legacy Family", style="Regular",
            typo_family="Typo Family", typo_style="Medium",
            mapping={0x41: 1, 0x42: 2, 0x20: 3, 0x0E01: 2},
        )
        parsed = cf.parse_sfnt(data)
        self.assertEqual(parsed["errors"], [])
        self.assertEqual(parsed["kind"], "truetype")
        self.assertEqual(parsed["sfnt_version"], "0x00010000")
        self.assertTrue(parsed["whole_font_checksum_ok"])
        self.assertEqual(parsed["num_glyphs"], 4)
        self.assertEqual(parsed["cmap_best"]["format"], 4)
        self.assertEqual(parsed["cmap_best"]["count"], 4)
        self.assertEqual(parsed["family_legacy"], "Legacy Family")
        self.assertEqual(parsed["style_legacy"], "Regular")
        self.assertEqual(parsed["meta"], {
            "family": "Typo Family", "style": "Medium",
            "glyph_count": 4, "kind": "truetype",
        })
        self.assertEqual(parsed["coverage"]["latin_basic"], 3)
        self.assertEqual(parsed["coverage"]["thai"], 1)

    def test_parses_valid_opentype_cff(self) -> None:
        data = build_sfnt(kind="opentype", family="Cff Family", style="Bold")
        parsed = cf.parse_sfnt(data)
        self.assertEqual(parsed["errors"], [])
        self.assertEqual(parsed["kind"], "opentype")
        self.assertEqual(parsed["meta"]["kind"], "opentype")
        self.assertEqual(parsed["meta"]["style"], "Bold")
        self.assertNotIn("glyf", parsed["table_tags"])
        self.assertEqual(parsed["cmap_best"]["format"], 12)

    def test_rejects_bad_magic_and_missing_tables(self) -> None:
        with self.assertRaises(cf.SfntError):
            cf.parse_sfnt(b"ttcf" + b"\x00" * 32)
        with self.assertRaises(cf.SfntError):
            cf.parse_sfnt(b"\x00\x01\x00\x00")
        parsed = cf.parse_sfnt(build_sfnt(drop_tables=("name", "OS/2")))
        self.assertTrue(any("required table 'name' missing" in e for e in parsed["errors"]))
        self.assertTrue(any("required table 'OS/2' missing" in e for e in parsed["errors"]))
        parsed = cf.parse_sfnt(build_sfnt(drop_tables=("glyf",)))
        self.assertTrue(any("'glyf' missing" in e for e in parsed["errors"]))
        parsed = cf.parse_sfnt(build_sfnt(kind="opentype", drop_tables=("CFF ",)))
        self.assertTrue(any("CFF" in e for e in parsed["errors"]))

    def test_detects_checksum_corruption(self) -> None:
        good = build_sfnt()
        bad = corrupt_table(good, "cmap")
        parsed = cf.parse_sfnt(bad)
        self.assertTrue(any("table 'cmap' checksum mismatch" in e for e in parsed["errors"]))
        self.assertTrue(any("whole-font checksum mismatch" in e for e in parsed["errors"]))
        self.assertFalse(parsed["whole_font_checksum_ok"])

    def test_typographic_name_preference_and_fallbacks(self) -> None:
        norm = cf.normalize_meta_from_names({"1": "Oswald Medium", "2": "Regular",
                                             "16": "Oswald", "17": "Medium"})
        self.assertEqual(norm["errors"], [])
        self.assertEqual(norm["meta"], {"family": "Oswald", "style": "Medium"})
        norm = cf.normalize_meta_from_names({"1": "Legacy Only", "2": "Italic"})
        self.assertEqual(norm["meta"], {"family": "Legacy Only", "style": "Italic"})
        norm = cf.normalize_meta_from_names({"16": "Only Typo", "17": "Bold"})
        self.assertEqual(norm["meta"], {"family": "Only Typo", "style": "Bold"})
        norm = cf.normalize_meta_from_names({"1": "F", "16": "X" * 65, "2": "R"})
        self.assertTrue(any("family exceeds 64" in e for e in norm["errors"]))
        norm = cf.normalize_meta_from_names({"1": "F", "2": "R", "17": "Y" * 33})
        self.assertTrue(any("style exceeds 32" in e for e in norm["errors"]))
        norm = cf.normalize_meta_from_names({})
        self.assertTrue(any("family" in e for e in norm["errors"]))
        self.assertTrue(any("style" in e for e in norm["errors"]))
        parsed = cf.parse_sfnt(build_sfnt(typo_family="X" * 65))
        self.assertTrue(any("family exceeds 64" in e for e in parsed["errors"]))

    def test_fontmeta_schema_validation(self) -> None:
        valid = {"family": "F", "style": "S", "glyph_count": 1, "kind": "truetype"}
        self.assertEqual(cf.validate_font_meta(valid), [])
        self.assertTrue(cf.validate_font_meta({**valid, "extra": 1}))
        self.assertTrue(cf.validate_font_meta({**valid, "family": ""}))
        self.assertTrue(cf.validate_font_meta({**valid, "family": "x" * 65}))
        self.assertTrue(cf.validate_font_meta({**valid, "style": "x" * 33}))
        self.assertTrue(cf.validate_font_meta({**valid, "glyph_count": -1}))
        self.assertTrue(cf.validate_font_meta({**valid, "glyph_count": 131073}))
        self.assertTrue(cf.validate_font_meta({**valid, "glyph_count": True}))
        self.assertTrue(cf.validate_font_meta({**valid, "kind": "woff"}))
        self.assertTrue(cf.validate_font_meta({**valid, "kind": "atlas"}) == [])
        limits = {**valid, "family": "x" * 64, "style": "y" * 32, "glyph_count": 131072}
        self.assertEqual(cf.validate_font_meta(limits), [])


class CmapTests(unittest.TestCase):
    def test_format4_and_format12_preference(self) -> None:
        f4 = build_cmap_format4({0x41: 1, 0x42: 2})
        f12 = build_cmap_format12({0x41: 1, 0x42: 2, 0x1F600: 3})
        table = build_cmap_table([(3, 1, f4), (3, 10, f12), (0, 5, build_cmap_format14())])
        parsed = cf.parse_cmap_table(table)
        self.assertEqual(parsed["errors"], [])
        self.assertEqual(parsed["best"]["format"], 12)
        self.assertEqual(parsed["best"]["count"], 3)
        self.assertIn(0x1F600, parsed["best"]["codepoints"])
        reverse = build_cmap_table([(3, 10, f12), (3, 1, f4)])
        parsed_rev = cf.parse_cmap_table(reverse)
        self.assertEqual(parsed_rev["best"]["platform"], 3)
        self.assertEqual(parsed_rev["best"]["encoding"], 10)

    def test_format4_mapping_arithmetic(self) -> None:
        sub = build_cmap_format4({0x41: 5, 0x42: 6, 0x20: 2})
        cps = cf._parse_cmap_format4(sub)
        self.assertEqual(cps, {0x20, 0x41, 0x42})
        with self.assertRaises(cf.SfntError):
            cf._parse_cmap_format4(build_cmap_format4({0x41: 1})[:10])

    def test_format0_format6_and_format12(self) -> None:
        fmt0 = bytearray(262)
        struct.pack_into(">HHH", fmt0, 0, 0, 262, 0)
        fmt0[6 + 0x41] = 1
        fmt0[6 + 0x42] = 2
        self.assertEqual(cf._parse_cmap_format0(bytes(fmt0)), {0x41, 0x42})
        self.assertEqual(cf._parse_cmap_format6(build_cmap_format6(0x30, [1, 0, 3])), {0x30, 0x32})
        cps = cf._parse_cmap_format12(build_cmap_format12({0x30: 1, 0x31: 2, 0x1F600: 9}))
        self.assertEqual(cps, {0x30, 0x31, 0x1F600})

    def test_format12_rejects_unsorted_and_overlapping_groups(self) -> None:
        def raw(groups: list[tuple[int, int, int]]) -> bytes:
            body = b"".join(struct.pack(">III", a, b, c) for a, b, c in groups)
            return struct.pack(">HHIII", 12, 0, 16 + len(body), 0, len(groups)) + body
        self.assertEqual(cf._parse_cmap_format12(raw([(0x41, 0x42, 1)])), {0x41, 0x42})
        with self.assertRaises(cf.SfntError):
            cf._parse_cmap_format12(raw([(0x42, 0x41, 1)]))
        with self.assertRaises(cf.SfntError):
            cf._parse_cmap_format12(raw([(0x50, 0x51, 1), (0x40, 0x41, 2)]))
        with self.assertRaises(cf.SfntError):
            cf._parse_cmap_format12(raw([(0x40, 0x50, 1), (0x50, 0x60, 2)]))
        # range 0x41..0x42 maps to gids 1..2; entries mapping to gid 0 are skipped
        self.assertEqual(cf._parse_cmap_format12(raw([(0x41, 0x42, 1), (0x50, 0x51, 0)])),
                         {0x41, 0x42, 0x51})

    def test_unsupported_cmap_format_fails(self) -> None:
        sub = struct.pack(">HHH", 2, 6, 0)
        table = build_cmap_table([(3, 1, sub)])
        with self.assertRaises(cf.SfntError):
            cf.parse_cmap_table(table)
        parsed = cf.parse_sfnt(build_sfnt(cmap_subtables=[(3, 1, sub)]))
        self.assertTrue(any("cmap table" in e for e in parsed["errors"]))

    def test_format14_validation(self) -> None:
        table = build_cmap_table([(3, 1, build_cmap_format4({0x41: 1})),
                                  (0, 5, build_cmap_format14())])
        parsed = cf.parse_cmap_table(table)
        self.assertEqual(parsed["errors"], [])
        self.assertEqual(parsed["subtables"][1]["format"], 14)
        self.assertEqual(parsed["best"]["count"], 1)
        bad = struct.pack(">HII", 14, 10, 2)
        with self.assertRaises(cf.SfntError):
            cf._parse_cmap_format14(bad)


class StackAndSummaryTests(unittest.TestCase):
    def test_build_linear_stack_for_cultures(self) -> None:
        role = {
            "default_typeface": [{"face": "a"}],
            "fallback_typeface": [{"face": "s"}, {"face": "j"}],
            "subtypefaces": [
                {"order": 0, "cultures": ["ja"], "face": "j"},
                {"order": 1, "cultures": ["zh-Hans"], "face": "h"},
                {"order": 2, "cultures": [], "face": "k"},
                {"order": 3, "cultures": [], "face": "sym"},
                {"order": 4, "cultures": [], "face": "emoji"},
            ],
        }
        residency = {"a": "resident", "j": "ondemand", "h": "ondemand",
                     "k": "preload", "sym": "preload", "emoji": "ondemand",
                     "s": "ondemand"}
        default = cf.build_linear_stack(role, "default", residency)
        self.assertEqual([e["face"] for e in default], ["a", "k", "sym", "emoji", "s", "j", "h"])
        self.assertEqual(default[0]["origin"], "default")
        self.assertEqual(default[1], {"face": "k", "origin": "subtype", "load": "preload"})
        self.assertEqual(default[4]["origin"], "fallback")
        self.assertEqual(default[6]["origin"], "subtype")
        ja = cf.build_linear_stack(role, "ja", residency)
        self.assertEqual([e["face"] for e in ja], ["a", "j", "k", "sym", "emoji", "s", "h"])
        self.assertEqual(ja[1]["origin"], "culture_subtype")
        hans = cf.build_linear_stack(role, "zh-Hans", residency)
        self.assertEqual([e["face"] for e in hans], ["a", "h", "k", "sym", "emoji", "s", "j"])

    def test_resolve_smoke_text(self) -> None:
        stack = [{"face": "a", "origin": "default", "load": "resident"},
                 {"face": "b", "origin": "subtype", "load": "ondemand"}]
        cmaps = {"a": {0x41}, "b": {0x42}}
        ok = cf.resolve_smoke_text("AB\n", stack, cmaps)
        self.assertEqual(ok, {"ok": True, "faces_used": ["a", "b"], "missing": []})
        bad = cf.resolve_smoke_text("AC", stack, cmaps)
        self.assertEqual(bad, {"ok": False, "faces_used": ["a"], "missing": ["U+0043"]})

    def test_excluded_summary_groups_reasons_and_duplicates(self) -> None:
        inventory = {"fonts": [
            {"stem": "Sel", "type": "ufont", "font_bytes": 10, "sha256": {"font_data": "s"},
             "container_path": "Game/Sel.ufont"},
            {"stem": "MiSans-Normal", "type": "ufont", "font_bytes": 100,
             "sha256": {"font_data": "n"}, "container_path": "Game/MiSans-Normal.ufont"},
            {"stem": "Jupiteroid-Bold", "type": "ufont", "font_bytes": 7,
             "sha256": {"font_data": "j"}, "container_path": "Game/Jupiteroid-Bold.ufont"},
            {"stem": "Roboto-Regular", "type": "ufont", "font_bytes": 40,
             "sha256": {"font_data": "r"}, "container_path": "Engine/Content/Roboto.ufont"},
            {"stem": "Roboto-Regular", "type": "ttf", "font_bytes": 40,
             "sha256": {"font_data": "r"}, "container_path": "Engine/Slate/Roboto.ttf"},
        ]}
        out = cf.build_excluded_summary(inventory, frozenset({"Sel"}))
        self.assertEqual(out["inventory_entries"], 5)
        self.assertEqual(out["inventory_unique_payloads"], 4)
        self.assertEqual(out["selected_unique_payloads"], 1)
        self.assertEqual(out["excluded_entries"], 4)
        self.assertEqual(out["excluded_unique_payloads"], 3)
        self.assertEqual(out["excluded_bytes"], 187)
        self.assertEqual(out["excluded_unique_bytes"], 147)
        self.assertEqual(out["by_reason"]["engine_font"]["entries"], 2)
        self.assertEqual(out["by_reason"]["engine_font"]["unique_payloads"], 1)
        self.assertEqual(out["by_reason"]["engine_font"]["bytes"], 80)
        self.assertEqual(out["by_reason"]["unreferenced_game_face"]["stems"], ["MiSans-Normal"])
        self.assertEqual(out["by_reason"]["uinavigation_plugin_face"]["stems"], ["Jupiteroid-Bold"])


class RenderingAndCliTests(unittest.TestCase):
    def test_render_json_deterministic_ascii(self) -> None:
        doc = {"schema": "x", "text": "caf\u00e9"}
        rendered = cf.render_json(doc)
        self.assertEqual(rendered, b'{\n  "schema": "x",\n  "text": "caf\\u00e9"\n}\n')
        self.assertEqual(rendered, cf.render_json(dict(doc)))

    def test_invalid_selection_paths_and_sources(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaises(cf.ConversionError):
                cf.convert(fonts_root=Path(tmp))
        with self.assertRaises(cf.ConversionError):
            cf._resolve_payload_path(Path("C:/x"), "../escape.ttf")
        with self.assertRaises(cf.ConversionError):
            cf._resolve_payload_path(Path("C:/x"), "/abs.ttf")

    @unittest.skipUnless(HAVE_REAL_CACHE, "e02 extracted font cache is not present")
    def test_real_cache_convert_matches_committed_outputs(self) -> None:
        result = cf.convert(fonts_root=REAL_FONT_ROOT)
        summary = result["summary"]
        self.assertEqual(summary["selected_faces"], 17)
        self.assertEqual(summary["fragment_entries"], 17)
        self.assertEqual(summary["full_face_raw_bytes"], 79_515_272)
        self.assertEqual(summary["by_residency"]["resident"],
                         {"faces": 2, "bytes": 594_168})
        self.assertEqual(summary["by_residency"]["preload"],
                         {"faces": 4, "bytes": 2_755_896})
        self.assertEqual(summary["by_residency"]["ondemand"],
                         {"faces": 11, "bytes": 76_165_208})
        self.assertEqual(summary["languages"], 15)
        self.assertEqual(summary["stack_cultures"], ["default", "en", "ja", "zh-Hans", "zh-Hant"])
        self.assertEqual(result["fragment_bytes"], REAL_FRAGMENT.read_bytes())
        self.assertEqual(result["runtime_bytes"], REAL_RUNTIME.read_bytes())
        runtime = result["runtime_doc"]
        self.assertEqual(runtime["subsetting"]["subsetting_applied"], False)
        self.assertTrue(runtime["validation"]["all_language_smoke_tests_pass"])
        self.assertEqual(runtime["faces"]["min_sans_semibold"]["kind"], "opentype")
        self.assertEqual(runtime["faces"]["min_sans_semibold"]["format"], "otf")
        for lang in runtime["languages"]:
            for role in ("main", "heading"):
                self.assertTrue(lang["smoke_coverage"][role]["ok"], f"{lang['id']}/{role}")

    @unittest.skipUnless(HAVE_REAL_CACHE, "e02 extracted font cache is not present")
    def test_cli_check_and_tamper_detection(self) -> None:
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            rc = cf.main(["--check", "--json"])
        self.assertEqual(rc, 0)
        payload = json.loads(buf.getvalue())
        self.assertTrue(payload["ok"])
        self.assertTrue(payload["check"])
        self.assertEqual(payload["summary"]["selected_faces"], 17)
        with tempfile.TemporaryDirectory() as tmp:
            frag = Path(tmp) / "frag.json"
            man = Path(tmp) / "man.json"
            out = io.StringIO()
            with contextlib.redirect_stdout(out):
                rc = cf.main(["--fragment", str(frag), "--runtime-manifest", str(man)])
            self.assertEqual(rc, 0, out.getvalue())
            out = io.StringIO()
            with contextlib.redirect_stdout(out):
                rc = cf.main(["--fragment", str(frag), "--runtime-manifest", str(man),
                              "--check", "--json"])
            self.assertEqual(rc, 0, out.getvalue())
            self.assertTrue(json.loads(out.getvalue())["ok"])
            man.write_bytes(man.read_bytes().replace(b"full_faces_v1", b"full_faces_v2"))
            err = io.StringIO()
            with contextlib.redirect_stderr(err):
                rc = cf.main(["--fragment", str(frag), "--runtime-manifest", str(man), "--check"])
            self.assertEqual(rc, 1)
            self.assertIn("differs from generated output", err.getvalue())


if __name__ == "__main__":
    unittest.main(verbosity=2)
