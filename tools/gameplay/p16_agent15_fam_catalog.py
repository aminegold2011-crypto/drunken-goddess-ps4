#!/usr/bin/env python3
"""Generate the committed p16 FAM runtime catalog include and test vectors.

Reads the p08 recovered dossier analysis/gameplay/fam_runtime_recovered.json
and emits two deterministic artifacts:

  * src/gameplay/fam_skill_runtime_data.inc
      Cooked-data catalog (19 skill items, 5 game levels, 12 drinks, 9 cut-in
      assets, main-rule hard modifiers, deck slot count) used by
      src/gameplay/fam_skill_runtime.cpp through recovered accessors.
  * tests/vectors/p16_agent15_fam_vectors.json
      The 136 p08 test vectors across 14 groups, with provenance.

Default mode is --check: it rebuilds both texts in memory and requires the
committed files to match byte-for-byte.  --write regenerates them.

Uses only the Python standard library.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
SOURCE_REL = "analysis/gameplay/fam_runtime_recovered.json"
SOURCE_SCHEMA = "dgps4.fam-runtime-recovered.v1"
SOURCE_SHA256 = "eeeb9a50d289a86eb28467c1acb44d281eb4408c0d12c4510178395845afe8da"
MODEL_REL = "tools/gameplay/fam_runtime_model.py"
VECTORS_REL = "tests/vectors/p16_agent15_fam_vectors.json"
INC_REL = "src/gameplay/fam_skill_runtime_data.inc"
VECTORS_SCHEMA = "dgps4.p16-agent15-fam-vectors.v1"
EXPECTED_GROUPS = [
    "eligibility", "weight_scaling", "combine_categories", "compare_op",
    "cutin_evaluate", "table_level_evaluate", "weighted_pick", "gauge",
    "blessing", "blessed_alcohol", "cost_scaler", "change_cost",
    "reroll_cost", "selector",
]
EXPECTED_GROUP_COUNTS = {
    "eligibility": 13,
    "weight_scaling": 10,
    "combine_categories": 23,
    "compare_op": 28,
    "cutin_evaluate": 5,
    "table_level_evaluate": 5,
    "weighted_pick": 7,
    "gauge": 6,
    "blessing": 8,
    "blessed_alcohol": 4,
    "cost_scaler": 9,
    "change_cost": 5,
    "reroll_cost": 6,
    "selector": 7,
}

CATEGORY_VALUES = {"None": 0, "Bottle": 1, "Rule": 2, "Card": 3}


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


def cpp_double(value: float) -> str:
    value = float(value)
    text = repr(value)
    if "e" not in text and "E" not in text and "." not in text:
        text += ".0"
    return text


def cpp_float(value: float) -> str:
    return cpp_double(float(value)) + "f"


def short_category(raw):
    if raw is None:
        return None
    return str(raw).split("::")[-1]


def asset_id(asset: str) -> int:
    base = str(asset).rsplit("/", 1)[-1]
    match = re.search(r"(\d+)$", base)
    if not match:
        raise ValueError(f"no numeric id in asset name: {asset!r}")
    return int(match.group(1))


def build_vectors_doc(dossier: dict, source_sha: str) -> dict:
    tv = dossier.get("test_vectors", {})
    if sorted(tv.keys()) != sorted(EXPECTED_GROUPS):
        raise ValueError(f"unexpected vector groups: {sorted(tv.keys())}")
    group_counts = {group: len(tv[group]) for group in EXPECTED_GROUPS}
    if group_counts != EXPECTED_GROUP_COUNTS:
        raise ValueError(f"vector group counts changed: {group_counts}")
    total = sum(group_counts.values())
    if total != 136:
        raise ValueError(f"expected 136 vectors, got {total}")
    return {
        "schema": VECTORS_SCHEMA,
        "source": SOURCE_REL,
        "source_schema": dossier.get("schema"),
        "source_sha256": source_sha,
        "model": MODEL_REL,
        "group_counts": group_counts,
        "total": total,
        "test_vectors": tv,
    }


def build_inc(dossier: dict, source_sha: str) -> str:
    data = dossier["data_evidence"]
    skills = data["fam_skills"]
    main_rule = data["main_game_rule"]
    hard = main_rule["hard_modifiers"]
    levels = data["game_levels"]
    drinks = data["drinks"]
    cutins = data["fam_trick_cutin"]
    deck = data["fam_skill_deck"]
    rule_evidence = dossier["rule_0010"]["evidence"]
    main_ids = list(rule_evidence.get("main_game_rule_fam_ids",
                                      main_rule.get("fam_skill_item_ids", [])))
    suggest_ids = list(rule_evidence.get("suggest_switch_fam_skill_ids", main_ids))
    main_set = set(int(x) for x in main_ids)
    suggest_set = set(int(x) for x in suggest_ids)

    if len(skills) != 19:
        raise ValueError(f"expected 19 skill items, got {len(skills)}")
    if len(levels) != 5:
        raise ValueError(f"expected 5 game levels, got {len(levels)}")
    if len(drinks) != 12:
        raise ValueError(f"expected 12 drinks, got {len(drinks)}")
    if len(cutins) != 9:
        raise ValueError(f"expected 9 cut-in entries, got {len(cutins)}")

    lines = [
        "// Generated by tools/gameplay/p16_agent15_fam_catalog.py. Do not edit.",
        f"// Source: {SOURCE_REL}",
        f"// Source SHA-256: {source_sha}",
        f"// Source schema: {dossier.get('schema')}",
        "",
    ]

    # --- skill items -----------------------------------------------------
    lines.append("const std::vector<RecoveredFamSkillItem>& recovered_fam_skill_items() {")
    lines.append("  static const std::vector<RecoveredFamSkillItem> kItems = {")
    for skill in skills:
        raw = skill.get("cutin_category")
        category = CATEGORY_VALUES.get(short_category(raw), 0) if raw is not None else 0
        enabled = not (skill.get("b_is_enabled_serialized") is False)
        drink_ids = [asset_id(x) for x in skill.get("required_unlocked_drinks", [])]
        effects = skill.get("effects", [])
        lines.append("      RecoveredFamSkillItem{")
        lines.append(f"          /*skill_item_id=*/{int(skill['skill_item_id'])},")
        lines.append(f"          /*name=*/{cpp_string(str(skill['name']))},")
        lines.append(f"          /*enabled=*/{'true' if enabled else 'false'},")
        lines.append(f"          /*cutin_category=*/{category},")
        lines.append(f"          /*cutin_category_raw=*/{cpp_string('' if raw is None else str(raw))},")
        lines.append(
            "          /*required_unlocked_special_drink_count=*/"
            f"{int(skill.get('required_unlocked_special_drink_count', 0))},")
        if drink_ids:
            lines.append("          /*required_unlocked_drink_ids=*/{" +
                          ", ".join(str(x) for x in drink_ids) + "},")
        else:
            lines.append("          /*required_unlocked_drink_ids=*/{},")
        lines.append(
            "          /*required_fam_alcohol_percent=*/"
            f"{int(skill.get('required_fam_alcohol_percent', 0))},")
        lines.append(f"          /*item_name_key=*/{cpp_string(str(skill.get('item_name_key') or ''))},")
        if effects:
            lines.append("          /*effects=*/{")
            for eff in effects:
                magnitude = eff.get("event_magnitude")
                has_mag = magnitude is not None
                mag_text = cpp_double(float(magnitude)) if has_mag else "0.0"
                lines.append(
                    "              RecoveredFamSkillEffect{"
                    f"{cpp_string(str(eff['ability_class']))}, "
                    f"{'true' if has_mag else 'false'}, {mag_text}}},"
                )
            lines.append("          },")
        else:
            lines.append("          /*effects=*/{},")
        lines.append(
            f"          /*in_main_game_rule_list=*/{'true' if int(skill['skill_item_id']) in main_set else 'false'},")
        lines.append(
            f"          /*in_suggest_switch=*/{'true' if int(skill['skill_item_id']) in suggest_set else 'false'},")
        lines.append("      },")
    lines.append("  };")
    lines.append("  return kItems;")
    lines.append("}")
    lines.append("")

    # --- main game rule --------------------------------------------------
    ignore_ids = [asset_id(x["asset"])
                  for x in hard.get("FamSkillsIgnoringFamAlcoholCondition", [])]
    combo_mults = [(asset_id(x["SkillItem"]["asset"]), float(x["Multiplier"]))
                   for x in hard.get("FamSkillComboWeightMultipliers", [])]
    lines.append("const RecoveredMainGameRule& recovered_main_game_rule() {")
    lines.append("  static const RecoveredMainGameRule kRule = {")
    lines.append("      /*fam_skill_item_ids=*/{" +
                 ", ".join(str(int(x)) for x in main_rule.get("fam_skill_item_ids", [])) + "},")
    lines.append("      /*ignore_alcohol_condition_ids=*/{" +
                 ", ".join(str(x) for x in ignore_ids) + "},")
    lines.append("      /*combo_weight_multipliers=*/{")
    for skill_id, mult in combo_mults:
        lines.append(
            "          RecoveredFamComboWeightMultiplier{"
            f"{skill_id}, {cpp_float(mult)}}},"
        )
    lines.append("      },")
    lines.append(
        "      /*fam_alcohol_max_multiplier=*/" +
        cpp_float(hard.get("FamAlcoholMaxMultiplier", 1.0)) + ",")
    lines.append(
        "      /*initial_alcohol_max=*/" +
        str(int(main_rule.get("initial_alcohol_max", 0))) + ",")
    lines.append("  };")
    lines.append("  return kRule;")
    lines.append("}")
    lines.append("")

    # --- game levels -----------------------------------------------------
    lines.append("const std::vector<RecoveredGameLevel>& recovered_game_levels() {")
    lines.append("  static const std::vector<RecoveredGameLevel> kLevels = {")
    for level in levels:
        lines.append("      RecoveredGameLevel{")
        lines.append(f"          /*name=*/{cpp_string(str(level['name']))},")
        lines.append(f"          /*level_index=*/{int(level.get('level_index', 0))},")
        lines.append(f"          /*reroll_cost_base=*/{int(level.get('reroll_cost_base', 0))},")
        lines.append(
            "          /*fam_skill_combo_base_chance=*/" +
            cpp_double(level.get("fam_skill_combo_base_chance", 0.0)) + ",")
        ids = level.get("fam_skill_item_ids", [])
        if ids:
            lines.append("          /*fam_skill_item_ids=*/{" +
                         ", ".join(str(int(x)) for x in ids) + "},")
        else:
            lines.append("          /*fam_skill_item_ids=*/{},")
        lines.append(
            f"          /*fam_skill_combos_count=*/{int(level.get('fam_skill_combos_count', 0))},")
        lines.append(
            f"          /*random_pair_combos=*/{int(level.get('random_pair_combos', 0))},")
        lines.append(
            "          /*random_fam_skill_pair_cost_percent=*/" +
            f"{int(level.get('random_fam_skill_pair_cost_percent', 100))},")
        rounds = level.get("rounds", [])
        if rounds:
            lines.append("          /*rounds=*/{")
            for rnd in rounds:
                lines.append(
                    "              RecoveredGameLevelRound{"
                    f"{int(rnd.get('InternalLevel', 0))}, "
                    f"{int(rnd.get('FamTableLevel', 0))}, "
                    f"{int(rnd.get('FamAlcoholMax', 0))}, "
                    f"{int(rnd.get('RerollCostBaseOverride', 0))}}},"
                )
            lines.append("          },")
        else:
            lines.append("          /*rounds=*/{},")
        lines.append("      },")
    lines.append("  };")
    lines.append("  return kLevels;")
    lines.append("}")
    lines.append("")

    # --- drinks ----------------------------------------------------------
    lines.append("const std::vector<RecoveredDrink>& recovered_drinks() {")
    lines.append("  static const std::vector<RecoveredDrink> kDrinks = {")
    for drink in drinks:
        lines.append(
            "      RecoveredDrink{"
            f"{cpp_string(str(drink['name']))}, "
            f"{int(drink['drink_id'])}, "
            f"{int(drink['alcohol'])}, "
            f"{'true' if drink.get('bIsSpecial', False) else 'false'}, "
            f"{'true' if drink.get('bDrawOnlyByTransform', False) else 'false'}}},"
        )
    lines.append("  };")
    lines.append("  return kDrinks;")
    lines.append("}")
    lines.append("")

    # --- trick cut-in assets --------------------------------------------
    lines.append("const std::vector<RecoveredTrickCutinAsset>& recovered_trick_cutins() {")
    lines.append("  static const std::vector<RecoveredTrickCutinAsset> kCutins = {")
    for cutin in cutins:
        lines.append(
            "      RecoveredTrickCutinAsset{"
            f"{cpp_string(str(cutin['key']))}, {cpp_string(str(cutin['asset']))}}},"
        )
    lines.append("  };")
    lines.append("  return kCutins;")
    lines.append("}")
    lines.append("")

    lines.append("int recovered_fam_skill_deck_slots() {")
    lines.append(f"  return {int(deck.get('slots', 0))};")
    lines.append("}")
    lines.append("")
    lines.append("int recovered_fam_skill_deck_null_slots() {")
    lines.append(f"  return {int(deck.get('null_slots', 0))};")
    lines.append("}")
    lines.append("")
    return "\n".join(lines)


def render_vectors(doc: dict) -> str:
    return json.dumps(doc, ensure_ascii=True, indent=1) + "\n"


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--repo", type=Path, default=REPO_ROOT)
    parser.add_argument("--write", action="store_true",
                        help="write generated files instead of checking them")
    args = parser.parse_args(argv)
    repo = args.repo.resolve()
    source_path = repo / SOURCE_REL
    try:
        source_bytes = source_path.read_bytes()
    except OSError as exc:
        print(f"error: cannot read {source_path}: {exc}", file=sys.stderr)
        return 2
    source_sha = sha256_hex(source_bytes)
    if source_sha != SOURCE_SHA256:
        print(
            f"error: {SOURCE_REL} sha256 mismatch: expected {SOURCE_SHA256} "
            f"actual {source_sha}",
            file=sys.stderr,
        )
        return 3
    dossier = json.loads(source_bytes.decode("utf-8"))
    if dossier.get("schema") != SOURCE_SCHEMA:
        print(f"error: unexpected schema {dossier.get('schema')!r}", file=sys.stderr)
        return 3
    try:
        vectors_text = render_vectors(build_vectors_doc(dossier, source_sha))
        inc_text = build_inc(dossier, source_sha)
    except (KeyError, TypeError, ValueError) as exc:
        print(f"error: generation failed: {exc}", file=sys.stderr)
        return 3

    outputs = [
        (repo / VECTORS_REL, vectors_text.encode("utf-8")),
        (repo / INC_REL, inc_text.encode("utf-8")),
    ]
    rc = 0
    for path, payload in outputs:
        rel = path.relative_to(repo).as_posix()
        digest = sha256_hex(payload)
        if args.write:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(payload)
            print(f"wrote {rel} bytes={len(payload)} sha256={digest}")
        else:
            if not path.is_file():
                print(f"error: missing {rel} (run with --write)", file=sys.stderr)
                rc = 1
                continue
            existing = path.read_bytes()
            if existing != payload:
                print(
                    f"error: stale {rel} (existing sha256={sha256_hex(existing)} "
                    f"recomputed sha256={digest})",
                    file=sys.stderr,
                )
                rc = 1
            else:
                print(f"ok {rel} bytes={len(payload)} sha256={digest}")
    if rc == 0:
        print("catalog: skills=19 levels=5 rounds=111 drinks=12 cutins=9 "
              "vectors=136 groups=14")
    return rc


if __name__ == "__main__":
    raise SystemExit(main())
