#!/usr/bin/env python3
"""p07 deterministic validator / vector emitter for scoring, difficulty, rank and result flow.

Usage:
    python tools/gameplay/p07_validate.py --emit-vectors
    python tools/gameplay/p07_validate.py
    python tools/gameplay/p07_validate.py --exe
    python tools/gameplay/p07_validate.py --exe "C:\\path\\to\\Shipping.exe"

Checks:
  * DATA_SOURCE_SHA256 hashes of the five cooked data extracts (always);
  * every vector in analysis/gameplay/scoring_vectors.json against the current
    CASES/RUNNERS in tools/gameplay/p07_vectors.py and the recovered reference
    model tools/gameplay/p07_scoring_model.py;
  * independent known-constant assertions (exe-derived constants, real data
    boundaries, critical formulas);
  * analysis/gameplay/scoring_recovered.json covers H1-H10 and U01-U20, cites
    only existing vectors/blockers, and resolves/blockers consistently;
  * optionally (--exe): shipping exe SHA-256/size, PE image base, every
    FUNCTION_FINGERPRINTS 16-byte entry and every EXE_DATA_CHECKS byte range.

Pure stdlib; no network calls.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import struct
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

REPO_ROOT = Path(__file__).resolve().parents[2]
TOOLS_GAMEPLAY = REPO_ROOT / "tools" / "gameplay"
if str(TOOLS_GAMEPLAY) not in sys.path:
    sys.path.insert(0, str(TOOLS_GAMEPLAY))

import p07_scoring_model as m  # noqa: E402
import p07_vectors as pv  # noqa: E402

VECTORS_PATH = REPO_ROOT / "analysis" / "gameplay" / "scoring_vectors.json"
RECOVERED_PATH = REPO_ROOT / "analysis" / "gameplay" / "scoring_recovered.json"
MODEL_PATH = TOOLS_GAMEPLAY / "p07_scoring_model.py"
DEFAULT_EXE = Path(
    r"C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64"
    r"\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe"
)
EXPECTED_IMAGE_BASE = 0x140000000

REQUIRED_ITEMS = [f"H{i}" for i in range(1, 11)] + [f"U{i:02d}" for i in range(1, 21)]


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def canonical(obj: Any) -> Any:
    return json.loads(json.dumps(obj, ensure_ascii=False, sort_keys=True))


def run_case(case: Dict[str, Any]) -> Any:
    runner = pv.RUNNERS.get(case["runner"])
    if runner is None:
        raise KeyError(f"unknown runner {case['runner']!r}")
    return canonical(runner(canonical(case["inputs"])))


# ---------------------------------------------------------------------------
# Data source hashes
# ---------------------------------------------------------------------------

def check_data_sources() -> Tuple[List[str], int]:
    errors: List[str] = []
    checks = 0
    for rel, expected in sorted(m.DATA_SOURCE_SHA256.items()):
        path = REPO_ROOT / rel
        checks += 1
        if not path.exists():
            errors.append(f"missing data source {rel}")
            continue
        actual = sha256_file(path)
        if actual != expected:
            errors.append(f"data source hash mismatch {rel}: {actual} != {expected}")
    return errors, checks


# ---------------------------------------------------------------------------
# Vectors
# ---------------------------------------------------------------------------

def build_vectors_doc() -> Dict[str, Any]:
    vectors = []
    seen = set()
    by_unit: Dict[str, int] = {}
    for case in pv.CASES:
        cid = case["id"]
        if cid in seen:
            raise ValueError(f"duplicate vector id {cid}")
        seen.add(cid)
        entry = {
            "id": cid,
            "units": list(case["units"]),
            "runner": case["runner"],
            "inputs": canonical(case["inputs"]),
            "expected": run_case(case),
        }
        vectors.append(entry)
        for unit in case["units"]:
            by_unit[unit] = by_unit.get(unit, 0) + 1
    return canonical({
        "schema": "dgps4.p07.scoring-vectors.v1",
        "task": "p07",
        "generated_by": "tools/gameplay/p07_validate.py --emit-vectors",
        "model": "tools/gameplay/p07_scoring_model.py",
        "model_sha256": sha256_file(MODEL_PATH),
        "vectors_module": "tools/gameplay/p07_vectors.py",
        "exe": {
            "file": "PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe",
            "sha256": m.SHIPPING_EXE_SHA256,
            "size_bytes": m.SHIPPING_EXE_SIZE,
        },
        "data_sources_sha256": m.DATA_SOURCE_SHA256,
        "summary": {"total": len(vectors), "by_unit": dict(sorted(by_unit.items()))},
        "vectors": vectors,
    })


def emit_vectors() -> int:
    doc = build_vectors_doc()
    text = json.dumps(doc, ensure_ascii=False, indent=1, sort_keys=True) + "\n"
    VECTORS_PATH.parent.mkdir(parents=True, exist_ok=True)
    VECTORS_PATH.write_text(text, encoding="utf-8", newline="\n")
    print(f"WROTE {VECTORS_PATH.relative_to(REPO_ROOT)} "
          f"vectors={doc['summary']['total']} bytes={len(text.encode('utf-8'))}")
    return 0


def check_vectors() -> Tuple[List[str], Dict[str, Any]]:
    errors: List[str] = []
    info: Dict[str, Any] = {}
    if not VECTORS_PATH.exists():
        return [f"vectors file missing: {VECTORS_PATH.relative_to(REPO_ROOT)}"], info
    doc = json.loads(VECTORS_PATH.read_text(encoding="utf-8"))
    if doc.get("schema") != "dgps4.p07.scoring-vectors.v1":
        errors.append("vectors schema mismatch")
    if doc.get("task") != "p07":
        errors.append("vectors task mismatch")
    if doc.get("model_sha256") != sha256_file(MODEL_PATH):
        errors.append("vectors model_sha256 does not match current p07_scoring_model.py")
    stored = doc.get("vectors") or []
    stored_by_id = {v.get("id"): v for v in stored}
    if len(stored_by_id) != len(stored):
        errors.append("duplicate vector ids in scoring_vectors.json")
    case_ids = [c["id"] for c in pv.CASES]
    if len(set(case_ids)) != len(case_ids):
        errors.append("duplicate vector ids in p07_vectors.CASES")
    if set(stored_by_id) != set(case_ids):
        missing = sorted(set(case_ids) - set(stored_by_id))
        extra = sorted(set(stored_by_id) - set(case_ids))
        if missing:
            errors.append(f"vectors missing from file: {missing[:8]} (+{max(0, len(missing)-8)})")
        if extra:
            errors.append(f"stale vectors in file: {extra[:8]} (+{max(0, len(extra)-8)})")
    passed = 0
    failed_ids: List[str] = []
    by_unit: Dict[str, int] = {}
    for case in pv.CASES:
        cid = case["id"]
        for unit in case["units"]:
            by_unit[unit] = by_unit.get(unit, 0) + 1
        sv = stored_by_id.get(cid)
        if sv is None:
            continue
        try:
            actual = run_case(case)
        except Exception as exc:  # noqa: BLE001
            errors.append(f"{cid}: runner raised {type(exc).__name__}: {exc}")
            failed_ids.append(cid)
            continue
        meta_ok = (sv.get("units") == case["units"]
                   and sv.get("runner") == case["runner"]
                   and canonical(sv.get("inputs")) == canonical(case["inputs"]))
        if not meta_ok:
            errors.append(f"{cid}: stored definition differs from p07_vectors.CASES")
            failed_ids.append(cid)
            continue
        if canonical(sv.get("expected")) != actual:
            errors.append(f"{cid}: expected mismatch")
            failed_ids.append(cid)
            continue
        passed += 1
    summary = doc.get("summary") or {}
    if summary.get("total") != len(stored):
        errors.append("vectors summary.total mismatch")
    if summary.get("by_unit") != dict(sorted(by_unit.items())):
        errors.append("vectors summary.by_unit mismatch")
    info = {
        "total": len(stored), "passed": passed, "failed": len(failed_ids),
        "failed_ids": failed_ids, "by_unit": dict(sorted(by_unit.items())),
    }
    return errors, info


# ---------------------------------------------------------------------------
# Independent known-constant assertions
# ---------------------------------------------------------------------------

def check_known_constants() -> Tuple[List[str], int]:
    errors: List[str] = []
    checks = 0

    def eq(name: str, actual: Any, expected: Any) -> None:
        nonlocal checks
        checks += 1
        if canonical(actual) != canonical(expected):
            errors.append(f"{name}: got {actual!r}, expected {expected!r}")

    rows = m.load_level_rows()
    rule = m.Rule()
    eq("player level row count", len(rows), 20)
    eq("row1 AlcoholMax", rows[0]["AlcoholMax"], 15)
    eq("row20 XP", rows[-1]["XPToThisLevel"], 125)
    eq("row20 hard XP", rows[-1]["XPToThisLevelHard"], 191)
    eq("row20 LP", rows[-1]["LP"], 3)
    eq("max player level real", m.max_player_level(rows, rule), 20)
    eq("max player level override 5", m.max_player_level(rows, m.Rule({"0x180": 5})), 5)
    eq("cumulative normal row2", m.get_cumulative_xp_table(rows, 0, rule)[1], 30)
    eq("cumulative normal sum", sum(r["XPToThisLevel"] for r in rows),
       m.get_cumulative_xp_table(rows, 0, rule)[-1])
    eq("cumulative hard sum", sum(max(r["XPToThisLevelHard"], r["XPToThisLevel"]) for r in rows),
       m.get_cumulative_xp_table(rows, 1, rule)[-1])
    eq("level threshold 29", m.calc_level_for_xp(29, 0, rows, rule), 1)
    eq("level threshold 30", m.calc_level_for_xp(30, 0, rows, rule), 2)
    eq("level threshold 62", m.calc_level_for_xp(62, 0, rows, rule), 2)
    eq("level threshold 63", m.calc_level_for_xp(63, 0, rows, rule), 3)
    eq("level threshold hard 32", m.calc_level_for_xp(32, 1, rows, rule), 1)
    eq("level threshold hard 33", m.calc_level_for_xp(33, 1, rows, rule), 2)
    eq("level threshold hard 70", m.calc_level_for_xp(70, 1, rows, rule), 2)
    eq("level threshold hard 71", m.calc_level_for_xp(71, 1, rows, rule), 3)
    eq("effective xp hard default mult1", m.effective_total_xp(37, 1, rule), 37)
    eq("effective xp hard mult1.5 floor", m.effective_total_xp(39, 1,
       m.Rule({"modifiers": {"XPMultiplier": 1.5}})), 58)
    eq("rule TrickCancelButtonZOrder default", rule.i32(0xD8), 100)
    eq("rule InitialCoins default", rule.i32(0xDC), 100)
    eq("rule ChallengeInitialCoins default", rule.i32(0xE0), 300)
    eq("rule MaxCoins default", rule.i32(0xE4), 999)
    eq("rule HandDiscardCoinPerCard default", rule.i32(0xE8), 20)
    eq("rule OverkillAlcoholMargin default", rule.i32(0xEC), 10)
    eq("rule OverkillCoinPerAlcohol default", rule.i32(0xF0), 5)
    eq("rule InitialAlcoholMax shipped", rule.i32(0xF4), 14)
    eq("rule MaxAlcoholMax default", rule.i32(0xF8), 99)
    eq("rule AlcoholUpdateEffectDuration CDO interval/range",
       [rule.f(0x1B8), rule.f(0x1BC), rule.i32(0x1FC), rule.i32(0x200)],
       [0.5, 1.0, 1, 5])
    eq("rule GameLevelDatas count", rule.i32(0x120), 5)
    eq("rule MaxPlayerLevelOverride default", rule.i32(0x180), 0)
    ra = m.load_rule_asset()
    eq("rule asset InitialAlcoholMax", ra.get("InitialAlcoholMax"), 14)
    eq("rule asset HardModifiers FamAlcoholMaxMultiplier",
       ra["HardModifiers"].get("FamAlcoholMaxMultiplier"), 1.5)
    eq("rule asset HardModifiers combo 0006 multiplier",
       ra["HardModifiers"]["FamSkillComboWeightMultipliers"][0]["Multiplier"], 2.0)
    eq("default difficulty modifiers block floats",
       [m.DEFAULT_MODIFIERS_OFFSETS[o] for o in sorted(m.DEFAULT_MODIFIERS_OFFSETS)],
       [1.0] * 7)

    eq("difficulty normal", m.get_difficulty(m.PlayerState(difficulty=0, current_game_level=1), rule), 0)
    eq("difficulty final level forces hard",
       m.get_difficulty(m.PlayerState(difficulty=0, current_game_level=5), rule), 1)
    eq("difficulty demo forces normal",
       m.get_difficulty(m.PlayerState(difficulty=1, current_game_level=5), rule, True), 0)
    eq("preview start", m.get_difficulty_preview(m.PlayerState(total_xp=0, level=1, coin=300),
                                                0, rows, rule),
       [1, 20, 0, 300, 15, 0, 0, 2, 0, 0, 0, 0])

    eq("coin gain", m.add_coin(m.PlayerState(coin=100), 50, rule, True), 150)
    st = m.PlayerState(coin=10)
    m.add_coin(st, -10, rule, True)
    eq("coin zero clamp", st.coin, 0)
    eq("coin zero event", [e[0] for e in st.events if e[0] == "COIN_ZERO"], ["COIN_ZERO"])

    eq("victory reward default", m.calc_victory_coin_reward(
        {"alcohol": 20, "alcohol_max": 50}, {"alcohol": 10}, None, rule)["reward"], 60)
    eq("victory reward level mult3", m.calc_victory_coin_reward(
        {"alcohol": 20, "alcohol_max": 50}, {"alcohol": 10}, 3, rule)["reward"], 90)
    eq("victory reward overkill", m.calc_victory_coin_reward(
        {"alcohol": 60, "alcohol_max": 40}, {"alcohol": 10}, None, rule,
        player_status={"byte_0x120": 0})["reward"], 240)
    eq("victory multiplier floor", m.apply_coin_gained_multiplier(60, 1.1, 1.1), 72)

    eq("deck bonus empty", m.calc_drink_deck_bonus([])["bonus"], 0)
    eq("deck bonus single special", m.calc_drink_deck_bonus([{"alcohol": 7, "is_special": 1}])["bonus"], 12)
    eq("deck bonus pair 1.5", m.calc_drink_deck_bonus([{"alcohol": 3}, {"alcohol": 3}])["bonus"], 9)
    eq("deck bonus triple 2x", m.calc_drink_deck_bonus(
        [{"alcohol": 3}, {"alcohol": 3}, {"alcohol": 3}])["bonus"], 18)
    eq("deck bonus mixed pair trunc", m.calc_drink_deck_bonus(
        [{"alcohol": 3}, {"alcohol": 3}, {"alcohol": 1}])["bonus"], 10)

    eq("signed +28", m.make_signed_number_text(28, False), "+28")
    eq("signed + 28", m.make_signed_number_text(28, True), "+ 28")
    eq("signed -28", m.make_signed_number_text(-28, False), "-28")
    eq("signed - 28", m.make_signed_number_text(-28, True), "- 28")
    eq("signed 0", m.make_signed_number_text(0, False), "+0")
    eq("signed intmin", m.make_signed_number_text(-2147483648, False), "-2,147,483,648")

    sk = m.load_skill_items()
    eq("skill item count", len(sk), 18)
    eq("rank thresholds item1", m.build_rank_thresholds(sk[1], 20), [1, 13, 25, 37])
    eq("rank thresholds item9 offset", m.build_rank_thresholds(sk[9], 20), [16, 17, 18, 19])
    eq("rank req value 13", m.rank_req_value(13, 1.0, 0, 0), 13)
    eq("rank req value 1 scale2", m.rank_req_value(1, 2.0, 0, 0), 2)
    eq("effective rank item1 current36", m.get_effective_trick_rank(
        True, sk[1], 3, True, True, True, True, True, True, 36, 20, 1.0, 0), 2)
    eq("effective rank item1 current37", m.get_effective_trick_rank(
        True, sk[1], 3, True, True, True, True, True, True, 37, 20, 1.0, 0), 3)

    eq("retry text hide", m.resolve_retry_button_text(True, "X", "D"), "")
    eq("retry text override", m.resolve_retry_button_text(False, "X", "D"), "X")
    eq("retry open options default", m.get_retry_open_level_options(), "From=NewGame?")
    eq("retry open options challenge", m.get_retry_open_level_options(challenge_flag_3f0=1), "")
    eq("challenge check true", m.challenge_check(True, 1), True)
    eq("is level up only low byte", m.is_level_up_only(0x101), True)
    eq("set level up only preserves high", m.set_level_up_only(0x1234, True), 0x1201)

    levels = pv.LEVELS
    eq("game level count", len(levels), 5)
    eq("level indices", [lv["level_index"] for lv in levels], [1, 2, 3, 4, 5])
    eq("L5 round count", len(levels[4]["norm"]["rounds"]), 99)
    eq("L5 last round", levels[4]["norm"]["rounds"][-1],
       {"InternalLevel": 12, "FamTableLevel": 3, "FamAlcoholMax": 258, "RerollCostBaseOverride": 60})
    sm = m.SearchState(owned=["KEY_SILVER"])
    prog = m.GameProgress(current_level=1, win_count=0)
    eq("evaluate L1 silver", m.evaluate_advance_condition(levels, sm, prog), True)
    prog5 = m.GameProgress(current_level=5, win_count=98)
    eq("evaluate L5 98 false", m.evaluate_advance_condition(levels, m.SearchState(), prog5), False)
    prog5.win_count = 99
    eq("evaluate L5 99 true", m.evaluate_advance_condition(levels, m.SearchState(), prog5), True)

    eq("overkill ctor slide", m.OVERKILL_WIDGET_DEFAULTS["SlideInDuration"], 0.15)
    eq("overkill ctor offset", m.OVERKILL_WIDGET_DEFAULTS["SlideInOffsetX"], -120.0)
    eq("overkill ctor fade", m.OVERKILL_WIDGET_DEFAULTS["FadeOutDuration"], 0.2)
    eq("overkill cdo band position", m.OVERKILL_WIDGET_DEFAULTS["cdo_serialized"]["BandPosition"], [36.0, 290.0])
    eq("wb coin step 10->60", m.wb_coin_step(10, 60), 2)
    eq("wb coin tick 10->60", m.wb_coin_tick(10, 60), 12)
    eq("wb coin step diff26", m.wb_coin_step(0, 26), 2)

    # U13 GetAlcoholUpdateEffectDuration 0x144de95d0 SSE lerp (CDO defaults
    # interval [0.5f,1.0f], count range [1,5]) and CountUpPlayRate UMG.
    eq("duration defaults len0..6",
       [m.alcohol_update_effect_duration(n) for n in range(7)],
       [0.5, 0.5, 0.625, 0.75, 0.875, 1.0, 1.0])
    eq("duration negative count clamps low", m.alcohol_update_effect_duration(-5), 0.5)
    eq("duration custom interval/range",
       m.alcohol_update_effect_duration(7, 0.2, 0.6, 3, 11), 0.40000003576278687)
    eq("duration non-dyadic float32 order",
       m.alcohol_update_effect_duration(3, 0.1, 0.7), 0.3999999761581421)
    eq("duration zero range 0/0 NaN saturates high",
       m.alcohol_update_effect_duration(5, 0.5, 1.0, 5, 5), 1.0)
    eq("duration zero range +inf saturates high",
       m.alcohol_update_effect_duration(9, 0.5, 1.0, 5, 5), 1.0)
    eq("duration zero range -inf saturates low",
       m.alcohol_update_effect_duration(2, 0.5, 1.0, 5, 5), 0.5)
    eq("duration negative range",
       m.alcohol_update_effect_duration(7, 0.5, 1.0, 10, 5), 0.800000011920929)
    eq("duration int32 wrap range",
       m.alcohol_update_effect_duration(0, 0.5, 1.0, -2147483648, 2147483647), 1.0)
    eq("board rate positive", m.board_count_up_play_rate(10, 0.5, 2.5), 2.0)
    eq("board rate zero length fallback", m.board_count_up_play_rate(0, 0.5, 2.0), 1.0)
    eq("board rate zero end time fallback", m.board_count_up_play_rate(10, 0.0, 2.5), 1.0)
    eq("board rate zero duration fallback", m.board_count_up_play_rate(5, 1.0, 0.0), 1.0)
    eq("board rate negative duration fallback", m.board_count_up_play_rate(5, 1.0, -1.0), 1.0)
    eq("board rate negative length fallback", m.board_count_up_play_rate(-3, 0.5, 1.0), 1.0)
    eq("board rate NaN end_time fallback", m.board_count_up_play_rate(10, float("nan"), 2.5), 1.0)
    eq("board rate NaN duration fallback", m.board_count_up_play_rate(10, 0.5, float("nan")), 1.0)
    eq("board rate exact double associativity",
       m.board_count_up_play_rate(3, 0.2, 0.3), 1.9999999503294648)
    eq("board rate default getter duration",
       m.board_count_up_play_rate(3, 0.5, m.alcohol_update_effect_duration(3)), 2.0)
    eq("board rate int32 max length",
       m.board_count_up_play_rate(2147483647, 0.5, 1.0), 1073741823.5)

    # H4 descriptor table pointers (exe table @0x14793c9e0; LP fallback is
    # 0x14793caf0, not the interior key pointer 0x14793cae0).
    eq("level descriptors fallback VAs",
       [d["fallback_va"] for d in m.LEVEL_PARAM_DESCRIPTORS],
       [0x14793CA40, 0x14793CA78, 0x14793CAB8, 0x14793CAF0])
    eq("level descriptors key VAs",
       [d["key_va"] for d in m.LEVEL_PARAM_DESCRIPTORS],
       [0x14793CA50, 0x14793CA90, 0x14793CAC8, 0x14793CB08])
    eq("LP descriptor fallback VA", m.LEVEL_PARAM_DESCRIPTORS[3]["fallback_va"], 5495835376)
    eq("LP row1 parameter name VA",
       m.make_level_params_from_row(rows[0])[3]["parameter_name_va"], 0x14793CAF0)

    # H9 Overkill_Tick 0x144e76130 SSE order / double precision / NaN edges.
    wk = m.OverkillWidgetState()
    wk.show_start()
    for _ in range(3):
        wk.tick(0.05)
    eq("overkill slide complete x +0.0 (offset - offset*alpha)", wk.x, 0.0)
    eq("overkill slide complete opacity", wk.opacity, 1.0)
    eq("overkill slide complete state word", wk.state_word, 0)
    wk = m.OverkillWidgetState()
    wk.show_start()
    wk.tick(0.1)
    eq("overkill slide non-dyadic x SSE order", wk.x, -40.00000762939453)
    eq("overkill slide non-dyadic opacity", wk.opacity, 0.6666666269302368)
    wk = m.OverkillWidgetState(fade_duration=float("nan"))
    wk.show_start()
    wk.tick(0.2)
    wk.hide()
    eq("overkill hide keeps fade state for NaN duration", wk.state_word, 0x100)
    wk.tick(0.1)
    eq("overkill NaN fade tick completes", [wk.state_word, wk.removed, wk.opacity, wk.x, wk.y],
       [0, True, 0.0, -120.0, 0.0])
    wk = m.OverkillWidgetState(slide_duration=float("nan"))
    wk.show_start()
    wk.tick(0.1)
    eq("overkill NaN slide tick immediate alpha 1", [wk.state_word, wk.opacity, wk.x],
       [0, 1.0, 0.0])
    wk = m.OverkillWidgetState()
    wk.show_start()
    wk.tick(float("nan"))
    eq("overkill NaN dt slide clamps alpha to 1",
       [wk.state_word, wk.opacity, wk.x, math.isnan(wk.elapsed)], [0, 1.0, 0.0, True])
    wk = m.OverkillWidgetState()
    wk.show_start()
    wk.tick(0.2)
    wk.hide()
    wk.tick(float("nan"))
    eq("overkill NaN dt fade clamps alpha to 1 and removes",
       [wk.state_word, wk.removed, wk.opacity, wk.x, math.isnan(wk.elapsed)],
       [0, True, 0.0, -120.0, True])
    wk = m.OverkillWidgetState()
    wk.show_start()
    wk.tick(0.05)
    wk.hide()
    wk.tick(0.07)
    eq("overkill fade double x from -80",
       [wk.opacity, wk.x, wk.y], [0.21666665375232697, -93.99999976158142, 0.0])
    wk = m.OverkillWidgetState()
    wk.show_start()
    wk.tick(0.2)
    wk.hide()
    wk.tick(0.07)
    eq("overkill fade double x from zero",
       [wk.opacity, wk.x, wk.y], [0.6499999761581421, -41.99999928474426, 0.0])
    wk = m.OverkillWidgetState()
    eq("overkill set_text absent", wk.set_text("+28"), False)
    eq("overkill set_text absent keeps none", wk.bonus_text, None)
    wk2 = m.OverkillWidgetState()
    wk2.bonus_text = "Overkill Bonus"
    eq("overkill set_text present", wk2.set_text("+28"), True)
    eq("overkill set_text stores text", wk2.bonus_text, "+28")

    rf = m.RESULT_FLOW
    eq("CS_Battle_Win exec order", rf["event_scripts"]["CS_Battle_Win"]["exec_order"], [26, 53, 54, 60])
    eq("CS_Battle_Lose commands", rf["event_scripts"]["CS_Battle_Lose"]["commands"], [])
    eq("gauge audio first", rf["gauge_audio_bytecode_order"][0], "ExpGauge_Loop SE @378")
    eq("blocker count", len(m.BLOCKERS), 13)
    eq("signed number 999 ungrouped", m.make_signed_number_text(999, False), "+999")
    eq("signed number 1000 grouped", m.make_signed_number_text(1000, False), "+1,000")
    eq("signed number 1234 grouped", m.make_signed_number_text(1234, False), "+1,234")
    eq("signed number intmax space grouped", m.make_signed_number_text(2147483647, True),
       "+ 2,147,483,647")
    eq("signed number intmin grouped", m.make_signed_number_text(-2147483648, False),
       "-2,147,483,648")
    return errors, checks


# ---------------------------------------------------------------------------
# Dossier validation (analysis/gameplay/scoring_recovered.json)
# ---------------------------------------------------------------------------

def check_recovered(vectors_doc: Optional[Dict[str, Any]] = None) -> Tuple[List[str], Dict[str, Any]]:
    errors: List[str] = []
    info: Dict[str, Any] = {}
    if not RECOVERED_PATH.exists():
        return [f"recovered dossier missing: {RECOVERED_PATH.relative_to(REPO_ROOT)}"], info
    doc = json.loads(RECOVERED_PATH.read_text(encoding="utf-8"))
    if doc.get("schema") != "dgps4.p07.scoring-recovered.v1":
        errors.append("scoring_recovered schema mismatch")
    if doc.get("task") != "p07":
        errors.append("scoring_recovered task mismatch")
    items = doc.get("items")
    if not isinstance(items, dict):
        errors.append("scoring_recovered items must be an object")
        return errors, info
    missing = [k for k in REQUIRED_ITEMS if k not in items]
    if missing:
        errors.append(f"scoring_recovered missing items: {missing}")
    extra = [k for k in items if k not in REQUIRED_ITEMS]
    if extra:
        errors.append(f"scoring_recovered unexpected items: {extra}")

    vector_index: Dict[str, Dict[str, Any]] = {}
    if vectors_doc is not None:
        vector_index = {v["id"]: v for v in vectors_doc.get("vectors", [])}
    referenced: set[str] = set()
    blocker_ids = set(m.BLOCKERS)
    for key in REQUIRED_ITEMS:
        item = items.get(key)
        if not isinstance(item, dict):
            if key in items:
                errors.append(f"{key}: item must be an object")
            continue
        if item.get("id") != key:
            errors.append(f"{key}: id field mismatch")
        status = item.get("status")
        if status not in ("resolved", "partial", "blocked"):
            errors.append(f"{key}: invalid status {status!r}")
        for req_field in ("title", "recovered"):
            if not isinstance(item.get(req_field), str) or not item[req_field].strip():
                errors.append(f"{key}: missing/non-string {req_field}")
        funcs = item.get("functions")
        if not isinstance(funcs, list) or not funcs:
            errors.append(f"{key}: functions must be a non-empty list")
        vecs = item.get("vectors")
        if not isinstance(vecs, list):
            errors.append(f"{key}: vectors must be a list")
            vecs = []
        blks = item.get("blockers")
        if not isinstance(blks, list):
            errors.append(f"{key}: blockers must be a list")
            blks = []
        if status == "resolved" and not vecs:
            errors.append(f"{key}: resolved item needs at least one vector")
        if status in ("partial", "blocked") and not blks:
            errors.append(f"{key}: {status} item must cite at least one blocker")
        for vid in vecs:
            if vid not in vector_index:
                errors.append(f"{key}: unknown vector {vid!r}")
                continue
            referenced.add(vid)
            if key not in vector_index[vid].get("units", []):
                errors.append(f"{key}: vector {vid} units {vector_index[vid].get('units')} do not include {key}")
        for bid in blks:
            if bid not in blocker_ids:
                errors.append(f"{key}: unknown blocker {bid!r}")
    if vector_index:
        orphan = sorted(set(vector_index) - referenced)
        if orphan:
            errors.append(f"vertices not referenced by any dossier item: {orphan[:10]} (+{max(0, len(orphan)-10)})")
    global_blks = doc.get("global_blockers") or []
    if not isinstance(global_blks, list):
        errors.append("global_blockers must be a list")
        global_blks = []
    all_cited = set(global_blks)
    for item in items.values():
        if isinstance(item, dict):
            all_cited.update(item.get("blockers") or [])
    for bid in global_blks:
        if bid not in blocker_ids:
            errors.append(f"global_blockers: unknown blocker {bid!r}")
    uncited = sorted(blocker_ids - all_cited)
    if uncited:
        errors.append(f"model blockers not cited in dossier: {uncited}")
    catalog = doc.get("blocker_catalog")
    if not isinstance(catalog, dict):
        errors.append("blocker_catalog must be an object")
    else:
        if set(catalog) != blocker_ids:
            errors.append("blocker_catalog ids differ from p07_scoring_model.BLOCKERS")
        for bid, meta in catalog.items():
            if bid in m.BLOCKERS:
                if not isinstance(meta, dict):
                    errors.append(f"blocker_catalog[{bid}] must be an object")
                    continue
                if meta.get("title") != m.BLOCKERS[bid]["title"]:
                    errors.append(f"blocker_catalog[{bid}].title differs from model")
                if meta.get("next_probe") != m.BLOCKERS[bid]["next_probe"]:
                    errors.append(f"blocker_catalog[{bid}].next_probe differs from model")
    summary = {
        "items": len([k for k in REQUIRED_ITEMS if k in items]),
        "resolved": sum(1 for k in REQUIRED_ITEMS if items.get(k, {}).get("status") == "resolved"),
        "partial": sum(1 for k in REQUIRED_ITEMS if items.get(k, {}).get("status") == "partial"),
        "blocked": sum(1 for k in REQUIRED_ITEMS if items.get(k, {}).get("status") == "blocked"),
        "vectors_referenced": len(referenced),
    }
    info = summary
    return errors, info


# ---------------------------------------------------------------------------
# Optional shipping-exe verification (PE parsing, pure stdlib)
# ---------------------------------------------------------------------------

class PEImage:
    def __init__(self, data: bytes):
        self.data = data
        if data[:2] != b"MZ":
            raise ValueError("not a PE file (missing MZ)")
        pe = struct.unpack_from("<I", data, 0x3C)[0]
        if data[pe:pe + 4] != b"PE\x00\x00":
            raise ValueError("not a PE file (missing PE signature)")
        self.pe = pe
        self.machine = struct.unpack_from("<H", data, pe + 4)[0]
        self.section_count = struct.unpack_from("<H", data, pe + 6)[0]
        opt_size = struct.unpack_from("<H", data, pe + 20)[0]
        self.opt = pe + 24
        self.opt_size = opt_size
        self.magic = struct.unpack_from("<H", data, self.opt)[0]
        if self.magic != 0x20B:
            raise ValueError(f"expected PE32+ magic 0x20b, got 0x{self.magic:x}")
        self.image_base = struct.unpack_from("<Q", data, self.opt + 24)[0]
        self.sections = []
        sec_off = self.opt + opt_size
        for i in range(self.section_count):
            off = sec_off + i * 40
            name = data[off:off + 8].rstrip(b"\x00").decode("ascii", "replace")
            vsize, va, raw_size, raw_ptr = struct.unpack_from("<IIII", data, off + 8)
            self.sections.append({
                "name": name, "vsize": vsize, "va": va,
                "raw_size": raw_size, "raw_ptr": raw_ptr,
            })

    def va_to_offset(self, va: int, size: int) -> int:
        rva = va - self.image_base
        if rva < 0:
            raise ValueError(f"VA 0x{va:x} below image base 0x{self.image_base:x}")
        for sec in self.sections:
            span = max(sec["vsize"], sec["raw_size"])
            if sec["va"] <= rva < sec["va"] + span:
                delta = rva - sec["va"]
                if delta + size > sec["raw_size"]:
                    raise ValueError(
                        f"VA 0x{va:x} (+{size}) not backed by raw data in section {sec['name']}")
                return sec["raw_ptr"] + delta
        raise ValueError(f"VA 0x{va:x} not in any section")

    def read_va(self, va: int, size: int) -> bytes:
        off = self.va_to_offset(va, size)
        return self.data[off:off + size]


def check_exe(exe_path: Path) -> Tuple[List[str], Dict[str, Any]]:
    errors: List[str] = []
    info: Dict[str, Any] = {"path": str(exe_path)}
    if not exe_path.exists():
        return [f"exe not found: {exe_path}"], info
    size = exe_path.stat().st_size
    info["size_bytes"] = size
    if size != m.SHIPPING_EXE_SIZE:
        errors.append(f"exe size mismatch: {size} != {m.SHIPPING_EXE_SIZE}")
    digest = sha256_file(exe_path)
    info["sha256"] = digest
    if digest != m.SHIPPING_EXE_SHA256:
        errors.append(f"exe sha256 mismatch: {digest} != {m.SHIPPING_EXE_SHA256}")
    data = exe_path.read_bytes()
    try:
        pe = PEImage(data)
    except Exception as exc:  # noqa: BLE001
        errors.append(f"PE parse failed: {exc}")
        return errors, info
    info["image_base"] = f"0x{pe.image_base:x}"
    info["sections"] = [s["name"] for s in pe.sections]
    if pe.image_base != EXPECTED_IMAGE_BASE:
        errors.append(f"image base 0x{pe.image_base:x} != 0x{EXPECTED_IMAGE_BASE:x}")
    fp_ok = 0
    fp_bad: List[str] = []
    for name, ent in sorted(m.FUNCTION_FINGERPRINTS.items()):
        va = int(ent["va"])
        expected = bytes.fromhex(ent["entry16"])
        try:
            actual = pe.read_va(va, len(expected))
        except Exception as exc:  # noqa: BLE001
            fp_bad.append(f"{name}@0x{va:x}: {exc}")
            continue
        if actual != expected:
            fp_bad.append(f"{name}@0x{va:x}: {actual.hex()} != {expected.hex()}")
        else:
            fp_ok += 1
    info["fingerprints_ok"] = fp_ok
    info["fingerprints_total"] = len(m.FUNCTION_FINGERPRINTS)
    for bad in fp_bad:
        errors.append(f"fingerprint mismatch {bad}")
    dc_ok = 0
    dc_bad: List[str] = []
    for name, ent in sorted(m.EXE_DATA_CHECKS.items()):
        va = int(ent["va"])
        expected = bytes.fromhex(ent["hex"])
        if len(expected) != int(ent["len"]):
            dc_bad.append(f"{name}: descriptor len mismatch ({len(expected)} != {ent['len']})")
            continue
        try:
            actual = pe.read_va(va, len(expected))
        except Exception as exc:  # noqa: BLE001
            dc_bad.append(f"{name}@0x{va:x}: {exc}")
            continue
        if actual != expected:
            dc_bad.append(f"{name}@0x{va:x}: bytes differ")
        else:
            dc_ok += 1
    info["data_checks_ok"] = dc_ok
    info["data_checks_total"] = len(m.EXE_DATA_CHECKS)
    for bad in dc_bad:
        errors.append(f"data check failed {bad}")
    return errors, info


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--emit-vectors", action="store_true",
                    help="regenerate analysis/gameplay/scoring_vectors.json and exit")
    ap.add_argument("--exe", nargs="?", const=str(DEFAULT_EXE), default=None,
                    metavar="PATH", help="verify shipping exe (default: C:\\dgps4-cache original path)")
    args = ap.parse_args(argv)
    if args.emit_vectors:
        return emit_vectors()

    all_errors: List[str] = []
    exit_code = 0

    data_errors, data_checks = check_data_sources()
    all_errors.extend(data_errors)
    print(f"[data]     hashes {data_checks - len(data_errors)}/{data_checks} "
          f"{'PASS' if not data_errors else 'FAIL'}")

    vec_errors, vec_info = check_vectors()
    all_errors.extend(vec_errors)
    print(f"[vectors]  {vec_info.get('passed', 0)}/{vec_info.get('total', 0)} "
          f"{'PASS' if not vec_errors else 'FAIL'} units={len(vec_info.get('by_unit', {}))}")

    vectors_doc = None
    if VECTORS_PATH.exists():
        try:
            vectors_doc = json.loads(VECTORS_PATH.read_text(encoding="utf-8"))
        except Exception:  # noqa: BLE001
            vectors_doc = None
    rec_errors, rec_info = check_recovered(vectors_doc)
    all_errors.extend(rec_errors)
    print(f"[dossier]  items {rec_info.get('items', 0)}/30 "
          f"resolved={rec_info.get('resolved', 0)} partial={rec_info.get('partial', 0)} "
          f"blocked={rec_info.get('blocked', 0)} referenced_vectors={rec_info.get('vectors_referenced', 0)} "
          f"{'PASS' if not rec_errors else 'FAIL'}")

    const_errors, const_checks = check_known_constants()
    all_errors.extend(const_errors)
    print(f"[constants] {const_checks - len(const_errors)}/{const_checks} "
          f"{'PASS' if not const_errors else 'FAIL'}")

    if args.exe is not None:
        exe_errors, exe_info = check_exe(Path(args.exe))
        all_errors.extend(exe_errors)
        fp_ok = exe_info.get("fingerprints_ok", 0)
        fp_total = exe_info.get("fingerprints_total", len(m.FUNCTION_FINGERPRINTS))
        dc_ok = exe_info.get("data_checks_ok", 0)
        dc_total = exe_info.get("data_checks_total", len(m.EXE_DATA_CHECKS))
        status = "PASS" if not exe_errors else "FAIL"
        print(f"[exe]      sha256/size + image_base + fingerprints {fp_ok}/{fp_total} "
              f"+ data_checks {dc_ok}/{dc_total} {status}")
        if not exe_errors:
            print(f"           sha256={exe_info['sha256']} size={exe_info['size_bytes']} "
                  f"image_base={exe_info['image_base']}")

    if all_errors:
        exit_code = 1
        print(f"FAIL ({len(all_errors)} errors)")
        for err in all_errors[:30]:
            print(f"  - {err}")
        if len(all_errors) > 30:
            print(f"  ... {len(all_errors) - 30} more")
    else:
        print("OVERALL PASS")
    return exit_code


if __name__ == "__main__":
    raise SystemExit(main())
