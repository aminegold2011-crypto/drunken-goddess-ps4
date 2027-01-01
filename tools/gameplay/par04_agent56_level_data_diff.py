#!/usr/bin/env python3
"""par04 agent-56: diff level-data generator outputs against original cooked data.

Reads a candidate repository tree (--repo, e.g. a worktree at the audited p95
candidate) and compares:
  * analysis/gameplay/extracted/data/game_levels.json (original cooked export)
  * analysis/gameplay/fam_runtime_recovered.json      (p08 dossier defaults)
  * src/gameplay/p16_agent12_fam_levels_data.inc      (generated session decks)
  * src/gameplay/fam_skill_runtime_data.inc           (generated p08 runtime levels)
  * data/gameplay/levels.json                         (compiled gameplay dataset)

Stdlib only, deterministic JSON. Exit 0 iff every compared field matches.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import struct
import sys
from pathlib import Path
from typing import Any

RAW_REL = "analysis/gameplay/extracted/data/game_levels.json"
DOSSIER_REL = "analysis/gameplay/fam_runtime_recovered.json"
INC_REL = "src/gameplay/p16_agent12_fam_levels_data.inc"
RUNTIME_INC_REL = "src/gameplay/fam_skill_runtime_data.inc"
LEVELS_REL = "data/gameplay/levels.json"
INDEX_REL = "data/gameplay/index.json"

RAW_SHA256 = "d832d43a6ab688ceb538ecfe373c031c0de91a09dcf0be8ca9e6f120937bb705"
DOSSIER_SHA256 = "cd39ced13bc5c26ed248797dcca064a42fcd7532c30b2a8f3abff810648f34e8"

# Original exe UEnum EBCS_FamSkillWeightScaling table (VA 0x1478ea2c8):
#   None=0, FamAlcoholRatio=1, FamAlcoholHalfDouble=2.
WEIGHT_SCALING = {
    "EBCS_FamSkillWeightScaling::None": 0,
    "EBCS_FamSkillWeightScaling::FamAlcoholHalfDouble": 2,
}


def sha256_hex(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def f32_bits(value: float) -> int:
    return struct.unpack("<I", struct.pack("<f", float(value)))[0]


def asset_id(asset: str) -> int:
    return int(re.search(r"(\d+)$", asset.rsplit("/", 1)[-1]).group(1))


def parse_include(text: str) -> list[dict[str, Any]]:
    blocks = re.split(r"CookedFamLevel\{", text)[1:]
    levels = []
    for block in blocks:
        level = {
            "name": re.search(r'/\*name=\*/"([^"]+)"', block).group(1),
            "level_index": int(re.search(r"/\*level_index=\*/(\d+)", block).group(1)),
            "chance": float(re.search(r"/\*fam_skill_combo_base_chance=\*/([0-9.eE+\-]+)", block).group(1)),
            "pair_pct": int(re.search(r"/\*random_fam_skill_pair_cost_percent=\*/(\d+)", block).group(1)),
            "items": [
                (int(a), float(w), int(s), int(c))
                for a, w, s, c in re.findall(
                    r"CookedFamLevelItem\{(\d+), ([0-9.eE+\-]+)f, (\d+), (-?\d+)\}", block)
            ],
            "combos": [
                (rp == "true", int(a), int(p), float(w), int(s), int(c))
                for rp, a, p, w, s, c in re.findall(
                    r"CookedFamLevelCombo\{(true|false), (\d+), (\d+), ([0-9.eE+\-]+)f, (\d+), (-?\d+)\}",
                    block)
            ],
        }
        levels.append(level)
    return levels


def parse_runtime_include(text: str) -> list[dict[str, Any]]:
    start = text.index("recovered_game_levels()")
    blocks = re.split(r"RecoveredGameLevel\{", text[start:])[1:]
    levels = []
    for block in blocks:
        levels.append({
            "name": re.search(r'/\*name=\*/"([^"]+)"', block).group(1),
            "level_index": int(re.search(r"/\*level_index=\*/(\d+)", block).group(1)),
            "reroll_cost_base": int(re.search(r"/\*reroll_cost_base=\*/(\d+)", block).group(1)),
            "chance": float(re.search(r"/\*fam_skill_combo_base_chance=\*/([0-9.eE+\-]+)", block).group(1)),
            "item_ids": [int(x) for x in re.search(r"/\*fam_skill_item_ids=\*/\{([^}]*)\}", block).group(1).split(",") if x.strip()],
            "combos_count": int(re.search(r"/\*fam_skill_combos_count=\*/(\d+)", block).group(1)),
            "random_pair_combos": int(re.search(r"/\*random_pair_combos=\*/(\d+)", block).group(1)),
            "pair_pct": int(re.search(r"/\*random_fam_skill_pair_cost_percent=\*/(\d+)", block).group(1)),
            "rounds": [
                tuple(int(v) for v in row)
                for row in re.findall(r"RecoveredGameLevelRound\{(-?\d+), (-?\d+), (-?\d+), (-?\d+)\}", block)
            ],
        })
    return levels


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--repo", type=Path, default=Path(__file__).resolve().parents[2])
    parser.add_argument("--json-out", type=Path, default=None)
    args = parser.parse_args(argv)
    repo = args.repo.resolve()

    files = {}
    blobs = {}
    for key, rel in [
        ("raw_game_levels", RAW_REL), ("dossier", DOSSIER_REL), ("include", INC_REL),
        ("runtime_include", RUNTIME_INC_REL), ("levels_json", LEVELS_REL),
    ]:
        data = (repo / rel).read_bytes()
        blobs[key] = data
        files[key] = {"path": rel, "bytes": len(data), "sha256": sha256_hex(data)}

    mismatches: list[str] = []
    if files["raw_game_levels"]["sha256"] != RAW_SHA256:
        mismatches.append(f"{RAW_REL}: sha256 {files['raw_game_levels']['sha256']} != pinned {RAW_SHA256}")
    if files["dossier"]["sha256"] != DOSSIER_SHA256:
        mismatches.append(f"{DOSSIER_REL}: sha256 {files['dossier']['sha256']} != pinned {DOSSIER_SHA256}")

    raw = json.loads(blobs["raw_game_levels"].decode("utf-8"))
    dossier = json.loads(blobs["dossier"].decode("utf-8"))
    inc = parse_include(blobs["include"].decode("utf-8"))
    runtime = parse_runtime_include(blobs["runtime_include"].decode("utf-8"))
    levels_doc = json.loads(blobs["levels_json"].decode("utf-8"))

    raw_by_name = {asset["name"]: asset for asset in raw["assets"]}
    dossier_by_name = {entry["name"]: entry for entry in dossier["data_evidence"]["game_levels"]}
    raw_names = [asset["name"] for asset in raw["assets"]]

    include_mismatches: list[str] = []
    levels_mismatches: list[str] = []
    runtime_mismatches: list[str] = []
    defaults: list[str] = []
    per_level = []
    total_items = total_combos = total_random = total_rounds = override_rounds = 0
    scaling_counts: dict[str, int] = {}

    if len(inc) != len(raw_names):
        include_mismatches.append(f"include level count {len(inc)} != raw {len(raw_names)}")
    if len(runtime) != len(raw_names):
        runtime_mismatches.append(f"runtime include level count {len(runtime)} != raw {len(raw_names)}")

    for level in inc:
        name = level["name"]
        if name not in raw_by_name or name not in dossier_by_name:
            include_mismatches.append(f"{name}: unknown level")
            continue
        props = raw_by_name[name]["properties"]
        dos = dossier_by_name[name]

        def pick(field: str, dossier_key: str):
            if props.get(field) is not None:
                return props[field]
            defaults.append(f"{name}.{field}<-dossier")
            return dos[dossier_key]

        li = pick("LevelIndex", "level_index")
        rb = pick("RerollCostBase", "reroll_cost_base")
        chance = pick("FamSkillComboBaseChance", "fam_skill_combo_base_chance")
        pair = pick("RandomFamSkillPairCostPercent", "random_fam_skill_pair_cost_percent")
        if level["level_index"] != int(li):
            include_mismatches.append(f"{name}: level_index {level['level_index']} != {li}")
        if abs(level["chance"] - float(chance)) > 1e-12:
            include_mismatches.append(f"{name}: chance {level['chance']} != {chance}")
        if level["pair_pct"] != int(pair):
            include_mismatches.append(f"{name}: pair_pct {level['pair_pct']} != {pair}")

        raw_items = props.get("FamSkillItems", [])
        raw_ids = [asset_id(e["SkillItem"]["asset"]) for e in raw_items]
        if raw_ids != list(dos["fam_skill_item_ids"]):
            include_mismatches.append(f"{name}: raw item ids != dossier fam_skill_item_ids")
        if len(level["items"]) != len(raw_items):
            include_mismatches.append(f"{name}: item count {len(level['items'])} != raw {len(raw_items)}")
        for i, (raw_item, gen) in enumerate(zip(raw_items, level["items"])):
            scaling_name = raw_item.get("WeightScaling")
            scaling_counts[scaling_name] = scaling_counts.get(scaling_name, 0) + 1
            expected = (
                asset_id(raw_item["SkillItem"]["asset"]),
                f32_bits(raw_item["Weight"]),
                WEIGHT_SCALING.get(scaling_name),
                int(raw_item["ChangeCost"]),
            )
            got = (gen[0], f32_bits(gen[1]), gen[2], gen[3])
            if expected != got:
                include_mismatches.append(f"{name}: item {i} raw={expected} include={got}")

        raw_combos = props.get("FamSkillCombos", [])
        if len(raw_combos) != int(dos["fam_skill_combos_count"]):
            include_mismatches.append(f"{name}: raw combo count != dossier fam_skill_combos_count")
        random_pairs = sum(1 for c in raw_combos if c.get("bRandomPair"))
        if random_pairs != int(dos["random_pair_combos"]):
            include_mismatches.append(f"{name}: raw random pair count != dossier random_pair_combos")
        if len(level["combos"]) != len(raw_combos):
            include_mismatches.append(f"{name}: combo count {len(level['combos'])} != raw {len(raw_combos)}")
        for i, (raw_combo, gen) in enumerate(zip(raw_combos, level["combos"])):
            scaling_name = raw_combo.get("WeightScaling")
            scaling_counts[scaling_name] = scaling_counts.get(scaling_name, 0) + 1
            item = raw_combo.get("SkillItem")
            partner = raw_combo.get("PartnerSkillItem")
            expected = (
                bool(raw_combo.get("bRandomPair", False)),
                0 if item is None else asset_id(item["asset"]),
                0 if partner is None else asset_id(partner["asset"]),
                f32_bits(raw_combo["Weight"]),
                WEIGHT_SCALING.get(scaling_name),
                int(raw_combo["ChangeCost"]),
            )
            got = (gen[0], gen[1], gen[2], f32_bits(gen[3]), gen[4], gen[5])
            if expected != got:
                include_mismatches.append(f"{name}: combo {i} raw={expected} include={got}")

        total_items += len(raw_items)
        total_combos += len(raw_combos)
        total_random += random_pairs
        total_rounds += len(props["Rounds"])
        override_rounds += sum(1 for r in props["Rounds"] if int(r["RerollCostBaseOverride"]) != 0)
        per_level.append({
            "name": name, "order": len(per_level) + 1, "items": len(raw_items),
            "combos": len(raw_combos), "random_pairs": random_pairs,
            "rounds": len(props["Rounds"]), "chance": float(chance),
            "pair_pct": int(pair), "level_index": int(li), "reroll_cost_base": int(rb),
        })

    # Runtime recovered levels include (fam_skill_runtime_data.inc).
    for rlev in runtime:
        name = rlev["name"]
        if name not in raw_by_name or name not in dossier_by_name:
            runtime_mismatches.append(f"{name}: unknown runtime level")
            continue
        props = raw_by_name[name]["properties"]
        dos = dossier_by_name[name]
        raw_items = props.get("FamSkillItems", [])
        raw_combos = props.get("FamSkillCombos", [])
        expected = {
            "level_index": int(dos["level_index"]),
            "reroll_cost_base": int(dos["reroll_cost_base"]),
            "chance": float(props["FamSkillComboBaseChance"]) if props.get("FamSkillComboBaseChance") is not None else float(dos["fam_skill_combo_base_chance"]),
            "item_ids": [asset_id(e["SkillItem"]["asset"]) for e in raw_items],
            "combos_count": len(raw_combos),
            "random_pair_combos": sum(1 for c in raw_combos if c.get("bRandomPair")),
            "pair_pct": int(props["RandomFamSkillPairCostPercent"]) if props.get("RandomFamSkillPairCostPercent") is not None else int(dos["random_fam_skill_pair_cost_percent"]),
            "rounds": [(int(r["InternalLevel"]), int(r["FamTableLevel"]), int(r["FamAlcoholMax"]), int(r["RerollCostBaseOverride"])) for r in props["Rounds"]],
        }
        got = {k: rlev[k] for k in expected}
        if got["chance"] != expected["chance"] and abs(got["chance"] - expected["chance"]) > 1e-12:
            runtime_mismatches.append(f"{name}: chance {got['chance']} != {expected['chance']}")
        for key in expected:
            if key == "chance":
                continue
            if got[key] != expected[key]:
                runtime_mismatches.append(f"{name}: {key} runtime={got[key]} raw/dossier={expected[key]}")

    # Compiled data/gameplay/levels.json vs raw cooked export.
    level_order = levels_doc["data"]["levelOrder"]
    if level_order != [raw_by_name[n]["asset"] for n in raw_names]:
        levels_mismatches.append("levelOrder differs from raw asset order")
    doc_levels = levels_doc["data"]["levels"]
    if len(doc_levels) != len(raw_names):
        levels_mismatches.append(f"levels.json level count {len(doc_levels)} != raw {len(raw_names)}")
    computed_counts = {
        "battleBgmEntries": 0, "famSkillCombos": 0, "famSkillItems": 0,
        "levels": len(doc_levels), "levelsWithLevelLook": 0,
        "levelsWithReturnConditions": 0, "levelsWithSearchFamTexture": 0, "rounds": 0,
    }
    for out_level in doc_levels:
        asset = raw_by_name.get(out_level["id"])
        if asset is None:
            levels_mismatches.append(f"levels.json unknown id {out_level['id']}")
            continue
        props = asset["properties"]
        name = asset["name"]
        if out_level["asset"] != asset["asset"] or out_level["className"] != asset["className"] or out_level["exportIndex"] != asset.get("exportIndex", 0):
            levels_mismatches.append(f"{name}: identity mismatch")
        for key, raw_key in [("levelIndex", "LevelIndex"), ("rerollCostBase", "RerollCostBase"), ("famSkillComboBaseChance", "FamSkillComboBaseChance")]:
            expected = props.get(raw_key)
            got = out_level.get(key)
            if expected is None:
                if got is not None:
                    levels_mismatches.append(f"{name}: {key} expected null (raw absent), got {got}")
            elif got is None or abs(float(got) - float(expected)) > 1e-12:
                levels_mismatches.append(f"{name}: {key} {got} != raw {expected}")
        raw_rounds = props["Rounds"]
        if len(out_level["rounds"]) != len(raw_rounds):
            levels_mismatches.append(f"{name}: round count {len(out_level['rounds'])} != raw {len(raw_rounds)}")
        for i, (raw_round, out_round) in enumerate(zip(raw_rounds, out_level["rounds"])):
            expected = [int(raw_round["InternalLevel"]), int(raw_round["FamTableLevel"]), int(raw_round["FamAlcoholMax"]), int(raw_round["RerollCostBaseOverride"])]
            got = [int(out_round["internalLevel"]), int(out_round["famTableLevel"]), int(out_round["famAlcoholMax"]), int(out_round["rerollCostBaseOverride"])]
            if expected != got:
                levels_mismatches.append(f"{name}: round {i} {got} != raw {expected}")
        computed_counts["rounds"] += len(raw_rounds)
        raw_items = props["FamSkillItems"]
        if len(out_level["famSkillItems"]) != len(raw_items):
            levels_mismatches.append(f"{name}: famSkillItems count mismatch")
        for i, (raw_item, out_item) in enumerate(zip(raw_items, out_level["famSkillItems"])):
            if (out_item["skillItem"] != raw_item["SkillItem"]["asset"]
                    or f32_bits(out_item["weight"]) != f32_bits(raw_item["Weight"])
                    or out_item["weightScaling"] != raw_item["WeightScaling"]
                    or int(out_item["changeCost"]) != int(raw_item["ChangeCost"])):
                levels_mismatches.append(f"{name}: famSkillItem {i} mismatch")
        computed_counts["famSkillItems"] += len(raw_items)
        raw_combos = props.get("FamSkillCombos")
        if raw_combos is None:
            if out_level["famSkillCombos"] is not None:
                levels_mismatches.append(f"{name}: famSkillCombos expected null (raw absent)")
        else:
            out_combos = out_level["famSkillCombos"]
            if out_combos is None or len(out_combos) != len(raw_combos):
                levels_mismatches.append(f"{name}: famSkillCombos count mismatch")
            else:
                for i, (raw_combo, out_combo) in enumerate(zip(raw_combos, out_combos)):
                    ri = raw_combo.get("SkillItem")
                    rp = raw_combo.get("PartnerSkillItem")
                    if (out_combo["skillItem"] != (None if ri is None else ri["asset"])
                            or out_combo["partnerSkillItem"] != (None if rp is None else rp["asset"])
                            or bool(out_combo["randomPair"]) != bool(raw_combo.get("bRandomPair", False))
                            or f32_bits(out_combo["weight"]) != f32_bits(raw_combo["Weight"])
                            or out_combo["weightScaling"] != raw_combo["WeightScaling"]
                            or int(out_combo["changeCost"]) != int(raw_combo["ChangeCost"])):
                        levels_mismatches.append(f"{name}: famSkillCombo {i} mismatch")
            computed_counts["famSkillCombos"] += len(raw_combos)
        raw_bgm = [[int(b["MinAlcohol"]), b["Sound"]["asset"]] for b in props["BattleBGMByAlcohol"]]
        out_bgm = [[int(b["minAlcohol"]), b["sound"]] for b in out_level["battleBgmByAlcohol"]]
        if raw_bgm != out_bgm:
            levels_mismatches.append(f"{name}: battleBgmByAlcohol mismatch")
        computed_counts["battleBgmEntries"] += len(raw_bgm)
        if out_level["searchBgm"] != props["SearchBGM"]["asset"]:
            levels_mismatches.append(f"{name}: searchBgm mismatch")
        ac = props["AdvanceCondition"]
        expected_ac = {
            "enabled": bool(ac.get("bEnabled")),
            "requireScriptApproval": bool(ac.get("bRequireScriptApproval")),
            "requiredKeyItems": [k["asset"] for k in ac.get("RequiredKeyItems", [])],
            "requiredLevelWinCount": ac.get("RequiredLevelWinCount"),
        }
        if out_level["advanceCondition"] != expected_ac:
            levels_mismatches.append(f"{name}: advanceCondition mismatch")
        expected_look = props["LevelLook"]["asset"] if isinstance(props.get("LevelLook"), dict) else None
        if out_level["levelLook"] != expected_look:
            levels_mismatches.append(f"{name}: levelLook {out_level['levelLook']} != {expected_look}")
        expected_tex = props["SearchFamTexture"]["asset"] if isinstance(props.get("SearchFamTexture"), dict) else None
        if out_level["searchFamTexture"] != expected_tex:
            levels_mismatches.append(f"{name}: searchFamTexture {out_level['searchFamTexture']} != {expected_tex}")
        expected_lost = [k["asset"] for k in props.get("KeyItemsLostOnLevelStart", [])]
        if out_level["keyItemsLostOnLevelStart"] != expected_lost:
            levels_mismatches.append(f"{name}: keyItemsLostOnLevelStart mismatch")
        expected_returned = [
            {"levelWinCount": int(r["LevelWinCount"]), "keyItems": [k["asset"] for k in r["KeyItems"]]}
            for r in props.get("KeyItemsReturnedOnWin", [])
        ]
        if out_level["keyItemsReturnedOnWin"] != expected_returned:
            levels_mismatches.append(f"{name}: keyItemsReturnedOnWin mismatch")
        computed_counts["levelsWithLevelLook"] += 1 if expected_look else 0
        computed_counts["levelsWithReturnConditions"] += 1 if expected_returned else 0
        computed_counts["levelsWithSearchFamTexture"] += 1 if expected_tex else 0

    if levels_doc.get("counts") != computed_counts:
        levels_mismatches.append(f"levels.json counts {levels_doc.get('counts')} != computed {computed_counts}")

    index = json.loads((repo / INDEX_REL).read_text(encoding="utf-8"))
    index_levels = next((d for d in index.get("datasets", []) if d.get("id") == "levels" or d.get("name") == "levels" or d.get("path") == "gameplay/levels"), None)
    index_check = {
        "levels_dataset_found": index_levels is not None,
        "levels_sha256": None if index_levels is None else index_levels.get("sha256"),
        "levels_bytes": None if index_levels is None else index_levels.get("bytes"),
    }
    if index_levels is None:
        levels_mismatches.append("data/gameplay/index.json has no levels dataset entry")
    else:
        if index_check["levels_sha256"] != files["levels_json"]["sha256"]:
            levels_mismatches.append("index.json levels sha256 != data/gameplay/levels.json sha256")
        if int(index_check["levels_bytes"]) != files["levels_json"]["bytes"]:
            levels_mismatches.append("index.json levels bytes != data/gameplay/levels.json bytes")

    mismatches.extend(include_mismatches)
    mismatches.extend(runtime_mismatches)
    mismatches.extend(levels_mismatches)
    expected_totals = {"levels": 5, "rounds": 111, "items": 51, "combos": 30, "random_pair_combos": 3}
    actual_totals = {
        "levels": len(inc), "rounds": total_rounds, "items": total_items,
        "combos": total_combos, "random_pair_combos": total_random,
    }
    if actual_totals != expected_totals:
        mismatches.append(f"totals {actual_totals} != expected {expected_totals}")
    if len(defaults) != 9:
        mismatches.append(f"dossier default field count {len(defaults)} != expected 9")
    if len(runtime) != len(inc):
        mismatches.append(f"runtime include level count {len(runtime)} != include {len(inc)}")

    report = {
        "schema": "dgps4.par04.agent56_level_data_diff.v1",
        "files": files,
        "index_check": index_check,
        "counts": {
            **actual_totals,
            "override_rounds": override_rounds,
            "dossier_default_fields": len(defaults),
            "weight_scaling_occurrences": scaling_counts,
            "levels_json_counts": levels_doc.get("counts"),
            "levels_json_source": levels_doc.get("source"),
        },
        "dossier_defaults": defaults,
        "per_level": per_level,
        "mismatches": {
            "raw_vs_include": include_mismatches,
            "runtime_include_vs_raw_dossier": runtime_mismatches,
            "raw_vs_levels_json": levels_mismatches,
        },
        "ok": not mismatches,
    }
    if args.json_out is not None:
        out = args.json_out if args.json_out.is_absolute() else Path.cwd() / args.json_out
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(json.dumps(report, indent=1, sort_keys=True) + "\n", encoding="utf-8", newline="\n")
        print(f"wrote {out} sha256={sha256_hex(out.read_bytes())}")
    print(
        "par04_agent56_level_data_diff: "
        f"ok={report['ok']} levels={actual_totals['levels']} rounds={total_rounds} "
        f"items={total_items} combos={total_combos} random_pairs={total_random} "
        f"override_rounds={override_rounds} defaults={len(defaults)} "
        f"mismatches={len(mismatches)} "
        f"levels_sha256={files['levels_json']['sha256']} "
        f"include_sha256={files['include']['sha256']}"
    )
    for item in mismatches:
        print(f"MISMATCH {item}")
    return 0 if not mismatches else 1


if __name__ == "__main__":
    raise SystemExit(main())
