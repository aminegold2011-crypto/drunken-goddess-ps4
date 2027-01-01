#!/usr/bin/env python3
"""Convert e02 extracted sfnt fonts into a validated runtime font pack plan (task x03).

Pipeline
--------

1. Read ``analysis/fonts/font_inventory.json`` (e02) and ``analysis/text/localization_map.json``
   (b13) plus the converted sfnt payloads under ``--fonts-root`` (default
   ``C:\\dgps4-cache\\analysis\\fonts``; payloads stay in the cache and are never committed).
2. Select the evidenced game UI/localization faces (the Font_Main / Font_Heading composite
   members, the widget-referenced accent/prompt faces).  Engine-only and unreferenced faces
   are recorded in the excluded summary.
3. Verify each selected payload against the inventory (byte size + SHA-256) and parse it with
   a stdlib-only sfnt validator (table directory, per-table and whole-font checksums,
   head/maxp/hhea/name/cmap/OS/2/post checks, cmap formats 0/4/6/12, glyph count, name lengths).
   The normalized ``fontMeta`` fields are ``family``, ``style``, ``glyph_count``, ``kind``.
4. Emit two deterministic JSON files:

   * ``analysis/fonts/font_fragment.json`` - a ``dg.asset-fragment/1`` fragment for
     ``tools/assets/build_manifest.py``.  ``Oswald-Medium`` (Font_Main default) and
     ``NotoSerif-Black`` (Font_Heading default) are ``resident`` (core.dgpack, codec none).
     Small shared symbol/emoji/accent/prompt faces are ``preload``; language/script faces are
     ``ondemand``.  All non-resident faces land in the ``fonts`` dgpack, where the builder's
     ``auto`` codec resolves to zlib (every selected non-resident face saves >=10%).
   * ``data/ui/font_manifest.json`` - the runtime ``dg.font-manifest/1`` manifest for d05/ui:
     face records, exact decoded composite data (default/fallback typefaces and subtypefaces
     with cultures and character ranges), derived linear FontStack order per composite culture,
     per-language smoke coverage for all 15 shipped languages, widget wrapper roles and the
     full-face subsetting decision.

Usage::

    python tools/assets/convert_fonts.py
    python tools/assets/convert_fonts.py --check --json
    python tools/assets/convert_fonts.py --fonts-root D:\\cache\\fonts --fragment out\\fragment.json \\
        --runtime-manifest out\\font_manifest.json
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import struct
import sys
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_INVENTORY = REPO_ROOT / "analysis" / "fonts" / "font_inventory.json"
DEFAULT_LOCALIZATION = REPO_ROOT / "analysis" / "text" / "localization_map.json"
DEFAULT_FRAGMENT = REPO_ROOT / "analysis" / "fonts" / "font_fragment.json"
DEFAULT_RUNTIME = REPO_ROOT / "data" / "ui" / "font_manifest.json"
DEFAULT_FONTS_ROOT = Path(os.environ.get("DG_FONT_OUT", r"C:\dgps4-cache\analysis\fonts"))

FRAGMENT_SCHEMA = "dg.asset-fragment/1"
RUNTIME_SCHEMA = "dg.font-manifest/1"
PRODUCER = "x03-convert-fonts/1.0"
GENERATOR = "tools/assets/convert_fonts.py"
GENERATOR_VERSION = "1.0"

# Evidenced selection.  Order is ascending priority.  Every face is a converted .ufont from
# e02; rationale records the decoded evidence (localization_map.json fonts section / b13).
#   resident  -> core.dgpack (priority <= 10, codec none)
#   preload   -> fonts.dgpack, small shared UI faces loaded with the menu/loading prefetch
#   ondemand  -> fonts.dgpack, culture/script faces fetched when a language or glyph needs them
SELECTION: tuple[dict[str, Any], ...] = (
    {
        "id": "oswald_medium",
        "stem": "Oswald-Medium",
        "asset_path": "fonts/oswald_medium",
        "residency": "resident",
        "priority": 0,
        "rationale": "Font_Main default typeface and en culture subtypeface; primary UI text face",
    },
    {
        "id": "noto_serif_black",
        "stem": "NotoSerif-Black",
        "asset_path": "fonts/noto_serif_black",
        "residency": "resident",
        "priority": 1,
        "rationale": "Font_Heading default typeface and en culture subtypeface; primary heading face",
    },
    {
        "id": "promptfont",
        "stem": "promptfont",
        "asset_path": "fonts/promptfont",
        "residency": "preload",
        "priority": 20,
        "rationale": "promptfont_Font wrapper referenced by 11 widgets; controller/keyboard prompt glyphs",
    },
    {
        "id": "amarante_regular",
        "stem": "Amarante-Regular",
        "asset_path": "fonts/amarante_regular",
        "residency": "preload",
        "priority": 21,
        "rationale": "Amarante-Regular_Font wrapper referenced by 5 widgets; score/coin/menu accent",
    },
    {
        "id": "noto_sans_symbols",
        "stem": "NotoSansSymbols",
        "asset_path": "fonts/noto_sans_symbols",
        "residency": "preload",
        "priority": 22,
        "rationale": "Font_Main culture-less range fallback (symbols, number forms, arrows)",
    },
    {
        "id": "noto_emoji",
        "stem": "NotoEmoji",
        "asset_path": "fonts/noto_emoji",
        "residency": "preload",
        "priority": 23,
        "rationale": "Font_Main culture-less range fallback U+1F300..1FAFF (monochrome outline emoji)",
    },
    {
        "id": "shippori_antique_b1_regular",
        "stem": "ShipporiAntiqueB1-Regular",
        "asset_path": "fonts/shippori_antique_b1_regular",
        "residency": "ondemand",
        "priority": 30,
        "rationale": "Font_Main ja culture subtypeface, ja fallback and font warmup entry",
    },
    {
        "id": "mi_sans_demibold",
        "stem": "MiSans-Demibold",
        "asset_path": "fonts/mi_sans_demibold",
        "residency": "ondemand",
        "priority": 31,
        "rationale": "Font_Main zh-Hans culture subtypeface; MiSans-Demibold_Font wrapper (4 refs) and warmup",
    },
    {
        "id": "mi_sans_tc_demibold",
        "stem": "MiSansTC-Demibold",
        "asset_path": "fonts/mi_sans_tc_demibold",
        "residency": "ondemand",
        "priority": 32,
        "rationale": "Font_Main zh-Hant culture subtypeface",
    },
    {
        "id": "min_sans_semibold",
        "stem": "MinSans-SemiBold",
        "asset_path": "fonts/min_sans_semibold",
        "residency": "ondemand",
        "priority": 33,
        "rationale": "Font_Main culture-less Hangul range fallback (OpenType CFF1)",
    },
    {
        "id": "mi_sans_thai_demibold",
        "stem": "MiSansThai-Demibold",
        "asset_path": "fonts/mi_sans_thai_demibold",
        "residency": "ondemand",
        "priority": 34,
        "rationale": "Font_Main culture-less Thai range fallback",
    },
    {
        "id": "noto_serif_tibetan",
        "stem": "NotoSerifTibetan",
        "asset_path": "fonts/noto_serif_tibetan",
        "residency": "ondemand",
        "priority": 35,
        "rationale": "Font_Main culture-less Tibetan range fallback",
    },
    {
        "id": "noto_serif_sc_black",
        "stem": "NotoSerifSC-Black",
        "asset_path": "fonts/noto_serif_sc_black",
        "residency": "ondemand",
        "priority": 36,
        "rationale": "Font_Heading zh-Hans culture subtypeface; shared Font_Main/Font_Heading fallback",
    },
    {
        "id": "noto_serif_jp_black",
        "stem": "NotoSerifJP-Black",
        "asset_path": "fonts/noto_serif_jp_black",
        "residency": "ondemand",
        "priority": 37,
        "rationale": "Font_Heading ja culture subtypeface and fallback",
    },
    {
        "id": "noto_serif_tc_black",
        "stem": "NotoSerifTC-Black",
        "asset_path": "fonts/noto_serif_tc_black",
        "residency": "ondemand",
        "priority": 38,
        "rationale": "Font_Heading zh-Hant culture subtypeface",
    },
    {
        "id": "noto_serif_kr_black",
        "stem": "NotoSerifKR-Black",
        "asset_path": "fonts/noto_serif_kr_black",
        "residency": "ondemand",
        "priority": 39,
        "rationale": "Font_Heading culture-less Hangul range fallback",
    },
    {
        "id": "noto_serif_thai_black",
        "stem": "NotoSerifThai-Black",
        "asset_path": "fonts/noto_serif_thai_black",
        "residency": "ondemand",
        "priority": 40,
        "rationale": "Font_Heading culture-less Thai range fallback",
    },
)
SELECTED_STEMS = frozenset(spec["stem"] for spec in SELECTION)

# Widget wrapper roles (localization_map.json fonts.font_wrappers).  Font_Main and Font_Heading
# are composite roles decoded from composite_fonts; these three are useful single-face roles.
WRAPPER_ROLES: tuple[tuple[str, str, str], ...] = (
    ("accent", "Amarante-Regular_Font", "score/coin/menu accent numerals and labels"),
    ("prompt", "promptfont_Font", "controller/keyboard prompt glyphs"),
    ("emphasis", "MiSans-Demibold_Font", "menu/game-over emphasis text"),
)

# Unicode blocks summarised per face (inclusive ranges; counts are covered codepoints).
COVERAGE_BLOCKS: tuple[tuple[str, int, int], ...] = (
    ("latin_basic", 0x20, 0x7E),
    ("latin_1", 0xA0, 0xFF),
    ("latin_ext_a", 0x100, 0x17F),
    ("latin_ext_b", 0x180, 0x24F),
    ("greek", 0x370, 0x3FF),
    ("cyrillic", 0x400, 0x4FF),
    ("thai", 0x0E00, 0x0E7F),
    ("tibetan", 0x0F00, 0x0FFF),
    ("punctuation", 0x2000, 0x206F),
    ("number_forms", 0x2150, 0x218F),
    ("arrows", 0x2190, 0x21FF),
    ("math_operators", 0x2200, 0x22FF),
    ("misc_symbols", 0x2600, 0x26FF),
    ("dingbats", 0x2700, 0x27BF),
    ("hiragana", 0x3040, 0x309F),
    ("katakana", 0x30A0, 0x30FF),
    ("cjk_ext_a", 0x3400, 0x4DBF),
    ("cjk_unified", 0x4E00, 0x9FFF),
    ("hangul_syllables", 0xAC00, 0xD7A3),
    ("fullwidth_forms", 0xFF00, 0xFFEF),
    ("emoji", 0x1F300, 0x1FAFF),
)

# Per-language smoke strings keyed by canonical UI culture (b13 SupportedLanguages order/codes).
# These exercise the scripts and diacritics of all 15 shipped languages; they are smoke checks,
# not a substitute for x04/r05 full-corpus glyph coverage over the compiled strings.
LANGUAGE_SMOKE_TEXT: dict[str, str] = {
    "en": "English Aa0\u2026\u2019\u201c\u201d\u2014!?\u2160\u2161\u2162\u2163\u2164",
    "ja": "\u65e5\u672c\u8a9e \u3042\u3044\u3046\u3048\u304a \u30ab\u30bf\u30ab\u30ca \u6f22\u5b57",
    "zh-Hans": "\u7b80\u4f53\u4e2d\u6587 \u6c49\u5b57\u6d4b\u8bd5",
    "zh-Hant": "\u7e41\u9ad4\u4e2d\u6587 \u6f22\u5b57\u6e2c\u8a66",
    "ko": "\ud55c\uad6d\uc5b4 \ud55c\uae00 \ud14c\uc2a4\ud2b8",
    "ru": "\u0420\u0443\u0441\u0441\u043a\u0438\u0439 \u0401\u0451\u0416\u0436\u0429\u0449\u042a\u044a\u042b\u044b\u042c\u044c\u042d\u044d\u042e\u044e\u042f\u044f",
    "fr": "Fran\u00e7ais \u00e9\u00e8\u00ea\u00eb\u00e0\u00e2\u00e7\u00f9\u00fb\u00f4\u00ee\u00ef\u0153",
    "de": "Deutsch \u00e4\u00f6\u00fc\u00df\u00c4\u00d6\u00dc",
    "es-ES": "Espa\u00f1ol (Espa\u00f1a) \u00e1\u00e9\u00ed\u00f3\u00fa\u00f1\u00fc\u00bf\u00a1",
    "es-419": "Espa\u00f1ol (Latinoam\u00e9rica) \u00e1\u00e9\u00ed\u00f3\u00fa\u00f1\u00fc\u00bf\u00a1",
    "it": "Italiano \u00e0\u00e8\u00e9\u00ec\u00f2\u00f9",
    "pt-BR": "Portugu\u00eas (Brasil) \u00e3\u00f5\u00e7\u00e1\u00e9\u00ed\u00f3\u00fa\u00e2\u00ea\u00f4",
    "pl": "Polski Za\u017c\u00f3\u0142\u0107 g\u0119\u015bl\u0105 ja\u017a\u0144",
    "tr": "T\u00fcrk\u00e7e \u00c7\u011e\u0130\u0131\u00d6\u015e\u00dc\u00e7\u011f\u0131\u00f6\u015f\u00fc",
    "th": "\u0e44\u0e17\u0e22 \u0e01\u0e02\u0e04\u0e06\u0e07\u0e08\u0e09\u0e0a\u0e0b\u0e0c\u0e0d\u0e0e\u0e0f\u0e10\u0e11\u0e12\u0e13\u0e14\u0e15\u0e16\u0e17\u0e18\u0e19\u0e1a\u0e1b\u0e1c\u0e1d\u0e1e\u0e1f\u0e20\u0e21\u0e22\u0e23\u0e25\u0e27\u0e28\u0e29\u0e2a\u0e2b\u0e2c\u0e2d\u0e2e",
}

PATH_RE = re.compile(r"^[a-z0-9][a-z0-9._-]*(/[a-z0-9][a-z0-9._-]*)*$")
SFNT_MAGIC_TRUETYPE = b"\x00\x01\x00\x00"
SFNT_MAGIC_TRUE = b"true"
SFNT_MAGIC_OTTO = b"OTTO"
SFNT_MAGIC_TTC = b"ttcf"
HEAD_MAGIC = 0x5F0F3CF5
WHOLE_FONT_CHECKSUM = 0xB1B0AFBA


class ConversionError(RuntimeError):
    """Raised when inputs or selected payloads fail validation."""


class SfntError(ValueError):
    """Raised for malformed sfnt structures that cannot be parsed at all."""


# ---------------------------------------------------------------------------
# Small binary / hashing helpers
# ---------------------------------------------------------------------------


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def _u16(data: bytes, off: int) -> int:
    if off < 0 or off + 2 > len(data):
        raise SfntError(f"read u16 at {off} out of bounds ({len(data)} bytes)")
    return struct.unpack_from(">H", data, off)[0]


def _u32(data: bytes, off: int) -> int:
    if off < 0 or off + 4 > len(data):
        raise SfntError(f"read u32 at {off} out of bounds ({len(data)} bytes)")
    return struct.unpack_from(">I", data, off)[0]


def _table_checksum(data: bytes, *, zero_head_adjust: bool = False) -> int:
    raw = data
    if zero_head_adjust and len(data) >= 12:
        raw = data[:8] + b"\x00\x00\x00\x00" + data[12:]
    pad = (-len(raw)) % 4
    if pad:
        raw = raw + b"\x00" * pad
    total = 0
    for (value,) in struct.iter_unpack(">I", raw):
        total = (total + value) & 0xFFFFFFFF
    return total


def clean_name(value: str) -> str:
    """Keep printable text, collapse NUL/control runs, trim surrounding whitespace."""
    chars = []
    for ch in value:
        code = ord(ch)
        if code < 0x20 or code == 0x7F:
            chars.append(" ")
        else:
            chars.append(ch)
    return " ".join("".join(chars).split())


# ---------------------------------------------------------------------------
# cmap parsing (formats 0, 4, 6, 12)
# ---------------------------------------------------------------------------


def _parse_cmap_format0(sub: bytes) -> set[int]:
    if len(sub) < 262:
        raise SfntError("cmap format 0 table too short")
    cps: set[int] = set()
    for cp in range(256):
        if sub[6 + cp] != 0:
            cps.add(cp)
    return cps


def _parse_cmap_format4(sub: bytes) -> set[int]:
    if len(sub) < 14:
        raise SfntError("cmap format 4 table too short")
    length = _u16(sub, 2)
    if length < 14 or length > len(sub):
        raise SfntError(f"cmap format 4 length {length} invalid for {len(sub)} bytes")
    seg_x2 = _u16(sub, 6)
    if seg_x2 == 0 or seg_x2 % 2:
        raise SfntError("cmap format 4 segCountX2 invalid")
    seg_count = seg_x2 // 2
    end_codes = 14
    reserved = end_codes + 2 * seg_count
    start_codes = reserved + 2
    deltas = start_codes + 2 * seg_count
    ranges = deltas + 2 * seg_count
    if ranges + 2 * seg_count > length:
        raise SfntError("cmap format 4 segment arrays exceed table length")
    cps: set[int] = set()
    spans = 0
    for i in range(seg_count):
        end_c = _u16(sub, end_codes + 2 * i)
        start_c = _u16(sub, start_codes + 2 * i)
        delta = _u16(sub, deltas + 2 * i)
        range_off = _u16(sub, ranges + 2 * i)
        if start_c > end_c:
            raise SfntError(f"cmap format 4 segment {i} start > end")
        if start_c == 0xFFFF and end_c == 0xFFFF:
            continue
        if end_c == 0xFFFF:
            end_c = 0xFFFE
        span = end_c - start_c + 1
        spans += span
        if spans > 0x110000:
            raise SfntError("cmap format 4 maps more than all Unicode codepoints")
        for cp in range(start_c, end_c + 1):
            if range_off == 0:
                gid = (cp + delta) & 0xFFFF
            else:
                pos = ranges + 2 * i + range_off + 2 * (cp - start_c)
                if pos + 2 > length:
                    raise SfntError("cmap format 4 glyphIdArray index out of bounds")
                raw_gid = _u16(sub, pos)
                gid = 0 if raw_gid == 0 else (raw_gid + delta) & 0xFFFF
            if gid != 0:
                cps.add(cp)
    return cps


def _parse_cmap_format6(sub: bytes) -> set[int]:
    if len(sub) < 10:
        raise SfntError("cmap format 6 table too short")
    length = _u16(sub, 2)
    first = _u16(sub, 6)
    count = _u16(sub, 8)
    if length > len(sub) or 10 + 2 * count > length:
        raise SfntError("cmap format 6 length invalid")
    cps: set[int] = set()
    for i in range(count):
        if _u16(sub, 10 + 2 * i) != 0:
            cps.add(first + i)
    return cps


def _parse_cmap_format12(sub: bytes) -> set[int]:
    if len(sub) < 16:
        raise SfntError("cmap format 12 table too short")
    length = _u32(sub, 4)
    num_groups = _u32(sub, 12)
    if length < 16 or length > len(sub):
        raise SfntError(f"cmap format 12 length {length} invalid for {len(sub)} bytes")
    if num_groups > 0x110000 or 16 + 12 * num_groups > length:
        raise SfntError("cmap format 12 groups exceed table length")
    cps: set[int] = set()
    prev_end = -1
    total = 0
    for i in range(num_groups):
        off = 16 + 12 * i
        start = _u32(sub, off)
        end = _u32(sub, off + 4)
        start_gid = _u32(sub, off + 8)
        if start > end or end > 0x10FFFF:
            raise SfntError(f"cmap format 12 group {i} range invalid")
        if start <= prev_end:
            raise SfntError("cmap format 12 groups overlap or are unsorted")
        prev_end = end
        total += end - start + 1
        if total > 0x110000:
            raise SfntError("cmap format 12 maps more than all Unicode codepoints")
        for cp in range(start, end + 1):
            gid = (start_gid + (cp - start)) & 0xFFFFFFFF
            if gid != 0:
                cps.add(cp)
    return cps


def _parse_cmap_format14(sub: bytes) -> set[int]:
    """Validate a format 14 variation-selector subtable; it does not map base codepoints."""
    if len(sub) < 10:
        raise SfntError("cmap format 14 table too short")
    length = _u32(sub, 2)
    num_records = _u32(sub, 6)
    if length < 10 or length > len(sub):
        raise SfntError(f"cmap format 14 length {length} invalid for {len(sub)} bytes")
    if 10 + 11 * num_records > length:
        raise SfntError("cmap format 14 selector records exceed table length")
    for i in range(num_records):
        off = 10 + 11 * i
        default_off = _u32(sub, off + 3)
        non_default_off = _u32(sub, off + 7)
        if default_off:
            if default_off + 4 > length:
                raise SfntError("cmap format 14 default UVS offset out of bounds")
            ranges = _u32(sub, default_off)
            if default_off + 4 + 4 * ranges > length:
                raise SfntError("cmap format 14 default UVS ranges exceed table length")
        if non_default_off:
            if non_default_off + 4 > length:
                raise SfntError("cmap format 14 non-default UVS offset out of bounds")
            mappings = _u32(sub, non_default_off)
            if non_default_off + 4 + 5 * mappings > length:
                raise SfntError("cmap format 14 non-default UVS mappings exceed table length")
    return set()


def _parse_cmap_subtable(sub: bytes) -> tuple[int, set[int]]:
    if len(sub) < 2:
        raise SfntError("cmap subtable too short")
    fmt = _u16(sub, 0)
    if fmt == 0:
        return fmt, _parse_cmap_format0(sub)
    if fmt == 4:
        return fmt, _parse_cmap_format4(sub)
    if fmt == 6:
        return fmt, _parse_cmap_format6(sub)
    if fmt == 12:
        return fmt, _parse_cmap_format12(sub)
    if fmt == 14:
        return fmt, _parse_cmap_format14(sub)
    raise SfntError(f"unsupported cmap subtable format {fmt}")


# Best-cmap preference (platformID, encodingID); matches the usual Unicode selection order.
CMAP_PREFERENCE: tuple[tuple[int, int], ...] = (
    (3, 10),
    (0, 6),
    (0, 4),
    (3, 1),
    (0, 3),
    (0, 2),
    (0, 1),
    (0, 0),
)


def parse_cmap_table(raw: bytes) -> dict[str, Any]:
    """Parse a cmap table; returns the best Unicode subtable and a summary of all subtables."""
    errors: list[str] = []
    if len(raw) < 4:
        raise SfntError("cmap table shorter than header")
    version = _u16(raw, 0)
    num_tables = _u16(raw, 2)
    if version != 0:
        raise SfntError(f"unsupported cmap table version {version}")
    if 4 + 8 * num_tables > len(raw):
        raise SfntError("cmap encoding records exceed table length")
    parsed: list[dict[str, Any]] = []
    cache: dict[int, tuple[int | None, set[int] | None, str | None]] = {}
    for i in range(num_tables):
        platform_id = _u16(raw, 4 + 8 * i)
        encoding_id = _u16(raw, 6 + 8 * i)
        offset = _u32(raw, 8 + 8 * i)
        if offset >= len(raw):
            msg = f"cmap subtable offset {offset} out of bounds"
            parsed.append({"platform": platform_id, "encoding": encoding_id, "offset": offset,
                           "format": None, "count": 0, "error": msg})
            errors.append(msg)
            continue
        if offset not in cache:
            try:
                fmt, cps = _parse_cmap_subtable(raw[offset:])
                cache[offset] = (fmt, cps, None)
            except SfntError as exc:
                cache[offset] = (None, None, str(exc))
        fmt, cps, err = cache[offset]
        entry = {
            "platform": platform_id,
            "encoding": encoding_id,
            "offset": offset,
            "format": fmt,
            "count": len(cps) if cps is not None else 0,
            "error": err,
        }
        parsed.append(entry)
        if err:
            errors.append(f"cmap ({platform_id},{encoding_id}) format {fmt}: {err}")
    best: dict[str, Any] | None = None
    for want_p, want_e in CMAP_PREFERENCE:
        for entry in parsed:
            if entry["platform"] == want_p and entry["encoding"] == want_e and entry["error"] is None:
                cached = cache[entry["offset"]]
                if cached[1]:
                    best = {
                        "platform": want_p,
                        "encoding": want_e,
                        "format": entry["format"],
                        "offset": entry["offset"],
                        "codepoints": cached[1],
                        "count": len(cached[1]),
                    }
                    break
        if best is not None:
            break
    if best is None:
        raise SfntError("cmap has no usable Unicode subtable in preference order")
    return {"subtables": parsed, "best": best, "errors": errors}


# ---------------------------------------------------------------------------
# name table parsing
# ---------------------------------------------------------------------------


def _decode_name_bytes(platform_id: int, raw: bytes) -> str | None:
    try:
        if platform_id in (0, 3):
            return raw.decode("utf-16-be")
        if platform_id == 1:
            return raw.decode("mac_roman")
    except UnicodeDecodeError:
        return None
    return None


def parse_name_table(raw: bytes) -> dict[str, Any]:
    """Parse name records and select the preferred English string per name ID."""
    errors: list[str] = []
    if len(raw) < 6:
        raise SfntError("name table shorter than header")
    fmt = _u16(raw, 0)
    count = _u16(raw, 2)
    string_offset = _u16(raw, 4)
    if fmt not in (0, 1):
        raise SfntError(f"unsupported name table format {fmt}")
    records_end = 6 + 12 * count
    if records_end > len(raw):
        raise SfntError("name records exceed table length")
    if string_offset > len(raw) or string_offset < records_end:
        raise SfntError("name stringOffset invalid")
    best: dict[int, tuple[tuple[int, int, int], str]] = {}
    raw_names: list[dict[str, Any]] = []
    wanted = {1, 2, 4, 5, 6, 16, 17}
    for i in range(count):
        off = 6 + 12 * i
        platform_id = _u16(raw, off)
        encoding_id = _u16(raw, off + 2)
        language_id = _u16(raw, off + 4)
        name_id = _u16(raw, off + 6)
        length = _u16(raw, off + 8)
        offset = _u16(raw, off + 10)
        start = string_offset + offset
        if start + length > len(raw):
            errors.append(f"name record {i} (id {name_id}) string out of bounds")
            continue
        if name_id not in wanted:
            continue
        text = _decode_name_bytes(platform_id, raw[start:start + length])
        if text is None:
            errors.append(f"name record {i} (id {name_id}) undecodable")
            continue
        cleaned = clean_name(text)
        if not cleaned:
            continue
        if platform_id == 3 and language_id == 0x0409:
            rank = (0, encoding_id, platform_id)
        elif platform_id == 3:
            rank = (2, language_id, encoding_id)
        elif platform_id == 0:
            rank = (3, encoding_id, language_id)
        elif platform_id == 1 and language_id == 0:
            rank = (4, encoding_id, 0)
        else:
            rank = (5, platform_id, language_id)
        if name_id not in best or rank < best[name_id][0]:
            best[name_id] = (rank, cleaned)
        raw_names.append({
            "name_id": name_id,
            "platform": platform_id,
            "encoding": encoding_id,
            "language": language_id,
            "value": cleaned,
        })
    names = {str(nid): entry[1] for nid, entry in sorted(best.items())}
    return {"format": fmt, "names": names, "records": raw_names, "errors": errors}


def normalize_meta_from_names(names: dict[str, str]) -> dict[str, Any]:
    """Normalize fontMeta from extracted name strings and validate schema limits."""
    errors: list[str] = []
    family_legacy = names.get("1", "")
    subfamily_legacy = names.get("2", "")
    family = names.get("16") or family_legacy
    style = names.get("17") or subfamily_legacy
    if not family:
        errors.append("name ID 1/16 missing: cannot determine family")
    if not style:
        errors.append("name ID 2/17 missing: cannot determine style")
    if len(family) > 64:
        errors.append(f"family exceeds 64 chars ({len(family)}): {family!r}")
    if len(style) > 32:
        errors.append(f"style exceeds 32 chars ({len(style)}): {style!r}")
    meta: dict[str, Any] = {}
    if not errors:
        meta = {"family": family, "style": style}
    return {"meta": meta, "family_legacy": family_legacy, "style_legacy": subfamily_legacy,
            "family_raw": family, "style_raw": style, "errors": errors}


# ---------------------------------------------------------------------------
# sfnt parsing and validation
# ---------------------------------------------------------------------------


def compute_coverage(codepoints: set[int]) -> dict[str, int]:
    coverage: dict[str, int] = {}
    for name, lower, upper in COVERAGE_BLOCKS:
        covered = sum(1 for cp in codepoints if lower <= cp <= upper)
        if covered:
            coverage[name] = covered
    return coverage


def validate_font_meta(meta: Any) -> list[str]:
    """Validate against docs/ps4/asset_manifest.schema.json $defs.fontMeta."""
    errors: list[str] = []
    if not isinstance(meta, dict):
        return ["meta must be an object"]
    required = {"family", "style", "glyph_count", "kind"}
    if set(meta) != required:
        errors.append(f"meta keys must be exactly {sorted(required)}, got {sorted(meta)}")
        return errors
    family, style = meta["family"], meta["style"]
    count, kind = meta["glyph_count"], meta["kind"]
    if not isinstance(family, str) or not (1 <= len(family) <= 64):
        errors.append("meta.family must be a string of 1..64 chars")
    if not isinstance(style, str) or not (1 <= len(style) <= 32):
        errors.append("meta.style must be a string of 1..32 chars")
    if isinstance(count, bool) or not isinstance(count, int) or not (0 <= count <= 131072):
        errors.append("meta.glyph_count must be an integer 0..131072")
    if kind not in ("truetype", "opentype", "atlas"):
        errors.append("meta.kind must be truetype|opentype|atlas")
    return errors


def parse_sfnt(data: bytes) -> dict[str, Any]:
    """Strict stdlib sfnt parser / validator for single-face TTF/OTF payloads."""
    errors: list[str] = []
    if len(data) < 12:
        raise SfntError("payload shorter than 12-byte sfnt header")
    magic = data[:4]
    if magic == SFNT_MAGIC_TRUETYPE:
        kind = "truetype"
        sfnt_version = "0x00010000"
    elif magic == SFNT_MAGIC_TRUE:
        kind = "truetype"
        sfnt_version = "true"
    elif magic == SFNT_MAGIC_OTTO:
        kind = "opentype"
        sfnt_version = "OTTO"
    elif magic == SFNT_MAGIC_TTC:
        raise SfntError("TrueType collections (ttcf) are not single faces")
    else:
        raise SfntError(f"unrecognized sfnt magic {magic!r}")
    num_tables = _u16(data, 4)
    if num_tables == 0:
        raise SfntError("sfnt table count is zero")
    if 12 + 16 * num_tables > len(data):
        raise SfntError("sfnt table directory extends past end of file")
    tables: dict[str, dict[str, Any]] = {}
    for i in range(num_tables):
        rec = 12 + 16 * i
        tag_bytes = data[rec:rec + 4]
        if len(tag_bytes) != 4 or any(b < 0x20 or b > 0x7E for b in tag_bytes):
            raise SfntError(f"invalid table tag bytes {tag_bytes!r} at record {i}")
        tag = tag_bytes.decode("ascii")
        checksum = _u32(data, rec + 4)
        offset = _u32(data, rec + 8)
        length = _u32(data, rec + 12)
        if tag in tables:
            errors.append(f"duplicate table record {tag!r}")
            continue
        if offset > len(data) or length > len(data) - offset:
            errors.append(f"table {tag!r} range [{offset}, {offset + length}) outside {len(data)}-byte file")
            tables[tag] = {"offset": offset, "length": length, "checksum": checksum, "checksum_ok": False}
            continue
        raw = data[offset:offset + length]
        calc = _table_checksum(raw, zero_head_adjust=(tag == "head"))
        checksum_ok = calc == checksum
        if not checksum_ok:
            errors.append(f"table {tag!r} checksum mismatch: stored 0x{checksum:08x}, computed 0x{calc:08x}")
        tables[tag] = {"offset": offset, "length": length, "checksum": checksum,
                       "checksum_ok": checksum_ok, "offset_ok": True}
    whole = _table_checksum(data)
    whole_ok = whole == WHOLE_FONT_CHECKSUM
    if not whole_ok:
        errors.append(f"whole-font checksum mismatch: got 0x{whole:08x}, expected 0x{WHOLE_FONT_CHECKSUM:08x}")

    def table_bytes(tag: str) -> bytes | None:
        info = tables.get(tag)
        if not info or not info.get("offset_ok", True):
            return None
        return data[info["offset"]:info["offset"] + info["length"]]

    for tag in ("head", "hhea", "maxp", "hmtx", "cmap", "name", "post", "OS/2"):
        if tag not in tables:
            errors.append(f"required table {tag!r} missing")
    if kind == "truetype":
        for tag in ("glyf", "loca"):
            if tag not in tables:
                errors.append(f"TrueType outline table {tag!r} missing")
    else:
        if "CFF " not in tables and "CFF2" not in tables:
            errors.append("OpenType CFF font lacks 'CFF ' / 'CFF2' table")

    units_per_em = None
    index_to_loc_format = None
    head_raw = table_bytes("head")
    if head_raw is not None:
        if len(head_raw) < 54:
            errors.append("head table shorter than 54 bytes")
        else:
            magic_number = _u32(head_raw, 12)
            units_per_em = _u16(head_raw, 18)
            index_to_loc_format = _u16(head_raw, 50)
            if magic_number != HEAD_MAGIC:
                errors.append(f"head magicNumber 0x{magic_number:08x} != 0x{HEAD_MAGIC:08x}")
            if not (16 <= units_per_em <= 16384):
                errors.append(f"head unitsPerEm {units_per_em} outside 16..16384")
            if index_to_loc_format not in (0, 1):
                errors.append(f"head indexToLocFormat {index_to_loc_format} not 0|1")

    num_glyphs = None
    maxp_raw = table_bytes("maxp")
    if maxp_raw is not None:
        if len(maxp_raw) < 6:
            errors.append("maxp table shorter than 6 bytes")
        else:
            maxp_version = _u32(maxp_raw, 0) if len(maxp_raw) >= 4 else None
            num_glyphs = _u16(maxp_raw, 4)
            if num_glyphs == 0 or num_glyphs > 131072:
                errors.append(f"maxp numGlyphs {num_glyphs} outside 1..131072")
            if kind == "truetype" and maxp_version != 0x00010000:
                errors.append(f"TrueType maxp version 0x{maxp_version:08x} != 0x00010000")
            if kind == "opentype" and maxp_version not in (0x00005000, 0x00010000):
                errors.append(f"OpenType maxp version 0x{maxp_version:08x} unrecognized")

    num_hmetrics = None
    hhea_raw = table_bytes("hhea")
    if hhea_raw is not None:
        if len(hhea_raw) < 36:
            errors.append("hhea table shorter than 36 bytes")
        else:
            num_hmetrics = _u16(hhea_raw, 34)
            if num_hmetrics == 0:
                errors.append("hhea numberOfHMetrics is zero")
            elif num_glyphs is not None and num_hmetrics > num_glyphs:
                errors.append(f"hhea numberOfHMetrics {num_hmetrics} exceeds numGlyphs {num_glyphs}")

    loca_raw = table_bytes("loca")
    if kind == "truetype" and loca_raw is not None and num_glyphs is not None and index_to_loc_format in (0, 1):
        entry_size = 2 if index_to_loc_format == 0 else 4
        need = (num_glyphs + 1) * entry_size
        if len(loca_raw) < need:
            errors.append(f"loca table length {len(loca_raw)} < required {need}")

    hmtx_raw = table_bytes("hmtx")
    if hmtx_raw is not None and num_glyphs is not None and num_hmetrics is not None:
        need = 4 * num_hmetrics + 2 * max(0, num_glyphs - num_hmetrics)
        if len(hmtx_raw) < need:
            errors.append(f"hmtx table length {len(hmtx_raw)} < required {need}")

    names: dict[str, str] = {}
    legacy_family = ""
    legacy_style = ""
    name_meta: dict[str, Any] = {}
    name_raw = table_bytes("name")
    if name_raw is not None:
        try:
            parsed_names = parse_name_table(name_raw)
            names = parsed_names["names"]
            errors.extend(parsed_names["errors"])
            norm = normalize_meta_from_names(names)
            legacy_family = norm["family_legacy"]
            legacy_style = norm["style_legacy"]
            errors.extend(norm["errors"])
            if norm["family_raw"]:
                name_meta["family"] = norm["family_raw"]
            if norm["style_raw"]:
                name_meta["style"] = norm["style_raw"]
        except SfntError as exc:
            errors.append(f"name table: {exc}")

    cmap_codepoints: set[int] = set()
    cmap_best: dict[str, Any] = {}
    cmap_subtables: list[dict[str, Any]] = []
    cmap_raw = table_bytes("cmap")
    if cmap_raw is not None:
        try:
            parsed_cmap = parse_cmap_table(cmap_raw)
            cmap_codepoints = parsed_cmap["best"]["codepoints"]
            cmap_best = {
                "platform": parsed_cmap["best"]["platform"],
                "encoding": parsed_cmap["best"]["encoding"],
                "format": parsed_cmap["best"]["format"],
                "count": parsed_cmap["best"]["count"],
            }
            cmap_subtables = [
                {k: s[k] for k in ("platform", "encoding", "format", "count", "error")}
                for s in parsed_cmap["subtables"]
            ]
            errors.extend(parsed_cmap["errors"])
            if not cmap_codepoints:
                errors.append("cmap best Unicode subtable maps zero codepoints")
        except SfntError as exc:
            errors.append(f"cmap table: {exc}")

    meta: dict[str, Any] = {}
    if name_meta and num_glyphs is not None:
        meta = {
            "family": name_meta.get("family", ""),
            "style": name_meta.get("style", ""),
            "glyph_count": num_glyphs,
            "kind": kind,
        }
        errors.extend(validate_font_meta(meta))

    return {
        "sfnt_version": sfnt_version,
        "kind": kind,
        "table_tags": sorted(tables),
        "tables": {tag: {k: v for k, v in info.items() if k != "offset_ok"} for tag, info in sorted(tables.items())},
        "whole_font_checksum_ok": whole_ok,
        "units_per_em": units_per_em,
        "num_glyphs": num_glyphs,
        "num_hmetrics": num_hmetrics,
        "names": names,
        "family_legacy": legacy_family,
        "style_legacy": legacy_style,
        "name_meta": name_meta,
        "meta": meta,
        "cmap_best": cmap_best,
        "cmap_subtables": cmap_subtables,
        "cmap_codepoints": cmap_codepoints,
        "coverage": compute_coverage(cmap_codepoints),
        "errors": errors,
    }


# ---------------------------------------------------------------------------
# Runtime role / stack derivation
# ---------------------------------------------------------------------------


def build_excluded_summary(inventory: dict[str, Any], selected_stems: frozenset[str]) -> dict[str, Any]:
    """Summarize inventory entries not selected, grouped by evidence-based reason."""
    reasons: dict[str, dict[str, Any]] = {}
    total_entries = 0
    excluded_entries = 0
    all_unique: set[str] = set()
    selected_unique: set[str] = set()
    for font in inventory.get("fonts", []):
        total_entries += 1
        stem = font.get("stem", "")
        digest = (font.get("sha256") or {}).get("font_data", "")
        size = int(font.get("font_bytes", 0))
        if digest:
            all_unique.add(digest)
        if stem in selected_stems:
            if digest:
                selected_unique.add(digest)
            continue
        excluded_entries += 1
        path = str(font.get("container_path") or font.get("id") or "")
        if stem == "MiSans-Normal":
            reason = "unreferenced_game_face"
        elif stem.startswith("Jupiteroid-"):
            reason = "uinavigation_plugin_face"
        elif path.startswith("Engine/"):
            reason = "engine_font"
        else:
            reason = "other_unselected_face"
        bucket = reasons.setdefault(reason, {"entries": 0, "bytes": 0, "unique": {},
                                             "stems": set()})
        bucket["entries"] += 1
        bucket["bytes"] += size
        bucket["stems"].add(stem)
        if digest:
            bucket["unique"].setdefault(digest, {"bytes": size, "stems": set()})["stems"].add(stem)
    by_reason: dict[str, Any] = {}
    excluded_unique = set()
    for reason in sorted(reasons):
        bucket = reasons[reason]
        unique_hashes = set(bucket["unique"])
        excluded_unique.update(unique_hashes)
        by_reason[reason] = {
            "entries": bucket["entries"],
            "unique_payloads": len(unique_hashes),
            "bytes": bucket["bytes"],
            "unique_bytes": sum(v["bytes"] for v in bucket["unique"].values()),
            "stems": sorted(bucket["stems"]),
        }
    return {
        "inventory_entries": total_entries,
        "inventory_unique_payloads": len(all_unique),
        "selected_unique_payloads": len(selected_unique),
        "excluded_entries": excluded_entries,
        "excluded_unique_payloads": len(excluded_unique),
        "excluded_bytes": sum(v["bytes"] for v in by_reason.values()),
        "excluded_unique_bytes": sum(v["unique_bytes"] for v in by_reason.values()),
        "by_reason": by_reason,
    }


def _face_id_resolver(selected_stems: frozenset[str]):
    stem_to_id = {spec["stem"]: spec["id"] for spec in SELECTION if spec["stem"] in selected_stems}

    def resolve(stem: str) -> str:
        if stem not in stem_to_id:
            raise ConversionError(f"localization composite references unselected font face {stem!r}")
        return stem_to_id[stem]

    return stem_to_id, resolve


def build_composite_role(comp: dict[str, Any], resolve) -> dict[str, Any]:
    default_entries = comp.get("default_typeface") or []
    fallback_entries = comp.get("fallback_typeface") or []
    sub_entries = comp.get("subtypefaces") or []
    if not default_entries:
        raise ConversionError(f"{comp.get('name')}: default_typeface is empty")
    default_typeface = [
        {
            "name": str(t["typeface_font_name"]),
            "face": resolve(str(t["font_face"])),
            "sub_face_index": int(t.get("sub_face_index", 0)),
        }
        for t in default_entries
    ]
    fallback_typeface = [
        {
            "name": str(t["typeface_font_name"]),
            "face": resolve(str(t["font_face"])),
            "sub_face_index": int(t.get("sub_face_index", 0)),
        }
        for t in fallback_entries
    ]
    subtypefaces = []
    for st in sub_entries:
        ranges: list[list[int]] = []
        for r in st.get("character_ranges", []):
            lower, upper = int(r["lower"]), int(r["upper"])
            if lower < 0 or upper > 0x10FFFF or lower > upper:
                raise ConversionError(f"{comp.get('name')}: invalid character range {lower}..{upper}")
            ranges.append([lower, upper])
        subtypefaces.append({
            "order": int(st["order"]),
            "cultures": [str(c) for c in (st.get("cultures") or [])],
            "face": resolve(str(st["font_face"])),
            "scaling_factor": float(st.get("scaling_factor", 1.0)),
            "character_ranges": ranges,
        })
    subtypefaces.sort(key=lambda s: s["order"])
    fallback_faces: list[str] = []
    for t in fallback_typeface:
        if t["face"] not in fallback_faces:
            fallback_faces.append(t["face"])
    return {
        "kind": "composite",
        "source_composite": comp["name"],
        "asset_path": comp.get("asset_path"),
        "source_asset": comp.get("source_file"),
        "cache_type": comp.get("cache_type"),
        "default_face": default_typeface[0]["face"],
        "fallback_faces": fallback_faces,
        "default_typeface": default_typeface,
        "fallback_typeface": fallback_typeface,
        "subtypefaces": subtypefaces,
    }


def build_linear_stack(role: dict[str, Any], culture_key: str, residency: dict[str, str]) -> list[dict[str, str]]:
    """Derive the ordered d05 FontStack for one composite culture.

    Order: default typefaces, matching-culture subtypefaces, culture-less range
    subtypefaces (decoded order), fallback typefaces, remaining other-culture
    subtypefaces (decoded order), deduplicated by face id.
    """
    order: list[str] = []
    origin: dict[str, str] = {}

    def add(face_id: str, source: str) -> None:
        if face_id not in origin:
            origin[face_id] = source
            order.append(face_id)

    for entry in role["default_typeface"]:
        add(entry["face"], "default")
    if culture_key != "default":
        for st in role["subtypefaces"]:
            if culture_key in st["cultures"]:
                add(st["face"], "culture_subtype")
    for st in role["subtypefaces"]:
        if not st["cultures"]:
            add(st["face"], "subtype")
    for entry in role["fallback_typeface"]:
        add(entry["face"], "fallback")
    for st in role["subtypefaces"]:
        if st["cultures"] and culture_key not in st["cultures"]:
            add(st["face"], "subtype")
    return [{"face": face_id, "origin": origin[face_id], "load": residency[face_id]} for face_id in order]


def resolve_smoke_text(text: str, stack: list[dict[str, str]],
                       cmaps: dict[str, set[int]]) -> dict[str, Any]:
    """Resolve every codepoint of a smoke string through a linear stack (cmap-driven)."""
    resolved: dict[int, str] = {}
    missing: set[str] = set()
    for ch in text:
        cp = ord(ch)
        if cp < 0x20:
            continue
        hit = None
        for entry in stack:
            if cp in cmaps[entry["face"]]:
                hit = entry["face"]
                break
        if hit is None:
            missing.add(f"U+{cp:04X}")
        else:
            resolved[cp] = hit
    used = {face_id for face_id in resolved.values()}
    faces_used = []
    for entry in stack:
        if entry["face"] in used and entry["face"] not in faces_used:
            faces_used.append(entry["face"])
    return {"ok": not missing, "faces_used": faces_used, "missing": sorted(missing)}


# ---------------------------------------------------------------------------
# Conversion pipeline
# ---------------------------------------------------------------------------


def render_json(doc: dict[str, Any]) -> bytes:
    return (json.dumps(doc, indent=2, ensure_ascii=True) + "\n").encode("utf-8")


def display_path(path: Path) -> str:
    resolved = path.resolve()
    try:
        return resolved.relative_to(REPO_ROOT).as_posix()
    except ValueError:
        return resolved.as_posix()


def _load_json_with_hash(path: Path, label: str) -> tuple[dict[str, Any], str]:
    try:
        raw = path.read_bytes()
    except OSError as exc:
        raise ConversionError(f"{label}: cannot read {path}: {exc}") from exc
    try:
        doc = json.loads(raw.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise ConversionError(f"{label}: invalid JSON in {path}: {exc}") from exc
    if not isinstance(doc, dict):
        raise ConversionError(f"{label}: top-level JSON must be an object: {path}")
    return doc, sha256_bytes(raw)


def _resolve_payload_path(fonts_root: Path, rel: str) -> Path:
    text = rel.replace("\\", "/")
    parts = text.split("/")
    if text.startswith("/") or ".." in parts or "" in parts:
        raise ConversionError(f"unsafe payload path in inventory: {rel!r}")
    return fonts_root.joinpath(*parts)


def convert(
    *,
    inventory_path: Path = DEFAULT_INVENTORY,
    localization_path: Path = DEFAULT_LOCALIZATION,
    fonts_root: Path = DEFAULT_FONTS_ROOT,
    fragment_rel_for_manifest: str | None = None,
    source_root: str | None = None,
) -> dict[str, Any]:
    """Run validation and build both output documents (does not write files)."""
    inventory, inventory_sha = _load_json_with_hash(inventory_path, "inventory")
    localization, localization_sha = _load_json_with_hash(localization_path, "localization map")
    inventory_fonts = inventory.get("fonts")
    if not isinstance(inventory_fonts, list) or not inventory_fonts:
        raise ConversionError("inventory: 'fonts' must be a non-empty list")
    loc_fonts = localization.get("fonts")
    if not isinstance(loc_fonts, dict):
        raise ConversionError("localization map: missing 'fonts' object")

    by_ufont_stem: dict[str, dict[str, Any]] = {}
    for entry in inventory_fonts:
        if entry.get("type") != "ufont":
            continue
        stem = str(entry.get("stem", ""))
        if stem in by_ufont_stem:
            raise ConversionError(f"inventory has duplicate converted face stem {stem!r}")
        by_ufont_stem[stem] = entry

    faces_intermediate: dict[str, dict[str, Any]] = {}
    cmaps: dict[str, set[int]] = {}
    for spec in SELECTION:
        stem = spec["stem"]
        entry = by_ufont_stem.get(stem)
        if entry is None:
            raise ConversionError(f"inventory is missing selected converted face {stem!r}")
        rel = entry.get("font_file_path")
        if not isinstance(rel, str) or not rel:
            raise ConversionError(f"{stem}: inventory entry has no font_file_path")
        payload_path = _resolve_payload_path(fonts_root, rel)
        try:
            data = payload_path.read_bytes()
        except OSError as exc:
            raise ConversionError(f"{stem}: cannot read payload {payload_path}: {exc}") from exc
        expected_bytes = entry.get("font_bytes")
        expected_sha = (entry.get("sha256") or {}).get("font_data")
        actual_sha = sha256_bytes(data)
        if expected_bytes != len(data):
            raise ConversionError(f"{stem}: size mismatch (inventory {expected_bytes}, file {len(data)})")
        if expected_sha != actual_sha:
            raise ConversionError(f"{stem}: SHA-256 mismatch (inventory {expected_sha}, file {actual_sha})")
        try:
            parsed = parse_sfnt(data)
        except SfntError as exc:
            raise ConversionError(f"{stem}: cannot parse sfnt: {exc}") from exc
        if parsed["errors"]:
            raise ConversionError(f"{stem}: sfnt validation failed: " + "; ".join(parsed["errors"]))
        ft = entry.get("fonttools") or {}
        if ft.get("num_glyphs") is not None and int(ft["num_glyphs"]) != parsed["num_glyphs"]:
            raise ConversionError(
                f"{stem}: glyph count {parsed['num_glyphs']} != inventory {ft['num_glyphs']}"
            )
        inv_cmap = (entry.get("glyph_coverage") or {}).get("total_cmap_codepoints")
        if inv_cmap is not None and int(inv_cmap) != parsed["cmap_best"]["count"]:
            raise ConversionError(
                f"{stem}: cmap count {parsed['cmap_best']['count']} != inventory {inv_cmap}"
            )
        if ft.get("family") and ft["family"] != parsed["family_legacy"]:
            raise ConversionError(
                f"{stem}: legacy family {parsed['family_legacy']!r} != inventory {ft['family']!r}"
            )
        if ft.get("subfamily") and ft["subfamily"] != parsed["style_legacy"]:
            raise ConversionError(
                f"{stem}: legacy style {parsed['style_legacy']!r} != inventory {ft['subfamily']!r}"
            )
        meta = parsed["meta"]
        meta_errors = validate_font_meta(meta)
        if meta_errors:
            raise ConversionError(f"{stem}: normalized meta invalid: " + "; ".join(meta_errors))
        face_id = spec["id"]
        fmt = "otf" if parsed["kind"] == "opentype" else "ttf"
        if not PATH_RE.match(spec["asset_path"]) or len(spec["asset_path"]) > 120:
            raise ConversionError(f"{stem}: invalid asset path {spec['asset_path']!r}")
        faces_intermediate[face_id] = {
            "id": face_id,
            "stem": stem,
            "asset_path": spec["asset_path"],
            "format": fmt,
            "kind": parsed["kind"],
            "family": meta["family"],
            "style": meta["style"],
            "glyph_count": meta["glyph_count"],
            "cmap_codepoints": parsed["cmap_best"]["count"],
            "bytes": len(data),
            "sha256": actual_sha,
            "residency": spec["residency"],
            "priority": int(spec["priority"]),
            "source_payload": rel,
            "source_asset": entry.get("container_path") or entry.get("id"),
            "coverage": parsed["coverage"],
        }
        cmaps[face_id] = parsed["cmap_codepoints"]

    selected_stems = frozenset(spec["stem"] for spec in SELECTION)
    stem_to_id, resolve = _face_id_resolver(selected_stems)
    for spec in SELECTION:
        if spec["id"] not in stem_to_id.values():
            raise ConversionError(f"selection id collision for {spec['id']}")

    composite_by_name: dict[str, dict[str, Any]] = {}
    for comp in loc_fonts.get("composite_fonts") or []:
        if isinstance(comp, dict) and comp.get("name"):
            composite_by_name[str(comp["name"])] = comp
    for required in ("Font_Main", "Font_Heading"):
        if required not in composite_by_name:
            raise ConversionError(f"localization map missing composite font {required!r}")
    roles: dict[str, Any] = {
        "main": build_composite_role(composite_by_name["Font_Main"], resolve),
        "heading": build_composite_role(composite_by_name["Font_Heading"], resolve),
    }
    wrapper_by_name: dict[str, dict[str, Any]] = {}
    for wrapper in loc_fonts.get("font_wrappers") or []:
        if isinstance(wrapper, dict) and wrapper.get("name"):
            wrapper_by_name[str(wrapper["name"])] = wrapper
    for role_key, wrapper_name, description in WRAPPER_ROLES:
        wrapper = wrapper_by_name.get(wrapper_name)
        if wrapper is None:
            raise ConversionError(f"localization map missing wrapper {wrapper_name!r}")
        face_id = resolve(str(wrapper.get("primary_font_face", "")))
        usage = wrapper.get("usage_refs") or {}
        referenced_by = sorted(str(p) for p in (usage.get("referenced_by") or []))
        roles[role_key] = {
            "kind": "single_face",
            "description": description,
            "wrapper": wrapper["name"],
            "asset_path": wrapper.get("asset_path"),
            "source_asset": wrapper.get("source_file"),
            "default_face": face_id,
            "fallback_faces": [],
            "subtypefaces": [],
            "referenced_by": referenced_by,
            "usage_ref_count": len(referenced_by),
        }
    wrappers_out: dict[str, str] = {}
    for wrapper in loc_fonts.get("font_wrappers") or []:
        if not isinstance(wrapper, dict) or not wrapper.get("name"):
            continue
        face_stem = str(wrapper.get("primary_font_face", ""))
        if face_stem in selected_stems:
            wrappers_out[str(wrapper["name"])] = resolve(face_stem)
    wrappers_out = {name: wrappers_out[name] for name in sorted(wrappers_out)}

    residency = {spec["id"]: spec["residency"] for spec in SELECTION}
    culture_keys = ["default"] + sorted({
        culture
        for role_name in ("main", "heading")
        for st in roles[role_name]["subtypefaces"]
        for culture in st["cultures"]
    })
    stacks: dict[str, dict[str, list[dict[str, str]]]] = {"main": {}, "heading": {}}
    for role_name in ("main", "heading"):
        for culture_key in culture_keys:
            stacks[role_name][culture_key] = build_linear_stack(roles[role_name], culture_key, residency)

    languages_raw = localization.get("languages")
    if not isinstance(languages_raw, list) or not languages_raw:
        raise ConversionError("localization map: 'languages' must be a non-empty list")
    languages_out: list[dict[str, Any]] = []
    coverage_errors: list[str] = []
    for lang in sorted(languages_raw, key=lambda item: int(item.get("order", 0))):
        canonical = str(lang.get("supported_language_culture") or lang.get("id") or "")
        table_code = str(lang.get("id") or "")
        if not canonical:
            raise ConversionError("localization map language entry lacks id/supported_language_culture")
        if canonical in culture_keys and canonical != "default":
            composite_culture: str | None = canonical
            stack_key = canonical
        else:
            composite_culture = None
            stack_key = "default"
        smoke = LANGUAGE_SMOKE_TEXT.get(canonical) or str(lang.get("ui_label") or canonical)
        smoke_cov: dict[str, Any] = {}
        for role_name in ("main", "heading"):
            result = resolve_smoke_text(smoke, stacks[role_name][stack_key], cmaps)
            smoke_cov[role_name] = result
            if not result["ok"]:
                coverage_errors.append(
                    f"{canonical}/{role_name}: missing {', '.join(result['missing'])}"
                )
        languages_out.append({
            "id": canonical,
            "table_code": table_code,
            "order": int(lang.get("order", 0)),
            "composite_culture": composite_culture,
            "stack_key": stack_key,
            "smoke_text": smoke,
            "smoke_coverage": smoke_cov,
        })
    if coverage_errors:
        raise ConversionError("language smoke coverage failed: " + "; ".join(coverage_errors))

    role_labels: dict[str, set[str]] = {face_id: set() for face_id in faces_intermediate}
    for role_name in ("main", "heading"):
        role = roles[role_name]
        role_labels[role["default_face"]].add(f"{role_name}:default")
        for entry in role["fallback_typeface"]:
            role_labels[entry["face"]].add(f"{role_name}:fallback")
        for st in role["subtypefaces"]:
            if st["cultures"]:
                for culture in st["cultures"]:
                    role_labels[st["face"]].add(f"{role_name}:culture:{culture}")
            else:
                role_labels[st["face"]].add(f"{role_name}:range")
    for role_name in ("accent", "prompt", "emphasis"):
        role_labels[roles[role_name]["default_face"]].add(f"ui_role:{role_name}")
    for face_id, record in faces_intermediate.items():
        record["roles"] = sorted(role_labels[face_id])

    residency_totals: dict[str, dict[str, int]] = {
        "resident": {"faces": 0, "bytes": 0},
        "preload": {"faces": 0, "bytes": 0},
        "ondemand": {"faces": 0, "bytes": 0},
    }
    for spec in SELECTION:
        record = faces_intermediate[spec["id"]]
        bucket = residency_totals[spec["residency"]]
        bucket["faces"] += 1
        bucket["bytes"] += int(record["bytes"])
    full_raw_bytes = sum(int(record["bytes"]) for record in faces_intermediate.values())

    fragment_entries = []
    for spec in SELECTION:
        record = faces_intermediate[spec["id"]]
        fragment_entries.append({
            "path": spec["asset_path"],
            "type": "font",
            "format": record["format"],
            "source": record["source_payload"],
            "residency": spec["residency"],
            "priority": int(spec["priority"]),
            "meta": {
                "family": record["family"],
                "style": record["style"],
                "glyph_count": record["glyph_count"],
                "kind": record["kind"],
            },
            "sha256": record["sha256"],
            "raw_size": record["bytes"],
            "note": spec["rationale"],
        })
    declared_source_root = source_root if source_root is not None else fonts_root.resolve().as_posix()
    fragment_doc: dict[str, Any] = {
        "schema": FRAGMENT_SCHEMA,
        "producer": PRODUCER,
        "source_root": declared_source_root,
        "notes": (
            "x03: 17 evidenced game UI/localization faces converted from e02 payloads; "
            "payloads stay in the cache fonts root (override with build_manifest --source-root); "
            "see docs/ui/fonts.md and data/ui/font_manifest.json"
        ),
        "entries": fragment_entries,
    }
    fragment_bytes = render_json(fragment_doc)

    excluded = build_excluded_summary(inventory, selected_stems)
    if fragment_rel_for_manifest is None:
        if DEFAULT_FRAGMENT.exists():
            fragment_display = display_path(DEFAULT_FRAGMENT)
        else:
            fragment_display = "analysis/fonts/font_fragment.json"
    else:
        fragment_display = fragment_rel_for_manifest

    faces_out = {
        face_id: {key: faces_intermediate[face_id][key] for key in (
            "id", "stem", "asset_path", "format", "kind", "family", "style", "glyph_count",
            "cmap_codepoints", "bytes", "sha256", "residency", "priority", "source_payload",
            "source_asset", "coverage", "roles",
        )}
        for face_id in sorted(faces_intermediate)
    }
    runtime_doc: dict[str, Any] = {
        "schema": RUNTIME_SCHEMA,
        "generator": GENERATOR,
        "generator_version": GENERATOR_VERSION,
        "generated_from": {
            "inventory": display_path(inventory_path),
            "inventory_sha256": inventory_sha,
            "localization_map": display_path(localization_path),
            "localization_map_sha256": localization_sha,
            "fragment": fragment_display,
            "fragment_sha256": sha256_bytes(fragment_bytes),
        },
        "subsetting": {
            "policy": "full_faces_v1",
            "subsetting_applied": False,
            "full_face_count": len(faces_intermediate),
            "full_face_raw_bytes": full_raw_bytes,
            "by_residency": residency_totals,
            "decision": (
                "Ship the full evidenced sfnt faces (no subsetting) in v1. Resident faces are "
                "limited to the two default UI faces (Oswald-Medium, NotoSerif-Black); small shared "
                "symbol/emoji/accent/prompt faces are preload; language and script faces are ondemand "
                "and loaded lazily per language. This keeps core.dgpack far below 64 MiB, stays inside "
                "the 96 MiB data/UI/font cache even in the worst per-language load, and avoids "
                "external fontTools/sfnt rewriting and missing-glyph risk. Revisit subsetting when "
                "x04/r05 supply full per-language codepoint sets or if the fonts pack/cache budget "
                "tightens."
            ),
        },
        "stack_order": ["default", "culture_subtype", "range_subtype", "fallback", "other_culture_subtype"],
        "stack_order_note": (
            "Derived Linear FontStack order per culture: default typefaces, subtypefaces matching "
            "the culture, culture-less range subtypefaces (decoded order), fallback typefaces "
            "(decoded order), remaining other-culture subtypefaces (decoded order), deduplicated by "
            "face id. d05 FontStack resolves by cmap in this order; decoded character ranges are kept "
            "in roles.*.subtypefaces for reference."
        ),
        "coverage_blocks": [
            {"name": name, "lower": lower, "upper": upper, "codepoints": upper - lower + 1}
            for name, lower, upper in COVERAGE_BLOCKS
        ],
        "faces": faces_out,
        "roles": roles,
        "wrappers": wrappers_out,
        "stacks": stacks,
        "languages": languages_out,
        "validation": {
            "all_language_smoke_tests_pass": True,
            "all_selected_sfnt_checks_passed": True,
            "selected_faces": len(faces_out),
            "selected_unique_payloads": len({rec["sha256"] for rec in faces_out.values()}),
            "languages": len(languages_out),
            "stack_cultures": culture_keys,
        },
        "excluded": excluded,
    }
    runtime_bytes = render_json(runtime_doc)
    summary = {
        "selected_faces": len(faces_out),
        "fragment_entries": len(fragment_entries),
        "full_face_raw_bytes": full_raw_bytes,
        "by_residency": residency_totals,
        "languages": len(languages_out),
        "stack_cultures": culture_keys,
        "excluded_entries": excluded["excluded_entries"],
        "excluded_unique_payloads": excluded["excluded_unique_payloads"],
        "excluded_bytes": excluded["excluded_bytes"],
        "fragment_sha256": sha256_bytes(fragment_bytes),
        "runtime_manifest_sha256": sha256_bytes(runtime_bytes),
    }
    return {
        "fragment_doc": fragment_doc,
        "runtime_doc": runtime_doc,
        "fragment_bytes": fragment_bytes,
        "runtime_bytes": runtime_bytes,
        "summary": summary,
    }


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------


def _write_atomic(path: Path, data: bytes) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_bytes(data)
    os.replace(tmp, path)


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Convert e02 extracted sfnt fonts into the x03 runtime font fragment/manifest.",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=(
            "Examples:\n"
            "  python tools/assets/convert_fonts.py\n"
            "  python tools/assets/convert_fonts.py --check --json\n"
            "  python tools/assets/convert_fonts.py --fonts-root D:/cache/fonts "
            "--fragment out/font_fragment.json --runtime-manifest out/font_manifest.json\n"
        ),
    )
    parser.add_argument("--inventory", type=Path, default=DEFAULT_INVENTORY,
                        help=f"e02 font inventory JSON (default: {display_path(DEFAULT_INVENTORY)})")
    parser.add_argument("--localization", type=Path, default=DEFAULT_LOCALIZATION,
                        help="b13 localization map JSON with the decoded fonts section "
                             f"(default: {display_path(DEFAULT_LOCALIZATION)})")
    parser.add_argument("--fonts-root", type=Path, default=DEFAULT_FONTS_ROOT,
                        help="root of extracted sfnt payloads; inventory font_file_path is relative to it "
                             f"(default: {DEFAULT_FONTS_ROOT})")
    parser.add_argument("--source-root", default=None,
                        help="declared source_root written into the fragment (default: resolved --fonts-root)")
    parser.add_argument("--fragment", type=Path, default=DEFAULT_FRAGMENT,
                        help=f"output fragment path (default: {display_path(DEFAULT_FRAGMENT)})")
    parser.add_argument("--runtime-manifest", type=Path, default=DEFAULT_RUNTIME,
                        help=f"output runtime manifest path (default: {display_path(DEFAULT_RUNTIME)})")
    parser.add_argument("--check", action="store_true",
                        help="do not write; fail if existing outputs differ from generated bytes")
    parser.add_argument("--json", action="store_true", help="print the machine-readable summary")
    parser.add_argument("--verbose", action="store_true", help="print per-face validation lines")
    return parser


def _print_human(summary: dict[str, Any], *, fragment_path: Path, runtime_path: Path,
                 check: bool) -> None:
    print(f"selected faces: {summary['selected_faces']} "
          f"(fragment entries {summary['fragment_entries']})")
    print(f"raw bytes: {summary['full_face_raw_bytes']} "
          f"({summary['full_face_raw_bytes'] / (1024 * 1024):.2f} MiB)")
    for key in ("resident", "preload", "ondemand"):
        bucket = summary["by_residency"][key]
        print(f"  {key:8s}: {bucket['faces']:2d} faces, {bucket['bytes']:>9d} bytes")
    print(f"languages: {summary['languages']}  stack cultures: {', '.join(summary['stack_cultures'])}")
    print(f"excluded: {summary['excluded_entries']} entries / "
          f"{summary['excluded_unique_payloads']} unique payloads / {summary['excluded_bytes']} bytes")
    print(f"fragment: {fragment_path} sha256={summary['fragment_sha256']}")
    print(f"runtime manifest: {runtime_path} sha256={summary['runtime_manifest_sha256']}")
    print("check: OK (existing outputs match)" if check else "wrote outputs")


def main(argv: list[str] | None = None) -> int:
    args = _build_parser().parse_args(argv)
    fragment_path = args.fragment if args.fragment.is_absolute() else (Path.cwd() / args.fragment)
    runtime_path = (args.runtime_manifest if args.runtime_manifest.is_absolute()
                    else (Path.cwd() / args.runtime_manifest))
    fragment_rel = display_path(fragment_path)
    if fragment_path.resolve() == DEFAULT_FRAGMENT.resolve():
        fragment_rel = "analysis/fonts/font_fragment.json"
    try:
        result = convert(
            inventory_path=args.inventory,
            localization_path=args.localization,
            fonts_root=args.fonts_root,
            fragment_rel_for_manifest=fragment_rel,
            source_root=args.source_root,
        )
    except (ConversionError, SfntError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    summary = result["summary"]
    if args.verbose:
        for face_id, face in result["runtime_doc"]["faces"].items():
            print(f"  {face_id:28s} {face['asset_path']:36s} {face['bytes']:>9d} B "
                  f"{face['glyph_count']:>6d} glyphs {face['sha256'][:12]} "
                  f"{face['residency']}/{face['priority']}")
    if args.check:
        stale: list[str] = []
        for label, path, expected in (
            ("fragment", fragment_path, result["fragment_bytes"]),
            ("runtime manifest", runtime_path, result["runtime_bytes"]),
        ):
            try:
                actual = path.read_bytes()
            except OSError as exc:
                stale.append(f"{label}: cannot read {path} ({exc})")
                continue
            if actual != expected:
                stale.append(f"{label}: {path} differs from generated output")
        if stale:
            for line in stale:
                print(f"error: {line}", file=sys.stderr)
            print("error: --check failed; rerun without --check to regenerate", file=sys.stderr)
            return 1
        if args.json:
            print(json.dumps({"ok": True, "check": True, "outputs": {
                "fragment": str(fragment_path), "runtime_manifest": str(runtime_path),
            }, "summary": summary}, indent=2))
        else:
            _print_human(summary, fragment_path=fragment_path, runtime_path=runtime_path, check=True)
        return 0
    _write_atomic(fragment_path, result["fragment_bytes"])
    _write_atomic(runtime_path, result["runtime_bytes"])
    if args.json:
        print(json.dumps({"ok": True, "check": False, "outputs": {
            "fragment": str(fragment_path), "runtime_manifest": str(runtime_path),
        }, "summary": summary}, indent=2))
    else:
        _print_human(summary, fragment_path=fragment_path, runtime_path=runtime_path, check=False)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())




