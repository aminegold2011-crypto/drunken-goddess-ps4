#!/usr/bin/env python3
"""Verify the b20 39-token runtime/save evidence bundle and its consumers.

Checks (all deterministic, stdlib only):
  * analysis/gameplay/b20_token_evidence.json structure, counts, summary,
    per-token classification/schema mapping, native-reflection internal
    consistency and (optionally) shipping-exe artifact hashes / token offsets;
  * optional StateProbe --dump-mappings dump: every token owner/type, the 46
    BCS_SaveGame properties, the 12 BCS_SearchSaveState properties, nested
    structs and related owner classes;
  * analysis/gameplay/save_schema.json b20 addendum (without adding scanner
    evidence keys that would alter b08's scan_save_clues.py evidence counts);
  * docs/gameplay/save_schema.md 39-row token table, new profile fields,
    migration notes and cross-references;
  * docs/architecture/save_schema_evidence.md and persistence.md schema v2 /
    migration / test-count updates;
  * src/save gameplay.hpp / gameplay.cpp / test_save.cpp implementation and
    migration hooks for the 8 new ProfileSave v2 fields.

Usage:
  python tools/gameplay/verify_b20_token_evidence.py
  python tools/gameplay/verify_b20_token_evidence.py \\
      --original C:\\dgps4-cache\\original \\
      --mappings C:\\path\\to\\b20_mappings_all.txt
  python tools/gameplay/verify_b20_token_evidence.py --skip-artifacts
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from pathlib import Path

DEFAULT_ORIGINAL = r"C:\dgps4-cache\original"
GAME_DIR = "PUKEY_GODDESS_SHOT_TRICK"
EXE_REL = "Binaries/Win64/PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe"
UTOC_REL = "Content/Paks/PUKEY_GODDESS_SHOT_TRICK-Windows.utoc"
PAK_REL = "Content/Paks/PUKEY_GODDESS_SHOT_TRICK-Windows.pak"
MAPPINGS_TYPES = 11593
MAPPINGS_ENUMS = 2079

NEW_PROFILE_FIELDS = [
    "game_level",
    "level_win_count",
    "skill_item_ranks",
    "seen_skill_ranks",
    "has_won_against_fam",
    "bar_drink_bonus_pending",
    "fam_room_morning_talk_pending",
    "fam_in_room",
]
NEW_PROFILE_JSON_KEYS = {
    "game_level": "gameLevel",
    "level_win_count": "levelWinCount",
    "skill_item_ranks": "skillItemRanks",
    "seen_skill_ranks": "seenSkillRanks",
    "has_won_against_fam": "bHasWonAgainstFam",
    "bar_drink_bonus_pending": "bBarDrinkBonusPending",
    "fam_room_morning_talk_pending": "bFamRoomMorningTalkPending",
    "fam_in_room": "bFamInRoom",
}
DIRECT_TOKENS = [
    "bHasWonAgainstFam",
    "bBarDrinkBonusPending",
    "bFamRoomMorningTalkPending",
    "LevelWinCount",
    "SkillItemRanks",
    "SeenSkillRanks",
    "bFamInRoom",
]
MIRROR_TOKENS = [
    "CurrentCoins",
    "CurrentPlayerLevel",
    "CurrentTotalXP",
    "CurrentLevelWinCount",
    "CurrentGameLevel",
    "CurrentRunAlcoholConsumed",
    "ClearedRound",
    "CurrentEachRoundWinCounts",
    "SearchAssignments",
    "CurrentSkillItems",
]
NOT_REQUIRED_CATEGORIES = {
    "runtime_transient_or_getter",
    "runtime_cache",
    "derived_runtime_value",
    "rule_or_data_asset_config",
    "settings_ui_or_other_system",
}
SCANNER_EVIDENCE_TYPES = {"exe_ascii", "exe_wide", "config", "utoc_asset"}


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def parse_mappings(text: str):
    header = None
    classes = {}
    cur = None
    for line in text.splitlines():
        if line.startswith("# mappings"):
            m = re.search(r"types=(\d+) enums=(\d+)", line)
            if m:
                header = {"types": int(m.group(1)), "enums": int(m.group(2))}
            continue
        m = re.match(r"^CLASS (\S+) : (.*) \((\d+) props incl\. super\)$", line)
        if m:
            cur = m.group(1)
            classes[cur] = {
                "parent": m.group(2),
                "own_property_count": int(m.group(3)),
                "properties": [],
            }
            continue
        m = re.match(r"^\s+\d+ (\S+) : (.*)$", line)
        if m and cur is not None:
            classes[cur]["properties"].append({"name": m.group(1), "type": m.group(2)})
    return header, classes


def walk_nodes(node):
    yield node
    if isinstance(node, dict):
        for value in node.values():
            yield from walk_nodes(value)
    elif isinstance(node, list):
        for value in node:
            yield from walk_nodes(value)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--repo", default=None, help="repository root (default: derived from script path)")
    ap.add_argument("--original", default=DEFAULT_ORIGINAL, help="original game cache root")
    ap.add_argument("--mappings", default=None, help="StateProbe --dump-mappings text dump for the 11 classes")
    ap.add_argument("--skip-artifacts", action="store_true", help="skip shipping-exe hash/offset checks")
    args = ap.parse_args()

    repo = Path(args.repo).resolve() if args.repo else Path(__file__).resolve().parents[2]
    errors: list[str] = []
    checks = 0

    def check(cond: bool, message: str):
        nonlocal checks
        checks += 1
        if not cond:
            errors.append(message)
        return bool(cond)

    ev_path = repo / "analysis" / "gameplay" / "b20_token_evidence.json"
    ss_path = repo / "analysis" / "gameplay" / "save_schema.json"
    md_save = repo / "docs" / "gameplay" / "save_schema.md"
    md_ev = repo / "docs" / "architecture" / "save_schema_evidence.md"
    md_persist = repo / "docs" / "architecture" / "persistence.md"
    hpp = repo / "src" / "save" / "include" / "dg" / "save" / "gameplay.hpp"
    cpp = repo / "src" / "save" / "src" / "gameplay.cpp"
    tests = repo / "src" / "save" / "tests" / "test_save.cpp"

    for path in (ev_path, ss_path, md_save, md_ev, md_persist, hpp, cpp, tests):
        if not check(path.is_file(), f"missing required file: {path}"):
            print("B20_VERIFICATION: FAILED")
            for err in errors:
                print(" -", err)
            return 1

    ev = json.loads(ev_path.read_text(encoding="utf-8"))
    ss = json.loads(ss_path.read_text(encoding="utf-8"))

    # --- 1. Evidence JSON structure and summary -----------------------------
    check(ev.get("schema") == "dgps4.b20.token_evidence.v1", "evidence schema mismatch")
    check(ev.get("task") == "b20", "evidence task must be b20")
    tokens = ev.get("tokens", [])
    check(len(tokens) == 39, f"expected 39 tokens, got {len(tokens)}")
    check([t.get("index") for t in tokens] == list(range(1, 40)), "token indices must be 1..39")
    names = [t.get("token") for t in tokens]
    check(len(set(names)) == 39, "token names must be unique")
    check(ev.get("classification_legend", {}).get("unknown") is not None, "classification legend incomplete")
    check(ev.get("source_policy", "").startswith("Clean-room"), "source policy missing clean-room statement")

    allowed_classes = {"required", "not required", "unknown"}
    for t in tokens:
        tag = f"token {t.get('index')} {t.get('token')}"
        check(t.get("classification") in allowed_classes, f"{tag}: bad classification")
        cls = t.get("classification")
        cat = t.get("category")
        check(t.get("required_for_save_resume") is (cls == "required"), f"{tag}: required_for_save_resume mismatch")
        if cls == "required":
            check(cat in ("direct_savegame_property", "runtime_mirror_of_saved_field"), f"{tag}: bad required category")
            check(
                t.get("native_savegame_property") is (cat == "direct_savegame_property"),
                f"{tag}: native_savegame_property flag mismatch",
            )
            si = t.get("schema_impact", {})
            change = si.get("change")
            check(change in ("none_existing_field", "new_profile_field", "covered_by_new_profile_field"),
                  f"{tag}: required token has unexpected schema change {change!r}")
            if change == "none_existing_field":
                check(bool(si.get("existing_profile_field")) and bool(si.get("json_key")),
                      f"{tag}: existing field mapping missing")
            else:
                check(si.get("cpp_field") in NEW_PROFILE_FIELDS, f"{tag}: new cpp_field not in v2 fields")
                check(NEW_PROFILE_JSON_KEYS.get(si.get("cpp_field")) == si.get("json_key"),
                      f"{tag}: json_key mismatch for new field")
            check(t.get("migration_impact"), f"{tag}: missing migration impact")
        else:
            check(cat in NOT_REQUIRED_CATEGORIES, f"{tag}: bad not-required category")
            check(t.get("native_savegame_property") is False, f"{tag}: non-required token marked SaveGame property")
            si = t.get("schema_impact", {})
            check(si.get("change") == "none", f"{tag}: non-required token must have schema change none")
            check(bool(si.get("reason")), f"{tag}: missing non-required reason")
        check(bool(t.get("persistence_need")), f"{tag}: missing persistence_need")
        nr = t.get("native_reflection", {})
        check(isinstance(nr.get("owners"), list), f"{tag}: native_reflection.owners missing")
        for owner in nr.get("owners", []):
            check(bool(owner.get("class")) and bool(owner.get("type")), f"{tag}: malformed owner entry")

    summary = ev.get("summary", {})
    required_tokens = [t for t in tokens if t["classification"] == "required"]
    not_required_tokens = [t for t in tokens if t["classification"] == "not required"]
    unknown_tokens = [t for t in tokens if t["classification"] == "unknown"]
    direct = [t["token"] for t in tokens if t.get("category") == "direct_savegame_property"]
    mirrors = [t["token"] for t in tokens if t.get("category") == "runtime_mirror_of_saved_field"]
    existing = [t for t in tokens if t["schema_impact"]["change"] == "none_existing_field"]
    new_or_ext = [
        t for t in tokens
        if t["schema_impact"]["change"] in ("new_profile_field", "covered_by_new_profile_field")
    ]
    new_field_tokens = [t for t in tokens if t["schema_impact"]["change"] == "new_profile_field"]
    check(summary.get("total_tokens") == 39, "summary.total_tokens != 39")
    check(summary.get("required") == len(required_tokens), "summary.required count mismatch")
    check(summary.get("not_required") == len(not_required_tokens), "summary.not_required count mismatch")
    check(summary.get("unknown") == len(unknown_tokens), "summary.unknown count mismatch")
    check(len(required_tokens) == 17, f"expected 17 required tokens, got {len(required_tokens)}")
    check(len(not_required_tokens) == 22, f"expected 22 not-required tokens, got {len(not_required_tokens)}")
    check(not unknown_tokens, "expected 0 unknown tokens")
    check(summary.get("direct_savegame_properties") == direct == DIRECT_TOKENS, "direct SaveGame property list mismatch")
    check(summary.get("runtime_mirrors") == mirrors == MIRROR_TOKENS, "runtime mirror list mismatch")
    check(summary.get("not_required_tokens") == [t["token"] for t in not_required_tokens],
          "summary.not_required_tokens list mismatch")
    check(summary.get("required_direct_savegame_properties") == len(direct) == 7, "direct count mismatch")
    check(summary.get("required_runtime_mirrors") == len(mirrors) == 10, "mirror count mismatch")
    check(summary.get("required_covered_by_existing_r04_fields") == len(existing) == 8,
          "existing-r04 coverage count mismatch")
    check(summary.get("required_needing_new_or_extended_fields") == len(new_or_ext) == 9,
          "new/extended field token count mismatch")
    check(summary.get("new_profile_save_fields") == len(NEW_PROFILE_FIELDS) == 8, "new field count mismatch")
    check(len(new_field_tokens) == 8 and len(new_or_ext) == 9, "new_profile_field vs covered counts mismatch")
    check(summary.get("profile_schema_version_before") == 1, "profile schema before must be 1")
    check(summary.get("profile_schema_version_after") == 2, "profile schema after must be 2")

    existing_summary_pairs = {
        (x.get("token"), x.get("existing_profile_field"), x.get("json_key"))
        for x in summary.get("existing_r04_fields_covering_required_tokens", [])
    }
    actual_existing_pairs = {
        (
            t["token"],
            t["schema_impact"].get("existing_profile_field"),
            t["schema_impact"].get("json_key"),
        )
        for t in existing
    }
    check(existing_summary_pairs == actual_existing_pairs and len(existing_summary_pairs) == 8,
          "existing r04 field mapping list mismatch")

    new_fields = summary.get("new_profile_fields", [])
    check([f.get("cpp_field") for f in new_fields] == NEW_PROFILE_FIELDS, "new_profile_fields order/list mismatch")
    check(all(f.get("json_key") == NEW_PROFILE_JSON_KEYS.get(f.get("cpp_field")) for f in new_fields),
          "new_profile_fields json key mismatch")
    field_sources = {f["cpp_field"]: f.get("source_tokens", []) for f in new_fields}
    for t in new_or_ext:
        fld = t["schema_impact"]["cpp_field"]
        check(t["token"] in field_sources.get(fld, []), f"{t['token']} missing from {fld} source_tokens")
    check(
        sorted(tok for src in field_sources.values() for tok in src) == sorted(t["token"] for t in new_or_ext),
        "new profile field source token union mismatch",
    )
    check(summary.get("out_of_scope_native_savegame_properties") ==
          ["AlcoholMax", "PersistentAlcoholMaxBonus", "LP", "InitialActiveTrickCount", "Difficulty"],
          "out-of-scope native SaveGame property list mismatch")

    # Token schema_impact field maps match summary new_profile_fields types/defaults/native property.
    summary_by_field = {f["cpp_field"]: f for f in new_fields}
    for t in new_field_tokens:
        si = t["schema_impact"]
        f = summary_by_field[si["cpp_field"]]
        short_type = f.get("type", "")
        detail_type = si.get("type", "")
        if short_type == "int":
            type_ok = detail_type == "int" or detail_type.startswith("int ")
        elif short_type == "bool":
            type_ok = detail_type == "bool"
        elif short_type.startswith("map<"):
            type_ok = detail_type.startswith("object ") and "int" in detail_type
        else:
            type_ok = short_type == detail_type
        check(type_ok, f"{t['token']}: type {detail_type!r} differs from summary.new_profile_fields {short_type!r}")
        check(si.get("default") == f.get("default"), f"{t['token']}: default differs from summary.new_profile_fields")
        token_prop = si.get("native_property", "").split(" : ")[0]
        check(token_prop == f.get("native_property"),
              f"{t['token']}: native_property differs from summary.new_profile_fields")

    # --- 2. Native reflection internal consistency --------------------------
    nr = ev.get("native_reflection", {})
    sg = nr.get("bcs_savegame", {})
    check(sg.get("own_property_count") == 46 == len(sg.get("properties", [])), "BCS_SaveGame property count mismatch")
    check(sg.get("b08_confirmed_field_count") == 33, "BCS_SaveGame b08 confirmed count mismatch")
    check(sg.get("newly_exposed_count") == 13, "BCS_SaveGame newly exposed count mismatch")
    check(len(sg.get("newly_exposed", [])) == 13, "newly_exposed list length mismatch")
    check(sg.get("newly_exposed_direct_token_properties") == DIRECT_TOKENS,
          "newly_exposed_direct_token_properties mismatch")
    check(sg.get("missing_b08_fields_in_native_reflection") == [], "missing b08 fields list must be empty")
    newly = set(sg.get("newly_exposed", []))
    covered = set(sg.get("newly_exposed_direct_token_properties", []))
    covered.update(x.get("native_property") for x in sg.get("newly_exposed_mirror_source", []))
    covered.update(sg.get("newly_exposed_out_of_scope", []))
    check(newly == covered, "newly_exposed union of direct/mirror/out-of-scope mismatch")
    check(sg.get("newly_exposed_out_of_scope") == summary.get("out_of_scope_native_savegame_properties"),
          "out-of-scope list differs from summary")

    search = nr.get("bcs_search_save_state", {})
    check(search.get("own_property_count") == 12 == len(search.get("properties", [])),
          "BCS_SearchSaveState property count mismatch")
    check(len(search.get("nested_structs", {}).get("BCS_SearchSavedSoulAssignment", [])) == 2,
          "soul assignment nested struct property count mismatch")
    check(len(search.get("nested_structs", {}).get("BCS_SearchSavedRabbitAssignment", [])) == 3,
          "rabbit assignment nested struct property count mismatch")
    expected_related_counts = {
        "BCS_PlayerProgressSubsystem": 57,
        "BCS_SoulSubsystem": 17,
        "BCS_GameLevelRoundData": 4,
        "BCS_KeyItemReturnOnWin": 2,
        "BCS_GameUserSettings": 18,
        "BCS_MainGameSubsystem": 52,
        "BCS_MainGameRuleDataAsset": 51,
    }
    check(set(nr.get("related_classes", {})) == set(expected_related_counts),
          "related_classes must list all 7 owner classes outside SaveGame/SearchSaveState")
    for cls_name, expected_count in expected_related_counts.items():
        props = nr.get("related_classes", {}).get(cls_name)
        check(isinstance(props, list) and len(props) == expected_count,
              f"related class {cls_name} property count mismatch")

    # Every token owner must be one of the reflected classes and its type must match
    # the entry in the reflection section.
    reflected = {
        "BCS_SaveGame": sg.get("properties", []),
        "BCS_SearchSaveState": search.get("properties", []),
    }
    reflected.update({k: v for k, v in nr.get("related_classes", {}).items()})
    for t in tokens:
        for owner in t["native_reflection"]["owners"]:
            cls_name = owner["class"]
            if check(cls_name in reflected, f"token {t['token']}: owner class {cls_name} not reflected in evidence"):
                matches = [p["type"] for p in reflected[cls_name] if p["name"] == t["token"]]
                check(owner["type"] in matches,
                      f"token {t['token']}: owner type {owner['type']} does not match reflected {cls_name}")
    check(not any(t["native_reflection"]["owners"] for t in tokens if t["token"] == "bChooseBorderlessResolution"),
          "bChooseBorderlessResolution must not have a reflected owner")
    check(sum(1 for t in tokens if t["native_reflection"]["owners"]) == 35,
          "expected 35 tokens with reflected owners, 4 without")
    check(sum(len(t["native_reflection"]["owners"]) for t in tokens) == 38,
          "expected 38 total owner entries")
    own_ver = ev.get("verification", {}).get("mappings", {})
    check(own_ver.get("tokens_with_owners") == 35, "verification.mappings.tokens_with_owners != 35")
    check(own_ver.get("tokens_without_owners") == 4, "verification.mappings.tokens_without_owners != 4")
    check(own_ver.get("token_owner_entries_checked") == 38,
          "verification.mappings.token_owner_entries_checked != 38")

    # --- 3. Optional mappings dump cross-check ------------------------------
    mappings_classes = 0
    if args.mappings:
        mp = Path(args.mappings)
        if check(mp.is_file(), f"mappings dump not found: {mp}"):
            header, classes = parse_mappings(mp.read_text(encoding="utf-8"))
            mappings_classes = len(classes)
            check(header == {"types": MAPPINGS_TYPES, "enums": MAPPINGS_ENUMS},
                  f"mappings header counts mismatch: {header}")
            check(mappings_classes == 11, f"expected 11 mapping classes, got {mappings_classes}")
            src = ev.get("evidence_sources", {}).get("native_reflection", {})
            check(src.get("mappings_types") == MAPPINGS_TYPES and src.get("mappings_enums") == MAPPINGS_ENUMS,
                  "evidence mappings type/enum counts mismatch")
            check(src.get("classes_checked") == 11, "evidence native_reflection.classes_checked != 11")
            check(ev.get("verification", {}).get("mappings", {}).get("classes_checked") == 11,
                  "verification mappings classes_checked != 11")
            check(ev.get("verification", {}).get("mappings", {}).get("errors") == 0,
                  "verification mappings errors != 0")
            for cls_name, cls in classes.items():
                props = cls["properties"]
                if cls_name == "BCS_SaveGame":
                    check(props == sg.get("properties"), "BCS_SaveGame properties differ from mappings dump")
                elif cls_name == "BCS_SearchSaveState":
                    check(props == search.get("properties"), "BCS_SearchSaveState properties differ from mappings dump")
                elif cls_name in nr.get("related_classes", {}):
                    rel = nr["related_classes"][cls_name]
                    check(props == rel, f"{cls_name} properties differ from mappings dump")
                    check(cls["own_property_count"] == len(rel) == expected_related_counts[cls_name],
                          f"{cls_name} count differs from mappings dump")
                elif cls_name in ("BCS_SearchSavedSoulAssignment", "BCS_SearchSavedRabbitAssignment"):
                    check(props == search["nested_structs"].get(cls_name),
                          f"{cls_name} nested struct differs from mappings dump")
                else:
                    check(False, f"unexpected class in mappings dump: {cls_name}")
            # Token owners vs dump (including absence for no-owner tokens).
            for t in tokens:
                expected_owners = []
                for cls_name, cls in classes.items():
                    for prop in cls["properties"]:
                        if prop["name"] == t["token"]:
                            expected_owners.append({"class": cls_name, "type": prop["type"]})
                check(t["native_reflection"]["owners"] == expected_owners,
                      f"token {t['token']}: owners differ from mappings dump")

    # --- 4. Artifact hashes and shipping exe offsets ------------------------
    exe_offsets_checked = 0
    artifacts_checked = False
    if not args.skip_artifacts:
        original = Path(args.original)
        roots = [original / GAME_DIR, original]
        root = next((r for r in roots if (r / EXE_REL).is_file()), None)
        if check(root is not None, f"shipping exe not found under {original}"):
            artifacts_checked = True
            art = ev.get("original_artifacts", {})
            actual = {
                "exe_sha256": sha256_file(root / EXE_REL),
                "utoc_sha256": sha256_file(root / UTOC_REL),
                "pak_sha256": sha256_file(root / PAK_REL),
            }
            for key, value in actual.items():
                check(art.get(key) == value, f"artifact hash mismatch for {key}: evidence={art.get(key)} actual={value}")
            exe = (root / EXE_REL).read_bytes()
            for t in tokens:
                for off_s in t.get("exe_offsets", []):
                    exe_offsets_checked += 1
                    off = int(off_s, 16)
                    raw = t["token"].encode("ascii")
                    check(exe[off:off + len(raw)] == raw,
                          f"exe offset mismatch for {t['token']} at {off_s}")
                if not t.get("exe_offsets"):
                    check(False, f"token {t['token']} has no exe offset")
            ver = ev.get("verification", {})
            check(ver.get("exe_offsets_checked") == exe_offsets_checked == 47,
                  f"exe offsets checked mismatch: evidence={ver.get('exe_offsets_checked')} actual={exe_offsets_checked}")
            check(ver.get("exe_offsets_mismatches") == 0, "verification exe_offsets_mismatches must be 0")
            neighbor_checked = 0
            for t in tokens:
                for nb in t.get("exe_neighbor_offsets", []):
                    neighbor_checked += 1
                    off = int(nb["offset"], 16)
                    raw = nb["text"].encode("ascii")
                    check(exe[off:off + len(raw)] == raw,
                          f"exe neighbor mismatch at {nb['offset']}: expected {nb['text']!r}")
            check(neighbor_checked == 1 == ver.get("exe_neighbors_checked"),
                  "exe neighbor check count mismatch")
            t39 = tokens[38]
            check(t39["token"] == "bChooseBorderlessResolution" and t39["exe_offsets"] == ["0x78fe100"],
                  "bChooseBorderlessResolution offset must be corrected to ['0x78fe100']")
            check(t39.get("exe_neighbor_offsets", [{}])[0].get("offset") == "0x78fe4b0" and
                  t39.get("exe_neighbor_offsets", [{}])[0].get("text") == "RunQualityBenchmark",
                  "bChooseBorderlessResolution neighbor note must record 0x78fe4b0 RunQualityBenchmark")
            check(exe.count(b"bChooseBorderlessResolution") == 1 and exe.find(b"bChooseBorderlessResolution") == 0x78fe100,
                  "expected a single bChooseBorderlessResolution occurrence at 0x78fe100")
            check(exe.count(b"RunQualityBenchmark") == 1 and exe.find(b"RunQualityBenchmark") == 0x78fe4b0,
                  "expected a single RunQualityBenchmark occurrence at 0x78fe4b0")

    # --- 5. save_schema.json b20 addendum -----------------------------------
    check(ss.get("schema_id") == "drunken-goddess-reflux-ps4-cleanroom-save-schema",
          "save_schema.json schema_id changed")
    add = ss.get("b20_token_resolution", {})
    check(add.get("task") == "b20", "save_schema.json b20_token_resolution missing")
    check(add.get("evidence_file") == "analysis/gameplay/b20_token_evidence.json",
          "b20_token_resolution evidence_file mismatch")
    add_sum = add.get("summary", {})
    for key in (
        "total_tokens", "required", "not_required", "unknown",
        "required_direct_savegame_properties", "required_runtime_mirrors",
        "required_covered_by_existing_r04_fields", "required_needing_new_or_extended_fields",
        "new_profile_save_fields", "profile_schema_version_before", "profile_schema_version_after",
    ):
        check(add_sum.get(key) == summary.get(key), f"save_schema.json b20 summary {key} mismatch")
    add_tokens = add.get("tokens", [])
    check(len(add_tokens) == 39, "save_schema.json b20_token_resolution tokens count != 39")
    b08_fields = ss.get("savegame_schema", {}).get("hypothesized_transient_or_runtime_fields", [])
    check(len(b08_fields) == 39, "b08 hypothesized_transient_or_runtime_fields count changed")
    check([f.get("name") for f in b08_fields] == names, "b08 transient token names/order changed")
    for idx, (t, bf, at) in enumerate(zip(tokens, b08_fields, add_tokens)):
        check(at.get("token") == t["token"] == bf.get("name"), f"addendum token {idx + 1} name mismatch")
        si = t["schema_impact"]
        check(at.get("classification") == t["classification"] == bf["b20_resolution"].get("classification"),
              f"token {t['token']}: classification mismatch in save_schema.json")
        check(at.get("category") == t["category"] == bf["b20_resolution"].get("category"),
              f"token {t['token']}: category mismatch in save_schema.json")
        check(at.get("required_for_save_resume") == t["required_for_save_resume"] ==
              bf["b20_resolution"].get("required_for_save_resume"),
              f"token {t['token']}: required flag mismatch in save_schema.json")
        check(at.get("native_savegame_property") == t["native_savegame_property"] ==
              bf["b20_resolution"].get("native_savegame_property"),
              f"token {t['token']}: native_savegame_property mismatch in save_schema.json")
        check(at.get("schema_change") == si["change"] == bf["b20_resolution"].get("schema_change"),
              f"token {t['token']}: schema change mismatch in save_schema.json")
        check(bf["b20_resolution"].get("migration_impact") == t.get("migration_impact"),
              f"token {t['token']}: migration impact mismatch in save_schema.json")
        for key in ("cpp_field", "json_key", "existing_profile_field"):
            if key in si:
                check(at.get(key) == si[key] == bf["b20_resolution"].get(key),
                      f"token {t['token']}: {key} mismatch in save_schema.json")
        check(bf["b20_resolution"].get("evidence_ref") ==
              f"analysis/gameplay/b20_token_evidence.json#/tokens/{t['index'] - 1}",
              f"token {t['token']}: evidence_ref mismatch")
    # Additive-only guarantee: b20 addendum must not introduce b08 scanner evidence
    # objects (type in exe_ascii/exe_wide/config/utoc_asset) or _kind=field entries.
    def check_additive(node, where):
        if isinstance(node, dict):
            check(node.get("type") not in SCANNER_EVIDENCE_TYPES,
                  f"b20 addendum introduces scanner evidence type at {where}")
            check(node.get("_kind") != "field", f"b20 addendum introduces _kind=field at {where}")
            for k, v in node.items():
                check_additive(v, where + "/" + str(k))
        elif isinstance(node, list):
            for i, v in enumerate(node):
                check_additive(v, where + f"/{i}")
    check_additive(add, "b20_token_resolution")
    for i, bf in enumerate(b08_fields):
        check_additive(bf.get("b20_resolution"), f"hypothesized_transient_or_runtime_fields/{i}/b20_resolution")

    # --- 6. Documentation cross-checks --------------------------------------
    doc_save = md_save.read_text(encoding="utf-8")
    check("token-by-token evidence (39/39)" in doc_save.lower(),
          "save_schema.md missing 39-token evidence section")
    check("| # | Token | b20 classification | Native reflection (usmap) | Consumer evidence | "
          "Persistence need / schema & migration impact |" in doc_save,
          "save_schema.md token table header mismatch")
    check(re.search(r"39 total\s*[\u2014\u2013-]\s*17 required, 22 not required, 0 unknown", doc_save) is not None,
          "save_schema.md resolution counts line missing")
    table_rows = re.findall(r"^\| (\d+) \| `([^`]+)` \|", doc_save, re.M)
    check(len(table_rows) == 39, f"save_schema.md token table rows != 39 (got {len(table_rows)})")
    check([n for _, n in table_rows] == names, "save_schema.md token table names/order mismatch")
    check([int(i) for i, _ in table_rows] == list(range(1, 40)), "save_schema.md token table numbering mismatch")
    for fld in NEW_PROFILE_FIELDS:
        check(f"`{fld}`" in doc_save, f"save_schema.md missing C++ field {fld}")
        check(f"`{NEW_PROFILE_JSON_KEYS[fld]}`" in doc_save, f"save_schema.md missing JSON key {NEW_PROFILE_JSON_KEYS[fld]}")
    check("migrate_profile_v1_to_v2" in doc_save and "ProfileSaveV1Migration" in doc_save,
          "save_schema.md migration details missing")
    check("0x78fe4b0" in doc_save and "RunQualityBenchmark" in doc_save,
          "save_schema.md must document corrected 0x78fe4b0 neighbor offset")
    check("verify_b20_token_evidence.py" in doc_save, "save_schema.md missing verifier reference")
    check("B20_VERIFICATION_LINE" not in doc_save, "save_schema.md still has B20_VERIFICATION_LINE placeholder")
    check("Verification result (b20" in doc_save and
          "B20_VERIFICATION: OK tokens=39 required=17 not_required=22 unknown=0" in doc_save,
          "save_schema.md missing final b20 verification line")

    doc_ev = md_ev.read_text(encoding="utf-8")
    for needle in (
        "b20", "schemaVersion = 2", "migrate_profile_v1_to_v2", "ProfileSaveV1Migration",
        "17 required", "22 not required", "0 unknown", "b20_token_evidence.json",
    ):
        check(needle in doc_ev, f"save_schema_evidence.md missing {needle!r}")
    check("b20" in doc_ev.splitlines()[0].lower() or "b20" in doc_ev[:3000],
          "save_schema_evidence.md status/intro not updated for b20")
    check("All gameplay schemas start at `schemaVersion = 1`; codecs have no migration" not in doc_ev,
          "save_schema_evidence.md still has stale all-v1 statement")
    check("**Not persisted:** the 39 hypothesized transient/runtime tokens" not in doc_ev,
          "save_schema_evidence.md still has stale all-39-not-persisted paragraph")

    doc_p = md_persist.read_text(encoding="utf-8")
    for needle in (
        "b20", "kProfileSchemaVersion = 2", "31 host test cases / 1186 checks",
        "ProfileSaveV1Migration", "migrate_profile_v1_to_v2", "b20_token_evidence.json",
    ):
        check(needle in doc_p, f"persistence.md missing {needle!r}")
    check("Schema version 1 for each kind" not in doc_p,
          "persistence.md still has stale all-gameplay-v1 statement")
    check("Transient/runtime `BCS_SaveGame` candidates from b08 section" not in doc_p,
          "persistence.md still claims all transient candidates are not persisted")

    # --- 7. Save implementation cross-checks --------------------------------
    hpp_text = hpp.read_text(encoding="utf-8")
    cpp_text = cpp.read_text(encoding="utf-8")
    tests_text = tests.read_text(encoding="utf-8")
    check("constexpr int kProfileSchemaVersion = 2;" in hpp_text, "gameplay.hpp kProfileSchemaVersion != 2")
    check("constexpr int kChallengeSchemaVersion = 1;" in hpp_text, "challenge schema version changed")
    check("constexpr int kSystemSchemaVersion = 1;" in hpp_text, "system schema version changed")
    check("constexpr int kAchievementsSchemaVersion = 1;" in hpp_text, "achievements schema version changed")
    for fld in NEW_PROFILE_FIELDS:
        check(re.search(rf"\b{re.escape(fld)}\b", hpp_text) is not None,
              f"gameplay.hpp missing new field {fld}")
        check(f'"{NEW_PROFILE_JSON_KEYS[fld]}"' in cpp_text,
              f"gameplay.cpp missing JSON key {NEW_PROFILE_JSON_KEYS[fld]}")
    check("migrate_profile_v1_to_v2" in cpp_text and
          "bool migrate_profile_v1_to_v2(Json&" in cpp_text,
          "migrate_profile_v1_to_v2 definition missing in gameplay.cpp")
    check(re.search(r"codec\.register_migration\(\s*1\s*,", cpp_text) is not None,
          "profile codec missing register_migration(1, ...)")
    check("TEST_CASE(ProfileSaveV1Migration)" in tests_text, "ProfileSaveV1Migration test missing")
    check("MigrationFailed" in tests_text, "ProfileSaveV1Migration negative test missing")

    if errors:
        print("B20_VERIFICATION: FAILED")
        for err in errors:
            print(" -", err)
        print(f"checks={checks} errors={len(errors)}")
        return 1

    artifacts_note = "artifacts_skipped" if not artifacts_checked else "exe_offsets=47"
    mappings_note = f"mappings_classes={mappings_classes}" if args.mappings else "mappings_skipped"
    if not args.mappings:
        # Evidence still encodes the verified 11-class dump facts.
        mappings_note = "mappings_evidence=11"
    print(
        "B20_VERIFICATION: OK tokens=39 required=17 not_required=22 unknown=0 "
        f"{artifacts_note} {mappings_note} checks={checks} errors=0"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
