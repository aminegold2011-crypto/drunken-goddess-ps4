#!/usr/bin/env python3
"""Generate the p16 agent-12 FAM session level-deck include.

The recovered selector (0x144df6270 SelectRandomFamSkillItemImpl, 0x144df35a0
SelectFamSkillCombo) consumes each game level's cooked FamSkillItems (weight,
weight-scaling mode, change cost) and FamSkillCombos (item/partner pair,
weight, weight-scaling mode, change cost), plus the level's combo base chance.
The public p08 runtime header (src/gameplay/fam_skill_runtime.h) exposes only
item ids / combo counts through RecoveredGameLevel, so this generator embeds
the per-entry deck values for the main-game session adapter
(src/gameplay/p16_agent12_fam_session.cpp) in a separate generated include.

Sources (both committed, read-only):
  * analysis/gameplay/extracted/data/game_levels.json
      raw cooked export of DA_GameLevel_01..05 (items, combos, chance).
  * analysis/gameplay/fam_runtime_recovered.json
      p08 recovered dossier (level identity/defaults for fields not serialized
      on DA_GameLevel_01: LevelIndex, RerollCostBase, combo chance, pair cost
      percent). Every raw-serialized value is cross-checked against it.

The script refuses to run if either source hash changed. Default mode (no
flag) checks byte-for-byte against the committed include; --write regenerates
it. Uses only the Python standard library.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
RAW_REL = "analysis/gameplay/extracted/data/game_levels.json"
RAW_SHA256 = "d832d43a6ab688ceb538ecfe373c031c0de91a09dcf0be8ca9e6f120937bb705"
DOSSIER_REL = "analysis/gameplay/fam_runtime_recovered.json"
DOSSIER_SHA256 = "cd39ced13bc5c26ed248797dcca064a42fcd7532c30b2a8f3abff810648f34e8"
INC_REL = "src/gameplay/p16_agent12_fam_levels_data.inc"

WEIGHT_SCALING = {
    "EBCS_FamSkillWeightScaling::None": 0,
    "EBCS_FamSkillWeightScaling::FamAlcoholHalfDouble": 2,
}
EXPECTED_LEVELS = 5
EXPECTED_ITEMS = 51
EXPECTED_COMBOS = 30
EXPECTED_RANDOM_PAIR_COMBOS = 3


def sha256_hex(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def cpp_string(value: str) -> str:
    out = ['"']
    for ch in value:
        code = ord(ch)
        if ch == '"':
            out.append('\\"')
        elif ch == "\\":
            out.append("\\\\")
        elif ch == "\n":
            out.append("\\n")
        elif ch == "\r":
            out.append("\\r")
        elif ch == "\t":
            out.append("\\t")
        elif 0x20 <= code < 0x7F:
            out.append(ch)
        else:
            raise ValueError(f"non-ASCII character in generated C++ literal: {value!r}")
    out.append('"')
    return "".join(out)


def cpp_float(value) -> str:
    value = float(value)
    text = repr(value)
    if "e" not in text and "E" not in text and "." not in text:
        text += ".0"
    return text + "f"


def cpp_double(value) -> str:
    value = float(value)
    text = repr(value)
    if "e" not in text and "E" not in text and "." not in text:
        text += ".0"
    return text


def asset_id(asset: str) -> int:
    base = str(asset).rsplit("/", 1)[-1]
    match = re.search(r"(\d+)$", base)
    if not match:
        raise ValueError(f"no numeric id in asset name: {asset!r}")
    return int(match.group(1))


def scaling_mode(raw) -> int:
    if raw not in WEIGHT_SCALING:
        raise ValueError(f"unknown weight scaling enum: {raw!r}")
    return WEIGHT_SCALING[raw]


def build_inc(raw_doc: dict, dossier: dict, raw_sha: str, dossier_sha: str):
    """Return (include_text, unresolved_dossier_default_fields)."""
    dossier_levels = dossier.get("data_evidence", {}).get("game_levels", [])
    if len(dossier_levels) != EXPECTED_LEVELS:
        raise ValueError(f"expected {EXPECTED_LEVELS} dossier levels, got {len(dossier_levels)}")
    by_name = {entry["name"]: entry for entry in dossier_levels}

    raw_assets = raw_doc.get("assets", [])
    if len(raw_assets) != EXPECTED_LEVELS:
        raise ValueError(f"expected {EXPECTED_LEVELS} raw level assets, got {len(raw_assets)}")

    levels = []
    unresolved_defaults = []
    total_items = 0
    total_combos = 0
    total_random_pair = 0
    for asset in raw_assets:
        name = str(asset["name"])
        props = asset.get("properties", {})
        if name not in by_name:
            raise ValueError(f"level {name} missing from p08 dossier")
        evidence = by_name[name]

        def pick(field: str, dossier_key: str, default):
            if field in props and props[field] is not None:
                value = props[field]
                if value != evidence.get(dossier_key, value):
                    raise ValueError(
                        f"{name}.{field}={value!r} disagrees with dossier "
                        f"{dossier_key}={evidence.get(dossier_key)!r}"
                    )
                return value
            unresolved_defaults.append(f"{name}.{field}<-dossier")
            return evidence.get(dossier_key, default)

        level_index = int(pick("LevelIndex", "level_index", 0))
        reroll_base = int(pick("RerollCostBase", "reroll_cost_base", 0))
        combo_chance = float(pick("FamSkillComboBaseChance", "fam_skill_combo_base_chance", 0.0))
        pair_pct = int(pick("RandomFamSkillPairCostPercent",
                            "random_fam_skill_pair_cost_percent", 100))

        raw_items = props.get("FamSkillItems", [])
        raw_combos = props.get("FamSkillCombos", [])
        item_ids = [asset_id(entry["SkillItem"]["asset"]) for entry in raw_items]
        if item_ids != list(evidence.get("fam_skill_item_ids", [])):
            raise ValueError(
                f"{name} item ids {item_ids} disagree with dossier "
                f"{evidence.get('fam_skill_item_ids')}"
            )
        if len(raw_combos) != int(evidence.get("fam_skill_combos_count", -1)):
            raise ValueError(f"{name} combo count disagrees with dossier")
        random_pairs = sum(1 for combo in raw_combos if combo.get("bRandomPair"))
        if random_pairs != int(evidence.get("random_pair_combos", -1)):
            raise ValueError(f"{name} random-pair combo count disagrees with dossier")

        items = []
        for entry in raw_items:
            items.append({
                "item_id": asset_id(entry["SkillItem"]["asset"]),
                "weight": float(entry["Weight"]),
                "weight_scaling": scaling_mode(entry.get("WeightScaling")),
                "change_cost": int(entry["ChangeCost"]),
            })
        combos = []
        for combo in raw_combos:
            random_pair = bool(combo.get("bRandomPair"))
            item = combo.get("SkillItem")
            partner = combo.get("PartnerSkillItem")
            combos.append({
                "random_pair": random_pair,
                "item_id": 0 if item is None else asset_id(item["asset"]),
                "partner_id": 0 if partner is None else asset_id(partner["asset"]),
                "weight": float(combo["Weight"]),
                "weight_scaling": scaling_mode(combo.get("WeightScaling")),
                "change_cost": int(combo["ChangeCost"]),
            })
        total_items += len(items)
        total_combos += len(combos)
        total_random_pair += random_pairs
        levels.append({
            "name": name,
            "level_index": level_index,
            "reroll_cost_base": reroll_base,
            "fam_skill_combo_base_chance": combo_chance,
            "random_fam_skill_pair_cost_percent": pair_pct,
            "items": items,
            "combos": combos,
        })

    if total_items != EXPECTED_ITEMS or total_combos != EXPECTED_COMBOS:
        raise ValueError(
            f"unexpected deck totals items={total_items} combos={total_combos}")
    if total_random_pair != EXPECTED_RANDOM_PAIR_COMBOS:
        raise ValueError(f"unexpected random-pair combos: {total_random_pair}")
    levels.sort(key=lambda level: level["level_index"])
    if [level["level_index"] for level in levels] != [1, 2, 3, 4, 5]:
        raise ValueError(f"unexpected level indices: {[l['level_index'] for l in levels]}")

    lines = [
        "// Generated by tools/gameplay/gen_p16_agent12_fam_levels.py. Do not edit.",
        f"// Raw cooked source: {RAW_REL}",
        f"// Raw source SHA-256: {raw_sha}",
        f"// Level-defaults source: {DOSSIER_REL}",
        f"// Dossier SHA-256: {dossier_sha}",
        f"// Levels: {len(levels)}  Items: {total_items}  Combos: {total_combos}"
        f"  RandomPairCombos: {total_random_pair}",
        "// Fields absent from raw DA_GameLevel_01 serialization take the p08 dossier",
        "// value: " + (", ".join(unresolved_defaults) if unresolved_defaults else "none"),
        "",
        "const std::vector<CookedFamLevel>& cooked_fam_levels() {",
        "  static const std::vector<CookedFamLevel> kLevels = {",
    ]
    for level in levels:
        lines.append("      CookedFamLevel{")
        lines.append(f"          /*name=*/{cpp_string(level['name'])},")
        lines.append(f"          /*level_index=*/{level['level_index']},")
        lines.append(
            "          /*fam_skill_combo_base_chance=*/"
            f"{cpp_double(level['fam_skill_combo_base_chance'])},")
        lines.append(
            "          /*random_fam_skill_pair_cost_percent=*/"
            f"{level['random_fam_skill_pair_cost_percent']},")
        lines.append("          /*items=*/{")
        for item in level["items"]:
            lines.append(
                "              CookedFamLevelItem{"
                f"{item['item_id']}, {cpp_float(item['weight'])}, "
                f"{item['weight_scaling']}, {item['change_cost']}}},"
            )
        lines.append("          },")
        lines.append("          /*combos=*/{")
        for combo in level["combos"]:
            lines.append(
                "              CookedFamLevelCombo{"
                f"{'true' if combo['random_pair'] else 'false'}, "
                f"{combo['item_id']}, {combo['partner_id']}, "
                f"{cpp_float(combo['weight'])}, {combo['weight_scaling']}, "
                f"{combo['change_cost']}}},"
            )
        lines.append("          },")
        lines.append("      },")
    lines += [
        "  };",
        "  return kLevels;",
        "}",
        "",
    ]
    return "\n".join(lines), unresolved_defaults


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--repo", type=Path, default=REPO_ROOT)
    parser.add_argument("--write", action="store_true",
                        help="write the generated include instead of checking it")
    args = parser.parse_args(argv)
    repo = args.repo.resolve()

    raw_path = repo / RAW_REL
    dossier_path = repo / DOSSIER_REL
    try:
        raw_bytes = raw_path.read_bytes()
        dossier_bytes = dossier_path.read_bytes()
    except OSError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    raw_sha = sha256_hex(raw_bytes)
    dossier_sha = sha256_hex(dossier_bytes)
    if raw_sha != RAW_SHA256:
        print(f"error: {RAW_REL} sha256 mismatch: expected {RAW_SHA256} actual {raw_sha}",
              file=sys.stderr)
        return 3
    if dossier_sha != DOSSIER_SHA256:
        print(f"error: {DOSSIER_REL} sha256 mismatch: expected {DOSSIER_SHA256} "
              f"actual {dossier_sha}", file=sys.stderr)
        return 3
    try:
        raw_doc = json.loads(raw_bytes.decode("utf-8"))
        dossier = json.loads(dossier_bytes.decode("utf-8"))
        inc_text, unresolved_defaults = build_inc(raw_doc, dossier, raw_sha, dossier_sha)
    except (KeyError, TypeError, ValueError) as exc:
        print(f"error: generation failed: {exc}", file=sys.stderr)
        return 3

    payload = inc_text.encode("utf-8")
    out_path = repo / INC_REL
    digest = sha256_hex(payload)
    if args.write:
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_bytes(payload)
        print(f"wrote {INC_REL} bytes={len(payload)} sha256={digest}")
    else:
        if not out_path.is_file():
            print(f"error: missing {INC_REL} (run with --write)", file=sys.stderr)
            return 1
        existing = out_path.read_bytes()
        if existing != payload:
            print(f"error: stale {INC_REL} (existing sha256={sha256_hex(existing)} "
                  f"recomputed sha256={digest})", file=sys.stderr)
            return 1
        print(f"ok {INC_REL} bytes={len(payload)} sha256={digest}")
    print(f"levels={EXPECTED_LEVELS} items={EXPECTED_ITEMS} combos={EXPECTED_COMBOS} "
          f"random_pair_combos={EXPECTED_RANDOM_PAIR_COMBOS} "
          f"dossier_defaults={len(unresolved_defaults)}:"
          + ",".join(unresolved_defaults))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
