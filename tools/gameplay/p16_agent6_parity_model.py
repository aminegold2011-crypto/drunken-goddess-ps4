#!/usr/bin/env python3
"""Independent expected-value model for the p16 agent-6 search parity harness.

Sources of truth used here (never the C++ implementation itself):
  * tools/gameplay/p06_search_rules_oracle.py (recovered U02/U06/U10/U17 helpers)
  * analysis/gameplay/extracted/data/{souls,drinks,game_levels,main_game_rule}.json
  * analysis/gameplay/p16_agent39_level_data_evidence.json (enum byte table and
    cooked level draw defaults)
  * tools/gameplay/gen_search_collection_data.py B10_ACTORS (rabbit spot table
    derived from b10 search_mode.json)

Every function returns plain JSON-compatible Python objects. The harness
compares them field-for-field with the observed output of the host C++ probe.
"""

from __future__ import annotations

import importlib.util
import json
import struct
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
DATA_DIR = REPO_ROOT / "analysis" / "gameplay" / "extracted" / "data"
ENUM_EVIDENCE = REPO_ROOT / "analysis" / "gameplay" / "p16_agent39_level_data_evidence.json"

MAX_COUNTER = 1000000000
INT_MIN = -2147483648
INT_MAX = 2147483647

FAM_TALK_TOKENS = {
    "choice01": "@text:DA_LocalizeTextData_UI:SYS_DIALOGUE_99inHELL_CHOICE01",
    "choice02": "@text:DA_LocalizeTextData_UI:SYS_DIALOGUE_99inHELL_CHOICE02",
    "choice03": "@text:DA_LocalizeTextData_UI:SYS_DIALOGUE_99inHELL_CHOICE03",
    "explore": "@text:DA_LocalizeTextData_UI:SYS_05BTN_CHO_010",
    "one_drink": "@text:DA_LocalizeTextData_UI:SYS_05BTN_CHO_020",
    "mood": "@text:DA_LocalizeTextData_UI:SYS_05BTN_CHO_99",
    "femme": "@text:DA_LocalizeTextData_UI:SYS_05BTN_CHO_000",
}

# FamTalkChoice / FlowAction enum integer values (search_collection.h order).
CHOICE_NONE = 0
CHOICE_FEMME = 1
CHOICE_NEXT = 2
CHOICE_ADV5 = 3
CHOICE_ADV10 = 4
CHOICE_EXPLORE = 5
CHOICE_ONEDRINK = 6
CHOICE_CHANGEMOOD = 7

ACTION_NONE = 0
ACTION_START_MAIN = 1
ACTION_CONTINUE = 2
ACTION_BAR_DRINK = 3
ACTION_CHANGE_MOOD = 4
ACTION_ADVANCE = 5


def _load_module(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


ORACLE = _load_module("p06_search_rules_oracle", REPO_ROOT / "tools" / "gameplay" / "p06_search_rules_oracle.py")
_GEN = _load_module("gen_search_collection_data", REPO_ROOT / "tools" / "gameplay" / "gen_search_collection_data.py")


# ---------------------------------------------------------------------------
# Primitive helpers
# ---------------------------------------------------------------------------

def f32(value: float) -> float:
    return struct.unpack("<f", struct.pack("<f", float(value)))[0]


def i32(value: int) -> int:
    v = int(value) & 0xFFFFFFFF
    return v - 0x100000000 if v >= 0x80000000 else v


def clamp_int(value: int, lo: int, hi: int) -> int:
    value = int(value)
    return lo if value < lo else (hi if value > hi else value)


def fnv1a64(text: str) -> int:
    h = 1469598103934665603
    for b in text.encode("utf-8"):
        h ^= b
        h = (h * 1099511628211) & 0xFFFFFFFFFFFFFFFF
    return h


def parse_uint_token(token: str):
    """Canonical decimal parser of SearchRuntime::parse_uint_token."""
    if not token:
        return None
    value = 0
    for ch in token:
        if ch < "0" or ch > "9":
            return None
        value = value * 10 + (ord(ch) - 48)
        if value > MAX_COUNTER:
            return None
    return value


def valid_id_token(value: str) -> bool:
    if not value or len(value) > 128:
        return False
    for ch in value:
        code = ord(ch)
        if code < 0x20 or code == 0x7F:
            return False
    return True


def _asset_name(ref) -> str:
    if not ref:
        return ""
    asset = ref.get("asset", "") if isinstance(ref, dict) else str(ref)
    return asset.rsplit("/", 1)[-1]


def _strip_enum(value) -> str:
    if not value:
        return ""
    text = str(value)
    return text.rsplit("::", 1)[-1] if "::" in text else text


def _num(value, default=0):
    if value is None:
        return default
    if isinstance(value, bool):
        return 1 if value else 0
    if isinstance(value, (int, float)):
        return int(value)
    return default


# ---------------------------------------------------------------------------
# Cooked catalog model
# ---------------------------------------------------------------------------

def load_catalog_model() -> dict:
    souls_raw = json.loads((DATA_DIR / "souls.json").read_text(encoding="utf-8"))
    drinks_raw = json.loads((DATA_DIR / "drinks.json").read_text(encoding="utf-8"))
    levels_raw = json.loads((DATA_DIR / "game_levels.json").read_text(encoding="utf-8"))
    main_raw = json.loads((DATA_DIR / "main_game_rule.json").read_text(encoding="utf-8"))
    enum_ev = json.loads(ENUM_EVIDENCE.read_text(encoding="utf-8"))

    enum_spot: dict[int, str] = {}
    for entry in enum_ev["enum_table"]["entries"]:
        short = entry.get("spot_short")
        if short:
            enum_spot[int(entry["value"])] = str(short)
    spot_to_byte = {short: byte for byte, short in enum_spot.items()}

    rabbit_spots = {row[2] for row in _GEN.B10_ACTORS if row[4]}

    souls = []
    for asset in souls_raw["assets"]:
        p = asset["properties"]
        name = asset["name"]
        if name.startswith("DA_Soul_Common_"):
            cat = "Common"
        elif name.startswith("DA_Soul_Special_"):
            cat = "Special"
        elif name.startswith("DA_Soul_Unique_"):
            cat = "Unique"
        else:
            cat = "Unknown"
        cond = p.get("AppearCondition") or {}
        acq = p.get("AcquireEffect") or {}
        souls.append({
            "asset_name": name,
            "soul_id": str(p.get("SoulID", "")),
            "category": cat,
            "guaranteed": bool(p.get("bGuaranteedWhenAvailable", False)),
            "draw_weight": _num(p.get("DrawWeight"), 0),
            "draw_series_id": str(p.get("DrawSeriesID") or ""),
            "appear_on": _strip_enum(p.get("AppearOn")),
            "fixed_spots": [_strip_enum(x) for x in (p.get("FixedSpotCandidates") or [])],
            "min_game_level": _num(cond.get("MinGameLevel"), 0),
            "allowed_game_levels": [int(x) for x in (cond.get("AllowedGameLevels") or [])],
            "required_level_win_count": _num(cond.get("RequiredLevelWinCount"), 0),
            "required_soul_ids": list(cond.get("RequiredSoulIDs") or []),
            "required_unlocked_special_drink_count": _num(
                cond.get("RequiredUnlockedSpecialDrinkCount"), 0
            ),
            "required_tip_id": str(cond.get("RequiredTipID") or ""),
            "grant_key_items": list(acq.get("GrantKeyItems") or []),
        })
    soul_index = {s["soul_id"]: i + 1 for i, s in enumerate(souls)}

    drinks = []
    for asset in drinks_raw["assets"]:
        p = asset["properties"]
        drinks.append({
            "drink_id": _num(p.get("DrinkID"), 0),
            "is_special": bool(p.get("bIsSpecial", False)),
            "draw_only_by_transform": bool(p.get("bDrawOnlyByTransform", False)),
            "enabled": True,
        })

    levels = []
    for asset in levels_raw["assets"]:
        p = asset["properties"]
        ac = p.get("AdvanceCondition") or {}
        levels.append({
            "asset_name": asset["name"],
            "level_index": _num(p.get("LevelIndex"), 1),
            "advance_enabled": bool(ac.get("bEnabled", True)),
            "advance_required_wins": _num(ac.get("RequiredLevelWinCount"), 0),
        })
    levels.sort(key=lambda x: x["level_index"])

    main = main_raw["assets"][0]["properties"]
    initial_drinks = []
    for ref in main.get("InitialUnlockedDrinks") or []:
        nm = _asset_name(ref)
        marker = nm.rsplit("_", 1)[-1]
        initial_drinks.append(int(marker) if marker.isdigit() else 0)

    level_draw = {}
    for row in enum_ev["cooked_levels"]["levels"]:
        eff = row["effective_draw"]
        level_draw[int(row["level_index"])] = {
            "soul_drop_count": int(eff["soul_drop_count"]),
            "unique_soul_draw_rate": int(eff["unique_soul_draw_rate"]),
            "soul_spot_candidates": [int(x) for x in eff["soul_spot_candidates"]],
        }

    return {
        "souls": souls,
        "soul_index": soul_index,
        "drinks": drinks,
        "levels": levels,
        "max_level": max(l["level_index"] for l in levels),
        "initial_drinks": initial_drinks,
        "enum_spot": enum_spot,
        "spot_to_byte": spot_to_byte,
        "rabbit_spots": rabbit_spots,
        "level_draw": level_draw,
    }


# ---------------------------------------------------------------------------
# Recovered native eligibility (C02 0x144e2f600 / search_collection.cpp)
# ---------------------------------------------------------------------------

def native_count_unique_special_drinks(unlocked_drinks: list[dict]) -> int:
    ids = set()
    for d in unlocked_drinks:
        if not d.get("present", True):
            continue
        if not d.get("enabled", True):
            continue
        if not d.get("is_special", True):
            continue
        if d.get("draw_only_by_transform", False):
            continue
        ids.add(int(d.get("drink_id", 0)) & 0xFFFFFFFF)
    return len(ids)


def native_soul_eligibility(obj: dict, inp: dict) -> bool:
    if not obj.get("enabled", True):
        return False
    if int(obj.get("category", 0)) != 1 and int(inp.get("acquired_value", 0)) > 0:
        return False
    challenge_mode = bool(inp.get("progress_present", True)) and (
        bool(inp.get("is_challenge_mode", False))
        or bool(inp.get("final_level_flag", False))
    )
    grant = int(obj.get("grant_key_items_num", 0))
    if grant == 0 and obj.get("final_gate", False):
        grant = 1
    shortcut = False
    if challenge_mode:
        if grant != 0:
            return False
        shortcut = True
    if not shortcut:
        level = int(inp.get("level", 0))
        if level < int(obj.get("min_level", 0)):
            return False
        stage_list = obj.get("stage_list") or []
        if stage_list and level not in [int(v) for v in stage_list]:
            return False
        if int(inp.get("phase", 0)) < int(obj.get("min_phase", 0)):
            return False
        required_special = int(obj.get("required_unlocked_special_drink_count", 0))
        if required_special == 0 and obj.get("challenge_gate", False):
            required_special = 1
        if required_special > 0:
            if not inp.get("progress_present", True):
                return False
            if native_count_unique_special_drinks(inp.get("unlocked_drinks") or []) < required_special:
                return False
    counts = inp.get("required_soul_counts") or {}
    for rid in obj.get("required_soul_ids") or []:
        if int(counts.get(int(rid), 0)) <= 0:
            return False
    if not shortcut:
        if int(obj.get("required_tip_id", 0)) != 0 or obj.get("required_flag", False):
            if not inp.get("progress_present", True) or not inp.get("flag_satisfied", False):
                return False
    return True


def _elig_from_spot(spot: dict, inp_base: dict, acquired_value=None) -> bool:
    obj = {
        "enabled": spot.get("enabled", True),
        "category": spot.get("category", 0),
        "min_level": spot.get("min_level", 0),
        "stage_list": spot.get("stage_list") or [],
        "min_phase": spot.get("min_phase", 0),
        "required_soul_ids": spot.get("required_soul_ids") or [],
        "required_flag": spot.get("required_flag", False),
        "required_tip_id": spot.get("required_tip_id", 0),
        "final_gate": spot.get("final_gate", False),
        "grant_key_items_num": spot.get("grant_key_items_num", 0),
        "challenge_gate": spot.get("challenge_gate", False),
        "required_unlocked_special_drink_count": spot.get(
            "required_unlocked_special_drink_count", 0
        ),
    }
    inp = dict(inp_base)
    inp["acquired_value"] = spot.get("acquired_count", 0) if acquired_value is None else acquired_value
    return native_soul_eligibility(obj, inp)


# ---------------------------------------------------------------------------
# Recovered native draw (0x144e2c080 / DrawSearchAssignments)
# ---------------------------------------------------------------------------

def native_draw_search_assignments(draw_in: dict) -> dict:
    seed = int(draw_in.get("seed_state", 0)) & 0xFFFFFFFF
    param3 = int(draw_in.get("param3_byte", 0)) & 0xFF
    spots = draw_in.get("spots") or []
    level_data = draw_in.get("level_data") or {}

    inp_base = {
        "level": int(draw_in.get("level", 0)),
        "phase": int(draw_in.get("phase", 0)),
        "final_level_flag": bool(draw_in.get("final_level_flag", False)),
        "flag_satisfied": bool(draw_in.get("flag_satisfied", False)),
        "progress_present": bool(draw_in.get("progress_present", True)),
        "is_challenge_mode": bool(draw_in.get("is_challenge_mode", False)),
        "required_soul_counts": {
            int(k): int(v) for k, v in (draw_in.get("acquired_soul_counts") or {}).items()
        },
        "unlocked_drinks": draw_in.get("unlocked_drinks") or [],
    }

    records: list[dict] = []
    assigned_bytes: set[int] = set()

    # Pass 1: AppearOn spots (runs for every param3; param3 == 0 stops after).
    for spot in spots:
        appear_on = [int(b) & 0xFF for b in (spot.get("appear_on") or [])]
        if not appear_on:
            continue
        mode = int(spot.get("mode", 0))
        if param3 == 0:
            accepted = mode in (1, 2)
        else:
            accepted = mode in (0, 2)
        if not accepted:
            continue
        distinct = []
        for b in appear_on:
            if b != 0 and b not in distinct:
                distinct.append(b)
        if not distinct:
            continue
        if len(distinct) == 1:
            choice = distinct[0]
        else:
            seed, idx = ORACLE.rng_index(seed, len(distinct))
            choice = distinct[idx]
        records.append({"byte": choice, "id": int(spot.get("id", 0))})
        assigned_bytes.add(choice)

    if param3 != 0:
        # Pass 2: filter/dedupe candidate bytes, forward Fisher-Yates.
        level_bytes: list[int] = []
        for raw in level_data.get("bytes") or []:
            b = int(raw) & 0xFF
            if b == 0 or b in assigned_bytes or b in level_bytes:
                continue
            level_bytes.append(b)
        n = len(level_bytes)
        fy = ORACLE.fisher_yates_forward(seed, level_bytes)
        seed = int(fy["seed"])
        level_bytes = [int(x) for x in fy["items"]]

        limit = max(0, min(int(level_data.get("limit", 0)), n))
        cap = clamp_int(int(level_data.get("weight_cap", 0)), 0, 100)

        pool_a: list[int] = []
        pool_b: list[int] = []
        for idx, spot in enumerate(spots):
            if int(spot.get("appearon_flag", 0)) != 0:
                continue
            if spot.get("appear_on"):
                continue
            if int(spot.get("weight", 0)) <= 0:
                continue
            if int(spot.get("mode", 0)) not in (0, 2):
                continue
            if not _elig_from_spot(spot, inp_base):
                continue
            if int(spot.get("category", 0)) == 0:
                pool_a.append(idx)
            else:
                pool_b.append(idx)

        for slot in range(limit):
            if not pool_a and not pool_b:
                break
            seed, roll = ORACLE.rng_index(seed, 100)
            want_a = roll < cap
            choose_a = bool(pool_a) and (not pool_b or want_a)
            if choose_a:
                cands = [
                    {
                        "id": int(spots[i].get("id", 0)),
                        "weight": int(spots[i].get("weight", 0)),
                        "group_key": int(spots[i].get("group_key", 0)) & 0xFFFFFFFFFFFFFFFF,
                    }
                    for i in pool_a
                ]
                picked = ORACLE.pick_grouped(seed, cands)
                seed = int(picked["seed"])
                chosen_id = int(picked["picked_id"])
                for pos, i in enumerate(pool_a):
                    if int(spots[i].get("id", 0)) == chosen_id:
                        pool_a.pop(pos)
                        break
            else:
                cands = [
                    {
                        "id": int(spots[i].get("id", 0)),
                        "weight": max(0, int(spots[i].get("weight", 0))),
                    }
                    for i in pool_b
                ]
                total = sum(c["weight"] for c in cands)
                if total > 0:
                    picked = ORACLE.pick_weighted(seed, cands)
                    seed = int(picked["seed"])
                    chosen_id = int(picked["picked_id"])
                    for pos, i in enumerate(pool_b):
                        if int(spots[i].get("id", 0)) == chosen_id:
                            pool_b.pop(pos)
                            break
                else:
                    chosen_id = int(spots[pool_b[-1]].get("id", 0))
                    pool_b.pop()
            records.append({"byte": level_bytes[slot], "id": chosen_id})

    return {"final_state": seed & 0xFFFFFFFF, "records": records}


# ---------------------------------------------------------------------------
# U06 / U17 / U10 expected models
# ---------------------------------------------------------------------------

def expected_u06(fixture: dict) -> dict:
    out_bool = []
    for c in fixture.get("bool_writes") or []:
        r = ORACLE.set_fam_in_room(bool(c.get("prev")), bool(c.get("new")))
        out_bool.append({
            "id": str(c.get("id", "")),
            "value": bool(r["value"]),
            "mark_dirty": bool(r["mark_dirty"]),
            "broadcast": bool(r["broadcast"]),
        })
    out_player = []
    for c in fixture.get("player_writes") or []:
        r = ORACLE.set_player_in_fam_room(bool(c.get("new")))
        out_player.append({"id": str(c.get("id", "")), "value": bool(r["value"])})
    return {
        "u06_propertyless": bool(ORACLE.propertyless_bool_default()),
        "u06_bool_writes": out_bool,
        "u06_player_writes": out_player,
    }


def expected_u17(fixture: dict) -> dict:
    compare = []
    for c in fixture.get("compare") or []:
        op = int(c.get("op", 0))
        a = int(c.get("a", 0))
        b = int(c.get("b", 0))
        compare.append({"id": str(c.get("id", "")), "result": bool(ORACLE.compare_op(op, a, b))})
    conds = []
    for c in fixture.get("conds") or []:
        shape = str(c.get("shape", "default"))
        current = int(c.get("current", 0))
        op_fx = int(c.get("op", 0))
        value_fx = int(c.get("value", 1))
        if shape == "default":
            op_eff, value_eff = 0, 1
        elif shape == "op_only":
            op_eff, value_eff = op_fx, 1
        else:
            op_eff, value_eff = op_fx, value_fx
        res = bool(ORACLE.cond_default_compare(current, op_eff, value_eff))
        conds.append({"id": str(c.get("id", "")), "result": res})
    return {"u17_compare": compare, "u17_conds": conds}


def _norm_record(fx: dict | None) -> dict:
    if not isinstance(fx, dict):
        return {"enabled": False, "required_wins": 0, "has_skip_options": False, "skip_options": []}
    has_flag = "has_skip_options" in fx
    so = fx.get("skip_options")
    has_so = "skip_options" in fx and so is not None
    enabled = bool(fx.get("enabled", False))
    required_wins = int(fx.get("required_wins", 0))
    has_skip = bool(fx.get("has_skip_options", False)) if has_flag else has_so
    options: list[tuple[int, int]] = []
    if has_so:
        if isinstance(so, list):
            for item in so:
                if isinstance(item, dict):
                    options.append((int(item.get("rounds", 0)), int(item.get("cost", 0))))
        elif isinstance(so, dict):
            parsed = []
            for key, val in so.items():
                try:
                    k = int(key)
                except (TypeError, ValueError):
                    continue
                if isinstance(val, (int, float)) and not isinstance(val, bool):
                    parsed.append((k, int(val)))
            parsed.sort(key=lambda kv: kv[0])
            options = parsed
    return {
        "enabled": enabled,
        "required_wins": required_wins,
        "has_skip_options": has_skip,
        "skip_options": options,
    }


def _norm_data(fx: dict | None) -> dict | None:
    if not isinstance(fx, dict):
        return None
    recs = {}
    raw_recs = fx.get("records")
    if isinstance(raw_recs, dict):
        for key, val in raw_recs.items():
            try:
                k = int(key)
            except (TypeError, ValueError):
                continue
            if isinstance(val, dict):
                recs[k] = _norm_record(val)
    return {
        "max_level": int(fx.get("max_level", 0)),
        "has_cur_level": bool(fx.get("has_cur_level", False)),
        "cur_level": int(fx.get("cur_level", 0)),
        "records": recs,
    }


def _skip_cost(rec: dict, rounds: int) -> int:
    rounds = int(rounds)
    if not rec["has_skip_options"]:
        if rounds == 5:
            return 400
        if rounds == 10:
            return 800
        return -1
    for r, c in rec["skip_options"]:
        if r == rounds:
            return c
    return -1


def _lookup_cost(data: dict | None, rounds: int) -> int:
    if data is None or data["max_level"] <= 0:
        return -1
    key = data["cur_level"] if data["has_cur_level"] else data["max_level"]
    rec = data["records"].get(key)
    if rec is None:
        return -1
    return _skip_cost(rec, rounds)


def _to_oracle_data(data: dict | None) -> dict | None:
    if data is None:
        return None
    recs = {}
    for lvl, rec in data["records"].items():
        d = {"enabled": rec["enabled"], "required_wins": rec["required_wins"]}
        if rec["has_skip_options"]:
            opts = {}
            for r, c in rec["skip_options"]:
                opts.setdefault(int(r), int(c))
            d["skip_options"] = opts
        recs[str(lvl)] = d
    out = {"max_level": data["max_level"], "records": recs}
    if data["has_cur_level"]:
        out["cur_level"] = data["cur_level"]
    return out


def _can_advance(player: dict, data: dict | None, rounds: int) -> bool:
    if data is None or data["max_level"] <= 1 or data["max_level"] <= 0:
        return False
    if int(player.get("level", 0)) != data["max_level"]:
        return False
    rec = data["records"].get(data["max_level"])
    if rec is None:
        return False
    cost = _skip_cost(rec, rounds)
    if cost < 0:
        return False
    if not rec["enabled"]:
        return False
    win = int(player.get("win_count", 0))
    if win + 1 < 1:
        return False
    if int(rounds) <= 0:
        return False
    if int(player.get("coins", 0)) < cost:
        return False
    if rec["required_wins"] <= 0:
        return False
    if win + 1 + int(rounds) > rec["required_wins"]:
        return False
    return True


def _advance(player0: dict, data: dict | None, rounds: int, cost_arg: int) -> dict:
    odata = _to_oracle_data(data)
    p = {
        "level": int(player0.get("level", 0)),
        "win_count": int(player0.get("win_count", 0)),
        "coins": int(player0.get("coins", 0)),
    }
    res = ORACLE.advance_challenge_rounds(dict(p), odata, int(rounds), int(cost_arg))
    if res.get("ok"):
        return {
            "ok": True,
            "reason": "",
            "coins": int(res["coins"]),
            "win_count": int(res["win_count"]),
            "level": p["level"],
            "cleared_1dc": 0,
            "cleared_1e0": 0,
            "touched_41a": 1,
        }
    return {
        "ok": False,
        "reason": str(res.get("reason", "")),
        "coins": p["coins"],
        "win_count": p["win_count"],
        "level": p["level"],
        "cleared_1dc": 0,
        "cleared_1e0": 0,
        "touched_41a": 0,
    }


def expected_u10(fixture: dict) -> dict:
    skip_costs = []
    for c in fixture.get("skip_cost") or []:
        rec = _norm_record(c.get("record"))
        skip_costs.append({
            "id": str(c.get("id", "")),
            "cost": _skip_cost(rec, int(c.get("rounds", 0))),
        })
    lookup_costs = []
    for c in fixture.get("lookup_cost") or []:
        data = _norm_data(c.get("data"))
        lookup_costs.append({
            "id": str(c.get("id", "")),
            "cost": _lookup_cost(data, int(c.get("rounds", 0))),
        })
    can_adv = []
    for c in fixture.get("can_advance") or []:
        data = _norm_data(c.get("data"))
        player = c.get("player") or {}
        can_adv.append({
            "id": str(c.get("id", "")),
            "result": bool(_can_advance(player, data, int(c.get("rounds", 0)))),
        })
    advances = []
    for c in fixture.get("advance") or []:
        data = _norm_data(c.get("data"))
        player = c.get("player") or {}
        r = _advance(player, data, int(c.get("rounds", 0)), int(c.get("cost_arg", 0)))
        row = {"id": str(c.get("id", ""))}
        row.update(r)
        advances.append(row)
    return {
        "u10_skip_costs": skip_costs,
        "u10_lookup_costs": lookup_costs,
        "u10_can_advance": can_adv,
        "u10_advances": advances,
    }


def catalog_challenge_data(catalog: dict) -> dict:
    data = {
        "max_level": 0,
        "has_cur_level": False,
        "cur_level": 0,
        "records": {},
    }
    for lvl in catalog["levels"]:
        li = int(lvl["level_index"])
        if li > data["max_level"]:
            data["max_level"] = li
        data["records"][li] = {
            "enabled": bool(lvl["advance_enabled"]),
            "required_wins": int(lvl["advance_required_wins"]),
            "has_skip_options": False,
            "skip_options": [],
        }
    return data


def expected_catalog_challenge(catalog: dict) -> dict:
    data = catalog_challenge_data(catalog)
    return {
        "max_level": data["max_level"],
        "has_cur_level": data["has_cur_level"],
        "cur_level": data["cur_level"],
        "records": {
            str(k): {
                "enabled": rec["enabled"],
                "required_wins": rec["required_wins"],
                "has_skip_options": rec["has_skip_options"],
                "skip_options": [
                    {"rounds": r, "cost": c} for r, c in rec["skip_options"]
                ],
            }
            for k, rec in sorted(data["records"].items())
        },
        "lookup5": _lookup_cost(data, 5),
        "lookup10": _lookup_cost(data, 10),
    }


# ---------------------------------------------------------------------------
# Placement through SearchRuntime::import_profile + recovered native placement
# ---------------------------------------------------------------------------

def _spot_from_catalog_soul(catalog: dict, idx: int, soul: dict, acq_counts: dict[str, int]) -> dict:
    native_id = idx + 1
    stage_list = [int(x) for x in soul["allowed_game_levels"]]
    if soul["appear_on"] == "Lose":
        mode = 1
        appearon_flag = 1
        appear_on = []
        for fixed in soul["fixed_spots"]:
            b = catalog["spot_to_byte"].get(fixed)
            if b is not None and b != 0 and b not in appear_on:
                appear_on.append(int(b))
    else:
        mode = 0
        appearon_flag = 0
        appear_on = []
    required_ids = []
    for req in soul["required_soul_ids"]:
        rid = catalog["soul_index"].get(req)
        if rid is not None:
            required_ids.append(int(rid))
    has_tip = bool(soul["required_tip_id"])
    grant = len(soul["grant_key_items"])
    return {
        "id": native_id,
        "category": 1 if soul["category"] == "Unique" else 0,
        "weight": int(soul["draw_weight"]),
        "group_key": fnv1a64(soul["draw_series_id"]) if soul["draw_series_id"] else 0,
        "mode": mode,
        "enabled": True,
        "min_level": int(soul["min_game_level"]),
        "min_phase": int(soul["required_level_win_count"]),
        "final_gate": grant != 0,
        "required_tip_id": 1 if has_tip else 0,
        "required_flag": has_tip,
        "grant_key_items_num": grant,
        "challenge_gate": False,
        "required_unlocked_special_drink_count": int(soul["required_unlocked_special_drink_count"]),
        "stage_list": stage_list,
        "appear_on": appear_on,
        "appearon_flag": appearon_flag,
        "acquired_count": int(acq_counts.get(soul["soul_id"], 0)),
        "required_soul_ids": required_ids,
    }


def _expected_placement_case(catalog: dict, case: dict) -> dict:
    raw_level = int(case.get("game_level", 1))
    level = clamp_int(raw_level, 0, MAX_COUNTER)
    if level <= 0:
        level = 1
    elif level > catalog["max_level"]:
        level = catalog["max_level"]
    elif level not in [l["level_index"] for l in catalog["levels"]]:
        while level > 1 and level not in [l["level_index"] for l in catalog["levels"]]:
            level -= 1
    phase = clamp_int(int(case.get("level_win_count", 0)), 0, MAX_COUNTER)

    unlocked_ids = set(catalog["initial_drinks"])
    for token in case.get("unlocked_drink_ids") or []:
        tok = str(token)
        if not valid_id_token(tok):
            continue
        parsed = parse_uint_token(tok)
        if parsed is not None:
            unlocked_ids.add(parsed)
    unlocked_drinks = []
    for d in catalog["drinks"]:
        if int(d["drink_id"]) in unlocked_ids:
            unlocked_drinks.append({
                "present": True,
                "drink_id": int(d["drink_id"]),
                "enabled": bool(d["enabled"]),
                "is_special": bool(d["is_special"]),
                "draw_only_by_transform": bool(d["draw_only_by_transform"]),
            })

    raw_counts = {}
    for sid, val in (case.get("acquired_soul_counts") or {}).items():
        sid = str(sid)
        if not valid_id_token(sid):
            continue
        raw_counts[sid] = clamp_int(int(val), -MAX_COUNTER, MAX_COUNTER)
    ctx_counts = {}
    for soul in catalog["souls"]:
        sid = soul["soul_id"]
        if sid in raw_counts and raw_counts[sid] != 0:
            ctx_counts[sid] = raw_counts[sid]

    in_progress = bool(case.get("in_progress", False))
    win = bool(case.get("win", False))
    if in_progress:
        last_result = "Win" if win else "Lose"
    else:
        last_result = "Win" if win else "None"
    param3 = 0 if last_result == "Lose" else 1
    seed = int(case.get("seed", 0)) & 0xFFFFFFFF

    spots = [
        _spot_from_catalog_soul(catalog, i, soul, ctx_counts)
        for i, soul in enumerate(catalog["souls"])
    ]
    # Native draw input acquired map is keyed by native soul id.
    native_acq = {}
    for sid, cnt in ctx_counts.items():
        nid = catalog["soul_index"].get(sid)
        if nid is not None:
            native_acq[int(nid)] = int(cnt)
    level_draw = catalog["level_draw"].get(level) or {
        "soul_drop_count": 3,
        "unique_soul_draw_rate": 80,
        "soul_spot_candidates": [8, 7, 3, 9],
    }
    draw_in = {
        "seed_state": seed,
        "param3_byte": param3,
        "level": level,
        "phase": phase,
        "final_level_flag": False,
        "flag_satisfied": False,
        "progress_present": True,
        "is_challenge_mode": False,
        "level_data": {
            "limit": int(level_draw["soul_drop_count"]),
            "weight_cap": int(level_draw["unique_soul_draw_rate"]),
            "bytes": [int(x) for x in level_draw["soul_spot_candidates"]],
        },
        "unlocked_drinks": unlocked_drinks,
        "acquired_soul_counts": native_acq,
        "spots": spots,
    }

    elig_base = {
        "level": level,
        "phase": phase,
        "final_level_flag": False,
        "flag_satisfied": False,
        "progress_present": True,
        "is_challenge_mode": False,
        "unlocked_drinks": unlocked_drinks,
        "required_soul_counts": native_acq,
    }
    assignments = []
    # 1. Guaranteed fixed-spot souls (no explicit AppearOn) eligible now.
    for idx, soul in enumerate(catalog["souls"]):
        if not soul["guaranteed"] or not soul["fixed_spots"]:
            continue
        if soul["appear_on"]:
            continue
        if not _elig_from_spot(spots[idx], elig_base):
            continue
        fixed_spot = soul["fixed_spots"][0]
        if fixed_spot in catalog["rabbit_spots"]:
            continue
        assignments.append({"spot": fixed_spot, "soul": soul["soul_id"]})
    # 2. Native draw records mapped through enum byte table / native soul id.
    draw_out = native_draw_search_assignments(draw_in)
    for rec in draw_out["records"]:
        spot_short = catalog["enum_spot"].get(int(rec["byte"]))
        nid = int(rec["id"])
        if spot_short is None or nid < 1 or nid > len(catalog["souls"]):
            continue
        assignments.append({"spot": spot_short, "soul": catalog["souls"][nid - 1]["soul_id"]})
    return {
        "id": str(case.get("id", "")),
        "regenerated": True,
        "assignments": assignments,
    }


def expected_placement(catalog: dict, cases: list[dict]) -> list[dict]:
    return [_expected_placement_case(catalog, c) for c in cases]


def expected_u02_draw(cases: list[dict]) -> list[dict]:
    out = []
    for c in cases:
        r = native_draw_search_assignments(c)
        out.append({"id": str(c.get("id", "")), "final_state": r["final_state"], "records": r["records"]})
    return out
