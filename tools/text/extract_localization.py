#!/usr/bin/env python3
"""Extract all Drunken Goddess Reflux localization tables into portable files.

Reads the original Windows UE5 shipping build (never the iOS port) and writes
deterministic UTF-8/LF artifacts under ``analysis/text/extracted/``:

  localization_long.json       long-format records (loc_import input)
  localization_long.csv        same records as CSV (loc_import input)
  localization_dgloc.json      canonical dg-loc v1 runtime JSON
  localization_wide.csv        canonical wide runtime CSV
  aggregates.json              per-table / per-language / per-namespace totals
  unicode_audit.json           encoding, Unicode, category and anomaly audit
  fonts_audit.json             48-font cmap audit + composite coverage models
  locres_comparison.json       Engine/plugin locres/locmeta summary (no values)
  reference_comparison.json    cross-checks against committed reference data
  manifest.json                input/tool/output hashes + summary metadata

The script imports the read-only repository helpers
``tools/text/localization_inventory.py``, ``tools/text/loc_import.py``,
``tools/ue5/event_scripts_inventory.py`` and
``tools/ue5/decompress_probe.py``. An Oodle runtime DLL exporting
``OodleLZ_Decompress`` is required but is never copied into the repo.
"""

from __future__ import annotations

import argparse
import collections
import csv
import hashlib
import io
import json
import os
import re
import struct
import sys
import unicodedata
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Sequence, Tuple

SCRIPT_PATH = Path(__file__).resolve()
REPO_ROOT = SCRIPT_PATH.parents[2]
TOOLS_TEXT_DIR = SCRIPT_PATH.parent
UE5_TOOLS_DIR = REPO_ROOT / "tools" / "ue5"
for _p in (str(TOOLS_TEXT_DIR), str(UE5_TOOLS_DIR)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import localization_inventory as li  # noqa: E402
import decompress_probe as dp  # noqa: E402
import loc_import  # noqa: E402

TASK_ID = "e07"
SCHEMA_PREFIX = "dgps4.localization_extracts"
SCHEMA_MANIFEST = SCHEMA_PREFIX + ".manifest/1"
SCHEMA_AGGREGATES = SCHEMA_PREFIX + ".aggregates/1"
SCHEMA_UNICODE = SCHEMA_PREFIX + ".unicode_audit/1"
SCHEMA_FONTS = SCHEMA_PREFIX + ".fonts_audit/1"
SCHEMA_LOCRES = SCHEMA_PREFIX + ".locres_comparison/1"
SCHEMA_REFERENCE = SCHEMA_PREFIX + ".reference_comparison/1"

DEFAULT_ORIGINAL_ROOT = Path(r"C:\dgps4-cache\original")
DEFAULT_GAME_DIR_NAME = "PUKEY_GODDESS_SHOT_TRICK"
DEFAULT_OODLE_DLL = Path(r"C:\dgps4-cache\third_party\oodle\bin\oodle-data-shared.dll")
DEFAULT_OUT_DIR = REPO_ROOT / "analysis" / "text" / "extracted"
DEFAULT_FONT_MAP = REPO_ROOT / "analysis" / "text" / "localization_map.json"
DEFAULT_FONT_INVENTORY = REPO_ROOT / "analysis" / "fonts" / "font_inventory.json"
DEFAULT_TEXT_CATALOG = REPO_ROOT / "analysis" / "text" / "text_catalog.json"
DEFAULT_E08_DIR = REPO_ROOT / "analysis" / "gameplay" / "extracted" / "text"

DEFAULT_LANGUAGE = "en"
EXPECTED_TABLES = 17
EXPECTED_KEYS = 1447
EXPECTED_LANGUAGES = 15
EXPECTED_VALUES = 21705
EXPECTED_CHARS = 863185
EXPECTED_FONTS = 48
EXPECTED_LOCRES_FILES = 49
EXPECTED_LOCMETA_FILES = 4
EXPECTED_LOCRES_ENTRIES = 863621

# Only language-code casing differs between the 16 standard tables and the
# System table (and across tables / catalog references). Map raw -> BCP47-ish
# canonical tag via loc_import.normalize_language_tag; keep this explicit table
# for documentation and assertion.
LANGUAGE_CANONICAL_MAP = {
    "de": "de",
    "en": "en",
    "es": "es",
    "es-419": "es-419",
    "fr": "fr",
    "it": "it",
    "ja": "ja",
    "ko": "ko",
    "pl": "pl",
    "pt-br": "pt-BR",
    "ru": "ru",
    "th": "th",
    "tr": "tr",
    "zh-hans": "zh-Hans",
    "zh-hant": "zh-Hant",
}

CMAP_PREFERENCE = [
    (3, 10),
    (0, 6),
    (0, 4),
    (3, 1),
    (0, 3),
    (0, 2),
    (0, 1),
    (0, 0),
]
CMAP_SUPPORTED_FORMATS = {0, 4, 6, 12, 13}

ROUTED_CATEGORIES = [
    "culture_range_subtype",
    "shared_range_subtype",
    "default_typeface",
    "fallback_typeface",
    "inactive_subtype_only",
    "missing_from_all_faces",
]

PRINTF_PLACEHOLDER_RE = re.compile(r"%[-+0-9.#]*[sdifuxX]")
BRACE_PLACEHOLDER_RE = re.compile(r"\{[A-Za-z0-9_]+\}")
HTML_XML_TAG_RE = re.compile(r"<[^>\s][^>]*>")


# ---------------------------------------------------------------------------
# Generic helpers
# ---------------------------------------------------------------------------


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def canonical_language(raw: str) -> str:
    if not isinstance(raw, str) or not raw.strip():
        raise ValueError("invalid empty/non-string language code %r" % (raw,))
    stripped = raw.strip()
    key = stripped.lower()
    expected = loc_import.normalize_language_tag(stripped)
    mapped = LANGUAGE_CANONICAL_MAP.get(key)
    if mapped is None:
        # Unknown language code: fail loudly instead of silently inventing one.
        raise ValueError("unexpected language code %r (normalized %r)" % (raw, expected))
    if expected != mapped:
        raise ValueError(
            "language mapping mismatch for %r: map=%r normalize=%r" % (raw, mapped, expected)
        )
    return mapped


def dump_json(obj: Any, indent: int = 2) -> str:
    return json.dumps(obj, ensure_ascii=False, indent=indent) + "\n"


def write_utf8_lf(path: Path, text: str) -> None:
    if "\r" in text:
        # Generated JSON/CSV must use LF only. Text values are verified to
        # contain no CR before writing.
        text = text.replace("\r\n", "\n").replace("\r", "\n")
    path.write_bytes(text.encode("utf-8"))


def compress_codepoints(cps: Iterable[int]) -> List[str]:
    vals = sorted(set(int(c) for c in cps))
    if not vals:
        return []
    out: List[str] = []
    start = prev = vals[0]
    for cp in vals[1:]:
        if cp == prev + 1:
            prev = cp
            continue
        out.append(
            "U+%04X" % start if start == prev else "U+%04X..U+%04X" % (start, prev)
        )
        start = prev = cp
    out.append("U+%04X" % start if start == prev else "U+%04X..U+%04X" % (start, prev))
    return out


def codepoints_sha256(cps: Iterable[int]) -> str:
    """SHA-256 of comma-separated uppercase hex codepoints in ascending order."""
    vals = sorted(set(int(c) for c in cps))
    payload = ",".join("%X" % c for c in vals).encode("ascii")
    return sha256_bytes(payload)


def sorted_counts(counter: Dict[str, int]) -> Dict[str, int]:
    return {k: counter[k] for k in sorted(counter)}


def longer_than(a: Any, b: int) -> None:
    if len(str(a)) > b:
        raise ValueError("sanity bound exceeded")


# ---------------------------------------------------------------------------
# Table extraction
# ---------------------------------------------------------------------------


def locate_game_files(original_root: Path, game_dir_name: str) -> Dict[str, Path]:
    game_dir = original_root / game_dir_name
    pak_dir = game_dir / "Content" / "Paks"
    files = {
        "game_dir": game_dir,
        "pak_dir": pak_dir,
        "utoc": pak_dir / (game_dir_name + "-Windows.utoc"),
        "ucas": pak_dir / (game_dir_name + "-Windows.ucas"),
        "pak": pak_dir / (game_dir_name + "-Windows.pak"),
    }
    for key in ("utoc", "ucas", "pak"):
        if not files[key].is_file():
            raise FileNotFoundError("missing original input %s: %s" % (key, files[key]))
    return files


def extract_live_tables(
    files: Dict[str, Path], oodle_dll: Path
) -> Tuple[List[Dict[str, Any]], List[Dict[str, Any]], Dict[str, Any]]:
    oodle = li.esi.OodleDecompressor(str(oodle_dll))
    container = li.esi.IoStoreContainer(str(files["utoc"]), str(files["ucas"]), oodle)
    try:
        tables = li.extract_tables(container)
    finally:
        container.close()

    if len(tables) != EXPECTED_TABLES:
        raise ValueError("expected %d tables, extracted %d" % (EXPECTED_TABLES, len(tables)))

    table_names = [t["table"] for t in tables]
    if table_names != sorted(table_names) or len(set(table_names)) != len(table_names):
        raise ValueError("table list is not unique/sorted: %r" % (table_names,))

    global_keys: Dict[str, str] = {}
    global_canonical_keys: Dict[str, str] = {}
    records: List[Dict[str, Any]] = []
    table_order_raw: Optional[List[str]] = None
    menu_raw_variants: Dict[str, List[str]] = collections.defaultdict(list)

    for t in tables:
        raw_langs = list(t["languages"])
        canonical_langs = [canonical_language(x) for x in raw_langs]
        if t.get("language_count") != EXPECTED_LANGUAGES or len(raw_langs) != EXPECTED_LANGUAGES:
            raise ValueError("%s: unexpected language count %r" % (t["table"], t.get("language_count")))
        if len(set(canonical_langs)) != EXPECTED_LANGUAGES:
            raise ValueError("%s: duplicate canonical language" % t["table"])
        if table_order_raw is None:
            table_order_raw = raw_langs[:]
        else:
            # Canonical language order must be identical in every table even
            # though System uses different casing for 3 codes.
            first_table = tables[0]
            first_canon = [canonical_language(x) for x in first_table["languages"]]
            if canonical_langs != first_canon:
                raise ValueError("%s: language column order differs from %s" % (t["table"], first_table["table"]))
        for raw_l in raw_langs:
            menu_raw_variants[canonical_language(raw_l)].append(raw_l)
        entries = t.get("_raw_entries")
        if not isinstance(entries, list):
            raise ValueError("%s: missing _raw_entries" % t["table"])
        if len(entries) != t.get("key_count"):
            raise ValueError("%s: key_count mismatch" % t["table"])
        if len(set(k for k, _ in entries)) != len(entries):
            raise ValueError("%s: duplicate keys" % t["table"])
        for key, vals in entries:
            if key in global_keys:
                raise ValueError("duplicate key across tables: %r (%s and %s)" % (key, global_keys[key], t["table"]))
            global_keys[key] = t["table"]
            if len(vals) != len(raw_langs):
                raise ValueError("%s:%s: value count mismatch" % (t["table"], key))
            namespace = li.namespace_for_key(t["table"], key)
            canonical_key = namespace + "." + key
            if canonical_key in global_canonical_keys:
                raise ValueError("duplicate canonical key %r" % canonical_key)
            global_canonical_keys[canonical_key] = t["table"]
            for raw_l, text in zip(raw_langs, vals):
                if not isinstance(text, str) or text == "":
                    raise ValueError("%s:%s:%s: empty/non-string value" % (t["table"], key, raw_l))
                records.append(
                    {
                        "namespace": namespace,
                        "key": key,
                        "lang": canonical_language(raw_l),
                        "text": text,
                    }
                )

    if len(global_keys) != EXPECTED_KEYS:
        raise ValueError("expected %d keys, extracted %d" % (EXPECTED_KEYS, len(global_keys)))
    if len(records) != EXPECTED_VALUES:
        raise ValueError("expected %d values, extracted %d" % (EXPECTED_VALUES, len(records)))
    total_chars = sum(len(r["text"]) for r in records)
    if total_chars != EXPECTED_CHARS:
        raise ValueError("expected %d chars, extracted %d" % (EXPECTED_CHARS, total_chars))

    # Record order is deterministic: tables sorted by name, keys sorted within
    # each table (li.extract_tables sorts _raw_entries), languages in source
    # table column order.
    lang_order = [canonical_language(x) for x in (table_order_raw or [])]
    info = {
        "table_column_order": lang_order,
        "raw_language_variants": {
            k: sorted(set(v)) for k, v in sorted(menu_raw_variants.items())
        },
        "tables": tables,
        "keys_by_table": {},
    }
    for t in tables:
        info["keys_by_table"][t["table"]] = [k for k, _ in t["_raw_entries"]]
    return tables, records, info


# ---------------------------------------------------------------------------
# Unicode / encoding audit
# ---------------------------------------------------------------------------


def build_unicode_audit(records: List[Dict[str, Any]], tables: List[Dict[str, Any]]) -> Tuple[Dict[str, Any], Dict[str, List[int]]]:
    per_lang: Dict[str, Dict[str, Any]] = {}
    for lang in sorted({r["lang"] for r in records}):
        per_lang[lang] = {
            "values": 0,
            "characters": 0,
            "max_chars": 0,
            "max_key": None,
            "newline_occurrences": 0,
            "newline_values": 0,
            "leading_whitespace_values": 0,
            "trailing_whitespace_values": 0,
            "whitespace_boundary_examples": [],
            "nfc_violations": 0,
            "nfc_violation_examples": [],
            "ascii_chars": 0,
            "non_ascii_chars": 0,
            "non_bmp_char_occurrences": 0,
            "replacement_char_occurrences": 0,
            "noncharacter_occurrences": 0,
            "surrogate_occurrences": 0,
            "categories": collections.Counter(),
            "control_chars": collections.Counter(),
            "non_bmp_codepoints": set(),
            "glyph_codepoints": set(),
            "values_ending_lf": 0,
        }

    global_categories: collections.Counter = collections.Counter()
    global_controls: collections.Counter = collections.Counter()
    global_non_bmp: set = set()
    global_glyph_cps: set = set()
    nfc_all = True
    utf8_valid = True
    whitespace_anomalies: List[Dict[str, Any]] = []
    noncharacter_cps: set = set()
    percent_values = 0
    percent_occurrences = 0
    printf_values = 0
    printf_occurrences = 0
    brace_values = 0
    brace_occurrences = 0
    brace_key_langs: Dict[str, Dict[str, Any]] = {}
    markup_values = 0
    markup_occurrences = 0

    for r in records:
        lang = r["lang"]
        key = r["key"]
        text = r["text"]
        st = per_lang[lang]
        st["values"] += 1
        n = len(text)
        st["characters"] += n
        if n > st["max_chars"]:
            st["max_chars"] = n
            st["max_key"] = key
        if "\n" in text:
            st["newline_occurrences"] += text.count("\n")
            st["newline_values"] += 1
            if text.endswith("\n"):
                st["values_ending_lf"] += 1

        pct_n = text.count("%")
        if pct_n:
            percent_values += 1
            percent_occurrences += pct_n
        printf_n = len(PRINTF_PLACEHOLDER_RE.findall(text))
        if printf_n:
            printf_values += 1
            printf_occurrences += printf_n
        brace_matches = BRACE_PLACEHOLDER_RE.findall(text)
        if brace_matches:
            brace_values += 1
            brace_occurrences += len(brace_matches)
            slot = brace_key_langs.setdefault(key, {"occurrences": 0, "languages": set()})
            slot["occurrences"] += len(brace_matches)
            slot["languages"].add(lang)
        markup_matches = HTML_XML_TAG_RE.findall(text)
        if markup_matches:
            markup_values += 1
            markup_occurrences += len(markup_matches)

        try:
            text.encode("utf-8")
        except UnicodeEncodeError:
            utf8_valid = False

        is_nfc = unicodedata.is_normalized("NFC", text)
        if not is_nfc:
            st["nfc_violations"] += 1
            nfc_all = False
            if len(st["nfc_violation_examples"]) < 10:
                st["nfc_violation_examples"].append(key)

        if text[:1].isspace():
            st["leading_whitespace_values"] += 1
        if text[-1:].isspace():
            st["trailing_whitespace_values"] += 1
        if text[:1].isspace() or text[-1:].isspace():
            ex = {
                "key": key,
                "lang": lang,
                "leading": bool(text[:1].isspace()),
                "trailing": bool(text[-1:].isspace()),
                "first_codepoint": "U+%04X" % ord(text[0]),
                "last_codepoint": "U+%04X" % ord(text[-1]),
            }
            if len(st["whitespace_boundary_examples"]) < 10:
                st["whitespace_boundary_examples"].append(ex)
            whitespace_anomalies.append(ex)

        for ch in text:
            cp = ord(ch)
            cat = unicodedata.category(ch)
            st["categories"][cat] += 1
            global_categories[cat] += 1
            if cp < 128:
                st["ascii_chars"] += 1
            else:
                st["non_ascii_chars"] += 1
            if cat == "Cc":
                hx = "U+%04X" % cp
                st["control_chars"][hx] += 1
                global_controls[hx] += 1
            else:
                st["glyph_codepoints"].add(cp)
                global_glyph_cps.add(cp)
            if cat.startswith("C") and cat != "Cc":
                st["control_chars"]["U+%04X(%s)" % (cp, cat)] += 1
                global_controls["U+%04X(%s)" % (cp, cat)] += 1
            if cp > 0xFFFF:
                st["non_bmp_char_occurrences"] += 1
                st["non_bmp_codepoints"].add(cp)
                global_non_bmp.add(cp)
            if ch == "\ufffd":
                st["replacement_char_occurrences"] += 1
            if 0xD800 <= cp <= 0xDFFF:
                st["surrogate_occurrences"] += 1
            is_noncharacter = (0xFDD0 <= cp <= 0xFDEF) or ((cp & 0xFFFF) in (0xFFFE, 0xFFFF))
            if is_noncharacter:
                st["noncharacter_occurrences"] += 1
                noncharacter_cps.add(cp)

    # All data must be valid NFC, UTF-8-encodable, no CR/tabs/NUL/BOM or
    # non-BMP; only U+000A is permitted as a control character.
    languages_out: Dict[str, Any] = {}
    glyph_by_lang: Dict[str, List[int]] = {}
    for lang in sorted(per_lang):
        st = per_lang[lang]
        glyph_cps = sorted(st["glyph_codepoints"])
        glyph_by_lang[lang] = glyph_cps
        languages_out[lang] = {
            "values": st["values"],
            "characters": st["characters"],
            "avg_chars_per_value": round(st["characters"] / st["values"], 4),
            "max_chars": st["max_chars"],
            "max_value_key": st["max_key"],
            "newline_occurrences": st["newline_occurrences"],
            "newline_values": st["newline_values"],
            "values_ending_lf": st["values_ending_lf"],
            "leading_whitespace_values": st["leading_whitespace_values"],
            "trailing_whitespace_values": st["trailing_whitespace_values"],
            "whitespace_boundary_examples": st["whitespace_boundary_examples"],
            "ascii_chars": st["ascii_chars"],
            "non_ascii_chars": st["non_ascii_chars"],
            "categories": sorted_counts(st["categories"]),
            "control_chars": sorted_counts(st["control_chars"]),
            "non_bmp_char_occurrences": st["non_bmp_char_occurrences"],
            "non_bmp_codepoints": compress_codepoints(st["non_bmp_codepoints"]),
            "replacement_char_occurrences": st["replacement_char_occurrences"],
            "noncharacter_occurrences": st["noncharacter_occurrences"],
            "surrogate_occurrences": st["surrogate_occurrences"],
            "nfc_violations": st["nfc_violations"],
            "nfc_violation_examples": st["nfc_violation_examples"],
            "glyph_codepoint_count": len(glyph_cps),
            "glyph_codepoint_ranges": compress_codepoints(glyph_cps),
        }

    # Sanity checks; these are intentionally strict because the extract is
    # verified by tools/text/verify_localization_extracts.py as well.
    if not nfc_all:
        raise ValueError("non-NFC values found in localization data")
    if not utf8_valid:
        raise ValueError("string not UTF-8 encodable in localization data")
    if global_non_bmp:
        raise ValueError("unexpected non-BMP codepoints in tables: %r" % sorted(global_non_bmp)[:5])
    if set(global_controls) - {"U+000A"}:
        raise ValueError("unexpected control characters in tables: %r" % sorted(global_controls))
    for lang, st in languages_out.items():
        if st["replacement_char_occurrences"] or st["noncharacter_occurrences"] or st["surrogate_occurrences"]:
            raise ValueError("%s: replacement/noncharacter/surrogate codepoints found" % lang)

    union_cps = sorted(global_glyph_cps)
    control_only = {
        k: v for k, v in global_controls.items() if k not in set(global_controls)
    }
    # Every control char seen in values is recorded separately from glyphs.
    raw_control_counts = sorted_counts(global_controls)
    replacement_total = sum(v["replacement_char_occurrences"] for v in languages_out.values())

    brace_keys_out = [
        {
            "key": key,
            "occurrences": slot["occurrences"],
            "languages": sorted(slot["languages"]),
            "language_count": len(slot["languages"]),
        }
        for key, slot in sorted(brace_key_langs.items())
    ]
    brace_keys_note = ", ".join(x["key"] for x in brace_keys_out) or "none"
    json_roundtrip_ok = json.loads(json.dumps(records, ensure_ascii=False)) == records
    if not json_roundtrip_ok:
        raise ValueError("JSON round-trip of extracted records failed")
    placeholder_note = (
        "Literal percent signs occur in %d values (%d occurrences; percentage text, "
        "%d printf-style format specifiers). Brace placeholders occur in %d values "
        "(%d occurrences) across keys: %s. HTML/XML-style markup tags occur in %d values."
        % (
            percent_values,
            percent_occurrences,
            printf_occurrences,
            brace_values,
            brace_occurrences,
            brace_keys_note,
            markup_values,
        )
    )

    audit = {
        "schema": SCHEMA_UNICODE,
        "task": TASK_ID,
        "encoding": {
            "source": "17 /Game/Bacchus/Text/DA_LocalizeTextData_* packages in the main IoStore container (0x0501/0x0500 payload)",
            "source_fstring_encoding": (
                "UE5 FString per language value: positive length = UTF-8 bytes + NUL, "
                "negative length = UTF-16LE code units + NUL (ASCII values use positive form; "
                "CJK/Cyrillic/Thai use negative form)"
            ),
            "output_encoding": "UTF-8 without BOM; LF line endings; JSON ensure_ascii=False",
            "json_roundtrip_ok": json_roundtrip_ok,
            "utf8_encode_ok": utf8_valid,
            "replacement_char_occurrences": replacement_total,
            "replacement_chars_checked": True,
            "strict_utf8_utf16_decode_evidence": (
                "li.extract_tables uses errors='replace'; zero U+FFFD, zero unpaired surrogates "
                "and zero noncharacters in 21,705 values confirm no decode replacement occurred"
            ),
        },
        "totals": {
            "tables": len(tables),
            "keys": EXPECTED_KEYS,
            "languages": len(languages_out),
            "values": len(records),
            "characters": sum(v["characters"] for v in languages_out.values()),
            "non_empty_values": len(records),
            "empty_values": 0,
            "newline_occurrences": sum(v["newline_occurrences"] for v in languages_out.values()),
            "newline_values": sum(v["newline_values"] for v in languages_out.values()),
            "control_char_occurrences": raw_control_counts,
            "non_bmp_char_occurrences": 0,
            "unique_glyph_codepoints": len(union_cps),
            "all_values_nfc": nfc_all,
            "leading_whitespace_values": sum(v["leading_whitespace_values"] for v in languages_out.values()),
            "trailing_whitespace_values": sum(v["trailing_whitespace_values"] for v in languages_out.values()),
        },
        "normalization": {
            "form": "NFC",
            "all_values_nfc": nfc_all,
            "nfc_violations_total": sum(v["nfc_violations"] for v in languages_out.values()),
        },
        "categories_total": sorted_counts(global_categories),
        "languages": languages_out,
        "union": {
            "glyph_codepoint_count": len(union_cps),
            "glyph_codepoint_ranges": compress_codepoints(union_cps),
            "control_chars": raw_control_counts,
            "non_bmp_codepoints": [],
        },
        "anomalies": whitespace_anomalies,
        "placeholders_and_markup": {
            "percent_sign_values": percent_values,
            "percent_sign_occurrences": percent_occurrences,
            "printf_style_format_values": printf_values,
            "printf_style_format_occurrences": printf_occurrences,
            "brace_placeholder_values": brace_values,
            "brace_placeholder_occurrences": brace_occurrences,
            "brace_placeholder_keys": brace_keys_out,
            "html_xml_tag_like_values": markup_values,
            "html_xml_tag_like_occurrences": markup_occurrences,
            "note": placeholder_note,
        },
        "notes": [
            "Glyph codepoint sets exclude control characters (only U+000A, LF, occurs here).",
            "Every non-control codepoint in the 15 languages is NFC-normalized and valid Unicode; no CR, tab, NUL, BOM, replacement char, noncharacter or non-BMP character occurs.",
            placeholder_note,
            "Whitespace boundary anomalies are the listed values with leading/trailing whitespace (all 4 are Japanese values, 3 ending with LF and 1 ending with a space); they are preserved verbatim, not trimmed.",
        ],
    }
    return audit, glyph_by_lang


# ---------------------------------------------------------------------------
# SFNT / cmap parsing and font audit
# ---------------------------------------------------------------------------


def parse_cmap_subtable(data: bytes, off: int) -> Optional[set]:
    if off < 0 or off + 4 > len(data):
        return None
    fmt = struct.unpack_from(">H", data, off)[0]
    cps: set = set()
    if fmt == 0:
        if off + 6 + 256 > len(data):
            return None
        for i in range(256):
            if data[off + 6 + i]:
                cps.add(i)
        return cps
    if fmt == 4:
        if off + 14 > len(data):
            return None
        seg_x2 = struct.unpack_from(">H", data, off + 6)[0]
        if seg_x2 % 2:
            return None
        seg = seg_x2 // 2
        end_off = off + 14
        start_off = end_off + 2 * seg + 2
        delta_off = start_off + 2 * seg
        range_off = delta_off + 2 * seg
        if range_off + 2 * seg > len(data):
            return None
        for i in range(seg):
            end = struct.unpack_from(">H", data, end_off + 2 * i)[0]
            start = struct.unpack_from(">H", data, start_off + 2 * i)[0]
            delta = struct.unpack_from(">h", data, delta_off + 2 * i)[0]
            ro = struct.unpack_from(">H", data, range_off + 2 * i)[0]
            if start > end:
                continue
            for ch in range(start, end + 1):
                if ch == 0xFFFF:
                    continue
                if ro == 0:
                    gid = (ch + delta) & 0xFFFF
                else:
                    addr = range_off + 2 * i + ro + 2 * (ch - start)
                    if addr + 2 > len(data):
                        continue
                    gid = struct.unpack_from(">H", data, addr)[0]
                    if gid:
                        gid = (gid + delta) & 0xFFFF
                if gid:
                    cps.add(ch)
        return cps
    if fmt == 6:
        if off + 10 > len(data):
            return None
        first = struct.unpack_from(">H", data, off + 6)[0]
        cnt = struct.unpack_from(">H", data, off + 8)[0]
        if off + 10 + 2 * cnt > len(data):
            return None
        for i in range(cnt):
            gid = struct.unpack_from(">H", data, off + 10 + 2 * i)[0]
            if gid:
                cps.add(first + i)
        return cps
    if fmt in (12, 13):
        if off + 16 > len(data):
            return None
        ng = struct.unpack_from(">I", data, off + 12)[0]
        p = off + 16
        if ng > 1_000_000 or p + 12 * ng > len(data):
            return None
        for _ in range(ng):
            s, e, gid = struct.unpack_from(">III", data, p)
            p += 12
            if s > e or e > 0x10FFFF:
                continue
            if fmt == 12:
                for ch in range(s, e + 1):
                    if gid + (ch - s):
                        cps.add(ch)
            elif gid:
                cps.update(range(s, e + 1))
        return cps
    return None


def parse_sfnt_cmap(font: bytes) -> Dict[str, Any]:
    if len(font) < 12:
        raise ValueError("sfnt too short (%d bytes)" % len(font))
    num_tables = struct.unpack_from(">H", font, 4)[0]
    if 12 + 16 * num_tables > len(font):
        raise ValueError("sfnt table directory out of bounds")
    tables: Dict[bytes, Tuple[int, int]] = {}
    for i in range(num_tables):
        tag, _checksum, off, length = struct.unpack_from(">4sIII", font, 12 + 16 * i)
        if off + length > len(font):
            raise ValueError("sfnt table %r out of bounds" % (tag,))
        tables[tag] = (off, length)
    if b"cmap" not in tables:
        raise ValueError("sfnt has no cmap table")
    cmap_off, cmap_len = tables[b"cmap"]
    if cmap_len < 4 or cmap_off + cmap_len > len(font):
        raise ValueError("cmap table truncated")
    num_sub = struct.unpack_from(">H", font, cmap_off + 2)[0]
    pairs: List[Tuple[int, int, int]] = []
    for i in range(num_sub):
        rec = cmap_off + 4 + 8 * i
        if rec + 8 > cmap_off + cmap_len:
            raise ValueError("cmap encoding record out of bounds")
        pid, eid, sub_off = struct.unpack_from(">HHI", font, rec)
        pairs.append((pid, eid, cmap_off + sub_off))

    parsed_by_offset: Dict[int, Optional[Tuple[int, set]]] = {}
    available: List[Dict[str, Any]] = []
    for pid, eid, off in pairs:
        if off in parsed_by_offset:
            res = parsed_by_offset[off]
        else:
            if off + 2 > len(font):
                res = None
            else:
                fmt = struct.unpack_from(">H", font, off)[0]
                cps = parse_cmap_subtable(font, off)
                res = (fmt, cps) if cps is not None else None
            parsed_by_offset[off] = res
        available.append(
            {
                "platform_id": pid,
                "encoding_id": eid,
                "format": res[0] if res is not None else (struct.unpack_from(">H", font, off)[0] if off + 2 <= len(font) else None),
                "parseable": res is not None,
            }
        )

    def choose(pid: int, eid: int) -> Optional[Tuple[int, int, int, int, set]]:
        for p, e, off in pairs:
            if p == pid and e == eid:
                res = parsed_by_offset.get(off)
                if res is not None and res[1]:
                    return pid, eid, res[0], off, res[1]
        return None

    selected = None
    for pid, eid in CMAP_PREFERENCE:
        selected = choose(pid, eid)
        if selected is not None:
            break
    if selected is None:
        for pid, eid, off in sorted(pairs, key=lambda x: (x[0], x[1], x[2])):
            res = parsed_by_offset.get(off)
            if res is not None and res[1]:
                selected = (pid, eid, res[0], off, res[1])
                break
    if selected is None:
        raise ValueError("no parseable non-empty cmap subtable")
    pid, eid, fmt, off, cps = selected
    return {
        "selected_subtable": {
            "platform_id": pid,
            "encoding_id": eid,
            "format": fmt,
            "offset": off,
        },
        "available_subtables": available,
        "codepoints": cps,
    }


def extract_font_bytes(pak: Any, entry: Any) -> Tuple[bytes, Dict[str, Any]]:
    res = pak.extract_entry(entry, verify_hash=True)
    if res.get("hash_ok") is not True:
        raise RuntimeError("PAK hash mismatch for font %s" % entry.normalized_path)
    meta = {
        "container": "pak",
        "pak_compression": entry.method,
        "pak_compressed_size": entry.compressed_size,
        "pak_uncompressed_size": entry.uncompressed_size,
        "pak_stored_sha1": res.get("stored_sha1"),
    }
    return res["data"], meta


def build_fonts_audit(
    original_root: Path,
    files: Dict[str, Path],
    oodle_dll: Path,
    font_map: Dict[str, Any],
    font_inventory: Optional[Dict[str, Any]],
    glyph_by_lang: Dict[str, List[int]],
    table_langs: List[str],
) -> Tuple[Dict[str, Any], Dict[str, Any]]:
    pak = dp.PakContainer(str(files["pak"]), str(oodle_dll))
    pak_entries = sorted(
        [e for e in pak.entries if e.normalized_path.lower().endswith((".ufont", ".ttf", ".otf"))],
        key=lambda e: e.normalized_path,
    )
    live: Dict[str, Dict[str, Any]] = {}

    for entry in pak_entries:
        payload, meta = extract_font_bytes(pak, entry)
        rel = entry.normalized_path
        rec = _font_record("pak:" + rel, "pak", rel, payload, meta)
        if rec["id"] in live:
            raise ValueError("duplicate font id %s" % rec["id"])
        live[rec["id"]] = rec

    # Loose font files in the original cache (outside PAK), e.g. the Steam
    # settings Roboto-Medium.ttf.
    loose_paths: List[Path] = []
    for p in sorted(original_root.rglob("*")):
        if p.is_file() and p.suffix.lower() in (".ufont", ".ttf", ".otf"):
            loose_paths.append(p)
    for p in loose_paths:
        rel = p.relative_to(original_root).as_posix()
        payload = p.read_bytes()
        meta = {"container": "loose"}
        rec = _font_record("loose:" + rel, "loose", rel, payload, meta)
        if rec["id"] in live:
            raise ValueError("duplicate font id %s" % rec["id"])
        live[rec["id"]] = rec

    if len(live) != EXPECTED_FONTS:
        raise ValueError("expected %d font files, found %d" % (EXPECTED_FONTS, len(live)))

    # Resolve composite font faces via b13 map.
    map_fonts = font_map.get("fonts")
    if not isinstance(map_fonts, dict):
        raise ValueError("font map lacks fonts section")
    faces = map_fonts.get("font_faces") or []
    face_to_file: Dict[str, str] = {}
    face_to_pak_file: Dict[str, str] = {}
    for face in faces:
        name = face.get("name")
        pf = face.get("pak_font_file")
        if not name or not pf:
            raise ValueError("face record missing name/pak_font_file")
        if name in face_to_file:
            raise ValueError("duplicate face name %s" % name)
        face_to_file[name] = pf
        face_to_pak_file[name] = "pak:" + pf

    cmap_by_id = {fid: rec["_codepoints"] for fid, rec in live.items()}
    cmap_by_container_path = {
        rec["container_path"]: cmap_by_id[fid] for fid, rec in live.items() if rec["source"] == "pak"
    }
    missing_face_files = sorted(
        name for name, pf in face_to_file.items() if pf not in cmap_by_container_path
    )
    if missing_face_files:
        raise ValueError("composite faces missing live font cmap: %r" % missing_face_files)
    cmap_by_face: Dict[str, set] = {
        name: cmap_by_container_path[pf] for name, pf in face_to_file.items()
    }

    composites_out: List[Dict[str, Any]] = []
    composites = map_fonts.get("composite_fonts") or []
    if len(composites) != 2:
        raise ValueError("expected 2 composite fonts in map, got %d" % len(composites))
    for comp in sorted(composites, key=lambda c: c["name"]):
        default_faces = _unique([e["font_face"] for e in comp["default_typeface"]])
        fallback_faces = _unique([e["font_face"] for e in comp["fallback_typeface"]])
        subtypes = []
        for st in sorted(comp["subtypefaces"], key=lambda s: s["order"]):
            faces_list = _unique([e["font_face"] for e in st["typeface_entries"]])
            for fn in faces_list:
                if fn not in cmap_by_face:
                    raise ValueError("composite %s subtype face missing: %s" % (comp["name"], fn))
            ranges = sorted(
                [(int(r["lower"]), int(r["upper"])) for r in st["character_ranges"]]
            )
            subtypes.append(
                {
                    "order": int(st["order"]),
                    "cultures": list(st.get("cultures") or []),
                    "faces": faces_list,
                    "ranges": [[lo, hi] for lo, hi in ranges],
                }
            )
        for fn in default_faces + fallback_faces:
            if fn not in cmap_by_face:
                raise ValueError("composite %s default/fallback face missing: %s" % (comp["name"], fn))
        all_faces = _unique(default_faces + fallback_faces + [f for st in subtypes for f in st["faces"]])
        per_lang = {}
        summary_counts = {
            "primary_face_missing_languages": 0,
            "primary_plus_default_fallback_missing_languages": 0,
            "all_faces_missing_languages": 0,
            "routed_unresolved_languages": 0,
            "routed_total_missing_glyphs": 0,
            "routed_total_inactive_only_glyphs": 0,
            "routed_total_fallback_required_glyphs": 0,
        }
        for lang in sorted(table_langs):
            req = [int(c) for c in glyph_by_lang.get(lang, [])]
            req_set = set(req)
            matching = [st for st in subtypes if any(c.lower() == lang.lower() for c in st["cultures"])]
            if matching:
                primary_faces = _unique([f for st in matching for f in st["faces"]])
            else:
                primary_faces = list(default_faces)
            cmap_primary = _cmap_union(primary_faces, cmap_by_face)
            missing_primary = req_set - cmap_primary
            cmap_pdf = cmap_primary | _cmap_union(default_faces, cmap_by_face) | _cmap_union(fallback_faces, cmap_by_face)
            missing_pdf = req_set - cmap_pdf
            cmap_all = _cmap_union(all_faces, cmap_by_face)
            missing_all = req_set - cmap_all

            cmap_default = _cmap_union(default_faces, cmap_by_face)
            cmap_fallback = _cmap_union(fallback_faces, cmap_by_face)
            resolved_counts = {k: 0 for k in ROUTED_CATEGORIES}
            fallback_resolved: List[int] = []
            inactive_only: List[int] = []
            missing_all_list: List[int] = []
            for cp in req:
                selected_faces: Optional[List[str]] = None
                stage: Optional[str] = None
                for st in subtypes:
                    if any(c.lower() == lang.lower() for c in st["cultures"]) and _cp_in_ranges(cp, st["ranges"]):
                        selected_faces = st["faces"]
                        stage = "culture_range_subtype"
                        break
                if selected_faces is None:
                    for st in subtypes:
                        if not st["cultures"] and _cp_in_ranges(cp, st["ranges"]):
                            selected_faces = st["faces"]
                            stage = "shared_range_subtype"
                            break
                if selected_faces is None:
                    selected_faces = default_faces
                    stage = "default_typeface"
                if cp in _cmap_union(selected_faces, cmap_by_face):
                    resolved_counts[stage] += 1
                elif cp in cmap_fallback:
                    resolved_counts["fallback_typeface"] += 1
                    fallback_resolved.append(cp)
                elif cp in cmap_all:
                    resolved_counts["inactive_subtype_only"] += 1
                    inactive_only.append(cp)
                else:
                    resolved_counts["missing_from_all_faces"] += 1
                    missing_all_list.append(cp)

            if resolved_counts["missing_from_all_faces"] == 0 and resolved_counts["inactive_subtype_only"] == 0:
                # Routed model resolves every required glyph from active faces/fallback.
                pass
            entry = {
                "required_codepoint_count": len(req),
                "required_codepoint_sha256": codepoints_sha256(req),
                "single_primary_face": {
                    "faces": primary_faces,
                    "culture_subtype_matched": bool(matching),
                    "covered_codepoint_count": len(req) - len(missing_primary),
                    "missing_count": len(missing_primary),
                    "missing_ranges": compress_codepoints(missing_primary),
                },
                "culture_default_fallback_union": {
                    "faces": primary_faces + [f for f in _unique(default_faces + fallback_faces) if f not in primary_faces],
                    "covered_codepoint_count": len(req) - len(missing_pdf),
                    "missing_count": len(missing_pdf),
                    "missing_ranges": compress_codepoints(missing_pdf),
                },
                "all_composite_faces_union": {
                    "faces": all_faces,
                    "covered_codepoint_count": len(req) - len(missing_all),
                    "missing_count": len(missing_all),
                    "missing_ranges": compress_codepoints(missing_all),
                },
                "routed": {
                    "resolved_counts": resolved_counts,
                    "fallback_resolved_count": len(fallback_resolved),
                    "fallback_resolved_ranges": compress_codepoints(fallback_resolved),
                    "inactive_subtype_only_count": len(inactive_only),
                    "inactive_subtype_only_ranges": compress_codepoints(inactive_only),
                    "missing_from_all_faces_count": len(missing_all_list),
                    "missing_from_all_faces_ranges": compress_codepoints(missing_all_list),
                },
            }
            per_lang[lang] = entry
            if missing_primary:
                summary_counts["primary_face_missing_languages"] += 1
            if missing_pdf:
                summary_counts["primary_plus_default_fallback_missing_languages"] += 1
            if missing_all:
                summary_counts["all_faces_missing_languages"] += 1
            if missing_all_list or inactive_only:
                summary_counts["routed_unresolved_languages"] += 1
            summary_counts["routed_total_missing_glyphs"] += len(missing_all_list)
            summary_counts["routed_total_inactive_only_glyphs"] += len(inactive_only)
            summary_counts["routed_total_fallback_required_glyphs"] += len(fallback_resolved)
        composites_out.append(
            {
                "name": comp["name"],
                "asset_path": comp.get("asset_path"),
                "source_file": comp.get("source_file"),
                "default_faces": default_faces,
                "fallback_faces": fallback_faces,
                "subtypes": subtypes,
                "all_faces": all_faces,
                "range_bound_types": comp.get("range_bound_types"),
                "models": {
                    "single_primary_face": (
                        "Use the face(s) of subtypefaces whose cultures include the language, "
                        "else the default typeface; ignores ranges and fallback faces."
                    ),
                    "culture_default_fallback_union": (
                        "Union of single primary face(s) + default typeface + fallback typeface."
                    ),
                    "all_composite_faces_union": (
                        "Union of every face referenced by the composite font (default, fallback, all subtypes)."
                    ),
                    "routed": (
                        "For each required non-control codepoint in ascending order: first "
                        "culture-matched subtype whose inclusive CharacterRanges contains it -> "
                        "first culture-less subtype whose range contains it -> default typeface; "
                        "if that face lacks the glyph, try fallback typeface; if still missing, "
                        "mark inactive_subtype_only when another subtype face covers it, else "
                        "missing_from_all_faces. This is an explicit routing model derived from "
                        "the decoded composite fields; it is not an execution of UE5's font cache."
                    ),
                },
                "per_language": per_lang,
                "summary": summary_counts,
            }
        )

    # Compare against e02 font inventory (all 48 fonts).
    inv_cross: Dict[str, Any] = {
        "available": font_inventory is not None,
        "expected_fonts": EXPECTED_FONTS,
        "live_fonts": len(live),
        "matched_fonts": 0,
        "mismatches": [],
    }
    if font_inventory is not None:
        inv_fonts = font_inventory.get("fonts") or []
        inv_by_id = {f["id"]: f for f in inv_fonts}
        if len(inv_by_id) != len(inv_fonts):
            raise ValueError("duplicate ids in font_inventory")
        missing_in_live = sorted(set(inv_by_id) - set(live))
        extra_in_live = sorted(set(live) - set(inv_by_id))
        mismatches: List[Dict[str, Any]] = []
        for fid in sorted(set(inv_by_id) & set(live)):
            inv = inv_by_id[fid]
            rec = live[fid]
            fields = {
                "payload_sha256": (rec["sha256"]["extracted_payload"], inv["sha256"]["extracted_payload"]),
                "font_data_sha256": (rec["sha256"]["font_data"], inv["sha256"]["font_data"]),
                "cmap_codepoint_count": (rec["cmap"]["codepoint_count"], inv["glyph_coverage"]["total_cmap_codepoints"]),
                "payload_bytes": (rec["payload_bytes"], inv["payload_bytes"]),
                "font_bytes": (rec["font_bytes"], inv["font_bytes"]),
            }
            for fname, (a, b) in fields.items():
                if a != b:
                    mismatches.append({"id": fid, "field": fname, "live": a, "inventory": b})
        for fid in missing_in_live:
            mismatches.append({"id": fid, "field": "presence", "live": None, "inventory": "present"})
        for fid in extra_in_live:
            mismatches.append({"id": fid, "field": "presence", "live": "present", "inventory": None})
        if len(inv_by_id) == EXPECTED_FONTS and not mismatches:
            inv_cross["matched_fonts"] = len(live)
        inv_cross["mismatches"] = mismatches
    if inv_cross["available"] and inv_cross["mismatches"]:
        raise ValueError("font inventory cross-check failed: %r" % inv_cross["mismatches"][:3])

    # PAK font-file index vs b13 map (50 files: 47 fonts + 3 .tps metadata).
    map_pak_files = (map_fonts.get("pak_font_files") or {}).get("files") or []
    map_pak_paths = {x["path"]: x for x in map_pak_files}
    live_pak_font_paths = {rec["container_path"] for rec in live.values() if rec["source"] == "pak"}
    map_tps = {p for p, x in map_pak_paths.items() if x.get("extension") == ".tps"}
    map_font_paths = set(map_pak_paths) - map_tps
    if live_pak_font_paths != map_font_paths:
        raise ValueError(
            "PAK font file set mismatch vs map: missing=%r extra=%r"
            % (sorted(map_font_paths - live_pak_font_paths), sorted(live_pak_font_paths - map_font_paths))
        )
    for p in sorted(map_tps):
        try:
            pak.find_entry_by_path(p)
        except Exception as exc:
            raise ValueError("map .tps entry missing from PAK: %s (%s)" % (p, exc)) from exc

    # Drop private _codepoints before JSON serialization.
    fonts_list = []
    for fid in sorted(live):
        rec = dict(live[fid])
        rec.pop("_codepoints", None)
        rec["sha256"] = dict(rec["sha256"])
        fonts_list.append(rec)

    fonts_by_source = collections.Counter(r["source"] for r in fonts_list)
    fonts_by_ext = collections.Counter(Path(r["container_path"]).suffix.lower() for r in fonts_list)
    cmap_formats = collections.Counter(r["cmap"]["selected_subtable"]["format"] for r in fonts_list)
    audit = {
        "schema": SCHEMA_FONTS,
        "task": TASK_ID,
        "scope": "All 48 font files (32 PAK .ufont, 15 PAK .ttf, 1 loose .ttf) + 2 composite game fonts",
        "method": {
            "font_discovery": "all PAK entries ending .ufont/.ttf/.otf + loose font files under original_root",
            "ufont_extraction": "int32 little-endian length N at offset 0; sfnt font bytes are payload[4:4+N]; trailing PreprocessedFontGeometries ignored",
            "cmap_parsing": "sfnt table directory -> cmap; choose first parseable subtable in preference order (3,10),(0,6),(0,4),(3,1),(0,3),(0,2),(0,1),(0,0), else first parseable sorted; formats 0/4/6/12/13",
            "composite_routing": "Composite defaults, fallback typeface, subtype cultures and inclusive character ranges are read from analysis/text/localization_map.json (decoded by b13 FontProbe); glyph coverage is evaluated against live-parsed cmap tables",
            "glyph_requirement": "all non-control codepoints appearing in each language's 1,447 values; newline U+000A excluded from glyph requirement and tracked separately",
            "codepoints_sha256": "SHA-256 of comma-separated uppercase hex codepoints in ascending order",
        },
        "inputs": {
            "pak": files["pak"].name,
            "font_map": "analysis/text/localization_map.json",
            "font_inventory": "analysis/fonts/font_inventory.json" if font_inventory is not None else None,
        },
        "fonts": fonts_list,
        "fonts_summary": {
            "total": len(fonts_list),
            "by_source": sorted_counts(fonts_by_source),
            "by_extension": sorted_counts(fonts_by_ext),
            "cmap_selected_format_counts": {str(k): v for k, v in sorted(cmap_formats.items())},
            "all_cmaps_parsed": True,
            "total_glyph_codepoints_sum": sum(r["cmap"]["codepoint_count"] for r in fonts_list),
        },
        "composite_fonts": composites_out,
        "face_resolution": {
            "faces": len(face_to_file),
            "resolved": len(face_to_file) - len(missing_face_files),
            "missing": missing_face_files,
            "faces_by_file": {name: face_to_file[name] for name in sorted(face_to_file)},
        },
        "font_inventory_crosscheck": inv_cross,
        "font_map_crosscheck": {
            "pak_font_entries_in_map": len(map_pak_paths),
            "pak_font_entries_live": len(live_pak_font_paths),
            "pak_metadata_tps_in_map": sorted(map_tps),
            "all_map_font_entries_present_in_pak": True,
        },
        "newline_control_note": (
            "Newline U+000A is excluded from glyph requirements; it is a layout control character. "
            "Composite faces' cmaps are not required to map U+000A. Counts of LF per language are in unicode_audit.json."
        ),
    }
    return audit, {fid: rec for fid, rec in live.items()}


def _unique(items: Iterable[str]) -> List[str]:
    out: List[str] = []
    seen = set()
    for x in items:
        if x not in seen:
            seen.add(x)
            out.append(x)
    return out


def _cmap_union(faces: Iterable[str], cmap_by_container_path: Dict[str, set]) -> set:
    out: set = set()
    for f in faces:
        out |= cmap_by_container_path[f]
    return out


def _cp_in_ranges(cp: int, ranges: Sequence[Sequence[int]]) -> bool:
    for lo, hi in ranges:
        if lo <= cp <= hi:
            return True
    return False


def _font_record(
    fid: str, source: str, container_path: str, payload: bytes, meta: Dict[str, Any]
) -> Dict[str, Any]:
    suffix = Path(container_path).suffix.lower()
    payload_sha = sha256_bytes(payload)
    if suffix == ".ufont":
        if len(payload) < 4:
            raise ValueError("%s: .ufont payload shorter than 4 bytes" % fid)
        declared = struct.unpack_from("<i", payload, 0)[0]
        if declared <= 0 or 4 + declared > len(payload):
            raise ValueError(
                "%s: invalid .ufont declared sfnt length %d for payload %d" % (fid, declared, len(payload))
            )
        font_bytes = payload[4 : 4 + declared]
        wrapper = {
            "declared_sfnt_length": declared,
            "payload_bytes_after_prefix": len(payload) - 4,
            "trailing_preprocessed_geometry_bytes": len(payload) - 4 - declared,
        }
    elif suffix in (".ttf", ".otf"):
        font_bytes = payload
        wrapper = None
    else:
        raise ValueError("%s: unsupported font extension %s" % (fid, suffix))
    font_sha = sha256_bytes(font_bytes)
    cmap_info = parse_sfnt_cmap(font_bytes)
    cps = cmap_info.pop("codepoints")
    cmap = {
        "selected_subtable": cmap_info["selected_subtable"],
        "available_subtables": cmap_info["available_subtables"],
        "codepoint_count": len(cps),
        "non_bmp_codepoint_count": sum(1 for c in cps if c > 0xFFFF),
        "min_codepoint": ("U+%04X" % min(cps)) if cps else None,
        "max_codepoint": ("U+%04X" % max(cps)) if cps else None,
        "codepoints_sha256": codepoints_sha256(cps),
        "ranges": compress_codepoints(cps),
    }
    rec: Dict[str, Any] = {
        "id": fid,
        "source": source,
        "container_path": container_path,
        "file_name": Path(container_path).name,
        "extension": suffix,
        "payload_bytes": len(payload),
        "font_bytes": len(font_bytes),
        "sha256": {
            "extracted_payload": payload_sha,
            "font_data": font_sha,
        },
        "wrapper": wrapper,
        "cmap": cmap,
        "_codepoints": cps,
    }
    rec.update(meta)
    return rec


# ---------------------------------------------------------------------------
# LocRes / LocMeta comparison (no localized values committed)
# ---------------------------------------------------------------------------


def _read_locres_fstring(data: bytes, pos: int, stats: collections.Counter) -> Tuple[str, int]:
    if pos < 0 or pos + 4 > len(data):
        raise ValueError("locres FString length out of bounds at 0x%X" % pos)
    n = struct.unpack_from("<i", data, pos)[0]
    pos += 4
    if n == 0:
        stats["empty_strings"] += 1
        return "", pos
    if n > 0:
        end = pos + n
        if end > len(data):
            raise ValueError("locres UTF-8 FString out of bounds at 0x%X" % (pos - 4))
        raw = data[pos:end]
        pos = end
        stats["utf8_fstrings"] += 1
        if raw.endswith(b"\x00"):
            raw = raw[:-1]
        else:
            stats["strings_without_terminator"] += 1
        return raw.decode("utf-8", "strict"), pos
    units = -n
    nbytes = units * 2
    end = pos + nbytes
    if end > len(data):
        raise ValueError("locres UTF-16 FString out of bounds at 0x%X" % (pos - 4))
    raw = data[pos:end]
    pos = end
    stats["utf16_fstrings"] += 1
    if raw.endswith(b"\x00\x00"):
        raw = raw[:-2]
    else:
        stats["strings_without_terminator"] += 1
    return raw.decode("utf-16-le", "strict"), pos


def parse_locres_detailed(data: bytes) -> Dict[str, Any]:
    if len(data) < 17:
        raise ValueError("locres too short (%d bytes)" % len(data))
    issues: List[str] = []
    if data[:16] == li.LOCRES_MAGIC:
        version = data[16]
        pos = 17
    else:
        version = 0
        pos = 0
    if version not in li.LOCRES_VERSION_NAMES:
        raise ValueError("unsupported locres version %d" % version)
    stats: collections.Counter = collections.Counter()
    strings: List[str] = []
    string_lut_count = 0
    str_offset: Optional[int] = None
    lut_end: Optional[int] = None
    if version >= 1:
        if pos + 8 > len(data):
            raise ValueError("truncated locres string LUT offset")
        str_offset = struct.unpack_from("<q", data, pos)[0]
        pos += 8
        if str_offset != -1:
            if str_offset < 0 or str_offset > len(data) - 4:
                raise ValueError("invalid locres string LUT offset %d" % str_offset)
            p = str_offset
            count = struct.unpack_from("<i", data, p)[0]
            p += 4
            if count < 0 or count > 5_000_000:
                raise ValueError("invalid locres string LUT count %d" % count)
            for _ in range(count):
                s, p = _read_locres_fstring(data, p, stats)
                if version >= 2:
                    if p + 4 > len(data):
                        raise ValueError("truncated locres string LUT refcount")
                    p += 4
                strings.append(s)
            string_lut_count = count
            lut_end = p
            stats["lut_strings"] = count

    entries_count_field: Optional[int] = None
    if version >= 2:
        entries_count_field = struct.unpack_from("<I", data, pos)[0]
        pos += 4
    ns_count = struct.unpack_from("<I", data, pos)[0]
    pos += 4
    if ns_count > 1_000_000:
        raise ValueError("invalid locres namespace count %d" % ns_count)

    namespaces: List[str] = []
    ns_seen: set = set()
    raw_keys: set = set()
    qualified_keys: set = set()
    entry_count = 0
    empty_values = 0
    duplicate_qualified_keys = 0
    total_chars = 0
    nonascii_values = 0
    nonascii_chars = 0
    non_bmp_occ = 0
    non_bmp_unique: set = set()
    max_cp = 0
    control_counts: collections.Counter = collections.Counter()
    replacement_occ = 0

    for _ in range(ns_count):
        if version >= 2:
            pos += 4
        ns, pos = _read_locres_fstring(data, pos, stats)
        if ns in ns_seen:
            issues.append("duplicate namespace %r" % ns)
        ns_seen.add(ns)
        namespaces.append(ns)
        if pos + 4 > len(data):
            raise ValueError("truncated key count")
        key_count = struct.unpack_from("<I", data, pos)[0]
        pos += 4
        if key_count > 10_000_000:
            raise ValueError("invalid key count %d" % key_count)
        for _ in range(key_count):
            if version >= 2:
                pos += 4
            key, pos = _read_locres_fstring(data, pos, stats)
            if pos + 4 > len(data):
                raise ValueError("truncated source hash")
            pos += 4
            if version >= 1:
                if pos + 4 > len(data):
                    raise ValueError("truncated string index")
                idx = struct.unpack_from("<i", data, pos)[0]
                pos += 4
                if not (0 <= idx < len(strings)):
                    issues.append("invalid string index %d for %r:%r" % (idx, ns, key))
                    value = ""
                else:
                    value = strings[idx]
            else:
                value, pos = _read_locres_fstring(data, pos, stats)
            entry_count += 1
            raw_keys.add(key)
            qk = (ns, key)
            if qk in qualified_keys:
                duplicate_qualified_keys += 1
                issues.append("duplicate key %r in namespace %r" % (key, ns))
            qualified_keys.add(qk)
            if value == "":
                empty_values += 1
                continue
            total_chars += len(value)
            has_nonascii = False
            for ch in value:
                cp = ord(ch)
                if cp > max_cp:
                    max_cp = cp
                if cp >= 128:
                    nonascii_chars += 1
                    has_nonascii = True
                if cp > 0xFFFF:
                    non_bmp_occ += 1
                    non_bmp_unique.add(cp)
                cat = unicodedata.category(ch)
                if cat == "Cc":
                    control_counts["U+%04X" % cp] += 1
                elif cat.startswith("C"):
                    control_counts["U+%04X(%s)" % (cp, cat)] += 1
                if ch == "\ufffd":
                    replacement_occ += 1
            if has_nonascii:
                nonascii_values += 1

    if version >= 2 and entries_count_field != entry_count:
        issues.append("entries_count_field %r != parsed %d" % (entries_count_field, entry_count))
    if version >= 1:
        if str_offset != -1:
            if pos != str_offset:
                issues.append("namespace section ends at %d, expected string LUT offset %d" % (pos, str_offset))
            if lut_end != len(data):
                issues.append("string LUT ends at %r, file size %d" % (lut_end, len(data)))
        elif pos != len(data):
            issues.append("parsed %d bytes, file size %d" % (pos, len(data)))
    elif pos != len(data):
        issues.append("parsed %d bytes, file size %d" % (pos, len(data)))

    return {
        "version": version,
        "version_name": li.LOCRES_VERSION_NAMES[version],
        "entries_count_field": entries_count_field,
        "entry_count": entry_count,
        "namespace_count": len(namespaces),
        "namespaces": namespaces,
        "raw_keys": raw_keys,
        "qualified_keys": qualified_keys,
        "duplicate_qualified_keys": duplicate_qualified_keys,
        "empty_value_count": empty_values,
        "string_lut_count": string_lut_count,
        "total_chars": total_chars,
        "nonascii_values": nonascii_values,
        "nonascii_chars": nonascii_chars,
        "non_bmp_char_occurrences": non_bmp_occ,
        "non_bmp_unique_codepoints": len(non_bmp_unique),
        "max_codepoint": ("U+%04X" % max_cp) if max_cp else None,
        "control_chars": sorted_counts(control_counts),
        "replacement_char_occurrences": replacement_occ,
        "encoding_stats": dict(sorted(stats.items())),
        "issues": issues,
        "valid": not issues,
    }


def build_locres_comparison(
    files: Dict[str, Path],
    oodle_dll: Path,
    table_keys: set,
    table_namespaces: set,
    table_languages: List[str],
    text_catalog: Optional[Dict[str, Any]],
) -> Tuple[Dict[str, Any], Dict[str, Any]]:
    pak = dp.PakContainer(str(files["pak"]), str(oodle_dll))
    loc_entries = sorted(
        [e for e in pak.entries if e.normalized_path.endswith((".locres", ".locmeta"))],
        key=lambda e: e.normalized_path,
    )
    locres_entries = [e for e in loc_entries if e.normalized_path.endswith(".locres")]
    locmeta_entries = [e for e in loc_entries if e.normalized_path.endswith(".locmeta")]
    if len(locres_entries) != EXPECTED_LOCRES_FILES:
        raise ValueError("expected %d locres files, found %d" % (EXPECTED_LOCRES_FILES, len(locres_entries)))
    if len(locmeta_entries) != EXPECTED_LOCMETA_FILES:
        raise ValueError("expected %d locmeta files, found %d" % (EXPECTED_LOCMETA_FILES, len(locmeta_entries)))

    files_out: List[Dict[str, Any]] = []
    all_locres_raw_keys: set = set()
    all_locres_namespaces: set = set()
    by_resource: Dict[str, Dict[str, Any]] = {}
    by_culture: Dict[str, Dict[str, Any]] = {}
    version_counts: collections.Counter = collections.Counter()
    compression_counts: collections.Counter = collections.Counter()
    all_ctrl: collections.Counter = collections.Counter()

    for entry in locres_entries:
        path = entry.normalized_path
        parts = path.split("/")
        if len(parts) < 4:
            raise ValueError("unexpected locres path layout %r" % path)
        file_name = parts[-1]
        culture_raw = parts[-2]
        resource = parts[-3]
        culture = canonical_language(culture_raw)
        res = pak.extract_entry(entry, verify_hash=True)
        if res.get("hash_ok") is not True:
            raise RuntimeError("PAK hash mismatch for locres %s" % path)
        data = res["data"]
        parsed = parse_locres_detailed(data)
        if not parsed["valid"]:
            raise ValueError("%s: locres structural issues %r" % (path, parsed["issues"]))
        all_locres_raw_keys |= parsed["raw_keys"]
        all_locres_namespaces |= set(parsed["namespaces"])
        version_counts[parsed["version"]] += 1
        compression_counts[entry.method] += 1
        for k, v in parsed["control_chars"].items():
            all_ctrl[k] += v
        rec = {
            "path": path,
            "resource": resource,
            "owner": resource,
            "culture": culture,
            "culture_raw": culture_raw,
            "version": parsed["version"],
            "version_name": parsed["version_name"],
            "entries_count_field": parsed["entries_count_field"],
            "entry_count": parsed["entry_count"],
            "namespace_count": parsed["namespace_count"],
            "duplicate_qualified_keys": parsed["duplicate_qualified_keys"],
            "unique_raw_keys": len(parsed["raw_keys"]),
            "string_lut_count": parsed["string_lut_count"],
            "empty_value_count": parsed["empty_value_count"],
            "total_characters": parsed["total_chars"],
            "non_ascii_value_count": parsed["nonascii_values"],
            "non_ascii_char_count": parsed["nonascii_chars"],
            "non_bmp_char_occurrences": parsed["non_bmp_char_occurrences"],
            "non_bmp_unique_codepoint_count": parsed["non_bmp_unique_codepoints"],
            "max_codepoint": parsed["max_codepoint"],
            "control_chars": parsed["control_chars"],
            "replacement_char_occurrences": parsed["replacement_char_occurrences"],
            "encoding_stats": parsed["encoding_stats"],
            "issues": parsed["issues"],
            "valid": parsed["valid"],
            "sha256": sha256_bytes(data),
            "stored_sha1": res.get("stored_sha1"),
            "hash_ok": True,
            "pak_compression": entry.method,
            "compressed_size": entry.compressed_size,
            "uncompressed_size": entry.uncompressed_size,
        }
        files_out.append(rec)

        bres = by_resource.setdefault(
            resource,
            {
                "resource": resource,
                "owner": resource,
                "locres_file_count": 0,
                "cultures": [],
                "versions": set(),
                "entry_count": 0,
                "namespace_count_sum": 0,
                "string_lut_count": 0,
                "total_characters": 0,
                "non_ascii_values": 0,
                "compression_methods": set(),
                "locmeta": None,
            },
        )
        bres["locres_file_count"] += 1
        bres["cultures"].append(culture)
        bres["versions"].add(parsed["version"])
        bres["entry_count"] += parsed["entry_count"]
        bres["namespace_count_sum"] += parsed["namespace_count"]
        bres["string_lut_count"] += parsed["string_lut_count"]
        bres["total_characters"] += parsed["total_chars"]
        bres["non_ascii_values"] += parsed["nonascii_values"]
        bres["compression_methods"].add(entry.method)

        bc = by_culture.setdefault(
            culture,
            {
                "culture": culture,
                "locres_file_count": 0,
                "resources": [],
                "entry_count": 0,
                "total_characters": 0,
            },
        )
        bc["locres_file_count"] += 1
        bc["resources"].append(resource)
        bc["entry_count"] += parsed["entry_count"]
        bc["total_characters"] += parsed["total_chars"]

    # LocMeta resources.
    locmeta_out: List[Dict[str, Any]] = []
    for entry in locmeta_entries:
        path = entry.normalized_path
        parts = path.split("/")
        # Path layout: <Root>/Content/Localization/<Resource>/<Resource>.locmeta
        # (locres files add a <culture>/ directory, so the resource directory is
        # parts[-2] for both kinds of resource).
        resource = parts[-2] if len(parts) >= 4 else ""
        res = pak.extract_entry(entry, verify_hash=True)
        if res.get("hash_ok") is not True:
            raise RuntimeError("PAK hash mismatch for locmeta %s" % path)
        data = res["data"]
        parsed = li.parse_locmeta(data)
        if not parsed["valid"]:
            raise ValueError("%s: locmeta issues %r" % (path, parsed["issues"]))
        lm = {
            "path": path,
            "resource": resource,
            "version": parsed["version"],
            "version_name": parsed["version_name"],
            "native_culture": parsed["native_culture"],
            "native_locres": parsed["native_locres"],
            "compiled_cultures": parsed["compiled_cultures"],
            "compiled_cultures_present": parsed["compiled_cultures_present"],
            "is_ugc": parsed["is_ugc"],
            "parsed_bytes": parsed["parsed_bytes"],
            "trailing_zero_padding_bytes": parsed["trailing_zero_padding_bytes"],
            "file_size": parsed["file_size"],
            "valid": parsed["valid"],
            "issues": parsed["issues"],
            "sha256": sha256_bytes(data),
            "pak_compression": entry.method,
            "compressed_size": entry.compressed_size,
            "uncompressed_size": entry.uncompressed_size,
        }
        locmeta_out.append(lm)
        if resource in by_resource:
            by_resource[resource]["locmeta"] = lm

    locres_cultures = sorted(by_culture)
    game_language_set = set(table_languages)
    missing_game_languages = sorted(game_language_set - set(locres_cultures))
    extra_cultures = sorted(set(locres_cultures) - game_language_set)

    language_coverage: Dict[str, Any] = {}
    for lang in sorted(table_languages):
        res_list = sorted(by_culture.get(lang, {}).get("resources", []))
        language_coverage[lang] = {
            "locres_present": lang in by_culture,
            "locres_file_count": by_culture.get(lang, {}).get("locres_file_count", 0),
            "engine_locres_present": "Engine" in res_list,
            "plugin_locres_resources": [r for r in res_list if r != "Engine"],
            "plugin_locres_present": any(r != "Engine" for r in res_list),
        }

    engine_meta = next((m for m in locmeta_out if m["resource"] == "Engine"), None)
    engine_compiled = engine_meta["compiled_cultures"] if engine_meta else []
    compiled_without_locres = sorted(set(engine_compiled) - set(by_culture))
    engine_locres_without_compiled = sorted(
        set(c for c in by_culture if "Engine" in by_culture[c]["resources"]) - set(engine_compiled)
    )

    overlap_keys = sorted(table_keys & all_locres_raw_keys)
    overlap_namespaces = sorted(table_namespaces & all_locres_namespaces)

    by_resource_out = {}
    for res_name in sorted(by_resource):
        r = dict(by_resource[res_name])
        r["cultures"] = sorted(r["cultures"])
        r["versions"] = sorted(r["versions"])
        r["compression_methods"] = sorted(r["compression_methods"])
        r["plugin"] = res_name != "Engine"
        by_resource_out[res_name] = r
    by_culture_out = {}
    for c in sorted(by_culture):
        x = dict(by_culture[c])
        x["resources"] = sorted(x["resources"])
        by_culture_out[c] = x

    total_entries = sum(f["entry_count"] for f in files_out)
    total_lut = sum(f["string_lut_count"] for f in files_out)
    total_chars = sum(f["total_characters"] for f in files_out)
    total_ns_sum = sum(f["namespace_count"] for f in files_out)
    if total_entries != EXPECTED_LOCRES_ENTRIES:
        raise ValueError("expected %d locres entries, parsed %d" % (EXPECTED_LOCRES_ENTRIES, total_entries))

    comparison = {
        "schema": SCHEMA_LOCRES,
        "task": TASK_ID,
        "scope": "Engine + plugin .locres/.locmeta resources in the main PAK; counts/encoding/overlap only, no localized values stored",
        "values_committed": False,
        "locres_totals": {
            "file_count": len(files_out),
            "engine_file_count": sum(1 for f in files_out if f["resource"] == "Engine"),
            "plugin_file_count": sum(1 for f in files_out if f["resource"] != "Engine"),
            "entry_count": total_entries,
            "namespace_count_sum": total_ns_sum,
            "string_lut_count": total_lut,
            "unique_raw_key_count": len(all_locres_raw_keys),
            "unique_namespace_count": len(all_locres_namespaces),
            "total_characters": total_chars,
            "non_ascii_value_count": sum(f["non_ascii_value_count"] for f in files_out),
            "non_ascii_char_count": sum(f["non_ascii_char_count"] for f in files_out),
            "non_bmp_char_occurrences": sum(f["non_bmp_char_occurrences"] for f in files_out),
            "empty_value_count": sum(f["empty_value_count"] for f in files_out),
            "duplicate_qualified_keys": sum(f["duplicate_qualified_keys"] for f in files_out),
            "version_counts": {str(k): v for k, v in sorted(version_counts.items())},
            "pak_compression_counts": sorted_counts(compression_counts),
            "control_chars": sorted_counts(all_ctrl),
            "all_valid": all(f["valid"] for f in files_out),
        },
        "locres_cultures": locres_cultures,
        "language_coverage": language_coverage,
        "missing_game_languages_in_locres": missing_game_languages,
        "extra_cultures_not_in_game_languages": extra_cultures,
        "engines_compiled_cultures": {
            "engine_locmeta_compiled_cultures": engine_compiled,
            "compiled_without_locres": compiled_without_locres,
            "engine_locres_without_compiled": engine_locres_without_compiled,
        },
        "by_resource": by_resource_out,
        "by_culture": by_culture_out,
        "overlap_with_text_tables": {
            "table_key_count": len(table_keys),
            "table_namespace_count": len(table_namespaces),
            "locres_unique_raw_key_count": len(all_locres_raw_keys),
            "locres_unique_namespace_count": len(all_locres_namespaces),
            "overlap_key_count": len(overlap_keys),
            "overlap_keys": overlap_keys[:20],
            "overlap_namespace_count": len(overlap_namespaces),
            "overlap_namespaces": overlap_namespaces[:20],
            "conclusion": (
                "No Engine/plugin locres key or namespace overlaps the 17 game DataTable keys/namespaces; "
                "locres resources are separate engine/plugin boilerplate and are not a second copy of game text."
            ),
        },
        "locres_files": files_out,
        "locmeta": {
            "file_count": len(locmeta_out),
            "files": locmeta_out,
            "summary": (
                "Engine.locmeta compiled cultures without a matching Engine .locres: %s; "
                "Engine .locres cultures missing from Engine.locmeta compiled cultures: %s; "
                "plugin .locmeta files without compiled culture lists: %d."
                % (
                    ",".join(compiled_without_locres) or "none",
                    ",".join(engine_locres_without_compiled) or "none",
                    sum(
                        1
                        for m in locmeta_out
                        if m["resource"] != "Engine" and not m["compiled_cultures_present"]
                    ),
                )
            ),
        },
        "limitations": [
            "No .locres/.locmeta values are stored in this repository; only counts, encodings, hashes and structural checks.",
            "Every .locres file's stored SHA-1 was verified by PAK extraction (hash_ok=true).",
            "Strict UTF-8 / UTF-16LE decoding succeeded for all locres strings; string tables are FString with NUL terminators.",
        ],
    }

    # Cross-check catalog locres/locmeta facts.
    if text_catalog is not None:
        cat = text_catalog
        cat_locres = cat.get("locres") or {}
        cat_locmeta = cat.get("locmeta") or {}
        mismatches: List[Dict[str, Any]] = []
        checks = [
            ("file_count", cat_locres.get("file_count"), len(files_out)),
            ("total_entries", cat_locres.get("total_entries"), total_entries),
            ("total_string_array_entries", cat_locres.get("total_string_array_entries"), total_lut),
            ("languages", sorted(cat_locres.get("languages") or []), locres_cultures),
        ]
        for field, a, b in checks:
            if a != b:
                mismatches.append({"field": "locres." + field, "catalog": a, "live": b})
        cat_files = {f["path"]: f for f in (cat_locres.get("files") or [])}
        live_files = {f["path"]: f for f in files_out}
        if set(cat_files) != set(live_files):
            mismatches.append(
                {
                    "field": "locres.files",
                    "catalog_only": sorted(set(cat_files) - set(live_files)),
                    "live_only": sorted(set(live_files) - set(cat_files)),
                }
            )
        for path in sorted(set(cat_files) & set(live_files)):
            cf = cat_files[path]
            lf = live_files[path]
            for cf_name, lf_name in [
                ("entries", "entry_count"),
                ("namespaces", "namespace_count"),
                ("string_array_count", "string_lut_count"),
                ("version", "version"),
                ("language", "culture"),
                ("owner", "owner"),
                ("sha256", "sha256"),
                ("compressed_size", "compressed_size"),
                ("uncompressed_size", "uncompressed_size"),
            ]:
                if cf.get(cf_name) != lf.get(lf_name):
                    mismatches.append(
                        {"field": "locres.files[%s].%s" % (path, cf_name), "catalog": cf.get(cf_name), "live": lf.get(lf_name)}
                    )
                if len(mismatches) > 50:
                    break
            if len(mismatches) > 50:
                break
        cat_lm_files = {f["path"]: f for f in (cat_locmeta.get("files") or [])}
        live_lm_files = {f["path"]: f for f in locmeta_out}
        if sorted(cat_lm_files) != sorted(live_lm_files):
            mismatches.append(
                {
                    "field": "locmeta.files",
                    "catalog": sorted(cat_lm_files),
                    "live": sorted(live_lm_files),
                }
            )
        for path in sorted(set(cat_lm_files) & set(live_lm_files)):
            cf = cat_lm_files[path]
            lf = live_lm_files[path]
            for cf_name, lf_name in [
                ("version", "version"),
                ("native_culture", "native_culture"),
                ("native_locres", "native_locres"),
                ("sha256", "sha256"),
                ("compiled_cultures", "compiled_cultures"),
                ("trailing_zero_bytes", "trailing_zero_padding_bytes"),
                ("compressed_size", "compressed_size"),
                ("uncompressed_size", "uncompressed_size"),
            ]:
                cat_val = cf.get(cf_name)
                live_val = lf.get(lf_name)
                if cf_name == "compiled_cultures" and cat_val is None and not lf.get("compiled_cultures_present"):
                    continue
                if cat_val != live_val:
                    mismatches.append(
                        {"field": "locmeta.files[%s].%s" % (path, cf_name), "catalog": cat_val, "live": live_val}
                    )
        if mismatches:
            raise ValueError("locres catalog cross-check failed: %r" % mismatches[:3])
        comparison["text_catalog_crosscheck"] = {
            "catalog_file": "analysis/text/text_catalog.json",
            "locres_files_compared": len(live_files),
            "locmeta_files_compared": len(live_lm_files),
            "mismatches": mismatches,
            "passed": not mismatches,
        }
    else:
        comparison["text_catalog_crosscheck"] = {"available": False}

    return comparison, {}


# ---------------------------------------------------------------------------
# Reference comparison
# ---------------------------------------------------------------------------


def build_reference_comparison(
    tables: List[Dict[str, Any]],
    records: List[Dict[str, Any]],
    info: Dict[str, Any],
    font_map: Optional[Dict[str, Any]],
    text_catalog: Optional[Dict[str, Any]],
    e08_dir: Optional[Path],
    fonts_audit: Optional[Dict[str, Any]],
    locres_comparison: Dict[str, Any],
    unicode_audit: Dict[str, Any],
) -> Dict[str, Any]:
    out: Dict[str, Any] = {
        "schema": SCHEMA_REFERENCE,
        "task": TASK_ID,
        "scope": "Cross-checks of live-extracted records against committed reference artifacts in the repo",
        "reference_files": {},
        "checks": {},
    }
    files_checked: Dict[str, Dict[str, Any]] = {}

    def note_ref(path: Path, key: str) -> Optional[str]:
        if not path.is_file():
            out["checks"][key] = {"available": False, "path": path.relative_to(REPO_ROOT).as_posix() if path.is_relative_to(REPO_ROOT) else path.name}
            return None
        raw = path.read_bytes()
        rel = path.relative_to(REPO_ROOT).as_posix() if path.is_relative_to(REPO_ROOT) else path.name
        files_checked[rel] = {"path": rel, "bytes": len(raw), "sha256": sha256_bytes(raw)}
        return raw.decode("utf-8")

    # Build live key/value index.
    live_key_table: Dict[str, str] = {}
    live_key_ns: Dict[str, str] = {}
    live_values: Dict[str, Dict[str, str]] = {}
    for r in records:
        k = r["key"]
        ns = r["namespace"]
        lang = r["lang"]
        live_values.setdefault(k, {})[lang] = r["text"]
        if k in live_key_ns and (live_key_ns[k] != ns):
            raise ValueError("key %s has multiple namespaces" % k)
        live_key_ns[k] = ns
    for t in tables:
        for k in t["keys"]:
            live_key_table[k] = t["table"]

    # ---- e08 per-table text extracts -------------------------------------
    e08_summary: Dict[str, Any] = {"available": False}
    if e08_dir is not None and (e08_dir / "index.json").is_file():
        e08_files: List[Dict[str, Any]] = []
        total_compared = 0
        value_mismatches: List[Dict[str, Any]] = []
        key_mismatch_count = 0
        lang_mismatch_count = 0
        idx_text = note_ref(e08_dir / "index.json", "e08_text_extracts")
        idx = json.loads(idx_text)
        idx_tables = {x["asset"].rsplit("_", 1)[-1]: x for x in idx.get("tables", [])}
        # asset suffix is the table name only for DA_LocalizeTextData_<table>;
        # use file basename to be exact.
        idx_by_table = {}
        for x in idx.get("tables", []):
            fname = Path(x["file"]).name
            if not fname.startswith("DA_LocalizeTextData_") or not fname.endswith(".json"):
                raise ValueError("unexpected e08 file name %r" % fname)
            idx_by_table[fname[len("DA_LocalizeTextData_") : -len(".json")]] = x
        if len(idx_by_table) != EXPECTED_TABLES:
            raise ValueError("e08 index table count mismatch")
        if idx.get("totalKeys") != EXPECTED_KEYS:
            raise ValueError("e08 index totalKeys mismatch")
        for t in tables:
            table = t["table"]
            fname = "DA_LocalizeTextData_%s.json" % table
            p = e08_dir / fname
            txt = note_ref(p, "e08_text_extracts")
            if txt is None:
                raise FileNotFoundError("missing e08 table file %s" % p)
            doc = json.loads(txt)
            idx_entry = idx_by_table.get(table)
            if idx_entry is None:
                key_mismatch_count += 1
            elif idx_entry.get("keyCount") != t["key_count"]:
                key_mismatch_count += 1
            live_table_keys = set(t["keys"])
            e08_keys = [e["key"] for e in doc.get("entries", [])]
            if len(e08_keys) != len(set(e08_keys)) or set(e08_keys) != live_table_keys:
                key_mismatch_count += 1
            if doc.get("entryCount") != t["key_count"]:
                key_mismatch_count += 1
            e08_langs = [canonical_language(x) for x in doc.get("languages", [])]
            live_table_raw_canon = [canonical_language(x) for x in t["languages"]]
            if e08_langs != live_table_raw_canon:
                lang_mismatch_count += 1
            for e in doc.get("entries", []):
                key = e["key"]
                texts = e.get("texts") or {}
                if set(canonical_language(x) for x in texts) != set(e08_langs):
                    lang_mismatch_count += 1
                for raw_l, text in texts.items():
                    cl = canonical_language(raw_l)
                    total_compared += 1
                    if live_values.get(key, {}).get(cl) != text:
                        if len(value_mismatches) < 20:
                            value_mismatches.append({"table": table, "key": key, "lang": cl})
                        else:
                            value_mismatches.append({"table": table, "key": key, "lang": cl})
            e08_files.append(
                {
                    "table": table,
                    "file": fname,
                    "sha256": sha256_bytes(p.read_bytes()),
                    "keys": len(e08_keys),
                    "languages": len(e08_langs),
                    "values_compared": sum(len(e.get("texts") or {}) for e in doc.get("entries", [])),
                }
            )
        passed = (
            not value_mismatches
            and key_mismatch_count == 0
            and lang_mismatch_count == 0
            and total_compared == EXPECTED_VALUES
        )
        e08_summary = {
            "available": True,
            "directory": "analysis/gameplay/extracted/text",
            "files_compared": len(e08_files),
            "values_compared": total_compared,
            "value_mismatches": len(value_mismatches),
            "value_mismatch_examples": value_mismatches[:20],
            "key_mismatch_count": key_mismatch_count,
            "language_mismatch_count": lang_mismatch_count,
            "index_total_keys": idx.get("totalKeys"),
            "tables": e08_files,
            "passed": passed,
        }
        if not passed:
            raise ValueError("e08 reference comparison failed: %r" % value_mismatches[:3])
    out["checks"]["e08_text_extracts"] = e08_summary

    # ---- b13 localization map -------------------------------------------
    map_summary: Dict[str, Any] = {"available": False}
    map_path = DEFAULT_FONT_MAP
    map_text = note_ref(map_path, "b13_localization_map")
    if map_text is not None:
        lm = json.loads(map_text)
        key_index = lm.get("key_index") or {}
        map_key_mismatches: List[Dict[str, Any]] = []
        missing_keys = sorted(set(live_key_ns) - set(key_index))
        extra_keys = sorted(set(key_index) - set(live_key_ns))
        for k in sorted(set(live_key_ns) & set(key_index)):
            entry = key_index[k]
            if entry.get("table") != live_key_table.get(k) or entry.get("namespace") != live_key_ns.get(k):
                if len(map_key_mismatches) < 50:
                    map_key_mismatches.append(
                        {
                            "key": k,
                            "map": {"table": entry.get("table"), "namespace": entry.get("namespace")},
                            "live": {"table": live_key_table.get(k), "namespace": live_key_ns.get(k)},
                        }
                    )
        map_table_mismatches: List[Dict[str, Any]] = []
        map_tables = {x["table"]: x for x in lm.get("tables", [])}
        if set(map_tables) != {t["table"] for t in tables}:
            map_table_mismatches.append({"field": "table_set"})
        for t in tables:
            mt = map_tables.get(t["table"], {})
            for field in (
                "asset_sha256",
                "asset_size",
                "header_tag",
                "payload_size",
                "parsed_bytes",
                "key_count",
                "value_count",
                "non_empty_value_count",
                "empty_value_count",
                "total_value_chars",
                "namespace_count",
            ):
                if mt.get(field) != t.get(field):
                    if len(map_table_mismatches) < 50:
                        map_table_mismatches.append(
                            {"table": t["table"], "field": field, "map": mt.get(field), "live": t.get(field)}
                        )
        map_lang_mismatches: List[Dict[str, Any]] = []
        map_langs = lm.get("languages") or []
        if len(map_langs) != EXPECTED_LANGUAGES:
            map_lang_mismatches.append({"field": "language_count", "map": len(map_langs)})
        map_lang_by_canon = {canonical_language(x["id"]): x for x in map_langs}
        for lang, st in unicode_audit["languages"].items():
            ml = map_lang_by_canon.get(lang)
            if ml is None:
                map_lang_mismatches.append({"field": "missing_language", "lang": lang})
                continue
            if ml.get("value_count") != st["values"] or ml.get("total_value_chars") != st["characters"]:
                map_lang_mismatches.append(
                    {
                        "lang": lang,
                        "map": {"values": ml.get("value_count"), "chars": ml.get("total_value_chars")},
                        "live": {"values": st["values"], "chars": st["characters"]},
                    }
                )
        map_ns_checks = []
        map_ns_map = {(x["table"], x["namespace"]): x for x in lm.get("namespaces", [])}
        # Compare namespace key counts from live tables.
        live_ns_counts: Dict[Tuple[str, str], int] = collections.Counter()
        for t in tables:
            for k, cnt in t["namespace_key_counts"].items():
                live_ns_counts[(t["table"], k)] = cnt
        ns_mismatches = []
        if set(map_ns_map) != set(live_ns_counts):
            ns_mismatches.append(
                {
                    "field": "namespace_set",
                    "map_only": sorted(set(map_ns_map) - set(live_ns_counts))[:10],
                    "live_only": sorted(set(live_ns_counts) - set(map_ns_map))[:10],
                }
            )
        for key in sorted(set(map_ns_map) & set(live_ns_counts)):
            if map_ns_map[key].get("key_count") != live_ns_counts[key]:
                ns_mismatches.append({"id": "%s/%s" % key, "map": map_ns_map[key].get("key_count"), "live": live_ns_counts[key]})
        passed = not (missing_keys or extra_keys or map_key_mismatches or map_table_mismatches or map_lang_mismatches or ns_mismatches)
        if not passed:
            raise ValueError(
                "localization map cross-check failed: keys=%r tables=%r langs=%r ns=%r"
                % (map_key_mismatches[:2], map_table_mismatches[:2], map_lang_mismatches[:2], ns_mismatches[:2])
            )
        # Reference-link statistics recorded in the map.
        ref_counts = [int(v.get("ref_count", 0)) for v in key_index.values()]
        map_summary = {
            "available": True,
            "map_schema": lm.get("schema"),
            "keys_compared": len(live_key_ns),
            "missing_keys": len(missing_keys),
            "extra_keys": len(extra_keys),
            "key_table_or_namespace_mismatches": len(map_key_mismatches),
            "table_metadata_mismatches": len(map_table_mismatches),
            "language_aggregate_mismatches": len(map_lang_mismatches),
            "namespace_count_mismatches": len(ns_mismatches),
            "namespaces_compared": len(live_ns_counts),
            "source_stats_from_map": {
                "keys_with_refs": sum(1 for c in ref_counts if c > 0),
                "keys_without_refs": sum(1 for c in ref_counts if c == 0),
                "ref_pair_total_including_self": sum(ref_counts),
                "summary": {k: (lm.get("summary") or {}).get(k) for k in (
                    "keys_with_non_self_ref",
                    "keys_with_non_audio_ref",
                    "keys_with_audio_token_ref",
                    "keys_only_audio_token_ref",
                    "keys_table_only",
                    "non_self_ref_pairs",
                    "non_self_audio_ref_pairs",
                    "non_self_non_audio_ref_pairs",
                    "namespaces",
                    "locres_files",
                    "locmeta_files",
                    "font_faces",
                    "composite_fonts",
                )},
            },
            "passed": passed,
        }
    out["checks"]["b13_localization_map"] = map_summary

    # ---- a12 text catalog ------------------------------------------------
    catalog_summary: Dict[str, Any] = {"available": False}
    cat_path = DEFAULT_TEXT_CATALOG
    cat_text = note_ref(cat_path, "a12_text_catalog")
    if cat_text is not None:
        cat = json.loads(cat_text)
        gt = cat.get("game_text") or {}
        cat_mismatches: List[Dict[str, Any]] = []
        expected_totals = {
            "asset_count": len(tables),
            "entries": EXPECTED_KEYS,
            "unique_keys": EXPECTED_KEYS,
            "total_values": len(records),
            "total_characters": sum(len(r["text"]) for r in records),
            "duplicate_keys": 0,
            "empty_values": 0,
            "language_count": EXPECTED_LANGUAGES,
        }
        for field, live_val in expected_totals.items():
            if gt.get(field) != live_val:
                cat_mismatches.append({"field": "game_text." + field, "catalog": gt.get(field), "live": live_val})
        cat_per_lang = (gt.get("text_features") or {}).get("per_language") or {}
        for raww, cst in sorted(cat_per_lang.items()):
            canon = canonical_language(raww)
            lst = unicode_audit["languages"][canon]
            for cf, lf in [
                ("characters", "characters"),
                ("values", "values"),
                ("max_chars", "max_chars"),
                ("newline_values", "newline_values"),
                ("leading_whitespace_values", "leading_whitespace_values"),
                ("trailing_whitespace_values", "trailing_whitespace_values"),
            ]:
                if cst.get(cf) != lst.get(lf):
                    cat_mismatches.append(
                        {"field": "game_text.per_language[%s].%s" % (raww, cf), "catalog": cst.get(cf), "live": lst.get(lf)}
                    )
        if len(cat_per_lang) != EXPECTED_LANGUAGES:
            cat_mismatches.append({"field": "game_text.per_language_count", "catalog": len(cat_per_lang)})
        # Asset list checks.
        cat_assets = {a["asset"]: a for a in (gt.get("assets") or [])}
        live_assets = {t["source_file"]: t for t in tables}
        if set(cat_assets) != set(live_assets):
            cat_mismatches.append(
                {
                    "field": "game_text.assets",
                    "catalog_only": sorted(set(cat_assets) - set(live_assets))[:5],
                    "live_only": sorted(set(live_assets) - set(cat_assets))[:5],
                }
            )
        for asset in sorted(set(cat_assets) & set(live_assets)):
            ca = cat_assets[asset]
            lt = live_assets[asset]
            if ca.get("sha256") != lt["asset_sha256"] or ca.get("entries") != lt["key_count"]:
                cat_mismatches.append(
                    {
                        "field": "game_text.assets[%s]" % asset,
                        "catalog": {"sha256": ca.get("sha256"), "entries": ca.get("entries")},
                        "live": {"sha256": lt["asset_sha256"], "entries": lt["key_count"]},
                    }
                )
        if cat_mismatches:
            raise ValueError("text catalog cross-check failed: %r" % cat_mismatches[:5])
        loc_cross = locres_comparison.get("text_catalog_crosscheck") or {}
        if not loc_cross.get("passed"):
            raise ValueError("locres catalog crosscheck not passed")
        catalog_summary = {
            "available": True,
            "catalog_schema": cat.get("schema"),
            "game_text_totals_compared": len(expected_totals),
            "game_text_per_language_compared": len(cat_per_lang),
            "game_text_assets_compared": len(cat_assets),
            "game_text_mismatches": len(cat_mismatches),
            "locres_files_compared": loc_cross.get("locres_files_compared"),
            "locmeta_files_compared": loc_cross.get("locmeta_files_compared"),
            "locres_mismatches": len(loc_cross.get("mismatches") or []),
            "passed": True,
        }
    out["checks"]["a12_text_catalog"] = catalog_summary

    # ---- e02 font inventory ---------------------------------------------
    if fonts_audit is not None:
        inv = fonts_audit.get("font_inventory_crosscheck") or {}
        out["checks"]["e02_font_inventory"] = {
            "available": bool(inv.get("available")),
            "live_fonts": inv.get("live_fonts"),
            "expected_fonts": inv.get("expected_fonts"),
            "matched_fonts": inv.get("matched_fonts"),
            "mismatch_count": len(inv.get("mismatches") or []),
            "passed": bool(inv.get("available")) and not (inv.get("mismatches") or []),
        }
    else:
        out["checks"]["e02_font_inventory"] = {"available": False}

    out["reference_files"] = {k: files_checked[k] for k in sorted(files_checked)}
    available_checks = [v for v in out["checks"].values() if v.get("available")]
    out["passed"] = all(v.get("passed") for v in available_checks) and len(available_checks) == len(out["checks"])
    if not out["passed"]:
        raise ValueError("reference checks failed: %r" % out["checks"])
    return out


# ---------------------------------------------------------------------------
# Aggregates
# ---------------------------------------------------------------------------


def build_aggregates(
    tables: List[Dict[str, Any]],
    records: List[Dict[str, Any]],
    info: Dict[str, Any],
    unicode_audit: Dict[str, Any],
) -> Dict[str, Any]:
    lang_stats = unicode_audit["languages"]
    table_keys_map = {t["table"]: t for t in tables}

    # Per-table aggregates (pure extraction metadata + counts).
    tables_out: List[Dict[str, Any]] = []
    for t in tables:
        keys_sorted = sorted(t["keys"])
        tables_out.append(
            {
                "table": t["table"],
                "asset_path": t["asset_path"],
                "source_file": t["source_file"],
                "asset_size": t["asset_size"],
                "asset_sha256": t["asset_sha256"],
                "root_export": t["root_export"],
                "header_tag": t["header_tag"],
                "entry_tag_counts": t["entry_tag_counts"],
                "payload_size": t["payload_size"],
                "parsed_bytes": t["parsed_bytes"],
                "trailing_bytes_hex": t["trailing_bytes_hex"],
                "trailing_zero_padding_bytes": t["trailing_zero_padding_bytes"],
                "language_count": t["language_count"],
                "raw_languages": list(t["languages"]),
                "canonical_languages": [canonical_language(x) for x in t["languages"]],
                "key_count": t["key_count"],
                "value_count": t["value_count"],
                "non_empty_value_count": t["non_empty_value_count"],
                "empty_value_count": t["empty_value_count"],
                "total_value_chars": t["total_value_chars"],
                "namespace_count": t["namespace_count"],
                "namespaces": list(t["namespaces"]),
                "namespace_key_counts": t["namespace_key_counts"],
                "keys_sha256": sha256_bytes(("\n".join(keys_sorted) + "\n").encode("utf-8")),
            }
        )

    # Per-namespace aggregates from live records + table metadata.
    # Namespace names can repeat across tables (e.g. SOULS_UNIQUE), so key by
    # (table, namespace).
    ns_acc: Dict[Tuple[str, str], Dict[str, Any]] = {}
    # We need table for each record; derive by mapping each (namespace,key) via
    # the table key lists.
    key_to_table = {k: t["table"] for t in tables for k in t["keys"]}
    for r in records:
        ns = r["namespace"]
        key = r["key"]
        table = key_to_table[key]
        acc = ns_acc.setdefault(
            (table, ns),
            {
                "id": table + "/" + ns,
                "table": table,
                "namespace": ns,
                "keys": set(),
                "value_count": 0,
                "characters": 0,
            },
        )
        acc["keys"].add(key)
        acc["value_count"] += 1
        acc["characters"] += len(r["text"])
    namespaces_out = []
    for (table, ns), acc in sorted(ns_acc.items()):
        keys = sorted(acc["keys"])
        namespaces_out.append(
            {
                "id": acc["id"],
                "table": table,
                "namespace": ns,
                "key_count": len(keys),
                "value_count": acc["value_count"],
                "characters": acc["characters"],
                "first_key": keys[0] if keys else None,
                "last_key": keys[-1] if keys else None,
                "full_canonical_key_prefix": ns + ".",
            }
        )
    if len(namespaces_out) != 105:
        raise ValueError("expected 105 table-qualified namespaces, got %d" % len(namespaces_out))

    # Language aggregates in canonical sorted tag order.
    langs_out = []
    raw_variants = info["raw_language_variants"]
    for lang in sorted(lang_stats):
        st = lang_stats[lang]
        langs_out.append(
            {
                "id": lang,
                "raw_codes_observed": raw_variants.get(lang, []),
                "tables": len(tables),
                "values": st["values"],
                "characters": st["characters"],
                "avg_chars_per_value": st["avg_chars_per_value"],
                "max_chars": st["max_chars"],
                "max_value_key": st["max_value_key"],
                "newline_occurrences": st["newline_occurrences"],
                "newline_values": st["newline_values"],
                "distinct_glyph_codepoints": st["glyph_codepoint_count"],
                "non_ascii_chars": st["non_ascii_chars"],
                "ascii_chars": st["ascii_chars"],
            }
        )

    totals = {
        "tables": len(tables),
        "keys": len(key_to_table),
        "languages": len(lang_stats),
        "namespaces": len(namespaces_out),
        "values": len(records),
        "non_empty_values": sum(1 for r in records if r["text"] != ""),
        "empty_values": sum(1 for r in records if r["text"] == ""),
        "characters": sum(len(r["text"]) for r in records),
        "newline_occurrences": sum(v["newline_occurrences"] for v in lang_stats.values()),
        "newline_values": sum(v["newline_values"] for v in lang_stats.values()),
        "unique_glyph_codepoints": unicode_audit["union"]["glyph_codepoint_count"],
    }
    if (
        totals["tables"] != EXPECTED_TABLES
        or totals["keys"] != EXPECTED_KEYS
        or totals["languages"] != EXPECTED_LANGUAGES
        or totals["values"] != EXPECTED_VALUES
        or totals["characters"] != EXPECTED_CHARS
        or totals["empty_values"] != 0
    ):
        raise ValueError("aggregate totals mismatch: %r" % totals)

    record_digest = hashlib.sha256()
    for r in records:
        record_digest.update(
            ("%s\0%s\0%s\0%s\n" % (r["namespace"], r["key"], r["lang"], r["text"])).encode("utf-8")
        )

    return {
        "schema": SCHEMA_AGGREGATES,
        "task": TASK_ID,
        "source": "17 /Game/Bacchus/Text/DA_LocalizeTextData_* LocalizeTextData assets in the main IoStore container",
        "language_orders": {
            "source_table_column_order": info["table_column_order"],
            "canonical_sorted_order": sorted(lang_stats),
            "raw_code_to_canonical": {
                raw: canonical_language(raw)
                for raw in sorted({r for v in raw_variants.values() for r in v})
            },
        },
        "language_code_variants_by_canonical_language": {
            k: sorted(set(v)) for k, v in sorted(raw_variants.items())
        },
        "totals": totals,
        "record_digest_sha256": record_digest.hexdigest(),
        "languages": langs_out,
        "tables": tables_out,
        "namespaces": namespaces_out,
        "key_space": {
            "global_key_uniqueness": True,
            "duplicate_raw_keys": 0,
            "duplicate_canonical_namespace_dot_key": 0,
            "canonical_key_format": "namespace + '.' + key",
            "notes": [
                "Raw key IDs are globally unique across the 17 tables (1,447 keys).",
                "Namespace strings alone are not unique across tables: SOULS_COMMON, SOULS_SPECIAL, SOULS_UNIQUE occur in both Bar_Souls and SoulsSkill, and SYS_CONTINUE occurs in System and UI; table-qualified namespace ids (105) are unique.",
                "Long format preserves namespace and raw key separately; canonical dg-loc / wide CSV join them as namespace.key.",
            ],
        },
    }


# ---------------------------------------------------------------------------
# Manifest / main
# ---------------------------------------------------------------------------


def render_long_json(
    default_language: str, languages: List[str], records: List[Dict[str, Any]]
) -> str:
    lines = ["{", '  "default_language": %s,' % json.dumps(default_language, ensure_ascii=False), '  "languages": [']
    for i, lang in enumerate(languages):
        comma = "," if i + 1 < len(languages) else ""
        lines.append("    %s%s" % (json.dumps(lang, ensure_ascii=False), comma))
    lines.append("  ],")
    lines.append('  "records": [')
    for i, r in enumerate(records):
        line = "    " + json.dumps(r, ensure_ascii=False, separators=(", ", ": "))
        if i + 1 < len(records):
            line += ","
        lines.append(line)
    lines.append("  ]")
    lines.append("}")
    return "\n".join(lines) + "\n"


def render_long_csv(records: List[Dict[str, Any]]) -> str:
    buf = io.StringIO()
    writer = csv.writer(buf, lineterminator="\n", quoting=csv.QUOTE_MINIMAL)
    writer.writerow(["namespace", "key", "lang", "text"])
    for r in records:
        writer.writerow([r["namespace"], r["key"], r["lang"], r["text"]])
    return buf.getvalue()


def validate_long_roundtrip(
    long_json_path: Path, long_csv_path: Path, records: List[Dict[str, Any]]
) -> Tuple[Any, Dict[str, Any]]:
    tj = loc_import.import_records(long_json_path, default_language=DEFAULT_LANGUAGE)
    tc = loc_import.import_records(long_csv_path, default_language=DEFAULT_LANGUAGE)
    if tj.entries != tc.entries:
        raise ValueError("long JSON vs long CSV import entries differ")
    expected: Dict[str, Dict[str, str]] = {}
    for r in records:
        full = r["namespace"] + "." + r["key"]
        expected.setdefault(full, {})[r["lang"]] = r["text"]
    if tj.entries != expected:
        raise ValueError("long JSON import does not match extracted records")
    if len(tj.entries) != EXPECTED_KEYS:
        raise ValueError("imported entry count %d != %d" % (len(tj.entries), EXPECTED_KEYS))
    if len(tj.languages()) != EXPECTED_LANGUAGES:
        raise ValueError("imported language count mismatch")
    if tj.default_language != DEFAULT_LANGUAGE or tj.fallback:
        raise ValueError("unexpected default_language/fallback after import")
    if tj.stats["records"] != EXPECTED_VALUES or tj.stats["null_texts_skipped"] != 0 or tj.stats["conflicts_resolved"] != 0:
        raise ValueError("unexpected loc_import stats: %r" % tj.stats)
    return tj, {"json_stats": tj.stats, "csv_stats": tc.stats, "entries": len(tj.entries), "languages": tj.languages()}


def write_output_file(out_dir: Path, name: str, text: str) -> Path:
    path = out_dir / name
    write_utf8_lf(path, text)
    return path


def collect_source_hashes(original_root: Path, files: Dict[str, Path]) -> List[Dict[str, Any]]:
    rels = [
        files["utoc"],
        files["ucas"],
        files["pak"],
    ]
    # Loose font(s) used by font audit are discovered too; record them as
    # sources so the manifest fully accounts for input data.
    loose_fonts = sorted(
        p
        for p in original_root.rglob("*")
        if p.is_file() and p.suffix.lower() in (".ufont", ".ttf", ".otf")
    )
    rels.extend(loose_fonts)
    out = []
    seen = set()
    for p in rels:
        rel = p.relative_to(original_root).as_posix()
        if rel in seen:
            continue
        seen.add(rel)
        out.append({"path": rel, "bytes": p.stat().st_size, "sha256": sha256_file(p)})
    out.sort(key=lambda x: x["path"])
    return out


def collect_reference_hashes(extra_paths: Sequence[Path]) -> List[Dict[str, Any]]:
    paths: List[Path] = []
    for p in [
        DEFAULT_FONT_MAP,
        DEFAULT_FONT_INVENTORY,
        DEFAULT_TEXT_CATALOG,
        DEFAULT_E08_DIR / "index.json",
    ]:
        if p.is_file():
            paths.append(p)
    if DEFAULT_E08_DIR.is_dir():
        paths.extend(sorted(DEFAULT_E08_DIR.glob("DA_LocalizeTextData_*.json")))
    paths.extend(extra_paths)
    out = []
    seen = set()
    for p in sorted(paths, key=lambda x: str(x)):
        if not p.is_file():
            continue
        try:
            rel = p.relative_to(REPO_ROOT).as_posix()
        except ValueError:
            rel = p.name
        if rel in seen:
            continue
        seen.add(rel)
        raw = p.read_bytes()
        out.append({"path": rel, "bytes": len(raw), "sha256": sha256_bytes(raw)})
    out.sort(key=lambda x: x["path"])
    return out


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser(
        description="Extract original UE5 localization tables into deterministic JSON/CSV/audit artifacts"
    )
    parser.add_argument("--original-root", default=str(DEFAULT_ORIGINAL_ROOT), help="directory containing the original game dir and loose Engine files")
    parser.add_argument("--game-dir-name", default=DEFAULT_GAME_DIR_NAME, help="game subdirectory under original-root")
    parser.add_argument("--oodle-dll", default=None, help="Oodle runtime DLL (or DG_OODLE_DLL / OO2CORE_DLL env; default fleet cache path)")
    parser.add_argument("--out-dir", default=str(DEFAULT_OUT_DIR), help="output directory (default analysis/text/extracted)")
    parser.add_argument("--font-map", default=str(DEFAULT_FONT_MAP), help="b13 localization_map.json (composite font routing)")
    parser.add_argument("--font-inventory", default=str(DEFAULT_FONT_INVENTORY), help="e02 font_inventory.json (cmap cross-check)")
    parser.add_argument("--text-catalog", default=str(DEFAULT_TEXT_CATALOG), help="a12 text_catalog.json (cross-check)")
    parser.add_argument("--e08-dir", default=str(DEFAULT_E08_DIR), help="committed e08 per-table text JSONs for cross-check")
    args = parser.parse_args(argv)

    original_root = Path(args.original_root).resolve()
    out_dir = Path(args.out_dir).resolve()
    oodle_dll = args.oodle_dll or os.environ.get("DG_OODLE_DLL") or os.environ.get("OO2CORE_DLL") or str(DEFAULT_OODLE_DLL)
    oodle_path = Path(oodle_dll)
    if not oodle_path.is_file():
        print(
            "error: Oodle runtime DLL not found (%s). Pass --oodle-dll PATH or set DG_OODLE_DLL." % oodle_dll,
            file=sys.stderr,
        )
        return 2
    font_map_path = Path(args.font_map).resolve()
    if not font_map_path.is_file():
        print("error: font map not found: %s" % font_map_path, file=sys.stderr)
        return 2
    font_inventory_path = Path(args.font_inventory).resolve()
    text_catalog_path = Path(args.text_catalog).resolve()
    e08_dir = Path(args.e08_dir).resolve()

    files = locate_game_files(original_root, args.game_dir_name)
    out_dir.mkdir(parents=True, exist_ok=True)

    print("extracting 17 localization DataAssets from %s ..." % files["utoc"].name, flush=True)
    tables, records, info = extract_live_tables(files, oodle_path)
    print(
        "extracted tables=%d keys=%d languages=%d values=%d chars=%d; building audits ..."
        % (
            len(tables),
            len({r["key"] for r in records}),
            len({r["lang"] for r in records}),
            len(records),
            sum(len(r["text"]) for r in records),
        ),
        flush=True,
    )

    table_langs = [canonical_language(x) for x in tables[0]["languages"]]
    if len(table_langs) != EXPECTED_LANGUAGES:
        raise ValueError("unexpected canonical table language count")

    # 1. Unicode audit.
    unicode_audit, glyph_by_lang = build_unicode_audit(records, tables)

    # 2. Fonts audit.
    font_map = json.loads(font_map_path.read_text(encoding="utf-8-sig"))
    font_inventory = (
        json.loads(font_inventory_path.read_text(encoding="utf-8-sig"))
        if font_inventory_path.is_file()
        else None
    )
    fonts_audit, _ = build_fonts_audit(
        original_root, files, oodle_path, font_map, font_inventory, glyph_by_lang, table_langs
    )

    # 3. Locres comparison (also gives catalog cross-check details).
    text_catalog = (
        json.loads(text_catalog_path.read_text(encoding="utf-8-sig"))
        if text_catalog_path.is_file()
        else None
    )
    table_keys = {r["key"] for r in records}
    table_namespaces = {r["namespace"] for r in records}
    locres_comparison, _ = build_locres_comparison(
        files, oodle_path, table_keys, table_namespaces, table_langs, text_catalog
    )

    # 4. Aggregates.
    aggregates = build_aggregates(tables, records, info, unicode_audit)

    # 5. Reference comparison.
    reference_comparison = build_reference_comparison(
        tables,
        records,
        info,
        font_map,
        text_catalog,
        e08_dir if e08_dir.is_dir() else None,
        fonts_audit,
        locres_comparison,
        unicode_audit,
    )
    if text_catalog is None or not text_catalog_path.is_file():
        # build_reference_comparison uses the committed path for catalog/map
        # note_ref; if a custom --text-catalog was supplied, trust explicit path
        # only when it equals default. Document the path actually used above.
        pass

    # 6. Write portable text files.
    languages_sorted = sorted({r["lang"] for r in records})
    long_json_text = render_long_json(DEFAULT_LANGUAGE, languages_sorted, records)
    long_csv_text = render_long_csv(records)
    long_json_path = write_output_file(out_dir, "localization_long.json", long_json_text)
    long_csv_path = write_output_file(out_dir, "localization_long.csv", long_csv_text)

    imported, roundtrip_info = validate_long_roundtrip(long_json_path, long_csv_path, records)
    dgloc_text = imported.render_json()
    wide_csv_text = imported.render_csv()
    dgloc_path = write_output_file(out_dir, "localization_dgloc.json", dgloc_text)
    wide_csv_path = write_output_file(out_dir, "localization_wide.csv", wide_csv_text)

    # 7. Write audit artifacts.
    writes = {
        "aggregates.json": dump_json(aggregates),
        "unicode_audit.json": dump_json(unicode_audit),
        "fonts_audit.json": dump_json(fonts_audit),
        "locres_comparison.json": dump_json(locres_comparison),
        "reference_comparison.json": dump_json(reference_comparison),
    }
    for name, text in writes.items():
        if "\r" in text:
            raise ValueError("CR found in generated JSON text for %s" % name)
        write_output_file(out_dir, name, text)

    # 8. Manifest with output hashes, source/reference hashes, generator hash.
    generated_names = [
        "localization_long.json",
        "localization_long.csv",
        "localization_dgloc.json",
        "localization_wide.csv",
        "aggregates.json",
        "unicode_audit.json",
        "fonts_audit.json",
        "locres_comparison.json",
        "reference_comparison.json",
    ]
    outputs = []
    for name in sorted(generated_names):
        p = out_dir / name
        rel = name
        outputs.append(
            {
                "path": rel,
                "kind": {
                    "localization_long.json": "long_format_json",
                    "localization_long.csv": "long_format_csv",
                    "localization_dgloc.json": "canonical_dg_loc_json",
                    "localization_wide.csv": "canonical_wide_csv",
                    "aggregates.json": "aggregates",
                    "unicode_audit.json": "audit",
                    "fonts_audit.json": "audit",
                    "locres_comparison.json": "comparison",
                    "reference_comparison.json": "comparison",
                }[name],
                "bytes": p.stat().st_size,
                "sha256": sha256_file(p),
            }
        )

    script_bytes = SCRIPT_PATH.read_bytes()
    manifest = {
        "schema": SCHEMA_MANIFEST,
        "task": TASK_ID,
        "scope": (
            "Portable extracts of the 17 original /Game/Bacchus/Text/DA_LocalizeTextData_* tables "
            "(1,447 keys x 15 languages) plus deterministic audits/comparisons; no original binaries/media committed"
        ),
        "generator": {
            "path": SCRIPT_PATH.relative_to(REPO_ROOT).as_posix(),
            "bytes": len(script_bytes),
            "sha256": sha256_bytes(script_bytes),
        },
        "default_language": DEFAULT_LANGUAGE,
        "languages": {
            "canonical_sorted": languages_sorted,
            "source_table_column_order": [canonical_language(x) for x in tables[0]["languages"]],
            "raw_code_to_canonical": aggregates["language_orders"]["raw_code_to_canonical"],
            "note": "Raw table codes zh-hans/zh-hant/pt-br normalize to BCP47 zh-Hans/zh-Hant/pt-BR; System table already uses canonical mixed case.",
        },
        "totals": aggregates["totals"],
        "extraction": {
            "tables": len(tables),
            "keys": aggregates["totals"]["keys"],
            "languages": EXPECTED_LANGUAGES,
            "values": len(records),
            "characters": aggregates["totals"]["characters"],
            "non_empty_values": aggregates["totals"]["non_empty_values"],
            "empty_values": 0,
            "newline_occurrences": aggregates["totals"]["newline_occurrences"],
            "unique_glyph_codepoints": aggregates["totals"]["unique_glyph_codepoints"],
            "record_digest_sha256": aggregates["record_digest_sha256"],
            "roundtrip": roundtrip_info,
        },
        "sources": collect_source_hashes(original_root, files),
        "references": collect_reference_hashes([]),
        "outputs": outputs,
        "omissions": [
            "No original binaries, PAK/IoStore payloads, .locres/.locmeta files, font binaries (.ufont/.ttf/.otf/.tps) or Oodle DLL are committed.",
            "Engine/plugin .locres localized values are not dumped: locres_comparison.json stores counts/encoding/hashes/overlap only.",
            "Font cmap data is represented as codepoint ranges, counts and hashes; font glyph outlines/geometry are not copied.",
            "Credit/staff-roll data is not part of the 17 LocalizeTextData tables (handled elsewhere in analysis/text); only the 17 game text tables are extracted here.",
            "File timestamps and machine-specific absolute paths are intentionally omitted for deterministic output.",
        ],
    }
    manifest_text = dump_json(manifest)
    if "\r" in manifest_text:
        raise ValueError("CR found in manifest JSON text")
    manifest_path = write_output_file(out_dir, "manifest.json", manifest_text)

    print(
        "wrote %d artifacts to %s (manifest %d bytes, sha256=%s)"
        % (len(outputs) + 1, out_dir, manifest_path.stat().st_size, sha256_file(manifest_path))
    )
    for o in outputs:
        print("  %-28s %9d bytes  sha256=%s" % (o["path"], o["bytes"], o["sha256"]))
    print(
        "totals: tables=%d keys=%d languages=%d values=%d chars=%d namespaces=%d"
        % (
            aggregates["totals"]["tables"],
            aggregates["totals"]["keys"],
            aggregates["totals"]["languages"],
            aggregates["totals"]["values"],
            aggregates["totals"]["characters"],
            aggregates["totals"]["namespaces"],
        )
    )
    print(
        "fonts: total=%d cmap_mismatches_vs_e02=%d; composite routed unresolved=%d"
        % (
            fonts_audit["fonts_summary"]["total"],
            len(fonts_audit["font_inventory_crosscheck"]["mismatches"]),
            sum(c["summary"]["routed_unresolved_languages"] for c in fonts_audit["composite_fonts"]),
        )
    )
    print(
        "locres: files=%d entries=%d cultures=%d missing_game_languages=%s overlap_keys=%d overlap_namespaces=%d"
        % (
            locres_comparison["locres_totals"]["file_count"],
            locres_comparison["locres_totals"]["entry_count"],
            len(locres_comparison["locres_cultures"]),
            ",".join(locres_comparison["missing_game_languages_in_locres"]),
            locres_comparison["overlap_with_text_tables"]["overlap_key_count"],
            locres_comparison["overlap_with_text_tables"]["overlap_namespace_count"],
        )
    )
    print("reference_checks_passed=%s" % reference_comparison["passed"])
    return 0


if __name__ == "__main__":
    sys.exit(main())
