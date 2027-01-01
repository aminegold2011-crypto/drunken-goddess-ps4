"""Diagnostics, b02 asset census, and the r03-compatible raw gameplay bundle."""

from __future__ import annotations

import re
from collections import Counter
from typing import Any

from .common import (
    EXPECTED_CENSUS_ROWS,
    EXPECTED_LANGUAGES,
    Inputs,
    check_keys,
    fail,
    norm_bool,
    norm_int,
    norm_str,
    sorted_counter,
    walk_text_refs,
)

CENSUS_ROW_KEYS = (
    "asset_path",
    "file",
    "asset_name",
    "directory",
    "tier",
    "category",
    "guessed_class",
    "cooked_class",
    "class_confidence",
    "name_based_class_guess",
    "cooked_class_ref_kind",
    "name_prefix",
    "name_class_hint",
    "evidence",
    "chunk_index",
    "chunk_bytes",
    "package_name",
    "primary_export_index",
    "primary_export_selection_rule",
    "top_level_export_count",
    "main_export_name",
    "main_export_public_hash",
    "export_count",
    "local_name_count",
    "package_flags",
    "cue4parse_class",
    "cue4parse_property_names",
    "cue4parse_data_table",
)

# e08 known coverage gaps: these four FText references point at keys/tables that
# are absent from the extracted localization tables.  They are game-data gaps
# (not compiler bugs); the audit fails if the set changes.
KNOWN_TEXT_REF_GAPS = frozenset(
    {
        (
            "data/fam_skills.json",
            "$.assets[9].properties.ItemName",
            "DA_LocalizeTextData_FamRule",
            "SYS_01RUL_10_00",
            "missing_key",
        ),
        (
            "data/fam_skills.json",
            "$.assets[9].properties.SkillDataMap[0].Value.SkillName",
            "DA_LocalizeTextData_FamRule",
            "SYS_01RUL_10_00",
            "missing_key",
        ),
        (
            "data/fam_skills.json",
            "$.assets[9].properties.SkillDataMap[0].Value.RankDataMap[0].Value.SkillDescriptionMain",
            "DA_LocalizeTextData_FamRule",
            "SYS_01RUL_10_01",
            "missing_key",
        ),
        (
            "event_scripts/search.json",
            "$.assets[1].objects.31.properties.Text",
            "d313a61d-417b-7093-0a76-0580886f86a5",
            "c4ca4238a0b923820dcc509a6f75849b",
            "missing_table",
        ),
    }
)

R03_WRAPPER_TABLES = (
    "drinks",
    "skill_items",
    "fam_skills",
    "key_items",
    "deck_templates",
    "game_levels",
    "main_game_rule",
)
R03_TEXT_TABLES = (
    "DA_LocalizeTextData_Drink",
    "DA_LocalizeTextData_FamRule",
    "DA_LocalizeTextData_Item",
    "DA_LocalizeTextData_Trick",
)
PLAYER_LEVEL_ROW_KEYS = (
    "XPToThisLevel",
    "XPToThisLevelHard",
    "AlcoholMax",
    "TrickCount",
    "HandLimit",
    "LP",
    "SoulCapacity",
    "SoulVariety",
)


def _json_safe(value: Any, where: str) -> Any:
    if value is None or isinstance(value, (bool, int, float, str)):
        return value
    if isinstance(value, list):
        return [_json_safe(v, where + f"[{i}]") for i, v in enumerate(value)]
    if isinstance(value, dict):
        out = {}
        for k, v in value.items():
            if not isinstance(k, str):
                fail(f"{where}: non-string object key")
            out[k] = _json_safe(v, where + "." + k)
        return out
    fail(f"{where}: unsupported JSON value type {type(value).__name__}")
    raise AssertionError("unreachable")


def _require_str(value: Any, where: str) -> str:
    out = norm_str(value, where)
    if out is None:
        fail(f"{where}: expected string")
    return out


def _require_int(value: Any, where: str) -> int:
    out = norm_int(value, where)
    if out is None:
        fail(f"{where}: expected integer")
    return out


# ---------------------------------------------------------------------------
# Census cross-check (shared by asset_census and diagnostics)
# ---------------------------------------------------------------------------


def census_crosscheck(inp: Inputs) -> tuple[dict[str, Any], dict[str, Any]]:
    """Compare b02 census rows against the e08 extracted asset inventory."""
    rows = inp.census["inventory"]
    primary = inp.extracted_asset_records()
    census_paths = {r["package_name"]: r for r in rows}
    if len(census_paths) != EXPECTED_CENSUS_ROWS:
        fail("census: duplicate package names in inventory")

    primary_paths = set(primary)
    matched = primary_paths & set(census_paths)
    census_only = sorted(set(census_paths) - primary_paths)
    primary_only = sorted(primary_paths - set(census_paths))

    census_only_by_category = Counter(census_paths[p]["category"] for p in census_only)
    census_only_by_class = Counter(census_paths[p]["cooked_class"] for p in census_only)
    primary_only_by_category = Counter(
        rec["category"] for p in primary_only for rec in primary[p]
    )

    ui_rows = inp.assets("ui/ui_asset_index.json")
    ui_paths = {r["asset"] for r in ui_rows}
    ui_primary_overlap = sorted(ui_paths & primary_paths)
    union_paths = primary_paths | ui_paths
    union_only = sorted(union_paths - set(census_paths))

    summary = {
        "censusRows": len(rows),
        "extractedPrimaryAssets": len(primary_paths),
        "matchedExtracted": len(matched),
        "censusRowsNotExtracted": len(census_only),
        "censusOnlyByCategory": sorted_counter(census_only_by_category),
        "censusOnlyByCookedClass": sorted_counter(census_only_by_class),
        "censusOnlyAssets": census_only,
        "extractedPrimaryNotInCensus": len(primary_only),
        "extractedPrimaryNotInCensusByCategory": sorted_counter(
            primary_only_by_category
        ),
        "uiInventoryRows": len(ui_rows),
        "uiInventoryPrimaryOverlap": len(ui_primary_overlap),
        "uniqueExtractedIncludingUiInventory": len(union_paths),
        "uniqueExtractedNotInCensusIncludingUiInventory": len(union_only),
    }
    lists = {
        "censusOnlyAssets": census_only,
        "uiInventoryPrimaryOverlap": ui_primary_overlap,
    }
    return summary, lists


# ---------------------------------------------------------------------------
# Asset census dataset
# ---------------------------------------------------------------------------


def build_asset_census(inp: Inputs) -> tuple[dict[str, Any], dict[str, Any]]:
    c = inp.census
    check_keys(
        c,
        (
            "schema",
            "tool",
            "source",
            "summary",
            "inventory",
            "excluded_prefix_lookalikes",
            "representatives",
            "cross_check_with_a07",
            "typed_inspection_provenance",
            "extraction_plan",
            "directory_index_sha256",
            "directory_index_sorted_paths",
        ),
        "data_assets.json",
    )
    raw_rows = c["inventory"]
    if len(raw_rows) != EXPECTED_CENSUS_ROWS:
        fail(f"census: expected {EXPECTED_CENSUS_ROWS} rows, got {len(raw_rows)}")

    rows = []
    seen_assets: set[str] = set()
    seen_packages: set[str] = set()
    property_rows = 0
    property_total = 0
    for i, raw in enumerate(raw_rows):
        where = f"census.inventory[{i}]"
        check_keys(
            raw,
            CENSUS_ROW_KEYS,
            where,
            tuple(
                k
                for k in CENSUS_ROW_KEYS
                if k
                not in (
                    "cue4parse_class",
                    "cue4parse_property_names",
                    "cue4parse_data_table",
                )
            ),
        )
        asset_path = _require_str(raw["asset_path"], where + ".asset_path")
        package_name = _require_str(raw["package_name"], where + ".package_name")
        if asset_path in seen_assets:
            fail(f"{where}: duplicate asset_path {asset_path!r}")
        if package_name in seen_packages:
            fail(f"{where}: duplicate package_name {package_name!r}")
        seen_assets.add(asset_path)
        seen_packages.add(package_name)

        raw_props = raw.get("cue4parse_property_names")
        if raw_props is None:
            props = None
        else:
            if not isinstance(raw_props, list) or not all(
                isinstance(p, str) for p in raw_props
            ):
                fail(f"{where}.cue4parse_property_names: expected string list")
            props = list(raw_props)
            property_rows += 1
            property_total += len(props)

        cue_class = norm_str(raw.get("cue4parse_class"), where + ".cue4parse_class")
        raw_table = raw.get("cue4parse_data_table")
        if raw_table is None:
            cue_table = None
        else:
            check_keys(
                raw_table,
                ("row_struct", "row_count", "columns"),
                where + ".cue4parse_data_table",
                ("row_struct", "row_count", "columns"),
            )
            columns = raw_table["columns"]
            if not isinstance(columns, list) or not all(
                isinstance(col, str) for col in columns
            ):
                fail(
                    f"{where}.cue4parse_data_table.columns: expected string list"
                )
            cue_table = {
                "rowStruct": _require_str(
                    raw_table["row_struct"],
                    where + ".cue4parse_data_table.row_struct",
                ),
                "rowCount": _require_int(
                    raw_table["row_count"],
                    where + ".cue4parse_data_table.row_count",
                ),
                "columns": list(columns),
            }
        rec = {
            "assetPath": asset_path,
            "file": _require_str(raw["file"], where + ".file"),
            "assetName": _require_str(raw["asset_name"], where + ".asset_name"),
            "directory": _require_str(raw["directory"], where + ".directory"),
            "tier": _require_str(raw["tier"], where + ".tier"),
            "category": _require_str(raw["category"], where + ".category"),
            "guessedClass": _require_str(raw["guessed_class"], where + ".guessed_class"),
            "cookedClass": _require_str(raw["cooked_class"], where + ".cooked_class"),
            "classConfidence": _require_str(
                raw["class_confidence"], where + ".class_confidence"
            ),
            "nameBasedClassGuess": _require_str(
                raw["name_based_class_guess"], where + ".name_based_class_guess"
            ),
            "cookedClassRefKind": _require_str(
                raw["cooked_class_ref_kind"], where + ".cooked_class_ref_kind"
            ),
            "namePrefix": norm_str(raw.get("name_prefix"), where + ".name_prefix"),
            "nameClassHint": norm_str(
                raw.get("name_class_hint"), where + ".name_class_hint"
            ),
            "chunkIndex": _require_int(raw["chunk_index"], where + ".chunk_index"),
            "chunkBytes": _require_int(raw["chunk_bytes"], where + ".chunk_bytes"),
            "packageName": package_name,
            "primaryExportIndex": _require_int(
                raw["primary_export_index"], where + ".primary_export_index"
            ),
            "primaryExportSelectionRule": _require_str(
                raw["primary_export_selection_rule"],
                where + ".primary_export_selection_rule",
            ),
            "topLevelExportCount": _require_int(
                raw["top_level_export_count"], where + ".top_level_export_count"
            ),
            "mainExportName": _require_str(
                raw["main_export_name"], where + ".main_export_name"
            ),
            "mainExportPublicHash": _require_str(
                raw["main_export_public_hash"], where + ".main_export_public_hash"
            ),
            "exportCount": _require_int(raw["export_count"], where + ".export_count"),
            "localNameCount": _require_int(
                raw["local_name_count"], where + ".local_name_count"
            ),
            "packageFlags": _require_str(raw["package_flags"], where + ".package_flags"),
            "cue4parseClass": cue_class,
            "cue4parsePropertyNames": props,
            "cue4parseDataTable": cue_table,
        }
        rows.append(rec)
    rows.sort(key=lambda r: r["assetPath"])

    cross, cross_lists = census_crosscheck(inp)
    summary_raw = _json_safe(c["summary"], "census.summary")
    data = {
        "censusSchema": _require_str(c["schema"], "census.schema"),
        "censusTool": _json_safe(c["tool"], "census.tool"),
        "censusSource": _json_safe(c["source"], "census.source"),
        "directoryIndexSha256": _require_str(
            c["directory_index_sha256"], "census.directory_index_sha256"
        ),
        "directoryIndexPathCount": len(c["directory_index_sorted_paths"]),
        "censusSummary": summary_raw,
        "rows": rows,
        "extractedCrossCheck": cross,
        "extractedCrossCheckLists": cross_lists,
        "droppedRowFields": ["evidence"],
    }
    tier_counter = Counter(r["tier"] for r in rows)
    cat_counter = Counter(r["category"] for r in rows)
    counts = {
        "censusRows": len(rows),
        "tiers": sorted_counter(tier_counter),
        "categories": sorted_counter(cat_counter),
        "rowsWithCue4parsePropertyNames": property_rows,
        "cue4parsePropertyNamesTotal": property_total,
        "rowsWithCue4parseDataTable": sum(1 for r in rows if r["cue4parseDataTable"]),
        "matchedExtracted": cross["matchedExtracted"],
        "censusRowsNotExtracted": cross["censusRowsNotExtracted"],
        "extractedPrimaryAssets": cross["extractedPrimaryAssets"],
        "extractedPrimaryNotInCensus": cross["extractedPrimaryNotInCensus"],
        "uiInventoryRows": cross["uiInventoryRows"],
        "uniqueExtractedIncludingUiInventory": cross[
            "uniqueExtractedIncludingUiInventory"
        ],
        "uniqueExtractedNotInCensusIncludingUiInventory": cross[
            "uniqueExtractedNotInCensusIncludingUiInventory"
        ],
    }
    return data, counts


# ---------------------------------------------------------------------------
# Diagnostics dataset
# ---------------------------------------------------------------------------


def _owner_asset_from_pointer(rel: str, pointer: str, doc: Any) -> str | None:
    m = re.match(r"^\$\.assets\[(\d+)\]", pointer)
    if not m or not isinstance(doc, dict):
        return None
    index = int(m.group(1))
    assets = doc.get("assets")
    if isinstance(assets, list) and 0 <= index < len(assets):
        asset = assets[index]
        if isinstance(asset, dict):
            name = asset.get("name")
            if isinstance(name, str):
                return name
    return None


def _text_reference_audit(inp: Inputs) -> dict[str, Any]:
    by_file: Counter[str] = Counter()
    by_table: Counter[str] = Counter()
    failures = []
    scanned = 0
    for rel in sorted(inp.files):
        if not rel.endswith(".json"):
            continue
        if rel.startswith("text/"):
            continue
        if rel in ("references_report.json", "undecodable_assets.json"):
            continue
        scanned += 1
        doc = inp.files[rel]
        refs: list[tuple[str, str, str]] = []
        walk_text_refs(doc, "$", refs)
        if refs:
            by_file[rel] = len(refs)
        for pointer, table, key in refs:
            by_table[table] += 1
            if not inp.text_key_exists(table, key):
                reason = (
                    "missing_key"
                    if table in inp.text_tables_by_name
                    else "missing_table"
                )
                failures.append(
                    {
                        "file": rel,
                        "pointer": pointer,
                        "table": table,
                        "key": key,
                        "reason": reason,
                        "ownerAsset": _owner_asset_from_pointer(rel, pointer, doc),
                    }
                )
    failures.sort(key=lambda f: (f["file"], f["pointer"], f["table"], f["key"]))
    actual = {
        (f["file"], f["pointer"], f["table"], f["key"], f["reason"]) for f in failures
    }
    if actual != KNOWN_TEXT_REF_GAPS:
        unexpected = sorted(actual - KNOWN_TEXT_REF_GAPS)
        absent = sorted(KNOWN_TEXT_REF_GAPS - actual)
        fail(
            "text reference audit drifted from the four known gaps: "
            f"unexpected={unexpected} no_longer_failing={absent}"
        )
    total = sum(by_table.values())
    used_tables = set(by_table)
    all_tables = set(inp.text_tables_by_name)
    unused = sorted(all_tables - used_tables)
    if unused != [
        "DA_LocalizeTextData_DEMO",
        "DA_LocalizeTextData_Help",
        "DA_LocalizeTextData_Trophy",
    ]:
        fail(f"text reference audit: unused table set changed: {unused}")

    return {
        "scannedJsonFiles": scanned,
        "filesWithTextRefs": len(by_file),
        "totalTextRefs": total,
        "resolvedTextRefs": total - len(failures),
        "unresolvedTextRefs": len(failures),
        "byFile": dict(sorted(by_file.items())),
        "byTable": dict(sorted(by_table.items())),
        "unusedTables": unused,
        "failures": failures,
        "knownGapCount": len(KNOWN_TEXT_REF_GAPS),
    }


def _undecodable_diagnostics(inp: Inputs) -> dict[str, Any]:
    raw = inp.undecodable()
    check_keys(
        raw,
        (
            "schemaVersion",
            "summary",
            "inScopeIssues",
            "allBacchusPackagesWithDecodeLogs",
            "notes",
        ),
        "undecodable_assets.json",
    )
    issues_in = raw["inScopeIssues"]
    issues = []
    status_counter: Counter[str] = Counter()
    for i, issue in enumerate(issues_in):
        where = f"undecodable_assets.inScopeIssues[{i}]"
        check_keys(
            issue,
            ("asset", "rootClass", "status", "note", "warningCount", "messages"),
            where,
            ("asset", "rootClass", "status", "warningCount"),
        )
        messages = issue.get("messages") or []
        if not isinstance(messages, list) or not all(
            isinstance(m, str) for m in messages
        ):
            fail(f"{where}.messages: expected string list")
        status = _require_str(issue["status"], where + ".status")
        status_counter[status] += 1
        issues.append(
            {
                "asset": _require_str(issue["asset"], where + ".asset"),
                "rootClass": _require_str(issue["rootClass"], where + ".rootClass"),
                "status": status,
                "note": norm_str(issue.get("note"), where + ".note"),
                "warningCount": _require_int(
                    issue["warningCount"], where + ".warningCount"
                ),
                "messageCount": len(messages),
                "messages": list(messages),
            }
        )
    issues.sort(key=lambda r: (r["asset"], r["status"]))

    logs_in = raw["allBacchusPackagesWithDecodeLogs"]
    logs = []
    log_class_counter: Counter[str] = Counter()
    for i, log in enumerate(logs_in):
        where = f"undecodable_assets.allBacchusPackagesWithDecodeLogs[{i}]"
        check_keys(
            log,
            (
                "asset",
                "rootClass",
                "rootName",
                "rootProperties",
                "warningCount",
                "rootDecodeFailed",
                "messages",
            ),
            where,
            (
                "asset",
                "rootClass",
                "rootName",
                "rootProperties",
                "warningCount",
                "rootDecodeFailed",
            ),
        )
        failed = norm_bool(log["rootDecodeFailed"], where + ".rootDecodeFailed")
        if failed is None:
            fail(f"{where}.rootDecodeFailed: expected boolean")
        root_class = _require_str(log["rootClass"], where + ".rootClass")
        log_class_counter[root_class] += 1
        messages = log.get("messages") or []
        if not isinstance(messages, list):
            fail(f"{where}.messages: expected list")
        logs.append(
            {
                "asset": _require_str(log["asset"], where + ".asset"),
                "rootClass": root_class,
                "rootName": _require_str(log["rootName"], where + ".rootName"),
                "rootProperties": _require_int(
                    log["rootProperties"], where + ".rootProperties"
                ),
                "warningCount": _require_int(
                    log["warningCount"], where + ".warningCount"
                ),
                "rootDecodeFailed": failed,
                "messageCount": len(messages),
            }
        )
    logs.sort(key=lambda r: r["asset"])

    notes = raw.get("notes")
    if not isinstance(notes, list) or not all(isinstance(n, str) for n in notes):
        fail("undecodable_assets.notes: expected string list")

    return {
        "summary": _json_safe(raw["summary"], "undecodable_assets.summary"),
        "notes": list(notes),
        "inScopeIssues": issues,
        "inScopeStatusHistogram": sorted_counter(status_counter),
        "packageDecodeLogCount": len(logs),
        "packageDecodeLogClassHistogram": sorted_counter(log_class_counter),
        "packageDecodeLogs": logs,
        "inScopeRootDecodeFailed": sum(
            1 for r in issues if r["status"] == "root_decode_failed"
        ),
        "packageLogsRootDecodeFailed": sum(1 for r in logs if r["rootDecodeFailed"]),
    }


def build_diagnostics(inp: Inputs) -> tuple[dict[str, Any], dict[str, Any]]:
    from . import world

    ref_report = inp.references_report()
    check_keys(
        ref_report,
        (
            "summary",
            "unresolved",
            "resolvedToUassetPackages",
            "resolvedToUmapMaps",
            "resolvedToOtherContentOrEnginePaths",
            "note",
        ),
        "references_report.json",
    )
    ref_summary = ref_report["summary"]
    for key in (
        "uniqueExternalReferences",
        "resolvedToUassetPackages",
        "resolvedToUmapMaps",
        "resolvedToOtherContentOrEnginePaths",
        "unresolved",
    ):
        if key not in ref_summary:
            fail(f"references_report.json summary missing {key}")
    unresolved = ref_report["unresolved"]
    if not isinstance(unresolved, list) or not all(
        isinstance(u, str) for u in unresolved
    ):
        fail("references_report.json unresolved: expected string list")
    if len(unresolved) != ref_summary["unresolved"]:
        fail("references_report.json unresolved list disagrees with summary")
    for key, declared in (
        ("resolvedToUassetPackages", ref_summary["resolvedToUassetPackages"]),
        ("resolvedToUmapMaps", ref_summary["resolvedToUmapMaps"]),
        (
            "resolvedToOtherContentOrEnginePaths",
            ref_summary["resolvedToOtherContentOrEnginePaths"],
        ),
    ):
        lst = ref_report[key]
        if not isinstance(lst, list) or len(lst) != declared:
            fail(f"references_report.json {key} list disagrees with summary")

    text_audit = _text_reference_audit(inp)
    undecodable = _undecodable_diagnostics(inp)
    tips_data, tips_counts = world.build_tips(inp)
    cross_summary, cross_lists = census_crosscheck(inp)

    index = inp.index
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
    categories = {}
    for cat in sorted(index["categories"]):
        info = index["categories"][cat]
        categories[cat] = {
            "recordCount": info["recordCount"],
            "files": sorted(info["files"]),
        }

    tips_table_counts = Counter(e["textTable"] for e in tips_data["entries"])
    data = {
        "e08Index": {
            "schemaVersion": index["schemaVersion"],
            "generator": _json_safe(index["generator"], "e08.generator"),
            "source": _json_safe(index["source"], "e08.source"),
            "stats": _json_safe(index["stats"], "e08.stats"),
            "bacchusRootClassCounts": _json_safe(
                index["bacchusRootClassCounts"], "e08.bacchusRootClassCounts"
            ),
            "categories": categories,
            "canonicalization": _json_safe(
                index["canonicalization"], "e08.canonicalization"
            ),
            "inventoryFile": index["inventoryFile"],
            "indexedFileCount": len(index["files"]),
            "extractedIndexSha256": inp.index_sha,
        },
        "census": {
            "sha256": inp.census_sha,
            "bytes": len(inp.census_raw),
            "schema": inp.census["schema"],
            "rowCount": EXPECTED_CENSUS_ROWS,
            "directoryIndexSha256": inp.census["directory_index_sha256"],
        },
        "censusCrossCheck": cross_summary,
        "censusCrossCheckLists": cross_lists,
        "externalReferences": {
            "summary": _json_safe(ref_summary, "references.summary"),
            "note": norm_str(ref_report.get("note"), "references.note"),
            "unresolved": sorted(unresolved),
            "resolvedToUassetPackagesCount": len(ref_report["resolvedToUassetPackages"]),
            "resolvedToUmapMapsCount": len(ref_report["resolvedToUmapMaps"]),
            "resolvedToOtherContentOrEnginePathsCount": len(
                ref_report["resolvedToOtherContentOrEnginePaths"]
            ),
        },
        "undecodableAssets": undecodable,
        "textReferenceAudit": text_audit,
        "tipsAudit": {
            "entries": len(tips_data["entries"]),
            "resolvedTextKeys": tips_counts["resolvedTextKeys"],
            "unresolvedTextKeys": tips_counts["unresolvedTextKeys"],
            "byTextTable": sorted_counter(tips_table_counts),
            "unresolved": tips_data["unresolvedTextKeys"],
        },
    }
    counts = {
        "e08IndexedFiles": len(index["files"]),
        "e08AssetCategories": len(categories),
        "externalReferenceUnique": ref_summary["uniqueExternalReferences"],
        "externalReferenceUnresolved": len(unresolved),
        "undecodableInScopeIssues": len(undecodable["inScopeIssues"]),
        "undecodablePackageLogs": undecodable["packageDecodeLogCount"],
        "textRefsTotal": text_audit["totalTextRefs"],
        "textRefsResolved": text_audit["resolvedTextRefs"],
        "textRefsUnresolved": text_audit["unresolvedTextRefs"],
        "textRefsByFile": text_audit["filesWithTextRefs"],
        "unusedTextTables": len(text_audit["unusedTables"]),
        "tipsEntries": tips_counts["entries"],
        "tipsResolvedTextKeys": tips_counts["resolvedTextKeys"],
        "tipsUnresolvedTextKeys": tips_counts["unresolvedTextKeys"],
        "censusMatchedExtracted": cross_summary["matchedExtracted"],
        "censusRowsNotExtracted": cross_summary["censusRowsNotExtracted"],
        "extractedPrimaryNotInCensus": cross_summary["extractedPrimaryNotInCensus"],
    }
    return data, counts


# ---------------------------------------------------------------------------
# r03-compatible raw bundle (root-format exception, consumed by r03 loader)
# ---------------------------------------------------------------------------


def _validate_player_levels(raw: Any, where: str) -> dict[str, Any]:
    check_keys(
        raw,
        (
            "asset",
            "className",
            "name",
            "exportIndex",
            "rowStruct",
            "rowCount",
            "rows",
        ),
        where,
        (
            "asset",
            "className",
            "name",
            "exportIndex",
            "rowStruct",
            "rowCount",
            "rows",
        ),
    )
    if raw["className"] != "DataTable":
        fail(f"{where}.className: expected DataTable, got {raw['className']!r}")
    _require_str(raw["asset"], where + ".asset")
    _require_str(raw["name"], where + ".name")
    _require_int(raw["exportIndex"], where + ".exportIndex")
    _require_str(raw["rowStruct"], where + ".rowStruct")
    row_count = _require_int(raw["rowCount"], where + ".rowCount")
    if row_count < 0:
        fail(f"{where}.rowCount: must not be negative")
    rows = raw["rows"]
    if not isinstance(rows, dict):
        fail(f"{where}.rows: expected object")
    if len(rows) != row_count:
        fail(f"{where}: rowCount {row_count} != rows length {len(rows)}")
    levels = []
    for key, row in rows.items():
        rp = f"{where}.rows[{key!r}]"
        if (
            not isinstance(key, str)
            or not key.isdigit()
            or (len(key) > 1 and key.startswith("0"))
            or int(key) <= 0
        ):
            fail(f"{rp}: row key must be a positive canonical decimal level number")
        levels.append(int(key))
        check_keys(row, PLAYER_LEVEL_ROW_KEYS, rp, PLAYER_LEVEL_ROW_KEYS)
        for field in PLAYER_LEVEL_ROW_KEYS:
            value = _require_int(row[field], f"{rp}.{field}")
            if value < 0:
                fail(f"{rp}.{field}: must be >= 0")
    if sorted(levels) != list(range(1, len(levels) + 1)):
        fail(f"{where}.rows: player levels are not contiguous from 1")
    return {
        "asset": raw["asset"],
        "className": raw["className"],
        "name": raw["name"],
        "exportIndex": raw["exportIndex"],
        "rowStruct": raw["rowStruct"],
        "rowCount": row_count,
        "rows": raw["rows"],
    }


def build_r03_bundle(inp: Inputs) -> tuple[dict[str, Any], dict[str, Any]]:
    tables: dict[str, Any] = {}
    wrapper_assets = 0
    for name in R03_WRAPPER_TABLES:
        wrapper = inp.wrapper(f"data/{name}.json")
        check_keys(wrapper, ("category", "assetCount", "assets"), f"data/{name}.json")
        if wrapper["category"] != name:
            fail(
                f"data/{name}.json: category {wrapper['category']!r} != {name!r}"
            )
        assets = wrapper["assets"]
        if not isinstance(assets, list):
            fail(f"data/{name}.json: assets must be a list")
        count = _require_int(wrapper["assetCount"], f"data/{name}.json.assetCount")
        if count != len(assets):
            fail(
                f"data/{name}.json: assetCount {count} != assets length {len(assets)}"
            )
        if not assets:
            fail(f"data/{name}.json: assets must not be empty")
        tables[name] = {
            "category": wrapper["category"],
            "assetCount": wrapper["assetCount"],
            "assets": assets,
        }
        wrapper_assets += len(assets)

    player_raw = inp.files["data/tables/DT_PlayerLevelStatus.json"]
    tables["player_levels"] = _validate_player_levels(
        player_raw, "data/tables/DT_PlayerLevelStatus.json"
    )

    text_tables = []
    text_entries = 0
    for name in sorted(R03_TEXT_TABLES):
        rec = inp.text_tables_by_name.get(name)
        if rec is None:
            fail(f"r03_bundle: missing localization table {name}")
        entries = []
        for e in sorted(rec["entries"], key=lambda x: x["key"]):
            norm_texts = {lang: e["texts"][lang] for lang in EXPECTED_LANGUAGES}
            if set(norm_texts) != set(EXPECTED_LANGUAGES):
                fail(f"r03_bundle: {name}:{e['key']} language set mismatch")
            if len(norm_texts) != len(rec["languages"]):
                fail(f"r03_bundle: {name}:{e['key']} language count mismatch")
            entries.append({"key": e["key"], "texts": norm_texts})
        keys = [e["key"] for e in entries]
        if len(keys) != len(set(keys)):
            fail(f"r03_bundle: {name}: duplicate keys")
        text_tables.append(
            {
                "asset": rec["asset"],
                "className": rec["className"],
                "name": name,
                "exportIndex": rec["exportIndex"],
                "languages": list(EXPECTED_LANGUAGES),
                "entryCount": len(entries),
                "entries": entries,
            }
        )
        text_entries += len(entries)
    tables["text_tables"] = text_tables

    data = {"schemaVersion": 1, "tables": tables}
    counts = {
        "schemaVersion": 1,
        "wrapperTables": len(R03_WRAPPER_TABLES),
        "wrapperAssets": wrapper_assets,
        "playerLevelRows": tables["player_levels"]["rowCount"],
        "textTables": len(text_tables),
        "textEntries": text_entries,
        "languages": len(EXPECTED_LANGUAGES),
        "tables": len(tables),
    }
    return data, counts
