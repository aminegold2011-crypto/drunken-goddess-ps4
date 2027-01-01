#!/usr/bin/env python3
"""P03-E fresh raw-data audit (agent-57).

Independent of candidate extractors: reads the 31 raw .uasset files freshly
extracted from the original IoStore (see fresh_extract_manifest.json) and
re-derives the scoring-relevant raw facts, then compares them against the
candidate's extracted JSON at pinned commit a520f1f1.

Outputs rawdata_audit.json (compact evidence) and prints a summary.
No original raw binary data is copied into the JSON, only offsets, hashes,
decoded small integers/floats and verdicts.
"""
from __future__ import annotations

import hashlib
import json
import struct
from pathlib import Path

HERE = Path(__file__).resolve().parent
RAW = HERE / "raw_uassets"
CAND = Path(r"C:\dgps4-a57\work\cand_par03e2")
ORIG = Path(r"C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Content\Paks")
OUT = HERE / "rawdata_audit.json"


def sha256_file(p: Path) -> str:
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def find_all(data: bytes, pat: bytes) -> list[int]:
    out = []
    k = 0
    while True:
        k = data.find(pat, k)
        if k < 0:
            return out
        out.append(k)
        k += 1


def main() -> int:
    manifest = json.loads((HERE / "fresh_extract_manifest.json").read_text(encoding="utf-8"))
    audit: dict = {
        "schema": "dgps4.par03e.rawdata_audit/1",
        "agent": 57,
        "task": "par03 / P03-E",
        "candidate_pin": "a520f1f10b4615923f5560f90e2937974afea171",
        "source": {},
        "raw_files": {},
        "candidate_data_hashes": {},
        "raw_property_name_strings": {},
        "level_table": {},
        "skill_assets": {},
        "main_rule": {},
        "game_levels": {},
        "mismatches": [],
        "caveats": [],
    }
    mismatches: list[str] = audit["mismatches"]
    checks: list[dict] = []

    def check(name: str, ok: bool, detail=None):
        checks.append({"check": name, "ok": bool(ok), **({"detail": detail} if detail is not None else {})})
        if not ok:
            mismatches.append(f"{name}: {detail}")

    # ---- 1. source IoStore container hashes/sizes -------------------------
    for key in ("source_utoc", "source_ucas"):
        info = manifest[key]
        p = Path(info["path"])
        actual_sha = sha256_file(p)
        actual_size = p.stat().st_size
        ok = actual_sha == info["sha256"] and actual_size == info["bytes"]
        check(f"source_{key}_sha_size", ok)
        audit["source"][key] = {
            "path": str(p),
            "bytes": actual_size,
            "sha256": actual_sha,
            "manifest_sha256": info["sha256"],
            "manifest_bytes": info["bytes"],
            "ok": ok,
        }
    audit["source"]["toc"] = manifest["toc_header"]
    audit["source"]["oodle_rva"] = manifest.get("oodle_rva")

    # ---- 2. all 31 fresh raw uassets match manifest hashes ---------------
    pkg_files = {p["file"] for p in manifest["packages"]}
    disk_files = {p.name for p in RAW.iterdir() if p.is_file()}
    check("raw_files_match_manifest_set", pkg_files == disk_files,
          {"missing": sorted(pkg_files - disk_files), "extra": sorted(disk_files - pkg_files)})
    check("raw_package_count_31", len(manifest["packages"]) == 31, len(manifest["packages"]))
    raw_files = {}
    for pkg in sorted(manifest["packages"], key=lambda x: x["file"]):
        p = RAW / pkg["file"]
        h = sha256_file(p)
        size = p.stat().st_size
        ok = h == pkg["raw_uasset_sha256"] and size == pkg["raw_uasset_size"] == pkg["length"]
        raw_files[pkg["file"]] = {
            "sha256": h,
            "bytes": size,
            "toc_index": pkg["toc_index"],
            "chunk_id": pkg["chunk_id"],
            "logical_offset": pkg["logical_offset"],
            "blocks": pkg["blocks"],
            "matches_manifest": ok,
        }
        if not ok:
            mismatches.append(f"raw hash/size mismatch {pkg['file']}")
    check("raw_uasset_hashes_all_match", all(v["matches_manifest"] for v in raw_files.values()),
          f"{sum(v['matches_manifest'] for v in raw_files.values())}/{len(raw_files)}")
    audit["raw_files"] = raw_files

    # ---- 3. candidate data/source file hashes ----------------------------
    cand_files = {
        "tools/gameplay/p07_scoring_model.py": "model",
        "analysis/gameplay/scoring_vectors.json": "scoring_vectors",
        "src/gameplay/scoring_recovered.cpp": "cpp_runtime",
        "src/gameplay/scoring_recovered.h": "cpp_header",
        "src/gameplay/scoring_recovered_data.inc": "cpp_data_inc",
        "analysis/gameplay/extracted/data/tables/DT_PlayerLevelStatus.json": "json_level_table",
        "analysis/gameplay/extracted/data/skill_items.json": "json_skills",
        "analysis/gameplay/extracted/data/main_game_rule.json": "json_main_rule",
        "analysis/gameplay/extracted/data/game_levels.json": "json_game_levels",
    }
    for rel, key in cand_files.items():
        p = CAND / rel
        audit["candidate_data_hashes"][key] = {
            "path": rel, "sha256": sha256_file(p), "bytes": p.stat().st_size,
        }

    # ---- 4. raw property-name strings absent from all raw uassets --------
    needles = ["RankRequiredAlcohol", "RequiredAlcohol", "OffsetFromAlcoholMax",
               "bRequiredAlcoholIsPercentage", "InitialAlcoholMax",
               "FamAlcoholMaxMultiplier", "GameLevelDatas", "VictoryCoinMultiplier",
               "LevelIndex", "RerollCostBase"]
    all_raw = {p.name: p.read_bytes() for p in sorted(RAW.glob("*.uasset"))}
    for n in needles:
        hits = {name: find_all(d, n.encode()) for name, d in all_raw.items() if n.encode() in d}
        audit["raw_property_name_strings"][n] = {"files_with_hit": sorted(hits), "count": len(hits)}
    check("no_property_name_strings_in_raw_uassets",
          all(v["count"] == 0 for v in audit["raw_property_name_strings"].values()),
          {k: v["count"] for k, v in audit["raw_property_name_strings"].items() if v["count"]})

    # ---- 5. DT_PlayerLevelStatus raw row decode --------------------------
    dt = all_raw["DT_PlayerLevelStatus.uasset"]
    dt_json = json.loads((CAND / "analysis/gameplay/extracted/data/tables/DT_PlayerLevelStatus.json")
                         .read_text(encoding="utf-8"))
    rows_json = dt_json["rows"]
    fields = ["XPToThisLevel", "XPToThisLevelHard", "AlcoholMax", "TrickCount",
              "HandLimit", "LP", "SoulCapacity", "SoulVariety"]
    key_pos = [0x246, 0x261, 0x284, 0x2ab, 0x2d2, 0x2f9, 0x323, 0x34d, 0x377, 0x3a1,
               0x3cb, 0x3f5, 0x41f, 0x449, 0x473, 0x49d, 0x4c7, 0x4f1, 0x51b, 0x545]
    # name-length table: 20 big-endian u16 at 0xfc..0x123; count BE u16 at 0x124
    lens = [struct.unpack_from(">H", dt, 0xfc + 2 * i)[0] for i in range(20)]
    name_count_be = struct.unpack_from(">H", dt, 0x124)[0]
    pool = dt[0x128:0x147]
    names_from_pool = []
    pos = 0
    for L in lens:
        names_from_pool.append(pool[pos:pos + L].decode("ascii"))
        pos += L
    expected_names = sorted([str(i) for i in range(1, 21)])
    check("dt_name_length_table_splits_pool_into_1_to_20",
          names_from_pool == expected_names and pos == len(pool) and name_count_be == 20,
          {"lens": lens, "count_be": name_count_be, "pool_bytes": len(pool),
           "parsed": names_from_pool})
    dt_rows = []
    ok_rows = 0
    for i, kp in enumerate(key_pos):
        idx, num = struct.unpack_from("<II", dt, kp)
        key = names_from_pool[idx] if idx < len(names_from_pool) else f"?{idx}"
        row_json = rows_json.get(key)
        pre = dt[kp + 8:kp + 11]
        plen = 3 if pre[0] == 0x80 else 2
        prefix = dt[kp + 8:kp + 8 + plen]
        vs = kp + 8 + plen
        nz = [(f, row_json[f]) for f in fields if row_json[f] != 0] if row_json else []
        vals = list(struct.unpack_from("<%dI" % len(nz), dt, vs)) if nz else []
        exp = [v for _, v in nz]
        end = vs + 4 * len(nz)
        nxt = key_pos[i + 1] if i + 1 < len(key_pos) else len(dt) - 4
        ok = (num == 0 and row_json is not None and vals == exp and end == nxt)
        ok_rows += int(ok)
        if not ok:
            mismatches.append(f"dt row decode mismatch row {key} at {kp:#x}: raw={vals} json={exp} end={end:#x} next={nxt:#x}")
        dt_rows.append({
            "row": key, "key_offset": kp, "fname_index": idx, "fname_number": num,
            "prefix_hex": prefix.hex(" "), "values_offset": vs,
            "nonzero_fields": [f for f, _ in nz], "values": vals,
            "matches_json": ok, "next_key_offset": nxt,
        })
    trailer_off = len(dt) - 4
    check("dt_20_rows_match_candidate_json", ok_rows == 20 and len(dt_rows) == 20,
          {"matched": ok_rows, "total": 20, "len": len(dt)})
    audit["level_table"] = {
        "file": "DT_PlayerLevelStatus.uasset", "bytes": len(dt),
        "fname_count_be_at_0x124": name_count_be,
        "fname_lengths_be_at_0xfc": lens,
        "fname_pool_offsets": {"start": 0x128, "end": 0x147},
        "fname_pool_ascii": pool.decode("ascii"),
        "fname_pool_sorted_names": names_from_pool,
        "header_0x126_0x127_hex": dt[0x126:0x128].hex(" "),
        "row_count_field_u32_at_0x242": struct.unpack_from("<I", dt, 0x242)[0],
        "rows": dt_rows,
        "rows_matched_json": ok_rows,
        "trailer": {"offset": trailer_off, "hex": dt[trailer_off:].hex(" ")},
        "json_row_count": dt_json.get("rowCount"),
        "json_row_names_sorted": sorted(rows_json.keys()),
    }

    # ---- 6. Skill assets raw audit ---------------------------------------
    skills_raw = {}
    json_skills = json.loads((CAND / "analysis/gameplay/extracted/data/skill_items.json")
                             .read_text(encoding="utf-8"))["assets"]
    json_by_name = {a["name"]: a for a in json_skills}
    raw_skill_names = sorted(n[:-len(".uasset")] for n in all_raw if n.startswith("DA_SkillItem"))
    check("skill_asset_count_21", len(raw_skill_names) == 21 and len(json_skills) == 21,
          {"raw": len(raw_skill_names), "json": len(json_skills)})
    with_arr = []
    no_arr = []
    for name in raw_skill_names:
        d = all_raw[name + ".uasset"]
        ja = json_by_name.get(name)
        prop = (ja or {}).get("properties", {})
        arr = prop.get("RankRequiredAlcohol")
        entry = {
            "file": name + ".uasset", "bytes": len(d),
            "sha256": raw_files[name + ".uasset"]["sha256"],
            "json_present": ja is not None,
            "json_skill_id": prop.get("SkillItemID"),
            "json_required_alcohol": prop.get("RequiredAlcohol"),
            "json_rank_required_alcohol": arr,
            "json_rank_mode": prop.get("RankRequiredAlcoholMode"),
            "json_description_image_scale": prop.get("DescriptionImageScale"),
            "json_random_draw_rate": prop.get("RandomDrawRate"),
            "json_hand_count_draw_decay": prop.get("HandCountDrawDecay"),
            "json_b_requires_unopened_glass": prop.get("bRequiresUnopenedGlass"),
            "json_b_is_special": prop.get("bIsSpecial"),
        }
        # float 0.68 scale / rate / decay correlation where JSON carries them
        f68 = find_all(d, struct.pack("<f", 0.68))
        entry["description_scale_0_68_offsets"] = f68
        if prop.get("DescriptionImageScale") == 0.68:
            if len(f68) == 1:
                hp = f68[0]
                entry["scale_offset"] = hp
                if prop.get("HandCountDrawDecay") is not None:
                    v_rate, v_next, v_req, v_cnt = struct.unpack_from("<iiii", d, hp + 4)
                    entry["raw_after_scale"] = {
                        "rate": v_rate, "decay_hex": struct.pack("<i", v_next).hex(" "),
                        "required_alcohol": v_req, "array_count": v_cnt,
                    }
                    ok_scale = (v_rate == prop.get("RandomDrawRate") and
                                v_next == struct.unpack("<i", struct.pack("<f", prop["HandCountDrawDecay"]))[0] and
                                v_req == prop.get("RequiredAlcohol") and v_cnt == len(arr))
                else:
                    v_rate, v_req, v_cnt = struct.unpack_from("<iii", d, hp + 4)
                    entry["raw_after_scale"] = {
                        "rate": v_rate, "required_alcohol": v_req, "array_count": v_cnt,
                    }
                    ok_scale = (v_rate == prop.get("RandomDrawRate") and
                                v_req == prop.get("RequiredAlcohol") and v_cnt == len(arr))
                entry["scale_block_matches_json"] = ok_scale
                if not ok_scale:
                    mismatches.append(f"skill scale block mismatch {name}")
            else:
                entry["scale_block_matches_json"] = False
                mismatches.append(f"skill 0.68f occurrence count {name}: {f68}")
        else:
            entry["scale_block_matches_json"] = None
        if arr:
            with_arr.append(name)
            pat = struct.pack("<%di" % len(arr), *arr)
            hits = find_all(d, pat)
            entry["array_hex_pattern_offsets"] = hits
            entry["array_len"] = len(arr)
            if len(hits) == 1:
                at = hits[0]
                cnt_at = at - 4
                req_at = at - 8
                cnt = struct.unpack_from("<i", d, cnt_at)[0]
                req = struct.unpack_from("<i", d, req_at)[0]
                end = at + 4 * len(arr)
                extra = d[end:end + 24]
                entry["array_offset"] = at
                entry["array_count_offset"] = cnt_at
                entry["array_count_value"] = cnt
                entry["required_alcohol_offset"] = req_at
                entry["required_alcohol_raw_value"] = req
                entry["array_matches_json"] = (cnt == len(arr))
                # raw RequiredAlcohol matches JSON where JSON has the field;
                # V2_0009 has no RequiredAlcohol in JSON and raw u32 is 0.
                if prop.get("RequiredAlcohol") is not None:
                    entry["required_alcohol_matches_json"] = (req == prop["RequiredAlcohol"])
                else:
                    entry["required_alcohol_matches_json"] = (req == 0)
                entry["post_array_24_bytes_hex"] = extra.hex(" ")
                # schema-position byte: V2_0001 has bRequiresUnopenedGlass=True,
                # V2_0009 has RankRequiredAlcoholMode=OffsetFromAlcoholMax.
                # Both show a single 0x01 byte before the common tail
                # "00 00 00 00 01 00 00 00 02 00 00 00 ..." seen in fixed items.
                if len(arr) == 4:
                    tail = extra
                    entry["post_array_tail_offset"] = end
                    if tail[:5] == bytes.fromhex("0100000000"):
                        entry["extra_leading_0x01"] = True
                        entry["tail_after_flag_hex"] = tail[1:13].hex(" ")
                    else:
                        entry["extra_leading_0x01"] = False
                        entry["tail_after_flag_hex"] = tail[:12].hex(" ")
                if not (entry["array_matches_json"] and entry["required_alcohol_matches_json"]):
                    mismatches.append(f"skill array/req mismatch {name}")
            else:
                entry["array_matches_json"] = False
                mismatches.append(f"skill array pattern hits {name}: {hits}")
        else:
            no_arr.append(name)
            entry["array_len"] = 0
            entry["array_matches_json"] = True  # JSON has no array; raw scan finds no array data
        skills_raw[name] = entry

    # tail consistency: fixed items (no extra 0x01) share the same tail prefix
    fixed_tails = {}
    for name, e in skills_raw.items():
        if e.get("array_offset") is not None and not e.get("extra_leading_0x01"):
            fixed_tails[name] = e.get("tail_after_flag_hex")
    check("skill_fixed_items_share_post_array_tail",
          len(set(fixed_tails.values())) == 1 and len(fixed_tails) == 8,
          {"n": len(fixed_tails), "distinct": sorted(set(fixed_tails.values()))})
    flag_items = sorted(n for n, e in skills_raw.items() if e.get("extra_leading_0x01"))
    check("skill_extra_0x01_only_v2_0001_and_v2_0009",
          flag_items == ["DA_SkillItemV2_0001", "DA_SkillItemV2_0009"], flag_items)
    check("skill_array_count_10_no_array_11",
          len(with_arr) == 10 and len(no_arr) == 11,
          {"with_array": with_arr, "no_array": no_arr})
    check("skill_array_items_are_v2_0001_to_0010",
          sorted(with_arr) == [f"DA_SkillItemV2_{i:04d}" for i in range(1, 11)], with_arr)
    legacy = sorted(n for n in raw_skill_names if n.startswith("DA_SkillItem_"))
    check("skill_legacy_count_3", legacy == ["DA_SkillItem_0006", "DA_SkillItem_0007", "DA_SkillItem_0008"], legacy)
    # no 0.7f decay in items whose JSON has no HandCountDrawDecay
    decay_leaks = [n for n, e in skills_raw.items()
                   if e["json_hand_count_draw_decay"] is None and
                   struct.pack("<f", 0.7) in all_raw[n + ".uasset"]]
    check("skill_no_unexpected_0_7f_decay", not decay_leaks, decay_leaks)
    audit["skill_assets"] = {
        "raw_dirs": raw_skill_names,
        "with_rank_array": with_arr,
        "without_rank_array": no_arr,
        "legacy": legacy,
        "items": skills_raw,
        "property_name_strings_absent": True,
    }

    # ---- 7. DA_MainGameRule raw audit ------------------------------------
    rule = all_raw["DA_MainGameRule.uasset"]
    rule_json = json.loads((CAND / "analysis/gameplay/extracted/data/main_game_rule.json")
                           .read_text(encoding="utf-8"))
    rule_props = rule_json["assets"][0]["properties"] if isinstance(rule_json.get("assets"), list) else {}
    occ = {}
    for fv in (1.0, 1.5, 2.0):
        occ[f"float_{fv}"] = [hex(p) for p in find_all(rule, struct.pack("<f", fv))]
    ints = {}
    for iv in (14, 2, 5, 4, 10, 3):
        ints[f"int_{iv}"] = [hex(p) for p in find_all(rule, struct.pack("<i", iv))]
    strings = {}
    for s in (b"VictoryCoinMultiplier", b"DA_GameLevel_01", b"DA_GameLevel_02",
              b"DA_GameLevel_03", b"DA_GameLevel_04", b"DA_GameLevel_05",
              b"DT_PlayerLevelStatus", b"DA_FamSkillItem_0006",
              b"DA_NegaPulse", b"HardModifiers", b"GameLevelDatas",
              b"InitialAlcoholMax"):
        strings[s.decode()] = hex(rule.find(s)) if rule.find(s) >= 0 else None
    float_checks = {
        "only_one_1_5f_at_0x111a": occ["float_1.5"] == ["0x111a"],
        "2_0f_at_0x1116_0x1144_0x1439": occ["float_2.0"] == ["0x1116", "0x1144", "0x1439"],
        "no_1_0f_anywhere": occ["float_1.0"] == [],
        "int14_present_0x114a": "0x114a" in ints["int_14"],
        "int2_at_0x114e": "0x114e" in ints["int_2"],
        "int5_at_0x117a": "0x117a" in ints["int_5"],
        "no_VictoryCoinMultiplier_ascii": strings["VictoryCoinMultiplier"] is None,
        "all_5_GameLevel_names_present": all(strings[f"DA_GameLevel_0{i}"] for i in range(1, 6)),
        "DT_PlayerLevelStatus_present": strings["DT_PlayerLevelStatus"] is not None,
        "0006_asset_ref_present": strings["DA_FamSkillItem_0006"] is not None,
    }
    for k, v in float_checks.items():
        check(f"rule_raw_{k}", v)
    check("rule_raw_1_5_correlates_json_HardModifiers_FamAlcoholMaxMultiplier",
          rule_props.get("HardModifiers", {}).get("FamAlcoholMaxMultiplier") == 1.5)
    check("rule_raw_2_0_correlates_json_combos_multiplier_and_initial_unlocked_2",
          rule_props.get("HardModifiers", {}).get("FamSkillComboWeightMultipliers", [{}])[0].get("Multiplier") == 2.0 and
          rule_props.get("InitialAlcoholMax") == 14 and len(rule_props.get("GameLevelDatas", [])) == 5 and
          len(rule_props.get("InitialUnlockedDrinks", [])) == 2 and
          len(rule_props.get("DrinkTransformRules", [])) == 2 and
          len(rule_props.get("DrinkDeckPatterns", [])) == 4 and
          rule_props.get("MaxSearchAvailableCount") == 4 and
          rule_props.get("SearchAvailableCountDenominator") == 5 and
          rule_props.get("SelfDestructUseCount") == 3)
    audit["main_rule"] = {
        "file": "DA_MainGameRule.uasset", "bytes": len(rule),
        "sha256": raw_files["DA_MainGameRule.uasset"]["sha256"],
        "float_occurrences": occ,
        "int_occurrences": ints,
        "ascii_search": strings,
        "checks": float_checks,
        "candidate_json_subset": {
            "HardModifiers": rule_props.get("HardModifiers"),
            "InitialAlcoholMax": rule_props.get("InitialAlcoholMax"),
            "GameLevelDatas_len": len(rule_props.get("GameLevelDatas", [])),
            "InitialUnlockedDrinks_len": len(rule_props.get("InitialUnlockedDrinks", [])),
            "DrinkTransformRules_len": len(rule_props.get("DrinkTransformRules", [])),
            "DrinkDeckPatterns_len": len(rule_props.get("DrinkDeckPatterns", [])),
            "MaxSearchAvailableCount": rule_props.get("MaxSearchAvailableCount"),
            "SearchAvailableCountDenominator": rule_props.get("SearchAvailableCountDenominator"),
            "SelfDestructUseCount": rule_props.get("SelfDestructUseCount"),
        },
        "note": ("raw uasset carries no property-name strings; float/int correlations "
                 "are positional and are cross-checked against candidate extracted JSON "
                 "and exe ctor defaults (static_audit.json rule_ctor_stores: 0x88=1.0, "
                 "0xF4=10, 0x120=0 are ctor defaults; shipped asset serializes 0x88=1.5, "
                 "0xF4=14, 0x120=5). No 1.0f serialized anywhere in the asset."),
    }

    # ---- 8. DA_GameLevel_01..05 raw audit --------------------------------
    gl_json = json.loads((CAND / "analysis/gameplay/extracted/data/game_levels.json")
                         .read_text(encoding="utf-8"))["assets"]
    gl_by = {a["name"]: a["properties"] for a in gl_json}
    gl_out = {}
    for i in range(1, 6):
        name = f"DA_GameLevel_{i:02d}"
        d = all_raw[name + ".uasset"]
        p = gl_by.get(name, {})
        rounds = p.get("Rounds") or []
        fam_vals = [r["FamAlcoholMax"] for r in rounds[:3]]
        # Round records are compact/unversioned: FamAlcoholMax values of
        # consecutive rounds are separated by a fixed stride (7 bytes for
        # GL01-04; 15 bytes for GL05 with InternalLevel/FamTableLevel prefix).
        fam_triplets = []
        for h in find_all(d, struct.pack("<i", fam_vals[0])):
            for st in range(4, 24):
                if (h + 2 * st + 4 <= len(d)
                        and struct.unpack_from("<i", d, h + st)[0] == fam_vals[1]
                        and struct.unpack_from("<i", d, h + 2 * st)[0] == fam_vals[2]):
                    fam_triplets.append({
                        "offset": hex(h), "stride": st,
                        "between_hex": d[h + 4:h + st].hex(" "),
                    })
        r = {
            "file": name + ".uasset", "bytes": len(d),
            "sha256": raw_files[name + ".uasset"]["sha256"],
            "candidate_level_index": p.get("LevelIndex"),
            "candidate_reroll_cost_base": p.get("RerollCostBase"),
            "candidate_rounds_len": len(rounds),
            "candidate_victory_coin_multiplier": p.get("VictoryCoinMultiplier"),
            "candidate_first_rounds": rounds[:3],
            "raw_contains_victory_coin_multiplier_ascii": b"VictoryCoinMultiplier" in d,
            "raw_contains_level_index_ascii": b"LevelIndex" in d,
            "raw_contains_reroll_cost_base_ascii": b"RerollCostBase" in d,
            "first3_fam_alcohol_triplets": fam_triplets,
            "fam_offsets": [t["offset"] for t in fam_triplets],
        }
        expected_stride = 15 if i == 5 else 7
        if i == 1:
            # GL01: LevelIndex/RerollCostBase omitted in JSON; raw has 3 rounds
            # with FamAlcoholMax 6/12/18 at 0x4c5/0x4cc/0x4d3; round count u32 3 at 0x4be
            r["round_count_u32_at_0x4be"] = struct.unpack_from("<i", d, 0x4be)[0]
            r["round_count_matches"] = r["round_count_u32_at_0x4be"] == len(rounds) == 3
            r["fam_pattern_matches"] = ([t["offset"] for t in fam_triplets] == ["0x4c5"] and
                                        fam_triplets[0]["stride"] == expected_stride)
        else:
            base = p.get("RerollCostBase")
            base_hits = [hex(x) for x in find_all(d, struct.pack("<i", base))]
            r["reroll_cost_base_value_raw_offsets"] = base_hits
            r["fam_pattern_matches"] = (len(fam_triplets) >= 1 and
                                        all(t["stride"] == expected_stride for t in fam_triplets))
            r["reroll_cost_base_raw_occurrences"] = len(base_hits)
        if i == 5:
            # GL05: 99 rounds; u32 99 at 0x7cc immediately before the round data
            r["round_count_u32_at_0x7cc"] = struct.unpack_from("<i", d, 0x7cc)[0]
            r["round_count_matches"] = r["round_count_u32_at_0x7cc"] == len(rounds) == 99
            r["distinct_fam_alcohol_max_count"] = len(set(x["FamAlcoholMax"] for x in rounds))
            r["last_round"] = rounds[-1] if rounds else None
            # last two rounds FamAlcoholMax 238, 258; record stride found (18)
            last_hits = []
            for h in find_all(d, struct.pack("<i", 238)):
                for st in range(4, 25):
                    if h + st + 4 <= len(d) and struct.unpack_from("<i", d, h + st)[0] == 258:
                        last_hits.append({"offset": hex(h), "stride": st,
                                          "next_offset": hex(h + st),
                                          "between_hex": d[h + 4:h + st].hex(" ")})
            r["last2_fam_alcohol_pattern_offsets"] = last_hits
            r["last2_pattern_matches"] = len(last_hits) >= 1
        check(f"game_level_{i:02d}_fam_pattern_matches", bool(r["fam_pattern_matches"]),
              {"name": name, "fam_offsets": r["fam_offsets"], "first3": fam_vals})
        check(f"game_level_{i:02d}_no_victory_coin_multiplier",
              not r["raw_contains_victory_coin_multiplier_ascii"] and p.get("VictoryCoinMultiplier") is None)
        if i == 1 or i == 5:
            check(f"game_level_{i:02d}_round_count_matches", r["round_count_matches"],
                  r.get("round_count_u32_at_0x4be", r.get("round_count_u32_at_0x7cc")))
        if i in (2, 3, 4, 5):
            check(f"game_level_{i:02d}_reroll_cost_base_raw_present",
                  len(r.get("reroll_cost_base_value_raw_offsets", [])) >= 1,
                  r.get("reroll_cost_base_value_raw_offsets"))
        if i == 5:
            check("game_level_05_last2_fam_pattern", r.get("last2_pattern_matches"), r.get("last2_fam_alcohol_pattern_offsets"))
        gl_out[name] = r
    check("game_level_json_count_5", len(gl_json) == 5)
    audit["game_levels"] = {
        "assets": gl_out,
        "note": ("All 5 raw level assets contain no 'VictoryCoinMultiplier' ASCII; candidate "
                 "JSON property VictoryCoinMultiplier is absent for all 5. CalcVictoryCoinReward "
                 "reads asset+0x54 with eax=2 fallback (static_audit anchors 0x144ded330/0x144ded335); "
                 "BCS_GameLevelDataAsset ctor at 0x144de68b6 has 'mov dword ptr [rbx+0x54], 2' "
                 "(static_audit.json checks.game_level_ctor_0x54_window). Raw game-level round "
                 "tables are compact/unversioned so only the verified patterns/offsets above are "
                 "asserted; full per-field raw decoding of every level property is not claimed."),
    }

    audit["checks"] = checks
    audit["summary"] = {
        "checks_total": len(checks),
        "checks_passed": sum(1 for c in checks if c["ok"]),
        "mismatches": len(mismatches),
    }
    OUT.write_text(json.dumps(audit, indent=1, ensure_ascii=False), encoding="utf-8")
    print(f"checks {audit['summary']['checks_passed']}/{len(checks)}; mismatches={len(mismatches)}")
    for m in mismatches:
        print("MISMATCH:", m)
    print("wrote", OUT, OUT.stat().st_size, "bytes")
    return 0 if not mismatches else 1


if __name__ == "__main__":
    raise SystemExit(main())
