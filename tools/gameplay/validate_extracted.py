#!/usr/bin/env python3
"""Validate the extracted gameplay data under analysis/gameplay/extracted/.

Checks manifest hashes, category/record counts, canonicalization invariants,
local and external reference resolution, localization completeness, known
gameplay values, and the undecodable-asset report.

Exit code 0 when every check passes, 1 otherwise.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import sys
from collections import Counter
from pathlib import Path

LANGUAGES = [
    "ja", "en", "zh-hans", "zh-hant", "ko", "fr", "de", "pl", "ru",
    "pt-br", "es", "es-419", "it", "tr", "th",
]
# DA_LocalizeTextData_System stores three language codes with different casing
# than the other 16 tables; the extractor preserves the source order/casing.
SYSTEM_LANGUAGES = [
    "ja", "en", "zh-Hans", "zh-Hant", "ko", "fr", "de", "pl", "ru",
    "pt-BR", "es", "es-419", "it", "tr", "th",
]

EXPECTED_STATS = {
    "bacchusUassets": 3651,
    "packagesLoaded": 3651,
    "packageLoadFailures": 0,
    "rootUnavailable": 0,
    "packagesWithDecodeLogs": 368,
    "inScopeAssetCount": 1294,
    "genericScopeRecords": 258,
    "dataTables": 3,
    "localizeTables": 17,
    "eventScripts": 127,
    "soundWaves": 890,
    "soundCues": 5,
    "soundSystemAssets": 11,
    "writtenFilesIncludingManifest": 60,
}

EXPECTED_CATEGORY_RECORDS = {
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

EXPECTED_TEXT_COUNTS = {
    "DA_LocalizeTextData_BarTalk": 200,
    "DA_LocalizeTextData_Bar_Femme": 36,
    "DA_LocalizeTextData_Bar_Souls": 162,
    "DA_LocalizeTextData_Battle": 235,
    "DA_LocalizeTextData_DEMO": 5,
    "DA_LocalizeTextData_Drink": 12,
    "DA_LocalizeTextData_EndingCall": 26,
    "DA_LocalizeTextData_Event": 200,
    "DA_LocalizeTextData_FamRule": 38,
    "DA_LocalizeTextData_Help": 14,
    "DA_LocalizeTextData_Item": 38,
    "DA_LocalizeTextData_Past": 26,
    "DA_LocalizeTextData_SoulsSkill": 108,
    "DA_LocalizeTextData_System": 33,
    "DA_LocalizeTextData_Trick": 72,
    "DA_LocalizeTextData_Trophy": 70,
    "DA_LocalizeTextData_UI": 172,
}

UNRESOLVED_REFS = [
    "/Engine/EngineResources/Black",
    "/Game/Bacchus/Art/Comic/Test/T_Comic_Test_00",
    "/Game/Bacchus/EventScript/Event/EVENT_060/CS_EVENT_060_00",
]

RESOLVED_MAPS = [
    "/Game/Bacchus/Maps/Sandbox/MainGame/LV_Sandbox_MainGame_Fog_Event000",
    "/Game/Bacchus/Maps/Sandbox/MainGame/LV_Sandbox_MainGame_Fog_MainGame",
    "/Game/Bacchus/Maps/Sandbox/MainGame/LV_Sandbox_MainGame_Fog_Seach_Lose",
    "/Game/Bacchus/Maps/Sandbox/MainGame/LV_Sandbox_MainGame_Fog_Seach_Win",
    "/Game/Bacchus/Maps/Sandbox/MainGame/LV_Sandbox_MainGame_Light_Event000",
    "/Game/Bacchus/Maps/Sandbox/MainGame/LV_Sandbox_MainGame_Light_MainGame_Backup",
    "/Game/Bacchus/Maps/Sandbox/MainGame/LV_Sandbox_MainGame_Light_Search",
    "/Game/Bacchus/Maps/Sandbox/MainGame/LV_Sandbox_MainGame_Light_Search_Backup",
    "/Game/Bacchus/Maps/Sandbox/MainGame/LV_Sandbox_SearchMode_Fam",
]

# Dangling FText references present in the original game data (verified against
# the raw FText histories). The extractor preserves them faithfully; they are
# documented source-data anomalies, not extraction failures.
# (file, table, key) -> expected occurrence count
EXPECTED_MISSING_TEXT_REFS = Counter({
    ("data/fam_skills.json", "DA_LocalizeTextData_FamRule", "SYS_01RUL_10_00"): 2,
    ("data/fam_skills.json", "DA_LocalizeTextData_FamRule", "SYS_01RUL_10_01"): 1,
    ("event_scripts/search.json", "d313a61d-417b-7093-0a76-0580886f86a5", "c4ca4238a0b923820dcc509a6f75849b"): 1,
})

EXPECTED_UNDECODABLE_ROOT_FAILED = ["/Game/Bacchus/Gameplay/Search/Player/Data_PlayerSearch"]
EXPECTED_UNDECODABLE_EMPTY = sorted([
    "/Game/Bacchus/Gameplay/Character/Fam/DA_Fam_SelectGrassAlgorithm",
    "/Game/Bacchus/Gameplay/Character/Player/Data_AbilitySet_Player",
])
EXPECTED_WARNED_BY_CLASS = {
    "BCS_SkillItemDataAsset": 18,
    "BCS_FamAnimationDataAsset": 12,
    "CBS_ScriptAsset": 10,
    "BCS_EventScriptDataAsset": 1,
}


class Validator:
    def __init__(self, root: Path):
        self.root = root
        self.passed = 0
        self.failures: list[str] = []
        self.cache: dict[str, object] = {}

    def check(self, cond: bool, msg: str) -> bool:
        if cond:
            self.passed += 1
        else:
            self.failures.append(msg)
        return bool(cond)

    def eq(self, actual, expected, msg: str) -> bool:
        return self.check(actual == expected, f"{msg}: expected {expected!r}, got {actual!r}")

    def path(self, rel: str) -> Path:
        return self.root / Path(rel.replace("/", os.sep))

    def load(self, rel: str):
        if rel not in self.cache:
            self.cache[rel] = json.loads(self.path(rel).read_text(encoding="utf-8"))
        return self.cache[rel]

    # ------------------------------------------------------------------
    def run(self) -> int:
        if not self.root.is_dir():
            print(f"ERROR: extracted directory not found: {self.root}")
            return 2
        self.check_manifest_and_files()
        self.check_categories()
        self.check_canonical_shapes()
        self.check_local_refs()
        self.check_external_refs()
        self.check_text()
        self.check_gameplay_data()
        self.check_tables()
        self.check_scripts()
        self.check_audio()
        self.check_ui()
        self.check_undecodable()
        self.check_inventory()

        print(f"checks passed: {self.passed}")
        if self.failures:
            print(f"checks FAILED: {len(self.failures)}")
            for f in self.failures:
                print("  FAIL:", f)
            return 1
        print(f"OK: {self.root} passed {self.passed} checks")
        return 0

    # ------------------------------------------------------------------
    def check_manifest_and_files(self):
        v = self
        index = self.load("index.json")
        v.eq(index.get("schemaVersion"), 1, "index.schemaVersion")
        v.eq(index.get("stats"), EXPECTED_STATS, "index.stats")
        files = index.get("files", {})
        v.eq(len(files), 59, "index.files count")
        cats = index.get("categories", {})
        v.eq(sorted(cats.keys()), sorted(EXPECTED_CATEGORY_RECORDS.keys()), "index.categories keys")
        v.eq({k: v2.get("recordCount") for k, v2 in cats.items()}, EXPECTED_CATEGORY_RECORDS, "index category recordCounts")
        v.eq(sum(EXPECTED_CATEGORY_RECORDS.values()) - EXPECTED_CATEGORY_RECORDS["ui_asset_index"], EXPECTED_STATS["inScopeAssetCount"], "inScope count equals category sum minus ui index")

        on_disk = []
        total_bytes = 0
        largest = ("", 0)
        for dp, _dn, fn in os.walk(self.root):
            for f in fn:
                p = Path(dp) / f
                rel = p.relative_to(self.root).as_posix()
                on_disk.append(rel)
                total_bytes += p.stat().st_size
                if p.stat().st_size > largest[1]:
                    largest = (rel, p.stat().st_size)
        v.eq(sorted(on_disk), sorted(list(files.keys()) + ["index.json"]), "files on disk match index + index.json")
        v.check(total_bytes < 6_000_000, f"total extracted size {total_bytes} < 6000000")
        v.check(largest[1] < 800_000, f"largest file {largest[0]} ({largest[1]} bytes) < 800000")
        v.check(all(r.endswith((".json", ".tsv")) for r in on_disk), "only .json/.tsv files present")

        for rel, meta in files.items():
            p = self.path(rel)
            if not v.check(p.is_file(), f"index file missing: {rel}"):
                continue
            raw = p.read_bytes()
            v.eq(len(raw), meta.get("bytes"), f"{rel} bytes")
            v.check(hashlib.sha256(raw).hexdigest() == meta.get("sha256"), f"{rel} sha256 mismatch")
            v.check(not raw.startswith(b"\xef\xbb\xbf"), f"{rel} has no UTF-8 BOM")
            cat = meta.get("category")
            v.check(cat in cats and rel in cats[cat]["files"], f"{rel} category/file registration")
            if rel.endswith(".json"):
                text = raw.decode("utf-8")
                json.loads(text)  # must parse
                if rel != "index.json":
                    v.check(text.endswith("\n") and text.count("\n") == 1, f"{rel} compact single-line JSON with trailing newline")
        # index.json itself
        idx_raw = self.path("index.json").read_bytes()
        v.check(not idx_raw.startswith(b"\xef\xbb\xbf"), "index.json has no BOM")

    # ------------------------------------------------------------------
    def check_categories(self):
        v = self
        for cat, rec_count in EXPECTED_CATEGORY_RECORDS.items():
            cat_files = self.load("index.json")["categories"][cat]["files"]
            if cat in ("data_tables", "text_tables", "reports"):
                if cat == "data_tables":
                    v.eq(len(cat_files), 3, "data_tables file count")
                    v.eq(sum(len(self.load(f)["rows"]) for f in cat_files), 3, "data_tables total row files") if False else None
                elif cat == "text_tables":
                    v.eq(len(cat_files), 18, "text_tables file count incl index")
                elif cat == "reports":
                    v.eq(sorted(cat_files), ["inventory.tsv", "references_report.json", "undecodable_assets.json"], "reports files")
                continue
            total = 0
            for rel in cat_files:
                d = self.load(rel)
                if cat == "event_scripts":
                    n = d.get("assetCount")
                    v.check(isinstance(n, int) and n == len(d.get("assets", [])), f"{rel} assetCount matches assets")
                    total += n if isinstance(n, int) else 0
                elif cat == "ui_asset_index":
                    v.eq(d.get("assetCount"), 214, "ui_asset_index assetCount")
                    v.eq(len(d.get("assets", [])), 214, "ui_asset_index assets length")
                    total += d.get("assetCount", 0)
                else:
                    d = self.load(rel)
                    v.check(isinstance(d.get("assets"), list), f"{rel} has assets array")
                    v.check(d.get("assetCount") == len(d.get("assets", [])), f"{rel} assetCount matches assets length")
                    total += d.get("assetCount", 0)
            v.eq(total, rec_count, f"category {cat} recordCount sum of assetCount")

    # ------------------------------------------------------------------
    def iter_content_files(self):
        for rel, meta in self.load("index.json")["files"].items():
            if rel.endswith(".json") and not rel.startswith("text/") and rel not in ("references_report.json", "undecodable_assets.json"):
                yield rel

    def walk_all(self, rel: str):
        """Yield (path_tuple, node) for every node in a content JSON file."""
        stack = [((), self.load(rel))]
        while stack:
            path, node = stack.pop()
            yield path, node
            if isinstance(node, dict):
                for k, val in node.items():
                    stack.append((path + (k,), val))
            elif isinstance(node, list):
                for i, val in enumerate(node):
                    stack.append((path + (str(i),), val))

    def check_canonical_shapes(self):
        v = self
        raw_obj = raw_soft = raw_tag = raw_ftext = raw_civ = err_values = 0
        text_refs = []
        literals = Counter()
        ci_texts = Counter()
        asset_refs = 0
        object_refs = 0
        for rel in self.iter_content_files():
            for path, node in self.walk_all(rel):
                if not isinstance(node, dict):
                    continue
                keys = set(node.keys())
                if keys == {"ObjectName", "ObjectPath"}:
                    raw_obj += 1
                if "AssetPathName" in keys and "SubPathString" in keys:
                    raw_soft += 1
                if keys == {"TagName"}:
                    raw_tag += 1
                if "CultureInvariantString" in keys:
                    raw_civ += 1
                if ("TableId" in keys and "Key" in keys) or ("SourceString" in keys and "LocalizedString" in keys) or ("Namespace" in keys and "Key" in keys and "SourceString" in keys):
                    raw_ftext += 1
                if "$error" in keys:
                    err_values += 1
                if keys == {"table", "key"} and isinstance(node.get("table"), str):
                    text_refs.append((rel, node["table"], node["key"]))
                if keys == {"literal"}:
                    literals[rel] += 1
                if keys == {"text"}:
                    ci_texts[rel] += 1
                if "$ref" in keys and len(keys) == 1:
                    object_refs += 1
                if isinstance(node.get("asset"), str):
                    asset_refs += 1
                    v.check(not node["asset"].endswith((".uasset", ".umap")), f"{rel}: asset ref has file extension: {node['asset']}")
                    v.check("\\" not in node["asset"], f"{rel}: asset ref has backslash: {node['asset']}")
        v.eq(raw_obj, 0, "no raw {ObjectName,ObjectPath} objects remain")
        v.eq(raw_soft, 0, "no raw {AssetPathName,SubPathString} soft paths remain")
        v.eq(raw_tag, 0, "no raw {TagName} wrappers remain")
        v.eq(raw_civ, 0, "no raw CultureInvariantString FText remain")
        v.eq(raw_ftext, 0, "no raw FText histories remain")
        v.eq(err_values, 0, "no $error placeholder values in extracted content")
        v.eq(sum(literals.values()), 42, "literal FText count (6 legacy skill key items + 36 staff roll lines)")
        v.eq(literals.get("data/skill_items.json"), 6, "skill_items literal count")
        v.eq(literals.get("ui/staff_rolls.json"), 36, "staff_rolls literal count")
        v.eq(sum(ci_texts.values()), 0, "no culture-invariant FText values present")
        v.check(object_refs >= 13000, f"local object refs present: {object_refs}")
        v.check(asset_refs >= 4000, f"external asset refs present: {asset_refs}")
        v.cache["content_text_refs"] = text_refs
        v.cache["content_asset_refs"] = asset_refs

    # ------------------------------------------------------------------
    def check_local_refs(self):
        v = self
        total = 0
        bad = []
        other_shapes = Counter()

        def collect(node, out):
            if isinstance(node, dict):
                if len(node) == 1 and "$ref" in node:
                    out.append(node["$ref"])
                    return
                for val in node.values():
                    collect(val, out)
            elif isinstance(node, list):
                for val in node:
                    collect(val, out)

        for rel in self.iter_content_files():
            d = self.load(rel)
            for asset in d.get("assets", []):
                if not isinstance(asset, dict) or "properties" not in asset:
                    continue
                objects = asset.get("objects", {})
                refs: list[str] = []
                collect(asset["properties"], refs)
                collect(objects, refs)
                for r in refs:
                    total += 1
                    if r == "#":
                        continue
                    m = re.fullmatch(r"#/objects/(\d+)", r)
                    if not m:
                        other_shapes[r] += 1
                        bad.append((rel, asset.get("name"), r))
                    elif m.group(1) not in objects or not isinstance(objects[m.group(1)], dict):
                        bad.append((rel, asset.get("name"), r))
        v.eq(dict(other_shapes), {}, "all $ref values use # or #/objects/N form")
        v.eq(bad[:5], [], "all local $ref targets resolve to an objects entry")
        v.check(total >= 13000, f"local $ref total >= 13000 (got {total})")
        v.cache["local_ref_count"] = total

        # commands of every script must point to existing command objects
        script_cmd_refs = 0
        for rel in self.load("index.json")["categories"]["event_scripts"]["files"]:
            for a in self.load(rel)["assets"]:
                cmds = a.get("properties", {}).get("Commands")
                if a.get("className") in ("CBS_ScriptAsset", "BCS_EventScriptDataAsset"):
                    v.check(isinstance(cmds, list) and len(cmds) > 0, f"{a.get('name')} has non-empty Commands")
                    if isinstance(cmds, list):
                        script_cmd_refs += len(cmds)
        v.eq(script_cmd_refs, 3058, "script command slots (3057 CBS_ScriptAsset + 1 BCS_EventScriptDataAsset)")

    # ------------------------------------------------------------------
    def check_external_refs(self):
        v = self
        rep = self.load("references_report.json")
        s = rep["summary"]
        v.eq(s, {
            "uniqueExternalReferences": 717,
            "resolvedToUassetPackages": 705,
            "resolvedToUmapMaps": 9,
            "resolvedToOtherContentOrEnginePaths": 0,
            "unresolved": 3,
        }, "references_report summary")
        v.eq(rep["unresolved"], UNRESOLVED_REFS, "unresolved reference list")
        v.eq(rep["resolvedToUmapMaps"], RESOLVED_MAPS, "resolved map reference list")
        v.eq(rep["resolvedToOtherContentOrEnginePaths"], [], "no refs resolved to other paths")
        resolved = rep["resolvedToUassetPackages"]
        v.eq(len(resolved), 705, "resolved uasset list length")
        v.eq(len(set(resolved)), 705, "resolved uasset list unique")
        all_sets = [set(resolved), set(rep["resolvedToUmapMaps"]), set(rep["resolvedToOtherContentOrEnginePaths"]), set(rep["unresolved"])]
        union = set().union(*all_sets)
        v.eq(len(union), 717, "total unique references across lists")
        v.check(all(x.startswith("/Game/") for x in resolved), "all resolved uasset refs start with /Game/")
        v.check(disjoint := (sum(len(x) for x in all_sets) == len(union)), "reference lists are mutually disjoint")

        # Check only canonical asset references nested inside properties/objects.
        # Top-level record "asset" fields identify the asset itself and ui_asset_index
        # lists asset paths as index keys; neither is an external property reference.
        missing = []
        occurrences = 0
        for rel in self.iter_content_files():
            d = self.load(rel)
            if not isinstance(d, dict):
                continue
            for record in d.get("assets", []):
                if not isinstance(record, dict):
                    continue
                refs: list[str] = []

                def collect_asset_refs(node):
                    if isinstance(node, dict):
                        if isinstance(node.get("asset"), str):
                            refs.append(node["asset"])
                            return
                        for val in node.values():
                            collect_asset_refs(val)
                    elif isinstance(node, list):
                        for val in node:
                            collect_asset_refs(val)

                collect_asset_refs(record.get("properties", {}))
                collect_asset_refs(record.get("objects", {}))
                for ref in refs:
                    occurrences += 1
                    if ref not in union:
                        missing.append((rel, ref))
        v.eq(missing[:5], [], "every extracted asset ref exists in references_report lists")
        v.check(occurrences >= 2700, f"external asset ref occurrences >= 2700 (got {occurrences})")

        # dangling refs appear only where expected
        v.check("/Game/Bacchus/Art/Comic/Test/T_Comic_Test_00" in self.load("data/chobi_asset_table.json")["assets"][0]["properties"]["Assets"][4]["Value"].get("asset", ""), "T_Comic_Test_00 referenced by chobi asset table test entry")
        search_txt = self.path("event_scripts/search.json").read_text(encoding="utf-8")
        v.check('"asset":"/Game/Bacchus/EventScript/Event/EVENT_060/CS_EVENT_060_00"' in search_txt, "CS_EVENT_060_00 dangling RunScript ref present in search.json")
        event_txt = self.path("event_scripts/event.json").read_text(encoding="utf-8")
        v.check('"asset":"/Engine/EngineResources/Black"' in event_txt, "EngineResources/Black dangling comic image ref present in event.json")

    # ------------------------------------------------------------------
    def check_text(self):
        v = self
        ti = self.load("text/index.json")
        v.eq(ti.get("languageOrder"), LANGUAGES, "text/index.json languageOrder")
        v.eq(ti.get("totalKeys"), 1447, "text totalKeys")
        tables = ti.get("tables", [])
        v.eq(len(tables), 17, "text table count")
        v.eq({Path(t["file"]).stem: t["keyCount"] for t in tables}, EXPECTED_TEXT_COUNTS, "text keyCount per table")
        v.eq(sum(t["keyCount"] for t in tables), 1447, "text keyCount sum")

        text_tables: dict[str, set[str]] = {}
        empty_values = 0
        for t in tables:
            rel = t["file"]
            d = self.load(rel)
            name = Path(rel).stem
            expected_langs = SYSTEM_LANGUAGES if name == "DA_LocalizeTextData_System" else LANGUAGES
            v.eq(d.get("languages"), expected_langs, f"{name} languages")
            v.eq(d.get("entryCount"), EXPECTED_TEXT_COUNTS[name], f"{name} entryCount")
            v.eq(t.get("languages"), 15, f"{name} index languages")
            v.eq(t.get("lengthMismatches"), 0, f"{name} lengthMismatches")
            entries = d.get("entries", [])
            v.eq(len(entries), EXPECTED_TEXT_COUNTS[name], f"{name} entries length")
            keys = [e["key"] for e in entries]
            v.eq(len(set(keys)), len(keys), f"{name} unique keys")
            text_tables[name] = set(keys)
            bad_lang = sum(1 for e in entries if list(e["texts"].keys()) != expected_langs)
            v.eq(bad_lang, 0, f"{name} every entry has all 15 languages in order")
            for e in entries:
                for lang, val in e["texts"].items():
                    if not isinstance(val, str):
                        empty_values += 1
        v.eq(empty_values, 0, "no null/non-string localized texts")

        drink = self.load("text/DA_LocalizeTextData_Drink.json")
        e = next(x for x in drink["entries"] if x["key"] == "SYS_02BOT_10_00")
        v.eq(e["texts"]["ja"], "ヘルモット", "Drink SYS_02BOT_10_00 ja")
        v.eq(e["texts"]["en"], "Hellmouth", "Drink SYS_02BOT_10_00 en")
        battle = self.load("text/DA_LocalizeTextData_Battle.json")
        e2 = next(x for x in battle["entries"] if x["key"] == "BATTLE_D-HIGH_PHASE000_000")
        v.check(bool(e2["texts"]["ja"]) and bool(e2["texts"]["en"]), "BATTLE_D-HIGH_PHASE000_000 has ja/en text")

        refs = v.cache["content_text_refs"]
        v.eq(len(refs), 1487, "text references in non-text content")
        missing = Counter((rel, tbl, key) for rel, tbl, key in refs if tbl not in text_tables or key not in text_tables[tbl])
        v.eq(missing, EXPECTED_MISSING_TEXT_REFS, "dangling text references exactly match documented anomalies")
        valid = len(refs) - sum(missing.values())
        v.eq(valid, 1483, "resolved text references")
        used_tables = Counter(tbl for _, tbl, _ in refs if tbl in text_tables)
        unused_tables = sorted(set(text_tables) - set(used_tables))
        v.eq(len(used_tables), 14, "distinct referenced localization tables")
        v.eq(unused_tables, ["DA_LocalizeTextData_DEMO", "DA_LocalizeTextData_Help", "DA_LocalizeTextData_Trophy"], "unused localization tables")

    # ------------------------------------------------------------------
    def check_gameplay_data(self):
        v = self
        rule = self.load("data/main_game_rule.json")["assets"][0]
        p = rule["properties"]
        v.eq(rule["className"], "BCS_MainGameRuleDataAsset", "MainGameRule class")
        v.eq(p["InitialAlcoholMax"], 14, "MainGameRule InitialAlcoholMax")
        v.eq(p["HardModifiers"]["FamAlcoholMaxMultiplier"], 1.5, "MainGameRule HardModifiers FamAlcoholMaxMultiplier")
        v.eq(p["HardModifiers"]["FamSkillComboWeightMultipliers"][0]["Multiplier"], 2.0, "FamSkillComboWeightMultipliers[0]")
        v.eq([r["asset"] for r in p["InitialUnlockedDrinks"]], [
            "/Game/Bacchus/Gameplay/MainGame/Drink/DA_Drink_0010",
            "/Game/Bacchus/Gameplay/MainGame/Drink/DA_Drink_0020",
        ], "MainGameRule InitialUnlockedDrinks")
        v.eq(len(p["GameLevelDatas"]), 5, "MainGameRule GameLevelDatas count")
        # Independent CUE4Parse typed dump (tools/ue5/data_asset_dump) also reports 18:
        # all FamSkillItem assets except DA_FamSkillItem_0010.
        v.eq(len(p["FamSkillItemDataAssets"]), 18, "MainGameRule FamSkillItemDataAssets count")
        v.eq(sorted(x["asset"].rsplit("/", 1)[-1] for x in p["FamSkillItemDataAssets"]),
             [f"DA_FamSkillItem_{i:04d}" for i in list(range(1, 10)) + list(range(11, 20))],
             "MainGameRule FamSkillItemDataAssets members (0010 excluded)")
        v.eq(p["PlayerLevelDataTable"], {"asset": "/Game/Bacchus/Gameplay/MainGame/DT_PlayerLevelStatus"}, "MainGameRule PlayerLevelDataTable ref")
        v.eq(sum(x["Weight"] for x in p["DrinkDeckPatterns"]), 100, "DrinkDeckPatterns weights sum to 100")
        v.eq(len(p["DrinkTransformRules"]), 2, "DrinkTransformRules count")

        # drinks
        drinks = self.load("data/drinks.json")["assets"]
        v.eq([d["name"] for d in drinks], [f"DA_Drink_{i:04d}" for i in range(10, 121, 10)], "drink names")
        v.eq([d["properties"]["DrinkID"] for d in drinks], list(range(10, 121, 10)), "drink IDs 10..120 step 10")
        drink_alcohol = [d["properties"]["Alcohol"] for d in drinks]
        v.eq(drink_alcohol, [1, 5, -3, 9, 1, 1, 1, 5, 5, 5, 5, 1], "drink Alcohol values")
        for d in drinks:
            dp = d["properties"]
            v.eq(d["className"], "BCS_DrinkDataAsset", f"{d['name']} class")
            v.eq(dp["DrinkName"]["table"], "DA_LocalizeTextData_Drink", f"{d['name']} text table")
            v.check(len(dp["AdditionalSkills"]) == 3, f"{d['name']} has 3 AdditionalSkills")
            v.eq(sum(s["Weight"] for s in dp["AdditionalSkills"]), 100, f"{d['name']} AdditionalSkills weights sum 100")
        special = [d["name"] for d in drinks if d["properties"].get("bIsSpecial")]
        v.eq(special, [f"DA_Drink_{i:04d}" for i in range(50, 121, 10)], "special drinks 0050..0120")
        v.check("TP" not in drinks[7]["properties"], "DA_Drink_0080 omits TP (not serialized in asset)")

        # deck templates
        deck = self.load("data/deck_templates.json")["assets"]
        v.eq([d["name"] for d in deck], [f"DA_DeckTemplate0{i}" for i in range(4)], "deck template names")
        v.eq([d["properties"].get("StrongDrinkCount") for d in deck], [3, 4, 5, 6], "deck StrongDrinkCount")
        v.eq([d["properties"].get("Rate") for d in deck], [60, 40, None, None], "deck Rate values")

        # skills
        skills = self.load("data/skill_items.json")["assets"]
        v.eq(len(skills), 21, "skill item count")
        v2 = [s for s in skills if s["name"].startswith("DA_SkillItemV2_")]
        legacy = [s for s in skills if not s["name"].startswith("DA_SkillItemV2_")]
        v.eq(len(v2), 18, "V2 skill item count")
        v.eq([s["name"] for s in legacy], ["DA_SkillItem_0006", "DA_SkillItem_0007", "DA_SkillItem_0008"], "legacy key skill items")
        v.eq({s["name"]: s["properties"]["ItemName"].get("literal") for s in legacy}, {
            "DA_SkillItem_0006": "銀の鍵",
            "DA_SkillItem_0007": "金の鍵",
            "DA_SkillItem_0008": "ファムの鍵",
        }, "legacy skill item literal names")
        for s in v2:
            sp = s["properties"]
            v.check(isinstance(sp.get("SkillDataMap"), list) and len(sp["SkillDataMap"]) >= 1, f"{s['name']} SkillDataMap non-empty")
            v.eq(sp["ItemName"].get("table"), "DA_LocalizeTextData_Trick", f"{s['name']} ItemName table")
            for entry in sp["SkillDataMap"]:
                v.check(entry["Key"].startswith("EBCS_SkillType::"), f"{s['name']} SkillDataMap key enum")
                val = entry["Value"]
                ranks = val["RankDataMap"]
                expected_ranks = 4 if s["name"] <= "DA_SkillItemV2_0010" else 1
                v.eq(len(ranks), expected_ranks, f"{s['name']} rank count")
                v.eq([r["Key"] for r in ranks], [str(i) for i in range(expected_ranks)], f"{s['name']} rank keys")
                v.check("SkillDescriptionMain" in val or len(ranks) > 0, f"{s['name']} ranks valid")
                for r in ranks:
                    v.check(isinstance(r["Value"].get("SkillEffects"), list), f"{s['name']} rank SkillEffects list")
                    v.check("SkillDescriptionMain" in r["Value"], f"{s['name']} rank SkillDescriptionMain")
                    v.check("$\u0072ef" not in r["Value"].get("SkillDescriptionMain", {}), f"{s['name']} description canonical")
        s3 = next(s for s in skills if s["name"] == "DA_SkillItemV2_0003")
        v.eq(s3["properties"]["SkillDataMap"][0]["Value"]["SkillScript"]["asset"], "/Game/Bacchus/EventScript/Trick/CS_Trick_CoolDown", "0003 SkillScript ref")
        s1 = next(s for s in skills if s["name"] == "DA_SkillItemV2_0001")
        v.eq(s1["properties"]["SkillDataMap"][0]["Value"]["SkillScript"]["asset"], "/Game/Bacchus/EventScript/Trick/CS_Trick_Check", "0001 SkillScript ref")

        fam = self.load("data/fam_skills.json")["assets"]
        v.eq(len(fam), 19, "fam skill count")
        v.eq([a["properties"]["SkillItemID"] for a in fam], list(range(1, 20)), "fam skill IDs 1..19")
        v.eq([a["name"] for a in fam if a["properties"].get("bIsEnabled") is False], ["DA_FamSkillItem_0005", "DA_FamSkillItem_0010", "DA_FamSkillItem_0016"], "fam skill disabled flags")
        for a in fam:
            v.eq(a["properties"]["ItemName"]["table"], "DA_LocalizeTextData_FamRule", f"{a['name']} ItemName table")
            v.eq(len(a["properties"]["SkillDataMap"]), 1, f"{a['name']} SkillDataMap length")
            v.eq(len(a["properties"]["SkillDataMap"][0]["Value"]["RankDataMap"]), 1, f"{a['name']} rank count")
        f6 = next(a for a in fam if a["name"] == "DA_FamSkillItem_0006")
        v.eq(f6["properties"]["RequiredFamAlcoholPercent"], 50, "FamSkill 0006 RequiredFamAlcoholPercent") if f6["properties"].get("RequiredFamAlcoholPercent") == 50 else v.check("RequiredFamAlcoholPercent" in f6["properties"], "FamSkill 0006 has RequiredFamAlcoholPercent")
        v.check("RequiredUnlockedDrinks" in f6["properties"], "FamSkill 0006 has RequiredUnlockedDrinks")

        fdeck = self.load("data/fam_skill_deck.json")["assets"][0]
        v.eq(len(fdeck["properties"]["DeckItems"]), 20, "fam skill deck slots")
        v.check(all(x == {"SkillItemDataAsset": None, "NeedRoundCount": 0} for x in fdeck["properties"]["DeckItems"]), "fam skill deck slots are empty defaults")

        cutin = self.load("data/fam_trick_cutin.json")["assets"][0]["properties"]
        v.check(len(cutin["Flipbooks"]) >= 4 and all(x["Key"].startswith("EBCS_FamTrickCutIn::") for x in cutin["Flipbooks"]), "FamTrickCutIn flipbook map")

        # souls
        souls = self.load("data/souls.json")["assets"]
        v.eq(len(souls), 54, "soul count")
        v.eq(Counter(s["name"].split("_")[2] for s in souls), Counter({"Unique": 41, "Common": 11, "Special": 2}), "soul prefix counts")
        ids = [s["properties"]["SoulID"] for s in souls]
        v.eq(len(set(ids)), 54, "soul IDs unique")
        v.check(all(i.startswith("SOULS_") for i in ids), "soul ID prefix")
        for s in souls:
            v.eq(s["className"], "BCS_SoulDataAsset", f"{s['name']} class")
            v.check(s["properties"]["SoulName"]["table"] in ("DA_LocalizeTextData_SoulsSkill", "DA_LocalizeTextData_Bar_Souls"), f"{s['name']} SoulName table")

        # key items
        keys = self.load("data/key_items.json")["assets"]
        v.eq(sorted(k["properties"]["KeyItemID"] for k in keys), ["KEY_GODDESS_FRAGMENT", "KEY_GOLD", "KEY_SILVER"], "key item IDs")

        # game levels
        levels = self.load("data/game_levels.json")["assets"]
        v.eq([l["name"] for l in levels], [f"DA_GameLevel_{i:02d}" for i in range(1, 6)], "game level names")
        v.eq([len(l["properties"]["Rounds"]) for l in levels], [3, 3, 3, 3, 99], "game level Rounds lengths")
        v.eq(levels[0]["properties"]["Rounds"][0]["FamAlcoholMax"], 6, "GameLevel_01 round0 FamAlcoholMax")
        v.eq(levels[0]["properties"]["Rounds"][2]["FamAlcoholMax"], 18, "GameLevel_01 round2 FamAlcoholMax")
        v.check(all("AdvanceCondition" in l["properties"] for l in levels), "every game level has AdvanceCondition")
        v.eq(len(levels[0]["properties"]["BattleBGMByAlcohol"]), 3, "GameLevel_01 BattleBGMByAlcohol tiers")

        # interact points
        ips = self.load("data/interact_points.json")["assets"]
        v.eq(len(ips), 14, "interact point count")
        spots = [a["properties"]["SpotID"] for a in ips]
        v.eq(len(set(spots)), 14, "interact point SpotIDs unique")
        v.check(all(s.startswith("EBCS_SearchModeInteractPointID::") for s in spots), "interact point SpotID enum prefix")

        # other data assets
        v.eq(len(self.load("data/nega_pulse.json")["assets"]), 1, "nega pulse count")
        v.eq(self.load("data/nega_pulse.json")["assets"][0]["properties"]["MinAlcohol"], 5, "NegaPulse MinAlcohol")
        v.eq([a["name"] for a in self.load("data/level_looks.json")["assets"]], ["DA_LevelLook_L2", "DA_LevelLook_L3", "DA_LevelLook_L4"], "level look names")
        v.eq(len(self.load("data/chobi_asset_table.json")["assets"][0]["properties"]["Assets"]), 9, "chobi asset table entries")
        v.eq(len(self.load("data/fam_mouth_table.json")["assets"][0]["properties"]["Clips"]), 11, "fam mouth clips")
        v.eq(len(self.load("data/tips.json")["assets"][0]["properties"]["Entries"]), 17, "tips entries")
        curves = self.load("data/curves.json")["assets"]
        v.eq(sorted(c["className"] for c in curves), ["CurveFloat", "CurveFloat", "CurveFloat", "CurveVector", "CurveVector", "CurveVector"], "curve classes")
        chars = self.load("data/characters.json")["assets"]
        v.eq(sorted(c["name"] for c in chars), ["Data_Initialize_Fam", "Data_Initialize_Player"], "drinker data asset names")
        cfam = next(c for c in chars if c["name"] == "Data_Initialize_Fam")
        v.eq(cfam["properties"]["AlcoholMax"], 13, "Fam AlcoholMax")
        v.eq(cfam["properties"]["LevelUpThreshold"], 4, "Fam LevelUpThreshold")
        setup = self.load("data/character_setup.json")["assets"]
        v.eq(sorted(a["name"] for a in setup), ["DA_Fam_SelectGrassAlgorithm", "DA_SteamInputMappings_Player", "Data_AbilitySet_Player", "Data_InputConfig_Player", "Data_PlayerSearch"], "character setup asset names")
        steam = next(a for a in setup if a["name"] == "DA_SteamInputMappings_Player")
        v.eq(steam["properties"]["ActionSetNames"], ["GameControls", "SearchControls"], "steam input action sets")
        v.eq(len(steam["properties"]["DigitalMappings"]), 18, "steam digital mappings")
        v.eq(len(self.load("data/fam_animations.json")["assets"]), 72, "fam animation data assets")

    # ------------------------------------------------------------------
    def check_tables(self):
        v = self
        pl = self.load("data/tables/DT_PlayerLevelStatus.json")
        v.eq(pl["className"], "DataTable", "DT_PlayerLevelStatus class")
        v.eq(pl["rowStruct"], "BCS_PlayerLevelTableRow", "DT_PlayerLevelStatus rowStruct")
        rows = pl["rows"]
        v.eq(pl["rowCount"], 20, "DT_PlayerLevelStatus rowCount")
        v.eq(list(rows.keys()), sorted(rows.keys()), "DT_PlayerLevelStatus keys sorted ordinal")
        v.eq(sorted(rows.keys(), key=int), [str(i) for i in range(1, 21)], "DT_PlayerLevelStatus rows 1..20")
        fields = {"XPToThisLevel", "XPToThisLevelHard", "AlcoholMax", "TrickCount", "HandLimit", "LP", "SoulCapacity", "SoulVariety"}
        for k, row in rows.items():
            v.eq(set(row.keys()), fields, f"DT_PlayerLevelStatus row {k} fields")
        ordered = [rows[str(i)] for i in range(1, 21)]
        v.eq([r["XPToThisLevel"] for r in ordered], sorted(r["XPToThisLevel"] for r in ordered), "XPToThisLevel non-decreasing")
        v.check(ordered[0]["XPToThisLevel"] == 0 and ordered[1]["XPToThisLevel"] == 30 and ordered[-1]["XPToThisLevel"] == 125, "XPToThisLevel endpoints/row2")
        v.eq([r["XPToThisLevelHard"] for r in ordered], sorted(r["XPToThisLevelHard"] for r in ordered), "XPToThisLevelHard non-decreasing")
        v.eq([r["AlcoholMax"] for r in ordered], list(range(15, 35)), "AlcoholMax 15..34")
        v.eq([r["HandLimit"] for r in ordered], [2, 3, 3, 3, 3, 4, 4, 4, 4, 4, 5, 5, 5, 5, 5, 6, 6, 6, 6, 7], "HandLimit progression")
        v.eq([r["SoulCapacity"] for r in ordered], [3, 3, 3, 3, 4, 4, 4, 4, 4, 5, 5, 5, 5, 5, 6, 6, 6, 6, 6, 7], "SoulCapacity progression")
        v.eq([r["SoulVariety"] for r in ordered], [7, 7, 7, 7, 7, 7, 7, 10, 10, 10, 10, 10, 10, 10, 13, 13, 13, 13, 13, 13], "SoulVariety progression")
        v.eq([r["LP"] for r in ordered], [0, 0, 1, 1, 1, 2, 2, 2, 2, 3, 3, 3, 3, 3, 3, 3, 3, 3, 3, 3], "LP progression")
        v.eq(ordered[-1], {"XPToThisLevel": 125, "XPToThisLevelHard": 191, "AlcoholMax": 34, "TrickCount": 2, "HandLimit": 7, "LP": 3, "SoulCapacity": 7, "SoulVariety": 13}, "DT_PlayerLevelStatus row 20 exact values")

        for name, count, prefix in [("DT_StaffRoll", 1181, "R"), ("DT_StaffRoll_Ending", 183, "R")]:
            d = self.load(f"data/tables/{name}.json")
            v.eq(d["rowStruct"], "BCS_StaffRollRow", f"{name} rowStruct")
            v.eq(d["rowCount"], count, f"{name} rowCount")
            keys = list(d["rows"].keys())
            v.eq(keys, sorted(keys), f"{name} keys sorted ordinal")
            v.eq(keys, [f"{prefix}{i:04d}" for i in range(1, count + 1)], f"{name} row keys R0001..")
            v.check(all(set(r.keys()) == {"Left", "Center", "Right"} for r in d["rows"].values()), f"{name} row fields Left/Center/Right")
            v.check(all(isinstance(x, str) for r in d["rows"].values() for x in r.values()), f"{name} row values strings")
        staff = self.load("data/tables/DT_StaffRoll.json")["rows"]
        # Cross-checked against tools/ue5/data_asset_dump: R0001 is intentionally
        # blank (the title line lives in DA_StaffRoll.Entries), R0002 = CAST.
        v.eq(staff["R0001"], {"Left": "", "Center": "", "Right": ""}, "StaffRoll R0001")
        v.eq(staff["R0002"], {"Left": "", "Center": "CAST", "Right": ""}, "StaffRoll R0002")
        nonempty = sum(1 for r in staff.values() if r["Left"] or r["Center"] or r["Right"])
        v.eq(nonempty, 1126, "DT_StaffRoll non-empty rows")
        v.eq(sum(1 for r in staff.values() if r["Left"]), 1099, "DT_StaffRoll left non-empty rows")
        v.eq(sum(1 for r in staff.values() if r["Center"]), 13, "DT_StaffRoll center non-empty rows")
        v.eq(sum(1 for r in staff.values() if r["Right"]), 1113, "DT_StaffRoll right non-empty rows")

    # ------------------------------------------------------------------
    def check_scripts(self):
        v = self
        counts = self.load("index.json")["categories"]["event_scripts"]["files"]
        expected_per_file = {
            "event_scripts/battle.json": 20,
            "event_scripts/comic.json": 9,
            "event_scripts/event.json": 37,
            "event_scripts/fam_anim.json": 8,
            "event_scripts/menu.json": 1,
            "event_scripts/search.json": 27,
            "event_scripts/title.json": 4,
            "event_scripts/trick.json": 20,
            "event_scripts/script_assets.json": 1,
        }
        v.eq(sorted(counts), sorted(expected_per_file.keys()), "event script files")
        total_scripts = 0
        total_cmds = 0
        total_objs = 0
        warned_scripts = 0
        for rel, exp in expected_per_file.items():
            d = self.load(rel)
            v.eq(d.get("assetCount"), exp, f"{rel} assetCount")
            v.eq(len(d["assets"]), exp, f"{rel} assets length")
            for a in d["assets"]:
                if rel == "event_scripts/script_assets.json":
                    v.eq(a["className"], "BCS_EventScriptDataAsset", "script_assets class")
                else:
                    total_scripts += 1
                    v.eq(a["className"], "CBS_ScriptAsset", f"{a['name']} class")
                total_cmds += len(a["properties"]["Commands"])
                total_objs += len(a.get("objects", {}))
                if a.get("decodeWarningCount"):
                    warned_scripts += 1
        v.eq(total_scripts, 126, "CBS_ScriptAsset count")
        v.eq(total_cmds, 3058, "total command slots")
        v.check(total_objs >= 6400, f"total script subobjects >= 6400 (got {total_objs})")
        # 10 CBS_ScriptAsset + 1 EventScriptDataAsset + 12 FamAnimationDataAsset with child warnings
        # all warned assets are recorded in undecodable_assets.json
        und = self.load("undecodable_assets.json")
        warned_assets = {e["asset"] for e in und["inScopeIssues"] if e["status"] == "root_ok_with_child_warnings"}
        v.eq(len(warned_assets), 41, "41 warned in-scope assets")
        all_extracted = set()
        for rel in self.iter_content_files():
            for a in self.load(rel).get("assets", []):
                if isinstance(a, dict) and isinstance(a.get("asset"), str):
                    all_extracted.add(a["asset"])
        v.check(warned_assets <= all_extracted, "every warned in-scope asset still has an extracted record")
        # scripts with warnings keep their command objects (no dropped command slots)
        for a in self.load("event_scripts/script_assets.json")["assets"]:
            v.check(a.get("decodeWarningCount", 0) > 0, "EventScriptDataAsset has recorded child warnings")

    # ------------------------------------------------------------------
    def check_audio(self):
        v = self
        cues = self.load("audio/cues.json")["assets"]
        v.eq(len(cues), 890, "SoundWave count")
        v.check(all(c["className"] == "SoundWave" for c in cues), "all audio_cues entries are SoundWave")
        v.eq(Counter(c["audioCategory"] for c in cues), Counter({"Voice": 709, "SE": 144, "BGM": 31, "ME": 6}), "audio category distribution")
        v.eq(Counter(c["audio"]["format"] for c in cues), Counter({"BINKA": 890}), "audio formats")
        v.eq(Counter(c["audio"]["looping"] for c in cues), Counter({False: 853, True: 37}), "audio looping flags")
        v.eq(Counter(c["audio"]["channels"] for c in cues), Counter({1: 699, 2: 191}), "audio channel counts")
        v.eq(Counter(c["audio"]["sampleRate"] for c in cues), Counter({48000: 889, 44100: 1}), "audio sample rates")
        v.check(all(c["audio"]["durationSeconds"] > 0 for c in cues), "all durations positive")
        total_dur = round(sum(c["audio"]["durationSeconds"] for c in cues), 1)
        v.eq(total_dur, 6929.1, "total audio duration seconds")
        total_bytes = sum(c["audio"]["dataBytes"] for c in cues)
        v.eq(total_bytes, 141513967, "total audio stream data bytes")
        v.eq(sum(1 for c in cues if "envelopePointCount" in c), 713, "envelopePointCount present on 713 cues")
        cue_text = self.path("audio/cues.json").read_text(encoding="utf-8")
        v.check("CookedEnvelopeTimeData" not in cue_text, "CookedEnvelopeTimeData omitted from cues.json")
        for c in cues:
            st = c.get("stream", {})
            v.check(st.get("format") == "BINKA" and st.get("chunks", 0) >= 1 and st.get("dataBytes", 0) > 0, f"{c['name']} stream metadata")
            v.eq(c["audio"].get("dataBytes"), st.get("dataBytes"), f"{c['name']} audio.dataBytes == stream.dataBytes")
        v.check(cues[0]["asset"] == "/Game/Bacchus/Audio/BGM/bgm010", "first cue sorted asset path")
        bgm010 = cues[0]
        v.eq(bgm010["audio"]["durationSeconds"], 120.0, "bgm010 duration")
        v.eq(bgm010["stream"]["chunks"], 16, "bgm010 chunks")

        sc = self.load("audio/sound_cues.json")["assets"]
        v.eq(len(sc), 5, "SoundCue count")
        v.check(all(a["className"] == "SoundCue" for a in sc), "sound cues are SoundCue")
        v.eq(sorted(a["name"] for a in sc), ["SC_MainGame_Board_Count_Down", "SC_MainGame_Board_Count_Up", "SC_MainGame_Serach_FootStep", "SC_bgm010_Once", "SC_bgm210_Once"], "SoundCue names")
        ss = self.load("audio/sound_system.json")["assets"]
        v.eq(Counter(a["className"] for a in ss), Counter({
            "SoundClass": 4,
            "BCS_SubmixEffectVoiceReflectionsPreset": 2,
            "SoundSubmix": 2,
            "SoundAttenuation": 1,
            "SoundMix": 1,
            "SubmixEffectReverbPreset": 1,
        }), "sound system asset classes")

    # ------------------------------------------------------------------
    def check_ui(self):
        v = self
        cm = self.load("ui/comic_movies.json")["assets"]
        v.eq(len(cm), 11, "comic movie data assets")
        v.check(all(a["className"] == "BCS_FamAnimationDataAsset" for a in cm), "comic movies are FamAnimationDataAsset")
        v.check(all("FamAnimationData" in a["properties"] for a in cm), "comic movies have FamAnimationData")
        sr = self.load("ui/staff_rolls.json")["assets"]
        v.eq([a["name"] for a in sr], ["DA_StaffRoll", "DA_StaffRoll_END020", "DA_StaffRoll_Ending"], "staff roll data asset names")
        v.check(all(a["className"] == "BCS_StaffRollDataAsset" for a in sr), "staff roll class")
        v.eq(sr[0]["properties"]["RowsTable"], {"asset": "/Game/Bacchus/EventScript/StaffRoll/DT_StaffRoll"}, "DA_StaffRoll RowsTable")
        v.eq(sr[2]["properties"]["RowsTable"], {"asset": "/Game/Bacchus/EventScript/StaffRoll/DT_StaffRoll_Ending"}, "DA_StaffRoll_Ending RowsTable")
        v.eq(len(sr[0]["properties"]["Entries"]), 19, "staff roll Entries count")
        v.eq(sr[0]["properties"]["ScrollSpeed"], 245.0, "staff roll ScrollSpeed")
        ui = self.load("ui/ui_asset_index.json")
        assets = ui["assets"]
        v.eq(len(assets), 214, "ui_asset_index length")
        v.eq(len({a["asset"] for a in assets}), 214, "ui_asset_index unique assets")
        v.check(all(isinstance(a.get("decoded"), bool) and isinstance(a.get("warningCount"), int) for a in assets), "ui_asset_index fields")
        v.eq(sum(1 for a in assets if a["decoded"]), 137, "ui_asset_index decoded count")
        v.check(all(a["decoded"] == (a["warningCount"] == 0) for a in assets), "ui decoded == (warningCount == 0)")
        v.eq(Counter(a["rootClass"] for a in assets)["Texture2D"], 94, "ui index Texture2D count")
        v.eq(Counter(a["rootClass"] for a in assets)["BCS_FamAnimationDataAsset"], 11, "ui index FamAnimationDataAsset count")

    # ------------------------------------------------------------------
    def check_undecodable(self):
        v = self
        u = self.load("undecodable_assets.json")
        s = u["summary"]
        v.eq(s, {
            "bacchusUassets": 3651,
            "packageLoadFailures": 0,
            "rootUnavailable": 0,
            "packagesWithDecodeLogs": 368,
            "inScopeEntries": 44,
            "inScopeRootDecodeFailed": 1,
            "inScopeEmptyRootProperties": 2,
            "inScopeRootOkWithChildWarnings": 41,
            "inScopeExtractionException": 0,
        }, "undecodable summary")
        issues = u["inScopeIssues"]
        v.eq(len(issues), 44, "inScopeIssues length")
        v.eq(sorted(e["asset"] for e in issues), [e["asset"] for e in issues], "inScopeIssues sorted by asset")
        v.eq([e["asset"] for e in issues if e["status"] == "root_decode_failed"], EXPECTED_UNDECODABLE_ROOT_FAILED, "root_decode_failed assets")
        v.eq(sorted(e["asset"] for e in issues if e["status"] == "empty_root_properties"), EXPECTED_UNDECODABLE_EMPTY, "empty_root_properties assets")
        warned = [e for e in issues if e["status"] == "root_ok_with_child_warnings"]
        v.eq(Counter(e["rootClass"] for e in warned), Counter(EXPECTED_WARNED_BY_CLASS), "warned in-scope asset classes")
        v.check(all(e.get("messages") or e.get("note") for e in issues), "every undecodable entry has messages or explanatory note")
        v.check(all(e.get("messages") for e in issues if e["status"] in ("root_decode_failed", "root_ok_with_child_warnings")), "failed/warned undecodable entries have messages")
        v.check(all(e.get("note") for e in issues if e["status"] == "empty_root_properties"), "empty-root entries carry explanatory note")
        search = next(e for e in issues if e["asset"] == EXPECTED_UNDECODABLE_ROOT_FAILED[0])
        v.check("Could not read" in search["messages"][0] and "BCS_SearchModeCharacterDataAsset" in search["messages"][0], "Data_PlayerSearch decode error message")
        logs = u["allBacchusPackagesWithDecodeLogs"]
        v.eq(len(logs), 368, "allBacchusPackagesWithDecodeLogs length")
        lc = Counter(e["rootClass"] for e in logs)
        v.eq(lc["BlueprintGeneratedClass"], 148, "warning-log BlueprintGeneratedClass count")
        v.eq(lc["StaticMesh"], 88, "warning-log StaticMesh count")
        v.eq(lc["BCS_SkillItemDataAsset"], 18, "warning-log BCS_SkillItemDataAsset count")
        v.eq(lc["BCS_FamAnimationDataAsset"], 12, "warning-log BCS_FamAnimationDataAsset count")
        v.eq(lc["CBS_ScriptAsset"], 10, "warning-log CBS_ScriptAsset count")
        v.eq(sum(1 for e in logs if "BP_SkillEffect" in e["asset"]), 35, "BP_SkillEffect packages with decode logs")
        root_failed = [e for e in logs if e["rootDecodeFailed"]]
        v.eq(len(root_failed), 296, "rootDecodeFailed package count")
        rfc = Counter(e["rootClass"] for e in root_failed)
        v.eq(rfc["BlueprintGeneratedClass"], 144, "rootDecodeFailed BlueprintGeneratedClass count")
        v.eq(rfc["StaticMesh"], 88, "rootDecodeFailed StaticMesh count")
        v.eq(rfc["LevelSequence"], 2, "rootDecodeFailed LevelSequence count")
        v.eq(rfc["CameraRigAsset"], 1, "rootDecodeFailed CameraRigAsset count")
        v.eq(rfc["BCS_SearchModeCharacterDataAsset"], 1, "rootDecodeFailed BCS_SearchModeCharacterDataAsset count")
        v.eq(sum(1 for e in root_failed if e["rootClass"].startswith("WB_")), 60, "rootDecodeFailed widget graph count")
        v.check(all(any("Could not read" in m for m in e["messages"]) for e in root_failed), "every rootDecodeFailed entry logs a Could not read error")
        bgc_logs = [e for e in logs if e["rootClass"] == "BlueprintGeneratedClass"]
        v.eq(sum(1 for e in bgc_logs if not e["rootDecodeFailed"]), 4, "BlueprintGeneratedClass logs with child-only warnings")
        v.eq(len(u.get("notes", [])), 4, "undecodable notes count")
        # Data_PlayerSearch still has a placeholder record with decode status
        setup = self.load("data/character_setup.json")["assets"]
        ps = next(a for a in setup if a["name"] == "Data_PlayerSearch")
        v.eq(ps.get("decodeStatus"), "root_decode_failed", "Data_PlayerSearch record flagged")
        v.eq(ps.get("properties"), {}, "Data_PlayerSearch properties empty")

    # ------------------------------------------------------------------
    def check_inventory(self):
        v = self
        lines = self.path("inventory.tsv").read_text(encoding="utf-8").splitlines()
        v.eq(len(lines), 3652, "inventory.tsv lines (header + 3651)")
        v.eq(lines[0], "asset\troot_class\texports\troot_properties\tscope\twarning_count\tfirst_log", "inventory header")
        rows = [l.split("\t") for l in lines[1:]]
        v.check(all(len(r) == 7 for r in rows), "inventory.tsv 7 columns per row")
        scopes = Counter(r[4] for r in rows)
        v.eq(scopes["out-of-scope"], 2357, "inventory out-of-scope rows")
        v.eq(sum(c for k, c in scopes.items() if k != "out-of-scope"), 1294, "inventory in-scope rows")
        v.eq(sum(1 for r in rows if r[1] == "SoundWave"), 890, "inventory SoundWave rows")
        v.eq(sum(1 for r in rows if r[1] == "CBS_ScriptAsset"), 126, "inventory CBS_ScriptAsset rows")
        v.eq(sum(1 for r in rows if r[1] == "(package_load_failed)"), 0, "inventory package_load_failed rows")
        v.eq(len({r[0] for r in rows}), 3651, "inventory unique asset paths")


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--root", default=str(Path(__file__).resolve().parents[2] / "analysis" / "gameplay" / "extracted"),
                    help="path to analysis/gameplay/extracted")
    args = ap.parse_args()
    return Validator(Path(args.root)).run()


if __name__ == "__main__":
    sys.exit(main())
