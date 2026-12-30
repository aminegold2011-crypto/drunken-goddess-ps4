"""Shared input verification and normalization helpers.

All functions are deterministic and stdlib-only.  Unknown source properties,
wrong value shapes and count drift fail loudly instead of being silently
dropped.
"""

from __future__ import annotations

import hashlib
import json
import re
from collections import defaultdict
from pathlib import Path
from typing import Any, Iterable

PRODUCER = "x05-gameplay-data/1.0"
GENERATOR = {
    "name": "tools/assets/compile_gameplay_data.py",
    "version": "1.0.0",
    "producer": PRODUCER,
}
FRAGMENT_SCHEMA = "dg.asset-fragment/1"
INDEX_SCHEMA = "dgps4.gameplay.index/1"
SCHEMA_PREFIX = "dgps4.gameplay."
SCHEMA_SUFFIX = "/1"

# Hard guard rails: the compiler is written for this e08/b02 snapshot.  If the
# upstream artifacts drift, verification fails before any output is written.
EXPECTED_INDEXED_FILES = 59
EXPECTED_CATEGORY_COUNTS = {
    "audio_cues": 890,
    "audio_sound_cues": 5,
    "audio_sound_system": 11,
    "character_setup": 5,
    "characters": 2,
    "chobi_asset_table": 1,
    "curves": 6,
    "data_tables": 3,
    "deck_templates": 4,
    "drinks": 12,
    "event_scripts": 127,
    "fam_animations": 72,
    "fam_mouth_table": 1,
    "fam_skill_deck": 1,
    "fam_skills": 19,
    "fam_trick_cutin": 1,
    "game_levels": 5,
    "interact_points": 14,
    "key_items": 3,
    "level_looks": 3,
    "main_game_rule": 1,
    "nega_pulse": 1,
    "reports": 0,
    "skill_items": 21,
    "souls": 54,
    "text_tables": 17,
    "tips": 1,
    "ui_asset_index": 214,
    "ui_comic_movies": 11,
    "ui_staff_rolls": 3,
}
EXPECTED_TEXT_KEYS = 1447
EXPECTED_LANGUAGES = [
    "ja",
    "en",
    "zh-hans",
    "zh-hant",
    "ko",
    "fr",
    "de",
    "pl",
    "ru",
    "pt-br",
    "es",
    "es-419",
    "it",
    "tr",
    "th",
]
EXPECTED_CENSUS_ROWS = 406


class CompileError(RuntimeError):
    """Raised when inputs drift or a value has an unexpected shape."""


def fail(message: str) -> None:
    raise CompileError(message)


def sha256_hex(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def serialize_json(obj: Any) -> bytes:
    """Canonical relaxed JSON: sorted keys, compact, UTF-8, trailing newline."""
    text = json.dumps(obj, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return (text + "\n").encode("utf-8")


def schema_name(dataset: str) -> str:
    return f"{SCHEMA_PREFIX}{dataset}{SCHEMA_SUFFIX}"


# ---------------------------------------------------------------------------
# Value normalizers
# ---------------------------------------------------------------------------


def check_keys(
    obj: Any,
    allowed: Iterable[str],
    where: str,
    required: Iterable[str] = (),
) -> None:
    if not isinstance(obj, dict):
        fail(f"{where}: expected object, got {type(obj).__name__}")
    allowed_set = set(allowed)
    required_set = set(required)
    extra = sorted(set(obj) - allowed_set)
    if extra:
        fail(f"{where}: unexpected key(s) {extra}; allowed {sorted(allowed_set)}")
    missing = sorted(required_set - set(obj))
    if missing:
        fail(f"{where}: missing required key(s) {missing}")


def norm_text(value: Any, where: str, nullable: bool = True) -> dict[str, str] | None:
    """Normalize an e08 FText value.

    e08 canonicalization: ``{table, key}`` for localized table references,
    ``{literal}`` for inline literals, ``{text}`` for culture-invariant text,
    ``null`` for empty text.
    """
    if value is None:
        if nullable:
            return None
        fail(f"{where}: text value must not be null")
    if not isinstance(value, dict):
        fail(f"{where}: expected text object, got {type(value).__name__}")
    keys = set(value)
    if keys == {"table", "key"}:
        if not isinstance(value["table"], str) or not isinstance(value["key"], str):
            fail(f"{where}: table/key text ref must be strings")
        return {"table": value["table"], "key": value["key"]}
    if keys == {"literal"} and isinstance(value["literal"], str):
        return {"literal": value["literal"]}
    if keys == {"text"} and isinstance(value["text"], str):
        return {"text": value["text"]}
    fail(f"{where}: unsupported text shape {sorted(keys)}")


def norm_asset(value: Any, where: str, nullable: bool = True) -> str | None:
    """Normalize a plain ``{asset: "/Game/..."}`` reference to its path."""
    if value is None:
        if nullable:
            return None
        fail(f"{where}: asset reference must not be null")
    if not isinstance(value, dict):
        fail(f"{where}: expected asset ref object, got {type(value).__name__}")
    extra = sorted(set(value) - {"asset"})
    if extra:
        fail(f"{where}: asset ref has unexpected key(s) {extra}")
    asset = value.get("asset")
    if not isinstance(asset, str) or not asset:
        fail(f"{where}: asset ref missing string 'asset' path")
    return asset


def norm_full_ref(value: Any, where: str, nullable: bool = True) -> dict[str, Any] | None:
    """Normalize a UE object ref that may include class/name/export fields."""
    if value is None:
        if nullable:
            return None
        fail(f"{where}: asset ref must not be null")
    check_keys(value, ("asset", "class", "name", "export"), where, ("asset",))
    asset = value["asset"]
    if not isinstance(asset, str) or not asset:
        fail(f"{where}.asset: expected non-empty string")
    out: dict[str, Any] = {"asset": asset}
    for key in ("class", "name"):
        if key in value:
            if not isinstance(value[key], str):
                fail(f"{where}.{key}: expected string")
            out[key] = value[key]
    if "export" in value:
        if not isinstance(value["export"], int) or isinstance(value["export"], bool):
            fail(f"{where}.export: expected integer")
        out["export"] = value["export"]
    return out


def norm_bool(value: Any, where: str, default: bool | None = None) -> bool | None:
    if value is None:
        return default
    if not isinstance(value, bool):
        fail(f"{where}: expected boolean, got {type(value).__name__}")
    return value


def norm_int(value: Any, where: str, default: int | None = None) -> int | None:
    if value is None:
        return default
    if isinstance(value, bool) or not isinstance(value, int):
        fail(f"{where}: expected integer, got {type(value).__name__}")
    return value


def norm_number(value: Any, where: str, default: float | int | None = None) -> float | int | None:
    if value is None:
        return default
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        fail(f"{where}: expected number, got {type(value).__name__}")
    return value


def norm_str(value: Any, where: str, default: str | None = None) -> str | None:
    if value is None:
        return default
    if not isinstance(value, str):
        fail(f"{where}: expected string, got {type(value).__name__}")
    return value


def norm_asset_list(value: Any, where: str, nullable: bool = True) -> list[str] | None:
    if value is None:
        if nullable:
            return None
        fail(f"{where}: expected list, got null")
    if not isinstance(value, list):
        fail(f"{where}: expected list, got {type(value).__name__}")
    return [norm_asset(item, f"{where}[{i}]", nullable=False) for i, item in enumerate(value)]


def norm_ref(value: Any, where: str) -> str:
    """Normalize a local JSON ``{"$ref": "#/objects/N"}`` reference."""
    if not isinstance(value, dict) or set(value) != {"$ref"}:
        fail(f"{where}: expected {{'$ref': ...}} object")
    ref = value["$ref"]
    if not isinstance(ref, str) or not ref.startswith("#/objects/"):
        fail(f"{where}: unsupported $ref {ref!r}")
    return ref


# ---------------------------------------------------------------------------
# Input verification
# ---------------------------------------------------------------------------


class Inputs:
    """Verified view over e08 extracted JSON and b02 census."""

    def __init__(self, extracted_dir: Path, census_path: Path):
        self.extracted = Path(extracted_dir)
        self.census_path = Path(census_path)

        self.index_path = self.extracted / "index.json"
        self.index_raw = self._read(self.index_path, "e08 extracted index")
        self.index_sha = sha256_hex(self.index_raw)
        try:
            self.index = json.loads(self.index_raw.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
            fail(f"e08 index.json is not valid UTF-8 JSON: {exc}")

        self.census_raw = self._read(self.census_path, "b02 census")
        self.census_sha = sha256_hex(self.census_raw)
        try:
            self.census = json.loads(self.census_raw.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
            fail(f"b02 census is not valid UTF-8 JSON: {exc}")

        self.raw: dict[str, bytes] = {}
        self.files: dict[str, Any] = {}
        self.text_tables: list[dict[str, Any]] = []
        self.text_tables_by_name: dict[str, dict[str, Any]] = {}
        self.text_lookup: dict[str, dict[str, dict[str, str]]] = {}

        self._verify_extracted()
        self._verify_text_tables()
        self._verify_census()

    @staticmethod
    def _read(path: Path, label: str) -> bytes:
        if not path.is_file():
            fail(f"{label} not found: {path}")
        return path.read_bytes()

    # -- e08 -----------------------------------------------------------------

    def _verify_extracted(self) -> None:
        index = self.index
        check_keys(
            index,
            (
                "schemaVersion",
                "generator",
                "source",
                "stats",
                "bacchusRootClassCounts",
                "categories",
                "files",
                "references",
                "undecodableReport",
                "inventoryFile",
                "canonicalization",
            ),
            "e08 index.json",
        )
        if index["schemaVersion"] != 1:
            fail(f"e08 index schemaVersion {index['schemaVersion']!r} != 1")
        files_meta = index["files"]
        if not isinstance(files_meta, dict):
            fail("e08 index.files must be an object")
        if len(files_meta) != EXPECTED_INDEXED_FILES:
            fail(
                f"e08 index.files has {len(files_meta)} entries, expected "
                f"{EXPECTED_INDEXED_FILES}"
            )

        on_disk = {
            p.relative_to(self.extracted).as_posix()
            for p in self.extracted.rglob("*")
            if p.is_file()
        }
        expected_disk = set(files_meta) | {"index.json"}
        if on_disk != expected_disk:
            fail(
                "e08 extracted directory drift: missing="
                f"{sorted(expected_disk - on_disk)} extra={sorted(on_disk - expected_disk)}"
            )

        categories = index["categories"]
        check_keys(
            categories,
            EXPECTED_CATEGORY_COUNTS.keys(),
            "e08 index.categories",
        )
        cat_declared = {}
        cat_files: dict[str, list[str]] = defaultdict(list)
        for cat, info in categories.items():
            check_keys(info, ("recordCount", "files"), f"e08 categories.{cat}")
            cat_declared[cat] = info["recordCount"]
            files_list = info["files"]
            if not isinstance(files_list, list) or not all(
                isinstance(f, str) for f in files_list
            ):
                fail(f"e08 categories.{cat}.files: expected string list")
        if cat_declared != EXPECTED_CATEGORY_COUNTS:
            fail(f"e08 category counts drifted: {cat_declared}")

        cat_sum = defaultdict(int)
        text_table_files = []
        for rel, meta in sorted(files_meta.items()):
            check_keys(
                meta,
                ("category", "recordCount", "bytes", "sha256"),
                f"e08 files[{rel}]",
            )
            cat = meta["category"]
            if cat not in categories:
                fail(f"e08 files[{rel}] has unknown category {cat!r}")
            data = self._read(self.extracted / rel, f"e08 extracted file {rel}")
            self.raw[rel] = data
            if len(data) != meta["bytes"]:
                fail(f"{rel}: byte size {len(data)} != index {meta['bytes']}")
            digest = sha256_hex(data)
            if digest != meta["sha256"]:
                fail(f"{rel}: sha256 {digest} != index {meta['sha256']}")
            cat_sum[cat] += meta["recordCount"]
            cat_files[cat].append(rel)

            if rel.endswith(".json"):
                try:
                    parsed = json.loads(data.decode("utf-8"))
                except (UnicodeDecodeError, json.JSONDecodeError) as exc:
                    fail(f"{rel}: invalid UTF-8 JSON: {exc}")
                self.files[rel] = parsed
                self._verify_record_count(rel, meta, parsed)
                if cat == "text_tables" and rel != "text/index.json":
                    text_table_files.append(rel)

        for cat, info in categories.items():
            if cat_sum[cat] != info["recordCount"]:
                fail(
                    f"e08 category {cat}: summed file recordCount {cat_sum[cat]} "
                    f"!= declared {info['recordCount']}"
                )

        # Make sure every expected asset-bearing category has at least one file.
        indexed_cats = {meta["category"] for meta in files_meta.values()}
        missing_cats = sorted(set(categories) - indexed_cats)
        if missing_cats:
            fail(f"e08 categories without files: {missing_cats}")
        for cat, info in categories.items():
            declared_files = sorted(info["files"])
            actual_files = sorted(cat_files[cat])
            if declared_files != actual_files:
                fail(
                    f"e08 categories.{cat}.files disagrees with index.files: "
                    f"declared={declared_files} actual={actual_files}"
                )

        stats = index["stats"]
        for key, expected in (
            ("dataTables", 3),
            ("localizeTables", 17),
            ("eventScripts", 127),
            ("soundWaves", 890),
            ("soundCues", 5),
            ("soundSystemAssets", 11),
        ):
            if stats.get(key) != expected:
                fail(f"e08 stats.{key} = {stats.get(key)!r}, expected {expected}")

        # references / undecodable report summaries must agree with the report
        # files that ship beside them.
        ref_report = self.files.get("references_report.json")
        if not isinstance(ref_report, dict):
            fail("references_report.json missing or not an object")
        ref_summary = ref_report.get("summary")
        if not isinstance(ref_summary, dict):
            fail("references_report.json missing summary")
        for key in ("uniqueExternalReferences", "resolvedToUassetPackages",
                    "resolvedToUmapMaps", "resolvedToOtherContentOrEnginePaths",
                    "unresolved"):
            if key not in ref_summary:
                fail(f"references_report.json summary missing {key}")
        if len(ref_report.get("unresolved", [])) != ref_summary["unresolved"]:
            fail("references_report.json unresolved list disagrees with summary")
        idx_refs = index.get("references") or {}
        if idx_refs.get("unresolved") != ref_summary["unresolved"]:
            fail("e08 index.references.unresolved disagrees with references_report.json")

        undec = self.files.get("undecodable_assets.json")
        if not isinstance(undec, dict):
            fail("undecodable_assets.json missing or not an object")
        undec_summary = undec.get("summary")
        if not isinstance(undec_summary, dict):
            fail("undecodable_assets.json missing summary")
        issues = undec.get("inScopeIssues")
        if not isinstance(issues, list) or len(issues) != undec_summary.get("inScopeEntries"):
            fail("undecodable_assets.json inScopeIssues disagrees with summary")
        pkg_logs = undec.get("allBacchusPackagesWithDecodeLogs")
        if not isinstance(pkg_logs, list):
            fail("undecodable_assets.json missing package decode log list")
        idx_undec = index.get("undecodableReport") or {}
        if idx_undec.get("inScopeIssues") != undec_summary["inScopeEntries"]:
            fail("e08 index.undecodableReport disagrees with undecodable_assets.json")
        if idx_undec.get("allBacchusPackagesWithDecodeLogs") != len(pkg_logs):
            fail("e08 index.undecodableReport package count disagrees")

    def _verify_record_count(self, rel: str, meta: dict[str, Any], parsed: Any) -> None:
        # e08 recordCount counts documents/tables/assets per file: 1 for each
        # DataTable and localization table file, 0 for reports and text/index.json.
        if rel == "text/index.json":
            if meta["recordCount"] != 0:
                fail(f"{rel}: expected recordCount 0, got {meta['recordCount']}")
            return
        if rel.startswith("text/"):
            if meta["recordCount"] != 1:
                fail(f"{rel}: expected recordCount 1, got {meta['recordCount']}")
            if len(parsed.get("entries", [])) != parsed.get("entryCount"):
                fail(f"{rel}: entries length != entryCount")
            return
        if rel.startswith("data/tables/"):
            if meta["recordCount"] != 1:
                fail(f"{rel}: expected recordCount 1, got {meta['recordCount']}")
            rows = parsed.get("rows")
            if not isinstance(rows, (dict, list)):
                fail(f"{rel}: missing rows")
            if len(rows) != parsed.get("rowCount"):
                fail(f"{rel}: rows length != rowCount")
            return
        if rel in ("references_report.json", "undecodable_assets.json", "inventory.tsv"):
            if meta["recordCount"] != 0:
                fail(f"{rel}: expected recordCount 0, got {meta['recordCount']}")
            return
        assets = parsed.get("assets")
        if not isinstance(assets, list):
            fail(f"{rel}: expected assets array")
        if len(assets) != parsed.get("assetCount"):
            fail(f"{rel}: assets length != assetCount")
        if len(assets) != meta["recordCount"]:
            fail(f"{rel}: assets length != index recordCount")

    # -- text ----------------------------------------------------------------

    def _verify_text_tables(self) -> None:
        ti = self.files.get("text/index.json")
        if not isinstance(ti, dict):
            fail("text/index.json missing or not an object")
        check_keys(
            ti,
            ("category", "languageOrder", "totalKeys", "tables"),
            "text/index.json",
        )
        if ti["languageOrder"] != EXPECTED_LANGUAGES:
            fail(f"text/index.json languageOrder drifted: {ti['languageOrder']}")
        tables = ti["tables"]
        if not isinstance(tables, list) or len(tables) != EXPECTED_CATEGORY_COUNTS["text_tables"]:
            fail("text/index.json tables list count drift")
        total_keys = 0
        seen_names: set[str] = set()
        for entry in tables:
            check_keys(
                entry,
                ("asset", "file", "keyCount", "languages", "lengthMismatches"),
                f"text/index.json tables[{len(seen_names)}]",
            )
            rel = entry["file"]
            if rel not in self.files:
                fail(f"text/index.json references unknown file {rel}")
            src = self.files[rel]
            check_keys(
                src,
                ("asset", "className", "name", "exportIndex", "languages",
                 "entryCount", "entries"),
                rel,
            )
            name = src["name"]
            if name in seen_names:
                fail(f"duplicate text table name {name}")
            seen_names.add(name)
            if entry["asset"] != src["asset"]:
                fail(f"{rel}: asset mismatch with text/index.json")
            if src["className"] != "LocalizeTextData":
                fail(f"{rel}: unexpected className {src['className']!r}")
            raw_langs = src["languages"]
            if len(raw_langs) != len(EXPECTED_LANGUAGES):
                fail(f"{rel}: expected 15 languages, got {len(raw_langs)}")
            lower_langs = [lang.lower() for lang in raw_langs]
            if lower_langs != EXPECTED_LANGUAGES:
                fail(f"{rel}: normalized language order differs from languageOrder")
            if entry["languages"] != len(raw_langs):
                fail(f"{rel}: languages count mismatch")
            if entry["keyCount"] != src["entryCount"] or src["entryCount"] != len(src["entries"]):
                fail(f"{rel}: key count drift")
            if entry["lengthMismatches"] != 0:
                fail(f"{rel}: lengthMismatches={entry['lengthMismatches']}")
            keys: set[str] = set()
            lookup: dict[str, dict[str, str]] = {}
            normalized_entries = []
            for idx, e in enumerate(src["entries"]):
                check_keys(e, ("key", "texts"), f"{rel}.entries[{idx}]")
                key = e["key"]
                if not isinstance(key, str) or not key:
                    fail(f"{rel}.entries[{idx}]: invalid key")
                if key in keys:
                    fail(f"{rel}: duplicate key {key!r}")
                keys.add(key)
                texts = e["texts"]
                if not isinstance(texts, dict):
                    fail(f"{rel}[{key}]: texts must be an object")
                norm_texts: dict[str, str] = {}
                for lang_raw, text in texts.items():
                    if not isinstance(text, str):
                        fail(f"{rel}[{key}].{lang_raw}: expected string")
                    lang = lang_raw.lower()
                    if lang in norm_texts:
                        fail(f"{rel}[{key}]: duplicate language after lowercase: {lang_raw}")
                    if lang not in EXPECTED_LANGUAGES:
                        fail(f"{rel}[{key}]: unexpected language {lang_raw!r}")
                    norm_texts[lang] = text
                missing = [lang for lang in EXPECTED_LANGUAGES if lang not in norm_texts]
                if missing:
                    fail(f"{rel}[{key}]: missing language(s) {missing}")
                normalized_entries.append({"key": key, "texts": norm_texts})
                lookup[key] = norm_texts
            total_keys += len(keys)
            table_rec = {
                "asset": src["asset"],
                "className": src["className"],
                "name": name,
                "exportIndex": src["exportIndex"],
                "languages": list(EXPECTED_LANGUAGES),
                "sourceLanguages": list(raw_langs),
                "entries": normalized_entries,
                "keys": keys,
            }
            self.text_tables.append(table_rec)
            self.text_tables_by_name[name] = table_rec
            self.text_lookup[name] = lookup
        if total_keys != ti["totalKeys"] or total_keys != EXPECTED_TEXT_KEYS:
            fail(
                f"text key total {total_keys} != text/index totalKeys "
                f"{ti['totalKeys']} / expected {EXPECTED_TEXT_KEYS}"
            )
        self.languages = list(EXPECTED_LANGUAGES)

    # -- b02 census ----------------------------------------------------------

    def _verify_census(self) -> None:
        c = self.census
        if c.get("schema") != "dgps4-gameplay-data-assets-v1":
            fail(f"b02 census schema {c.get('schema')!r} unexpected")
        rows = c.get("inventory")
        if not isinstance(rows, list) or len(rows) != EXPECTED_CENSUS_ROWS:
            fail(
                f"b02 census inventory count "
                f"{len(rows) if isinstance(rows, list) else 'n/a'} != {EXPECTED_CENSUS_ROWS}"
            )
        summary = c.get("summary")
        if not isinstance(summary, dict):
            fail("b02 census missing summary")
        if summary.get("data_asset_like_total") != EXPECTED_CENSUS_ROWS:
            fail("b02 census summary.data_asset_like_total drifted")
        if sum(summary.get("by_tier", {}).values()) != EXPECTED_CENSUS_ROWS:
            fail("b02 census summary.by_tier does not sum to 406")
        required = {
            "asset_path", "asset_name", "directory", "tier", "category",
            "guessed_class", "cooked_class", "class_confidence", "name_class_hint",
            "chunk_index", "chunk_bytes", "package_flags", "export_count",
            "top_level_export_count", "package_name", "file",
        }
        seen_pkgs: set[str] = set()
        for idx, row in enumerate(rows):
            missing = sorted(required - set(row))
            if missing:
                fail(f"b02 census inventory[{idx}] missing {missing}")
            pkg = row["package_name"]
            if pkg in seen_pkgs:
                fail(f"b02 census duplicate package_name {pkg}")
            seen_pkgs.add(pkg)

    # -- convenience accessors ----------------------------------------------

    def assets(self, rel: str) -> list[dict[str, Any]]:
        doc = self.files[rel]
        assets = doc.get("assets")
        if not isinstance(assets, list):
            fail(f"{rel}: missing assets list")
        return assets

    def wrapper(self, rel: str) -> dict[str, Any]:
        return self.files[rel]

    def references_report(self) -> dict[str, Any]:
        return self.files["references_report.json"]

    def undecodable(self) -> dict[str, Any]:
        return self.files["undecodable_assets.json"]

    def text_key_exists(self, table: str, key: str) -> bool:
        return table in self.text_lookup and key in self.text_lookup[table]

    def extracted_asset_records(self) -> dict[str, list[dict[str, str]]]:
        """Map asset path -> list of {category, className} for all e08 data.

        Mirrors e08's asset records: typed asset wrappers, DataTables, and
        localization tables (``ui_asset_index`` entries are an inventory only
        and are excluded from the primary mapping; matches are still reported
        through the other categories).
        """
        out: dict[str, list[dict[str, str]]] = defaultdict(list)
        for rel, doc in self.files.items():
            if rel in ("index.json", "text/index.json", "references_report.json",
                       "undecodable_assets.json"):
                continue
            if rel.startswith("text/"):
                out[doc["asset"]].append(
                    {"category": "text_tables", "className": doc["className"], "file": rel}
                )
            elif rel.startswith("data/tables/"):
                out[doc["asset"]].append(
                    {"category": "data_tables", "className": doc["className"], "file": rel}
                )
            elif rel.endswith(".json") and "assets" in doc:
                cat = doc.get("category", rel)
                if rel == "ui/ui_asset_index.json":
                    continue
                for a in doc["assets"]:
                    if isinstance(a, dict) and "asset" in a:
                        out[a["asset"]].append(
                            {
                                "category": cat,
                                "className": a.get("className", ""),
                                "file": rel,
                            }
                        )
        return out


def json_pointer(base: str, segments: Iterable[Any]) -> str:
    parts = [str(base)]
    for seg in segments:
        if isinstance(seg, int):
            parts.append(f"[{seg}]")
        else:
            parts.append("." + str(seg))
    # first segment joined without dot
    head = parts[0]
    rest = "".join(parts[1:])
    return head + rest


def walk_text_refs(value: Any, pointer: str, out: list[tuple[str, str, str]]) -> None:
    """Collect every ``{table: str, key: str}`` dictionary in document order."""
    if isinstance(value, dict):
        if (
            len(value) == 2
            and isinstance(value.get("table"), str)
            and isinstance(value.get("key"), str)
        ):
            out.append((pointer, value["table"], value["key"]))
            return
        for k, v in value.items():
            walk_text_refs(v, pointer + "." + str(k), out)
    elif isinstance(value, list):
        for i, v in enumerate(value):
            walk_text_refs(v, pointer + f"[{i}]", out)


def walk_asset_refs(value: Any, out: list[str], skip_keys: tuple[str, ...] = ()) -> None:
    """Collect ``asset`` paths from dicts that carry a string ``asset`` key."""
    if isinstance(value, dict):
        if isinstance(value.get("asset"), str) and "asset" not in skip_keys:
            out.append(value["asset"])
        for k, v in value.items():
            if k in skip_keys:
                continue
            walk_asset_refs(v, out, skip_keys)
    elif isinstance(value, list):
        for v in value:
            walk_asset_refs(v, out, skip_keys)


def sorted_counter(counter: dict[str, int]) -> dict[str, int]:
    return {k: counter[k] for k in sorted(counter)}


FINGERPRINT_KEYS = (
    "SourceHash",
    "CompilerVersion",
    "SchemaFingerprint",
    "SettingsFingerprint",
    "TextNamespaceGuid",
)


def resolve_object_ref(ref: Any, objects: dict[str, Any], where: str) -> str:
    pointer = norm_ref(ref, where)
    key = pointer.rsplit("/", 1)[-1]
    if key not in objects:
        fail(f"{where}: unresolved object reference {pointer}")
    return key


def normalize_fingerprint(value: Any, where: str) -> dict[str, Any] | None:
    if value is None:
        return None
    check_keys(value, FINGERPRINT_KEYS, where)
    out: dict[str, Any] = {}
    for key in ("SourceHash", "CompilerVersion", "SchemaFingerprint", "SettingsFingerprint"):
        if key in value:
            v = value[key]
            if isinstance(v, bool) or not isinstance(v, int):
                fail(f"{where}.{key}: expected integer")
            out[key[0].lower() + key[1:]] = v
    if "TextNamespaceGuid" in value:
        v = value["TextNamespaceGuid"]
        if not isinstance(v, str):
            fail(f"{where}.TextNamespaceGuid: expected string")
        out["textNamespaceGuid"] = v
    return out


def summarize_script(asset: Any, category: str, where: str) -> dict[str, Any]:
    """Summarize one e08 script record without copying full commands/objects."""
    check_keys(
        asset,
        (
            "asset",
            "className",
            "name",
            "exportIndex",
            "properties",
            "objects",
            "decodeWarningCount",
            "decodeWarnings",
        ),
        where,
        ("asset", "className", "name", "properties"),
    )
    props = asset["properties"]
    check_keys(props, ("Commands", "Fingerprint", "TextNamespaceGuid"), where + ".properties")
    commands = props.get("Commands") or []
    if not isinstance(commands, list):
        fail(f"{where}.properties.Commands: expected list")
    objects = asset.get("objects") or {}
    if not isinstance(objects, dict):
        fail(f"{where}.objects: expected object")
    for obj_key, obj in objects.items():
        check_keys(
            obj,
            ("name", "className", "outer", "template", "properties"),
            f"{where}.objects[{obj_key}]",
            ("name", "className", "properties"),
        )
        if not isinstance(obj["properties"], dict):
            fail(f"{where}.objects[{obj_key}].properties: expected object")

    command_classes: dict[str, int] = {}
    for i, cmd in enumerate(commands):
        obj_key = resolve_object_ref(cmd, objects, f"{where}.properties.Commands[{i}]")
        cls = objects[obj_key]["className"]
        command_classes[cls] = command_classes.get(cls, 0) + 1

    object_classes: dict[str, int] = {}
    text_refs: list[tuple[str, str, str]] = []
    asset_refs: list[str] = []
    for obj_key in sorted(objects, key=lambda k: (len(k), k)):
        obj = objects[obj_key]
        cls = obj["className"]
        object_classes[cls] = object_classes.get(cls, 0) + 1
        base = f"{where}.objects[{obj_key}].properties"
        walk_text_refs(obj["properties"], base, text_refs)
        walk_asset_refs(obj["properties"], asset_refs)

    warnings_list = asset.get("decodeWarnings") or []
    if not isinstance(warnings_list, list):
        fail(f"{where}.decodeWarnings: expected list")
    warning_count = asset.get("decodeWarningCount", 0) or 0
    if warning_count != len(warnings_list):
        fail(
            f"{where}: decodeWarningCount {warning_count} != "
            f"len(decodeWarnings) {len(warnings_list)}"
        )

    return {
        "asset": asset["asset"],
        "name": asset["name"],
        "className": asset["className"],
        "exportIndex": asset.get("exportIndex", 0),
        "category": category,
        "commandCount": len(commands),
        "objectCount": len(objects),
        "commandClassHistogram": sorted_counter(command_classes),
        "objectClassHistogram": sorted_counter(object_classes),
        "textRefs": text_refs,
        "assetRefs": asset_refs,
        "fingerprint": normalize_fingerprint(props.get("Fingerprint"), where + ".properties.Fingerprint"),
        "textNamespaceGuid": props.get("TextNamespaceGuid"),
        "warningCount": warning_count,
        "warnings": list(warnings_list),
    }


def is_hex64(value: str) -> bool:
    return bool(re.fullmatch(r"[0-9a-f]{64}", value or ""))
