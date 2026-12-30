"""Text, localization-key, and event-script metadata datasets."""

from __future__ import annotations

from collections import Counter
from typing import Any

from .common import (
    Inputs,
    EXPECTED_LANGUAGES,
    check_keys,
    fail,
    sorted_counter,
    summarize_script,
)


def build_localization_keys(inp: Inputs) -> tuple[dict[str, Any], dict[str, Any]]:
    tables = sorted(inp.text_tables, key=lambda t: t["name"])
    table_index = []
    keys = []
    seen_keys: set[str] = set()
    for t in tables:
        table_index.append(
            {
                "name": t["name"],
                "asset": t["asset"],
                "keyCount": len(t["entries"]),
            }
        )
        for e in t["entries"]:
            key = e["key"]
            if key in seen_keys:
                fail(f"localization_keys: duplicate key across tables: {key!r}")
            seen_keys.add(key)
            keys.append({"key": key, "table": t["name"]})
    keys.sort(key=lambda r: r["key"])
    data = {
        "languageOrder": list(EXPECTED_LANGUAGES),
        "tables": table_index,
        "keys": keys,
    }
    counts = {
        "tables": len(table_index),
        "keys": len(keys),
        "languages": len(EXPECTED_LANGUAGES),
    }
    return data, counts


def build_text(inp: Inputs) -> tuple[dict[str, Any], dict[str, Any]]:
    tables = []
    total_chars = 0
    total_strings = 0
    for t in sorted(inp.text_tables, key=lambda x: x["name"]):
        entries = [
            {"key": e["key"], "texts": {lang: e["texts"][lang] for lang in EXPECTED_LANGUAGES}}
            for e in sorted(t["entries"], key=lambda x: x["key"])
        ]
        for e in entries:
            if set(e["texts"]) != set(EXPECTED_LANGUAGES):
                fail(f"text: table {t['name']} key {e['key']} language set mismatch")
            total_chars += sum(len(s) for s in e["texts"].values())
            total_strings += len(e["texts"])
        tables.append(
            {
                "name": t["name"],
                "asset": t["asset"],
                "className": t["className"],
                "exportIndex": t["exportIndex"],
                "languages": list(EXPECTED_LANGUAGES),
                "entryCount": len(entries),
                "entries": entries,
            }
        )
    data = {"languages": list(EXPECTED_LANGUAGES), "tables": tables}
    counts = {
        "tables": len(tables),
        "keys": sum(t["entryCount"] for t in tables),
        "languages": len(EXPECTED_LANGUAGES),
        "localizedStrings": total_strings,
        "totalCharacters": total_chars,
    }
    return data, counts


def build_script_metadata(inp: Inputs) -> tuple[dict[str, Any], dict[str, Any]]:
    scripts = []
    command_classes: Counter[str] = Counter()
    object_classes: Counter[str] = Counter()
    category_counter: Counter[str] = Counter()
    total_text_refs = 0
    total_asset_refs = 0
    unique_asset_refs: set[str] = set()
    for rel in sorted(inp.files):
        if not rel.startswith("event_scripts/") or not rel.endswith(".json"):
            continue
        category = rel.rsplit("/", 1)[-1][:-5]
        doc = inp.files[rel]
        check_keys(doc, ("category", "assetCount", "assets"), rel)
        if doc["category"] != category:
            fail(f"{rel}: unexpected category {doc['category']!r} (expected {category!r})")
        assets = doc["assets"]
        if len(assets) != doc["assetCount"]:
            fail(f"{rel}: assetCount {doc['assetCount']} != {len(assets)}")
        for a in assets:
            where = f"{rel}[{a.get('name', '?')}]"
            summary = summarize_script(a, category, where)
            text_refs = [
                {"pointer": pointer, "table": table, "key": key}
                for pointer, table, key in summary["textRefs"]
            ]
            asset_refs = summary["assetRefs"]
            unique_refs = sorted(set(asset_refs))
            records = {
                "asset": summary["asset"],
                "name": summary["name"],
                "className": summary["className"],
                "exportIndex": summary["exportIndex"],
                "category": summary["category"],
                "commandCount": summary["commandCount"],
                "objectCount": summary["objectCount"],
                "commandClassHistogram": summary["commandClassHistogram"],
                "objectClassHistogram": summary["objectClassHistogram"],
                "textRefs": text_refs,
                "assetRefCount": len(asset_refs),
                "assetReferences": unique_refs,
                "fingerprint": summary["fingerprint"],
                "textNamespaceGuid": summary["textNamespaceGuid"],
                "warningCount": summary["warningCount"],
                "warnings": summary["warnings"],
            }
            scripts.append(records)
            category_counter[category] += 1
            command_classes.update(summary["commandClassHistogram"])
            object_classes.update(summary["objectClassHistogram"])
            total_text_refs += len(text_refs)
            total_asset_refs += len(asset_refs)
            unique_asset_refs.update(unique_refs)

    scripts.sort(key=lambda r: (r["asset"], r["name"]))
    if len({r["asset"] for r in scripts}) != len(scripts):
        fail("script_metadata: duplicate script asset path")
    script_assets = [r for r in scripts if r["className"] == "CBS_ScriptAsset"]
    data_assets = [r for r in scripts if r["className"] == "BCS_EventScriptDataAsset"]
    data = {
        "scripts": scripts,
        "summaries": {
            "categoryHistogram": sorted_counter(category_counter),
            "commandClassHistogram": sorted_counter(command_classes),
            "objectClassHistogram": sorted_counter(object_classes),
            "distinctObjectClassCount": len(object_classes),
        },
    }
    counts = {
        "scripts": len(scripts),
        "scriptAssets": len(script_assets),
        "eventScriptDataAssets": len(data_assets),
        "commandRefs": sum(r["commandCount"] for r in scripts),
        "objects": sum(r["objectCount"] for r in scripts),
        "distinctObjectClasses": len(object_classes),
        "textRefs": total_text_refs,
        "assetRefCount": total_asset_refs,
        "uniqueAssetReferences": len(unique_asset_refs),
        "assetsWithWarnings": sum(1 for r in scripts if r["warningCount"]),
        "warnings": sum(r["warningCount"] for r in scripts),
        "fingerprints": sum(1 for r in scripts if r["fingerprint"] is not None),
    }
    return data, counts
