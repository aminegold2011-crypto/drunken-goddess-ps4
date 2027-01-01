#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""p15 agent-25 - exact U19 residual helpers (shipping exe transcription).

Every function is a direct transcription of a decoded routine/block of
PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe (image base 0x140000000, sha256
9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082).

This file only contains NEW helper-prefixed code for the p15 helper slice; the
owner's tools/gameplay/bar_rule_model.py is not modified.

Decoded routines (see analysis/gameplay/p15_agent25_u19_evidence.json and
docs/gameplay/p15_agent25_u19.md for disassembly bytes and confidence):

  fill_rank_required_alcohol  0x144dcfc10  FillRankRequiredAlcohol(skill,out4,max)
  rank_need                   0x144df1890  Need(base=MS+0x488,w=MS+0x47c,T,offset)
  rank_offset                 0x144dce9d0 + gate 0x144dd0190 + fam gate 0x144dce5b0
  opened_glass_packed         0x144deed80  (r14d<<32)|r15d packed BCS_Glass scan
  reason8_fires               CanUseTrick 0x144ded6d9..0x144ded6ff block
  get_trick_use_coin_cost     0x144df1b70
  can_use_trick               0x144ded680  full gate, using the helpers above
  set_trick_use_restriction   0x144df76a0  (UFunction thunk 0x144d29b90)
  clear_trick_use_restriction 0x144dee0f0  (UFunction thunk 0x144d1d610)
  lock_on_trick_use           0x144df2bb0  (lock block 0x144df2c41..0x144df2c70)
  add_trick_use               0x144deab60  (clears MS+0x48c lock)

Float32 notes: SSE single-precision ops round after every op (f32()).
cvtss2si is round-to-nearest-even (Python round() ties to even as well);
out-of-range / NaN produces the x86 "integer indefinite" 0x80000000.
The exe's recurring bias idiom is: cvtss2si(-0.5f - x) >> 1 with an
arithmetic (sign-preserving) right shift.
"""
from __future__ import annotations

import math
import struct

EXE_SHA256 = "9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082"
EXE_SIZE = 151393064

INT32_MAX = 0x7FFFFFFF
INT32_MIN = -0x80000000

# Float32 constants read by the decoded routines (checked against the exe by
# tools/gameplay/p15_agent25_u19_probe.py --exe).
F32_ONE = struct.unpack("<f", struct.pack("<I", 0x3F800000))[0]       # 1.0f   [0x146926338]
F32_NEG_HALF = struct.unpack("<f", struct.pack("<I", 0xBF000000))[0]  # -0.5f  [0x146926430]
F32_0_02 = struct.unpack("<f", struct.pack("<I", 0x3CA3D70A))[0]     # 0.02f  [0x146a81350]


def f32(x) -> float:
    return struct.unpack("<f", struct.pack("<f", float(x)))[0]


def _s32(x) -> int:
    x &= 0xFFFFFFFF
    return x - 0x100000000 if x >= 0x80000000 else x


def _cvtss2si_i32(x) -> int:
    xf = f32(x)
    if math.isnan(xf) or xf >= 2147483648.0 or xf < -2147483648.0:
        return INT32_MIN
    return int(round(xf))  # ties to even, same as cvtss2si


# ---------------------------------------------------------------------------
# Rank threshold pipeline
# ---------------------------------------------------------------------------
def fill_rank_required_alcohol(rank_list, required_alcohol, is_percent,
                               offset_mode, alcohol_max):
    """0x144dcfc10 FillRankRequiredAlcohol(skill, rdx=out4, r8d=alcohol_max).

    Skill fields: +0x98 rank_count == len(rank_list), +0x90 int32[] ranks,
    +0x84 required_alcohol, +0x88 is_percent (byte), +0xa0 offset_mode (byte,
    compared == 1, i.e. OffsetFromAlcoholMax).

    rank_count == 0:
      not percent -> [required]*4 (no negative clamp)
      percent, alcohol_max<=0 -> [0]*4
      percent, alcohol_max>0  -> x = f32(f32(0.02f * float(max)) * float(required))
                                 v = -((cvtss2si(f32(-0.5f - x)) >> 1)); [v]*4
    rank_count > 0 (is_percent is NOT read):
      slot0 idx = min(n-1, 0) == 0; slots 1..3 idx = min(n-1, slot)
      v = ranks[idx]
      if offset_mode == 1: max<=0 -> 0 else v = _s32(v + max); v<0 -> 0
      if v < 0: v = 0
      running max: out[k] = max(out[k-1], v[k])
    """
    n = len(rank_list)
    if n == 0:
        v = _s32(required_alcohol)
        if is_percent:
            if int(alcohol_max) <= 0:
                v = 0
            else:
                x = f32(f32(F32_0_02 * f32(alcohol_max)) * f32(v))
                t = _cvtss2si_i32(f32(F32_NEG_HALF - x))
                t >>= 1  # arithmetic shift (sar)
                v = _s32(-t)
        return [v, v, v, v]

    out = []
    prev = None
    for k in range(4):
        idx = min(n - 1, k)
        v = _s32(rank_list[idx])
        if offset_mode:
            if int(alcohol_max) <= 0:
                v = 0
            else:
                v = _s32(v + _s32(alcohol_max))
                if v < 0:
                    v = 0
        if v < 0:
            v = 0
        if prev is not None and v < prev:
            v = prev
        out.append(v)
        prev = v
    return out


def rank_need(t, weight, base, offset):
    """0x144df1890 rank need threshold.

    ecx=T (int32 rank requirement), xmm1=weight (MS+0x47c), r8d=base (MS+0x488),
    r9d=offset (from rank_offset). Returns:
      e = cvtss2si(f32(-0.5f - f32(f32(f32(weight)+f32(weight)) * float(T)))) >> 1
      r = base - e
      offset == 0 -> r
      else _s32(r + offset), clamped to 0 when negative.
    """
    twice_w = f32(f32(weight) + f32(weight))
    x = f32(twice_w * f32(t))
    e = _cvtss2si_i32(f32(F32_NEG_HALF - x))
    e >>= 1
    r = _s32(_s32(base) - e)
    if offset == 0:
        return r
    v = _s32(r + _s32(offset))
    return 0 if v < 0 else v


def rank_offset(rank_count, is_percent, offset_mode, is_fam_skill_item_asset,
                has_soul_entry, soul_entry_2bc):
    """0x144dce9d0(MS, skill) using gates 0x144dd0190 and 0x144dce5b0.

    MS or skill null -> 0.
    0x144dd0190(skill): (rank_count==0) ? is_percent : (offset_mode==1)
      -> if true: 0.
    0x144dce5b0(skill): class is child of BCS_FamSkillItemDataAsset -> 0.
    Otherwise world=[MS vtable+0x170] -> [world+0x228] map at +0x100 keyed by
    BCS_SoulSubsystem::StaticClass; missing entry -> 0; else the stored int32
    [entry+0x2bc].  (The writer/meaning of entry+0x2bc is not decoded; see
    docs/gameplay/p15_agent25_u19.md unresolved list.)
    """
    if int(rank_count) == 0:
        gate = bool(is_percent)
    else:
        gate = (int(offset_mode) == 1)
    if gate:
        return 0
    if is_fam_skill_item_asset:
        return 0
    if not has_soul_entry:
        return 0
    return _s32(soul_entry_2bc)


# ---------------------------------------------------------------------------
# Reason 8: opened-glass predicate
# ---------------------------------------------------------------------------
def opened_glass_packed(opened_flags):
    """0x144deed80(world) packed return value for the matched BCS_Glass set.

    The exe walks a class-filtered UObject iterator (class filter seeded from
    BCS_Glass::StaticClass 0x144d08730), accepts non-null actors with a valid
    level whose UObject flags do not have 0x10200000 set and that pass the
    level filter; for each accepted actor it increments r15d (total) and, when
    byte[actor+0x2ed] == 0 (bIsOpenedToPlayer false), increments r14d.  The
    return value is the qword at [rbp+0x6f] = r15d | (r14d << 32).

    `opened_flags` is the list of bool(actor+0x2ed) for the actors that pass
    the exe's filters, i.e. [True, False, ...] for [opened, unopened, ...].
    Returns packed (unopened_count << 32) | total_count.
    """
    flags = [bool(x) for x in opened_flags]
    total = len(flags)
    unopened = sum(1 for x in flags if not x)
    return (unopened << 32) | total


def reason8_fires(a2, opened_flags):
    """CanUseTrick 0x144ded6d9..0x144ded6ff.

    skill+0xa2 != 0 -> world=GetWorld(MS) (0x142f07690) -> packed =
    0x144deed80(world); reason 8 iff (int32)low32(packed) > 0 and
    high32(packed) == 0.  With the packed counts that is: at least one matched
    BCS_Glass actor exists and every matched actor has bIsOpenedToPlayer set.
    """
    if not a2:
        return False
    packed = opened_glass_packed(opened_flags)
    low = _s32(packed & 0xFFFFFFFF)
    high = _s32((packed >> 32) & 0xFFFFFFFF)
    return low > 0 and high == 0


# ---------------------------------------------------------------------------
# Coin cost (same math as bar_rule_model.coin_cost / scale_round; reproduced
# here so the helper model is self-contained)
# ---------------------------------------------------------------------------
def scale_round(value, a, b) -> int:
    """0x144decd20 RoundScaledCost."""
    def valid(x):
        try:
            xf = float(x)
        except (TypeError, ValueError):
            return F32_ONE
        if not math.isfinite(xf) or xf < 0:
            return F32_ONE
        return f32(xf)

    a = valid(a)
    b = valid(b)
    r = int(round((float(a) * float(value)) * float(b)))
    return max(0, min(r, INT32_MAX))


def get_trick_use_coin_cost(count, mult, row_float) -> int:
    """0x144df1b70: count=MS+0x484<=0 -> 0, else RoundScaledCost(count, MS+0x39c, row[+0x3c])."""
    if int(count) <= 0:
        return 0
    return scale_round(int(count), mult, row_float)


# ---------------------------------------------------------------------------
# Restriction struct + lifecycle
# ---------------------------------------------------------------------------
RESTRICTION_DEFAULTS = {
    "bRequirePlayerAlcoholAtLeastBartender": False,  # +0x0  byte
    "RequiredAlcoholMultiplier": 1.0,                # +0x4  float32
    "bLockToFirstUsedSkillItemID": False,            # +0x8  byte
    "TrickUseCoinCost": 0,                           # +0xc  int32
    "RequiredAlcoholAddition": 0,                    # +0x10 int32
}


def default_restriction():
    d = dict(RESTRICTION_DEFAULTS)
    d["RequiredAlcoholMultiplier"] = f32(1.0)
    return d


def normalize_restriction(restriction):
    """Build the 20-byte BCS_TrickUseRestriction value.

    Field offsets were recovered from the exe property records (setter thunks
    0x144479ea0 for byte+0, 0x144478e90 for byte+8, flags 0x40001/0xc0001/
    0x100001 for float+4/int+0xc/int+0x10).  Missing keys take defaults.
    """
    d = default_restriction()
    if restriction:
        for k in RESTRICTION_DEFAULTS:
            if k in restriction and restriction[k] is not None:
                d[k] = restriction[k]
    d["bRequirePlayerAlcoholAtLeastBartender"] = bool(d["bRequirePlayerAlcoholAtLeastBartender"])
    d["bLockToFirstUsedSkillItemID"] = bool(d["bLockToFirstUsedSkillItemID"])
    d["RequiredAlcoholMultiplier"] = f32(d["RequiredAlcoholMultiplier"])
    d["TrickUseCoinCost"] = _s32(d["TrickUseCoinCost"])
    d["RequiredAlcoholAddition"] = _s32(d["RequiredAlcoholAddition"])
    return d


def set_trick_use_restriction(ms, restriction, owner):
    """0x144df76a0(MS, object, &restriction20) via thunk 0x144d29b90.

    Copies the 16 bytes at restriction+0 -> MS+0x478, dword +0x10 -> MS+0x488,
    stores weak object at MS+0x490, broadcasts MS+0x468.  Always succeeds.
    """
    ms["restriction"] = normalize_restriction(restriction)
    ms["restriction_owner_490"] = owner
    ms["restriction_broadcast_count"] = int(ms.get("restriction_broadcast_count", 0)) + 1
    return True


def clear_trick_use_restriction(ms, caller):
    """0x144dee0f0(MS, object) via thunk 0x144d1d610.

    If the weak object at MS+0x490 is valid and resolves to an object different
    from `caller`, returns False without changing anything.  Otherwise resets
    MS+0x478..+0x48b to defaults {0, 1.0f, 0, 0, 0}, clears MS+0x490 to null,
    broadcasts MS+0x468 and returns True.  MS+0x48c (locked skill id) is never
    touched.
    """
    owner = ms.get("restriction_owner_490")
    if owner is not None and owner != caller:
        return False
    ms["restriction"] = default_restriction()
    ms["restriction_owner_490"] = None
    ms["restriction_broadcast_count"] = int(ms.get("restriction_broadcast_count", 0)) + 1
    return True


# ---------------------------------------------------------------------------
# Full CanUseTrick gate (0x144ded680), using the decoded helpers
# ---------------------------------------------------------------------------
def can_use_trick(ms, skill):
    """Exact branch order of 0x144ded680.

    ms keys (all optional except where noted):
      glasses: list[bool]  matched BCS_Glass bIsOpenedToPlayer flags (world
                           absent/null -> [] because 0x144deed80(null)=0)
      player_status: None or {"cur_124": int, "max_12c": int}
                     (None models MS+0xb0==0 or status(+0x340)==0)
      fam_status: None or {"cur_124": int}
      soul_entry_2bc: None or int  (None = no SoulSubsystem entry)
      restriction: partial BCS_TrickUseRestriction dict (missing -> defaults)
      locked_id_48c: int (default -1)
      coin_spent_568: int (default 0)
      progress: None or {"coins_238": int, "row_float_3c": float}
      mult_39c: float (default 1.0)
    skill keys (None models null skill):
      a1 (default True), a2 (default False), sealed_130 (default False),
      skill_id_34, rank_list_90 (default []), required_alcohol_84 (0),
      is_percent_88 (False), offset_mode_a0 (False),
      is_fam_skill_item_asset (False)
    Returns [allowed: bool, reason: int] with reason codes
      0 None, 1 InvalidItem, 2 NotSelectable, 3 RequiredAlcohol,
      4 FamRestriction, 5 TrickTypeLocked, 6 CoinShortage, 7 Sealed,
      8 NoTargetGlass.
    """
    if skill is None:
        return [False, 1]
    if not skill.get("a1", True):
        return [False, 2]
    if skill.get("sealed_130", False):
        return [False, 7]
    if skill.get("a2", False):
        if reason8_fires(True, ms.get("glasses", [])):
            return [False, 8]

    r = normalize_restriction(ms.get("restriction"))
    status = ms.get("player_status")
    rank_list = list(skill.get("rank_list_90", []))
    if status is not None:
        req4 = fill_rank_required_alcohol(
            rank_list,
            skill.get("required_alcohol_84", 0),
            skill.get("is_percent_88", False),
            skill.get("offset_mode_a0", False),
            status.get("max_12c", 0),
        )
        off = rank_offset(
            len(rank_list),
            skill.get("is_percent_88", False),
            skill.get("offset_mode_a0", False),
            skill.get("is_fam_skill_item_asset", False),
            ms.get("soul_entry_2bc") is not None,
            ms.get("soul_entry_2bc") or 0,
        )
        need = rank_need(req4[0], r["RequiredAlcoholMultiplier"],
                         r["RequiredAlcoholAddition"], off)
        if int(status.get("cur_124", 0)) < need:
            return [False, 3]

    fam = ms.get("fam_status")
    if r["bRequirePlayerAlcoholAtLeastBartender"] and status is not None and fam is not None:
        if int(status.get("cur_124", 0)) < int(fam.get("cur_124", 0)):
            return [False, 4]

    if r["bLockToFirstUsedSkillItemID"]:
        rid = int(ms.get("locked_id_48c", -1))
        if rid != -1 and int(skill.get("skill_id_34", 0)) != rid:
            return [False, 5]

    if r["TrickUseCoinCost"] > 0:
        prog = ms.get("progress")
        if prog is not None:
            balance = _s32(int(prog.get("coins_238", 0)) - int(ms.get("coin_spent_568", 0)))
            row = f32(prog.get("row_float_3c", F32_ONE))
            cost = get_trick_use_coin_cost(r["TrickUseCoinCost"], ms.get("mult_39c", F32_ONE), row)
            if balance < cost:
                return [False, 6]

    return [True, 0]


def to_abstract_gate_inputs(ms, skill):
    """Translate a raw (ms, skill) state to bar_rule_model.trick_gate_reason's
    abstract dict, for cross-checking the two models against each other.
    """
    if skill is None:
        return {"skill_present": False}
    r = normalize_restriction(ms.get("restriction"))
    status = ms.get("player_status")
    fam = ms.get("fam_status")
    rank_list = list(skill.get("rank_list_90", []))
    abstract = {
        "skill_present": True,
        "a1_enabled": bool(skill.get("a1", True)),
        "sealed": bool(skill.get("sealed_130", False)),
        "other_blocked": bool(skill.get("a2", False)) and reason8_fires(True, ms.get("glasses", [])),
        "has_player_status": status is not None,
        "player_current": int(status.get("cur_124", 0)) if status is not None else 0,
        "fam_restriction": r["bRequirePlayerAlcoholAtLeastBartender"],
        "has_fam_status": fam is not None,
        "fam_current": int(fam.get("cur_124", 0)) if fam is not None else 0,
        "single_restriction": r["bLockToFirstUsedSkillItemID"],
        "restricted_id": int(ms.get("locked_id_48c", -1)),
        "skill_id": int(skill.get("skill_id_34", 0)),
        "coin_lock_count": r["TrickUseCoinCost"],
        "has_progress": ms.get("progress") is not None,
        "coin_balance": int(ms.get("progress", {}).get("coins_238", 0)) if ms.get("progress") is not None else 0,
        "coins_spent": int(ms.get("coin_spent_568", 0)),
        "coin_cost": get_trick_use_coin_cost(
            r["TrickUseCoinCost"],
            ms.get("mult_39c", F32_ONE),
            f32(ms.get("progress", {}).get("row_float_3c", F32_ONE)) if ms.get("progress") is not None else F32_ONE,
        ),
    }
    if status is not None:
        req4 = fill_rank_required_alcohol(
            rank_list,
            skill.get("required_alcohol_84", 0),
            skill.get("is_percent_88", False),
            skill.get("offset_mode_a0", False),
            status.get("max_12c", 0),
        )
        off = rank_offset(
            len(rank_list),
            skill.get("is_percent_88", False),
            skill.get("offset_mode_a0", False),
            skill.get("is_fam_skill_item_asset", False),
            ms.get("soul_entry_2bc") is not None,
            ms.get("soul_entry_2bc") or 0,
        )
        abstract["rank_required"] = rank_need(
            req4[0], r["RequiredAlcoholMultiplier"],
            r["RequiredAlcoholAddition"], off)
    else:
        abstract["rank_required"] = 0
    return abstract


# ---------------------------------------------------------------------------
# TryUse lock / AddTrickUse unlock
# ---------------------------------------------------------------------------
def lock_on_trick_use(ms, skill_id, allowed):
    """TryUseTrick 0x144df2bb0 lock block (0x144df2c46..0x144df2c70).

    Denied CanUseTrick -> returns False without touching MS+0x48c.  Allowed and
    MS+0x48c == -1 -> stores [skill+0x34] into MS+0x48c and broadcasts MS+0x468;
    returns True.  Allowed and already locked -> no change, returns False.
    """
    if not allowed:
        return False
    if int(ms.get("locked_id_48c", -1)) != -1:
        return False
    ms["locked_id_48c"] = _s32(skill_id)
    ms["restriction_broadcast_count"] = int(ms.get("restriction_broadcast_count", 0)) + 1
    return True


def add_trick_use(ms, delta):
    """0x144deab60(MS, edx=delta): MS+0x37c += delta; lock MS+0x48c = -1.

    Broadcasts MS+0x468 when the old locked id was != -1, then always
    broadcasts the new MS+0x37c value on MS+0x380.  Returns
    [new_use_count, lock_cleared].
    """
    old_locked = int(ms.get("locked_id_48c", -1))
    ms["use_count_37c"] = _s32(int(ms.get("use_count_37c", 0)) + _s32(delta))
    ms["locked_id_48c"] = -1
    lock_cleared = old_locked != -1
    if lock_cleared:
        ms["restriction_broadcast_count"] = int(ms.get("restriction_broadcast_count", 0)) + 1
    ms["use_count_broadcast_count"] = int(ms.get("use_count_broadcast_count", 0)) + 1
    return [ms["use_count_37c"], lock_cleared]


def restriction_scenario(initial, ops):
    """Deterministic driver for the restriction/lock lifecycle vectors.

    `initial` may carry restriction, restriction_owner_490, locked_id_48c and
    use_count_37c.  `ops` is a list of set/clear/lock/add_trick_use operations.
    Returns {"results": [...per-op result + broadcast counts...], "final":
    {restriction, restriction_owner_490, locked_id_48c, use_count_37c}}.
    """
    init = initial or {}
    ms = {
        "restriction": normalize_restriction(init.get("restriction")),
        "restriction_owner_490": init.get("restriction_owner_490"),
        "locked_id_48c": int(init.get("locked_id_48c", -1)),
        "use_count_37c": int(init.get("use_count_37c", 0)),
        "restriction_broadcast_count": 0,
        "use_count_broadcast_count": 0,
    }
    results = []
    for op in ops:
        kind = op["op"]
        if kind == "set":
            before = ms["restriction_broadcast_count"]
            applied = set_trick_use_restriction(ms, op.get("restriction", {}), op.get("owner"))
            results.append({"op": "set", "applied": applied,
                            "restriction_broadcast": ms["restriction_broadcast_count"] - before})
        elif kind == "clear":
            before = ms["restriction_broadcast_count"]
            applied = clear_trick_use_restriction(ms, op.get("caller"))
            results.append({"op": "clear", "applied": applied,
                            "restriction_broadcast": ms["restriction_broadcast_count"] - before})
        elif kind == "lock":
            before = ms["restriction_broadcast_count"]
            locked = lock_on_trick_use(ms, op["skill_id"], op.get("allowed", True))
            results.append({"op": "lock", "locked": locked,
                            "restriction_broadcast": ms["restriction_broadcast_count"] - before})
        elif kind == "add_trick_use":
            br = ms["restriction_broadcast_count"]
            bu = ms["use_count_broadcast_count"]
            new_count, lock_cleared = add_trick_use(ms, op["delta"])
            results.append({"op": "add_trick_use", "new_count": new_count,
                            "lock_cleared": lock_cleared,
                            "restriction_broadcast": ms["restriction_broadcast_count"] - br,
                            "use_broadcast": ms["use_count_broadcast_count"] - bu})
        else:
            raise ValueError("unknown restriction op: %r" % (kind,))
    final = {
        "restriction": normalize_restriction(ms["restriction"]),
        "restriction_owner_490": ms["restriction_owner_490"],
        "locked_id_48c": ms["locked_id_48c"],
        "use_count_37c": ms["use_count_37c"],
    }
    return {"results": results, "final": final}
