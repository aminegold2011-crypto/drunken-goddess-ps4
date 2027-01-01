#!/usr/bin/env python3
"""Standalone verifier for the committed e07 localization extracts.

Checks ``analysis/text/extracted/`` without needing the original game files:

  * all 10 artifacts are strict UTF-8, LF-only, BOM/CR/tab/NUL-free and below
    the repository 5 MiB file limit;
  * manifest.json output/reference/generator hashes match the files on disk;
  * localization_long.json and localization_long.csv contain the exact same
    21,705 records (1,447 keys x 15 languages), import cleanly through
    tools/text/loc_import.py, and reproduce localization_dgloc.json and
    localization_wide.csv byte-for-byte;
  * unicode_audit.json totals, per-language statistics, normalization,
    categories, glyph sets, whitespace anomalies and placeholder counts are
    independently recomputed from the extracted records;
  * aggregates.json table/namespace/language totals and the record digest are
    recomputed from the records;
  * fonts_audit.json font/cmap/composite-reflection counts are internally
    consistent;
  * locres_comparison.json counts, culture coverage, locmeta wiring and
    no-value guarantee are checked;
  * reference_comparison.json reports all four reference cross-checks passing.

Optionally pass ``--original-root C:\\dgps4-cache\\original`` to also verify
the source file sizes/SHA-256 recorded in manifest.json against the actual
original cache files (never committed).
"""

from __future__ import annotations

import argparse
import collections
import csv
import hashlib
import io
import json
import re
import sys
import unicodedata
from pathlib import Path
from typing import Any, Dict, List, Tuple

SCRIPT_PATH = Path(__file__).resolve()
REPO_ROOT = SCRIPT_PATH.parents[2]
TOOLS_TEXT_DIR = SCRIPT_PATH.parent
if str(TOOLS_TEXT_DIR) not in sys.path:
    sys.path.insert(0, str(TOOLS_TEXT_DIR))

import loc_import  # noqa: E402

DEFAULT_DIR = REPO_ROOT / "analysis" / "text" / "extracted"
DEFAULT_GENERATOR = "tools/text/extract_localization.py"
DEFAULT_LANGUAGE = "en"
MAX_REPO_FILE_BYTES = 5 * 1024 * 1024

EXPECTED_LANGUAGES = [
    "de",
    "en",
    "es",
    "es-419",
    "fr",
    "it",
    "ja",
    "ko",
    "pl",
    "pt-BR",
    "ru",
    "th",
    "tr",
    "zh-Hans",
    "zh-Hant",
]
SOURCE_COLUMN_ORDER = [
    "ja",
    "en",
    "zh-Hans",
    "zh-Hant",
    "ko",
    "fr",
    "de",
    "pl",
    "ru",
    "pt-BR",
    "es",
    "es-419",
    "it",
    "tr",
    "th",
]
EXPECTED_TABLES = 17
EXPECTED_KEYS = 1447
EXPECTED_VALUES = 21705
EXPECTED_CHARS = 863185
EXPECTED_NAMESPACES = 105
EXPECTED_UNIQUE_RAW_NAMESPACES = 101
EXPECTED_NEWLINE_OCCURRENCES = 7078
EXPECTED_NEWLINE_VALUES = 6219
EXPECTED_UNIQUE_GLYPHS = 3023
EXPECTED_RECORD_DIGEST = "8a230a3880ae163a8f1928ec5096d997c9d755913ce12ed8e45e2c95e7379c84"
EXPECTED_FONTS = 48
EXPECTED_FONT_GLYPH_SUM = 302905
EXPECTED_LOCRES_FILES = 49
EXPECTED_LOCRES_ENTRIES = 863621
EXPECTED_LOCRES_TOTALS = {
    "file_count": 49,
    "engine_file_count": 13,
    "plugin_file_count": 36,
    "entry_count": 863621,
    "namespace_count_sum": 96947,
    "string_lut_count": 643039,
    "unique_raw_key_count": 56944,
    "unique_namespace_count": 7455,
    "total_characters": 30827650,
    "non_ascii_value_count": 521086,
    "non_ascii_char_count": 5509049,
    "non_bmp_char_occurrences": 215,
    "empty_value_count": 0,
    "duplicate_qualified_keys": 0,
}

OUTPUT_FILES = {
    "aggregates.json": "aggregates",
    "fonts_audit.json": "audit",
    "localization_dgloc.json": "canonical_dg_loc_json",
    "localization_long.csv": "long_format_csv",
    "localization_long.json": "long_format_json",
    "localization_wide.csv": "canonical_wide_csv",
    "locres_comparison.json": "comparison",
    "reference_comparison.json": "comparison",
    "unicode_audit.json": "audit",
}
ALL_FILES = sorted(list(OUTPUT_FILES) + ["manifest.json"])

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
CMAP_RANGE_RE = re.compile(r"^U\+([0-9A-F]{4,6})(?:\.\.U\+([0-9A-F]{4,6}))?$")
HEX64_RE = re.compile(r"^[0-9a-f]{64}$")

# Machine-specific or harness-specific substrings that must not appear in
# portable committed artifacts.
FORBIDDEN_TEXT = [
    "C:\\",
    "C:/",
    "dgps4-cache",
    "\\Users\\",
    "/Users/",
    "/home/",
    "agent-43",
]


class VerifyError(Exception):
    pass


def require(cond: bool, message: str) -> None:
    if not cond:
        raise VerifyError(message)


def eq(actual: Any, expected: Any, label: str) -> None:
    if actual != expected:
        raise VerifyError(
            "%s mismatch:\n  actual:   %r\n  expected: %r"
            % (label, str(actual)[:400], str(expected)[:400])
        )


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def compress_codepoints(cps: Any) -> List[str]:
    vals = sorted(set(int(c) for c in cps))
    if not vals:
        return []
    out: List[str] = []
    start = prev = vals[0]
    for cp in vals[1:]:
        if cp == prev + 1:
            prev = cp
            continue
        out.append("U+%04X" % start if start == prev else "U+%04X..U+%04X" % (start, prev))
        start = prev = cp
    out.append("U+%04X" % start if start == prev else "U+%04X..U+%04X" % (start, prev))
    return out


def sorted_counts(counter: Dict[str, int]) -> Dict[str, int]:
    return {k: counter[k] for k in sorted(counter)}


def read_text_strict(out_dir: Path) -> Dict[str, str]:
    present = sorted(p.name for p in out_dir.iterdir() if p.is_file())
    eq(present, ALL_FILES, "files in %s" % out_dir)
    texts: Dict[str, str] = {}
    for name in ALL_FILES:
        path = out_dir / name
        raw = path.read_bytes()
        require(len(raw) > 0, "%s is empty" % name)
        require(
            len(raw) <= MAX_REPO_FILE_BYTES,
            "%s is %d bytes (> %d repo limit)" % (name, len(raw), MAX_REPO_FILE_BYTES),
        )
        require(not raw.startswith(b"\xef\xbb\xbf"), "%s starts with a UTF-8 BOM" % name)
        try:
            text = raw.decode("utf-8")
        except UnicodeDecodeError as exc:
            raise VerifyError("%s is not strict UTF-8: %s" % (name, exc)) from exc
        require("\r" not in text, "%s contains CR" % name)
        require("\t" not in text, "%s contains a tab" % name)
        require("\x00" not in text, "%s contains NUL" % name)
        require(text.endswith("\n"), "%s does not end with LF" % name)
        for needle in FORBIDDEN_TEXT:
            require(needle not in text, "%s contains forbidden string %r" % (name, needle))
        texts[name] = text
    return texts


def load_json_text(name: str, text: str) -> Any:
    try:
        return json.loads(text)
    except json.JSONDecodeError as exc:
        raise VerifyError("%s is not valid JSON: %s" % (name, exc)) from exc


def parse_and_validate_long_records(long_doc: Dict[str, Any]) -> Tuple[List[Dict[str, str]], Dict[str, Dict[str, str]]]:
    eq(set(long_doc), {"default_language", "languages", "records"}, "long JSON top-level keys")
    eq(long_doc["default_language"], DEFAULT_LANGUAGE, "long JSON default_language")
    eq(long_doc["languages"], sorted(EXPECTED_LANGUAGES), "long JSON languages")
    records = long_doc["records"]
    require(isinstance(records, list), "long JSON records must be a list")
    eq(len(records), EXPECTED_VALUES, "long JSON record count")

    seen_pairs = set()
    key_langs: Dict[str, List[str]] = {}
    key_ns: Dict[str, str] = {}
    values: Dict[str, Dict[str, str]] = {}
    total_chars = 0
    for idx, rec in enumerate(records):
        if not isinstance(rec, dict):
            raise VerifyError("record #%d is not an object" % idx)
        eq(set(rec), {"namespace", "key", "lang", "text"}, "record #%d fields" % idx)
        ns, key, lang, text = rec["namespace"], rec["key"], rec["lang"], rec["text"]
        require(isinstance(ns, str) and ns != "", "record #%d empty namespace" % idx)
        require(isinstance(key, str) and key != "", "record #%d empty key" % idx)
        require(lang in EXPECTED_LANGUAGES, "record #%d unexpected lang %r" % (idx, lang))
        require(isinstance(text, str) and text != "", "record #%d empty/non-string text" % idx)
        pair = (key, lang)
        require(pair not in seen_pairs, "duplicate (key, lang) pair %r" % (pair,))
        seen_pairs.add(pair)
        if key in key_ns:
            require(key_ns[key] == ns, "key %s appears with multiple namespaces" % key)
        key_ns[key] = ns
        key_langs.setdefault(key, []).append(lang)
        values.setdefault(ns + "." + key, {})[lang] = text
        total_chars += len(text)

    eq(len(key_langs), EXPECTED_KEYS, "long JSON unique key count")
    eq(len(values), EXPECTED_KEYS, "long JSON canonical key count")
    eq(len({r["namespace"] for r in records}), EXPECTED_UNIQUE_RAW_NAMESPACES, "unique raw namespaces")
    eq(total_chars, EXPECTED_CHARS, "long JSON total characters")
    for key, langs in key_langs.items():
        eq(langs, SOURCE_COLUMN_ORDER, "language order for key %s" % key)
    for full_key, trans in values.items():
        eq(set(trans), set(EXPECTED_LANGUAGES), "language set for %s" % full_key)

    # Records must be emitted as contiguous 15-language groups in table column
    # order, so every 15-record block shares one key/namespace.
    require(len(records) % 15 == 0, "record count is not a multiple of 15")
    for start in range(0, len(records), 15):
        block = records[start : start + 15]
        eq(sorted({r["key"] for r in block}), [block[0]["key"]], "block key at record %d" % start)
        eq(sorted({r["namespace"] for r in block}), [block[0]["namespace"]], "block namespace at record %d" % start)
        eq([r["lang"] for r in block], SOURCE_COLUMN_ORDER, "block language order at record %d" % start)
    # Blocks must not repeat a key.
    block_keys = [records[i]["key"] for i in range(0, len(records), 15)]
    eq(len(block_keys), EXPECTED_KEYS, "long JSON block count")
    eq(len(set(block_keys)), EXPECTED_KEYS, "long JSON distinct block keys")
    return records, values


def validate_csv_records(
    long_csv_text: str, wide_csv_text: str, records: List[Dict[str, str]], values: Dict[str, Dict[str, str]]
) -> None:
    rows = list(csv.reader(io.StringIO(long_csv_text, newline="")))
    require(len(rows) > 0, "long CSV has no header")
    eq(rows[0], ["namespace", "key", "lang", "text"], "long CSV header")
    eq(len(rows) - 1, EXPECTED_VALUES, "long CSV data row count")
    csv_records: List[Dict[str, str]] = []
    for idx, row in enumerate(rows[1:], start=2):
        eq(len(row), 4, "long CSV row %d width" % idx)
        csv_records.append({"namespace": row[0], "key": row[1], "lang": row[2], "text": row[3]})
    eq(csv_records, records, "long CSV vs long JSON records")

    header = ["key", DEFAULT_LANGUAGE] + [l for l in sorted(EXPECTED_LANGUAGES) if l != DEFAULT_LANGUAGE]
    wide_rows = list(csv.reader(io.StringIO(wide_csv_text, newline="")))
    eq(wide_rows[0], header, "wide CSV header")
    eq(len(wide_rows) - 1, EXPECTED_KEYS, "wide CSV data row count")
    seen = {}
    for idx, row in enumerate(wide_rows[1:], start=2):
        eq(len(row), 1 + len(EXPECTED_LANGUAGES), "wide CSV row %d width" % idx)
        key = row[0]
        require(key not in seen, "wide CSV duplicate key %s" % key)
        entry = {lang: cell for lang, cell in zip(header[1:], row[1:])}
        seen[key] = entry
    eq(seen, values, "wide CSV vs long JSON matrix")


def validate_loc_import(
    out_dir: Path, values: Dict[str, Dict[str, str]], dgloc_text: str, wide_csv_text: str
) -> None:
    try:
        tj = loc_import.import_records(out_dir / "localization_long.json", default_language=DEFAULT_LANGUAGE)
        tc = loc_import.import_records(out_dir / "localization_long.csv", default_language=DEFAULT_LANGUAGE)
    except loc_import.ImportProblem as exc:
        raise VerifyError("loc_import rejected committed long files: %s" % exc) from exc
    eq(tj.entries, values, "loc_import JSON entries")
    eq(tc.entries, values, "loc_import CSV entries")
    eq(tj.entries, tc.entries, "loc_import JSON vs CSV entries")
    eq(tj.default_language, DEFAULT_LANGUAGE, "loc_import JSON default_language")
    eq(tc.default_language, DEFAULT_LANGUAGE, "loc_import CSVs default_language")
    eq(tj.fallback, {}, "loc_import JSON fallback")
    eq(tj.languages(), sorted(EXPECTED_LANGUAGES), "loc_import JSON languages()")
    expected_stats = {"records": EXPECTED_VALUES, "null_texts_skipped": 0, "conflicts_resolved": 0}
    eq(tj.stats, expected_stats, "loc_import JSON stats")
    eq(tc.stats, expected_stats, "loc_import CSV stats")
    eq(tj.render_json(), dgloc_text, "loc_import re-rendered dg-loc JSON")
    eq(tj.render_csv(), wide_csv_text, "loc_import re-rendered wide CSV")


def compute_unicode(records: List[Dict[str, str]]) -> Dict[str, Any]:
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
    percent_values = percent_occurrences = printf_values = printf_occurrences = 0
    brace_values = brace_occurrences = markup_values = markup_occurrences = 0
    brace_key_langs: Dict[str, Dict[str, Any]] = {}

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
        try:
            text.encode("utf-8")
        except UnicodeEncodeError:
            utf8_valid = False
        if not unicodedata.is_normalized("NFC", text):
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
            if (0xFDD0 <= cp <= 0xFDEF) or ((cp & 0xFFFF) in (0xFFFE, 0xFFFF)):
                st["noncharacter_occurrences"] += 1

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

    languages_out: Dict[str, Any] = {}
    glyph_sets: Dict[str, List[int]] = {}
    for lang in sorted(per_lang):
        st = per_lang[lang]
        glyph_cps = sorted(st["glyph_codepoints"])
        glyph_sets[lang] = glyph_cps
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

    union_cps = sorted(global_glyph_cps)
    totals = {
        "tables": EXPECTED_TABLES,
        "keys": EXPECTED_KEYS,
        "languages": len(languages_out),
        "values": len(records),
        "characters": sum(v["characters"] for v in languages_out.values()),
        "non_empty_values": len(records),
        "empty_values": sum(1 for r in records if r["text"] == ""),
        "newline_occurrences": sum(v["newline_occurrences"] for v in languages_out.values()),
        "newline_values": sum(v["newline_values"] for v in languages_out.values()),
        "control_char_occurrences": sorted_counts(global_controls),
        "non_bmp_char_occurrences": len(global_non_bmp),
        "unique_glyph_codepoints": len(union_cps),
        "all_values_nfc": nfc_all,
        "leading_whitespace_values": sum(v["leading_whitespace_values"] for v in languages_out.values()),
        "trailing_whitespace_values": sum(v["trailing_whitespace_values"] for v in languages_out.values()),
    }
    brace_keys_out = [
        {
            "key": key,
            "occurrences": slot["occurrences"],
            "languages": sorted(slot["languages"]),
            "language_count": len(slot["languages"]),
        }
        for key, slot in sorted(brace_key_langs.items())
    ]
    placeholders = {
        "percent_sign_values": percent_values,
        "percent_sign_occurrences": percent_occurrences,
        "printf_style_format_values": printf_values,
        "printf_style_format_occurrences": printf_occurrences,
        "brace_placeholder_values": brace_values,
        "brace_placeholder_occurrences": brace_occurrences,
        "brace_placeholder_keys": brace_keys_out,
        "html_xml_tag_like_values": markup_values,
        "html_xml_tag_like_occurrences": markup_occurrences,
    }
    return {
        "languages": languages_out,
        "glyph_sets": glyph_sets,
        "totals": totals,
        "normalization": {
            "form": "NFC",
            "all_values_nfc": nfc_all,
            "nfc_violations_total": sum(v["nfc_violations"] for v in languages_out.values()),
        },
        "categories_total": sorted_counts(global_categories),
        "union": {
            "glyph_codepoint_count": len(union_cps),
            "glyph_codepoint_ranges": compress_codepoints(union_cps),
            "control_chars": sorted_counts(global_controls),
            "non_bmp_codepoints": [],
        },
        "anomalies": whitespace_anomalies,
        "placeholders": placeholders,
        "utf8_valid": utf8_valid,
    }


def validate_unicode_audit(unicode_audit: Dict[str, Any], computed: Dict[str, Any]) -> None:
    eq(unicode_audit["schema"], "dgps4.localization_extracts.unicode_audit/1", "unicode schema")
    eq(unicode_audit["task"], "e07", "unicode task")
    eq(unicode_audit["languages"], computed["languages"], "unicode per-language audit")
    eq(unicode_audit["totals"], computed["totals"], "unicode totals")
    eq(unicode_audit["normalization"], computed["normalization"], "unicode normalization")
    eq(unicode_audit["categories_total"], computed["categories_total"], "unicode categories_total")
    eq(unicode_audit["union"], computed["union"], "unicode union")
    eq(unicode_audit["anomalies"], computed["anomalies"], "unicode whitespace anomalies")

    enc = unicode_audit["encoding"]
    eq(enc["json_roundtrip_ok"], True, "unicode encoding.json_roundtrip_ok")
    eq(enc["utf8_encode_ok"], computed["utf8_valid"], "unicode encoding.utf8_encode_ok")
    eq(enc["replacement_char_occurrences"], 0, "unicode encoding.replacement_char_occurrences")
    eq(enc["replacement_chars_checked"], True, "unicode encoding.replacement_chars_checked")
    require("UTF-8" in enc["output_encoding"] and "LF" in enc["output_encoding"], "unicode output encoding note")

    totals = computed["totals"]
    eq(totals["tables"], EXPECTED_TABLES, "unicode totals.tables")
    eq(totals["keys"], EXPECTED_KEYS, "unicode totals.keys")
    eq(totals["languages"], len(EXPECTED_LANGUAGES), "unicode totals.languages")
    eq(totals["values"], EXPECTED_VALUES, "unicode totals.values")
    eq(totals["characters"], EXPECTED_CHARS, "unicode totals.characters")
    eq(totals["empty_values"], 0, "unicode totals.empty_values")
    eq(totals["newline_occurrences"], EXPECTED_NEWLINE_OCCURRENCES, "unicode totals.newline_occurrences")
    eq(totals["newline_values"], EXPECTED_NEWLINE_VALUES, "unicode totals.newline_values")
    eq(totals["unique_glyph_codepoints"], EXPECTED_UNIQUE_GLYPHS, "unicode totals.unique_glyph_codepoints")
    eq(totals["all_values_nfc"], True, "unicode totals.all_values_nfc")
    eq(totals["leading_whitespace_values"], 0, "unicode totals.leading_whitespace_values")
    eq(totals["trailing_whitespace_values"], 4, "unicode totals.trailing_whitespace_values")
    eq(totals["control_char_occurrences"], {"U+000A": EXPECTED_NEWLINE_OCCURRENCES}, "unicode control chars")
    eq(totals["non_bmp_char_occurrences"], 0, "unicode non-BMP count")
    for lang, st in computed["languages"].items():
        eq(st["values"], EXPECTED_KEYS, "unicode %s values" % lang)
        eq(st["nfc_violations"], 0, "unicode %s nfc violations" % lang)
        eq(st["replacement_char_occurrences"], 0, "unicode %s replacement chars" % lang)
        eq(st["noncharacter_occurrences"], 0, "unicode %s noncharacters" % lang)
        eq(st["surrogate_occurrences"], 0, "unicode %s surrogates" % lang)
        eq(st["non_bmp_char_occurrences"], 0, "unicode %s non-BMP" % lang)
        eq(st["control_chars"], {"U+000A": st["newline_occurrences"]}, "unicode %s control chars" % lang)
    anomalies = computed["anomalies"]
    eq(len(anomalies), 4, "unicode trailing-whitespace anomaly count")
    for ex in anomalies:
        eq(ex["lang"], "ja", "unicode anomaly language")
        eq(ex["leading"], False, "unicode anomaly leading flag")
        eq(ex["trailing"], True, "unicode anomaly trailing flag")

    placeholders = unicode_audit["placeholders_and_markup"]
    require(isinstance(placeholders.get("note"), str) and placeholders["note"], "placeholder note missing")
    reduced = {k: v for k, v in placeholders.items() if k != "note"}
    eq(reduced, computed["placeholders"], "unicode placeholders_and_markup")
    eq(computed["placeholders"]["percent_sign_values"], 225, "percent-sign values")
    eq(computed["placeholders"]["printf_style_format_values"], 0, "printf-style placeholders")
    eq(computed["placeholders"]["brace_placeholder_values"], 45, "brace placeholder values")
    eq(
        [x["key"] for x in computed["placeholders"]["brace_placeholder_keys"]],
        ["SYS_05BTN_MNU_051", "SYS_05BTN_TURN_000", "SYS_05BTN_TURN_010"],
        "brace placeholder keys",
    )
    for item in computed["placeholders"]["brace_placeholder_keys"]:
        eq(item["language_count"], 15, "brace placeholder languages for %s" % item["key"])
    eq(computed["placeholders"]["html_xml_tag_like_values"], 0, "HTML/XML-like values")
    notes = unicode_audit.get("notes")
    require(isinstance(notes, list) and len(notes) >= 3, "unicode notes missing")
    for key in ("SYS_05BTN_MNU_051", "SYS_05BTN_TURN_000", "SYS_05BTN_TURN_010"):
        require(any(key in n for n in notes), "unicode note omits brace placeholder key %s" % key)


def parse_cmap_ranges(ranges: List[str], label: str) -> Tuple[int, int]:
    if not ranges:
        return 0, 0
    total = 0
    prev_end = -1
    for rng in ranges:
        m = CMAP_RANGE_RE.match(rng)
        require(m is not None, "%s invalid cmap range %r" % (label, rng))
        start = int(m.group(1), 16)
        end = int(m.group(2), 16) if m.group(2) else start
        require(start <= end <= 0x10FFFF, "%s out-of-order cmap range %r" % (label, rng))
        require(start > prev_end, "%s overlapping/unsorted cmap range %r" % (label, rng))
        total += end - start + 1
        prev_end = end
    return total, prev_end


def validate_fonts_audit(fonts: Dict[str, Any], computed: Dict[str, Any]) -> None:
    eq(fonts["schema"], "dgps4.localization_extracts.fonts_audit/1", "fonts schema")
    eq(fonts["task"], "e07", "fonts task")
    fonts_list = fonts["fonts"]
    require(isinstance(fonts_list, list), "fonts.fonts must be a list")
    eq(len(fonts_list), EXPECTED_FONTS, "fonts list length")
    ids = [f["id"] for f in fonts_list]
    eq(len(set(ids)), len(ids), "font ids unique")

    by_source: collections.Counter = collections.Counter()
    by_ext: collections.Counter = collections.Counter()
    format_counts: collections.Counter = collections.Counter()
    glyph_sum = 0
    for idx, f in enumerate(fonts_list):
        label = "font #%d (%s)" % (idx, f.get("file_name"))
        require(f["source"] in ("pak", "loose"), "%s invalid source" % label)
        by_source[f["source"]] += 1
        by_ext[f["extension"]] += 1
        cmap = f["cmap"]
        sel = cmap["selected_subtable"]
        format_counts[str(sel["format"])] += 1
        require(sel["format"] in (4, 12), "%s selected cmap format %r" % (label, sel["format"]))
        sub_sum, last_end = parse_cmap_ranges(cmap["ranges"], label)
        eq(sub_sum, cmap["codepoint_count"], "%s cmap range sum" % label)
        if cmap["ranges"]:
            eq(cmap["min_codepoint"], cmap["ranges"][0].split("..")[0], "%s min_codepoint" % label)
            eq(cmap["max_codepoint"], cmap["ranges"][-1].split("..")[-1], "%s max_codepoint" % label)
        else:
            eq(cmap["codepoint_count"], 0, "%s empty cmap count" % label)
        require(HEX64_RE.match(cmap["codepoints_sha256"]) is not None, "%s cmap sha256" % label)
        require(HEX64_RE.match(f["sha256"]["extracted_payload"]) is not None, "%s payload sha256" % label)
        require(HEX64_RE.match(f["sha256"]["font_data"]) is not None, "%s font sha256" % label)
        glyph_sum += cmap["codepoint_count"]

    summary = fonts["fonts_summary"]
    eq(summary["total"], EXPECTED_FONTS, "fonts summary total")
    eq(summary["by_source"], dict(sorted(by_source.items())), "fonts summary by_source")
    eq(summary["by_extension"], dict(sorted(by_ext.items())), "fonts summary by_extension")
    eq(summary["cmap_selected_format_counts"], dict(sorted(format_counts.items())), "fonts summary formats")
    eq(summary["all_cmaps_parsed"], True, "fonts summary all_cmaps_parsed")
    eq(summary["total_glyph_codepoints_sum"], glyph_sum, "fonts summary glyph sum")
    eq(glyph_sum, EXPECTED_FONT_GLYPH_SUM, "font glyph codepoint sum")
    eq(summary["by_source"], {"loose": 1, "pak": 47}, "fonts by source")
    eq(summary["by_extension"], {".ttf": 16, ".ufont": 32}, "fonts by extension")

    face_res = fonts["face_resolution"]
    eq(face_res["faces"], 24, "face_resolution faces")
    eq(face_res["resolved"], 24, "face_resolution resolved")
    eq(face_res["missing"], [], "face_resolution missing")
    eq(len(face_res["faces_by_file"]), 24, "face_resolution faces_by_file count")
    resolved_faces = set(face_res["faces_by_file"])

    composites = fonts["composite_fonts"]
    require(isinstance(composites, list), "composite_fonts must be a list")
    eq([c["name"] for c in composites], ["Font_Heading", "Font_Main"], "composite font names")
    for comp in composites:
        name = comp["name"]
        per_lang = comp["per_language"]
        eq(set(per_lang), set(EXPECTED_LANGUAGES), "%s per-language languages" % name)
        expected_summary = {
            "primary_face_missing_languages": 0,
            "primary_plus_default_fallback_missing_languages": 0,
            "all_faces_missing_languages": 0,
            "routed_unresolved_languages": 0,
            "routed_total_missing_glyphs": 0,
            "routed_total_inactive_only_glyphs": 0,
            "routed_total_fallback_required_glyphs": 0,
        }
        for lang in sorted(EXPECTED_LANGUAGES):
            e = per_lang[lang]
            glyphs = computed["glyph_sets"][lang]
            required = len(glyphs)
            eq(e["required_codepoint_count"], required, "%s %s required count" % (name, lang))
            expected_sha = sha256_bytes(",".join("%X" % c for c in glyphs).encode("ascii"))
            eq(e["required_codepoint_sha256"], expected_sha, "%s %s required sha256" % (name, lang))
            sp = e["single_primary_face"]
            eq(sp["covered_codepoint_count"] + sp["missing_count"], required, "%s %s single primary sum" % (name, lang))
            require(sp["missing_count"] > 0, "%s %s primary face unexpectedly covers all glyphs" % (name, lang))
            pdf = e["culture_default_fallback_union"]
            eq(pdf["covered_codepoint_count"] + pdf["missing_count"], required, "%s %s default/fallback sum" % (name, lang))
            union = e["all_composite_faces_union"]
            eq(union["covered_codepoint_count"] + union["missing_count"], required, "%s %s union sum" % (name, lang))
            eq(union["missing_count"], 0, "%s %s union coverage" % (name, lang))
            routed = e["routed"]
            eq(set(routed["resolved_counts"]), set(ROUTED_CATEGORIES), "%s %s routed categories" % (name, lang))
            eq(sum(routed["resolved_counts"].values()), required, "%s %s routed resolved sum" % (name, lang))
            eq(routed["fallback_resolved_count"], routed["resolved_counts"]["fallback_typeface"], "%s %s fallback count" % (name, lang))
            eq(routed["inactive_subtype_only_count"], routed["resolved_counts"]["inactive_subtype_only"], "%s %s inactive count" % (name, lang))
            eq(routed["missing_from_all_faces_count"], routed["resolved_counts"]["missing_from_all_faces"], "%s %s missing count" % (name, lang))
            eq(routed["missing_from_all_faces_count"], 0, "%s %s unresolved glyphs" % (name, lang))
            if sp["missing_count"] > 0:
                expected_summary["primary_face_missing_languages"] += 1
            if pdf["missing_count"] > 0:
                expected_summary["primary_plus_default_fallback_missing_languages"] += 1
            if union["missing_count"] > 0:
                expected_summary["all_faces_missing_languages"] += 1
            if routed["missing_from_all_faces_count"] > 0:
                expected_summary["routed_unresolved_languages"] += 1
            expected_summary["routed_total_missing_glyphs"] += routed["missing_from_all_faces_count"]
            expected_summary["routed_total_inactive_only_glyphs"] += routed["inactive_subtype_only_count"]
            expected_summary["routed_total_fallback_required_glyphs"] += routed["fallback_resolved_count"]
        eq(comp["summary"], expected_summary, "%s summary" % name)
        eq(comp["summary"]["routed_unresolved_languages"], 0, "%s routed unresolved languages" % name)
        eq(comp["summary"]["routed_total_missing_glyphs"], 0, "%s routed missing glyphs" % name)
        require(set(comp["default_faces"]) <= resolved_faces, "%s unknown default face" % name)
        require(set(comp["fallback_faces"]) <= resolved_faces, "%s unknown fallback face" % name)
        require(set(comp["all_faces"]) <= resolved_faces, "%s unknown composite face" % name)
        require(isinstance(comp["subtypes"], list) and len(comp["subtypes"]) > 0, "%s subtypes missing" % name)
        eq({s["order"] for s in comp["subtypes"]}, set(range(len(comp["subtypes"]))), "%s subtype order" % name)

    inv = fonts["font_inventory_crosscheck"]
    eq(inv["available"], True, "font inventory crosscheck available")
    eq(inv["expected_fonts"], EXPECTED_FONTS, "font inventory expected")
    eq(inv["live_fonts"], EXPECTED_FONTS, "font inventory live")
    eq(inv["matched_fonts"], EXPECTED_FONTS, "font inventory matched")
    eq(inv["mismatches"], [], "font inventory mismatches")
    fmap = fonts["font_map_crosscheck"]
    eq(fmap["pak_font_entries_in_map"], 50, "font map pak entries")
    eq(fmap["pak_font_entries_live"], 47, "font map live pak entries")
    eq(len(fmap["pak_metadata_tps_in_map"]), 3, "font map metadata tps count")
    eq(fmap["all_map_font_entries_present_in_pak"], True, "font map presence")


def validate_locres(
    locres: Dict[str, Any], records: List[Dict[str, str]], values: Dict[str, Dict[str, str]]
) -> None:
    eq(locres["schema"], "dgps4.localization_extracts.locres_comparison/1", "locres schema")
    eq(locres["task"], "e07", "locres task")
    eq(locres["values_committed"], False, "locres values_committed")
    files = locres["locres_files"]
    require(isinstance(files, list), "locres_files must be a list")
    eq(len(files), EXPECTED_LOCRES_FILES, "locres file count")

    totals = locres["locres_totals"]
    for key, expected in EXPECTED_LOCRES_TOTALS.items():
        eq(totals[key], expected, "locres_totals.%s" % key)
    eq(totals["version_counts"], {"1": 36, "3": 13}, "locres version_counts")
    eq(totals["pak_compression_counts"], {"Oodle": 26, "stored": 23}, "locres compression counts")
    eq(totals["all_valid"], True, "locres all_valid")

    version_counts: collections.Counter = collections.Counter()
    compression_counts: collections.Counter = collections.Counter()
    ctrl: collections.Counter = collections.Counter()
    by_res: Dict[str, Dict[str, Any]] = {}
    by_cul: Dict[str, Dict[str, Any]] = {}
    for idx, f in enumerate(files):
        label = "locres file #%d (%s)" % (idx, f.get("path"))
        require(f["path"].endswith(".locres"), "%s not .locres" % label)
        require(not f["path"].startswith("/") and ":" not in f["path"], "%s bad path" % label)
        eq(f["valid"], True, "%s valid" % label)
        eq(f["issues"], [], "%s issues" % label)
        eq(f["hash_ok"], True, "%s hash_ok" % label)
        eq(f["empty_value_count"], 0, "%s empty values" % label)
        eq(f["duplicate_qualified_keys"], 0, "%s duplicate keys" % label)
        eq(f["culture"], loc_import.normalize_language_tag(f["culture_raw"]), "%s culture canonical" % label)
        eq(f["owner"], f["resource"], "%s owner" % label)
        require(HEX64_RE.match(f["sha256"]) is not None, "%s sha256" % label)
        version_counts[str(f["version"])] += 1
        compression_counts[f["pak_compression"]] += 1
        for k, v in f["control_chars"].items():
            ctrl[k] += v
        r = by_res.setdefault(
            f["resource"],
            {
                "count": 0,
                "cultures": [],
                "versions": set(),
                "methods": set(),
                "entry_count": 0,
                "ns_sum": 0,
                "lut_sum": 0,
                "chars": 0,
                "nonascii_values": 0,
            },
        )
        r["count"] += 1
        r["cultures"].append(f["culture"])
        r["versions"].add(f["version"])
        r["methods"].add(f["pak_compression"])
        r["entry_count"] += f["entry_count"]
        r["ns_sum"] += f["namespace_count"]
        r["lut_sum"] += f["string_lut_count"]
        r["chars"] += f["total_characters"]
        r["nonascii_values"] += f["non_ascii_value_count"]
        c = by_cul.setdefault(
            f["culture"],
            {"count": 0, "resources": [], "entry_count": 0, "chars": 0},
        )
        c["count"] += 1
        c["resources"].append(f["resource"])
        c["entry_count"] += f["entry_count"]
        c["chars"] += f["total_characters"]

    eq(sum(f["entry_count"] for f in files), EXPECTED_LOCRES_ENTRIES, "locres entry sum")
    eq(sum(f["namespace_count"] for f in files), totals["namespace_count_sum"], "locres namespace sum")
    eq(sum(f["string_lut_count"] for f in files), totals["string_lut_count"], "locres lut sum")
    eq(sum(f["total_characters"] for f in files), totals["total_characters"], "locres chars sum")
    eq(sum(f["non_ascii_value_count"] for f in files), totals["non_ascii_value_count"], "locres nonascii values")
    eq(sum(f["non_ascii_char_count"] for f in files), totals["non_ascii_char_count"], "locres nonascii chars")
    eq(sum(f["non_bmp_char_occurrences"] for f in files), totals["non_bmp_char_occurrences"], "locres non-BMP")
    eq(dict(sorted(version_counts.items())), totals["version_counts"], "locres version_counts recomputed")
    eq(dict(sorted(compression_counts.items())), totals["pak_compression_counts"], "locres compression recomputed")
    eq(dict(sorted(ctrl.items())), totals["control_chars"], "locres control chars recomputed")
    eq(sum(1 for f in files if f["resource"] == "Engine"), totals["engine_file_count"], "locres engine count")
    eq(sum(1 for f in files if f["resource"] != "Engine"), totals["plugin_file_count"], "locres plugin count")

    cultures = sorted(by_cul)
    eq(locres["locres_cultures"], cultures, "locres_cultures")
    eq(cultures, [l for l in EXPECTED_LANGUAGES if l not in ("th", "zh-Hant")], "locres cultures expected")
    eq(locres["missing_game_languages_in_locres"], ["th", "zh-Hant"], "missing game languages in locres")
    eq(locres["extra_cultures_not_in_game_languages"], [], "extra locres cultures")

    coverage = locres["language_coverage"]
    eq(set(coverage), set(EXPECTED_LANGUAGES), "language_coverage languages")
    for lang in EXPECTED_LANGUAGES:
        res_list = sorted(by_cul.get(lang, {}).get("resources", []))
        expected = {
            "locres_present": lang in by_cul,
            "locres_file_count": by_cul.get(lang, {}).get("count", 0),
            "engine_locres_present": "Engine" in res_list,
            "plugin_locres_resources": [r for r in res_list if r != "Engine"],
            "plugin_locres_present": any(r != "Engine" for r in res_list),
        }
        eq(coverage[lang], expected, "language_coverage[%s]" % lang)
    eq(coverage["th"]["locres_present"], False, "th locres_present")
    eq(coverage["zh-Hant"]["locres_present"], False, "zh-Hant locres_present")

    eq(set(locres["by_resource"]), set(by_res), "by_resource keys")
    for res, exp in sorted(by_res.items()):
        actual = locres["by_resource"][res]
        eq(actual["resource"], res, "by_resource[%s].resource" % res)
        eq(actual["owner"], res, "by_resource[%s].owner" % res)
        eq(actual["locres_file_count"], exp["count"], "by_resource[%s].locres_file_count" % res)
        eq(actual["cultures"], sorted(exp["cultures"]), "by_resource[%s].cultures" % res)
        eq(actual["versions"], sorted(exp["versions"]), "by_resource[%s].versions" % res)
        eq(actual["compression_methods"], sorted(exp["methods"]), "by_resource[%s].compression_methods" % res)
        eq(actual["entry_count"], exp["entry_count"], "by_resource[%s].entry_count" % res)
        eq(actual["namespace_count_sum"], exp["ns_sum"], "by_resource[%s].namespace_count_sum" % res)
        eq(actual["string_lut_count"], exp["lut_sum"], "by_resource[%s].string_lut_count" % res)
        eq(actual["total_characters"], exp["chars"], "by_resource[%s].total_characters" % res)
        eq(actual["non_ascii_values"], exp["nonascii_values"], "by_resource[%s].non_ascii_values" % res)
        eq(actual["plugin"], res != "Engine", "by_resource[%s].plugin" % res)

    eq(set(locres["by_culture"]), set(by_cul), "by_culture keys")
    for cul, exp in sorted(by_cul.items()):
        actual = locres["by_culture"][cul]
        eq(actual["culture"], cul, "by_culture[%s].culture" % cul)
        eq(actual["locres_file_count"], exp["count"], "by_culture[%s].locres_file_count" % cul)
        eq(actual["resources"], sorted(exp["resources"]), "by_culture[%s].resources" % cul)
        eq(actual["entry_count"], exp["entry_count"], "by_culture[%s].entry_count" % cul)
        eq(actual["total_characters"], exp["chars"], "by_culture[%s].total_characters" % cul)
    eq(sum(x["entry_count"] for x in by_cul.values()), totals["entry_count"], "by_culture entry sum")
    eq(sum(x["chars"] for x in by_cul.values()), totals["total_characters"], "by_culture char sum")

    # LocMeta wiring and Engine compiled culture summary.
    lm = locres["locmeta"]
    lm_files = lm["files"]
    eq(lm["file_count"], len(lm_files), "locmeta file_count field")
    eq(len(lm_files), 4, "locmeta file count")
    lm_by_res = {m["resource"]: m for m in lm_files}
    eq(len(lm_by_res), len(lm_files), "locmeta resources unique")
    eq(set(lm_by_res), set(by_res), "locmeta resources match locres resources")
    for res, m in sorted(lm_by_res.items()):
        label = "locmeta[%s]" % res
        require(m["path"].endswith("/" + res + ".locmeta"), "%s path/resource wiring: %s" % (label, m["path"]))
        eq(m["valid"], True, "%s valid" % label)
        eq(m["issues"], [], "%s issues" % label)
        eq(m["parsed_bytes"] + m["trailing_zero_padding_bytes"], m["file_size"], "%s parsed bytes" % label)
        require(HEX64_RE.match(m["sha256"]) is not None, "%s sha256" % label)
        eq(locres["by_resource"][res]["locmeta"]["path"], m["path"], "%s linked from by_resource" % label)
        if res == "Engine":
            eq(m["compiled_cultures_present"], True, "Engine.locmeta compiled cultures present")
            eq(m["version"], 2, "Engine.locmeta version")
            eq(m["native_culture"], "en", "Engine.locmeta native_culture")
        else:
            eq(m["compiled_cultures_present"], False, "%s compiled cultures absent" % label)
            eq(m["compiled_cultures"], [], "%s compiled cultures empty" % label)
            eq(m["version"], 0, "%s version" % label)
    engine_lm = lm_by_res["Engine"]
    eq(
        locres["engines_compiled_cultures"]["engine_locmeta_compiled_cultures"],
        engine_lm["compiled_cultures"],
        "engine_locmeta_compiled_cultures",
    )
    eq(locres["engines_compiled_cultures"]["compiled_without_locres"], ["ar"], "compiled_without_locres")
    eq(locres["engines_compiled_cultures"]["engine_locres_without_compiled"], [], "engine_locres_without_compiled")
    require("ar" in lm["summary"], "locmeta summary mentions ar")

    overlap = locres["overlap_with_text_tables"]
    eq(overlap["table_key_count"], EXPECTED_KEYS, "overlap table_key_count")
    eq(len({r["key"] for r in records}), EXPECTED_KEYS, "records unique raw key count")
    eq(overlap["table_namespace_count"], len({r["namespace"] for r in records}), "overlap table_namespace_count")
    eq(overlap["table_namespace_count"], EXPECTED_UNIQUE_RAW_NAMESPACES, "overlap raw namespace count")
    eq(overlap["locres_unique_raw_key_count"], totals["unique_raw_key_count"], "overlap locres raw key count")
    eq(overlap["locres_unique_namespace_count"], totals["unique_namespace_count"], "overlap locres namespace count")
    eq(overlap["overlap_key_count"], 0, "overlap key count")
    eq(overlap["overlap_keys"], [], "overlap keys")
    eq(overlap["overlap_namespace_count"], 0, "overlap namespace count")
    eq(overlap["overlap_namespaces"], [], "overlap namespaces")
    eq(len(values), EXPECTED_KEYS, "values matrix key count")

    cat = locres["text_catalog_crosscheck"]
    eq(cat["passed"], True, "locres text_catalog_crosscheck passed")
    eq(cat["mismatches"], [], "locres text_catalog_crosscheck mismatches")
    eq(cat["locres_files_compared"], EXPECTED_LOCRES_FILES, "catalog locres files compared")
    eq(cat["locmeta_files_compared"], 4, "catalog locmeta files compared")


def validate_reference_comparison(ref: Dict[str, Any], manifest: Dict[str, Any]) -> None:
    eq(ref["schema"], "dgps4.localization_extracts.reference_comparison/1", "reference schema")
    eq(ref["task"], "e07", "reference task")
    eq(ref["passed"], True, "reference_comparison passed")
    checks = ref["checks"]
    eq(set(checks), {"e08_text_extracts", "b13_localization_map", "a12_text_catalog", "e02_font_inventory"}, "reference check names")
    for name, c in checks.items():
        eq(c["available"], True, "%s available" % name)
        eq(c["passed"], True, "%s passed" % name)

    e08 = checks["e08_text_extracts"]
    eq(e08["files_compared"], EXPECTED_TABLES, "e08 files compared")
    eq(e08["values_compared"], EXPECTED_VALUES, "e08 values compared")
    eq(e08["value_mismatches"], 0, "e08 value mismatches")
    eq(e08["value_mismatch_examples"], [], "e08 mismatch examples")
    eq(e08["key_mismatch_count"], 0, "e08 key mismatch")
    eq(e08["language_mismatch_count"], 0, "e08 language mismatch")
    eq(e08["index_total_keys"], EXPECTED_KEYS, "e08 index total keys")
    eq(len(e08["tables"]), EXPECTED_TABLES, "e08 tables entries")
    eq(sum(t["keys"] for t in e08["tables"]), EXPECTED_KEYS, "e08 table key sum")
    eq(sum(t["values_compared"] for t in e08["tables"]), EXPECTED_VALUES, "e08 table value sum")

    b13 = checks["b13_localization_map"]
    eq(b13["map_schema"], "dgps4.localization_map/1", "b13 map schema")
    eq(b13["keys_compared"], EXPECTED_KEYS, "b13 keys compared")
    eq(b13["missing_keys"], 0, "b13 missing keys")
    eq(b13["extra_keys"], 0, "b13 extra keys")
    eq(b13["key_table_or_namespace_mismatches"], 0, "b13 key/table mismatches")
    eq(b13["table_metadata_mismatches"], 0, "b13 table metadata mismatches")
    eq(b13["language_aggregate_mismatches"], 0, "b13 language aggregate mismatches")
    eq(b13["namespace_count_mismatches"], 0, "b13 namespace count mismatches")
    eq(b13["namespaces_compared"], EXPECTED_NAMESPACES, "b13 namespaces compared")

    a12 = checks["a12_text_catalog"]
    eq(a12["catalog_schema"], "dgps4.text_catalog.v1", "a12 catalog schema")
    eq(a12["game_text_totals_compared"], 8, "a12 game text totals compared")
    eq(a12["game_text_per_language_compared"], 15, "a12 per-language compared")
    eq(a12["game_text_assets_compared"], EXPECTED_TABLES, "a12 assets compared")
    eq(a12["game_text_mismatches"], 0, "a12 game text mismatches")
    eq(a12["locres_files_compared"], EXPECTED_LOCRES_FILES, "a12 locres files compared")
    eq(a12["locmeta_files_compared"], 4, "a12 locmeta files compared")
    eq(a12["locres_mismatches"], 0, "a12 locres mismatches")

    e02 = checks["e02_font_inventory"]
    eq(e02["live_fonts"], EXPECTED_FONTS, "e02 live fonts")
    eq(e02["expected_fonts"], EXPECTED_FONTS, "e02 expected fonts")
    eq(e02["matched_fonts"], EXPECTED_FONTS, "e02 matched fonts")
    eq(e02["mismatch_count"], 0, "e02 mismatch count")

    # reference_files hashes must match the actual committed reference files.
    ref_files = ref["reference_files"]
    require(isinstance(ref_files, dict) and ref_files, "reference_files missing")
    manifest_refs = {r["path"]: r for r in manifest["references"]}
    eq(set(ref_files) - set(manifest_refs), set(), "reference files missing from manifest")
    eq(set(manifest_refs) - set(ref_files), {"analysis/fonts/font_inventory.json"}, "manifest-only references")
    for rel, info in sorted(ref_files.items()):
        path = REPO_ROOT / rel
        require(path.is_file(), "reference file missing: %s" % rel)
        raw = path.read_bytes()
        eq(info["bytes"], len(raw), "reference %s bytes" % rel)
        eq(info["sha256"], sha256_bytes(raw), "reference %s sha256" % rel)
        eq(manifest_refs[rel]["bytes"], len(raw), "manifest reference %s bytes" % rel)
        eq(manifest_refs[rel]["sha256"], sha256_bytes(raw), "manifest reference %s sha256" % rel)


def validate_aggregates(
    agg: Dict[str, Any],
    records: List[Dict[str, str]],
    unicode_audit: Dict[str, Any],
    computed: Dict[str, Any],
    digest: str,
) -> None:
    eq(agg["schema"], "dgps4.localization_extracts.aggregates/1", "aggregates schema")
    eq(agg["task"], "e07", "aggregates task")
    totals = agg["totals"]
    expected_totals = {
        "tables": EXPECTED_TABLES,
        "keys": EXPECTED_KEYS,
        "languages": len(EXPECTED_LANGUAGES),
        "namespaces": EXPECTED_NAMESPACES,
        "values": EXPECTED_VALUES,
        "non_empty_values": EXPECTED_VALUES,
        "empty_values": 0,
        "characters": EXPECTED_CHARS,
        "newline_occurrences": EXPECTED_NEWLINE_OCCURRENCES,
        "newline_values": EXPECTED_NEWLINE_VALUES,
        "unique_glyph_codepoints": EXPECTED_UNIQUE_GLYPHS,
    }
    eq(totals, expected_totals, "aggregates totals")
    eq(agg["record_digest_sha256"], digest, "aggregates record_digest_sha256")
    eq(digest, EXPECTED_RECORD_DIGEST, "record digest")

    orders = agg["language_orders"]
    eq(orders["source_table_column_order"], SOURCE_COLUMN_ORDER, "source table column order")
    eq(orders["canonical_sorted_order"], sorted(EXPECTED_LANGUAGES), "canonical sorted order")
    raw_map = orders["raw_code_to_canonical"]
    for raw, canon in raw_map.items():
        eq(loc_import.normalize_language_tag(raw), canon, "raw language map %s" % raw)
    for lang in EXPECTED_LANGUAGES:
        require(lang in raw_map.values(), "missing canonical language in raw map: %s" % lang)

    tables = agg["tables"]
    require(isinstance(tables, list), "aggregates tables must be a list")
    eq(len(tables), EXPECTED_TABLES, "aggregates table count")
    table_names = [t["table"] for t in tables]
    eq(table_names, sorted(table_names), "aggregates tables sorted")
    eq(len(set(table_names)), EXPECTED_TABLES, "aggregates table names unique")
    namespaces = agg["namespaces"]
    require(isinstance(namespaces, list), "aggregates namespaces must be a list")
    eq(len(namespaces), EXPECTED_NAMESPACES, "aggregates namespace count")
    ns_ids = [n["id"] for n in namespaces]
    eq(ns_ids, sorted(ns_ids), "aggregates namespaces sorted")
    eq(len(set(ns_ids)), EXPECTED_NAMESPACES, "aggregates namespace ids unique")

    key_to_ns = {r["key"]: r["namespace"] for r in records}
    for t in tables:
        label = "table %s" % t["table"]
        eq(t["language_count"], len(EXPECTED_LANGUAGES), "%s language_count" % label)
        eq(len(t["raw_languages"]), len(EXPECTED_LANGUAGES), "%s raw_languages count" % label)
        eq(len(t["canonical_languages"]), len(EXPECTED_LANGUAGES), "%s canonical_languages count" % label)
        eq(
            [loc_import.normalize_language_tag(x) for x in t["raw_languages"]],
            t["canonical_languages"],
            "%s raw/canonical language mapping" % label,
        )
        eq(set(t["canonical_languages"]), set(EXPECTED_LANGUAGES), "%s canonical language set" % label)
        eq(t["value_count"], t["key_count"] * len(EXPECTED_LANGUAGES), "%s value_count" % label)
        eq(t["non_empty_value_count"], t["value_count"], "%s non_empty_value_count" % label)
        eq(t["empty_value_count"], 0, "%s empty_value_count" % label)
        eq(t["namespace_count"], len(t["namespaces"]), "%s namespace_count" % label)
        eq(t["namespace_count"], len(t["namespace_key_counts"]), "%s namespace_key_counts size" % label)
        eq(sum(t["namespace_key_counts"].values()), t["key_count"], "%s namespace key sum" % label)
        eq(t["namespaces"], sorted(t["namespaces"]), "%s namespaces sorted" % label)
        require(t["asset_path"].startswith("/Game/Bacchus/Text/DA_LocalizeTextData_"), "%s asset_path" % label)
        require(t["source_file"].endswith(".uasset"), "%s source_file" % label)
        require(HEX64_RE.match(t["asset_sha256"]) is not None, "%s asset_sha256" % label)
        require(HEX64_RE.match(t["keys_sha256"]) is not None, "%s keys_sha256" % label)
        expected_ns_counts = {
            n["namespace"]: n["key_count"] for n in namespaces if n["table"] == t["table"]
        }
        eq(t["namespace_key_counts"], expected_ns_counts, "%s namespace_key_counts vs namespaces" % label)
    eq(sum(t["key_count"] for t in tables), EXPECTED_KEYS, "table key sum")
    eq(sum(t["value_count"] for t in tables), EXPECTED_VALUES, "table value sum")
    eq(sum(t["total_value_chars"] for t in tables), EXPECTED_CHARS, "table character sum")
    eq(sum(t["namespace_count"] for t in tables), EXPECTED_NAMESPACES, "table namespace sum")

    ns_ids = {n["id"] for n in namespaces}
    eq(len(ns_ids), EXPECTED_NAMESPACES, "namespace id set size")
    raw_ns_chars = collections.Counter()
    raw_ns_values = collections.Counter()
    raw_ns_keys = collections.Counter()
    for r in records:
        raw_ns_chars[r["namespace"]] += len(r["text"])
        raw_ns_values[r["namespace"]] += 1
    seen_raw_keys = set()
    for r in records:
        if r["key"] not in seen_raw_keys:
            seen_raw_keys.add(r["key"])
            raw_ns_keys[r["namespace"]] += 1
    sum_ns_chars = collections.Counter()
    sum_ns_values = collections.Counter()
    sum_ns_keys = collections.Counter()
    for n in namespaces:
        label = "namespace %s" % n["id"]
        eq(n["id"], n["table"] + "/" + n["namespace"], "%s id composition" % label)
        eq(n["value_count"], n["key_count"] * len(EXPECTED_LANGUAGES), "%s value_count" % label)
        eq(n["full_canonical_key_prefix"], n["namespace"] + ".", "%s canonical prefix" % label)
        require(n["key_count"] >= 1, "%s empty namespace" % label)
        require(key_to_ns.get(n["first_key"]) == n["namespace"], "%s first_key" % label)
        require(key_to_ns.get(n["last_key"]) == n["namespace"], "%s last_key" % label)
        require(n["first_key"] <= n["last_key"], "%s key order" % label)
        sum_ns_chars[n["namespace"]] += n["characters"]
        sum_ns_values[n["namespace"]] += n["value_count"]
        sum_ns_keys[n["namespace"]] += n["key_count"]
    eq(dict(sum_ns_chars), dict(raw_ns_chars), "namespace characters by raw namespace")
    eq(dict(sum_ns_values), dict(raw_ns_values), "namespace values by raw namespace")
    eq(dict(sum_ns_keys), dict(raw_ns_keys), "namespace keys by raw namespace")
    eq(sum(n["key_count"] for n in namespaces), EXPECTED_KEYS, "namespace key sum")
    eq(sum(n["value_count"] for n in namespaces), EXPECTED_VALUES, "namespace value sum")
    eq(sum(n["characters"] for n in namespaces), EXPECTED_CHARS, "namespace character sum")

    langs = agg["languages"]
    require(isinstance(langs, list), "aggregates languages must be a list")
    eq([x["id"] for x in langs], sorted(EXPECTED_LANGUAGES), "aggregates language ids")
    for entry in langs:
        lang = entry["id"]
        st = computed["languages"][lang]
        label = "aggregate language %s" % lang
        raw_codes = entry["raw_codes_observed"]
        require(lang in raw_codes, "%s raw code missing canonical" % label)
        for raw in raw_codes:
            eq(loc_import.normalize_language_tag(raw), lang, "%s raw code %s" % (label, raw))
        for raw, canon in raw_map.items():
            if canon == lang:
                require(raw in raw_codes, "%s missing raw code %s" % (label, raw))
        eq(entry["tables"], EXPECTED_TABLES, "%s tables" % label)
        eq(entry["values"], EXPECTED_KEYS, "%s values" % label)
        eq(entry["characters"], st["characters"], "%s characters" % label)
        eq(entry["avg_chars_per_value"], st["avg_chars_per_value"], "%s avg chars" % label)
        eq(entry["max_chars"], st["max_chars"], "%s max chars" % label)
        eq(entry["max_value_key"], st["max_value_key"], "%s max value key" % label)
        eq(entry["newline_occurrences"], st["newline_occurrences"], "%s newline occurrences" % label)
        eq(entry["newline_values"], st["newline_values"], "%s newline values" % label)
        eq(entry["distinct_glyph_codepoints"], st["glyph_codepoint_count"], "%s glyph count" % label)
        eq(entry["non_ascii_chars"], st["non_ascii_chars"], "%s non-ascii chars" % label)
        eq(entry["ascii_chars"], st["ascii_chars"], "%s ascii chars" % label)
        eq(entry["characters"], unicode_audit["languages"][lang]["characters"], "%s vs unicode audit" % label)
    eq(sum(x["values"] for x in langs), EXPECTED_VALUES, "language value sum")
    eq(sum(x["characters"] for x in langs), EXPECTED_CHARS, "language character sum")

    ks = agg["key_space"]
    eq(ks["global_key_uniqueness"], True, "key_space.global_key_uniqueness")
    eq(ks["duplicate_raw_keys"], 0, "key_space.duplicate_raw_keys")
    eq(ks["duplicate_canonical_namespace_dot_key"], 0, "key_space.duplicate canonical keys")
    eq(ks["canonical_key_format"], "namespace + '.' + key", "key_space format")


def validate_manifest(
    manifest: Dict[str, Any],
    texts: Dict[str, str],
    out_dir: Path,
    agg: Dict[str, Any],
    computed: Dict[str, Any],
    digest: str,
    original_root: Path | None,
) -> None:
    eq(manifest["schema"], "dgps4.localization_extracts.manifest/1", "manifest schema")
    eq(manifest["task"], "e07", "manifest task")
    eq(manifest["default_language"], DEFAULT_LANGUAGE, "manifest default_language")
    eq(manifest["languages"]["canonical_sorted"], sorted(EXPECTED_LANGUAGES), "manifest languages sorted")
    eq(manifest["languages"]["source_table_column_order"], SOURCE_COLUMN_ORDER, "manifest table order")
    eq(
        manifest["languages"]["raw_code_to_canonical"],
        agg["language_orders"]["raw_code_to_canonical"],
        "manifest raw language map",
    )

    gen = manifest["generator"]
    eq(gen["path"], DEFAULT_GENERATOR, "manifest generator.path")
    gen_path = REPO_ROOT / gen["path"]
    require(gen_path.is_file(), "manifest generator script missing: %s" % gen["path"])
    gen_bytes = gen_path.read_bytes()
    eq(gen["bytes"], len(gen_bytes), "manifest generator bytes")
    eq(gen["sha256"], sha256_bytes(gen_bytes), "manifest generator sha256")

    eq(manifest["totals"], agg["totals"], "manifest totals vs aggregates")
    ext = manifest["extraction"]
    eq(ext["tables"], EXPECTED_TABLES, "manifest extraction.tables")
    eq(ext["keys"], EXPECTED_KEYS, "manifest extraction.keys")
    eq(ext["languages"], len(EXPECTED_LANGUAGES), "manifest extraction.languages")
    eq(ext["values"], EXPECTED_VALUES, "manifest extraction.values")
    eq(ext["characters"], EXPECTED_CHARS, "manifest extraction.characters")
    eq(ext["non_empty_values"], EXPECTED_VALUES, "manifest extraction.non_empty_values")
    eq(ext["empty_values"], 0, "manifest extraction.empty_values")
    eq(ext["newline_occurrences"], EXPECTED_NEWLINE_OCCURRENCES, "manifest extraction.newline_occurrences")
    eq(ext["unique_glyph_codepoints"], EXPECTED_UNIQUE_GLYPHS, "manifest extraction.unique_glyph_codepoints")
    eq(ext["record_digest_sha256"], digest, "manifest extraction.record_digest_sha256")
    rt = ext["roundtrip"]
    eq(rt["entries"], EXPECTED_KEYS, "manifest roundtrip entries")
    eq(rt["languages"], sorted(EXPECTED_LANGUAGES), "manifest roundtrip languages")
    for side in ("json_stats", "csv_stats"):
        eq(
            rt[side],
            {"records": EXPECTED_VALUES, "null_texts_skipped": 0, "conflicts_resolved": 0},
            "manifest roundtrip %s" % side,
        )

    outputs = manifest["outputs"]
    require(isinstance(outputs, list), "manifest outputs must be a list")
    eq([o["path"] for o in outputs], sorted(OUTPUT_FILES), "manifest output paths")
    for o in outputs:
        name = o["path"]
        raw = (out_dir / name).read_bytes()
        eq(o["bytes"], len(raw), "manifest %s bytes" % name)
        eq(o["sha256"], sha256_bytes(raw), "manifest %s sha256" % name)
        eq(o["kind"], OUTPUT_FILES[name], "manifest %s kind" % name)

    sources = manifest["sources"]
    require(isinstance(sources, list) and len(sources) >= 3, "manifest sources missing")
    source_paths = set()
    for s in sources:
        rel = s["path"]
        require(rel not in source_paths, "duplicate manifest source %s" % rel)
        source_paths.add(rel)
        require(not rel.startswith("/") and ":" not in rel and "\\" not in rel, "manifest source not relative POSIX: %s" % rel)
        require(".." not in rel.split("/"), "manifest source contains ..: %s" % rel)
        require(isinstance(s["bytes"], int) and s["bytes"] > 0, "manifest source bytes %s" % rel)
        require(HEX64_RE.match(s["sha256"]) is not None, "manifest source sha256 %s" % rel)
    for required_suffix in (
        "PUKEY_GODDESS_SHOT_TRICK/Content/Paks/PUKEY_GODDESS_SHOT_TRICK-Windows.utoc",
        "PUKEY_GODDESS_SHOT_TRICK/Content/Paks/PUKEY_GODDESS_SHOT_TRICK-Windows.ucas",
        "PUKEY_GODDESS_SHOT_TRICK/Content/Paks/PUKEY_GODDESS_SHOT_TRICK-Windows.pak",
    ):
        require(required_suffix in source_paths, "manifest sources missing %s" % required_suffix)
    if original_root is not None:
        for s in sources:
            p = original_root / s["path"]
            require(p.is_file(), "source file missing under original root: %s" % p)
            eq(p.stat().st_size, s["bytes"], "source bytes %s" % s["path"])
            eq(sha256_file(p), s["sha256"], "source sha256 %s" % s["path"])

    refs = manifest["references"]
    require(isinstance(refs, list) and len(refs) == 21, "manifest references count")
    for r in refs:
        rel = r["path"]
        require(not rel.startswith("/") and ":" not in rel and "\\" not in rel, "manifest reference not relative: %s" % rel)
        p = REPO_ROOT / rel
        require(p.is_file(), "manifest reference missing in repo: %s" % rel)
        raw = p.read_bytes()
        eq(r["bytes"], len(raw), "manifest reference bytes %s" % rel)
        eq(r["sha256"], sha256_bytes(raw), "manifest reference sha256 %s" % rel)

    omissions = manifest["omissions"]
    require(isinstance(omissions, list) and len(omissions) >= 4, "manifest omissions missing")
    joined = " ".join(omissions)
    for needle in (".locres", ".ufont"):
        require(needle in joined, "manifest omissions do not mention %s" % needle)


def verify(out_dir: Path, original_root: Path | None) -> Dict[str, Any]:
    out_dir = out_dir.resolve()
    require(out_dir.is_dir(), "extract directory not found: %s" % out_dir)
    texts = read_text_strict(out_dir)

    docs = {
        name: load_json_text(name, texts[name])
        for name in ALL_FILES
        if name.endswith(".json")
    }
    manifest = docs["manifest.json"]
    unicode_audit = docs["unicode_audit.json"]
    fonts_audit = docs["fonts_audit.json"]
    locres = docs["locres_comparison.json"]
    ref = docs["reference_comparison.json"]
    aggregates = docs["aggregates.json"]
    long_doc = docs["localization_long.json"]
    dgloc = docs["localization_dgloc.json"]

    records, values = parse_and_validate_long_records(long_doc)
    validate_csv_records(
        texts["localization_long.csv"], texts["localization_wide.csv"], records, values
    )
    validate_loc_import(
        out_dir, values, texts["localization_dgloc.json"], texts["localization_wide.csv"]
    )

    # Canonical dg-loc structure and values.
    eq(set(dgloc), {"format", "version", "default_language", "languages", "entries"}, "dgloc top-level keys")
    eq(dgloc["format"], "dg-loc", "dgloc format")
    eq(dgloc["version"], 1, "dgloc version")
    eq(dgloc["default_language"], DEFAULT_LANGUAGE, "dgloc default_language")
    eq(dgloc["languages"], sorted(EXPECTED_LANGUAGES), "dgloc languages")
    eq(dgloc["entries"], values, "dgloc entries")

    # Recompute record digest in extraction order.
    h = hashlib.sha256()
    for r in records:
        h.update(("%s\0%s\0%s\0%s\n" % (r["namespace"], r["key"], r["lang"], r["text"])).encode("utf-8"))
    digest = h.hexdigest()

    computed = compute_unicode(records)
    validate_unicode_audit(unicode_audit, computed)
    validate_aggregates(aggregates, records, unicode_audit, computed, digest)
    validate_fonts_audit(fonts_audit, computed)
    validate_locres(locres, records, values)
    validate_reference_comparison(ref, manifest)
    validate_manifest(manifest, texts, out_dir, aggregates, computed, digest, original_root)

    # manifest totals/unicode/fonts/locres cross-artifact agreement.
    eq(manifest["totals"]["values"], unicode_audit["totals"]["values"], "manifest vs unicode values")
    eq(manifest["extraction"]["record_digest_sha256"], aggregates["record_digest_sha256"], "digest cross-check")
    eq(fonts_audit["fonts_summary"]["total"], EXPECTED_FONTS, "fonts total cross-check")
    eq(locres["locres_totals"]["entry_count"], EXPECTED_LOCRES_ENTRIES, "locres entries cross-check")

    return {
        "out_dir": str(out_dir),
        "files": len(ALL_FILES),
        "records": len(records),
        "keys": len(values),
        "languages": len(EXPECTED_LANGUAGES),
        "chars": computed["totals"]["characters"],
        "glyphs": computed["totals"]["unique_glyph_codepoints"],
        "fonts": len(fonts_audit["fonts"]),
        "font_glyphs": fonts_audit["fonts_summary"]["total_glyph_codepoints_sum"],
        "locres_files": len(locres["locres_files"]),
        "locres_entries": locres["locres_totals"]["entry_count"],
        "sources_checked": len(manifest["sources"]) if original_root is not None else 0,
        "references_checked": len(manifest["references"]),
    }


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="Verify committed e07 localization extracts")
    parser.add_argument(
        "--dir",
        default=str(DEFAULT_DIR),
        help="directory containing the 10 committed artifacts (default: analysis/text/extracted)",
    )
    parser.add_argument(
        "--original-root",
        default=None,
        help="optional original cache root used to re-hash source files recorded in manifest.json",
    )
    args = parser.parse_args(argv)
    original_root = Path(args.original_root).resolve() if args.original_root else None
    try:
        info = verify(Path(args.dir), original_root)
    except VerifyError as exc:
        print("FAIL: %s" % exc, file=sys.stderr)
        return 1
    print("verified %d artifacts in %s" % (info["files"], info["out_dir"]))
    print(
        "  records: %d records, %d keys, %d languages, %d chars, %d glyph codepoints"
        % (info["records"], info["keys"], info["languages"], info["chars"], info["glyphs"])
    )
    print(
        "  fonts: %d fonts, %d cmap codepoints; locres: %d files, %d entries"
        % (info["fonts"], info["font_glyphs"], info["locres_files"], info["locres_entries"])
    )
    print(
        "  references verified: %d; original source hashes verified: %s"
        % (
            info["references_checked"],
            ("%d" % info["sources_checked"]) if original_root is not None else "skipped (no --original-root)",
        )
    )
    print("OK")
    return 0


if __name__ == "__main__":
    sys.exit(main())
