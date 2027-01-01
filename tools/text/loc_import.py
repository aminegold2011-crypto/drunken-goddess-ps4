#!/usr/bin/env python3
"""Import extracted localization records into canonical runtime tables.

Input: a "long format" JSON or CSV file produced by an extraction task (for
example e07 / analysis/text/extracted). No original game text is bundled here;
tests use synthetic records only.

Long-format JSON::

    {
      "default_language": "en",
      "languages": ["en", "ja"],              # optional
      "fallback": {"ja": ["en"]},             # optional
      "records": [
        {"namespace": "UI", "key": "MENU_START", "lang": "en", "text": "Start"},
        {"namespace": "UI", "key": "MENU_START", "lang": "ja", "text": "..."}
      ]
    }

A bare JSON array of record objects is also accepted. Record fields:
  namespace  optional string; full key becomes "namespace.key" when non-empty
  key        required string
  lang       required language tag ("language" is accepted as an alias)
  text       required string or null ("value" is accepted as an alias);
             null means "translation missing" and is skipped

Long-format CSV: header containing key, lang (or language), text (or value)
and optional namespace, in any column order.

Output: canonical "dg-loc" v1 JSON (byte-compatible with LocTable::to_json in
src/text/loc_table.cpp) and/or wide CSV (header key,<default>,<other langs>).
"""
from __future__ import annotations

import argparse
import csv
import io
import json
import sys
from pathlib import Path

FORMAT_NAME = "dg-loc"
FORMAT_VERSION = 1


class ImportProblem(Exception):
    pass


def _is_ascii_alpha(ch: str) -> bool:
    return ("a" <= ch <= "z") or ("A" <= ch <= "Z")


def _is_ascii_digit(ch: str) -> bool:
    return "0" <= ch <= "9"


def _is_ascii_alnum(ch: str) -> bool:
    return _is_ascii_alpha(ch) or _is_ascii_digit(ch)


def normalize_language_tag(tag: str) -> str:
    """Mirror of dg::text::normalize_language_tag (loc_language.cpp)."""
    if not isinstance(tag, str):
        raise ImportProblem(f"language tag must be a string, got {type(tag).__name__}")
    if not tag:
        raise ImportProblem("empty language tag")
    if len(tag) > 64:
        raise ImportProblem(f"language tag {tag!r} is too long")
    cleaned = []
    for ch in tag:
        if ch == "_":
            cleaned.append("-")
        elif _is_ascii_alnum(ch) or ch == "-":
            cleaned.append(ch)
        else:
            raise ImportProblem(f"language tag {tag!r} contains invalid character {ch!r}")
    parts = "".join(cleaned).split("-")
    if any(not p for p in parts):
        raise ImportProblem(f"language tag {tag!r} has an empty subtag")
    if any(len(p) > 8 for p in parts):
        raise ImportProblem(f"language tag {tag!r} has a subtag longer than 8 characters")
    primary = parts[0]
    if not (2 <= len(primary) <= 8 and all(_is_ascii_alpha(c) for c in primary)):
        raise ImportProblem(f"language tag {tag!r} must start with a 2-8 letter primary subtag")
    out = [primary.lower()]
    after_singleton = False
    for part in parts[1:]:
        if after_singleton:
            canon = part.lower()
        elif len(part) == 1:
            after_singleton = True
            canon = part.lower()
        elif len(part) == 4 and all(_is_ascii_alpha(c) for c in part):
            canon = part[0].upper() + part[1:].lower()
        elif len(part) == 2 and all(_is_ascii_alpha(c) for c in part):
            canon = part.upper()
        else:
            canon = part.lower()
        out.append(canon)
    return "-".join(out)


def validate_key(key: str) -> str:
    """Mirror of dg::text::is_valid_key (loc_table.cpp)."""
    if not isinstance(key, str):
        raise ImportProblem(f"key must be a string, got {type(key).__name__}")
    if not key:
        raise ImportProblem("key must not be empty")
    try:
        key.encode("utf-8")
    except UnicodeEncodeError as exc:
        raise ImportProblem(f"key {key!r} is not valid Unicode: {exc}") from exc
    ascii_space = " \t\n\r\f\v"
    if key[0] in ascii_space or key[-1] in ascii_space:
        raise ImportProblem(f"key {key!r} must not have leading or trailing whitespace")
    for ch in key:
        o = ord(ch)
        if o < 0x20 or o == 0x7F:
            raise ImportProblem(f"key {key!r} must not contain ASCII control characters")
    return key


def join_key(namespace, key: str) -> str:
    validate_key(key)
    if namespace is None or namespace == "":
        return key
    if not isinstance(namespace, str):
        raise ImportProblem(f"namespace must be a string, got {type(namespace).__name__}")
    if namespace[-1] in " \t\n\r\f\v" or namespace[0] in " \t\n\r\f\v":
        raise ImportProblem(f"namespace {namespace!r} must not have leading or trailing whitespace")
    for ch in namespace:
        o = ord(ch)
        if o < 0x20 or o == 0x7F:
            raise ImportProblem(f"namespace {namespace!r} must not contain control characters")
    return namespace + "." + key


def _normalize_fallback(raw, declared):
    if raw is None:
        return {}
    if not isinstance(raw, dict):
        raise ImportProblem("fallback must be an object mapping language -> array of language tags")
    result = {}
    for raw_base, raw_targets in raw.items():
        base = normalize_language_tag(raw_base)
        if not isinstance(raw_targets, list):
            raise ImportProblem(f"fallback chain for {base!r} must be an array")
        targets = []
        seen = set()
        for raw_target in raw_targets:
            target = normalize_language_tag(raw_target)
            if target == base:
                raise ImportProblem(f"fallback chain for {base!r} references itself")
            if target in seen:
                raise ImportProblem(f"fallback chain for {base!r} lists {target!r} more than once")
            seen.add(target)
            targets.append(target)
        if targets:
            result[base] = targets
    # Cycle check across the whole fallback graph.
    for start in result:
        stack = list(result[start])
        visited = set()
        while stack:
            node = stack.pop()
            if node == start:
                raise ImportProblem(f"fallback chain for {start!r} creates a cycle")
            if node in visited:
                continue
            visited.add(node)
            stack.extend(result.get(node, ()))
    if declared is not None:
        for base, targets in result.items():
            if base not in declared:
                raise ImportProblem(f"fallback base language {base!r} is not listed in languages")
            for target in targets:
                if target not in declared:
                    raise ImportProblem(
                        f"fallback target language {target!r} for {base!r} is not listed in languages"
                    )
    return result


class ImportedTable:
    def __init__(self, default_language, declared_languages, fallback, entries, stats):
        self.default_language = default_language
        self.declared_languages = set(declared_languages) if declared_languages is not None else set()
        self.fallback = fallback
        self.entries = entries
        self.stats = stats

    def languages(self):
        langs = set(self.declared_languages)
        langs.add(self.default_language)
        for key in self.entries:
            langs.update(self.entries[key].keys())
        for base, targets in self.fallback.items():
            langs.add(base)
            langs.update(targets)
        return sorted(langs)

    def render_json(self) -> str:
        """Canonical JSON identical to C++ LocTable::to_json()."""
        langs = self.languages()
        out = []
        out.append("{")
        out.append(f'  "format": "{FORMAT_NAME}",')
        out.append(f'  "version": {FORMAT_VERSION},')
        out.append(f'  "default_language": {json.dumps(self.default_language, ensure_ascii=False)},')
        out.append('  "languages": [')
        for i, lang in enumerate(langs):
            comma = "," if i + 1 < len(langs) else ""
            out.append(f"    {json.dumps(lang, ensure_ascii=False)}{comma}")
        out.append("  ],")
        if self.fallback:
            out.append('  "fallback": {')
            fb_items = sorted(self.fallback.items())
            for i, (base, targets) in enumerate(fb_items):
                comma = "," if i + 1 < len(fb_items) else ""
                chain = ", ".join(json.dumps(t, ensure_ascii=False) for t in targets)
                out.append(f"    {json.dumps(base, ensure_ascii=False)}: [{chain}]{comma}")
            out.append("  },")
        keys = sorted(self.entries.keys())
        if not keys:
            out.append('  "entries": {}')
            out.append("}")
            return "\n".join(out) + "\n"
        out.append('  "entries": {')
        for ki, key in enumerate(keys):
            translations = self.entries[key]
            tkeys = sorted(translations.keys())
            if not tkeys:
                entry_text = f"    {json.dumps(key, ensure_ascii=False)}: {{}}"
                comma = "," if ki + 1 < len(keys) else ""
                out.append(entry_text + comma)
                continue
            out.append(f"    {json.dumps(key, ensure_ascii=False)}: {{")
            for ti, lang in enumerate(tkeys):
                comma = "," if ti + 1 < len(tkeys) else ""
                value = json.dumps(translations[lang], ensure_ascii=False)
                out.append(f"      {json.dumps(lang, ensure_ascii=False)}: {value}{comma}")
            comma = "," if ki + 1 < len(keys) else ""
            out.append("    }" + comma)
        out.append("  }")
        out.append("}")
        return "\n".join(out) + "\n"

    def render_csv(self) -> str:
        langs = self.languages()
        columns = [self.default_language] if self.default_language in langs else []
        columns += [lang for lang in langs if lang != self.default_language]
        buf = io.StringIO()
        writer = csv.writer(buf, lineterminator="\n", quoting=csv.QUOTE_MINIMAL)
        writer.writerow(["key"] + columns)
        for key in sorted(self.entries.keys()):
            row = [key]
            translations = self.entries[key]
            for lang in columns:
                row.append(translations.get(lang, ""))
            writer.writerow(row)
        return buf.getvalue()


def _decode_json_records(path: Path):
    try:
        data = json.loads(path.read_text(encoding="utf-8-sig"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise ImportProblem(f"cannot read JSON input {path}: {exc}") from exc
    meta = {}
    if isinstance(data, dict):
        meta["default_language"] = data.get("default_language")
        meta["languages"] = data.get("languages")
        meta["fallback"] = data.get("fallback")
        records = data.get("records")
        if not isinstance(records, list):
            raise ImportProblem(f"{path}: JSON object input must contain a \"records\" array")
    elif isinstance(data, list):
        records = data
    else:
        raise ImportProblem(f"{path}: JSON input must be an object or array of records")
    if meta.get("languages") is not None and not isinstance(meta["languages"], list):
        raise ImportProblem(f"{path}: \"languages\" must be an array")
    parsed = []
    for i, rec in enumerate(records):
        where = f"{path}: record #{i + 1}"
        if not isinstance(rec, dict):
            raise ImportProblem(f"{where}: record must be an object")
        allowed = {"namespace", "key", "lang", "language", "text", "value"}
        unknown = sorted(set(rec.keys()) - allowed)
        if unknown:
            raise ImportProblem(f"{where}: unknown field(s) {unknown}")
        if "key" not in rec:
            raise ImportProblem(f"{where}: missing \"key\"")
        if "lang" in rec and "language" in rec:
            raise ImportProblem(f"{where}: use only one of \"lang\" / \"language\"")
        if "lang" not in rec and "language" not in rec:
            raise ImportProblem(f"{where}: missing \"lang\"")
        lang = rec.get("lang", rec.get("language"))
        if "text" in rec and "value" in rec:
            raise ImportProblem(f"{where}: use only one of \"text\" / \"value\"")
        if "text" not in rec and "value" not in rec:
            raise ImportProblem(f"{where}: missing \"text\"")
        text = rec.get("text", rec.get("value"))
        if text is not None and not isinstance(text, str):
            raise ImportProblem(f"{where}: \"text\" must be a string or null")
        parsed.append((rec.get("namespace"), rec["key"], lang, text, where))
    return meta, parsed


def _decode_csv_records(path: Path):
    try:
        raw = path.read_text(encoding="utf-8-sig")
    except (OSError, UnicodeDecodeError) as exc:
        raise ImportProblem(f"cannot read CSV input {path}: {exc}") from exc
    reader = csv.reader(io.StringIO(raw, newline=""))
    rows = list(reader)
    # Skip leading fully blank lines.
    idx = 0
    while idx < len(rows) and (not rows[idx] or all(c == "" for c in rows[idx])):
        idx += 1
    if idx >= len(rows):
        raise ImportProblem(f"{path}: CSV input is empty (missing header row)")
    header = rows[idx]
    idx += 1
    allowed = {"namespace", "key", "lang", "language", "text", "value"}
    if any(h not in allowed for h in header):
        bad = [h for h in header if h not in allowed]
        raise ImportProblem(f"{path}: unknown CSV header column(s) {bad}")
    if len(set(header)) != len(header):
        raise ImportProblem(f"{path}: duplicate CSV header column")
    if "key" not in header:
        raise ImportProblem(f"{path}: CSV header must contain \"key\"")
    if "lang" in header and "language" in header:
        raise ImportProblem(f"{path}: CSV header must use only one of \"lang\" / \"language\"")
    if "lang" not in header and "language" not in header:
        raise ImportProblem(f"{path}: CSV header must contain \"lang\"")
    if "text" in header and "value" in header:
        raise ImportProblem(f"{path}: CSV header must use only one of \"text\" / \"value\"")
    if "text" not in header and "value" not in header:
        raise ImportProblem(f"{path}: CSV header must contain \"text\"")
    col = {name: header.index(name) for name in header}
    lang_col = col.get("lang", col.get("language"))
    text_col = col.get("text", col.get("value"))
    ns_col = col.get("namespace")
    parsed = []
    for rownum, row in enumerate(rows[idx:], start=idx + 1):
        if not row or all(c == "" for c in row):
            continue
        where = f"{path}: CSV row {rownum}"
        if len(row) != len(header):
            raise ImportProblem(
                f"{where}: expected {len(header)} columns, got {len(row)}"
            )
        namespace = row[ns_col] if ns_col is not None else None
        parsed.append((namespace, row[col["key"]], row[lang_col], row[text_col], where))
    return {}, parsed


def _normalize_record_lang(raw, where: str) -> str:
    try:
        return normalize_language_tag(raw)
    except ImportProblem as exc:
        raise ImportProblem(f"{where}: {exc}") from exc


def import_records(
    input_path,
    default_language=None,
    extra_fallback=None,
    on_conflict: str = "error",
):
    if on_conflict not in ("error", "last-wins", "first-wins"):
        raise ImportProblem(f"invalid on_conflict policy {on_conflict!r}")
    path = Path(input_path)
    suffix = path.suffix.lower()
    if suffix == ".json":
        meta, records = _decode_json_records(path)
    elif suffix == ".csv":
        meta, records = _decode_csv_records(path)
    else:
        raise ImportProblem(f"unsupported input extension for {path} (expected .json or .csv)")

    raw_langs = meta.get("languages")
    declared = None
    if raw_langs is not None:
        declared = set()
        for i, raw in enumerate(raw_langs):
            try:
                canonical = normalize_language_tag(raw)
            except ImportProblem as exc:
                raise ImportProblem(f"{path}: languages[{i}]: {exc}") from exc
            if canonical in declared:
                raise ImportProblem(f"{path}: duplicate language {canonical!r} in languages")
            declared.add(canonical)

    if default_language is None:
        default_language = meta.get("default_language") or "en"
    default_language = normalize_language_tag(default_language)

    fallback = _normalize_fallback(meta.get("fallback"), declared)
    if extra_fallback:
        # CLI --fallback entries override input fallback entries for the same
        # canonical base language, then the whole graph is re-validated.
        for raw_base, raw_targets in extra_fallback.items():
            try:
                base = normalize_language_tag(raw_base)
                targets = [normalize_language_tag(t) for t in raw_targets]
            except ImportProblem as exc:
                raise ImportProblem(f"CLI fallback {raw_base!r}: {exc}") from exc
            fallback[base] = targets
        fallback = _normalize_fallback(fallback, declared)

    entries = {}
    stats = {
        "records": len(records),
        "null_texts_skipped": 0,
        "conflicts_resolved": 0,
    }
    for namespace, key, raw_lang, text, where in records:
        if raw_lang is None or raw_lang == "":
            raise ImportProblem(f"{where}: empty language tag")
        lang = _normalize_record_lang(raw_lang, where)
        try:
            full_key = join_key(namespace, key)
        except ImportProblem as exc:
            raise ImportProblem(f"{where}: {exc}") from exc
        if declared is not None and lang not in declared:
            raise ImportProblem(
                f"{where}: language {lang!r} for key {full_key!r} is not listed in languages"
            )
        if text is None:
            stats["null_texts_skipped"] += 1
            continue
        if not isinstance(text, str):
            raise ImportProblem(f"{where}: text must be a string")
        try:
            text.encode("utf-8")
        except UnicodeEncodeError as exc:
            raise ImportProblem(f"{where}: text is not valid Unicode: {exc}") from exc
        translations = entries.setdefault(full_key, {})
        if lang in translations:
            if on_conflict == "error":
                raise ImportProblem(
                    f"{where}: duplicate translation for key {full_key!r} language {lang!r}"
                )
            stats["conflicts_resolved"] += 1
            if on_conflict == "last-wins":
                translations[lang] = text
            continue
        translations[lang] = text

    if declared is not None:
        if default_language not in declared:
            raise ImportProblem(
                f"{path}: default_language {default_language!r} is not listed in languages"
            )
        for key, translations in entries.items():
            for lang in translations:
                if lang not in declared:
                    raise ImportProblem(
                        f"{path}: language {lang!r} in entry {key!r} is not listed in languages"
                    )
    return ImportedTable(default_language, declared, fallback, entries, stats)


def _parse_cli_fallback(spec: str):
    if "=" not in spec:
        raise ImportProblem(f"--fallback expects BASE=TARGET[,TARGET...], got {spec!r}")
    base, _, rest = spec.partition("=")
    targets = [t for t in rest.split(",") if t != ""]
    if not base or not targets:
        raise ImportProblem(f"--fallback expects BASE=TARGET[,TARGET...], got {spec!r}")
    return base, targets


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(
        description="Import long-format extracted localization records into runtime tables"
    )
    parser.add_argument("input", help="long-format .json or .csv input file")
    parser.add_argument("--json-out", default="", help="write canonical dg-loc JSON here")
    parser.add_argument("--csv-out", default="", help="write wide runtime CSV here")
    parser.add_argument("--default-language", default=None, help="override default language")
    parser.add_argument(
        "--fallback",
        action="append",
        default=[],
        metavar="BASE=TARGET[,TARGET...]",
        help="add/override an explicit fallback chain (repeatable)",
    )
    parser.add_argument(
        "--on-conflict",
        choices=("error", "last-wins", "first-wins"),
        default="error",
        help="policy for duplicate key+language records (default: error)",
    )
    args = parser.parse_args(argv)
    if not args.json_out and not args.csv_out:
        parser.error("at least one of --json-out / --csv-out is required")

    try:
        extra = {}
        for spec in args.fallback:
            base, targets = _parse_cli_fallback(spec)
            extra[base] = targets
        table = import_records(
            args.input,
            default_language=args.default_language,
            extra_fallback=extra or None,
            on_conflict=args.on_conflict,
        )
        if args.json_out:
            out_path = Path(args.json_out)
            out_path.parent.mkdir(parents=True, exist_ok=True)
            out_path.write_text(table.render_json(), encoding="utf-8", newline="\n")
        if args.csv_out:
            out_path = Path(args.csv_out)
            out_path.parent.mkdir(parents=True, exist_ok=True)
            out_path.write_text(table.render_csv(), encoding="utf-8", newline="\n")
    except ImportProblem as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1

    stats = table.stats
    print(
        "imported {} record(s): {} entries, {} language(s), {} null skipped, {} conflict(s) resolved".format(
            stats["records"],
            len(table.entries),
            len(table.languages()),
            stats["null_texts_skipped"],
            stats["conflicts_resolved"],
        )
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
