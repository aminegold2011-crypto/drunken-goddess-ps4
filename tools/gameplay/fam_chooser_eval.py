#!/usr/bin/env python3
"""Deterministic evaluator for the serialized Fam chooser tables.

Source: analysis/gameplay/fam_animations.json -> choosers.tables
  * CT_MovieSource_Fam_V3
  * CT_MovieSource_Fam_V3_Demo

The evaluator implements UE 5.8 ChooserTable row semantics over the
serialized column settings/rows (no game or editor runtime is executed):

  * Rows are tested in serialized order; the first row whose filter columns
    all match wins. If no row matches, the root FallbackResult is returned.
  * GameplayTagColumn (root: All / InputInRowValue / match_exact=false,
    Idle subtable: Any / RowValueInInput / match_exact=true). The evaluator
    follows FGameplayTagContainer containment: when match_exact=false a stored
    child tag satisfies a parent query tag (stored "A.B.C" satisfies query
    "A.B"); the container side is the row tags for InputInRowValue and the
    input container for RowValueInInput. match_exact=true requires equality.
    Root rows ordered "Cheers" before "Cheers.1frame" and "Suggest" before
    "Suggest.Yes" prove the child-input -> parent-row direction is NOT a match
    (otherwise the dedicated rows 16 and 11 would be unreachable). For all 33
    tags in the table the root row selection is invariant between hierarchical
    and exact-only comparison because the Idle root row enumerates every
    Idle.* subtag; the self-test asserts that invariance. Unknown tags such as
    "Idle.Unknown" do not match the Idle root row and take the root fallback.
  * FloatRangeColumn: inclusive [Min, Max] bounds, bNoMin/bNoMax = unbounded,
    bWrapInput=false (raw value used; MinValue/MaxValue are the declared
    domain, no clamping applied by this evaluator).
  * BoolColumn: EBoolColumnCellValue MatchAny / MatchFalse / MatchTrue.
  * OutputFloatColumn (serialized column with InputValue + FallbackValue +
    RowValues, bound to BCS_MainGameSubsystem.CurrentPhase with context
    direction Write): output-only column. It does not filter rows; when its
    row is selected the cell value is written to CurrentPhase. When no row
    in the owning table matches, FallbackValue is written (inferred for the
    no-match case) and evaluation falls back to the root FallbackResult.

Exact-cooked-package evidence for the column structs and row values lives in
analysis/gameplay/fam_animations.json and docs/gameplay/fam_runtime.md.

Usage (from repo root):
    python tools/gameplay/fam_chooser_eval.py
    python tools/gameplay/fam_chooser_eval.py --verbose
    python tools/gameplay/fam_chooser_eval.py --json-out out.json
    python tools/gameplay/fam_chooser_eval.py --table CT_MovieSource_Fam_V3 \
        --tag Bacchus.Anim.Fam.MainGame.Drink.Strong --level 5 \
        --alcohol 36 --bool false
"""
from __future__ import annotations

import argparse
import copy
import json
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_MANIFEST = REPO_ROOT / "analysis" / "gameplay" / "fam_animations.json"
TAG_PREFIX = "Bacchus.Anim.Fam.MainGame."
IDLE_SUBTAGS = [
    "Idle.Default",
    "Idle.Smile",
    "Idle.Grin",
    "Idle.Yami.Smile",
    "Idle.Happy",
    "Idle.EyesClosed",
    "Idle.Surprised",
    "Idle.Sad",
    "Idle.Serious",
    "Idle.Yami.Serious",
    "Idle.LookAway",
    "Idle.Shy",
    "Idle.Tears",
    "Idle.Comical.RoundEyes",
    "Idle.Comical.SquintEyes",
    "Idle.Blink",
]
STANDBY_RESULTS = [f"DA_FamAnim_STANDBY_A_TYPEA_{n:02d}" for n in range(1, 16)] + [
    "DA_FamAnim_STANDBY_A_TYPEA_MABATAKI"
]


def _tag_in_container(container_tag: str, query_tag: str, exact: bool, hierarchy: bool) -> bool:
    """UE FGameplayTagContainer containment: non-exact lets a stored child tag
    satisfy a parent query tag (stored 'A.B.C' satisfies query 'A.B')."""
    if exact or not hierarchy:
        return container_tag == query_tag
    return container_tag == query_tag or container_tag.startswith(query_tag + ".")


def tag_cell_matches(col: dict, cell: dict, input_tags: list[str], hierarchy: bool = True) -> bool:
    """Match one row cell for a GameplayTagColumn.

    InputInRowValue: the row tag list is the container, the input container's
      tags are the queries (All = every input tag is contained; Any = at least
      one input tag is contained).
    RowValueInInput: the input container is the container, the row tag list's
      tags are the queries (All/Any over row tags).
    match_exact=true disables descendant matching (exact tag equality only).
    """
    settings = col.get("settings") or {}
    match_type = settings.get("tag_match_type")
    direction = settings.get("tag_match_direction")
    exact = bool(settings.get("match_exact"))
    invert = bool(settings.get("invert_matching_logic"))
    binding = col.get("binding") or {}
    if binding.get("context_index") != 0 or binding.get("property_chain") or not binding.get("is_bound_to_root"):
        raise ValueError(f"unsupported tag column binding: {binding!r}")
    row_tags = cell.get("tags") or []

    def has_in_row_container(query_tag: str) -> bool:
        return any(_tag_in_container(row_tag, query_tag, exact, hierarchy) for row_tag in row_tags)

    def has_in_input_container(query_tag: str) -> bool:
        return any(_tag_in_container(input_tag, query_tag, exact, hierarchy) for input_tag in input_tags)

    if direction == "InputInRowValue":
        if not input_tags:
            matched = False  # empty-container edge is not exercised by game data
        elif match_type == "All":
            matched = all(has_in_row_container(tag) for tag in input_tags)
        elif match_type == "Any":
            matched = any(has_in_row_container(tag) for tag in input_tags)
        else:
            raise ValueError(f"unknown tag match type: {match_type}")
    elif direction == "RowValueInInput":
        if not row_tags:
            matched = False
        elif match_type == "All":
            matched = all(has_in_input_container(tag) for tag in row_tags)
        elif match_type == "Any":
            matched = any(has_in_input_container(tag) for tag in row_tags)
        else:
            raise ValueError(f"unknown tag match type: {match_type}")
    else:
        raise ValueError(f"unknown tag match direction: {direction}")
    return (not matched) if invert else matched


def wrap_value(value: float, lo: float, hi: float) -> float:
    span = hi - lo
    if span <= 0:
        return value
    while value < lo:
        value += span
    while value > hi:
        value -= span
    return value


def column_matches(col: dict, cell: dict, query: dict, hierarchy: bool = True) -> bool:
    kind = col.get("kind")
    if kind == "tag":
        return tag_cell_matches(col, cell, query["tags"], hierarchy=hierarchy)
    if kind == "numeric":
        name = col["name"]
        if name not in query:
            raise KeyError(f"query missing numeric input {name!r}")
        value = float(query[name])
        settings = col.get("settings") or {}
        if settings.get("wrap_input"):
            value = wrap_value(value, float(settings.get("min_value")), float(settings.get("max_value")))
        cell = cell or {}
        if not cell.get("no_min", False) and value < float(cell.get("min", 0.0)):
            return False
        if not cell.get("no_max", False) and value > float(cell.get("max", 0.0)):
            return False
        return True
    if kind == "bool":
        name = col["name"]
        if name not in query:
            raise KeyError(f"query missing bool input {name!r}")
        value = bool(query[name])
        match = (cell or {}).get("match")
        if match == "MatchAny":
            return True
        if match == "MatchTrue":
            return value is True
        if match == "MatchFalse":
            return value is False
        raise ValueError(f"unknown bool cell match {match!r}")
    if kind == "phase":
        # OutputFloatColumn: output-only, does not participate in row matching.
        return True
    raise ValueError(f"unsupported column kind {kind!r} in {col.get('name')!r}")


def _output_columns(node: dict) -> list[dict]:
    return [c for c in node.get("columns", []) if c.get("kind") == "phase"]


def _row_outputs(node: dict, row: dict) -> dict:
    outputs = {}
    for col in _output_columns(node):
        cell = (row.get("cells") or {}).get(col["name"])
        outputs[col["name"]] = cell.get("value") if isinstance(cell, dict) else None
    return outputs


def _fallback_outputs(node: dict) -> dict:
    outputs = {}
    for col in _output_columns(node):
        outputs[col["name"]] = (col.get("settings") or {}).get("fallback_value")
    return outputs


def evaluate(table: dict, tags: list[str], level: int, alcohol: float, multiple_of_ten: bool,
             hierarchy: bool = True) -> dict:
    """Evaluate one chooser table root for the supplied context values."""
    query = {
        "tags": list(tags),
        "CurrentGameLevel": level,
        "AlcoholCurrent": alcohol,
        "bIsMultipleOfTenRound": multiple_of_ten,
    }
    table_name = table["name"]
    root = table["root"]
    fallback_name = (root.get("fallback_result") or {}).get("name")

    def eval_node(node: dict, scope: str, case_path: list[dict]) -> dict | None:
        for row in node.get("rows", []):
            ok = True
            for col in node.get("columns", []):
                cell = (row.get("cells") or {}).get(col["name"])
                if not column_matches(col, cell, query, hierarchy=hierarchy):
                    ok = False
                    break
            if not ok:
                continue
            step = {"node": scope, "row_index": row["row_index"], "result": row["result"]}
            path = case_path + [step]
            if row.get("result_kind") == "chooser":
                sub_name = row["result"].split("chooser:", 1)[1]
                sub = table["subtables"][sub_name]
                sub_res = eval_node(sub, sub_name, path)
                if sub_res is not None:
                    return sub_res
                # Subtable had no matching row. Subtables serialize no
                # FallbackResult, so the root fallback is used; the subtable's
                # output column falls back to its serialized FallbackValue.
                return {
                    "result": fallback_name,
                    "result_kind": "fallback",
                    "fallback_used": True,
                    "fallback_reason": "subtable_unmatched",
                    "path": path,
                    "outputs": _fallback_outputs(sub),
                    "resolved_node": node.get("name"),
                }
            return {
                "result": row["result"],
                "result_kind": row.get("result_kind"),
                "fallback_used": False,
                "path": path,
                "outputs": _row_outputs(node, row),
                "resolved_node": node.get("name"),
            }
        return None

    res = eval_node(root, "root", [])
    if res is None:
        res = {
            "result": fallback_name,
            "result_kind": "fallback",
            "fallback_used": True,
            "fallback_reason": "root_unmatched",
            "path": [],
            "outputs": {},
            "resolved_node": None,
        }
    res["table"] = table_name
    res["query"] = {"tags": list(tags), "level": level, "alcohol": alcohol, "multiple_of_ten": multiple_of_ten}
    return res


def _row_path(res: dict) -> list[int]:
    return [step["row_index"] for step in res["path"]]


def build_self_test_cases() -> list[dict]:
    """Curated vectors over every subtable, boundary, bool state and fallback."""
    P = TAG_PREFIX
    V3 = "CT_MovieSource_Fam_V3"
    DEMO = "CT_MovieSource_Fam_V3_Demo"
    FALLBACK_IDLE = "DA_FamAnim_Idle_A_00"
    cases: list[dict] = []

    def add(name, table, tag, level, alcohol, bool_val, result, path, phase=None, fallback=False):
        cases.append({
            "name": name,
            "table": table,
            "tags": [tag if tag.startswith(P) else P + tag],
            "level": level,
            "alcohol": alcohol,
            "multiple_of_ten": bool_val,
            "expected_result": result,
            "expected_path": path,
            "expected_phase": phase,
            "expected_fallback": fallback,
        })

    # --- root direct assets, unknown tag, root fallback ---
    add("root_final_cheers", V3, "FinalCheers", 1, 0, False, "DA_FamAnim_Cheer_C_01", [0])
    add("root_final_drink", V3, "FinalDrink", 1, 0, False, "DA_FamAnim_Drink_Final_C_00", [1])
    add("root_final_result", V3, "FinalResult", 1, 0, False, "DA_FamAnim_Result_Final_C_00", [2])
    add("root_win_a", V3, "Win.A", 1, 0, False, "DA_FamAnim_Win_00", [12])
    add("root_win_b", V3, "Win.B", 1, 0, True, "DA_FamAnim_Win_01", [13])
    add("root_bow", V3, "Bow", 1, 0, False, "DA_FamAnim_Bow_A_01", [14])
    add("root_shuffle", V3, "Shuffle", 1, 0, False, "DA_FamAnim_Shuffle_A_00", [15])
    add("root_cheers_1frame", V3, "Cheers.1frame", 1, 0, False, "DA_FamAnim_Cheer_A_00_1frame", [16])
    add("root_unknown_tag", V3, "Nope", 1, 0, False, FALLBACK_IDLE, [], None, True)
    add("root_unknown_under_idle", V3, "Idle.Unknown", 5, 0, False, FALLBACK_IDLE, [], None, True)
    add("demo_final_cheers_fallback", DEMO, "FinalCheers", 1, 0, False, FALLBACK_IDLE, [], None, True)
    add("demo_final_drink_fallback", DEMO, "FinalDrink", 1, 0, False, FALLBACK_IDLE, [], None, True)
    add("demo_final_result_fallback", DEMO, "FinalResult", 1, 0, False, FALLBACK_IDLE, [], None, True)

    # --- Cheers ---
    add("cheers_l1_any_negative", V3, "Cheers", 1, -5, True, "DA_FamAnim_Cheer_A_00", [8, 0])
    add("cheers_l2_26", V3, "Cheers", 2, 26, False, "DA_FamAnim_Cheer_A_00", [8, 1])
    add("cheers_l2_27", V3, "Cheers", 2, 27, False, "DA_FamAnim_Cheer_B_00", [8, 2])
    add("cheers_l3_26", V3, "Cheers", 3, 26, True, "DA_FamAnim_Cheer_A_00", [8, 3])
    add("cheers_l3_27", V3, "Cheers", 3, 27, True, "DA_FamAnim_Cheer_B_00", [8, 4])
    add("cheers_l4_0", V3, "Cheers", 4, 0, False, "DA_FamAnim_Cheer_C_00", [8, 5])
    add("cheers_l4_999", V3, "Cheers", 4, 999, True, "DA_FamAnim_Cheer_C_00", [8, 5])
    add("cheers_l5_false_35", V3, "Cheers", 5, 35, False, "DA_FamAnim_Cheer_A_00", [8, 6])
    add("cheers_l5_false_36", V3, "Cheers", 5, 36, False, "DA_FamAnim_Cheer_B_00", [8, 7])
    add("cheers_l5_true_0", V3, "Cheers", 5, 0, True, "DA_FamAnim_Cheer_C_00", [8, 8])
    add("cheers_l5_true_50", V3, "Cheers", 5, 50, True, "DA_FamAnim_Cheer_C_00", [8, 8])
    add("cheers_l5_true_999", V3, "Cheers", 5, 999, True, "DA_FamAnim_Cheer_C_00", [8, 8])
    add("cheers_l0_fallback", V3, "Cheers", 0, 0, False, FALLBACK_IDLE, [8], None, True)
    add("demo_cheers_l2_27", DEMO, "Cheers", 2, 27, False, "DA_FamAnim_Cheer_B_00", [5, 2])
    add("demo_cheers_l3_fallback", DEMO, "Cheers", 3, 0, False, FALLBACK_IDLE, [5], None, True)

    # --- Drink.Strong / Drink.Weak ---
    add("drink_strong_l2_27", V3, "Drink.Strong", 2, 27, False, "DA_FamAnim_Drink_Strong_B_00", [7, 2])
    add("drink_strong_l4_0", V3, "Drink.Strong", 4, 0, True, "DA_FamAnim_Drink_Strong_C_00", [7, 5])
    add("drink_strong_l5_false_35", V3, "Drink.Strong", 5, 35, False, "DA_FamAnim_Drink_Strong_A_00", [7, 6])
    add("drink_strong_l5_false_36", V3, "Drink.Strong", 5, 36, False, "DA_FamAnim_Drink_Strong_B_00", [7, 7])
    add("drink_strong_l5_true_0", V3, "Drink.Strong", 5, 0, True, "DA_FamAnim_Drink_Strong_C_00", [7, 8])
    add("drink_weak_l3_26", V3, "Drink.Weak", 3, 26, False, "DA_FamAnim_Drink_Weak_A_00", [6, 3])
    add("drink_weak_l3_27", V3, "Drink.Weak", 3, 27, True, "DA_FamAnim_Drink_Weak_B_00", [6, 4])
    add("drink_weak_l5_true_0", V3, "Drink.Weak", 5, 0, True, "DA_FamAnim_Drink_Weak_C_00", [6, 8])
    add("demo_drink_strong_l2_27", DEMO, "Drink.Strong", 2, 27, False, "DA_FamAnim_Drink_Strong_B_00", [4, 2])
    add("demo_drink_strong_l3_fallback", DEMO, "Drink.Strong", 3, 0, False, FALLBACK_IDLE, [4], None, True)

    # --- Result.Strong ---
    add("result_strong_l1_0", V3, "Result.Strong", 1, 0, False, "DA_FamAnim_Result_A_00", [5, 0])
    add("result_strong_l2_26", V3, "Result.Strong", 2, 26, True, "DA_FamAnim_Result_A_00", [5, 1])
    add("result_strong_l2_27", V3, "Result.Strong", 2, 27, True, "DA_FamAnim_Result_B_00", [5, 2])
    add("result_strong_l3_26", V3, "Result.Strong", 3, 26, False, "DA_FamAnim_Result_A_00", [5, 3])
    add("result_strong_l3_27", V3, "Result.Strong", 3, 27, False, "DA_FamAnim_Result_B_00", [5, 4])
    add("result_strong_l3_40", V3, "Result.Strong", 3, 40, False, "DA_FamAnim_Result_B_00", [5, 4])
    add("result_strong_l3_41", V3, "Result.Strong", 3, 41, False, "DA_FamAnim_Result_C_00", [5, 5])
    add("result_strong_l4_0", V3, "Result.Strong", 4, 0, False, "DA_FamAnim_Idle_C_07", [5, 6])
    add("result_strong_l5_false_35", V3, "Result.Strong", 5, 35, False, "DA_FamAnim_Result_A_00", [5, 7])
    add("result_strong_l5_false_36", V3, "Result.Strong", 5, 36, False, "DA_FamAnim_Result_B_00", [5, 8])
    add("result_strong_l5_false_54", V3, "Result.Strong", 5, 54, False, "DA_FamAnim_Result_B_00", [5, 8])
    add("result_strong_l5_false_55", V3, "Result.Strong", 5, 55, False, "DA_FamAnim_Result_C_00", [5, 9])
    add("result_strong_l5_true_0", V3, "Result.Strong", 5, 0, True, "DA_FamAnim_Idle_C_07", [5, 10])
    add("result_strong_l5_true_999", V3, "Result.Strong", 5, 999, True, "DA_FamAnim_Idle_C_07", [5, 10])

    # --- Result.Weak ---
    add("result_weak_l1_0", V3, "Result.Weak", 1, 0, False, "DA_FamAnim_Result_B_01", [4, 0])
    add("result_weak_l2_26", V3, "Result.Weak", 2, 26, False, "DA_FamAnim_Result_A_01", [4, 1])
    add("result_weak_l2_27", V3, "Result.Weak", 2, 27, False, "DA_FamAnim_Result_B_01", [4, 2])
    add("result_weak_l3_41", V3, "Result.Weak", 3, 41, False, "DA_FamAnim_Result_C_01", [4, 5])
    add("result_weak_l4_100", V3, "Result.Weak", 4, 100, True, "DA_FamAnim_Idle_C_02", [4, 6])
    add("result_weak_l5_false_54", V3, "Result.Weak", 5, 54, False, "DA_FamAnim_Result_B_01", [4, 8])
    add("result_weak_l5_false_55", V3, "Result.Weak", 5, 55, False, "DA_FamAnim_Result_C_01", [4, 9])
    add("result_weak_l5_true_0", V3, "Result.Weak", 5, 0, True, "DA_FamAnim_Idle_C_02", [4, 10])

    # --- Puke ---
    add("puke_l1", V3, "Puke", 1, 0, False, "DA_FamAnim_Puke_00", [9, 0])
    add("puke_l2", V3, "Puke", 2, 999, True, "DA_FamAnim_Puke_01", [9, 1])
    add("puke_l3", V3, "Puke", 3, 0, True, "DA_FamAnim_Puke_02", [9, 2])
    add("puke_l4", V3, "Puke", 4, 0, False, "DA_FamAnim_Puke_04", [9, 3])
    add("puke_l5_false", V3, "Puke", 5, 100, False, "DA_FamAnim_Puke_02", [9, 4])
    add("puke_l5_true", V3, "Puke", 5, 100, True, "DA_FamAnim_Idle_C_04", [9, 5])
    add("demo_puke_l1", DEMO, "Puke", 1, 0, False, "DA_FamAnim_Puke_00", [6, 0])
    add("demo_puke_l2", DEMO, "Puke", 2, 0, False, "DA_FamAnim_Puke_01", [6, 1])
    add("demo_puke_l3_fallback", DEMO, "Puke", 3, 0, False, FALLBACK_IDLE, [6], None, True)

    # --- Suggest / Suggest.Yes ---
    add("suggest_l1", V3, "Suggest", 1, 999, True, "DA_FamAnim_Suggest_A_00", [10, 0])
    add("suggest_l2_27", V3, "Suggest", 2, 27, False, "DA_FamAnim_Suggest_B_00", [10, 2])
    add("suggest_l3_41", V3, "Suggest", 3, 41, False, "DA_FamAnim_Suggest_C_00", [10, 5])
    add("suggest_l4", V3, "Suggest", 4, 0, False, "DA_FamAnim_Idle_C_05", [10, 6])
    add("suggest_l5_false_35", V3, "Suggest", 5, 35, False, "DA_FamAnim_Suggest_A_00", [10, 7])
    add("suggest_l5_false_36", V3, "Suggest", 5, 36, False, "DA_FamAnim_Suggest_B_00", [10, 8])
    add("suggest_l5_false_55", V3, "Suggest", 5, 55, False, "DA_FamAnim_Suggest_C_00", [10, 9])
    add("suggest_l5_true_0", V3, "Suggest", 5, 0, True, "DA_FamAnim_Idle_C_05", [10, 10])
    add("suggest_yes_l1", V3, "Suggest.Yes", 1, 0, False, "DA_FamAnim_Suggest_Yes_A_00", [11, 0])
    add("suggest_yes_l4", V3, "Suggest.Yes", 4, 0, False, "DA_FamAnim_Idle_C_06", [11, 6])
    add("suggest_yes_l5_false_36", V3, "Suggest.Yes", 5, 36, False, "DA_FamAnim_Suggest_Yes_B_00", [11, 8])
    add("suggest_yes_l5_false_55", V3, "Suggest.Yes", 5, 55, False, "DA_FamAnim_Suggest_Yes_C_00", [11, 9])
    add("suggest_yes_l5_true_10", V3, "Suggest.Yes", 5, 10, True, "DA_FamAnim_Idle_C_06", [11, 10])
    add("demo_suggest_l2_26", DEMO, "Suggest", 2, 26, False, "DA_FamAnim_Suggest_A_00", [7, 1])
    add("demo_suggest_l2_27", DEMO, "Suggest", 2, 27, False, "DA_FamAnim_Suggest_B_00", [7, 2])
    add("demo_suggest_l3_fallback", DEMO, "Suggest", 3, 0, False, FALLBACK_IDLE, [7], None, True)

    # --- Idle base numeric rows (with CurrentPhase output) ---
    idle_base = [
        ("idle_l1_0", 1, 0, False, 0, "DA_FamAnim_Idle_A_00", 0.0),
        ("idle_l1_8", 1, 8, False, 0, "DA_FamAnim_Idle_A_00", 0.0),
        ("idle_l1_9", 1, 9, True, 1, "DA_FamAnim_Idle_A_02", 1.0),
        ("idle_l1_999", 1, 999, True, 1, "DA_FamAnim_Idle_A_02", 1.0),
        ("idle_l2_8", 2, 8, False, 2, "DA_FamAnim_Idle_A_00", 0.0),
        ("idle_l2_9", 2, 9, False, 3, "DA_FamAnim_Idle_A_02", 1.0),
        ("idle_l2_26", 2, 26, False, 3, "DA_FamAnim_Idle_A_02", 1.0),
        ("idle_l2_27", 2, 27, False, 4, "DA_FamAnim_Idle_B_01", 2.0),
        ("idle_l3_13", 3, 13, False, 5, "DA_FamAnim_Idle_A_00", 0.0),
        ("idle_l3_14", 3, 14, False, 6, "DA_FamAnim_Idle_A_02", 1.0),
        ("idle_l3_26", 3, 26, False, 6, "DA_FamAnim_Idle_A_02", 1.0),
        ("idle_l3_27", 3, 27, False, 7, "DA_FamAnim_Idle_B_01", 2.0),
        ("idle_l3_40", 3, 40, False, 7, "DA_FamAnim_Idle_B_01", 2.0),
        ("idle_l3_41", 3, 41, False, 8, "DA_FamAnim_Idle_B_00", 3.0),
        ("idle_l3_999", 3, 999, False, 8, "DA_FamAnim_Idle_B_00", 3.0),
        ("idle_l4_0", 4, 0, False, 9, "DA_FamAnim_Idle_C_03", 4.0),
        ("idle_l4_35", 4, 35, True, 9, "DA_FamAnim_Idle_C_03", 4.0),
        ("idle_l4_36", 4, 36, False, 10, "DA_FamAnim_Idle_C_01", 4.0),
        ("idle_l5_false_0", 5, 0, False, 11, "DA_FamAnim_Idle_A_00", 0.0),
        ("idle_l5_false_18", 5, 18, False, 11, "DA_FamAnim_Idle_A_00", 0.0),
        ("idle_l5_false_19", 5, 19, False, 12, "DA_FamAnim_Idle_A_02", 1.0),
        ("idle_l5_false_35", 5, 35, False, 12, "DA_FamAnim_Idle_A_02", 1.0),
        ("idle_l5_false_36", 5, 36, False, 13, "DA_FamAnim_Idle_B_01", 2.0),
        ("idle_l5_false_54", 5, 54, False, 13, "DA_FamAnim_Idle_B_01", 2.0),
        ("idle_l5_false_55", 5, 55, False, 14, "DA_FamAnim_Idle_B_00", 3.0),
        ("idle_l5_false_999", 5, 999, False, 14, "DA_FamAnim_Idle_B_00", 3.0),
        ("idle_l5_true_0", 5, 0, True, 15, "DA_FamAnim_Idle_C_03", 4.0),
        ("idle_l5_true_35", 5, 35, True, 15, "DA_FamAnim_Idle_C_03", 4.0),
        ("idle_l5_true_36", 5, 36, True, 16, "DA_FamAnim_Idle_C_01", 4.0),
        ("idle_l5_true_999", 5, 999, True, 16, "DA_FamAnim_Idle_C_01", 4.0),
    ]
    for name, lvl, alc, flag, row, result, phase in idle_base:
        add(name, V3, "Idle", lvl, alc, flag, result, [3, row], phase, False)

    add("idle_l2_negative_fallback", V3, "Idle", 2, -5, False, FALLBACK_IDLE, [3], 0.0, True)
    add("idle_l5_negative_false_fallback", V3, "Idle", 5, -1, False, FALLBACK_IDLE, [3], 0.0, True)
    add("idle_l0_fallback", V3, "Idle", 0, 0, False, FALLBACK_IDLE, [3], 0.0, True)

    # --- Idle subtag STANDBY rows (row order 17..32) ---
    for idx, sub in enumerate(IDLE_SUBTAGS):
        result = STANDBY_RESULTS[idx]
        row = 17 + idx
        add(f"idle_subtag_{sub.split('.')[-1].lower()}", V3, sub, 5, 999, True, result, [3, row], 0.0)
    # Explicit low-level check that tag rows beat numeric edge cases and ignore numbers.
    add("idle_smile_l1_5_false", V3, "Idle.Smile", 1, 5, False, "DA_FamAnim_STANDBY_A_TYPEA_02", [3, 18], 0.0)
    add("idle_default_l4_999_true", V3, "Idle.Default", 4, 999, True, "DA_FamAnim_STANDBY_A_TYPEA_01", [3, 17], 0.0)
    add("idle_blink_l1_9_false", V3, "Idle.Blink", 1, 9, False, "DA_FamAnim_STANDBY_A_TYPEA_MABATAKI", [3, 32], 0.0)

    # --- Demo Idle subtable (first 5 numeric rows + 16 STANDBY rows) ---
    add("demo_idle_l1_0", DEMO, "Idle", 1, 0, False, "DA_FamAnim_Idle_A_00", [0, 0], 0.0)
    add("demo_idle_l1_9", DEMO, "Idle", 1, 9, True, "DA_FamAnim_Idle_A_02", [0, 1], 1.0)
    add("demo_idle_l2_27", DEMO, "Idle", 2, 27, False, "DA_FamAnim_Idle_B_01", [0, 4], 2.0)
    add("demo_idle_l3_fallback", DEMO, "Idle", 3, 10, False, FALLBACK_IDLE, [0], 0.0, True)
    add("demo_idle_smile", DEMO, "Idle.Smile", 5, 999, True, "DA_FamAnim_STANDBY_A_TYPEA_02", [0, 6], 0.0)
    add("demo_idle_blink", DEMO, "Idle.Blink", 5, 999, True, "DA_FamAnim_STANDBY_A_TYPEA_MABATAKI", [0, 20], 0.0)

    return cases


def run_self_test(manifest: dict, verbose: bool = False) -> dict:
    tables = manifest["choosers"]["tables"]
    cases = build_self_test_cases()
    failures = []
    exact_invariant_failures = []
    results = []
    for case in cases:
        table = tables[case["table"]]
        res = evaluate(table, case["tags"], case["level"], case["alcohol"], case["multiple_of_ten"], hierarchy=True)
        res_exact = evaluate(table, case["tags"], case["level"], case["alcohol"], case["multiple_of_ten"], hierarchy=False)
        phase = (res.get("outputs") or {}).get("CurrentPhase")
        ok = (
            res["result"] == case["expected_result"]
            and _row_path(res) == case["expected_path"]
            and phase == case["expected_phase"]
            and res["fallback_used"] == case["expected_fallback"]
        )
        invariant = (
            res_exact["result"] == res["result"]
            and _row_path(res_exact) == _row_path(res)
            and (res_exact.get("outputs") or {}) == (res.get("outputs") or {})
            and res_exact["fallback_used"] == res["fallback_used"]
        )
        if not invariant:
            exact_invariant_failures.append(case["name"])
        entry = {
            "name": case["name"],
            "table": case["table"],
            "tag": case["tags"][0],
            "level": case["level"],
            "alcohol": case["alcohol"],
            "multiple_of_ten": case["multiple_of_ten"],
            "expected": {
                "result": case["expected_result"],
                "path": case["expected_path"],
                "phase": case["expected_phase"],
                "fallback": case["expected_fallback"],
            },
            "actual": {
                "result": res["result"],
                "path": _row_path(res),
                "phase": phase,
                "fallback": res["fallback_used"],
                "outputs": res.get("outputs") or {},
            },
            "ok": ok,
            "exact_only_equivalent": invariant,
        }
        results.append(entry)
        if not ok:
            failures.append(entry)
        if verbose:
            status = "PASS" if ok else "FAIL"
            print(f"[{status}] {case['name']}: {res['result']} path={_row_path(res)} phase={phase} fallback={res['fallback_used']}")
    summary = {
        "schema": "dgps4.fam-chooser-eval.v1",
        "manifest": {
            "schema": manifest.get("schema"),
            "generator_version": manifest.get("generator_version"),
        },
        "tables": sorted(tables.keys()),
        "cases": len(cases),
        "passed": len(cases) - len(failures),
        "failed": len(failures),
        "exact_only_invariance": {
            "cases_checked": len(cases),
            "mismatches": exact_invariant_failures,
        },
        "by_table": {
            t: {
                "cases": sum(1 for c in cases if c["table"] == t),
                "passed": sum(1 for r in results if r["table"] == t and r["ok"]),
            }
            for t in sorted(tables.keys())
        },
        "failures": failures,
        "results": results,
    }
    return summary


def parse_bool(text: str) -> bool:
    low = text.strip().lower()
    if low in ("1", "true", "t", "yes", "y"):
        return True
    if low in ("0", "false", "f", "no", "n"):
        return False
    raise argparse.ArgumentTypeError(f"expected true/false, got {text!r}")


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--manifest", default=str(DEFAULT_MANIFEST), help="path to fam_animations.json")
    ap.add_argument("--verbose", action="store_true", help="print one line per self-test vector")
    ap.add_argument("--json-out", help="write full JSON result to this path")
    ap.add_argument("--quiet", action="store_true", help="suppress stdout summary")
    ap.add_argument("--table", default=None, help="table name for a single ad-hoc query")
    ap.add_argument("--tag", action="append", default=None, help="input GameplayTag (repeatable or comma-separated)")
    ap.add_argument("--level", type=int, default=None, help="CurrentGameLevel input")
    ap.add_argument("--alcohol", type=float, default=None, help="AlcoholCurrent input")
    ap.add_argument("--bool", dest="bool_val", type=parse_bool, default=None, help="bIsMultipleOfTenRound input")
    ap.add_argument("--no-hierarchy", action="store_true", help="disable hierarchical tag matching (exact equality only)")
    args = ap.parse_args(argv)

    manifest = json.loads(Path(args.manifest).read_text(encoding="utf-8"))
    tables = manifest["choosers"]["tables"]

    adhoc = any(x is not None for x in (args.table, args.tag, args.level, args.alcohol, args.bool_val))
    if adhoc:
        table_name = args.table or "CT_MovieSource_Fam_V3"
        if table_name not in tables:
            ap.error(f"unknown table {table_name!r}; available: {sorted(tables)}")
        if not args.tag:
            ap.error("--tag is required for an ad-hoc query")
        tags = []
        for raw in args.tag:
            tags.extend(x.strip() for x in raw.split(",") if x.strip())
        if not tags:
            ap.error("--tag must contain at least one tag")
        for flag, attr in (("--level", "level"), ("--alcohol", "alcohol"), ("--bool", "bool_val")):
            if getattr(args, attr) is None:
                ap.error(f"{flag} is required for an ad-hoc query")
        res = evaluate(tables[table_name], tags, args.level, args.alcohol, args.bool_val, hierarchy=not args.no_hierarchy)
        payload = {"schema": "dgps4.fam-chooser-eval.query.v1", "evaluation": res}
        if args.json_out:
            Path(args.json_out).write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
        if not args.quiet:
            print(json.dumps(payload, indent=2))
        return 0

    summary = run_self_test(manifest, verbose=args.verbose)
    if args.json_out:
        Path(args.json_out).write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    if not args.quiet:
        compact = {k: v for k, v in summary.items() if k not in ("results", "failures")}
        print(json.dumps(compact, indent=2))
    if summary["failed"] or summary["exact_only_invariance"]["mismatches"]:
        for failure in summary["failures"]:
            print(f"FAIL {failure['name']}: expected {failure['expected']} actual {failure['actual']}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
