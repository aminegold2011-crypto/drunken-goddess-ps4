#!/usr/bin/env python3
"""Compile e07 localization extracts into the runtime dataset + asset fragment (x04).

Clean-room inputs (all committed under ``analysis/text/``):

  analysis/text/extracted/localization_long.json   primary canonical records
  analysis/text/extracted/localization_dgloc.json  e07 canonical dg-loc JSON
  analysis/text/extracted/localization_wide.csv    e07 canonical wide CSV
  analysis/text/extracted/aggregates.json          e07 counts / aggregates
  analysis/text/extracted/unicode_audit.json       e07 Unicode / placeholder audit
  analysis/text/extracted/locres_comparison.json   e07 locres exclusion evidence
  analysis/text/extracted/manifest.json            e07 output hashes
  analysis/text/localization_map.json              b13 UI language order / labels

The task brief names ``analysis/localization/...`` as the e07 output directory;
the actual committed e07 extracts live under ``analysis/text/extracted/`` and are
read unchanged. Engine/plugin ``.locres`` data is deliberately excluded: it is
separate boilerplate with zero key/namespace overlap with the 17 game tables.

Outputs (deterministic bytes; committed under the repository root):

  data/localization/localization.json               compact dg-loc v1 runtime payload
  data/localization/index.json                      metrics / fallback / provenance index
  analysis/localization/localization_fragment.json  dg.asset-fragment/1 entry

The payload has a fixed top-level field order, compact separators, ASCII-sorted
entries, canonical per-entry language order and a trailing LF. It is accepted
by d10's LocTable::parse_json / Localizer::load_json_file (src/text/loc_table.cpp).

Usage:
  python tools/assets/compile_localization.py            # write outputs
  python tools/assets/compile_localization.py --check    # verify committed bytes
  python tools/assets/compile_localization.py --quiet
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
import unicodedata
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any

TOOLS_DIR = Path(__file__).resolve().parent
REPO_ROOT = TOOLS_DIR.parents[1]
for _p in (str(TOOLS_DIR), str(REPO_ROOT / "tools" / "text")):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import compile_config_data as ccd  # noqa: E402
import loc_import  # noqa: E402


LONG_PATH = "analysis/text/extracted/localization_long.json"
DGLOC_PATH = "analysis/text/extracted/localization_dgloc.json"
WIDE_CSV_PATH = "analysis/text/extracted/localization_wide.csv"
AGGREGATES_PATH = "analysis/text/extracted/aggregates.json"
UNICODE_AUDIT_PATH = "analysis/text/extracted/unicode_audit.json"
LOCRES_COMPARISON_PATH = "analysis/text/extracted/locres_comparison.json"
E07_MANIFEST_PATH = "analysis/text/extracted/manifest.json"
MAP_PATH = "analysis/text/localization_map.json"

RUNTIME_SCHEMA_PATH = "schemas/localization/dg_loc_runtime.schema.json"
INDEX_SCHEMA_PATH = "schemas/localization/localization_index.schema.json"

PAYLOAD_PATH = "data/localization/localization.json"
INDEX_PATH = "data/localization/index.json"
FRAGMENT_PATH = "analysis/localization/localization_fragment.json"

FRAGMENT_SCHEMA = "dg.asset-fragment/1"
FRAGMENT_PRODUCER = "x04-localization/1.0"
GENERATED_UTC = "2026-12-29T00:00:00Z"
TASK_ID = "x04"

DEFAULT_LANGUAGE = "en"
LANGUAGES = (
    "de", "en", "es", "es-419", "fr", "it", "ja", "ko",
    "pl", "pt-BR", "ru", "th", "tr", "zh-Hans", "zh-Hant",
)
# Explicit fallback maps (English is the default and is omitted as a base).
FALLBACK_MAP: dict[str, tuple[str, ...]] = {
    "de": ("en",),
    "es": ("en",),
    "es-419": ("es", "en"),
    "fr": ("en",),
    "it": ("en",),
    "ja": ("en",),
    "ko": ("en",),
    "pl": ("en",),
    "pt-BR": ("en",),
    "ru": ("en",),
    "th": ("en",),
    "tr": ("en",),
    "zh-Hans": ("en",),
    "zh-Hant": ("en",),
}
KEY_RE = re.compile(r"^[A-Za-z0-9_-]+\.[A-Za-z0-9_-]+$")
HEX64_RE = re.compile(r"^[0-9a-f]{64}$")
BRACE_RE = re.compile(r"\{[A-Za-z0-9_]+\}")
PRINTF_RE = re.compile(r"%[-+0-9.#]*[sdifuxX]")
HTML_RE = re.compile(r"<[^>\s][^>]*>")

SOURCE_SPECS: tuple[tuple[str, str], ...] = (
    ("primary_records", LONG_PATH),
    ("canonical_dg_loc_json", DGLOC_PATH),
    ("canonical_wide_csv", WIDE_CSV_PATH),
    ("aggregates", AGGREGATES_PATH),
    ("unicode_audit", UNICODE_AUDIT_PATH),
    ("locres_comparison", LOCRES_COMPARISON_PATH),
    ("e07_manifest", E07_MANIFEST_PATH),
    ("language_map", MAP_PATH),
)
E07_MANIFEST_OUTPUTS = (
    "localization_long.json",
    "localization_dgloc.json",
    "localization_wide.csv",
    "aggregates.json",
    "unicode_audit.json",
    "locres_comparison.json",
)
SOURCE_NOTE = (
    "e07 localization extracts are committed under analysis/text/extracted/ "
    "(the brief's analysis/localization/ path referred to this output set); "
    "this index and the fragment under analysis/localization/ describe the "
    "compiled runtime payload. Engine/plugin .locres resources are excluded: "
    "they are separate boilerplate with zero overlap with game text."
)


class CompileError(RuntimeError):
    """Raised when inputs are malformed, inconsistent or fail validation."""


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def compact_bytes(obj: Any) -> bytes:
    """Deterministic compact UTF-8 JSON: insertion order, no spaces, LF + LF."""
    text = json.dumps(obj, ensure_ascii=False, separators=(",", ":"), sort_keys=False)
    return (text + "\n").encode("utf-8")


def canonical_bytes(obj: Any) -> bytes:
    """Deterministic metadata JSON: sorted keys, 2-space indent, LF + LF."""
    text = json.dumps(obj, ensure_ascii=False, sort_keys=True, indent=2)
    return (text + "\n").encode("utf-8")


def _read_bytes(repo_root: Path, rel_path: str) -> bytes:
    path = repo_root / rel_path
    if not path.is_file():
        raise CompileError(f"missing source file: {rel_path}")
    return path.read_bytes()


def _read_json(repo_root: Path, rel_path: str) -> Any:
    try:
        return json.loads(_read_bytes(repo_root, rel_path).decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise CompileError(f"invalid JSON in {rel_path}: {exc}") from exc


def _load_schema(repo_root: Path, rel_path: str) -> dict[str, Any]:
    schema = _read_json(repo_root, rel_path)
    if not isinstance(schema, dict):
        raise CompileError(f"{rel_path}: schema must be a JSON object")
    return schema


def _validate(instance: Any, schema: dict[str, Any], label: str) -> None:
    errors = ccd.validate_schema(instance, schema)
    if errors:
        head = "\n  ".join(errors[:12])
        more = "" if len(errors) <= 12 else f"\n  ... {len(errors) - 12} more"
        raise CompileError(f"{label}: schema validation failed:\n  {head}{more}")


def _source_entry(repo_root: Path, role: str, rel_path: str) -> dict[str, Any]:
    data = _read_bytes(repo_root, rel_path)
    return {
        "role": role,
        "path": rel_path,
        "bytes": len(data),
        "sha256": sha256_bytes(data),
    }


def _truncation_chain(tag: str) -> list[str]:
    """Mirror of dg::text::language_truncation_chain for normalized tags."""
    parts = tag.split("-")
    if not parts or any(not p for p in parts):
        return []
    chain = ["-".join(parts)]
    base_count = len(parts)
    for i in range(1, len(parts)):
        if len(parts[i]) == 1:
            base_count = i
            break
    for count in range(base_count, 0, -1):
        candidate = "-".join(parts[:count])
        if candidate != chain[0]:
            chain.append(candidate)
    return chain


def compute_lookup_chains(
    languages: tuple[str, ...],
    default_language: str,
    fallback_map: dict[str, tuple[str, ...]],
) -> dict[str, list[str]]:
    """Reproduce Localizer::lookup_chain (src/text/loc_runtime.cpp) exactly."""
    out: dict[str, list[str]] = {}
    for requested in languages:
        chain: list[str] = []
        seen: set[str] = set()
        expanded: set[str] = set()

        def append_fallbacks(tag: str) -> None:
            if tag in expanded:
                return
            expanded.add(tag)
            for target in fallback_map.get(tag, ()):  # no Localizer option fallbacks
                if target not in seen:
                    seen.add(target)
                    chain.append(target)
                append_fallbacks(target)

        def add_tag(tag: str) -> None:
            if tag not in seen:
                seen.add(tag)
                chain.append(tag)
            append_fallbacks(tag)

        for part in _truncation_chain(requested):
            add_tag(part)
        for part in _truncation_chain(default_language):
            add_tag(part)
        out[requested] = chain
    return out


def _check_fallback_semantics(
    default_language: str,
    languages: tuple[str, ...],
    fallback_map: dict[str, tuple[str, ...]],
) -> dict[str, list[str]]:
    if default_language not in languages:
        raise CompileError(f"default language {default_language!r} not declared")
    declared = set(languages)
    for base, targets in fallback_map.items():
        if base not in declared:
            raise CompileError(f"fallback base {base!r} is not declared")
        if base == default_language:
            raise CompileError("default language must not have a fallback entry")
        if not targets:
            raise CompileError(f"fallback chain for {base!r} is empty")
        if len(set(targets)) != len(targets):
            raise CompileError(f"fallback chain for {base!r} has duplicates")
        for target in targets:
            if target not in declared:
                raise CompileError(f"fallback target {target!r} for {base!r} is not declared")
            if target == base:
                raise CompileError(f"fallback chain for {base!r} references itself")

    visiting: set[str] = set()
    visited: set[str] = set()

    def visit(tag: str, trail: list[str]) -> None:
        if tag in visited:
            return
        if tag in visiting:
            raise CompileError(f"fallback cycle detected: {' -> '.join(trail + [tag])}")
        visiting.add(tag)
        for target in fallback_map.get(tag, ()):
            if target != default_language:
                visit(target, trail + [tag])
        visiting.remove(tag)
        visited.add(tag)

    for lang in languages:
        visit(lang, [])
    chains = compute_lookup_chains(languages, default_language, fallback_map)
    # Every chain starts with the requested tag, contains the default and has
    # no duplicates; all declared table tags appear in the payload.
    for lang, chain in chains.items():
        if chain[0] != lang or chain.count(lang) != 1:
            raise CompileError(f"unexpected lookup chain head for {lang!r}: {chain!r}")
        if len(set(chain)) != len(chain):
            raise CompileError(f"duplicate candidates in lookup chain for {lang!r}: {chain!r}")
        if default_language not in chain:
            raise CompileError(f"lookup chain for {lang!r} lacks default: {chain!r}")
    return chains


def _build_entries(repo_root: Path, map_json: dict[str, Any]) -> tuple[dict[str, dict[str, str]], dict[str, tuple[str, str, str]]]:
    long_obj = _read_json(repo_root, LONG_PATH)
    if not isinstance(long_obj, dict):
        raise CompileError(f"{LONG_PATH}: top-level JSON must be an object")
    if long_obj.get("default_language") != DEFAULT_LANGUAGE:
        raise CompileError(f"{LONG_PATH}: default_language must be {DEFAULT_LANGUAGE!r}")
    raw_languages = long_obj.get("languages")
    if not isinstance(raw_languages, list) or not all(isinstance(x, str) for x in raw_languages):
        raise CompileError(f"{LONG_PATH}: languages must be an array of strings")
    normalized_languages = [loc_import.normalize_language_tag(x) for x in raw_languages]
    if normalized_languages != list(LANGUAGES):
        raise CompileError(f"{LONG_PATH}: languages must equal canonical order {list(LANGUAGES)}")
    records = long_obj.get("records")
    if not isinstance(records, list) or not records:
        raise CompileError(f"{LONG_PATH}: records must be a non-empty array")

    key_index = map_json.get("key_index")
    if not isinstance(key_index, dict):
        raise CompileError(f"{MAP_PATH}: key_index missing")

    entries: dict[str, dict[str, str]] = {}
    key_meta: dict[str, tuple[str, str, str]] = {}
    for idx, rec in enumerate(records):
        where = f"{LONG_PATH}:records[{idx}]"
        if not isinstance(rec, dict) or set(rec.keys()) != {"namespace", "key", "lang", "text"}:
            raise CompileError(f"{where}: expected namespace/key/lang/text fields")
        namespace = rec["namespace"]
        raw_key = rec["key"]
        raw_lang = rec["lang"]
        text = rec["text"]
        if not all(isinstance(v, str) for v in (namespace, raw_key, raw_lang, text)):
            raise CompileError(f"{where}: namespace/key/lang/text must be strings")
        if not namespace or not raw_key:
            raise CompileError(f"{where}: empty namespace or key")
        try:
            lang = loc_import.normalize_language_tag(raw_lang)
            full_key = loc_import.join_key(namespace, raw_key)
        except loc_import.ImportProblem as exc:
            raise CompileError(f"{where}: {exc}") from exc
        if lang not in LANGUAGES:
            raise CompileError(f"{where}: language {raw_lang!r} normalizes to undeclared {lang!r}")
        if not KEY_RE.fullmatch(full_key):
            raise CompileError(f"{where}: key {full_key!r} does not match runtime key grammar")
        info = key_index.get(raw_key)
        if not isinstance(info, dict) or not isinstance(info.get("table"), str):
            raise CompileError(f"{where}: raw key {raw_key!r} missing from {MAP_PATH}:key_index")
        if info.get("namespace") != namespace:
            raise CompileError(f"{where}: namespace mismatch for raw key {raw_key!r}")
        table = info["table"]
        meta = (table, namespace, raw_key)
        if key_meta.setdefault(full_key, meta) != meta:
            raise CompileError(f"{where}: conflicting metadata for {full_key!r}")
        bucket = entries.setdefault(full_key, {})
        if lang in bucket:
            raise CompileError(f"{where}: duplicate value for {full_key!r} / {lang!r}")
        bucket[lang] = text

    if set(key_index.keys()) != {m[2] for m in key_meta.values()}:
        raise CompileError(f"{MAP_PATH}: key_index does not match raw keys in {LONG_PATH}")

    keys_sorted = sorted(entries)
    for key in keys_sorted:
        bucket = entries[key]
        missing = [lang for lang in LANGUAGES if lang not in bucket]
        if missing:
            raise CompileError(f"key {key!r} is missing languages: {missing}")
        if set(bucket.keys()) != set(LANGUAGES):
            raise CompileError(f"key {key!r} has undeclared languages: {sorted(set(bucket) - set(LANGUAGES))}")
    ordered_entries = {
        key: {lang: entries[key][lang] for lang in LANGUAGES}
        for key in keys_sorted
    }
    ordered_meta = {key: key_meta[key] for key in keys_sorted}
    return ordered_entries, ordered_meta


def _build_payload(repo_root: Path, ordered_entries: dict[str, dict[str, str]]) -> dict[str, Any]:
    payload: dict[str, Any] = {
        "format": loc_import.FORMAT_NAME,
        "version": loc_import.FORMAT_VERSION,
        "default_language": DEFAULT_LANGUAGE,
        "languages": list(LANGUAGES),
        "fallback": {base: list(FALLBACK_MAP[base]) for base in sorted(FALLBACK_MAP)},
        "entries": ordered_entries,
    }
    schema = _load_schema(repo_root, RUNTIME_SCHEMA_PATH)
    _validate(payload, schema, PAYLOAD_PATH)
    return payload


def _crosscheck_e07(repo_root: Path, ordered_entries: dict[str, dict[str, str]]) -> None:
    dgloc_raw = _read_bytes(repo_root, DGLOC_PATH)
    wide_raw = _read_bytes(repo_root, WIDE_CSV_PATH)
    try:
        imported = loc_import.import_records(repo_root / LONG_PATH)
    except loc_import.ImportProblem as exc:
        raise CompileError(f"cannot re-import {LONG_PATH}: {exc}") from exc
    if imported.default_language != DEFAULT_LANGUAGE:
        raise CompileError("loc_import default language mismatch")
    if sorted(imported.languages()) != list(LANGUAGES):
        raise CompileError("loc_import language set mismatch")
    if imported.fallback:
        raise CompileError("loc_import unexpectedly detected fallback in long JSON")
    if imported.entries != ordered_entries:
        raise CompileError("compiled entries differ from loc_import(long JSON)")
    if imported.render_json().encode("utf-8") != dgloc_raw:
        raise CompileError(f"loc_import rendering does not match {DGLOC_PATH} bytes")
    if imported.render_csv().encode("utf-8") != wide_raw:
        raise CompileError(f"loc_import rendering does not match {WIDE_CSV_PATH} bytes")

    dgloc_obj = _read_json(repo_root, DGLOC_PATH)
    if not isinstance(dgloc_obj, dict):
        raise CompileError(f"{DGLOC_PATH}: top-level must be object")
    if dgloc_obj.get("format") != loc_import.FORMAT_NAME or dgloc_obj.get("version") != loc_import.FORMAT_VERSION:
        raise CompileError(f"{DGLOC_PATH}: unexpected format/version")
    if dgloc_obj.get("default_language") != DEFAULT_LANGUAGE:
        raise CompileError(f"{DGLOC_PATH}: unexpected default language")
    if dgloc_obj.get("languages") != list(LANGUAGES):
        raise CompileError(f"{DGLOC_PATH}: languages differ from canonical order")
    if dgloc_obj.get("fallback"):
        raise CompileError(f"{DGLOC_PATH}: unexpected fallback map")
    if dgloc_obj.get("entries") != ordered_entries:
        raise CompileError(f"{DGLOC_PATH}: entries differ from compiled payload")
    if list(dgloc_obj.get("entries", {}).keys()) != sorted(ordered_entries):
        raise CompileError(f"{DGLOC_PATH}: entries are not in canonical key order")


def _audit_max_key(raw_key: str, map_json: dict[str, Any]) -> str:
    info = map_json["key_index"].get(raw_key)
    if not isinstance(info, dict):
        raise CompileError(f"audit max_value_key {raw_key!r} missing from key_index")
    return f"{info['namespace']}.{raw_key}"


def _compute_stats(
    repo_root: Path,
    ordered_entries: dict[str, dict[str, str]],
    ordered_meta: dict[str, tuple[str, str, str]],
    map_json: dict[str, Any],
    aggregates: dict[str, Any],
    audit: dict[str, Any],
) -> dict[str, Any]:
    keys = list(ordered_entries)
    if len(keys) != 1447:
        raise CompileError(f"expected 1447 keys, got {len(keys)}")

    # Per-language statistics and cross-check against unicode_audit.
    language_stats: dict[str, dict[str, Any]] = {}
    audit_langs = audit.get("languages", {})
    for lang in LANGUAGES:
        values = [ordered_entries[key][lang] for key in keys]
        chars = sum(len(v) for v in values)
        lengths = [len(v) for v in values]
        max_chars = max(lengths)
        max_keys = [k for k in keys if len(ordered_entries[k][lang]) == max_chars]
        if len(max_keys) != 1:
            raise CompileError(f"language {lang}: ambiguous max_chars tie: {max_keys[:4]}")
        max_value_key = max_keys[0]
        audit_lang = audit_langs.get(lang)
        if not isinstance(audit_lang, dict):
            raise CompileError(f"unicode_audit missing language {lang!r}")
        expected_max_key = _audit_max_key(audit_lang["max_value_key"], map_json)
        if max_value_key != expected_max_key:
            raise CompileError(
                f"language {lang}: max_value_key {max_value_key!r} != audit {expected_max_key!r}"
            )
        stats = {
            "values": len(values),
            "characters": chars,
            "max_chars": max_chars,
            "max_value_key": max_value_key,
            "newline_occurrences": sum(v.count("\n") for v in values),
            "newline_values": sum(1 for v in values if "\n" in v),
            "leading_whitespace_values": sum(1 for v in values if v[:1].isspace()),
            "trailing_whitespace_values": sum(1 for v in values if v[-1:].isspace()),
            "ascii_chars": sum(1 for v in values for ch in v if ord(ch) < 128),
            "non_ascii_chars": sum(1 for v in values for ch in v if ord(ch) >= 128),
            "distinct_glyph_codepoints": len(
                {ord(ch) for v in values for ch in v if unicodedata.category(ch) != "Cc"}
            ),
            "non_bmp_char_occurrences": sum(1 for v in values for ch in v if ord(ch) > 0xFFFF),
            "replacement_char_occurrences": sum(v.count("\ufffd") for v in values),
            "nfc_violations": sum(1 for v in values if unicodedata.normalize("NFC", v) != v),
        }
        audit_pairs = (
            ("values", "values"),
            ("characters", "characters"),
            ("max_chars", "max_chars"),
            ("newline_occurrences", "newline_occurrences"),
            ("newline_values", "newline_values"),
            ("leading_whitespace_values", "leading_whitespace_values"),
            ("trailing_whitespace_values", "trailing_whitespace_values"),
            ("ascii_chars", "ascii_chars"),
            ("non_ascii_chars", "non_ascii_chars"),
            ("distinct_glyph_codepoints", "glyph_codepoint_count"),
            ("non_bmp_char_occurrences", "non_bmp_char_occurrences"),
            ("replacement_char_occurrences", "replacement_char_occurrences"),
            ("nfc_violations", "nfc_violations"),
        )
        for ours, theirs in audit_pairs:
            if stats[ours] != audit_lang.get(theirs):
                raise CompileError(
                    f"language {lang}: {ours}={stats[ours]} != unicode_audit {theirs}={audit_lang.get(theirs)}"
                )
        language_stats[lang] = stats

    all_values = [ordered_entries[k][l] for k in keys for l in LANGUAGES]
    total_chars = sum(len(v) for v in all_values)
    empty_values = sum(1 for v in all_values if v == "")
    non_empty_values = len(all_values) - empty_values
    if empty_values:
        raise CompileError(f"found {empty_values} empty translation values; dataset requires zero")
    value_counts = Counter(all_values)
    unique_values = len(value_counts)
    duplicate_occurrences = len(all_values) - unique_values

    control_chars: Counter[str] = Counter()
    glyph_cps: set[int] = set()
    for v in all_values:
        for ch in v:
            cat = unicodedata.category(ch)
            if cat == "Cc":
                control_chars[f"U+{ord(ch):04X}"] += 1
            else:
                glyph_cps.add(ord(ch))
    control_map = {k: control_chars[k] for k in sorted(control_chars)}

    anomalies: list[dict[str, Any]] = []
    for key in keys:
        for lang in LANGUAGES:
            value = ordered_entries[key][lang]
            leading = bool(value[:1].isspace())
            trailing = bool(value[-1:].isspace())
            if leading or trailing:
                anomalies.append(
                    {
                        "key": key,
                        "language": lang,
                        "first_codepoint": f"U+{ord(value[0]):04X}",
                        "last_codepoint": f"U+{ord(value[-1]):04X}",
                        "leading": leading,
                        "trailing": trailing,
                    }
                )
    anomalies.sort(key=lambda r: (r["key"], r["language"]))

    # Cross-check trailing/leading anomalies against unicode_audit (raw keys).
    audit_anomalies = []
    for item in audit.get("anomalies", []):
        raw = item["key"]
        info = map_json["key_index"].get(raw)
        if not isinstance(info, dict):
            raise CompileError(f"anomaly key {raw!r} missing from key_index")
        audit_anomalies.append(
            (
                f"{info['namespace']}.{raw}",
                item["lang"],
                item["first_codepoint"],
                item["last_codepoint"],
                bool(item["leading"]),
                bool(item["trailing"]),
            )
        )
    ours_anomalies = [
        (a["key"], a["language"], a["first_codepoint"], a["last_codepoint"], a["leading"], a["trailing"])
        for a in anomalies
    ]
    if sorted(ours_anomalies) != sorted(audit_anomalies):
        raise CompileError("computed whitespace anomalies differ from unicode_audit")

    # Placeholder / markup scan, cross-checked with unicode_audit.
    brace_values = 0
    brace_occurrences = 0
    brace_keys: set[str] = set()
    brace_tokens: set[str] = set()
    percent_values = 0
    percent_occurrences = 0
    printf_values = 0
    html_values = 0
    for key in keys:
        for lang in LANGUAGES:
            value = ordered_entries[key][lang]
            tokens = BRACE_RE.findall(value)
            if tokens:
                brace_values += 1
                brace_occurrences += len(tokens)
                brace_keys.add(key)
                brace_tokens.update(tokens)
            if "%" in value:
                percent_values += 1
                percent_occurrences += value.count("%")
            if PRINTF_RE.search(value):
                printf_values += 1
            if HTML_RE.search(value):
                html_values += 1
    audit_ph = audit.get("placeholders_and_markup", {})
    audit_brace_keys = sorted(
        f"{map_json['key_index'][entry['key']]['namespace']}.{entry['key']}"
        for entry in audit_ph.get("brace_placeholder_keys", [])
    )
    if sorted(brace_keys) != audit_brace_keys:
        raise CompileError("brace placeholder key set differs from unicode_audit")
    for entry in audit_ph.get("brace_placeholder_keys", []):
        full = f"{map_json['key_index'][entry['key']]['namespace']}.{entry['key']}"
        if entry.get("occurrences") != 15 or entry.get("language_count") != 15:
            raise CompileError(f"unexpected placeholder audit count for {full!r}")
        if entry.get("languages") != list(LANGUAGES):
            raise CompileError(f"unexpected placeholder audit language list for {full!r}")
    ph_pairs = (
        ("brace_placeholder_values", brace_values),
        ("brace_placeholder_occurrences", brace_occurrences),
        ("percent_sign_values", percent_values),
        ("percent_sign_occurrences", percent_occurrences),
        ("printf_style_format_values", printf_values),
        ("html_xml_tag_like_values", html_values),
    )
    for field, ours in ph_pairs:
        if audit_ph.get(field) != ours:
            raise CompileError(f"placeholder scan {field}={ours} != unicode_audit {audit_ph.get(field)}")
    if not brace_keys:
        raise CompileError("no brace placeholder keys found")
    placeholders = {
        "tokens": sorted(brace_tokens),
        "value_count": brace_values,
        "keys": sorted(brace_keys),
        "percent_sign_values": percent_values,
        "printf_style_format_values": printf_values,
        "html_xml_tag_like_values": html_values,
    }

    # Table and namespace aggregates, cross-checked with e07 aggregates.
    table_keys: Counter[str] = Counter()
    table_chars: Counter[str] = Counter()
    table_ns: dict[str, set[str]] = defaultdict(set)
    raw_ns_tables: dict[str, set[str]] = defaultdict(set)
    ns_key_counts: Counter[tuple[str, str]] = Counter()
    for key in keys:
        table, namespace, _raw = ordered_meta[key]
        table_keys[table] += 1
        table_chars[table] += sum(len(v) for v in ordered_entries[key].values())
        table_ns[table].add(namespace)
        raw_ns_tables[namespace].add(table)
        ns_key_counts[(table, namespace)] += 1
    tables_stats = [
        {
            "table": table,
            "keys": table_keys[table],
            "values": table_keys[table] * len(LANGUAGES),
            "characters": table_chars[table],
            "namespace_count": len(table_ns[table]),
            "namespaces": sorted(table_ns[table]),
        }
        for table in sorted(table_keys)
    ]
    if len(tables_stats) != 17:
        raise CompileError(f"expected 17 tables, got {len(tables_stats)}")

    agg_tables = aggregates.get("tables", [])
    agg_by_table = {row["table"]: row for row in agg_tables}
    if set(agg_by_table) != set(table_keys):
        raise CompileError("table set differs from aggregates.json")
    for row in tables_stats:
        agg = agg_by_table[row["table"]]
        if agg.get("key_count") != row["keys"] or agg.get("value_count") != row["values"]:
            raise CompileError(f"table {row['table']}: key/value counts differ from aggregates.json")
        if agg.get("total_value_chars") != row["characters"]:
            raise CompileError(f"table {row['table']}: characters differ from aggregates.json")
        if agg.get("namespace_count") != row["namespace_count"]:
            raise CompileError(f"table {row['table']}: namespace_count differs from aggregates.json")
        if set(agg.get("namespaces", [])) != set(row["namespaces"]):
            raise CompileError(f"table {row['table']}: namespaces differ from aggregates.json")

    qualified = {(ordered_meta[k][0], ordered_meta[k][1]) for k in keys}
    agg_qualified = {(row["table"], row["namespace"]) for row in aggregates.get("namespaces", [])}
    if qualified != agg_qualified:
        raise CompileError("table-qualified namespace set differs from aggregates.json")
    for row in aggregates.get("namespaces", []):
        pair = (row["table"], row["namespace"])
        if ns_key_counts.get(pair) != row.get("key_count"):
            raise CompileError(f"namespace {pair}: key_count differs from aggregates.json")
    reused = [
        {"namespace": ns, "tables": sorted(tbls)}
        for ns, tbls in sorted(raw_ns_tables.items())
        if len(tbls) > 1
    ]
    namespaces = {
        "table_qualified": len(qualified),
        "unique_raw": len(raw_ns_tables),
        "raw_reused_across_tables": reused,
    }

    totals = {
        "tables": len(tables_stats),
        "keys": len(keys),
        "languages": len(LANGUAGES),
        "namespaces": len(qualified),
        "values": len(all_values),
        "non_empty_values": non_empty_values,
        "empty_values": empty_values,
        "characters": total_chars,
        "newline_occurrences": sum(st["newline_occurrences"] for st in language_stats.values()),
        "newline_values": sum(st["newline_values"] for st in language_stats.values()),
        "unique_glyph_codepoints": len(glyph_cps),
    }
    agg_totals = aggregates.get("totals", {})
    for field, value in totals.items():
        if agg_totals.get(field) != value:
            raise CompileError(f"totals.{field}={value} != aggregates.json {agg_totals.get(field)}")
    manifest = _read_json(repo_root, E07_MANIFEST_PATH)
    if manifest.get("totals") != agg_totals:
        raise CompileError("e07 manifest totals differ from aggregates.json")

    audit_totals = audit.get("totals", {})
    audit_pairs = (
        ("values", len(all_values)),
        ("characters", total_chars),
        ("non_empty_values", non_empty_values),
        ("empty_values", empty_values),
        ("newline_occurrences", totals["newline_occurrences"]),
        ("newline_values", totals["newline_values"]),
        ("unique_glyph_codepoints", len(glyph_cps)),
        ("leading_whitespace_values", sum(st["leading_whitespace_values"] for st in language_stats.values())),
        ("trailing_whitespace_values", len(anomalies)),
        ("non_bmp_char_occurrences", sum(st["non_bmp_char_occurrences"] for st in language_stats.values())),
    )
    for field, ours in audit_pairs:
        if audit_totals.get(field) != ours:
            raise CompileError(f"unicode_audit totals.{field}={audit_totals.get(field)} != computed {ours}")
    if audit_totals.get("control_char_occurrences") != control_map:
        raise CompileError("unicode_audit control character counts differ")
    nfc_total = sum(st["nfc_violations"] for st in language_stats.values())
    if audit_totals.get("all_values_nfc") != (nfc_total == 0):
        raise CompileError("unicode_audit all_values_nfc mismatch")

    coverage = {
        "keys": len(keys),
        "languages": len(LANGUAGES),
        "slots": len(keys) * len(LANGUAGES),
        "present": len(all_values),
        "missing": len(keys) * len(LANGUAGES) - len(all_values),
        "empty": empty_values,
        "complete": empty_values == 0 and len(all_values) == len(keys) * len(LANGUAGES),
        "unique_values": unique_values,
        "duplicate_value_occurrences": duplicate_occurrences,
        "missing_by_language": {
            lang: sum(1 for key in keys if lang not in ordered_entries[key]) for lang in LANGUAGES
        },
        "empty_by_language": {
            lang: sum(1 for key in keys if ordered_entries[key].get(lang) == "") for lang in LANGUAGES
        },
    }

    return {
        "language_stats": language_stats,
        "control_chars": control_map,
        "anomalies": anomalies,
        "placeholders": placeholders,
        "tables_stats": tables_stats,
        "namespaces": namespaces,
        "totals": totals,
        "coverage": coverage,
    }


def _locres_excluded(repo_root: Path) -> dict[str, Any]:
    locres = _read_json(repo_root, LOCRES_COMPARISON_PATH)
    totals = locres.get("locres_totals", {})
    overlap = locres.get("overlap_with_text_tables", {})
    missing = locres.get("missing_game_languages_in_locres")
    if locres.get("values_committed") is not False:
        raise CompileError("locres_comparison must report values_committed=false")
    if totals.get("file_count") != 49 or totals.get("entry_count") != 863621:
        raise CompileError("locres file/entry counts differ from expected exclusion evidence")
    if totals.get("total_characters") != 30827650 or totals.get("all_valid") is not True:
        raise CompileError("locres character/validity stats differ from exclusion evidence")
    if overlap.get("overlap_key_count") != 0 or overlap.get("overlap_namespace_count") != 0:
        raise CompileError("locres overlap with game tables is no longer zero")
    if sorted(missing or []) != ["th", "zh-Hant"]:
        raise CompileError("locres missing game languages differ from expected")
    return {
        "reason": (
            "Engine/plugin .locres resources are excluded from the runtime bundle: "
            "49 files / 863621 entries are separate boilerplate with 0 overlapping "
            "keys and 0 overlapping namespaces with the 17 game text tables."
        ),
        "values_committed": False,
        "locres_file_count": totals["file_count"],
        "locres_entry_count": totals["entry_count"],
        "locres_total_characters": totals["total_characters"],
        "overlap_key_count": overlap["overlap_key_count"],
        "overlap_namespace_count": overlap["overlap_namespace_count"],
        "missing_game_languages_in_locres": sorted(missing),
    }


def _ui_languages(
    map_json: dict[str, Any], ordered_entries: dict[str, dict[str, str]]
) -> list[dict[str, Any]]:
    entries = map_json.get("languages")
    key_index = map_json.get("key_index")
    if not isinstance(entries, list) or len(entries) != 15 or not isinstance(key_index, dict):
        raise CompileError(f"{MAP_PATH}: expected 15 languages and key_index")
    if [row.get("order") for row in entries] != list(range(15)):
        raise CompileError(f"{MAP_PATH}: language order is not 0..14")
    ui_languages: list[dict[str, Any]] = []
    seen_ids: set[str] = set()
    for row in entries:
        analysis_id = row.get("id")
        label_key_raw = row.get("ui_label_key")
        label = row.get("ui_label")
        culture = row.get("supported_language_culture")
        if not all(isinstance(v, str) for v in (analysis_id, label_key_raw, label, culture)):
            raise CompileError(f"{MAP_PATH}: malformed language entry {row!r}")
        try:
            payload_id = loc_import.normalize_language_tag(analysis_id)
        except loc_import.ImportProblem as exc:
            raise CompileError(f"{MAP_PATH}: invalid language id {analysis_id!r}") from exc
        if payload_id not in LANGUAGES or payload_id in seen_ids:
            raise CompileError(f"{MAP_PATH}: invalid/duplicate payload language {payload_id!r}")
        seen_ids.add(payload_id)
        info = key_index.get(label_key_raw)
        if not isinstance(info, dict):
            raise CompileError(f"{MAP_PATH}: ui label key {label_key_raw!r} missing from key_index")
        full_key = f"{info['namespace']}.{label_key_raw}"
        if full_key not in ordered_entries:
            raise CompileError(f"UI label key {full_key!r} missing from payload")
        if set(ordered_entries[full_key].values()) != {label}:
            raise CompileError(f"UI label values for {full_key!r} differ from {label!r}")
        if payload_id == "es":
            if culture != "es-ES":
                raise CompileError(f"{MAP_PATH}: es culture must be es-ES, got {culture!r}")
        elif culture != payload_id:
            raise CompileError(f"{MAP_PATH}: culture for {payload_id!r} is {culture!r}")
        ui_languages.append(
            {
                "order": row["order"],
                "id": payload_id,
                "analysis_id": analysis_id,
                "supported_language_culture": culture,
                "key": full_key,
                "ui_label": label,
            }
        )
    if seen_ids != set(LANGUAGES):
        raise CompileError(f"{MAP_PATH}: UI languages incomplete: {sorted(set(LANGUAGES) - seen_ids)}")
    return ui_languages


def _verify_manifest_sources(repo_root: Path) -> None:
    manifest = _read_json(repo_root, E07_MANIFEST_PATH)
    outputs = manifest.get("outputs")
    if not isinstance(outputs, list):
        raise CompileError("e07 manifest outputs missing")
    by_name = {Path(str(row.get("path", ""))).name: row for row in outputs if isinstance(row, dict)}
    for name in E07_MANIFEST_OUTPUTS:
        row = by_name.get(name)
        if row is None:
            raise CompileError(f"e07 manifest missing output {name!r}")
        rel = f"analysis/text/extracted/{name}"
        data = _read_bytes(repo_root, rel)
        if row.get("bytes") != len(data) or row.get("sha256") != sha256_bytes(data):
            raise CompileError(f"e07 manifest hash/size mismatch for {name!r}")
    generator = manifest.get("generator")
    if not isinstance(generator, dict) or generator.get("path") != "tools/text/extract_localization.py":
        raise CompileError("e07 manifest generator metadata unexpected")


def build_index(repo_root: Path, payload: dict[str, Any], payload_bytes: bytes) -> dict[str, Any]:
    map_json = _read_json(repo_root, MAP_PATH)
    aggregates = _read_json(repo_root, AGGREGATES_PATH)
    audit = _read_json(repo_root, UNICODE_AUDIT_PATH)
    ordered_entries = payload["entries"]
    key_index = map_json.get("key_index", {})
    ordered_meta: dict[str, tuple[str, str, str]] = {}
    for key in ordered_entries:
        namespace, _, raw = key.partition(".")
        info = key_index.get(raw)
        if not isinstance(info, dict) or info.get("namespace") != namespace:
            raise CompileError(f"cannot resolve key metadata for {key!r}")
        ordered_meta[key] = (str(info["table"]), namespace, raw)
    stats = _compute_stats(repo_root, ordered_entries, ordered_meta, map_json, aggregates, audit)
    chains = _check_fallback_semantics(DEFAULT_LANGUAGE, LANGUAGES, FALLBACK_MAP)
    ui_languages = _ui_languages(map_json, ordered_entries)
    locres_excluded = _locres_excluded(repo_root)
    _verify_manifest_sources(repo_root)
    sources = [_source_entry(repo_root, role, rel) for role, rel in SOURCE_SPECS]

    index: dict[str, Any] = {
        "schema": "dg.localization.index/1",
        "task": TASK_ID,
        "producer": FRAGMENT_PRODUCER,
        "format": {
            "name": "dg-loc",
            "version": 1,
            "encoding": "utf-8",
            "serialization": "compact-fixed-order-json",
            "top_level_order": ["format", "version", "default_language", "languages", "fallback", "entries"],
            "runtime_parser": "src/text/loc_table.cpp",
        },
        "artifact": {
            "path": PAYLOAD_PATH,
            "bytes": len(payload_bytes),
            "sha256": sha256_bytes(payload_bytes),
            "keys": stats["totals"]["keys"],
            "languages": stats["totals"]["languages"],
            "values": stats["totals"]["values"],
            "characters": stats["totals"]["characters"],
            "fallback_entries": len(FALLBACK_MAP),
        },
        "source_note": SOURCE_NOTE,
        "default_language": DEFAULT_LANGUAGE,
        "languages": list(LANGUAGES),
        "language_aliases": {"es-ES": "es"},
        "ui_languages": ui_languages,
        "fallback": {
            "default": DEFAULT_LANGUAGE,
            "map": {base: list(FALLBACK_MAP[base]) for base in sorted(FALLBACK_MAP)},
            "lookup_chains": {lang: chains[lang] for lang in LANGUAGES},
        },
        "coverage": stats["coverage"],
        "totals": stats["totals"],
        "languages_stats": stats["language_stats"],
        "tables": stats["tables_stats"],
        "namespaces": stats["namespaces"],
        "placeholders": stats["placeholders"],
        "anomalies": {
            "leading_whitespace_values": sum(
                row["leading_whitespace_values"] for row in stats["language_stats"].values()
            ),
            "trailing_whitespace_values": len(stats["anomalies"]),
            "trailing_whitespace": stats["anomalies"],
            "control_chars": stats["control_chars"],
            "non_bmp_char_occurrences": sum(
                row["non_bmp_char_occurrences"] for row in stats["language_stats"].values()
            ),
            "replacement_char_occurrences": sum(
                row["replacement_char_occurrences"] for row in stats["language_stats"].values()
            ),
            "nfc_violations": sum(row["nfc_violations"] for row in stats["language_stats"].values()),
            "all_values_nfc": sum(row["nfc_violations"] for row in stats["language_stats"].values()) == 0,
        },
        "locres_excluded": locres_excluded,
        "sources": sources,
        "validation": {
            "schema_path": RUNTIME_SCHEMA_PATH,
            "schema_valid": True,
            "roundtrip_long_json": True,
            "crosscheck_dgloc_json": True,
            "crosscheck_wide_csv": True,
            "entries_in_canonical_key_order": True,
            "languages_per_entry": len(LANGUAGES),
            "fallback_valid": True,
            "match_e07_aggregates": True,
            "match_unicode_audit": True,
            "no_missing_entries": stats["coverage"]["missing"] == 0,
            "no_empty_entries": stats["coverage"]["empty"] == 0,
        },
    }
    schema = _load_schema(repo_root, INDEX_SCHEMA_PATH)
    _validate(index, schema, INDEX_PATH)
    return index


def build_fragment(payload_bytes: bytes) -> dict[str, Any]:
    return {
        "schema": FRAGMENT_SCHEMA,
        "producer": FRAGMENT_PRODUCER,
        "source_root": "../..",
        "generated_utc": GENERATED_UTC,
        "entries": [
            {
                "path": "data/localization/strings",
                "type": "data",
                "format": "json",
                "source": PAYLOAD_PATH,
                "residency": "preload",
                "priority": 60,
                "meta": {
                    "dataset": "localization",
                    "encoding": "utf-8",
                    "schema": "dg-loc/1",
                },
                "sha256": sha256_bytes(payload_bytes),
                "raw_size": len(payload_bytes),
                "note": (
                    "Compiled e07 runtime localization bundle: 17 tables, 1,447 canonical keys x 15 "
                    "languages (21,705 non-empty strings), dg-loc v1 compact deterministic JSON with "
                    "explicit fallback chains; consumed by r05/d10."
                ),
            }
        ],
    }


def compile_outputs(repo_root: Path = REPO_ROOT) -> dict[str, bytes]:
    """Build all three committed outputs in memory and validate every cross-check."""
    map_json = _read_json(repo_root, MAP_PATH)
    ordered_entries, _ordered_meta = _build_entries(repo_root, map_json)
    for entry in ordered_entries.values():
        for lang in LANGUAGES:
            if not entry[lang]:
                raise CompileError("empty translation value found")
    payload = _build_payload(repo_root, ordered_entries)
    payload_bytes = compact_bytes(payload)
    if b"\r" in payload_bytes:
        raise CompileError("payload contains a raw carriage return")
    _crosscheck_e07(repo_root, ordered_entries)
    index = build_index(repo_root, payload, payload_bytes)
    fragment = build_fragment(payload_bytes)
    return {
        PAYLOAD_PATH: payload_bytes,
        INDEX_PATH: canonical_bytes(index),
        FRAGMENT_PATH: canonical_bytes(fragment),
    }


def _parse_args(argv: list[str] | None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--repo-root", type=Path, default=REPO_ROOT, help="repository root (default: repository containing this tool)")
    parser.add_argument("--check", action="store_true", help="verify committed outputs match freshly compiled bytes without writing")
    parser.add_argument("--quiet", action="store_true", help="suppress success output")
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = _parse_args(argv)
    repo_root = args.repo_root.resolve()
    try:
        outputs = compile_outputs(repo_root)
    except CompileError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    if args.check:
        problems: list[str] = []
        for rel, expected in outputs.items():
            path = repo_root / rel
            if not path.is_file():
                problems.append(f"missing: {rel}")
                continue
            actual = path.read_bytes()
            if actual != expected:
                problems.append(
                    f"mismatch: {rel} (actual {len(actual)} B sha256 {sha256_bytes(actual)}, "
                    f"expected {len(expected)} B sha256 {sha256_bytes(expected)})"
                )
        if problems:
            for problem in problems:
                print(f"check failed: {problem}", file=sys.stderr)
            return 1
        if not args.quiet:
            for rel, data in outputs.items():
                print(f"ok {rel} {len(data)} bytes sha256={sha256_bytes(data)}")
        return 0
    for rel, data in outputs.items():
        path = repo_root / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
        if not args.quiet:
            print(f"wrote {rel} {len(data)} bytes sha256={sha256_bytes(data)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
