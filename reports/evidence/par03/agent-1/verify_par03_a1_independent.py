#!/usr/bin/env python3
"""Par03 P03-A agent-1 independent original-vs-port vector evidence.

Independent of p07_validate.py / p07_scoring_model.py *logic*:
  * parses the original shipping PE directly (own RVA->file mapping),
    re-checks SHA-256/size/image base, 88 function fingerprints and 14
    rodata/constant blocks against C:\\dgps4-cache\\original;
  * hashes the 5 original cooked-data extracts;
  * independently recomputes expected outputs for table/anchor-grounded
    vector groups from the original extracts (DT_PlayerLevelStatus rows,
    DA_MainGameRule CDO defaults, DA_GameLevel advance conditions + key
    items) and compares them to analysis/gameplay/scoring_vectors.json.

Only the anchor definitions (FUNCTION_FINGERPRINTS / EXE_DATA_CHECKS /
DATA_SOURCE_SHA256 / exe hash+size) are imported from p07_scoring_model as
the claims under test. No scoring formula function is imported.
"""
from __future__ import annotations

import hashlib
import json
import math
import struct
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
EVID = Path(__file__).resolve().parent
EXE = Path(r"C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe")
sys.path.insert(0, str(ROOT / "tools" / "gameplay"))
import p07_scoring_model as anchors  # anchor definitions only

INT_MAX = 2147483647
INT_MIN = -2147483648


def s32(v: int) -> int:
    v &= 0xFFFFFFFF
    return v - 0x100000000 if v & 0x80000000 else v


def s64(v: int) -> int:
    v &= 0xFFFFFFFFFFFFFFFF
    return v - 0x10000000000000000 if v & 0x8000000000000000 else v


def f32(v) -> float:
    if isinstance(v, str):
        v = float(v)
    return struct.unpack("<f", struct.pack("<f", float(v)))[0]


def finite_nonneg_or_one(v) -> float:
    a = f32(v)
    if math.isnan(a) or math.isinf(a) or a < 0.0:
        return 1.0
    return a


def floor_clamp_i32(x: float, lo: int = 0, hi: int = INT_MAX) -> int:
    if math.isnan(x):
        return lo
    if x <= lo:
        return lo
    if x >= hi:
        return hi
    return int(math.floor(x))


# ---------------------------------------------------------------------------
# 1. Original shipping exe direct PE checks
# ---------------------------------------------------------------------------
def pe_rva_to_offset(data: bytes, rva: int):
    if len(data) < 0x40 or data[:2] != b"MZ":
        return None
    pe = struct.unpack_from("<I", data, 0x3C)[0]
    if data[pe:pe + 4] != b"PE\0\0":
        return None
    machine, nsec, _, _, _, opt_size, _ = struct.unpack_from("<HHIIIHH", data, pe + 4)
    opt = pe + 24
    magic = struct.unpack_from("<H", data, opt)[0]
    if magic != 0x20B:
        return None
    sec = opt + opt_size
    for i in range(nsec):
        off = sec + i * 40
        vsize, vaddr, rawsize, rawptr = struct.unpack_from("<IIII", data, off + 8)
        if vaddr <= rva < vaddr + max(vsize, rawsize):
            delta = rva - vaddr
            if delta < rawsize:
                return rawptr + delta
    return None


def check_exe():
    raw = EXE.read_bytes()
    sha = hashlib.sha256(raw).hexdigest()
    res = {
        "path": str(EXE),
        "sha256": sha,
        "size": len(raw),
        "expected_sha256": anchors.SHIPPING_EXE_SHA256,
        "expected_size": anchors.SHIPPING_EXE_SIZE,
        "sha_size_ok": sha == anchors.SHIPPING_EXE_SHA256 and len(raw) == anchors.SHIPPING_EXE_SIZE,
    }
    pe = struct.unpack_from("<I", raw, 0x3C)[0]
    opt = pe + 24
    image_base = struct.unpack_from("<Q", raw, opt + 0x18)[0]
    res["image_base"] = hex(image_base)
    res["image_base_ok"] = image_base == 0x140000000
    fp_bad = []
    for name, ent in sorted(anchors.FUNCTION_FINGERPRINTS.items()):
        va = int(ent["va"])
        fo = pe_rva_to_offset(raw, va - image_base)
        actual = raw[fo:fo + 16].hex() if fo is not None else None
        if actual != ent["entry16"]:
            fp_bad.append({"name": name, "va": hex(va), "expected": ent["entry16"], "actual": actual})
    res["fingerprints_total"] = len(anchors.FUNCTION_FINGERPRINTS)
    res["fingerprints_ok"] = len(anchors.FUNCTION_FINGERPRINTS) - len(fp_bad)
    res["fingerprint_mismatches"] = fp_bad
    dc_bad = []
    for name, ent in sorted(anchors.EXE_DATA_CHECKS.items()):
        va = int(ent["va"])
        ln = int(ent["len"])
        fo = pe_rva_to_offset(raw, va - image_base)
        actual = raw[fo:fo + ln].hex() if fo is not None else None
        if actual != ent["hex"].lower():
            dc_bad.append({"name": name, "va": hex(va), "len": ln, "expected": ent["hex"], "actual": actual})
    res["data_checks_total"] = len(anchors.EXE_DATA_CHECKS)
    res["data_checks_ok"] = len(anchors.EXE_DATA_CHECKS) - len(dc_bad)
    res["data_check_mismatches"] = dc_bad
    return res


def check_data_hashes():
    bad = []
    for rel, expected in sorted(anchors.DATA_SOURCE_SHA256.items()):
        p = ROOT / rel
        actual = hashlib.sha256(p.read_bytes()).hexdigest() if p.exists() else None
        if actual != expected:
            bad.append({"path": rel, "expected": expected, "actual": actual})
    return {"total": len(anchors.DATA_SOURCE_SHA256), "ok": len(anchors.DATA_SOURCE_SHA256) - len(bad), "mismatches": bad}


# ---------------------------------------------------------------------------
# 2. Load original cooked-data extracts
# ---------------------------------------------------------------------------
def load_json(rel):
    return json.loads((ROOT / rel).read_text(encoding="utf-8"))


ROWS = [None] + [load_json("analysis/gameplay/extracted/data/tables/DT_PlayerLevelStatus.json")["rows"][str(i)] for i in range(1, 21)]
RULE_JSON = load_json("analysis/gameplay/extracted/data/main_game_rule.json")["assets"][0]["properties"]
LEVELS = [load_json("analysis/gameplay/extracted/data/game_levels.json")["assets"][i] for i in range(5)]
KEY_ITEMS = load_json("analysis/gameplay/extracted/data/key_items.json")["assets"]
ASSET_TO_KEY = {a["asset"]: a["properties"]["KeyItemID"] for a in KEY_ITEMS}
VECTORS = load_json("analysis/gameplay/scoring_vectors.json")["vectors"]

# DA_MainGameRule ctor CDO defaults recovered from original exe (p07 H3/U11).
CDO = {
    "initial_coins": 300, "max_coins": 999, "overkill_margin": 10,
    "overkill_per_alcohol": 5, "initial_alcohol_max": RULE_JSON["InitialAlcoholMax"],
    "max_alcohol_max": 99, "max_player_level_override": 0, "xp_multiplier": 1.0,
}


def rule_from_input(rule_in):
    r = dict(CDO)
    if not rule_in:
        return r
    off = {0x180: "max_player_level_override", 0xec: "overkill_margin", 0xf0: "overkill_per_alcohol",
           0xf8: "max_alcohol_max", 0xe4: "max_coins", 0xe0: "initial_coins"}
    for k, v in rule_in.items():
        if k.startswith("0x") and int(k, 16) in off:
            r[off[int(k, 16)]] = int(v)
    mods = rule_in.get("modifiers")
    if isinstance(mods, dict) and "XPMultiplier" in mods:
        r["xp_multiplier"] = mods["XPMultiplier"]
    return r


def rows_from_input(inp):
    r = inp.get("rows")
    if r == "null":
        return None
    if isinstance(r, list):
        return [None] + r
    return ROWS


def max_level(rows, rule):
    count = 20 if rows is None else len(rows) - 1
    count = max(count, 1)
    ov = rule["max_player_level_override"] if rule else 0
    return min(ov, count) if ov >= 1 else count


def level_row(rows, level):
    if rows is None or level < 1 or level > len(rows) - 1:
        return None
    return rows[level]


def cum_xp_table(rows, difficulty, rule):
    if rows is None:
        return []
    hard = difficulty == 1
    out, acc = [], 0
    for i in range(1, max_level(rows, rule) + 1):
        row = level_row(rows, i)
        if row is None:
            break
        inc = row["XPToThisLevelHard"] if hard and row["XPToThisLevelHard"] >= 0 else row["XPToThisLevel"]
        acc += inc
        out.append(acc)
    return out


def effective_xp(total_xp, difficulty, rule):
    m = rule["xp_multiplier"] if (difficulty == 1 and rule is not None) else 1.0
    m = finite_nonneg_or_one(m)
    raw = total_xp if total_xp >= 0 else 0
    return floor_clamp_i32(float(raw) * float(m))


def calc_level(xp, difficulty, rows, rule):
    if rows is None:
        return 1
    ml = max_level(rows, rule)
    hard = difficulty == 1
    acc = 0
    for i in range(1, ml + 1):
        row = level_row(rows, i)
        if row is None:
            break
        inc = row["XPToThisLevelHard"] if hard and row["XPToThisLevelHard"] >= 0 else row["XPToThisLevel"]
        acc += inc
        if xp < acc:
            return max(1, i - 1)
    return ml


def do_preview(inp):
    rows = rows_from_input(inp)
    rule = rule_from_input(inp.get("rule"))
    diff_in = int(inp.get("difficulty", 0))
    diff = diff_in if diff_in in (0, 1) else 0
    st = inp["state"]
    ml = max_level(rows, rule)
    eff = effective_xp(int(st["total_xp"]), diff, rule)
    coin = int(st["coin"])
    raw_level = calc_level(eff, diff, rows, rule) if rows is not None else int(st["level"])
    level = max(1, min(raw_level, ml))
    out = [level, ml, eff, coin, 0, 0, 0, 0, 0, 0, 0, 0]
    row = level_row(rows, level)
    if row is None:
        return out
    cap = rule["max_alcohol_max"] if rule is not None else INT_MAX
    out[4] = max(0, min(cap, row["AlcoholMax"]))
    out[5] = row["LP"]
    out[6] = row["TrickCount"]
    out[7] = max(0, row["HandLimit"])
    row1 = level_row(rows, 1)
    if row1 is None:
        return out
    base_alc = max(0, min(cap, row1["AlcoholMax"]))
    out[8] = max(0, out[4] - base_alc)
    out[9] = max(0, out[5] - row1["LP"])
    out[10] = max(0, out[6] - row1["TrickCount"])
    out[11] = max(0, out[7] - max(0, row1["HandLimit"]))
    return out


def apply_mult(reward, mult_a, mult_b):
    if reward <= 0:
        return reward
    a = finite_nonneg_or_one(mult_a)
    b = finite_nonneg_or_one(mult_b)
    z = (float(reward) * float(a)) * float(b)
    return floor_clamp_i32(z)


def do_victory(inp):
    rule = rule_from_input(inp.get("rule"))
    fam = inp.get("fam")
    player = inp.get("player")
    status = inp.get("player_status")
    fam_alc = s32(int(fam["alcohol"])) if fam is not None else 0
    pl_alc = s32(int(player["alcohol"])) if player is not None else 0
    lm = inp.get("level_multiplier")
    if lm is None:
        mult = 2
    else:
        mult = s32(int(lm))
        if mult < 0:
            mult = 0
    alc_sum = s32(pl_alc + fam_alc)
    base = s64(mult * alc_sum)
    overkill = False
    if fam is not None and status is not None:
        excess = int(fam["alcohol"]) - int(fam["alcohol_max"])
        if excess < 0:
            excess = 0
        margin = max(1, int(rule["overkill_margin"]) if rule is not None else 10)
        overkill = excess >= margin and int(status.get("byte_0x120", 0)) == 0
    if overkill:
        per = s32(int(rule["overkill_per_alcohol"])) if rule is not None else 5
        if per < 0:
            per = 0
        base = s64(base + per * excess)
    floored = floor_clamp_i32(float(base))
    final = apply_mult(floored, inp.get("mult_a", 1.0), inp.get("mult_b", 1.0))
    return {"multiplier": mult, "alcohol_sum": alc_sum, "base": base, "overkill": overkill,
            "pre_multiplier_reward": floored, "reward": final}


def do_advance_real(inp):
    lvl = int(inp["current_level"])
    if not (1 <= lvl <= len(LEVELS)):
        return None
    cond = LEVELS[lvl - 1]["properties"].get("AdvanceCondition", {})
    if not cond.get("bEnabled", False):
        return False
    # Recovered branch (EvaluateAdvanceCondition 0x144e2e820): approval-required
    # levels test script_approval instead of win count; other levels test wins.
    if cond.get("bRequireScriptApproval", False):
        if not inp.get("script_approval", False):
            return False
    else:
        req_wins = int(cond.get("RequiredLevelWinCount", 0))
        wins = int(inp.get("win_count", 0)) + int(inp.get("extra_wins", 0))
        if wins < req_wins:
            return False
    required = [ASSET_TO_KEY[a["asset"]] for a in cond.get("RequiredKeyItems", [])]
    owned = set(inp.get("owned", []))
    return all(k in owned for k in required)


DESC = [
    {"field": "AlcoholMax", "row_offset": 16, "display_key": "SYS_05BTN_MNU_020", "display_key_va": 5495835216},
    {"field": "TrickCount", "row_offset": 20, "display_key": "SYS_05BTN_MNU_022", "display_key_va": 5495835280},
    {"field": "HandLimit", "row_offset": 24, "display_key": "SYS_05BTN_MNU_023", "display_key_va": 5495835336},
    {"field": "LP", "row_offset": 28, "display_key": "SYS_05BTN_MNU_021", "display_key_va": 5495835400},
]


def slim_params(entries):
    out = []
    for e in entries:
        out.append({k: e[k] for k in ("field", "display_key", "display_key_va", "row_offset", "old_value", "new_value")})
    return out


def do_level_params(inp, diff=False):
    if diff:
        nr = inp["new_row"]
        orow = inp["old_row"]
        new_r = level_row(ROWS, nr) if isinstance(nr, int) else nr
        old_r = level_row(ROWS, orow) if isinstance(orow, int) else orow
        out = []
        for d in DESC:
            f = d["field"]
            nv, ov = new_r.get(f, 0), old_r.get(f, 0)
            if nv != ov:
                out.append({**d, "old_value": ov, "new_value": nv})
        return out
    row = level_row(ROWS, int(inp["row_index"]))
    return [{**d, "old_value": row[d["field"]], "new_value": row[d["field"]]} for d in DESC]


def main():
    exe = check_exe()
    data = check_data_hashes()
    checks = {"get_level_row": 0, "cumulative_xp_table": 0, "calc_level_for_xp": 0, "get_difficulty_preview": 0,
              "calc_victory_coin_reward": 0, "apply_coin_gained_multiplier": 0, "evaluate_advance_condition": 0,
              "make_level_params_from_row": 0, "make_level_up_param_diff": 0}
    mismatches = []

    def cmp(cid, runner, expected, actual, key=None):
        checks[runner] += 1
        exp = expected if key is None else key(expected)
        act = actual if key is None else key(actual)
        if exp != act:
            mismatches.append({"id": cid, "runner": runner, "expected": exp, "actual": act})

    slim = lambda lst: slim_params(lst)

    for x in VECTORS:
        r, inp, exp = x["runner"], x["inputs"], x["expected"]
        if r == "get_level_row":
            rows = rows_from_input(inp)
            cmp(x["id"], r, exp, level_row(rows, int(inp["level"])))
        elif r == "cumulative_xp_table":
            rows = rows_from_input(inp)
            rule = rule_from_input(inp.get("rule"))
            d = int(inp.get("difficulty", 0))
            d = d if d in (0, 1) else 0
            cmp(x["id"], r, exp, cum_xp_table(rows, d, rule))
        elif r == "calc_level_for_xp":
            rows = rows_from_input(inp)
            rule = rule_from_input(inp.get("rule"))
            d = int(inp.get("difficulty", 0))
            d = d if d in (0, 1) else 0
            cmp(x["id"], r, exp, calc_level(int(inp["xp"]), d, rows, rule))
        elif r == "get_difficulty_preview":
            cmp(x["id"], r, exp, do_preview(inp))
        elif r == "calc_victory_coin_reward":
            cmp(x["id"], r, exp, do_victory(inp))
        elif r == "apply_coin_gained_multiplier":
            cmp(x["id"], r, exp, apply_mult(int(inp["reward"]), inp.get("mult_a", 1.0), inp.get("mult_b", 1.0)))
        elif r == "evaluate_advance_condition" and "levels_spec" not in inp:
            actual = do_advance_real(inp)
            if actual is not None:
                cmp(x["id"], r, exp, actual)
        elif r == "make_level_params_from_row":
            cmp(x["id"], r, exp, do_level_params(inp, diff=False), key=slim)
        elif r == "make_level_up_param_diff":
            cmp(x["id"], r, exp, do_level_params(inp, diff=True), key=slim)

    total = sum(checks.values())
    report = {
        "exe": exe,
        "data_extracts": data,
        "independent_table_vector_checks": {"by_runner": checks, "total": total,
                                           "matched": total - len(mismatches), "mismatches": mismatches},
        "verdict": "PASS" if (exe["sha_size_ok"] and exe["image_base_ok"] and not exe["fingerprint_mismatches"]
                              and not exe["data_check_mismatches"] and not data["mismatches"] and not mismatches) else "FAIL",
    }
    out = EVID / "independent_verify_report.json"
    out.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"[exe] sha256={exe['sha256']} size={exe['size']} sha_size_ok={exe['sha_size_ok']} image_base={exe['image_base']} ok={exe['image_base_ok']}")
    print(f"[exe] fingerprints {exe['fingerprints_ok']}/{exe['fingerprints_total']} data_checks {exe['data_checks_ok']}/{exe['data_checks_total']}")
    print(f"[data] extracts {data['ok']}/{data['total']} hashes match")
    for k, v in checks.items():
        print(f"[vectors] {k}: {v} checked")
    print(f"[vectors] independent table/anchor recompute: {total - len(mismatches)}/{total} matched, {len(mismatches)} mismatches")
    for m in mismatches[:20]:
        print("  MISMATCH", m["id"], "expected=", m["expected"], "actual=", m["actual"])
    print(f"[report] {out}")
    print(f"VERDICT {report['verdict']}")
    return 0 if report["verdict"] == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
