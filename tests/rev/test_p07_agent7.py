"""Deterministic tests for the p07 helper (agent-7) progression-persistence slice.

Stdlib + pytest only.  The data audit, reference models and 224 vectors run
without the shipping executable; when the canonical cached executable is
present, an additional test re-verifies its SHA-256 and the 133 binary anchor
checks (otherwise that test is skipped with an explicit reason).
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[2]
TOOLS_REV = REPO_ROOT / "tools" / "rev"
if str(TOOLS_REV) not in sys.path:
    sys.path.insert(0, str(TOOLS_REV))

import p07_agent7_probe as probe  # noqa: E402

VERIFY_PATH = REPO_ROOT / "analysis" / "rev" / "p07_agent7_verify.json"
VECTORS_PATH = REPO_ROOT / "analysis" / "rev" / "p07_agent7_vectors.json"
REPORT_PATH = REPO_ROOT / "reports" / "helpers" / "p07-agent-7.md"


@pytest.fixture(scope="module")
def audit():
    return probe.audit_data(probe.DEFAULT_DATA_ROOT)


@pytest.fixture(scope="module")
def shipped_rows(audit):
    rows = audit["files"]["tables/DT_PlayerLevelStatus.json"]["rows"]
    return {
        str(r["Level"]): {k: r[k] for k in probe.ROW_FIELDS}
        for r in rows
    }


def load_json(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def test_data_audit_passes(audit):
    assert audit["counts"] == {"total": 22, "passed": 22, "failed": 0}
    assert audit["schema"] == "p07_agent7_data_audit/v1"
    rule = audit["files"]["main_game_rule.json"]["effective_shipped_rule"]
    # CDO defaults from MainGameRuleCtor 0x144de7ff0 (verified in WINDOWS).
    assert rule["InitialCoins"] == 100
    assert rule["ChallengeInitialCoins"] == 300
    assert rule["MaxCoins"] == 999
    assert rule["InitialAlcoholMax"] == 14  # serialized override of CDO 10
    assert rule["MaxAlcoholMax"] == 99
    assert rule["MaxPlayerLevelOverride"] == 0
    assert rule["XPMultiplier"] == 1.0
    assert rule["GameLevelCount"] == 5
    # The serialized asset omits the CDO-backed properties.
    absent = set(audit["files"]["main_game_rule.json"]["absent_cdo_default_properties"])
    assert {"InitialCoins", "ChallengeInitialCoins", "MaxCoins",
            "MaxAlcoholMax", "MaxPlayerLevelOverride"} <= absent
    assert audit["files"]["main_game_rule.json"]["hard_modifiers_xp_multiplier_serialized"] is False


def test_row_table_shipped_values(shipped_rows):
    assert sorted(int(k) for k in shipped_rows) == list(range(1, 21))
    assert shipped_rows["1"] == {
        "XPToThisLevel": 0, "XPToThisLevelHard": 0, "AlcoholMax": 15,
        "TrickCount": 0, "HandLimit": 2, "LP": 0, "SoulCapacity": 3,
        "SoulVariety": 7,
    }
    assert shipped_rows["20"] == {
        "XPToThisLevel": 125, "XPToThisLevelHard": 191, "AlcoholMax": 34,
        "TrickCount": 2, "HandLimit": 7, "LP": 3, "SoulCapacity": 7,
        "SoulVariety": 13,
    }


def test_vectors_deterministic_and_match_checked_in_artifact(audit):
    first = probe.run_vectors(audit)
    second = probe.run_vectors(audit)
    assert probe._json_bytes(first) == probe._json_bytes(second)
    summary = first["summary"]
    assert summary["total"] == 224
    assert summary["passed"] == 224
    assert summary["failed"] == 0
    assert len(summary["by_group"]) == 19
    assert all(g["failed"] == 0 for g in summary["by_group"].values())
    ids = [v["id"] for v in first["vectors"]]
    assert len(set(ids)) == 224
    assert all(v["pass"] is True and v["actual"] == v["expected"] for v in first["vectors"])
    assert probe._json_bytes(first) == VECTORS_PATH.read_bytes()


def test_verify_artifact_consistent(audit):
    stored = load_json(VERIFY_PATH)
    assert stored["schema"] == "p07_agent7_verify/v1"
    assert stored["probe"] == "tools/rev/p07_agent7_probe.py"
    assert stored["summary"] == {
        "status": "PASS", "exe_status": "PASS",
        "exe_checks_failed": 0, "data_checks_failed": 0,
        "vector_checks_failed": 0,
    }
    assert stored["evidence_counts"] == {
        "functions": 30, "instruction_windows": 71, "xrefs": 6,
        "constants": 4, "reflection_properties": 17, "class_records": 1,
    }
    assert stored["data_audit"] == audit
    assert stored["exe"]["actual_sha256"] == probe.EXE_SHA256
    assert stored["exe"]["actual_size_bytes"] == probe.EXE_SIZE
    assert stored["exe"]["counts"] == {
        "total_checks": 133, "passed": 133, "failed": 0,
        "functions": 30, "windows": 71, "xrefs": 6, "constants": 4,
        "reflection_properties": 17, "class_records": 1,
    }
    assert stored["vectors_summary"]["total"] == 224
    assert stored["vectors_summary"]["failed"] == 0
    assert len(stored["unresolved_or_notes"]) == 18


def test_difficulty_selection_model():
    get = probe.model_get_difficulty
    assert get(difficulty_byte=0) == 0
    assert get(difficulty_byte=1) == 1
    # Final game level (current == count > 1) forces Hard regardless of byte.
    assert get(difficulty_byte=0, current_game_level=5) == 1
    assert get(difficulty_byte=0, current_game_level=4) == 0
    assert get(game_level_count=1, current_game_level=1) == 0
    assert get(rule_present=False, current_game_level=5, difficulty_byte=1) == 1
    assert get(stub=True, current_game_level=5, difficulty_byte=1) == 0
    assert probe.model_is_in_challenge_mode(current_game_level=5) is True
    assert probe.model_is_in_challenge_mode(current_game_level=4) is False


def test_effective_xp_model():
    eff = probe.model_effective_xp_by_difficulty
    assert eff(100, 0, xp_multiplier=2.5) == 100          # Normal ignores rule multiplier
    assert eff(100, 1, xp_multiplier=1.5) == 150          # Hard applies + floors
    assert eff(101, 1, xp_multiplier=1.5) == 151
    assert eff(-5, 1, xp_multiplier=1.5) == 0             # negative raw clamps to 0
    assert eff(100, 1, xp_multiplier=-2.0) == 100         # bad multiplier -> 1.0
    assert eff(100, 1, xp_multiplier=float("nan")) == 100
    assert eff(probe.INT_MAX, 1, xp_multiplier=1.5) == probe.INT_MAX
    # Shipped Hard XPMultiplier is the CDO 1.0 default.
    assert probe.model_effective_total_xp(30, difficulty_byte=1,
                                          current_game_level=1) == 30


def test_level_table_models(audit, shipped_rows):
    norm = probe.EXPECTED_CUMULATIVE_NORMAL
    hard = probe.EXPECTED_CUMULATIVE_HARD
    assert probe.model_cumulative_xp_table(0, rows=shipped_rows) == norm
    assert probe.model_cumulative_xp_table(1, rows=shipped_rows) == hard
    calc = probe.model_calc_level_for_xp
    assert calc(0, rows=shipped_rows) == 1
    assert calc(29, rows=shipped_rows) == 1
    assert calc(30, rows=shipped_rows) == 2
    assert calc(62, rows=shipped_rows) == 2
    assert calc(63, rows=shipped_rows) == 3
    assert calc(100, rows=shipped_rows) == 4
    assert calc(32, difficulty=1, rows=shipped_rows) == 1
    assert calc(33, difficulty=1, rows=shipped_rows) == 2
    assert calc(1372, rows=shipped_rows) == 20
    assert calc(999999, rows=shipped_rows) == 20


def test_clear_run_init_matches_live_baselines(shipped_rows):
    out = probe.model_clear_run_init(rows=shipped_rows)
    assert out["coins"] == 100                 # rule+0xdc InitialCoins CDO 100
    assert out["base_alcohol"] == 15           # row 1 AlcoholMax overwrites rule 14
    assert out["cached_alcohol_max"] == 15     # live LEVEL screen shows 15
    assert out["lp"] == 0 and out["max_lp"] == 0  # row 1 LP = 0, no additive base
    assert out["player_level"] == 1
    assert out["hand_limit"] == 2
    assert out["soul_capacity"] == 3
    assert out["soul_variety"] == 7
    assert out["current_game_level"] == 1
    assert out["difficulty_byte"] == 0
    assert out["dirty"] == 0
    assert out["events"] == [
        ["+0xb0", 1], ["+0x178"], ["+0xb0", 0], ["+0xa0", 0, 15],
    ]


def test_setup_challenge_model(shipped_rows):
    out = probe.model_setup_challenge(
        rows=shipped_rows, mode_byte=1, flag_419=0, save_found=True,
        challenge_save_present=True, challenge_save_1b4=77)
    assert out["ret"] == 1
    assert out["coins"] == 300                 # rule+0xe0 ChallengeInitialCoins
    assert out["current_game_level"] == 5
    assert out["difficulty_byte"] == 1
    assert out["flag_1d4"] == 1
    assert out["byte_232"] == 0
    assert out["dword_260"] == 77
    assert out["dirty"] == 1
    assert out["events"] == [["+0xb0", 1], ["+0x178"], ["+0xb0", 0], ["+0xa0", 0, 15], ["+0xb0", 1]]
    # Guard paths return ret=0 without side effects.
    assert probe.model_setup_challenge(mode_byte=0) == {"ret": 0, "clear_run_called": False}
    assert probe.model_setup_challenge(mode_byte=1, flag_419=1) == {"ret": 0, "clear_run_called": False}
    assert probe.model_setup_challenge(mode_byte=1, save_found=False) == {"ret": 0, "clear_run_called": False}


def test_lp_and_coin_models():
    lp = probe.model_set_lp(lp=0, max_lp=3, value=5, dirty=0)
    assert lp == {"dirty": 1, "events": [["+0xc0", 0, 3], ["+0xb0", 1]], "lp": 3}
    assert probe.model_reset_lp_thunk(lp=1, max_lp=2, dirty=1) == {
        "dirty": 1, "events": [["+0xc0", 1, 2]], "lp": 2}
    dec = probe.model_decrease_lp_thunk(lp=2, max_lp=3, dirty=1)
    assert dec["lp"] == 1 and dec["events"] == [["+0xc0", 2, 1]] and dec["flag_199"] == 0
    dec0 = probe.model_decrease_lp_thunk(lp=0, max_lp=3, dirty=0)
    assert dec0["lp"] == 0 and dec0["events"] == [] and dec0["dirty"] == 0

    # Coin clamp to rule+0xe4 MaxCoins=999 and gain/broke messages.
    gain = probe.model_set_coin_wrapper(coins=100, value=1204, max_coins=999, dirty=0)
    assert gain["coins"] == 999
    assert gain["events"] == [["+0x40", 100, 999], ["+0xb0", 1]]
    assert gain["messages"] == [["gain", 899]]
    broke = probe.model_set_coin_core(coins=10, value=-4, notify=True,
                                      max_coins=999, dirty=1)
    assert broke["coins"] == 0
    assert broke["events"] == [["+0x40", 10, 0]]
    assert broke["messages"] == [["broke", 1]]
    add = probe.model_add_coin_wrapper(coins=100, delta=10, max_coins=999, dirty=1)
    assert add["setcoin_input_value"] == 110
    assert add["coins"] == 110
    assert add["events"] == [["+0x40", 100, 110]]
    assert add["messages"] == [["gain", 10]]


def test_add_battle_xp_vectors_and_live_xp26(shipped_rows):
    # Live saved TotalXP=26 at Normal level 1 (boundary 30): stays level 1.
    out = probe.model_add_battle_xp(delta=26, rows=shipped_rows)
    assert out["effective_xp"] == 26
    assert out["raw_xp"] == 26
    assert out["player_level"] == 1
    assert out["level_up"] is False
    assert out["events"] == [["+0x158", 26], ["+0xb0", 1]]
    # 30 XP reaches level 2 (HP/LP carry: row 1 LP=0 -> row 2 LP=0).
    up = probe.model_add_battle_xp(delta=30, rows=shipped_rows)
    assert up["player_level"] == 2
    assert up["level_up"] is True
    assert up["hand_limit"] == 3
    assert up["base_alcohol"] == 16
    assert up["lp"] == 0 and up["max_lp"] == 0
    assert up["events"] == [
        ["+0x158", 30], ["+0xb0", 1], ["+0xa0", 0, 16],
        ["+0x148", 1, 2],
    ]
    # 63 XP jumps 1 -> 3 and raises LP from 0 to row-3 LP=1.
    jump = probe.model_add_battle_xp(delta=63, rows=shipped_rows)
    assert jump["player_level"] == 3
    assert jump["lp"] == 1 and jump["max_lp"] == 1
    assert jump["diff_call_made"] is True
    assert jump["out_tarray"] == "opaque_0x144e03bf0_result"
    assert jump["trick_count"] == 0 and jump["hand_limit"] == 3
    # Early-out consumes RunAlcoholConsumed and emits one-shot +0xb0.
    early = probe.model_add_battle_xp(
        state={"run_alcohol_consumed": 7, "dirty": 0}, delta=0, rows=shipped_rows)
    assert early["run_alcohol_consumed"] == 0
    assert early["effective_xp"] is None
    assert early["events"] == [["+0xb0", 1]]


def test_reset_progress_and_start_new_game_models():
    head = probe.model_reset_progress_for_new_game_head
    assert head(mode_byte=1, setup_challenge_result=True) == {
        "kind": "delegate_setup_challenge", "ret": True}
    assert head(flag_418=1) == {"kind": "blocked_flags", "ret": 0}
    assert head(mode_byte=0, active_run=0) == {"kind": "unresolved_normal_branch", "ret": None}
    assert head(active_run=5) == {
        "kind": "active_run_cleared", "ret": 1, "active_run": 0,
        "byte_1b8": 0, "word_1b6": 0, "qword_1c8": 0, "run_clear_called": True}
    start = probe.model_start_new_game_with_difficulty
    ok = start(mode_byte=0, requested_difficulty=1, old_difficulty=0)
    assert ok["ret"] == 1 and ok["reset_called"] and ok["post_success_called"]
    assert ok["difficulty_during_reset"] == 1 and ok["difficulty_byte"] == 1
    assert ok["active_run"] == 0 and ok["flag_1d4"] == 0
    fail = start(mode_byte=0, requested_difficulty=0, reset_return=False,
                 old_difficulty=1)
    assert fail["ret"] == 0 and fail["difficulty_byte"] == 1
    assert fail["difficulty_during_reset"] == 0 and fail["reset_called"] is True


def test_report_contract():
    assert REPORT_PATH.is_file()
    raw = REPORT_PATH.read_text(encoding="utf-8")
    assert len(raw.encode("utf-8")) >= 400
    for heading in ("## Summary", "## Changes", "## Verification"):
        assert heading in raw
    assert "- [ ]" not in raw


@pytest.mark.skipif(not probe.DEFAULT_EXE.is_file(),
                    reason="original shipping exe not present at canonical cache path")
def test_exe_anchors_when_available():
    result = probe.verify_exe(probe.DEFAULT_EXE)
    assert result["status"] == "PASS"
    assert result["actual_sha256"] == probe.EXE_SHA256
    assert result["actual_size_bytes"] == probe.EXE_SIZE
    assert result["counts"]["failed"] == 0
    assert result["counts"]["total_checks"] == 133
    stored = load_json(VERIFY_PATH)
    assert result == stored["exe"]
