#!/usr/bin/env python3
"""Agent-6 p16 differential parity harness for the merged search runtime.

Generates deterministic JSON fixtures, runs the host probe binary built from
tests/gameplay/p16_agent6_search_parity_probe.cpp against the merged static
libraries, compares every field against the independent Python model in
p16_agent6_parity_model.py / p16_agent6_parity_flows.py, and optionally writes
a small deterministic evidence JSON.

Exit codes: 0 all sections match, 1 any mismatch, 2 harness/setup error.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import subprocess
import sys
import tempfile
from pathlib import Path

TOOLS_DIR = Path(__file__).resolve().parent
REPO_ROOT = Path(__file__).resolve().parents[2]
if str(TOOLS_DIR) not in sys.path:
    sys.path.insert(0, str(TOOLS_DIR))

import p16_agent6_parity_model as model  # noqa: E402
import p16_agent6_parity_flows as flows  # noqa: E402


# ---------------------------------------------------------------------------
# Fixture construction helpers
# ---------------------------------------------------------------------------

def rec(enabled=True, required_wins=10, has_skip_options=False, skip_options=None,
        explicit_has=None):
    r = {"enabled": enabled, "required_wins": required_wins,
         "has_skip_options": has_skip_options,
         "skip_options": skip_options or []}
    if explicit_has is not None:
        r["has_skip_options"] = explicit_has
    return r


def data(max_level, records, has_cur_level=False, cur_level=0):
    return {"max_level": max_level, "has_cur_level": has_cur_level,
            "cur_level": cur_level, "records": {str(k): v for k, v in records.items()}}


def spot(sid, **kw):
    base = {
        "id": sid,
        "category": 0,
        "weight": 10,
        "group_key": 0,
        "mode": 0,
        "enabled": True,
        "min_level": 0,
        "min_phase": 0,
        "final_gate": False,
        "required_tip_id": 0,
        "required_flag": False,
        "grant_key_items_num": 0,
        "challenge_gate": False,
        "required_unlocked_special_drink_count": 0,
        "stage_list": [],
        "appear_on": [],
        "appearon_flag": 0,
        "acquired_count": 0,
        "required_soul_ids": [],
    }
    base.update(kw)
    return base


def drink(did, present=True, enabled=True, is_special=True,
          draw_only_by_transform=False):
    return {"present": present, "drink_id": did, "enabled": enabled,
            "is_special": is_special,
            "draw_only_by_transform": draw_only_by_transform}


def draw_case(cid, seed=1, param3=1, level=2, phase=0, limit=3, cap=80,
              bytes_=None, spots=None, drinks=None, counts=None, **kw):
    c = {
        "id": cid,
        "seed_state": seed,
        "param3_byte": param3,
        "level": level,
        "phase": phase,
        "final_level_flag": kw.pop("final_level_flag", False),
        "flag_satisfied": kw.pop("flag_satisfied", False),
        "progress_present": kw.pop("progress_present", True),
        "is_challenge_mode": kw.pop("is_challenge_mode", False),
        "level_data": {
            "limit": limit,
            "weight_cap": cap,
            "bytes": [8, 7, 3, 9] if bytes_ is None else bytes_,
        },
        "unlocked_drinks": [] if drinks is None else drinks,
        "acquired_soul_counts": {} if counts is None else {str(k): v for k, v in counts.items()},
        "spots": [] if spots is None else spots,
    }
    c.update(kw)
    return c


def build_u06():
    return {
        "bool_writes": [
            {"id": "b_ff", "prev": False, "new": False},
            {"id": "b_ft", "prev": False, "new": True},
            {"id": "b_tf", "prev": True, "new": False},
            {"id": "b_tt", "prev": True, "new": True},
        ],
        "player_writes": [
            {"id": "p_false", "new": False},
            {"id": "p_true", "new": True},
        ],
    }


def build_u10():
    skip_cost = [
        {"id": "sc_default_5", "record": rec(), "rounds": 5},
        {"id": "sc_default_10", "record": rec(), "rounds": 10},
        {"id": "sc_default_4", "record": rec(), "rounds": 4},
        {"id": "sc_default_0", "record": rec(), "rounds": 0},
        {"id": "sc_default_neg", "record": rec(), "rounds": -5},
        {"id": "sc_absent_record_5", "rounds": 5},
        {"id": "sc_absent_record_10", "rounds": 10},
        {"id": "sc_explicit_5",
         "record": rec(has_skip_options=True,
                       skip_options=[{"rounds": 5, "cost": 111},
                                     {"rounds": 10, "cost": 222}]), "rounds": 5},
        {"id": "sc_explicit_10",
         "record": rec(has_skip_options=True,
                       skip_options=[{"rounds": 5, "cost": 111},
                                     {"rounds": 10, "cost": 222}]), "rounds": 10},
        {"id": "sc_explicit_miss",
         "record": rec(has_skip_options=True,
                       skip_options=[{"rounds": 5, "cost": 111}]), "rounds": 10},
        {"id": "sc_explicit_empty",
         "record": rec(has_skip_options=True, skip_options=[]), "rounds": 5},
        {"id": "sc_obj_keys",
         "record": rec(has_skip_options=True,
                       skip_options={"10": 300, "5": 150, "7": 99}), "rounds": 7},
        {"id": "sc_obj_keys_5",
         "record": rec(has_skip_options=True,
                       skip_options={"10": 300, "5": 150, "7": 99}), "rounds": 5},
        {"id": "sc_has_false_with_options",
         "record": rec(explicit_has=False,
                       skip_options=[{"rounds": 5, "cost": 999}]), "rounds": 5},
        {"id": "sc_dup_rounds",
         "record": rec(has_skip_options=True,
                       skip_options=[{"rounds": 5, "cost": 10},
                                     {"rounds": 5, "cost": 20}]), "rounds": 5},
        {"id": "sc_negative_cost",
         "record": rec(has_skip_options=True,
                       skip_options=[{"rounds": 5, "cost": -7}]), "rounds": 5},
        {"id": "sc_missing_options_inferred",
         "record": {"enabled": True, "required_wins": 10,
                    "skip_options": [{"rounds": 10, "cost": 444}]}, "rounds": 10},
    ]

    d_base = data(5, {5: rec(has_skip_options=True,
                             skip_options=[{"rounds": 5, "cost": 400},
                                           {"rounds": 10, "cost": 800}])})
    d_default = data(5, {5: rec(has_skip_options=False)})  # ctor 400/800
    d_no5 = data(5, {5: rec(has_skip_options=True,
                            skip_options=[{"rounds": 10, "cost": 800}])})
    d_neg = data(5, {5: rec(has_skip_options=True,
                            skip_options=[{"rounds": 5, "cost": -1}])})
    d_zero_cost = data(5, {5: rec(required_wins=20, has_skip_options=True,
                                  skip_options=[{"rounds": 5, "cost": 0}])})
    d_req5 = data(5, {5: rec(required_wins=5, has_skip_options=True,
                             skip_options=[{"rounds": 5, "cost": 400}])})
    d_req6 = data(5, {5: rec(required_wins=6, has_skip_options=True,
                             skip_options=[{"rounds": 5, "cost": 400}])})
    d_req0 = data(5, {5: rec(required_wins=0, has_skip_options=True,
                             skip_options=[{"rounds": 5, "cost": 400}])})
    d_reqneg = data(5, {5: rec(required_wins=-3, has_skip_options=True,
                               skip_options=[{"rounds": 5, "cost": 400}])})
    d_disabled = data(5, {5: rec(enabled=False, has_skip_options=True,
                                 skip_options=[{"rounds": 5, "cost": 400}])})
    d_missing5 = data(5, {1: rec()})
    d_max1 = data(1, {1: rec()})
    d_max0 = data(0, {})
    d_max2 = data(2, {2: rec(required_wins=10, has_skip_options=True,
                             skip_options=[{"rounds": 5, "cost": 400}])})
    d_cur2 = data(5, {1: rec(has_skip_options=True,
                             skip_options=[{"rounds": 5, "cost": 50}]),
                      2: rec(has_skip_options=True,
                             skip_options=[{"rounds": 5, "cost": 60}])},
                  has_cur_level=True, cur_level=2)
    d_reqmax = data(5, {5: rec(required_wins=2147483647, has_skip_options=True,
                               skip_options=[{"rounds": 5, "cost": 400}])})

    def player(level=5, win=0, coins=1000):
        return {"level": level, "win_count": win, "coins": coins}

    can = [
        ("ca_base", player(), d_base, 5),
        ("ca_null_data", player(), None, 5),
        ("ca_max0", player(), d_max0, 5),
        ("ca_max1", player(), d_max1, 5),
        ("ca_not_max", player(level=4), d_base, 5),
        ("ca_missing_rec", player(), d_missing5, 5),
        ("ca_no_option", player(), d_no5, 5),
        ("ca_neg_cost", player(), d_neg, 5),
        ("ca_disabled", player(), d_disabled, 5),
        ("ca_win_neg1", player(win=-1), d_base, 5),
        ("ca_win_neg2", player(win=-2), d_base, 5),
        ("ca_win_intmin", player(win=-2147483648), d_base, 5),
        ("ca_win_intmax", player(win=2147483647), d_base, 5),
        ("ca_win_intmax_reqmax", player(win=2147483647), d_reqmax, 5),
        ("ca_win_intmax_minus1", player(win=2147483646), d_base, 5),
        ("ca_win_intmax_minus1_reqmax", player(win=2147483646), d_reqmax, 5),
        ("ca_win_intmax_minus5", player(win=2147483642), d_base, 5),
        ("ca_win_intmax_minus6", player(win=2147483641), d_base, 5),
        ("ca_rounds0", player(), d_base, 0),
        ("ca_rounds_neg", player(), d_base, -5),
        ("ca_coins399", player(coins=399), d_base, 5),
        ("ca_coins400", player(coins=400), d_base, 5),
        ("ca_coins_neg", player(coins=-100), d_base, 5),
        ("ca_req0", player(), d_req0, 5),
        ("ca_reqneg", player(), d_reqneg, 5),
        ("ca_req5_win0", player(), d_req5, 5),
        ("ca_req6_win0", player(), d_req6, 5),
        ("ca_req10_win4", player(win=4), d_base, 5),
        ("ca_req10_win5", player(win=5), d_base, 5),
        ("ca_adv10_ok", player(coins=800), d_base, 10),
        ("ca_adv10_coins799", player(coins=799), d_base, 10),
        ("ca_default_cost400", player(coins=400), d_default, 5),
        ("ca_max2_ok", player(level=2), d_max2, 5),
        ("ca_cur2_ok", player(), d_cur2, 5),
        ("ca_zero_cost", player(coins=0), d_zero_cost, 5),
    ]
    can_advance = [{"id": i, "player": p, "data": d, "rounds": n} for i, p, d, n in can]

    custom0 = data(5, {5: rec(required_wins=10, has_skip_options=True,
                              skip_options=[{"rounds": 0, "cost": 10}])})
    d_negcost_ok = data(5, {5: rec(required_wins=10, has_skip_options=True,
                                   skip_options=[{"rounds": 5, "cost": -5}])})
    d_req_win95 = data(5, {5: rec(required_wins=5, has_skip_options=True,
                                  skip_options=[{"rounds": 5, "cost": 400}])})
    adv = [
        ("ad_ok", player(win=2, coins=1000), d_base, 5, 400),
        ("ad_null_data", player(win=2, coins=1000), None, 5, 400),
        ("ad_max0", player(), d_max0, 5, 400),
        ("ad_max1", player(level=1), d_max1, 5, 400),
        ("ad_not_max", player(level=4), d_base, 5, 400),
        ("ad_missing_rec", player(), d_missing5, 5, 400),
        ("ad_disabled", player(), d_disabled, 5, 400),
        ("ad_cost_mismatch", player(), d_base, 5, 399),
        ("ad_cost_missing_option", player(), d_base, 7, 0),
        ("ad_win_neg1", player(win=-1), d_base, 5, 400),
        ("ad_win_neg5", player(win=-5), d_base, 5, 400),
        ("ad_win_intmin", player(win=-2147483648), d_base, 5, 400),
        ("ad_win_intmax", player(win=2147483647), d_reqmax, 5, 400),
        ("ad_win_intmax_minus1", player(win=2147483646), d_base, 5, 400),
        ("ad_win_intmax_minus5", player(win=2147483642), d_base, 5, 400),
        ("ad_win_intmax_minus6", player(win=2147483641), d_base, 5, 400),
        ("ad_rounds0_default", player(), d_base, 0, -1),
        ("ad_rounds_neg", player(), d_base, -5, -1),
        ("ad_rounds0_opt", player(), custom0, 0, 10),
        ("ad_neg_cost", player(), d_negcost_ok, 5, -5),
        ("ad_insufficient", player(coins=399), d_base, 5, 400),
        ("ad_insufficient_negcoins", player(coins=-1), d_base, 5, 400),
        ("ad_req0", player(), d_req0, 5, 400),
        ("ad_reqneg", player(), d_reqneg, 5, 400),
        ("ad_exceeds_req5", player(win=0), d_req_win95, 5, 400),
        ("ad_win0_ok", player(win=0, coins=400), d_req6, 5, 400),
        ("ad_win4_ok", player(win=4, coins=400), d_base, 5, 400),
        ("ad_win5_exceeds", player(win=5, coins=400), d_base, 5, 400),
        ("ad_adv10_ok", player(win=0, coins=800), d_base, 10, 800),
        ("ad_adv10_insufficient", player(win=0, coins=799), d_base, 10, 800),
        ("ad_default_cost_ok", player(win=0, coins=400), d_default, 5, 400),
        ("ad_zero_cost", player(win=0, coins=0), d_zero_cost, 5, 0),
        ("ad_max2_ok", player(level=2, win=0), d_max2, 5, 400),
    ]
    advance = [
        {"id": i, "player": p, "data": d, "rounds": n, "cost_arg": ca}
        for i, p, d, n, ca in adv
    ]

    lookup = [
        {"id": "lc_null", "rounds": 5},
        {"id": "lc_max0", "data": d_max0, "rounds": 5},
        {"id": "lc_negmax", "data": data(-1, {}), "rounds": 5},
        {"id": "lc_default_5", "data": d_default, "rounds": 5},
        {"id": "lc_default_10", "data": d_default, "rounds": 10},
        {"id": "lc_default_7", "data": d_default, "rounds": 7},
        {"id": "lc_explicit_5", "data": d_base, "rounds": 5},
        {"id": "lc_explicit_10", "data": d_base, "rounds": 10},
        {"id": "lc_cur2_5", "data": d_cur2, "rounds": 5},
        {"id": "lc_cur2_10", "data": d_cur2, "rounds": 10},
        {"id": "lc_cur_missing",
         "data": data(5, {5: rec()}, has_cur_level=True, cur_level=2), "rounds": 5},
        {"id": "lc_rec_missing", "data": d_missing5, "rounds": 5},
        {"id": "lc_no_option", "data": d_no5, "rounds": 5},
    ]
    return {
        "skip_cost": skip_cost,
        "lookup_cost": lookup,
        "can_advance": can_advance,
        "advance": advance,
    }


def build_u17():
    pairs = [(5, 5), (5, 4), (4, 5), (-1, 0), (0, -1),
             (-2147483648, 2147483647), (2147483647, -2147483648),
             (2147483647, 2147483647), (-2147483648, -2147483648), (0, 0)]
    compare = []
    for op in (-1, 0, 1, 2, 3, 4, 5, 6, 100, -2147483648):
        for idx, (a, b) in enumerate(pairs):
            compare.append({"id": f"cmp_op{op}_p{idx}", "op": op, "a": a, "b": b})
    kinds = ["default", "game_level", "remain_life", "result_index",
             "challenge_bgm_level"]
    shapes = ["default", "op_only", "full"]
    ops = [-1, 0, 1, 2, 3, 4, 5, 6]
    cv = [(0, 1), (1, 1), (2, 1), (2, 2), (-1, 0), (2147483647, 1),
          (-2147483648, 0)]
    conds = []
    for kind in kinds:
        for shape in shapes:
            for op in ops:
                for ci, (cur, val) in enumerate(cv):
                    conds.append({
                        "id": f"cond_{kind}_{shape}_op{op}_c{ci}",
                        "kind": kind, "shape": shape, "current": cur,
                        "op": op, "value": val,
                    })
    return {"compare": compare, "conds": conds}


def build_u02_draw():
    cases = []
    # d01: baseline mixed pools + grouped pool A with nonzero group key.
    cases.append(draw_case(
        "d01_baseline", seed=0x12345678, param3=1, level=2, phase=1,
        limit=3, cap=80, bytes_=[8, 7, 3, 9],
        spots=[
            spot(11, category=0, weight=10, group_key=0),
            spot(12, category=0, weight=5, group_key=0),
            spot(13, category=1, weight=20, group_key=0),
            spot(14, category=1, weight=15, group_key=0),
            spot(15, category=0, weight=10, group_key=0xABCD, mode=2),
            spot(16, category=0, weight=30, group_key=0xABCD, mode=2),
        ]))

    # d02: param3 == 0 -> pass1 only with mode in {1,2}; no pass2.
    cases.append(draw_case(
        "d02_param3_zero_pass1", seed=0xDEADBEEF, param3=0, level=1,
        limit=3, cap=80, bytes_=[8, 7, 3],
        spots=[
            spot(201, appear_on=[4, 5, 6], mode=1),
            spot(202, appear_on=[9, 9, 0, 9], mode=2),
            spot(203, appear_on=[7, 8], mode=0),
            spot(204, appear_on=[3], mode=3),
            spot(205, appear_on=[0, 0], mode=1),
            spot(206, appear_on=[], mode=0),
        ]))

    # d03: param3 != 0: pass1 accepted mode {0,2}; assigned bytes removed from
    # level bytes; dedupe/zero filtering; wide eligibility coverage.
    d03_spots = [
        spot(301, appear_on=[8, 2, 8, 0], mode=0),
        spot(302, appear_on=[5], mode=2),
        spot(303, appear_on=[4], mode=1),
        spot(304, appear_on=[7, 9], mode=3),
        spot(311, category=0, weight=10, mode=0),
        spot(312, category=1, weight=10, mode=2),
        spot(313, appearon_flag=1, weight=10, mode=0),
        spot(314, weight=10, mode=1),
        spot(315, weight=0, mode=0),
        spot(316, weight=-5, mode=0),
        spot(317, enabled=False, weight=10, mode=0),
        spot(318, min_level=5, weight=10, mode=0),
        spot(319, stage_list=[2, 3], weight=10, mode=0),
        spot(320, min_phase=4, weight=10, mode=0),
        spot(321, category=1, weight=8, mode=0, final_gate=True),
        spot(322, weight=11, mode=0, required_tip_id=1, required_flag=False),
        spot(323, weight=12, mode=0, required_tip_id=0, required_flag=True),
        spot(324, weight=13, mode=0, required_tip_id=1, required_flag=False),
        spot(325, weight=14, mode=0, required_soul_ids=[901, 902]),
        spot(326, weight=15, mode=0, required_soul_ids=[901, 902]),
        spot(327, weight=16, mode=0, required_soul_ids=[903]),
        spot(328, weight=17, mode=0, acquired_count=1),
        spot(329, category=1, weight=18, mode=0, acquired_count=1),
        spot(330, category=2, weight=5, mode=0, acquired_count=0),
        spot(331, category=2, weight=6, mode=0, acquired_count=3),
        spot(332, weight=19, mode=0, required_unlocked_special_drink_count=2),
        spot(333, weight=20, mode=0, required_unlocked_special_drink_count=3),
    ]
    cases.append(draw_case(
        "d03_pass1_filter_eligibility", seed=0x6A09E667, param3=1, level=1,
        phase=1, limit=4, cap=50, bytes_=[8, 7, 8, 0, 5, 9, 7],
        flag_satisfied=True, spots=d03_spots,
        counts={901: 1, 902: 2, 903: 0},
        drinks=[drink(50), drink(60), drink(50), drink(70, enabled=False),
                drink(80, draw_only_by_transform=True), drink(90, is_special=False),
                drink(100, present=False)]))

    # d04: challenge shortcut / final_level_flag eligibility gates.
    cases.append(draw_case(
        "d04_challenge_shortcut", seed=1, param3=1, level=1, limit=2, cap=100,
        bytes_=[10, 11, 12], is_challenge_mode=True, flag_satisfied=False,
        drinks=[drink(50), drink(60), drink(70)],
        spots=[
            spot(401, weight=10, acquired_count=5),
            spot(402, weight=10, challenge_gate=True),
            spot(403, weight=10, required_tip_id=1),
            spot(404, weight=10, grant_key_items_num=1),
            spot(405, weight=10, final_gate=True),
            spot(406, weight=10, required_soul_ids=[999]),
            spot(407, weight=10, required_unlocked_special_drink_count=5),
            spot(408, weight=10, min_level=6, min_phase=4, stage_list=[9]),
            spot(409, weight=10, enabled=False),
        ]))

    # d04b: final_level_flag alone triggers challenge shortcut too.
    cases.append(draw_case(
        "d04b_final_flag_shortcut", seed=7, param3=1, level=1, limit=1, cap=100,
        bytes_=[20, 21], final_level_flag=True,
        spots=[
            spot(411, weight=10, required_tip_id=1, flag_satisfied=False),
            spot(412, weight=10, min_level=9),
            spot(413, weight=10, grant_key_items_num=2),
            spot(414, weight=10, required_soul_ids=[77]),
        ]))

    # d05: progress_present false with challenge_gate & tip/flag/special gates.
    cases.append(draw_case(
        "d05_progress_absent", seed=2, param3=1, level=1, limit=3, cap=0,
        bytes_=[1, 2, 3, 4], progress_present=False,
        drinks=[drink(50), drink(60)],
        spots=[
            spot(501, weight=10, challenge_gate=True),
            spot(502, weight=10),
            spot(503, weight=10, required_tip_id=1),
            spot(504, weight=10, required_flag=True),
            spot(505, weight=10, required_unlocked_special_drink_count=1),
            spot(506, weight=10, stage_list=[1]),
            spot(507, weight=10),
            spot(511, category=1, weight=5),
            spot(512, category=1, weight=7, mode=2),
            spot(513, category=1, weight=0),
        ]))

    # d06: limit 0 still shuffles level bytes (RNG consumed).
    cases.append(draw_case(
        "d06_limit_zero", seed=42, param3=1, limit=0, cap=80,
        bytes_=[8, 7, 3, 9],
        spots=[spot(601, weight=10), spot(602, category=1, weight=10)]))

    # d07: negative cap -> 0 (pool B only).
    cases.append(draw_case(
        "d07_cap_negative", seed=43, param3=1, limit=2, cap=-5,
        bytes_=[8, 7, 3, 9],
        spots=[spot(611, weight=10), spot(612, category=1, weight=10),
               spot(613, category=1, weight=20)]))

    # d08: cap > 100 clamps to 100 (pool A only).
    cases.append(draw_case(
        "d08_cap_over100", seed=44, param3=1, limit=2, cap=150,
        bytes_=[8, 7, 3, 9],
        spots=[spot(621, weight=10), spot(622, category=1, weight=10),
               spot(623, weight=20)]))

    # d09: limit > bytes count clamps to number of level bytes.
    cases.append(draw_case(
        "d09_limit_over_bytes", seed=45, param3=1, limit=10, cap=50,
        bytes_=[8, 7],
        spots=[spot(631, weight=10), spot(632, weight=20),
               spot(633, category=1, weight=30), spot(634, weight=40),
               spot(635, weight=50)]))

    # d10: no bytes.
    cases.append(draw_case(
        "d10_bytes_empty", seed=46, param3=1, limit=3, cap=50, bytes_=[],
        spots=[spot(641, weight=10), spot(642, category=1, weight=10)]))

    # d11: bytes all zero/duplicate/assigned -> single byte remains.
    cases.append(draw_case(
        "d11_bytes_dedupe", seed=47, param3=1, limit=5, cap=50,
        bytes_=[0, 0, 4, 4, 4],
        spots=[spot(651, weight=10), spot(652, weight=20),
               spot(653, category=1, weight=30)]))

    # d12: no eligible spots -> no records, but Fisher-Yates consumed RNG.
    cases.append(draw_case(
        "d12_empty_pools", seed=48, param3=1, limit=3, cap=50,
        bytes_=[8, 7, 3, 9],
        spots=[spot(661, weight=10, enabled=False),
               spot(662, weight=0), spot(663, weight=10, min_level=9)]))

    # d13: seed 0 and 0xFFFFFFFF, param3_byte masked edges.
    cases.append(draw_case(
        "d13_seed_zero", seed=0, param3=1, limit=3, cap=50,
        bytes_=[8, 7, 3, 9],
        spots=[spot(671, weight=10), spot(672, weight=20),
               spot(673, category=1, weight=30)]))
    cases.append(draw_case(
        "d14_seed_max", seed=0xFFFFFFFF, param3=255, limit=3, cap=50,
        bytes_=[8, 7, 3, 9],
        spots=[spot(681, weight=10), spot(682, weight=20),
               spot(683, category=1, weight=30)]))
    cases.append(draw_case(
        "d15_param3_256_wrap", seed=0x80000000, param3=256, limit=2, cap=50,
        bytes_=[8, 7, 3, 9],
        spots=[spot(691, appear_on=[5, 6], mode=1),
               spot(692, weight=10), spot(693, category=1, weight=10)]))
    cases.append(draw_case(
        "d16_limit_negative", seed=49, param3=1, limit=-3, cap=50,
        bytes_=[8, 7, 3],
        spots=[spot(695, weight=10), spot(696, category=1, weight=10)]))

    # d17: grouped pool A multiple nonzero groups + equal keys + zero key.
    cases.append(draw_case(
        "d17_groups_mixed", seed=0x0BADF00D, param3=1, limit=5, cap=100,
        bytes_=[8, 7, 3, 9, 5, 6],
        spots=[
            spot(701, weight=3, group_key=0xAA),
            spot(702, weight=17, group_key=0xAA),
            spot(703, weight=5, group_key=0xBB),
            spot(704, weight=5, group_key=0xBB),
            spot(705, weight=9, group_key=0),
            spot(706, weight=2, group_key=0),
            spot(707, weight=1, group_key=0xCC),
        ]))

    # d18: pool B weighted edge with minimal weights and single spot.
    cases.append(draw_case(
        "d18_pool_b_weighted", seed=0xCAFEBABE, param3=1, limit=3, cap=0,
        bytes_=[8, 7, 3],
        spots=[
            spot(711, category=1, weight=1),
            spot(712, category=1, weight=2),
            spot(713, category=2, weight=100),
            spot(714, category=1, weight=1),
        ]))

    # d19: native unique-special drink counting with duplicates/disabled/etc.
    cases.append(draw_case(
        "d19_special_drink_count", seed=50, param3=1, limit=1, cap=100,
        bytes_=[8, 7],
        drinks=[drink(50), drink(50), drink(60, enabled=False),
                drink(70, is_special=False), drink(80, draw_only_by_transform=True),
                drink(90, present=False), drink(100)],
        spots=[spot(721, required_unlocked_special_drink_count=2),
               spot(722, required_unlocked_special_drink_count=3)]))
    return cases


def build_placement():
    all_drinks = [str(x) for x in range(10, 121, 10)]
    specials = ["50", "60", "70", "80", "90", "100", "110"]
    cases = [
        {"id": "p01_default", "game_level": 1, "level_win_count": 0,
         "seed": str(0x5245475231380001)},
        {"id": "p02_level1_inprog_lose", "game_level": 1, "level_win_count": 0,
         "seed": str(1), "in_progress": True, "win": False},
        {"id": "p03_level1_inprog_win", "game_level": 1, "level_win_count": 0,
         "seed": str(1), "in_progress": True, "win": True},
        {"id": "p04_level1_win_not_inprog", "game_level": 1, "level_win_count": 0,
         "seed": str(1), "in_progress": False, "win": True},
        {"id": "p05_level2_phase3_gold", "game_level": 2, "level_win_count": 3,
         "seed": str(2)},
        {"id": "p06_level3_phase3", "game_level": 3, "level_win_count": 3,
         "seed": str(3)},
        {"id": "p07_level4_phase5_specials", "game_level": 4,
         "level_win_count": 5, "seed": str(4), "unlocked_drink_ids": specials},
        {"id": "p08_level5_phase10_all", "game_level": 5,
         "level_win_count": 10, "seed": str(5), "unlocked_drink_ids": all_drinks},
        {"id": "p09_level0_clamped", "game_level": 0, "level_win_count": 0,
         "seed": str(6)},
        {"id": "p10_level6_clamped", "game_level": 6, "level_win_count": 50,
         "seed": str(7)},
        {"id": "p11_level3_seedmax_specials", "game_level": 3,
         "level_win_count": 0, "seed": str(0xFFFFFFFF),
         "unlocked_drink_ids": ["50", "60", "70"]},
        {"id": "p12_acquired_counts", "game_level": 4, "level_win_count": 8,
         "seed": str(0x13579BDF),
         "acquired_soul_counts": {
             "SOULS_COMMON_BLESSED01": 1,
             "SOULS_COMMON_ENVY05": 1,
             "SOULS_UNIQUE_ENVY04": 1,
             "SOULS_UNIQUE_LUST04": 1,
             "SOULS_COMMON_LUST05": 1,
             "SOULS_SPECIAL_ICE01": 1,
             "SOULS_COMMON_MISER01": 0,
             "SOULS_UNIQUE_GREED04": -2,
         }},
        {"id": "p13_unlocked_parse_edges", "game_level": 2,
         "level_win_count": 3, "seed": str(0x2468ACE0),
         "unlocked_drink_ids": ["010", "050", "abc", "-5", "9999999999999",
                                "120", "30", "040"]},
        {"id": "p14_seed_1_level2", "game_level": 2, "level_win_count": 0,
         "seed": str(1)},
        {"id": "p15_seed_deadbeef_level2", "game_level": 2,
         "level_win_count": 0, "seed": str(0xDEADBEEF)},
        {"id": "p16_seed_max_level2", "game_level": 2, "level_win_count": 0,
         "seed": str(0xFFFFFFFF)},
        {"id": "p17_seed_zero_level2", "game_level": 2, "level_win_count": 0,
         "seed": str(0)},
        {"id": "p18_round_index_no_effect", "game_level": 5,
         "level_win_count": 12, "round_index": 10000, "coins": 999999,
         "unlocked_drink_ids": all_drinks,
         "acquired_tip_ids": ["LustSoul", "Memo010"],
         "owned_key_item_ids": ["KEY_SILVER", "KEY_GOLD"],
         "ever_acquired_key_item_ids": ["KEY_SILVER", "KEY_GODDESS_FRAGMENT"],
         "seed": str(0x77777777)},
        {"id": "p19_level5_inprog_lose", "game_level": 5,
         "level_win_count": 20, "seed": str(0x55555555),
         "in_progress": True, "win": False,
         "unlocked_drink_ids": all_drinks},
        {"id": "p20_level5_inprog_win", "game_level": 5,
         "level_win_count": 20, "seed": str(0x55555555),
         "in_progress": True, "win": True,
         "unlocked_drink_ids": all_drinks},
        {"id": "p21_level5_phase99_lose_no_drinks", "game_level": 5,
         "level_win_count": 99, "seed": str(0x99999999),
         "in_progress": True, "win": False},
        {"id": "p22_level5_phase99_win", "game_level": 5,
         "level_win_count": 99, "seed": str(0x99999999),
         "in_progress": True, "win": True},
    ]
    for i, seed in enumerate((0x11111111, 0x22222222, 0x33333333,
                              0x44444444, 0x66666666, 0x88888888)):
        cases.append({"id": f"p23_level3_seed{i}", "game_level": 3,
                      "level_win_count": 4, "seed": seed,
                      "unlocked_drink_ids": ["50", "60", "70", "80"]})
    return cases


def build_flows():
    def flow(cid, kind, state=None, **kw):
        c = {"id": cid, "kind": kind}
        if state is not None:
            c["state"] = state
        c.update(kw)
        return c

    cases = []
    # choose_fam_room_door
    for fam in (False, True):
        for choice in (-1, 0, 1, 2, 3, 4):
            cases.append(flow(
                f"door_fam{int(fam)}_c{choice}", "choose_fam_room_door",
                {"fam_in_room": fam, "player_in_fam_room": fam},
                choice=choice))
    # choose_fam_room_exit
    for morning in (False, True):
        for fam in (False, True):
            for choice in (0, 1, 2, 3):
                cases.append(flow(
                    f"exit_m{int(morning)}_f{int(fam)}_c{choice}",
                    "choose_fam_room_exit",
                    {"fam_room_morning_talk": morning, "fam_in_room": fam,
                     "player_in_fam_room": True}, choice=choice))
    # resolve_fam_room_documents
    for choice in (-1, 0, 1, 2, 3):
        cases.append(flow(f"docs_c{choice}", "resolve_fam_room_documents",
                          {"acquired_tip_ids": []}, choice=choice))
    # resolve_door_to_bar
    drum = [
        (-3, False, False, "None"),
        (-1, False, False, "None"),
        (0, False, False, "None"),
        (1, False, False, "None"),
        (2, False, False, "None"),
        (0, True, False, "None"),
        (1, True, True, "Win"),
        (2, False, False, "Lose"),
        (5, False, True, "Win"),
        (0, False, True, "Lose"),
        (0, True, True, "Lose"),
        (100, True, False, "Win"),
    ]
    for idx, (rl, trip, lose, lr) in enumerate(drum):
        st = {"remain_life": rl, "trip_death": trip, "lose_search": lose,
              "last_result": lr, "search_active": True}
        cases.append(flow(f"bar_{idx}_rl{rl}_t{int(trip)}_l{int(lose)}_{lr}",
                          "resolve_door_to_bar", st))
    # apply_challenge_mood
    for bgm in (1, 3):
        for level in (-1, 0, 1, 2, 3, 4, 5, 6, 2147483647):
            cases.append(flow(f"mood_bgm{bgm}_l{level}", "apply_challenge_mood",
                              {"challenge_bgm_level": bgm}, level=level))
    # select_fam_talk_bgm
    bgm_levels = [-1, 0, 1, 2, 3, 4, 5, 6]
    for bgm in bgm_levels:
        for cm in (False, True):
            for gl in (1, 4, 5):
                cases.append(flow(f"bgm_{bgm}_{int(cm)}_{gl}",
                                  "select_fam_talk_bgm",
                                  {"challenge_bgm_level": bgm,
                                   "challenge_mode": cm, "game_level": gl}))
    # build_fam_talk_choices (full 2^4 cartesian)
    for cm in (False, True):
        for can5 in (False, True):
            for can10 in (False, True):
                for used in (False, True):
                    cases.append(flow(
                        f"choices_{int(cm)}{int(can5)}{int(can10)}{int(used)}",
                        "build_fam_talk_choices",
                        {"challenge_mode": cm, "challenge_can_advance5": can5,
                         "challenge_can_advance10": can10,
                         "bar_drink_used": used}))
    # execute_fam_talk_choice
    def ex(cid, choice, **state):
        return flow(cid, "execute_fam_talk_choice", state, choice=choice)

    for choice in (0, 1, 2, 5, 7, 8):
        cases.append(ex(f"exec_c{choice}_normal", choice,
                        challenge_mode=False, coins=500, game_level=1))
        cases.append(ex(f"exec_c{choice}_challenge", choice,
                        challenge_mode=True, coins=500, game_level=5,
                        challenge_can_advance5=True,
                        challenge_can_advance10=True, search_active=True))
    # OneDrinkOneChat
    cases.append(ex("exec_c6_ok", 6, bar_drink_used=False, search_active=True))
    cases.append(ex("exec_c6_used", 6, bar_drink_used=True, search_active=True))
    # Advance5 cases
    cases.append(ex("exec_c3_can5_false", 3, challenge_mode=True,
                    challenge_can_advance5=False, coins=1000, game_level=5))
    cases.append(ex("exec_c3_not_max", 3, challenge_mode=True,
                    challenge_can_advance5=True, coins=1000, game_level=4))
    cases.append(ex("exec_c3_insufficient", 3, challenge_mode=True,
                    challenge_can_advance5=True, coins=300, game_level=5))
    cases.append(ex("exec_c3_ok", 3, challenge_mode=True,
                    challenge_can_advance5=True, coins=400, game_level=5,
                    level_win_count=0, search_active=True))
    cases.append(ex("exec_c3_ok_win90", 3, challenge_mode=True,
                    challenge_can_advance5=True, coins=500, game_level=5,
                    level_win_count=90, search_active=True))
    cases.append(ex("exec_c3_exceeds", 3, challenge_mode=True,
                    challenge_can_advance5=True, coins=10000, game_level=5,
                    level_win_count=95, search_active=True))
    cases.append(ex("exec_c3_win_neg", 3, challenge_mode=True,
                    challenge_can_advance5=True, coins=1000, game_level=5,
                    level_win_count=-1, search_active=True))
    cases.append(ex("exec_c3_win_intmax", 3, challenge_mode=True,
                    challenge_can_advance5=True, coins=1000, game_level=5,
                    level_win_count=2147483647, search_active=True))
    # Advance10 cases
    cases.append(ex("exec_c4_can10_false", 4, challenge_mode=True,
                    challenge_can_advance10=False, coins=1000, game_level=5))
    cases.append(ex("exec_c4_not_max", 4, challenge_mode=True,
                    challenge_can_advance10=True, coins=1000, game_level=4))
    cases.append(ex("exec_c4_insufficient", 4, challenge_mode=True,
                    challenge_can_advance10=True, coins=799, game_level=5,
                    level_win_count=0))
    cases.append(ex("exec_c4_ok", 4, challenge_mode=True,
                    challenge_can_advance10=True, coins=800, game_level=5,
                    level_win_count=0, search_active=True))
    cases.append(ex("exec_c4_ok_win80", 4, challenge_mode=True,
                    challenge_can_advance10=True, coins=2000, game_level=5,
                    level_win_count=80, search_active=True))
    cases.append(ex("exec_c4_exceeds", 4, challenge_mode=True,
                    challenge_can_advance10=True, coins=5000, game_level=5,
                    level_win_count=89, search_active=True))
    # Select bar talk case
    for table in (0, 3, 4, 5):
        for tip in (False, True):
            st = {"challenge_mode": True, "fam_table_level": table}
            if tip:
                st["acquired_tip_ids"] = ["LustSoul"]
            cases.append(flow(f"barcase_cm_t{table}_tip{int(tip)}",
                              "select_bar_talk_case", st))
    for gl in (-1, 0, 1, 2, 4, 5, 6):
        for tip in (False, True):
            st = {"game_level": gl}
            if tip:
                st["acquired_tip_ids"] = ["LustSoul"]
            cases.append(flow(f"barcase_gl{gl}_tip{int(tip)}",
                              "select_bar_talk_case", st))
    for memo in (False, True):
        for silver in (False, True):
            for owned in (False, True):
                st = {"game_level": 3,
                      "ever_acquired_key_item_ids": ["KEY_SILVER"] if silver else []}
                if memo:
                    st["acquired_tip_ids"] = ["Memo010"]
                if owned:
                    st["owned_key_item_ids"] = ["KEY_SILVER"]
                cases.append(flow(
                    f"barcase_gl3_m{int(memo)}_s{int(silver)}_o{int(owned)}",
                    "select_bar_talk_case", st))
    return cases


def build_fixtures():
    return {
        "u06": build_u06(),
        "u10": build_u10(),
        "u17": build_u17(),
        "u02_draw": build_u02_draw(),
        "placement": build_placement(),
        "flows": build_flows(),
    }


def build_expected(fixtures: dict, catalog: dict) -> dict:
    exp = {}
    exp.update(model.expected_u06(fixtures["u06"]))
    exp.update(model.expected_u10(fixtures["u10"]))
    exp.update(model.expected_u17(fixtures["u17"]))
    exp["catalog_challenge"] = model.expected_catalog_challenge(catalog)
    exp["u02_draw"] = model.expected_u02_draw(fixtures["u02_draw"])
    exp["placement"] = model.expected_placement(catalog, fixtures["placement"])
    exp["flows"] = flows.expected_flows(catalog, fixtures["flows"])
    return exp


# ---------------------------------------------------------------------------
# Strict comparison
# ---------------------------------------------------------------------------

def _type_tag(v):
    if isinstance(v, bool):
        return "bool"
    if isinstance(v, int):
        return "int"
    if isinstance(v, float):
        return "float"
    if isinstance(v, str):
        return "str"
    if v is None:
        return "null"
    if isinstance(v, list):
        return "list"
    if isinstance(v, dict):
        return "dict"
    return type(v).__name__


def compare_values(expected, actual, path, out, limit=60):
    if len(out) >= limit:
        return
    te, ta = _type_tag(expected), _type_tag(actual)
    if te != ta:
        out.append({"path": path, "expected": expected, "expected_type": te,
                    "actual": actual, "actual_type": ta,
                    "reason": "type_mismatch"})
        return
    if isinstance(expected, dict):
        for key in sorted(expected):
            if key not in actual:
                out.append({"path": f"{path}.{key}", "reason": "missing_key",
                            "expected": expected[key]})
                continue
            compare_values(expected[key], actual[key], f"{path}.{key}", out, limit)
        for key in sorted(actual):
            if key not in expected:
                out.append({"path": f"{path}.{key}", "reason": "unexpected_key",
                            "actual": actual[key]})
        return
    if isinstance(expected, list):
        if len(expected) != len(actual):
            out.append({"path": path, "reason": "length_mismatch",
                        "expected_len": len(expected),
                        "actual_len": len(actual)})
            # Still compare overlapping items for context.
            common = min(len(expected), len(actual))
        else:
            common = len(expected)
        for i in range(common):
            compare_values(expected[i], actual[i], f"{path}[{i}]", out, limit)
        return
    if expected != actual:
        out.append({"path": path, "reason": "value_mismatch",
                    "expected": expected, "actual": actual})


def compare_all(expected: dict, actual: dict, limit=60):
    mismatches = []
    sections = {}
    for section in sorted(expected):
        before = len(mismatches)
        if section not in actual:
            mismatches.append({"path": section, "reason": "missing_section"})
        else:
            compare_values(expected[section], actual[section], section,
                           mismatches, limit)
        sections[section] = {
            "match": len(mismatches) == before,
            "mismatch_count": len(mismatches) - before,
            "item_count": _count_items(expected[section]),
        }
    extra = sorted(k for k in actual if k not in expected and k != "schema")
    for key in extra:
        mismatches.append({"path": key, "reason": "unexpected_section"})
    return mismatches, sections, extra


def _count_items(v):
    if isinstance(v, list):
        return len(v)
    if isinstance(v, dict):
        return len(v)
    return 1


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--probe", default=str(REPO_ROOT.parent / "build-a6" / "bin" /
                                          "p16_agent6_search_parity_probe.exe"))
    ap.add_argument("--fixtures", help="write generated input fixtures JSON here")
    ap.add_argument("--output-copy", help="copy raw probe output JSON here")
    ap.add_argument("--check", action="store_true",
                    help="run parity check (default action)")
    ap.add_argument("--write-evidence",
                    help="write deterministic evidence JSON to this path")
    ap.add_argument("--json", action="store_true",
                    help="print the evidence JSON to stdout")
    args = ap.parse_args()

    probe = Path(args.probe)
    if not probe.is_file():
        print(f"ERROR: probe binary not found: {probe}", file=sys.stderr)
        return 2

    catalog = model.load_catalog_model()
    fixtures = build_fixtures()
    fixture_bytes = (json.dumps(fixtures, sort_keys=True, separators=(",", ":"))
                     + "\n").encode("utf-8")
    if args.fixtures:
        Path(args.fixtures).write_bytes(fixture_bytes)

    expected = build_expected(fixtures, catalog)

    with tempfile.TemporaryDirectory(prefix="p16a6_") as tmp:
        in_path = Path(tmp) / "input.json"
        out_path = Path(tmp) / "output.json"
        in_path.write_bytes(fixture_bytes)
        proc = subprocess.run([str(probe), str(in_path), str(out_path)],
                              capture_output=True, text=True)
        if proc.returncode != 0:
            print(f"ERROR: probe exited {proc.returncode}: {proc.stderr}",
                  file=sys.stderr)
            return 2
        if not out_path.is_file():
            print("ERROR: probe did not write output", file=sys.stderr)
            return 2
        out_bytes = out_path.read_bytes()
    if args.output_copy:
        Path(args.output_copy).write_bytes(out_bytes)

    try:
        actual = json.loads(out_bytes.decode("utf-8"))
    except Exception as exc:  # noqa: BLE001
        print(f"ERROR: cannot parse probe output JSON: {exc}", file=sys.stderr)
        return 2
    if actual.get("schema") != "p16_agent6_search_parity_probe_v1":
        print(f"ERROR: unexpected probe schema {actual.get('schema')!r}",
              file=sys.stderr)
        return 2

    mismatches, sections, extra = compare_all(expected, actual)
    ok = not mismatches and not extra
    total_cases = sum(s["item_count"] for s in sections.values())

    evidence = {
        "schema": "p16_agent6_search_parity_evidence_v1",
        "probe_binary_sha256": sha256_bytes(probe.read_bytes()),
        "inputs_sha256": sha256_bytes(fixture_bytes),
        "probe_output_sha256": sha256_bytes(out_bytes),
        "sections": sections,
        "extra_sections": extra,
        "total_compared_items": total_cases,
        "mismatch_count": len(mismatches),
        "mismatches": mismatches,
        "result": "PASS" if ok else "FAIL",
    }

    if args.write_evidence:
        Path(args.write_evidence).write_text(
            json.dumps(evidence, indent=2, sort_keys=True) + "\n",
            encoding="utf-8", newline="\n")

    if args.json:
        print(json.dumps(evidence, indent=2, sort_keys=True))
    else:
        print(f"probe: {probe.name} sha256={evidence['probe_binary_sha256']}")
        print(f"inputs: sha256={evidence['inputs_sha256']}")
        print(f"output: sha256={evidence['probe_output_sha256']}")
        for name in sorted(sections):
            s = sections[name]
            print(f"  {name}: {'PASS' if s['match'] else 'FAIL'} "
                  f"items={s['item_count']} mismatches={s['mismatch_count']}")
        if extra:
            print(f"  extra sections: {extra}")
        if mismatches:
            print("MISMATCHES:")
            for m in mismatches[:40]:
                print("  " + json.dumps(m, sort_keys=True))
            if len(mismatches) > 40:
                print(f"  ... {len(mismatches) - 40} more")
        print(f"total_items={total_cases} mismatches={len(mismatches)}")
        print("RESULT: " + evidence["result"])
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
