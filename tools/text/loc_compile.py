#!/usr/bin/env python3
"""Compile and validate extracted localization tables for the dg::text runtime.

This tool consumes either a canonical ``dg-loc`` v1 JSON table (as emitted by
e07 / ``tools/text/extract_localization.py`` or ``tools/text/loc_import.py``)
or a long-format JSON/CSV extract accepted by ``loc_import.py``. It validates
the table, audits placeholders, optionally selects a deterministic subset and
writes:

* ``dg-loc-compact`` v1 JSON - pooled strings plus per-entry indices aligned to
  the sorted language list. The renderer is byte-compatible with C++
  ``dg::text::LocTable::to_compact_json()``.
* optional canonical ``dg-loc`` v1 JSON - byte-compatible with C++
  ``LocTable::to_json()``.
* optional deterministic manifest JSON (``dg.loc-manifest/1``) recording source
  digests/counts, subset selection rules, placeholder audit and output hashes.

No original binaries/media are involved; only derived text tables are handled.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Sequence, Set, Tuple

TOOLS_DIR = Path(__file__).resolve().parent
if str(TOOLS_DIR) not in sys.path:
    sys.path.insert(0, str(TOOLS_DIR))

import loc_import  # noqa: E402

FORMAT_CANONICAL = "dg-loc"
FORMAT_COMPACT = "dg-loc-compact"
FORMAT_VERSION = 1
MANIFEST_SCHEMA = "dg.loc-manifest/1"
COMPILER_VERSION = "1.0"

PROFILE_R05_V1 = "r05-v1"

_ASCII_SPACE = " \t\n\r\f\v"
_TOP_LEVEL_CANONICAL = {
    "format",
    "version",
    "default_language",
    "languages",
    "fallback",
    "entries",
    "metadata",
    "description",
}
_TOP_LEVEL_COMPACT = _TOP_LEVEL_CANONICAL | {"strings"}

_R05_ANCHOR_KEYS = (
    "SYS_STARTUP.SYS_STARTUP_000",
    "SYS_VERSION.SYS_VERSION_000",
    "SYS_VERSION.SYS_VERSION_DEMO_000",
    "DEMO_LAST.DEMO_LAST_EXPLANATION",
)


class CompileProblem(Exception):
    """Raised when an input table or compiler option is invalid."""


@dataclass
class LocTableData:
    default_language: str
    # Declared languages, or None when no ``languages`` array was supplied.
    declared_languages: Optional[Set[str]]
    fallbacks: Dict[str, List[str]]
    # key -> canonical language -> UTF-8 text (present empty string preserved).
    entries: Dict[str, Dict[str, str]]

    def languages(self) -> List[str]:
        """Sorted union of declared/entry/fallback languages and default."""
        langs: Set[str] = {self.default_language}
        if self.declared_languages is not None:
            langs.update(self.declared_languages)
        for translations in self.entries.values():
            langs.update(translations.keys())
        for base, targets in self.fallbacks.items():
            langs.add(base)
            langs.update(targets)
        return sorted(langs)


class _ScratchTable:
    """Minimal strict table used with LocTableData validation helpers."""


# ---------------------------------------------------------------------------
# Validation helpers
# ---------------------------------------------------------------------------


def _check_utf8(value: str, where: str) -> str:
    if not isinstance(value, str):
        raise CompileProblem(f"{where}: expected a string, got {type(value).__name__}")
    try:
        value.encode("utf-8")
    except UnicodeEncodeError as exc:
        raise CompileProblem(f"{where}: string is not valid UTF-8/Unicode: {exc}") from exc
    return value


def validate_key(key: str, where: str = "key") -> str:
    """Mirror of C++ is_valid_key()/loc_import.validate_key()."""
    _check_utf8(key, where)
    if not key:
        raise CompileProblem(f"{where}: key must not be empty")
    if key[0] in _ASCII_SPACE or key[-1] in _ASCII_SPACE:
        raise CompileProblem(f"{where}: key {key!r} has leading/trailing whitespace")
    for ch in key:
        cp = ord(ch)
        if cp < 0x20 or cp == 0x7F:
            raise CompileProblem(f"{where}: key {key!r} contains an ASCII control character")
    return key


def normalize_language(raw: Any, where: str = "language") -> str:
    if not isinstance(raw, str):
        raise CompileProblem(f"{where}: language tag must be a string, got {type(raw).__name__}")
    try:
        return loc_import.normalize_language_tag(raw)
    except loc_import.ImportProblem as exc:
        raise CompileProblem(f"{where}: {exc}") from exc


def _strict_object_pairs(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise CompileProblem(f"duplicate JSON object key {key!r}")
        result[key] = value
    return result


def _reject_json_constant(name: str):
    raise CompileProblem(f"invalid JSON constant {name!r}")


def parse_json_strict(data: bytes, label: str) -> Any:
    try:
        text = data.decode("utf-8-sig")
    except UnicodeDecodeError as exc:
        raise CompileProblem(f"{label}: not valid UTF-8: {exc}") from exc
    try:
        return json.loads(
            text,
            object_pairs_hook=_strict_object_pairs,
            parse_constant=_reject_json_constant,
        )
    except CompileProblem:
        raise
    except json.JSONDecodeError as exc:
        raise CompileProblem(f"{label}: invalid JSON: {exc}") from exc


def _validate_fallback_map(raw: Any, declared: Optional[Set[str]], where: str) -> Dict[str, List[str]]:
    if raw is None:
        return {}
    if not isinstance(raw, dict):
        raise CompileProblem(f"{where}: fallback must be an object mapping language -> array")
    result: Dict[str, List[str]] = {}
    for raw_base, raw_targets in raw.items():
        base = normalize_language(raw_base, f"{where}.fallback key")
        if base in result:
            raise CompileProblem(f"{where}: duplicate fallback base language {base!r}")
        if not isinstance(raw_targets, list):
            raise CompileProblem(f"{where}: fallback chain for {base!r} must be an array")
        targets: List[str] = []
        seen: Set[str] = set()
        for raw_target in raw_targets:
            target = normalize_language(raw_target, f"{where}.fallback[{base!r}]")
            if target == base:
                raise CompileProblem(f"{where}: fallback chain for {base!r} references itself")
            if target in seen:
                raise CompileProblem(f"{where}: fallback chain for {base!r} lists {target!r} twice")
            seen.add(target)
            targets.append(target)
        if declared is not None:
            if base not in declared:
                raise CompileProblem(f"{where}: fallback base {base!r} is not in languages")
            for target in targets:
                if target not in declared:
                    raise CompileProblem(f"{where}: fallback target {target!r} is not in languages")
        result[base] = targets

    # Cycle check over the complete graph (mirrors LocTable::set_fallback).
    for start in result:
        stack = list(result[start])
        visited: Set[str] = set()
        while stack:
            node = stack.pop()
            if node == start:
                raise CompileProblem(f"{where}: fallback chain for {start!r} creates a cycle")
            if node in visited:
                continue
            visited.add(node)
            stack.extend(result.get(node, ()))
    return result


def parse_canonical_object(obj: Any, label: str = "<json>") -> LocTableData:
    if not isinstance(obj, dict):
        raise CompileProblem(f"{label}: top-level JSON value must be an object")
    for field in obj:
        if field not in _TOP_LEVEL_CANONICAL:
            raise CompileProblem(f"{label}: unknown top-level field {field!r}")
    for required in ("format", "version", "default_language", "entries"):
        if required not in obj:
            raise CompileProblem(f"{label}: missing required field {required!r}")
    if obj["format"] != FORMAT_CANONICAL:
        raise CompileProblem(f"{label}: field 'format' must be {FORMAT_CANONICAL!r}")
    version = obj["version"]
    if isinstance(version, bool) or not isinstance(version, (int, float)) or version != FORMAT_VERSION:
        raise CompileProblem(f"{label}: field 'version' must be {FORMAT_VERSION}")

    default_language = normalize_language(obj["default_language"], f"{label}.default_language")

    declared: Optional[Set[str]] = None
    if "languages" in obj:
        raw_langs = obj["languages"]
        if not isinstance(raw_langs, list):
            raise CompileProblem(f"{label}: field 'languages' must be an array of strings")
        declared = set()
        for idx, raw_lang in enumerate(raw_langs):
            lang = normalize_language(raw_lang, f"{label}.languages[{idx}]")
            if lang in declared:
                raise CompileProblem(f"{label}: duplicate language {lang!r} in 'languages'")
            declared.add(lang)
        if default_language not in declared:
            raise CompileProblem(
                f"{label}: default_language {default_language!r} is not listed in 'languages'"
            )

    raw_entries = obj["entries"]
    if not isinstance(raw_entries, dict):
        raise CompileProblem(f"{label}: field 'entries' must be an object")
    entries: Dict[str, Dict[str, str]] = {}
    for key, raw_translations in raw_entries.items():
        validate_key(key, f"{label}.entries key")
        if not isinstance(raw_translations, dict):
            raise CompileProblem(f"{label}: entry {key!r} must be an object of language -> string|null")
        translations: Dict[str, str] = {}
        seen_langs: Set[str] = set()
        for raw_lang, raw_text in raw_translations.items():
            lang = normalize_language(raw_lang, f"{label}.entries[{key!r}]")
            if lang in seen_langs:
                raise CompileProblem(f"{label}: duplicate language {lang!r} in entry {key!r}")
            seen_langs.add(lang)
            if declared is not None and lang not in declared:
                raise CompileProblem(
                    f"{label}: language {lang!r} in entry {key!r} is not listed in 'languages'"
                )
            if raw_text is None:
                continue
            text = _check_utf8(raw_text, f"{label}.entries[{key!r}][{lang!r}]")
            translations[lang] = text
        entries[key] = translations

    fallbacks = _validate_fallback_map(obj.get("fallback"), declared, label)
    return LocTableData(default_language, declared, fallbacks, entries)


def parse_compact_object(obj: Any, label: str = "<compact>") -> LocTableData:
    if not isinstance(obj, dict):
        raise CompileProblem(f"{label}: top-level JSON value must be an object")
    for field in obj:
        if field not in _TOP_LEVEL_COMPACT:
            raise CompileProblem(f"{label}: unknown top-level field {field!r}")
    for required in ("format", "version", "default_language", "languages", "strings", "entries"):
        if required not in obj:
            raise CompileProblem(f"{label}: missing required field {required!r}")
    if obj["format"] != FORMAT_COMPACT:
        raise CompileProblem(f"{label}: field 'format' must be {FORMAT_COMPACT!r}")
    version = obj["version"]
    if isinstance(version, bool) or not isinstance(version, (int, float)) or version != FORMAT_VERSION:
        raise CompileProblem(f"{label}: field 'version' must be {FORMAT_VERSION}")
    default_language = normalize_language(obj["default_language"], f"{label}.default_language")

    raw_langs = obj["languages"]
    if not isinstance(raw_langs, list):
        raise CompileProblem(f"{label}: field 'languages' must be an array of strings")
    ordered_languages: List[str] = []
    declared: Set[str] = set()
    for idx, raw_lang in enumerate(raw_langs):
        lang = normalize_language(raw_lang, f"{label}.languages[{idx}]")
        if lang in declared:
            raise CompileProblem(f"{label}: duplicate language {lang!r} in 'languages'")
        declared.add(lang)
        ordered_languages.append(lang)
    if default_language not in declared:
        raise CompileProblem(
            f"{label}: default_language {default_language!r} is not listed in 'languages'"
        )

    raw_strings = obj["strings"]
    if not isinstance(raw_strings, list):
        raise CompileProblem(f"{label}: field 'strings' must be an array of strings")
    pool: List[str] = []
    for idx, raw_text in enumerate(raw_strings):
        if not isinstance(raw_text, str):
            raise CompileProblem(f"{label}: field 'strings' must contain only strings")
        pool.append(_check_utf8(raw_text, f"{label}.strings[{idx}]"))

    raw_entries = obj["entries"]
    if not isinstance(raw_entries, dict):
        raise CompileProblem(f"{label}: field 'entries' must be an object")
    entries: Dict[str, Dict[str, str]] = {}
    for key, raw_indices in raw_entries.items():
        validate_key(key, f"{label}.entries key")
        if not isinstance(raw_indices, list):
            raise CompileProblem(
                f"{label}: entry {key!r} must be an array of string-pool indices aligned to languages"
            )
        if len(raw_indices) != len(ordered_languages):
            raise CompileProblem(
                f"{label}: entry {key!r} has {len(raw_indices)} indices but 'languages' has "
                f"{len(ordered_languages)}"
            )
        translations: Dict[str, str] = {}
        for lang, raw_index in zip(ordered_languages, raw_indices):
            if isinstance(raw_index, bool) or not isinstance(raw_index, int):
                raise CompileProblem(
                    f"{label}: entry {key!r} must contain only integer string-pool indices or -1"
                )
            if raw_index == -1:
                continue
            if raw_index < 0 or raw_index >= len(pool):
                raise CompileProblem(
                    f"{label}: entry {key!r} index {raw_index} is out of range for "
                    f"{len(pool)} string(s)"
                )
            translations[lang] = pool[raw_index]
        entries[key] = translations

    fallbacks = _validate_fallback_map(obj.get("fallback"), declared, label)
    return LocTableData(default_language, declared, fallbacks, entries)


def validate_table_data(table: LocTableData, label: str = "<table>") -> None:
    if not isinstance(table, LocTableData):
        raise CompileProblem(f"{label}: expected LocTableData")
    default = normalize_language(table.default_language, f"{label}.default_language")
    if default != table.default_language:
        raise CompileProblem(f"{label}: default_language is not canonical ({default!r})")
    if table.declared_languages is not None:
        for lang in table.declared_languages:
            canon = normalize_language(lang, f"{label}.languages")
            if canon != lang:
                raise CompileProblem(f"{label}: non-canonical language {lang!r}")
        if default not in table.declared_languages:
            raise CompileProblem(f"{label}: default_language {default!r} is not in languages")
    for key, translations in table.entries.items():
        validate_key(key, f"{label}.entries key")
        if not isinstance(translations, dict):
            raise CompileProblem(f"{label}: entry {key!r} must map language -> string")
        for lang, text in translations.items():
            canon = normalize_language(lang, f"{label}.entries[{key!r}]")
            if canon != lang:
                raise CompileProblem(f"{label}: non-canonical language {lang!r} in entry {key!r}")
            if table.declared_languages is not None and lang not in table.declared_languages:
                raise CompileProblem(
                    f"{label}: language {lang!r} in entry {key!r} is not declared"
                )
            _check_utf8(text, f"{label}.entries[{key!r}][{lang!r}]")
    _validate_fallback_map(table.fallbacks, table.declared_languages, label)


# ---------------------------------------------------------------------------
# Placeholder scanner/audit (mirrors C++ loc_formatter.cpp / loc_validation.cpp)
# ---------------------------------------------------------------------------


def _trim_spaces_tabs(text: str) -> str:
    begin = 0
    end = len(text)
    while begin < end and text[begin] in " \t":
        begin += 1
    while end > begin and text[end - 1] in " \t":
        end -= 1
    return text[begin:end]


def _is_name_start(ch: str) -> bool:
    return ("a" <= ch <= "z") or ("A" <= ch <= "Z") or ch == "_"


def _is_name_char(ch: str) -> bool:
    return _is_name_start(ch) or ("0" <= ch <= "9") or ch in ".-"


def scan_placeholders(text: str) -> Dict[str, Any]:
    """Mirror of C++ dg::text::scan_placeholders()."""
    placeholders: List[str] = []
    occurrences = 0
    errors: List[str] = []
    pos = 0
    n = len(text)

    def byte_offset(char_index: int) -> int:
        return len(text[:char_index].encode("utf-8"))

    while pos < n:
        ch = text[pos]
        if ch == "{":
            if pos + 1 < n and text[pos + 1] == "{":
                pos += 2
                continue
            close = pos + 1
            while close < n and text[close] not in "}{":
                close += 1
            if close >= n or text[close] == "{":
                errors.append(
                    "unclosed or nested placeholder starting at byte offset "
                    + str(byte_offset(pos))
                )
                pos += 1
                continue
            inner = _trim_spaces_tabs(text[pos + 1 : close])
            if inner == "":
                errors.append("empty placeholder at byte offset " + str(byte_offset(pos)))
                pos = close + 1
                continue
            if all("0" <= c <= "9" for c in inner):
                canonical = inner == "0" or not inner.startswith("0")
                if not canonical:
                    errors.append(
                        "invalid positional placeholder {" + inner + "} at byte offset "
                        + str(byte_offset(pos))
                    )
                else:
                    placeholders.append("{" + inner + "}")
                    occurrences += 1
                pos = close + 1
                continue
            valid_name = bool(inner) and _is_name_start(inner[0])
            for c in inner[1:]:
                if not _is_name_char(c):
                    valid_name = False
                    break
            if not valid_name:
                errors.append(
                    "invalid placeholder name {" + inner + "} at byte offset "
                    + str(byte_offset(pos))
                )
            else:
                placeholders.append("{" + inner + "}")
                occurrences += 1
            pos = close + 1
            continue
        if ch == "}":
            if pos + 1 < n and text[pos + 1] == "}":
                pos += 2
                continue
            errors.append("unmatched '}' at byte offset " + str(byte_offset(pos)))
            pos += 1
            continue
        pos += 1

    placeholders = sorted(set(placeholders))
    return {"placeholders": placeholders, "occurrences": occurrences, "errors": errors}


def _format_placeholder_set(tokens: Sequence[str]) -> str:
    return ", ".join(tokens) if tokens else "(none)"


def audit_placeholders(table: LocTableData) -> Dict[str, Any]:
    """Mirror of C++ dg::text::audit_placeholders()."""
    audit: Dict[str, Any] = {
        "keys_checked": 0,
        "values_checked": 0,
        "keys_with_placeholders": 0,
        "placeholder_occurrences": 0,
        "syntax_error_count": 0,
        "mismatch_count": 0,
        "issues": [],
    }
    placeholder_keys: List[str] = []
    tokens: Set[str] = set()
    for key in sorted(table.entries):
        audit["keys_checked"] += 1
        per_language: Dict[str, List[str]] = {}
        key_has_placeholders = False
        for lang in sorted(table.entries[key]):
            text = table.entries[key][lang]
            audit["values_checked"] += 1
            scan = scan_placeholders(text)
            audit["placeholder_occurrences"] += scan["occurrences"]
            if scan["placeholders"]:
                key_has_placeholders = True
                tokens.update(scan["placeholders"])
            per_language[lang] = scan["placeholders"]
            for error in scan["errors"]:
                audit["syntax_error_count"] += 1
                audit["issues"].append(
                    {
                        "key": key,
                        "language": lang,
                        "kind": "syntax",
                        "message": error,
                    }
                )
        if key_has_placeholders:
            audit["keys_with_placeholders"] += 1
            placeholder_keys.append(key)
        if not per_language:
            continue
        reference_language = (
            table.default_language
            if table.default_language in per_language
            else sorted(per_language)[0]
        )
        reference_set = per_language[reference_language]
        for lang in sorted(per_language):
            if lang == reference_language:
                continue
            current = per_language[lang]
            if current == reference_set:
                continue
            audit["mismatch_count"] += 1
            audit["issues"].append(
                {
                    "key": key,
                    "language": lang,
                    "kind": "mismatch",
                    "message": (
                        "placeholder set "
                        + _format_placeholder_set(current)
                        + ' differs from reference language "'
                        + reference_language
                        + '" ('
                        + _format_placeholder_set(reference_set)
                        + ")"
                    ),
                }
            )
    audit["placeholder_keys"] = placeholder_keys
    audit["placeholder_tokens"] = sorted(tokens)
    audit["ok"] = not audit["issues"]
    return audit


# ---------------------------------------------------------------------------
# Rendering (byte-compatible with C++ LocTable::to_json/to_compact_json)
# ---------------------------------------------------------------------------


def _jstr(text: str) -> str:
    # json.dumps(ensure_ascii=False) matches C++ json_quote(): both emit raw
    # UTF-8, escape \", \\, \b, \f, \n, \r, \t and lowercase \u00xx controls.
    return json.dumps(text, ensure_ascii=False)


def render_canonical(table: LocTableData) -> str:
    langs = table.languages()
    out: List[str] = []
    out.append("{")
    out.append(f'  "format": "{FORMAT_CANONICAL}",')
    out.append(f'  "version": {FORMAT_VERSION},')
    out.append('  "default_language": ' + _jstr(table.default_language) + ",")
    out.append('  "languages": [')
    for i, lang in enumerate(langs):
        comma = "," if i + 1 < len(langs) else ""
        out.append(f"    {_jstr(lang)}{comma}")
    out.append("  ],")
    if table.fallbacks:
        out.append('  "fallback": {')
        fb_items = sorted(table.fallbacks.items())
        for i, (base, targets) in enumerate(fb_items):
            comma = "," if i + 1 < len(fb_items) else ""
            chain = ", ".join(_jstr(t) for t in targets)
            out.append(f"    {_jstr(base)}: [{chain}]{comma}")
        out.append("  },")
    keys = sorted(table.entries.keys())
    if not keys:
        out.append('  "entries": {}')
        out.append("}")
        return "\n".join(out) + "\n"
    out.append('  "entries": {')
    for ki, key in enumerate(keys):
        translations = table.entries[key]
        tkeys = sorted(translations.keys())
        if not tkeys:
            comma = "," if ki + 1 < len(keys) else ""
            out.append(f"    {_jstr(key)}: {{}}{comma}")
            continue
        out.append(f"    {_jstr(key)}: {{")
        for ti, lang in enumerate(tkeys):
            comma = "," if ti + 1 < len(tkeys) else ""
            out.append(f"      {_jstr(lang)}: {_jstr(translations[lang])}{comma}")
        comma = "," if ki + 1 < len(keys) else ""
        out.append("    }" + comma)
    out.append("  }")
    out.append("}")
    return "\n".join(out) + "\n"


def render_compact(table: LocTableData) -> str:
    langs = table.languages()
    keys = sorted(table.entries.keys())
    # Pool order mirrors C++ to_compact_json(): sorted keys, then sorted
    # languages, inserting first occurrence only.
    pool: List[str] = []
    pool_index: Dict[str, int] = {}
    for key in keys:
        translations = table.entries[key]
        for lang in sorted(translations.keys()):
            text = translations[lang]
            if text not in pool_index:
                pool_index[text] = len(pool)
                pool.append(text)

    out: List[str] = []
    out.append("{")
    out.append(f'  "format": "{FORMAT_COMPACT}",')
    out.append(f'  "version": {FORMAT_VERSION},')
    out.append('  "default_language": ' + _jstr(table.default_language) + ",")
    out.append('  "languages": [' + ", ".join(_jstr(lang) for lang in langs) + "],")
    if table.fallbacks:
        out.append('  "fallback": {')
        fb_items = sorted(table.fallbacks.items())
        for i, (base, targets) in enumerate(fb_items):
            comma = "," if i + 1 < len(fb_items) else ""
            chain = ", ".join(_jstr(t) for t in targets)
            out.append(f"    {_jstr(base)}: [{chain}]{comma}")
        out.append("  },")
    if not pool:
        out.append('  "strings": [],')
    else:
        out.append('  "strings": [')
        for i, text in enumerate(pool):
            comma = "," if i + 1 < len(pool) else ""
            out.append(f"    {_jstr(text)}{comma}")
        out.append("  ],")
    out.append('  "entries": {')
    if keys:
        for ki, key in enumerate(keys):
            translations = table.entries[key]
            indices: List[str] = []
            for lang in langs:
                if lang in translations:
                    indices.append(str(pool_index[translations[lang]]))
                else:
                    indices.append("-1")
            comma = "," if ki + 1 < len(keys) else ""
            out.append(f"    {_jstr(key)}: [{', '.join(indices)}]{comma}")
        out.append("  }")
    else:
        out[-1] = '  "entries": {}'
    out.append("}")
    return "\n".join(out) + "\n"


# ---------------------------------------------------------------------------
# Loading inputs
# ---------------------------------------------------------------------------


def _load_table_map(path: Optional[Path]) -> Optional[Dict[str, str]]:
    if path is None:
        return None
    try:
        data = path.read_bytes()
    except OSError as exc:
        raise CompileProblem(f"cannot read table map {path}: {exc}") from exc
    obj = parse_json_strict(data, str(path))
    if not isinstance(obj, dict):
        raise CompileProblem(f"{path}: table map must be a JSON object")
    key_index = obj.get("key_index")
    if key_index is None and isinstance(obj.get("tables"), dict):
        key_index = obj.get("tables")
    if not isinstance(key_index, dict):
        raise CompileProblem(f"{path}: table map has no 'key_index' object")
    mapping: Dict[str, str] = {}
    for raw_key, info in key_index.items():
        if not isinstance(raw_key, str):
            continue
        if isinstance(info, dict):
            table_name = info.get("table")
        elif isinstance(info, str):
            table_name = info
        else:
            table_name = None
        if isinstance(table_name, str) and table_name:
            mapping[raw_key] = table_name
    if not mapping:
        raise CompileProblem(f"{path}: table map contains no raw_key -> table entries")
    return mapping


@dataclass
class LoadedSource:
    table: LocTableData
    source_format: str
    source_bytes: int
    source_sha256: str
    source_name: str


def load_source(path: Path) -> LoadedSource:
    try:
        data = path.read_bytes()
    except OSError as exc:
        raise CompileProblem(f"cannot read input {path}: {exc}") from exc
    digest = hashlib.sha256(data).hexdigest()

    if path.suffix.lower() == ".csv":
        try:
            imported = loc_import.import_records(path)
        except loc_import.ImportProblem as exc:
            raise CompileProblem(f"{path}: {exc}") from exc
        table = LocTableData(
            default_language=imported.default_language,
            declared_languages=set(imported.declared_languages)
            if imported.declared_languages
            else None,
            fallbacks={k: list(v) for k, v in imported.fallback.items()},
            entries={k: dict(v) for k, v in imported.entries.items()},
        )
        validate_table_data(table, str(path))
        return LoadedSource(table, "long-csv", len(data), digest, path.name)

    obj = parse_json_strict(data, str(path))
    if isinstance(obj, dict) and obj.get("format") in (FORMAT_CANONICAL, FORMAT_COMPACT):
        if obj.get("format") == FORMAT_COMPACT:
            raise CompileProblem(
                f"{path}: input is already {FORMAT_COMPACT}; compiler expects {FORMAT_CANONICAL} "
                "or long-format JSON/CSV"
            )
        table = parse_canonical_object(obj, f"{path}")
        validate_table_data(table, str(path))
        return LoadedSource(table, FORMAT_CANONICAL, len(data), digest, path.name)

    if isinstance(obj, dict) and "records" in obj:
        try:
            imported = loc_import.import_records(path)
        except loc_import.ImportProblem as exc:
            raise CompileProblem(f"{path}: {exc}") from exc
        table = LocTableData(
            default_language=imported.default_language,
            declared_languages=set(imported.declared_languages)
            if imported.declared_languages
            else None,
            fallbacks={k: list(v) for k, v in imported.fallback.items()},
            entries={k: dict(v) for k, v in imported.entries.items()},
        )
        validate_table_data(table, str(path))
        return LoadedSource(table, "long-json", len(data), digest, path.name)

    raise CompileProblem(
        f"{path}: unrecognized localization input (expected {FORMAT_CANONICAL!r} JSON or "
        "long-format JSON with 'records' / CSV)"
    )


def load_table_file(path: Path) -> Tuple[LocTableData, str]:
    """Load canonical or compact dg-loc JSON (used by tests and loc_coverage.py)."""
    try:
        data = path.read_bytes()
    except OSError as exc:
        raise CompileProblem(f"cannot read {path}: {exc}") from exc
    obj = parse_json_strict(data, str(path))
    if not isinstance(obj, dict):
        raise CompileProblem(f"{path}: top-level JSON value must be an object")
    if obj.get("format") == FORMAT_CANONICAL:
        table = parse_canonical_object(obj, str(path))
        kind = FORMAT_CANONICAL
    elif obj.get("format") == FORMAT_COMPACT:
        table = parse_compact_object(obj, str(path))
        kind = FORMAT_COMPACT
    else:
        raise CompileProblem(f"{path}: unknown localization format {obj.get('format')!r}")
    validate_table_data(table, str(path))
    return table, kind


# ---------------------------------------------------------------------------
# Subset selection
# ---------------------------------------------------------------------------


def _has_trailing_whitespace(text: str) -> bool:
    return text != text.rstrip(" \t\r\n")


def _select_keys_file(table: LocTableData, path: Path) -> Tuple[List[str], Dict[str, Any]]:
    try:
        raw = path.read_text(encoding="utf-8-sig")
    except (OSError, UnicodeDecodeError) as exc:
        raise CompileProblem(f"cannot read keys file {path}: {exc}") from exc
    keys: List[str] = []
    stripped = raw.strip()
    if stripped.startswith("["):
        try:
            parsed = json.loads(raw, object_pairs_hook=_strict_object_pairs, parse_constant=_reject_json_constant)
        except (json.JSONDecodeError, CompileProblem) as exc:
            raise CompileProblem(f"{path}: invalid JSON key list: {exc}") from exc
        if not isinstance(parsed, list) or not all(isinstance(k, str) for k in parsed):
            raise CompileProblem(f"{path}: expected a JSON array of key strings")
        keys = list(parsed)
    else:
        for line in raw.splitlines():
            key = line.rstrip("\r\n")
            if not key or key.startswith("#"):
                continue
            keys.append(key)
    if not keys:
        raise CompileProblem(f"{path}: key list is empty")
    if len(set(keys)) != len(keys):
        raise CompileProblem(f"{path}: key list contains duplicate keys")
    unknown = [k for k in keys if k not in table.entries]
    if unknown:
        raise CompileProblem(f"{path}: keys not present in table: {unknown[:5]!r}")
    return sorted(keys), {"mode": "keys-file", "keys_file": path.name, "selected_key_count": len(keys)}


def select_subset(
    table: LocTableData,
    profile: str,
    table_map: Optional[Dict[str, str]] = None,
    keys_file: Optional[Path] = None,
) -> Tuple[LocTableData, Dict[str, Any]]:
    if keys_file is not None and profile != "all":
        raise CompileProblem("--keys-file cannot be combined with a non-all --profile")
    if keys_file is not None:
        selected, info = _select_keys_file(table, keys_file)
        info["mode"] = "keys-file"
    elif profile == "all":
        selected = sorted(table.entries.keys())
        info = {"mode": "all", "selected_key_count": len(selected)}
    elif profile == PROFILE_R05_V1:
        selected, info = _select_r05_v1(table, table_map)
    else:
        raise CompileProblem(f"unknown subset profile {profile!r}")

    entries = {key: dict(table.entries[key]) for key in selected}
    subset = LocTableData(
        default_language=table.default_language,
        declared_languages=set(table.declared_languages)
        if table.declared_languages is not None
        else None,
        fallbacks={k: list(v) for k, v in table.fallbacks.items()},
        entries=entries,
    )
    validate_table_data(subset, "subset")
    info["selected_keys"] = selected
    return subset, info


def _select_r05_v1(
    table: LocTableData, table_map: Optional[Dict[str, str]]
) -> Tuple[List[str], Dict[str, Any]]:
    keys = sorted(table.entries.keys())
    key_set = set(keys)
    selected: Set[str] = set()
    rules: List[str] = []
    details: Dict[str, Any] = {}

    anchors_present = [k for k in _R05_ANCHOR_KEYS if k in key_set]
    anchors_missing = [k for k in _R05_ANCHOR_KEYS if k not in key_set]
    selected.update(anchors_present)
    details["anchors_present"] = anchors_present
    details["anchors_missing"] = anchors_missing
    rules.append(
        "anchor keys: " + ", ".join(_R05_ANCHOR_KEYS)
    )

    lng_keys = [k for k in keys if k.startswith("SYS_05BTN_LNG.")]
    selected.update(lng_keys)
    details["language_button_keys"] = lng_keys
    rules.append("all keys in namespace SYS_05BTN_LNG (language button labels)")

    brace_keys = [
        k
        for k in keys
        if any(("{" in text or "}" in text) for text in table.entries[k].values())
    ]
    selected.update(brace_keys)
    details["placeholder_keys"] = brace_keys
    rules.append("all keys whose translations contain '{' or '}' (placeholder coverage)")

    trailing_keys = [
        k
        for k in keys
        if any(_has_trailing_whitespace(text) for text in table.entries[k].values())
    ]
    selected.update(trailing_keys)
    details["trailing_whitespace_keys"] = trailing_keys
    rules.append("all keys with any translation ending in ASCII whitespace (anomaly coverage)")

    feature_keys: Dict[str, Optional[str]] = {}
    feature_rules = [
        ("double_quote", '"'),
        ("newline", "\n"),
        ("percent", "%"),
    ]
    for feature_name, needle in feature_rules:
        found = None
        for key in keys:
            if any(needle in text for text in table.entries[key].values()):
                found = key
                break
        feature_keys[feature_name] = found
        if found is not None:
            selected.add(found)
        rules.append(f"first sorted key containing {feature_name!r} ({needle!r})")
    details["feature_keys"] = feature_keys

    def source_table_of(key: str) -> str:
        if table_map is not None:
            raw = key.split(".", 1)[1] if "." in key else key
            mapped = table_map.get(raw)
            if mapped:
                return mapped
        return key.split(".", 1)[0] if "." in key else key

    grouping = "b13 localization_map key_index.table" if table_map is not None else "key namespace prefix"
    groups: Dict[str, List[str]] = {}
    for key in keys:
        groups.setdefault(source_table_of(key), []).append(key)
    representatives: Dict[str, str] = {}
    for group_name in sorted(groups):
        group_keys = groups[group_name]
        if any(k in selected for k in group_keys):
            continue
        def sort_key(k: str) -> Tuple[int, str]:
            total_bytes = sum(len(text.encode("utf-8")) for text in table.entries[k].values())
            return (total_bytes, k)
        representatives[group_name] = min(group_keys, key=sort_key)
    selected.update(representatives.values())
    details["representative_keys"] = representatives
    rules.append(
        "one shortest-total-UTF-8-byte representative per source table not already represented"
    )

    details.update(
        {
            "profile": PROFILE_R05_V1,
            "mode": f"profile:{PROFILE_R05_V1}",
            "rules": rules,
            "grouping": grouping,
            "groups": len(groups),
            "selected_key_count": len(selected),
            "selected_keys": sorted(selected),
        }
    )
    return sorted(selected), details


# ---------------------------------------------------------------------------
# Stats, manifest, verification
# ---------------------------------------------------------------------------


def _is_control_cp(cp: int) -> bool:
    return cp < 0x20 or 0x7F <= cp <= 0x9F


def compute_stats(table: LocTableData, table_map: Optional[Dict[str, str]] = None) -> Dict[str, Any]:
    langs = table.languages()
    values = 0
    empty_values = 0
    characters = 0
    utf8_bytes = 0
    unique_strings: Set[str] = set()
    codepoints: Set[int] = set()
    glyph_codepoints: Set[int] = set()
    newline_occurrences = 0
    newline_values = 0
    percent_values = 0
    quote_values = 0
    trailing_ws_values = 0
    namespaces: Set[str] = set()
    table_counts: Dict[str, int] = {}
    mapped_keys = 0
    for key in table.entries:
        namespaces.add(key.split(".", 1)[0] if "." in key else key)
        if table_map is not None:
            raw = key.split(".", 1)[1] if "." in key else key
            mapped = table_map.get(raw)
            if mapped:
                mapped_keys += 1
                table_counts[mapped] = table_counts.get(mapped, 0) + 1
        for text in table.entries[key].values():
            values += 1
            if text == "":
                empty_values += 1
            characters += len(text)
            utf8_bytes += len(text.encode("utf-8"))
            unique_strings.add(text)
            for ch in text:
                cp = ord(ch)
                codepoints.add(cp)
                if not _is_control_cp(cp):
                    glyph_codepoints.add(cp)
            if "\n" in text:
                newline_values += 1
                newline_occurrences += text.count("\n")
            if "%" in text:
                percent_values += 1
            if '"' in text:
                quote_values += 1
            if _has_trailing_whitespace(text):
                trailing_ws_values += 1
    stats: Dict[str, Any] = {
        "keys": len(table.entries),
        "languages": len(langs),
        "values": values,
        "empty_values": empty_values,
        "characters": characters,
        "utf8_bytes": utf8_bytes,
        "unique_strings": len(unique_strings),
        "unique_codepoints": len(codepoints),
        "unique_glyph_codepoints": len(glyph_codepoints),
        "newline_occurrences": newline_occurrences,
        "newline_values": newline_values,
        "values_with_percent": percent_values,
        "values_with_double_quote": quote_values,
        "values_with_trailing_whitespace": trailing_ws_values,
        "namespaces": len(namespaces),
    }
    if table_map is not None:
        stats["tables"] = len(table_counts)
        stats["mapped_keys"] = mapped_keys
    return stats


def _sha256_hex(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def build_manifest(
    *,
    source: LoadedSource,
    source_table: LocTableData,
    subset: LocTableData,
    selection: Dict[str, Any],
    compact_text: str,
    canonical_text: Optional[str],
    audit: Dict[str, Any],
    table_map_path: Optional[Path],
) -> Dict[str, Any]:
    compact_bytes = compact_text.encode("utf-8")
    source_stats = compute_stats(source_table)
    subset_stats = compute_stats(subset)
    manifest: Dict[str, Any] = {
        "schema": MANIFEST_SCHEMA,
        "generator": {
            "path": "tools/text/loc_compile.py",
            "version": COMPILER_VERSION,
        },
        "source": {
            "kind": source.source_format,
            "name": source.source_name,
            "bytes": source.source_bytes,
            "sha256": source.source_sha256,
            "default_language": source_table.default_language,
            "languages": source_table.languages(),
            "stats": source_stats,
        },
        "selection": selection,
        "placeholder_audit": {
            "keys_checked": audit["keys_checked"],
            "values_checked": audit["values_checked"],
            "keys_with_placeholders": audit["keys_with_placeholders"],
            "placeholder_occurrences": audit["placeholder_occurrences"],
            "syntax_error_count": audit["syntax_error_count"],
            "mismatch_count": audit["mismatch_count"],
            "placeholder_tokens": audit["placeholder_tokens"],
            "placeholder_keys": audit["placeholder_keys"],
            "issues": audit["issues"],
        },
        "subset": {
            "default_language": subset.default_language,
            "languages": subset.languages(),
            "stats": subset_stats,
        },
        "output": {
            "format": FORMAT_COMPACT,
            "version": FORMAT_VERSION,
            "bytes": len(compact_bytes),
            "sha256": hashlib.sha256(compact_bytes).hexdigest(),
            "strings": _compact_pool_size(compact_text),
        },
    }
    if canonical_text is not None:
        cbytes = canonical_text.encode("utf-8")
        manifest["output"]["canonical"] = {
            "format": FORMAT_CANONICAL,
            "version": FORMAT_VERSION,
            "bytes": len(cbytes),
            "sha256": hashlib.sha256(cbytes).hexdigest(),
        }
    if table_map_path is not None:
        try:
            raw = table_map_path.read_bytes()
            manifest["selection"]["table_map"] = {
                "name": table_map_path.name,
                "bytes": len(raw),
                "sha256": hashlib.sha256(raw).hexdigest(),
            }
        except OSError:
            pass
    return manifest


def _compact_pool_size(compact_text: str) -> int:
    obj = json.loads(compact_text)
    return len(obj.get("strings", []))


def render_manifest(manifest: Dict[str, Any]) -> str:
    return json.dumps(manifest, ensure_ascii=False, indent=2) + "\n"


def verify_manifest(compact_bytes: bytes, manifest: Dict[str, Any]) -> List[str]:
    errors: List[str] = []
    if manifest.get("schema") != MANIFEST_SCHEMA:
        errors.append(f"unexpected manifest schema {manifest.get('schema')!r}")
    output = manifest.get("output")
    if not isinstance(output, dict):
        errors.append("manifest has no output object")
        return errors
    if output.get("bytes") != len(compact_bytes):
        errors.append(
            f"compact byte size {len(compact_bytes)} != manifest {output.get('bytes')}"
        )
    digest = hashlib.sha256(compact_bytes).hexdigest()
    if output.get("sha256") != digest:
        errors.append(f"compact sha256 {digest} != manifest {output.get('sha256')}")
    subset_meta = manifest.get("subset", {})
    stats = subset_meta.get("stats", {})
    table = parse_compact_object(parse_json_strict(compact_bytes, "<compact>"), "<compact>")
    actual = compute_stats(table)
    for field in ("keys", "languages", "values", "characters", "unique_strings", "utf8_bytes"):
        if field in stats and stats[field] != actual[field]:
            errors.append(f"stats.{field} {actual[field]} != manifest {stats[field]}")
    if subset_meta.get("languages") != table.languages():
        errors.append("subset.languages differs from compact table languages()")
    return errors


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------


def _write_text(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="\n") as handle:
        handle.write(text)


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser(
        description="Compile/validate localization tables into dg-loc-compact v1"
    )
    parser.add_argument(
        "input",
        nargs="?",
        default="",
        help="canonical dg-loc JSON or long-format JSON/CSV extract (omitted with --verify)",
    )
    parser.add_argument("--compact-out", default="", help="write dg-loc-compact JSON here")
    parser.add_argument("--canonical-out", default="", help="write canonical dg-loc JSON here")
    parser.add_argument("--manifest-out", default="", help="write dg.loc-manifest/1 JSON here")
    parser.add_argument(
        "--profile",
        choices=("all", PROFILE_R05_V1),
        default="all",
        help="subset profile (default: all keys)",
    )
    parser.add_argument(
        "--keys-file",
        default="",
        help="optional newline-delimited or JSON-array key subset",
    )
    parser.add_argument(
        "--table-map",
        default="",
        help="optional b13 localization_map.json for source-table grouping in r05-v1",
    )
    parser.add_argument(
        "--allow-placeholder-issues",
        action="store_true",
        help="do not fail on placeholder syntax/mismatch issues (still reported)",
    )
    parser.add_argument(
        "--verify",
        action="store_true",
        help="verify an existing --compact-out against --manifest-out instead of compiling",
    )
    parser.add_argument(
        "--print-json",
        action="store_true",
        help="print the manifest JSON to stdout in addition to writing outputs",
    )
    args = parser.parse_args(argv)

    try:
        if args.verify:
            if not args.compact_out or not args.manifest_out:
                parser.error("--verify requires --compact-out and --manifest-out")
            compact_bytes = Path(args.compact_out).read_bytes()
            manifest_bytes = Path(args.manifest_out).read_bytes()
            manifest = parse_json_strict(manifest_bytes, args.manifest_out)
            errors = verify_manifest(compact_bytes, manifest)
            if errors:
                for err in errors:
                    print(f"error: {err}", file=sys.stderr)
                return 1
            print(
                "verified: {} ({} bytes, sha256 {})".format(
                    args.compact_out,
                    len(compact_bytes),
                    hashlib.sha256(compact_bytes).hexdigest(),
                )
            )
            return 0

        if not args.input:
            parser.error("input is required unless --verify is used")
        if not args.compact_out and not args.canonical_out and not args.manifest_out:
            parser.error("at least one of --compact-out / --canonical-out / --manifest-out is required")

        source_path = Path(args.input)
        loaded = load_source(source_path)
        audit = audit_placeholders(loaded.table)
        if not audit["ok"] and not args.allow_placeholder_issues:
            for issue in audit["issues"][:20]:
                print(
                    "error: placeholder {} in {} [{}]: {}".format(
                        issue["kind"], issue["key"], issue["language"], issue["message"]
                    ),
                    file=sys.stderr,
                )
            if len(audit["issues"]) > 20:
                print(
                    f"error: ... {len(audit['issues']) - 20} more placeholder issue(s)",
                    file=sys.stderr,
                )
            return 1

        table_map_path = Path(args.table_map) if args.table_map else None
        table_map = _load_table_map(table_map_path)
        keys_file = Path(args.keys_file) if args.keys_file else None
        subset, selection = select_subset(loaded.table, args.profile, table_map, keys_file)

        compact_text = render_compact(subset)
        canonical_text = render_canonical(subset)
        manifest = build_manifest(
            source=loaded,
            source_table=loaded.table,
            subset=subset,
            selection=selection,
            compact_text=compact_text,
            canonical_text=canonical_text if args.canonical_out else None,
            audit=audit,
            table_map_path=table_map_path,
        )

        if args.compact_out:
            _write_text(Path(args.compact_out), compact_text)
        if args.canonical_out:
            _write_text(Path(args.canonical_out), canonical_text)
        if args.manifest_out:
            _write_text(Path(args.manifest_out), render_manifest(manifest))
        if args.print_json:
            print(render_manifest(manifest), end="")

        stats = manifest["subset"]["stats"]
        print(
            "compiled {}: source_format={} source_keys={} subset_keys={} languages={} "
            "values={} strings={} compact_bytes={} placeholder_issues={}".format(
                source_path.name,
                loaded.source_format,
                len(loaded.table.entries),
                stats["keys"],
                stats["languages"],
                stats["values"],
                manifest["output"]["strings"],
                manifest["output"]["bytes"],
                audit["syntax_error_count"] + audit["mismatch_count"],
            )
        )
        return 0
    except CompileProblem as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    except OSError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
