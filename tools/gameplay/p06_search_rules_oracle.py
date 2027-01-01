#!/usr/bin/env python3
"""p06 owner deterministic reference oracle for recovered search/collection rules.

Pure-Python stdlib model of the original shipping-exe semantics recovered in
docs/gameplay/search_rules_recovered.md and analysis/gameplay/search_rules_recovered.json.
It is a host-testable specification (not game runtime code): it emits deterministic
test vectors for U01-U21 and independently validates pinned cooked-data evidence
committed under analysis/.

Usage:
  python tools/gameplay/p06_search_rules_oracle.py            # validate + print summary
  python tools/gameplay/p06_search_rules_oracle.py --emit     # rewrite vectors JSON
  python tools/gameplay/p06_search_rules_oracle.py --check    # validate committed JSON
  python tools/gameplay/p06_search_rules_oracle.py --json     # print full result

Exit 0 on pass, 1 on validation/hash/vector mismatch.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import re
import struct
import sys
from pathlib import Path

SCHEMA = "dgps4.gameplay.p06_search_rules_vectors/1"
GENERATOR = "tools/gameplay/p06_search_rules_oracle.py"
REPO_ROOT = Path(__file__).resolve().parents[2]
VECTORS_REL = "analysis/gameplay/p06_search_rules_vectors.json"

EXE_SIZE = 151393064
EXE_SHA256 = "9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082"
IMAGE_BASE = 0x140000000
INT_MAX = 2147483647

EVIDENCE_PINS = {
    "analysis/gameplay/event_scripts_decoded.json": (
        3447156,
        "4033434e0ee73f341e68dfb9763e86ad9f560c735302889e9608a86a394dd52c",
    ),
    "analysis/gameplay/search_mode.json": (
        1358834,
        "c01d12ea01316188477fbea66c5810819da440b4541fcd19596ee76ff21af7a6",
    ),
    "analysis/gameplay/extracted/data/souls.json": (
        56694,
        "2def7b5edf0fa03bafd4a7f20f8527a10cc2db496df7e483d0405d596d79ab25",
    ),
    "analysis/gameplay/extracted/data/skill_items.json": (
        68653,
        "c5107e1aa0ab4209206c42e9517da2bd078b87597988dbb89df54f6c33e1f215",
    ),
    "analysis/gameplay/extracted/data/key_items.json": (
        1640,
        "21b4458288c3a0c121668b9f67ad187f0d654e011d92ae7d6fba69e8d8cbc39e",
    ),
    "analysis/gameplay/extracted/data/game_levels.json": (
        31339,
        "d832d43a6ab688ceb538ecfe373c031c0de91a09dcf0be8ca9e6f120937bb705",
    ),
    "analysis/gameplay/extracted/text/DA_LocalizeTextData_BarTalk.json": (
        257369,
        "73c19b6b63e549d44ec86c9e7e4f4c8c97c6899fe0832f0c9d8399afb6c0e721",
    ),
    "analysis/gameplay/extracted/data/main_game_rule.json": (
        4912,
        "caa7ec3e0222765ec5c56dcf00e5b4e8469c6908a6a65a7bf1e22ebc19c655c7",
    ),
    "analysis/gameplay/extracted/data/interact_points.json": (
        5355,
        "d1f0a786cf6e1544d2669a8c9f8c3f49213f31b84e29c916a1b584c92e12bf55",
    ),
    "analysis/textures/texture_inventory.json": (
        2333902,
        "d376d1bb8f38792b5fec6933f4f89c56e4b161cb8de81312df60a3087d746f1f",
    ),
    "analysis/iostore/packages.jsonl": (
        2347718,
        "1e40feb537a887c91263763f2f5f4f7043ff527c775c52416dba523513299b18",
    ),
    "analysis/extraction/manifest.part-001.jsonl": (
        4193793,
        "9803edada90463a2082f7dd680e6366155a44605335a093be009adf2ed51f2d1",
    ),
    "analysis/input/cooked_input_assets.json": (
        85085,
        "183b0a5ae17540b43fe4d90639bb1552c5554a99182eb37507048017a91abe2e",
    ),
    "analysis/rev/p16_agent52_input_modifier_probe.json": (
        86929,
        "b2c3d5e00f7c7a63210d62373a61109925e949f77225ad90f3c465d9f009e775",
    ),
}


# ---------------------------------------------------------------------------
# Generic helpers
# ---------------------------------------------------------------------------

def f32(x: float) -> float:
    return struct.unpack("<f", struct.pack("<f", float(x)))[0]


def f32_bits(x: float) -> str:
    return "%08x" % struct.unpack("<I", struct.pack("<f", f32(x)))[0]


def clamp_int(x: int, lo: int, hi: int) -> int:
    return lo if x < lo else hi if x > hi else int(x)


def trunc_div(a: int, b: int) -> int:
    """C/C++ signed idiv semantics (truncate toward zero)."""
    q = abs(int(a)) // abs(int(b))
    return -q if (a < 0) != (b < 0) else q


def sha256_file(path: Path) -> tuple[int, str]:
    data = path.read_bytes()
    return len(data), hashlib.sha256(data).hexdigest()


# ---------------------------------------------------------------------------
# U01 resume state
# ---------------------------------------------------------------------------

def can_resume_from_save(save_nonnull: bool, save_version: int, save_flag_280: int) -> bool:
    """0x144e181a0: save != null && s32[save+0x28] >= 7 && byte[save+0x280] != 0."""
    return bool(save_nonnull) and int(save_version) >= 7 and int(save_flag_280) != 0


def search_resumed(sm_1f0: int) -> bool:
    """0x144d92880: byte[sm+0x1f0] != 0."""
    return bool(sm_1f0)


# ---------------------------------------------------------------------------
# U04 coin requirement / U02 acquisition
# ---------------------------------------------------------------------------

def required_coin(base: int, mult) -> int:
    """0x144e2d9e0: clamp(floor(max(0,base) * rate), 0, INT_MAX); rate fallback 1.0."""
    if mult is None or not math.isfinite(float(mult)) or float(mult) < 0.0:
        mult = 1.0
    b = max(0, int(base))
    return clamp_int(int(math.floor(float(b) * float(mult))), 0, INT_MAX)


def default_spot_gate(gate) -> bool:
    """0x144e36370 on soul+0x1d8: true => suppress spawn-list append.

    Values used by vectors are far from the float tolerance, so exact epsilon is
    not needed (documented caveat).
    """
    if not gate:
        return False
    return (
        f32(gate.get("f32", 0.0)) == 1.0
        and int(gate.get("d4", 0)) == 0
        and int(gate.get("d8", 0)) == 0
        and int(gate.get("dc", 0)) == 0
        and int(gate.get("d10", 0)) <= 0
        and int(gate.get("d30", 0)) == 0
    )


def acquire_soul(state: dict, soul, progress: dict) -> dict:
    """0x144e293e0 AcquireSoul (mutates state/progress; returns result record)."""
    res = {"ok": False, "reason": None, "required": None, "events": []}
    if soul is None:
        res["reason"] = "not_found"
        return res
    if not soul.get("enabled", True):
        res["reason"] = "disabled"
        return res
    sid = soul["id"]
    if not soul.get("unique", False) and max(0, int(state["acquired"].get(sid, 0))) > 0:
        res["reason"] = "already_acquired"
        return res
    if progress is None:
        res["reason"] = "no_progress"
        return res
    req = required_coin(soul["base_coin"], progress.get("rate"))
    res["required"] = req
    if int(progress["coins"]) < req:
        res["reason"] = "insufficient_coin"
        return res
    if req > 0:
        old = int(progress["coins"])
        progress["coins"] = old - req
        res["events"].append(["coin_changed", old, progress["coins"]])
    state["acquired"][sid] = int(state["acquired"].get(sid, 0)) + 1
    recent = list(state.get("recent", [])) + [sid]
    state["recent"] = recent[-5:]
    if not default_spot_gate(soul.get("spawn_gate")):
        state.setdefault("spawn", []).append(sid)
    res["events"].append(["SOUL_GET", sid])
    res["ok"] = True
    res["reason"] = "acquired"
    return res


def soul_eligibility(soul: dict, ctx: dict) -> bool:
    """0x144e2f600 eligibility gates (challenge obj+0x124 branch excluded/unproven)."""
    if not soul.get("enabled", True):
        return False
    if not soul.get("unique", False) and max(0, int(ctx["acquired"].get(soul["id"], 0))) > 0:
        return False
    if int(ctx["level"]) < int(soul.get("min_level", 0)):
        return False
    allowed = soul.get("allowed_levels") or []
    if allowed and int(ctx["level"]) not in [int(v) for v in allowed]:
        return False
    if int(ctx["phase"]) < int(soul.get("min_phase", 0)):
        return False
    for rid in soul.get("required_souls", []):
        if int(ctx["acquired"].get(rid, 0)) < 1:
            return False
    if soul.get("required_flag", False) and not ctx.get("final_flag", False):
        return False
    if ctx.get("has_final_level_flag", False) and int(soul.get("final_level_flag", 0)) != 0:
        return False
    return True


# ---------------------------------------------------------------------------
# U02 draw RNG / pass1 / pass2 / weighted picks
# ---------------------------------------------------------------------------

def lcg_next(seed: int) -> tuple[int, float]:
    new = (int(seed) * 0x0BB38435 + 0x3619636B) & 0xFFFFFFFF
    frac = f32(struct.unpack("<f", struct.pack("<I", (new >> 9) | 0x3F800000))[0] - 1.0)
    return new, frac


def rng_index(seed: int, n: int) -> tuple[int, int]:
    if n <= 0:
        raise ValueError("rng_index requires n>0")
    new, frac = lcg_next(seed)
    idx = int(f32(frac * f32(float(n))))
    if idx >= n:
        idx = n - 1
    return new, idx


def mode_accepts(param3_nonzero: bool, mode: int) -> bool:
    """DrawSearchAssignments mode byte obj+0x100 gate."""
    if param3_nonzero:
        return mode in (0, 2)
    return mode in (1, 2)


def pass1_select_byte(seed: int, distinct_bytes_in_order) -> dict:
    vals: list[int] = []
    for b in distinct_bytes_in_order:
        b = int(b) & 0xFF
        if b != 0 and b not in vals:
            vals.append(b)
    if not vals:
        return {"seed": int(seed), "byte": None, "consumed": False}
    if len(vals) == 1:
        return {"seed": int(seed), "byte": vals[0], "consumed": False}
    new, idx = rng_index(seed, len(vals))
    return {"seed": new, "byte": vals[idx], "consumed": True}


def fisher_yates_forward(seed: int, items: list) -> dict:
    a = list(items)
    n = len(a)
    steps = []
    for i in range(max(0, n - 1)):
        seed, j = rng_index(seed, n - i)
        j += i
        a[i], a[j] = a[j], a[i]
        steps.append([i, j])
    return {"seed": seed, "items": a, "steps": steps}


def pick_grouped(seed: int, cands: list[dict]) -> dict:
    """Category A grouped uniform pick (0x144e2f820).

    group_key == 0 forms its own group; nonzero equal keys merge; group weight is
    max member weight; two RNG steps (group weighted roll, then uniform member roll).
    """
    groups: list[dict] = []
    by_key: dict[int, int] = {}
    for c in cands:
        key = int(c.get("group_key", 0))
        if key != 0 and key in by_key:
            groups[by_key[key]]["members"].append(c)
        else:
            if key != 0:
                by_key[key] = len(groups)
            groups.append({"group_key": key, "members": [c]})
    weights = [max(int(m["weight"]) for m in g["members"]) for g in groups]
    total = sum(weights)
    if total <= 0:
        raise ValueError("grouped pick requires positive total weight")
    s1, roll = rng_index(seed, total)
    acc = 0
    gidx = len(groups) - 1
    for i, w in enumerate(weights):
        acc += w
        if roll < acc:
            gidx = i
            break
    members = groups[gidx]["members"]
    s2, midx = rng_index(s1, len(members))
    return {
        "seed": s2,
        "picked_id": members[midx]["id"],
        "group_index": gidx,
        "member_index": midx,
        "group_roll": roll,
        "group_total": total,
        "step1": s1,
    }


def pick_weighted(seed: int, cands: list[dict]) -> dict:
    """Category B weighted pick: rng(sum(max(0,weight))) then linear walk."""
    weights = [max(0, int(c["weight"])) for c in cands]
    total = sum(weights)
    if total <= 0:
        raise ValueError("weighted pick requires positive total weight")
    new, roll = rng_index(seed, total)
    acc = 0
    for c, w in zip(cands, weights):
        acc += w
        if roll < acc:
            return {"seed": new, "picked_id": c["id"], "roll": roll, "total": total}
    raise ValueError("weighted pick walk failed")


def slot_choice(seed: int, cap: int, a_nonempty: bool, b_nonempty: bool) -> dict:
    cap = clamp_int(cap, 0, 100)
    new, roll = rng_index(seed, 100)
    if roll < cap:
        cat = "A" if a_nonempty else ("B" if b_nonempty else None)
    else:
        cat = "B" if b_nonempty else ("A" if a_nonempty else None)
    return {"seed": new, "roll": roll, "category": cat}


def draw_record_hex(spot_byte: int, spot_id: int) -> str:
    """12-byte output record: byte +0, padding +1..+3, u64 spot_id at +4."""
    return struct.pack("<B3xQ", int(spot_byte) & 0xFF, int(spot_id) & 0xFFFFFFFFFFFFFFFF).hex()


# ---------------------------------------------------------------------------
# U05 rabbit memo / script + U18 reward BP flow
# ---------------------------------------------------------------------------

def rabbit_script_run(coin: int, challenge_mode: bool, has_memo: bool, already_memoed: bool) -> dict:
    """CS_Search_Rabbit: unconditional AddCoin(50), then popup iff !ChallengeMode && HasMemo."""
    coin += 50
    events = ["add_coin_50"]
    show_memo = (not challenge_mode) and bool(has_memo)
    if show_memo:
        events.append("show_rabbit_memo")
    return {"coin": coin, "show_memo": show_memo, "events": events, "already_memoed": already_memoed}


def rabbit_has_memo(entries: list[dict], rabbit_key: int):
    """0x144e1a340: scan sm+0x200 entries stride 0x20; match rabbit at +0x14, byte+0x1c==0."""
    for e in entries:
        if int(e.get("rabbit", -1)) == int(rabbit_key) and int(e.get("flag_1c", 0)) == 0:
            return e.get("value_4", 0)
    return None


def bp_reward_interaction(effects: list, spend_search_cost: bool, delegate_fired: bool) -> dict:
    """BP_InteractObjectReward On Confierm Reward -> OnEndedDelegate_Event flow (U12/U18)."""
    n = len(effects)
    active = sum(1 for e in effects if e.get("valid", True))
    out = {
        "bound": 0,
        "granted_event": False,
        "rejected_broadcast": False,
        "broadcast_acquired": False,
        "can_interact": True,
        "reduce_search_count": False,
        "cleanup": False,
    }
    if n == 0:
        return out
    out["bound"] = n
    if active == 0 or not delegate_fired:
        return out
    out["cleanup"] = True
    if spend_search_cost:
        out["granted_event"] = True
        out["broadcast_acquired"] = True
        out["can_interact"] = False
        out["reduce_search_count"] = True
    else:
        out["rejected_broadcast"] = True
        out["can_interact"] = True
    return out


# Native reward effect vtable slots (U18) recovered from helper evidence.
NATIVE_REWARD_SLOTS = {
    ("AcquireSoul", 84): "0x144dcd070",
    ("AcquireSoul", 85): "0x144dcbe00",
    ("AddCoin", 85): "0x144dcc790",
    ("AddCoin", 87): "0x144d18f60",
    ("EventScript", 85): "0x144dcc8b0",
    ("InteractObjectReward", 112): "0x144dc8e60",
    ("InteractObjectReward", 159): "0x144dc9e30",
    ("Rabbit", 111): "0x144dcaf30",
    ("Rabbit", 112): "0x144dcaf80",
    ("Rabbit", 159): "0x144dcbab0",
}


def native_reward_slot(effect_class: str, slot: int) -> str:
    """Mapped vtable slot -> shipping-exe function address (unmapped slots are explicit)."""
    return NATIVE_REWARD_SLOTS.get((effect_class, int(slot)), "unmapped")


def reward_effect_decision(effect_count: int, spend_search_cost: bool, all_ended: bool) -> dict:
    """U18 reward effect flow: no effects => no bind/grant/reject; else grant iff spend.

    Native/BP InteractObjectReward: each RewardEffects[i].OnEndedDelegate is bound
    before Activate(); when effects end, OnEndedDelegate_Event broadcasts Granted
    with cleanup only when InteractPointData.bIsSpendSearchCost is true, otherwise
    broadcasts Rejected and leaves CanInteract true.
    """
    if int(effect_count) == 0:
        return {"bound": 0, "granted": False, "rejected": False, "cleanup": False, "pending": False}
    if not all_ended:
        return {"bound": int(effect_count), "granted": False, "rejected": False, "cleanup": False, "pending": True}
    if spend_search_cost:
        return {"bound": int(effect_count), "granted": True, "rejected": False, "cleanup": True, "pending": False}
    return {"bound": int(effect_count), "granted": False, "rejected": True, "cleanup": False, "pending": False}


# ---------------------------------------------------------------------------
# U06 propertyless room commands
# ---------------------------------------------------------------------------

def propertyless_bool_default() -> bool:
    """Serialized-default commands: ctor writes false / 0."""
    return False


def set_fam_in_room(prev: bool, new: bool) -> dict:
    """0x144e12aa0: cmp byte[rcx+0x25c], dl; je ret at 0x144e12aaa.

    Unchanged values return before any write, +0x41a mark, or +0xb0 broadcast.
    On change the byte is written regardless of +0x41a; only when
    byte[rcx+0x41a] == 0 does it set +0x41a = 1 and broadcast
    0x142302eb0(rcx+0xb0, &{1}). Single-call model from a clean (+0x41a == 0)
    state: changed -> mark_dirty/broadcast true; unchanged -> both false.
    """
    changed = bool(prev) != bool(new)
    return {"value": bool(new), "broadcast": changed, "mark_dirty": changed}


def set_player_in_fam_room(new: bool) -> dict:
    return {"value": bool(new)}


# ---------------------------------------------------------------------------
# U07 IMC_Search input modifiers (C01 closed, runtime TArray population unknown)
# ---------------------------------------------------------------------------
# FInputActionValue: double x@0, y@8, z@0x10; ValueType tag byte@0x18
# (0 Boolean, 1 Axis1D, 2 Axis2D, 3 Axis3D). IA_Move / IA_Look raw tags are 2,
# IA_Interact is 0 (UInputAction ValueType +0x40 read at 0x1444c128b).
# CDO defaults from the constructors pinned in
# tools/rev/p16_agent52_input_modifier_probe.py (174/174 checks):
#   DeadZone 0x1444bfe90 Lower=0.2f +0x28, Upper=1.0f +0x2c, Type=1 +0x30
#   Scalar 0x1444bffe0 X=Y=Z=1.0 double +0x28/+0x30/+0x38
#   Negate 0x1444bff10 bX=bY=bZ=true +0x28/+0x29/+0x2a
#   SwizzleAxis 0x1444c0130 Order=0 (YXZ) +0x28
#   LookSettings 0x144d0ea10 Device=0 (Mouse) +0x28
# LookSettings state owner is BCS_GameUserSettings (ctor 0x144d0e3f0): indices
# +0x1d4/+0x1d8 initialized 5/5, invert bytes +0x1e8/+0x1e9 false, sensitivity
# TArrays +0xd8/+0xe8 not populated by the ctor (both empty at CDO -> 1.0f).
# Runtime population of the TArrays was not recovered; LookSettings vectors
# with explicit non-empty tables are labelled configured_test_only.

def _d64_bits(x: float) -> str:
    return struct.pack("<d", float(x)).hex()


def _f32_div(a: float, b: float) -> float:
    if b == 0.0:
        if a == 0.0:
            return float("nan")
        return math.copysign(float("inf"), a) * math.copysign(1.0, b)
    return f32(a / b)


def _x86_maxss(a: float, b: float) -> float:
    if math.isnan(a) or math.isnan(b):
        return b
    return a if a > b else b


def _x86_minss(a: float, b: float) -> float:
    if math.isnan(a) or math.isnan(b):
        return b
    return a if a < b else b


def _sign_finish(value: float, ref: float) -> float:
    if ref > 0.0:
        return value
    if ref == 0.0:
        return 0.0
    return -value


def _dz_axial_component(cf: float, lower: float, inv_range: float) -> float:
    abs_cf = abs(cf)
    m = f32(abs_cf - lower)
    clamped = _x86_maxss(m, 0.0)
    scale = f32(clamped * inv_range)
    scale = _x86_minss(scale, 1.0)
    return _sign_finish(scale, cf)


def _dz_radial_scale(len_f: float, lower: float, upper: float) -> float:
    rng = f32(upper - lower)
    d = f32(len_f - lower)
    d = _x86_maxss(d, 0.0)
    scale = _f32_div(d, rng)
    scale = _x86_minss(scale, 1.0)
    return _sign_finish(scale, len_f)


def _dz_unscaled_scale(len_f: float, lower: float, upper: float) -> float:
    if not (len_f >= lower):
        return 0.0
    scale = _x86_minss(upper, len_f)
    return _sign_finish(scale, len_f)


def _dz_unscaled_scalar(cf: float, lower: float, upper: float) -> float:
    abs_cf = abs(cf)
    if not (abs_cf >= lower):
        return 0.0
    scale = _x86_minss(upper, abs_cf)
    return _sign_finish(scale, cf)


def _normalized_dir(inp, dims: int):
    norm2 = inp[0] * inp[0] + inp[1] * inp[1]
    if dims == 3:
        norm2 += inp[2] * inp[2]
    if norm2 == 1.0:
        return [inp[0], inp[1], inp[2]]
    if norm2 >= 1e-8:
        inv = 1.0 / math.sqrt(norm2)
        return [inp[0] * inv, inp[1] * inv, inp[2] * inv]
    return [0.0, 0.0, 0.0]


def _apply_dead_zone(lower, upper, dz_type: int, inp):
    x, y, z, tag = inp
    if tag == 0:
        return (x, y, z, tag)
    if dz_type == 0:
        inv_range = _f32_div(1.0, f32(upper - lower))
        cfx, cfy, cfz = f32(x), f32(y), f32(z)
        return (
            float(_dz_axial_component(cfx, lower, inv_range)),
            float(_dz_axial_component(cfy, lower, inv_range)),
            float(_dz_axial_component(cfz, lower, inv_range)),
            3,
        )
    if dz_type in (1, 2):
        radial = dz_type == 1
        if tag == 3:
            d = _normalized_dir((x, y, z), 3)
            len_f = f32(math.sqrt(x * x + y * y + z * z))
            scale = _dz_radial_scale(len_f, lower, upper) if radial else _dz_unscaled_scale(len_f, lower, upper)
            sd = float(scale)
            return (d[0] * sd, d[1] * sd, d[2] * sd, 3)
        if tag == 2:
            d = _normalized_dir((x, y, 0.0), 2)
            len_f = f32(math.sqrt(x * x + y * y))
            scale = _dz_radial_scale(len_f, lower, upper) if radial else _dz_unscaled_scale(len_f, lower, upper)
            sd = float(scale)
            return (d[0] * sd, d[1] * sd, 0.0, 3)
        cf = f32(x)
        if radial:
            rng = f32(upper - lower)
            af = abs(cf)
            dd = _x86_maxss(f32(af - lower), 0.0)
            s = _x86_minss(_f32_div(dd, rng), 1.0)
            scale = _sign_finish(s, cf)
        else:
            scale = _dz_unscaled_scalar(cf, lower, upper)
        return (float(scale), y, z, 3)
    return (x, y, z, 3)


def _apply_negate(bx: bool, by: bool, bz: bool, inp):
    x, y, z, _tag = inp
    return (
        x * (-1.0 if bx else 1.0),
        y * (-1.0 if by else 1.0),
        z * (-1.0 if bz else 1.0),
        3,
    )


def _apply_scalar(sx: float, sy: float, sz: float, inp):
    x, y, z, tag = inp
    if tag == 0:
        return (x, y, z, tag)
    return (x * sx, y * sy, z * sz, 3)


def _apply_swizzle(order: int, inp):
    x, y, z, tag = inp
    if order == 0:
        ox, oy, oz = y, x, z
    elif order == 1:
        ox, oy, oz = z, y, x
    elif order == 2:
        ox, oy, oz = x, z, y
    elif order == 3:
        ox, oy, oz = y, z, x
    elif order == 4:
        ox, oy, oz = z, x, y
    else:
        ox, oy, oz = x, y, z
    if tag in (0, 1):
        oy = 0.0
        oz = 0.0
    elif tag == 2:
        oz = 0.0
    return (ox, oy, oz, tag)


def _look_sensitivity_value(mouse_vals, pad_vals, mouse_index, pad_index, gamepad: bool) -> float:
    vals = pad_vals if gamepad else mouse_vals
    idx = pad_index if gamepad else mouse_index
    if idx > 10:
        idx = 10
    if idx < 1:
        idx = 1
    element = idx - 1
    if element >= len(vals):
        return 1.0
    return f32(vals[element])


def _apply_look_settings(available, device, mouse_vals, pad_vals, mouse_index,
                         pad_index, mouse_invert, pad_invert, inp):
    x, y, z, tag = inp
    if not available:
        return (x, y, z, tag)
    gamepad = device == 1
    sens = _look_sensitivity_value(mouse_vals, pad_vals, mouse_index, pad_index, gamepad)
    invert = pad_invert if gamepad else mouse_invert
    factor = -1.0 if invert else 1.0
    ox = x * float(sens)
    y_factor = f32(f32(factor) * f32(sens))
    oy = y * float(y_factor)
    oz = z
    if tag in (0, 1):
        oy = 0.0
        oz = 0.0
    elif tag == 2:
        oz = 0.0
    return (ox, oy, oz, tag)


def _normalize_look_state(spec: dict | None) -> dict:
    spec = spec or {}
    return {
        "available": bool(spec.get("available", True)),
        "mouse_values": [f32(v) for v in spec.get("mouse_values", [])],
        "gamepad_values": [f32(v) for v in spec.get("gamepad_values", [])],
        "mouse_index": int(spec.get("mouse_index", 5)),
        "gamepad_index": int(spec.get("gamepad_index", 5)),
        "mouse_invert": bool(spec.get("mouse_invert", False)),
        "gamepad_invert": bool(spec.get("gamepad_invert", False)),
    }


def input_modifier_chain(chain: list, raw, look: dict | None = None) -> dict:
    """Apply one IMC modifier chain (serialized order) to a raw FInputActionValue."""
    state = _normalize_look_state(look)
    val = (float(raw[0]), float(raw[1]), float(raw[2]), int(raw[3]))
    for mod in chain:
        kind = mod["kind"]
        if kind == "DeadZone":
            val = _apply_dead_zone(
                f32(mod.get("lower", 0.2)), f32(mod.get("upper", 1.0)),
                int(mod.get("type", 1)), val)
        elif kind == "Scalar":
            val = _apply_scalar(mod.get("x", 1.0), mod.get("y", 1.0),
                                mod.get("z", 1.0), val)
        elif kind == "SwizzleAxis":
            val = _apply_swizzle(int(mod.get("order", 0)), val)
        elif kind == "Negate":
            val = _apply_negate(mod.get("x", True), mod.get("y", True),
                                mod.get("z", True), val)
        elif kind == "LookSettings":
            val = _apply_look_settings(
                state["available"], int(mod.get("device", 0)),
                state["mouse_values"], state["gamepad_values"],
                state["mouse_index"], state["gamepad_index"],
                state["mouse_invert"], state["gamepad_invert"], val)
        else:
            raise ValueError("unknown modifier kind %r" % (kind,))
    return {
        "x": val[0], "y": val[1], "z": val[2], "tag": int(val[3]),
        "bits": [_d64_bits(val[0]), _d64_bits(val[1]), _d64_bits(val[2])],
    }


def input_action_sum(components: list) -> dict:
    """Sum IA_Move / IA_Look modified components as evaluate_controls does."""
    sx = 0.0
    sy = 0.0
    for comp in components:
        got = input_modifier_chain(comp["chain"], comp["raw"], comp.get("look_settings"))
        sx += got["x"]
        sy += got["y"]
    return {"x": sx, "y": sy, "bits": [_d64_bits(sx), _d64_bits(sy)]}


# ---------------------------------------------------------------------------
# U08 targeting helpers
# ---------------------------------------------------------------------------

def front_has_target(dx: float, dy: float, forward_xy: tuple[float, float], disabled: bool = False) -> bool:
    """0x144dc94a0: byte+0x2e0==0 -> true; deadzone 1e-4; normalize fwd; dot2D > 0."""
    if disabled:
        return True
    if abs(dx) <= 1e-4 and abs(dy) <= 1e-4:
        return True
    fx, fy = float(forward_xy[0]), float(forward_xy[1])
    l2 = fx * fx + fy * fy
    if l2 < 1e-8:
        return False
    if l2 != 1.0:
        inv = 1.0 / math.sqrt(l2)
        fx *= inv
        fy *= inv
    return (dx * fx + dy * fy) > 0.0


def actor_class_filter(cls: str, required, ignored) -> bool:
    """Return True to filter out. Ignored wins; any Required match keeps; no match filters iff Required non-empty."""
    if cls in ignored:
        return True
    if cls in required:
        return False
    return len(required) > 0


def interact_side_filter(sub_210: int, obj_2e8: int, front: bool) -> bool:
    """0x144dcd460: Return True to filter. Subsystem mismatch filters; otherwise !front."""
    if int(sub_210) != int(obj_2e8):
        return True
    return not front


def occluded_filter(cand_ad: int, trace_hits: list[str], task_ignore_shape: bool, max_iters: int = 32) -> dict:
    """0x144dcd600 simplified retry state machine.

    trace_hits: ordered list of "miss", "shape", "nonshape".
    """
    if int(cand_ad) & 2:
        return {"filter": False, "iterations": 0, "reason": "skip_flag"}
    iterations = 0
    for hit in trace_hits:
        if iterations >= max_iters:
            return {"filter": False, "iterations": iterations, "reason": "exhausted_keep"}
        if hit == "miss":
            return {"filter": False, "iterations": iterations, "reason": "miss_keep"}
        iterations += 1
        if hit == "nonshape" or not task_ignore_shape:
            return {"filter": True, "iterations": iterations, "reason": "occluded"}
        # shape hit with ignore-shape enabled: retry with actor added to ignore list
    if iterations >= max_iters:
        return {"filter": False, "iterations": iterations, "reason": "exhausted_keep"}
    return {"filter": False, "iterations": iterations, "reason": "no_hit"}


def sort_by_distance(scores: dict[str, float], factor: float = 1.0, existing: float = 0.0) -> list[str]:
    mx = max([0.0] + [float(v) for v in scores.values()])
    weighted = {}
    for k, v in scores.items():
        norm = 0.0 if mx == 0.0 else float(v) / mx
        weighted[k] = f32(float(existing) + float(f32(norm) * float(f32(factor))))
    return sorted(scores.keys(), key=lambda k: (weighted[k], list(scores.keys()).index(k)))


# ---------------------------------------------------------------------------
# U09 search availability counter
# ---------------------------------------------------------------------------

def on_update_alcohol(alcohol_current_124: int, denominator_208: int, max_204: int, old: int | None = None) -> dict:
    """0x144e20da0: clamp((status+0x124 idiv rule+0x208) + 1, 1, rule+0x204); writes sm+0x74/+0x78."""
    raw = trunc_div(int(alcohol_current_124), int(denominator_208)) + 1
    new = clamp_int(raw, 1, max(1, int(max_204)))
    changed = old is not None and int(old) != new
    return {"value": new, "changed": changed, "broadcasts": ["+0x90", "+0x80"] if changed else []}


def reduce_search_count(count: int, skip_next_flag: int) -> dict:
    if int(skip_next_flag) != 0:
        return {"count": int(count), "skip_flag": 0, "broadcast": False, "touched": False}
    old = int(count)
    new = old - 1
    return {"count": new, "skip_flag": 0, "broadcast": True, "touched": True, "old": old, "new": new}


def is_can_search(count: int) -> bool:
    return int(count) > 0


def force_end_search(count: int) -> dict:
    """0x144e1a020 summary: when count > 0 zero it and broadcast sm+0x80/+0xa0."""
    if int(count) > 0:
        return {"count": 0, "broadcasts": ["+0x80", "+0xa0"]}
    return {"count": int(count), "broadcasts": []}


def save_search_count_clamp(sum_27c_278: int) -> int:
    return clamp_int(int(sum_27c_278), 0, 5)


# ---------------------------------------------------------------------------
# U10 challenge rounds
# ---------------------------------------------------------------------------

DEFAULT_SKIP_OPTIONS = {5: 400, 10: 800}


def challenge_lookup_cost(data: dict, N: int) -> int:
    if not data or int(data.get("max_level", 0)) <= 0:
        return -1
    rec = data.get("records", {}).get(str(data.get("cur_level", data["max_level"])))
    if rec is None:
        return -1
    opts = rec.get("skip_options", DEFAULT_SKIP_OPTIONS)
    return int(opts.get(str(N), opts.get(N, -1)))


def can_advance_challenge(player: dict, data: dict, N: int) -> bool:
    if not data:
        return False
    max_level = int(data.get("max_level", 0))
    if max_level <= 1:
        return False
    if int(player.get("level", 0)) != max_level:
        return False
    rec = data.get("records", {}).get(str(max_level))
    if rec is None:
        return False
    opts = rec.get("skip_options", DEFAULT_SKIP_OPTIONS)
    cost = opts.get(str(N), opts.get(N))
    if cost is None or int(cost) < 0:
        return False
    if not rec.get("enabled", False):
        return False
    win = int(player["win_count"])
    if win + 1 < 1:
        return False
    if int(N) <= 0:
        return False
    if int(player["coins"]) < int(cost):
        return False
    req = int(rec.get("required_wins", 0))
    if req <= 0:
        return False
    if (win + 1) + int(N) > req:
        return False
    return True


def _i32(value: int) -> int:
    v = int(value) & 0xFFFFFFFF
    return v - 0x100000000 if v >= 0x80000000 else v


def advance_challenge_rounds(player: dict, data: dict, N: int, cost_arg: int) -> dict:
    """0x144e13590: inlines the full challenge gates, then mutates.

    Gate order from raw x86-64 (all failures return al=0 with no mutation):
      0x144e135ad call 0x144480680 (xor al,al; ret) -> never blocks
      0x144e135ba data [progress+0x2d0] != null
      0x144e135ca data.max_level [data+0x120] > 1
      0x144e135d9 player.level [progress+0x19c] == max_level
      0x144e135ea level record lookup (0x144e0aec0) non-null
      0x144e135fb record+0x90 enabled != 0
      0x144e1360d GetSkipCost(level, N) (0x144e0a690, -1 if missing) == cost_arg
      0x144e1362b win [progress+0x274] + 1 >= 1 (32-bit inc; INT_MAX wraps < 1)
      0x144e13633 N > 0
      0x144e13637 costArg >= 0
      0x144e1363c coins [progress+0x238] >= costArg
      0x144e13647 required_wins [record+0xa8] > 0
      0x144e1364f (win + 1) + N <= required_wins (64-bit compare)

    Only after all gates: coins -= costArg, SetLevelWinCount(win + N)
    (0x144e12a30), clear +0x1dc dword / +0x1e0 byte, and mark/broadcast +0x41a
    via 0x144e0d290 (no-op when already dirty). Returns al=1.
    """
    if not data:
        return {"ok": False, "reason": "no_data"}
    max_level = int(data.get("max_level", 0))
    if max_level <= 1:
        return {"ok": False, "reason": "max_level_le_1"}
    level = int(player.get("level", 0))
    if level != max_level:
        return {"ok": False, "reason": "not_max_level"}
    rec = data.get("records", {}).get(str(level))
    if rec is None:
        return {"ok": False, "reason": "record_missing"}
    if not rec.get("enabled", False):
        return {"ok": False, "reason": "disabled"}
    opts = rec.get("skip_options", DEFAULT_SKIP_OPTIONS)
    lookup = opts.get(str(N), opts.get(N, -1))
    if lookup is None:
        lookup = -1
    if int(lookup) != int(cost_arg):
        return {"ok": False, "reason": "cost_mismatch"}
    win = int(player["win_count"])
    win_plus_one = _i32(win + 1)  # 32-bit inc at progress+0x274
    if win_plus_one < 1:
        return {"ok": False, "reason": "win_plus_one_nonpositive"}
    if int(N) <= 0:
        return {"ok": False, "reason": "nonpositive_rounds"}
    if int(cost_arg) < 0:
        return {"ok": False, "reason": "negative_cost"}
    if int(player["coins"]) < int(cost_arg):
        return {"ok": False, "reason": "insufficient_coins"}
    required_wins = int(rec.get("required_wins", 0))
    if required_wins <= 0:
        return {"ok": False, "reason": "required_wins_nonpositive"}
    if win_plus_one + int(N) > required_wins:
        return {"ok": False, "reason": "exceeds_required_wins"}
    player["coins"] = int(player["coins"]) - int(cost_arg)
    player["win_count"] = win + int(N)
    player["cleared_1dc"] = 0
    player["cleared_1e0"] = 0
    player["touched_41a"] = 1
    return {"ok": True, "coins": player["coins"], "win_count": player["win_count"]}


# ---------------------------------------------------------------------------
# U11 soul recall / escape special
# ---------------------------------------------------------------------------

KEY_GODDESS_FRAGMENT = "KEY_GODDESS_FRAGMENT"


def soul_endures_recall(current_keys: list[str]) -> bool:
    return KEY_GODDESS_FRAGMENT in current_keys


def has_escape_special_soul(souls: list[dict], acquired: dict) -> bool:
    """0x144d91a70: all-entry AND model matching the exe loops.

    Loop 1 (0x144d91b60-0x144d91bd3): count = dword[subsystem+0x240]; empty
    returns false; every entry (list +0x238, stride 0x28) must resolve
    (0x1414ae5b0, retry 0x1414d5a90) with class_ok (descriptor 0x144d063e0)
    and carry one nonzero qword key at obj+0x34 (`soul_key_34`).
    Loop 2 (0x144d91bf0-0x144d91c3e): every entry's key must pass
    IsSoulAcquired 0x144e2ea20 (map at subsystem+0x78; missing or <= 0 is
    false). Returns true only when every entry passes. Input entries carry
    {"resolved", "class_ok", "soul_key_34"}; acquired keys may be int or str.
    """
    if not souls:
        return False
    keys: list[int] = []
    for s in souls:
        if not bool(s.get("resolved", False)) or not bool(s.get("class_ok", False)):
            return False
        key = int(s.get("soul_key_34", 0))
        if key == 0:
            return False
        keys.append(key)
    counts: dict[int, int] = {}
    for raw_key, raw_count in acquired.items():
        try:
            counts[int(raw_key)] = int(raw_count)
        except (TypeError, ValueError):
            continue
    for key in keys:
        if counts.get(key, 0) <= 0:
            return False
    return True


# ---------------------------------------------------------------------------
# U13 search character speed
# ---------------------------------------------------------------------------

def quantize_search_speed(q: float, mn: int = 50, mx: int = 130, interval: int = 10) -> int:
    """0x144db7d20: clamp to [min, min+steps*I], round-half-even grid /2, cap steps."""
    I = max(1, int(interval))
    steps = max(1, int((int(mx) - int(mn)) / I))
    upper = int(mn) + steps * I
    c = min(max(float(q), float(mn)), float(upper))
    x = 2.0 * (c - float(mn)) / float(I) + 0.5
    n = int(round(x))
    step = n >> 1
    if step > steps:
        step = steps
    return int(mn) + step * I


def search_speed(base: float, pct: int) -> dict:
    """0x144dc229d: MaxWalkSpeed = 1.0f * base * float32(pct * 0.01f)."""
    base_f = f32(base)
    mult = f32(f32(float(pct)) * f32(0.01))
    value = f32(f32(1.0 * base_f) * mult)
    return {"value": value, "bits": f32_bits(value)}


# ---------------------------------------------------------------------------
# U14 confirm-finish-search and U15 level advance
# ---------------------------------------------------------------------------

def confirm_finish_search(fam_in_room: bool, keys: list[str], level: int, demo_build: bool = False) -> dict:
    if fam_in_room:
        return {"branch": "stool", "command": "ShowBlackBelt", "text_key": "SYS_BAR_FAMROOM_STOOL", "target": None}
    if demo_build and "KEY_GOLD" in keys:
        return {"branch": "switch_case_0", "command": "RunScript", "target": "CS_EVENT_060_00", "reachable_shipping": False}
    if "KEY_SILVER" in keys and int(level) == 1:
        return {"branch": "switch_case_1", "command": "RunScript", "target": "CS_EVENT_040_00"}
    if "KEY_GOLD" in keys and int(level) == 2:
        return {"branch": "switch_case_2", "command": "RunScript", "target": "CS_EVENT_070_00"}
    if int(level) == 3 and "KEY_SILVER" in keys and "KEY_GOLD" in keys:
        return {"branch": "switch_case_3", "command": "RunScript", "target": "CS_EVENT_120_00"}
    return {"branch": "switch_default", "command": "RunScript", "target": "CS_Search_FamTalk_Normal"}


def advance_condition_met(rec: dict | None, player: dict, soul: dict, add: int, owned: list[str], demo_build: bool = False) -> bool:
    """0x144e2e820 AreAdvanceConditionsMet."""
    if rec is None or not rec.get("enabled", False):
        return False
    if rec.get("require_script_approval", False):
        if not soul.get("approved", False):
            return False
    else:
        if not (int(player["win_count"]) + int(add) >= int(rec.get("required_wins", 0))):
            return False
    for entry in rec.get("required_keys", []):
        if entry is None or not entry.get("active", True):
            continue
        if demo_build:
            return False
        rid = entry.get("resolved_id")
        if not rid:
            return False
        if rid not in owned:
            return False
    return True


def round_start_add(cleared: int, current: int) -> int:
    return 1 if int(cleared) < int(current) else 0


def try_advance_game_level(player: dict, soul: dict, levels: dict, owned: list[str], demo_build: bool = False) -> dict:
    """0x144e35b20 TryAdvanceGameLevelOnRoundStart (levels maps int -> record)."""
    soul["approved"] = False  # every exit path clears +0x31a
    if soul.get("lock_319", False):
        return {"ok": False, "reason": "locked", "level": int(player["level"]), "removed": []}
    cur = int(player["level"])
    max_level = max(levels.keys()) if levels else 0
    if cur >= max_level:
        return {"ok": False, "reason": "max_level", "level": cur, "removed": []}
    rec = levels.get(cur)
    if not advance_condition_met(rec, player, soul, 0, owned, demo_build):
        return {"ok": False, "reason": "gate", "level": cur, "removed": []}
    new_level = cur + 1
    player["level"] = new_level
    player["win_count"] = 0
    new_rec = levels.get(new_level)
    if new_rec is None:
        return {"ok": True, "reason": "new_level_record_null", "level": new_level, "removed": []}
    lost = list(new_rec.get("lost_keys", []))
    removed = [k for k in owned if k in lost]
    if removed:
        owned[:] = [k for k in owned if k not in lost]
    return {"ok": True, "reason": "advanced", "level": new_level, "removed": removed}


# ---------------------------------------------------------------------------
# U16 / U17 conditions
# ---------------------------------------------------------------------------

def compare_op(op: int, a: int, b: int) -> bool:
    """0x14448d300 dispatch ops 0..5; invalid ops return false."""
    a = int(a)
    b = int(b)
    if op == 0:
        return a == b
    if op == 1:
        return a != b
    if op == 2:
        return a < b
    if op == 3:
        return a <= b
    if op == 4:
        return a > b
    if op == 5:
        return a >= b
    return False


def cond_default_compare(current_value: int, op: int | None = None, value: int | None = None) -> bool:
    """0x14448d300 compare helper with propertyless condition defaults Op=0 (Equal), Value=1."""
    if op is None:
        op = 0
    if value is None:
        value = 1
    return compare_op(op, int(current_value), int(value))


def cond_game_level(current_level: int, op: int | None = None, value: int | None = None) -> bool:
    """BCS_ChobiCondition_GameLevel: ctor 0x144d91930 writes Op=0, Value=1."""
    return cond_default_compare(current_level, op, value)


def cond_result_index(current_index: int, op: int | None = None, value: int | None = None) -> bool:
    """CBS_Condition_ResultIndex: compare 1-based choice/result index to Value.

    Ctor 0x14448f6f0 writes Op byte[+0x38]=0 (c6433800) and Value dword[+0x3c]=1
    (c7433c01000000), so omitted Op/Value default to 0/1; explicit Value=2/3 is
    proven from serialized assets. 0x144479600 is the UClass registration thunk.
    """
    return cond_default_compare(current_index, op, value)


# ---------------------------------------------------------------------------
# U19 / U20 key items
# ---------------------------------------------------------------------------

def notify_fam_defeated_by_skill_item(item_id: int, entries: list[dict], grant_fn) -> dict:
    """0x144e2f190: scan entries, collect matching ids, call GrantKeyItem for each (OR, no short-circuit)."""
    calls = []
    if item_id is None or int(item_id) == 0:
        return {"result": False, "calls": calls, "matched": []}
    matched = []
    for e in entries:
        if e.get("obj_null", False) or e.get("soft_flag_80", 1) == 0:
            continue
        rid = e.get("resolved_item_id")
        if rid is not None and int(rid) == int(item_id):
            matched.append(e["key"])
    result = False
    for key in matched:
        calls.append(key)
        if grant_fn(key):
            result = True
    return {"result": result, "calls": calls, "matched": matched}


SPECIAL_KEYS = ("KEY_SILVER", "KEY_GOLD", "KEY_GODDESS_FRAGMENT")


def grant_key_item(state: dict, key: str, defs: dict, progress: dict | None) -> dict:
    """0x144e2e240 GrantKeyItem bookkeeping (special notifications, dedupe, callbacks, broadcast)."""
    events = []
    if progress is not None and progress.get("challenge_mode", False):
        return {"ok": False, "reason": "challenge_gate", "events": events}
    if key not in defs:
        return {"ok": False, "reason": "not_found", "events": events}
    d = defs[key]
    if key in SPECIAL_KEYS and state.get("has_helper", True):
        events.append("special_notify:" + key)
    was_current = key in state["current"]
    was_ever = key in state["ever"]
    if not was_current:
        state["current"].append(key)
    if not was_ever:
        state["ever"].append(key)
    if progress is not None:
        for entry in d.get("callbacks", []):
            if entry.get("active", False):
                events.append("callback:" + str(entry.get("id")))
    if not (was_current and was_ever):
        events.append("broadcast_+0x58")
    return {"ok": True, "reason": "granted", "events": events, "newly_current": not was_current}


def return_key_item_on_current_win(state: dict, return_list: list[str], key: str, defs: dict, progress: dict | None, granted: dict) -> dict:
    """0x144e35a30 ReturnKeyItemOnCurrentWin model (grants via grant_fn into granted map)."""
    if key not in return_list:
        return {"code": 0, "granted": False, "queued": False}
    if key in state["current"]:
        return {"code": 1, "granted": False, "queued": False}
    res = grant_key_item(state, key, defs, progress)
    if res["ok"]:
        state.setdefault("queued_e8", [])
        if key not in state["queued_e8"]:
            state["queued_e8"].append(key)
        return {"code": 1, "granted": True, "queued": True}
    return {"code": 0, "granted": False, "queued": False}


def key_items_return_on_win(state: dict, return_list: list[str]) -> bool:
    for k in return_list:
        if k in state["current"] or k in state.get("queued_e8", []):
            return True
    return False


def return_key_group_index(cleared: int, current: int, win_count: int) -> int:
    return (1 if int(cleared) < int(current) else 0) + int(win_count)


# ---------------------------------------------------------------------------
# U21 BarDrinkTalk switch
# ---------------------------------------------------------------------------

BAR_TALK_CASES = [
    {"case": 0, "export": 858, "challenge": True, "fam_min": 4, "tip": "LustSoul", "tip_neg": False},
    {"case": 1, "export": 859, "challenge": True, "fam_min": 4, "tip": "LustSoul", "tip_neg": True},
    {"case": 2, "export": 862, "challenge": True},
    {"case": 3, "export": 863, "game_level": 1},
    {"case": 4, "export": 864, "game_level": 2},
    {"case": 5, "export": 865, "game_level": 3, "tip": "Memo010", "tip_neg": False, "ever_key": "KEY_SILVER"},
    {"case": 6, "export": 866, "game_level": 3, "tip": "Memo010", "tip_neg": True, "ever_key": "KEY_SILVER"},
    {"case": 7, "export": 867, "game_level": 3, "tip": "Memo010", "tip_neg": False, "ever_key_neg": "KEY_SILVER"},
    {"case": 8, "export": 868, "game_level": 3, "tip": "Memo010", "tip_neg": True, "ever_key_neg": "KEY_SILVER"},
    {"case": 9, "export": 869, "game_level": 4, "tip": "LustSoul", "tip_neg": False},
    {"case": 10, "export": 860, "game_level": 4, "tip": "LustSoul", "tip_neg": True},
    {"case": 11, "export": 861, "default": True},
]


def bar_talk_case_matches(case: dict, state: dict) -> bool:
    if case.get("default"):
        return True
    if case.get("challenge") and not state.get("challenge_mode", False):
        return False
    if case.get("fam_min") is not None and int(state.get("fam_level", 0)) < int(case["fam_min"]):
        return False
    if case.get("game_level") is not None and int(state.get("game_level", 0)) != int(case["game_level"]):
        return False
    if "tip" in case:
        has = case["tip"] in state.get("tips", [])
        if case.get("tip_neg"):
            if has:
                return False
        elif not has:
            return False
    if "ever_key" in case and case["ever_key"] not in state.get("ever_keys", []):
        return False
    if "ever_key_neg" in case and case["ever_key_neg"] in state.get("ever_keys", []):
        return False
    return True


def bar_talk_select(state: dict, case_table: list[dict] | None = None) -> int:
    table = case_table if case_table is not None else BAR_TALK_CASES
    for c in table:
        if bar_talk_case_matches(c, state):
            return int(c["case"])
    return -1


# ---------------------------------------------------------------------------
# Evidence validation against committed repo artifacts
# ---------------------------------------------------------------------------

def validate_evidence(root: Path) -> dict:
    errors: list[str] = []
    pins = {}
    for rel, (exp_size, exp_sha) in EVIDENCE_PINS.items():
        p = root / rel
        if not p.is_file():
            errors.append("missing:" + rel)
            pins[rel] = {"ok": False}
            continue
        size, sha = sha256_file(p)
        ok = size == exp_size and sha == exp_sha
        pins[rel] = {"ok": ok, "size": size, "sha256": sha}
        if not ok:
            errors.append("pin_mismatch:" + rel)

    facts: dict = {}
    bar_talk_keys: set[str] = set()

    # Decoded EventScripts: counts, RunScript target audit, propertyless occurrences.
    scripts_path = root / "analysis/gameplay/event_scripts_decoded.json"
    if scripts_path.is_file():
        sj = json.loads(scripts_path.read_text(encoding="utf-8"))
        counts = sj.get("counts", {})
        assets = sj.get("assets", [])
        names = {a["asset_path"].split("/")[-1] for a in assets}
        refs = 0
        targets: dict[str, int] = {}
        missing: dict[str, list] = {}
        base_texts = []
        case_cmd = 0
        for a in assets:
            an = a["asset_path"].split("/")[-1]
            for e in a.get("exports", []):
                if e.get("class_name") == "CBS_Command_RunScript":
                    for prop in e.get("properties", []):
                        if prop.get("name") == "Script":
                            val = prop.get("value") or {}
                            inst = val.get("instanced_struct", {}).get("properties", {})
                            path = inst.get("Path")
                            if path:
                                refs += 1
                                nm = path.split("/")[-1].split(".")[0]
                                targets[nm] = targets.get(nm, 0) + 1
                                if nm not in names:
                                    missing.setdefault(nm, []).append([an, e["export_index"]])
                if e.get("class_name") == "CBS_Command_Case":
                    case_cmd += 1
                for prop in e.get("properties", []):
                    val = prop.get("value")
                    if isinstance(val, dict) and val.get("history_type") == "Base":
                        base_texts.append([an, e["export_index"], e.get("class_name"), prop.get("name"), val.get("key"), val.get("source_string")])
        facts["scripts"] = {
            "assets": counts.get("assets"),
            "exports_total": counts.get("exports_total"),
            "errors": counts.get("errors"),
            "runscript_refs": refs,
            "runscript_distinct_targets": len(targets),
            "missing_runscript_targets": sorted(missing.keys()),
            "missing_runscript_sites": missing,
            "case_commands": case_cmd,
            "base_text_count": len(base_texts),
            "base_texts": base_texts,
        }
        if counts.get("assets") != 126 or counts.get("exports_total") != 6547 or counts.get("errors") != 0:
            errors.append("scripts_counts")
        if refs != 153 or len(targets) != 49 or sorted(missing.keys()) != ["CS_EVENT_060_00"]:
            errors.append("scripts_runscript_audit")

        # ConfirmFinishSearch switch structure (U14). Note: property package_index
        # values are 1-based Unreal package indices; export_index is 0-based.
        def pkg_ex(e):
            return {p["name"]: p.get("value") for p in e.get("properties", [])}

        cfs = next((a for a in assets if a["asset_path"].endswith("CS_Serach_ConfirmFinishSearch")), None)
        if cfs is None:
            errors.append("confirm_finish_search_missing")
        else:
            ex = {e["export_index"]: e for e in cfs["exports"]}
            sw_props = pkg_ex(ex[49])
            case_exports = [int(x["package_index"]) - 1 for x in sw_props.get("Cases", [])]
            run_targets = {}
            case_conds = {}
            for ce in case_exports:
                e = ex.get(ce)
                if not e:
                    continue
                pr = pkg_ex(e)
                conds = []
                for cr in pr.get("Conditions", []):
                    c = ex.get(int(cr["package_index"]) - 1)
                    cprops = pkg_ex(c)
                    conds.append([c["class_name"].replace("BCS_ChobiCondition_", ""), cprops])
                case_conds[ce] = conds
                tgt = None
                for cmdref in pr.get("Commands", []):
                    ce2 = ex.get(int(cmdref["package_index"]) - 1)
                    if ce2 and ce2.get("class_name") == "CBS_Command_RunScript":
                        for pp in ce2.get("properties", []):
                            if pp.get("name") == "Script":
                                tgt = pp["value"]["instanced_struct"]["properties"]["Path"].split("/")[-1].split(".")[0]
                run_targets[ce] = tgt
            if_props = pkg_ex(ex[43])
            if_conds = [ex[int(r["package_index"]) - 1]["class_name"].replace("BCS_ChobiCondition_", "") for r in if_props.get("Conditions", [])]
            then_show = []
            for r in if_props.get("ThenCommands", []):
                c = ex[int(r["package_index"]) - 1]
                if c["class_name"] == "BCS_ChobiCommand_ShowBlackBelt":
                    then_show.append(pkg_ex(c).get("Text", {}).get("key"))
            facts["confirm_finish_search"] = {
                "root_export": cfs["root_export_index"],
                "if_export": 43,
                "if_conditions": if_conds,
                "then_blackbelt_text_keys": then_show,
                "stool_text_key": "SYS_BAR_FAMROOM_STOOL",
                "switch_export": 49,
                "case_exports": case_exports,
                "case_conditions": case_conds,
                "case_targets": run_targets,
            }
            if case_exports != [20, 21, 22, 23, 24] or run_targets.get(20) != "CS_EVENT_060_00":
                errors.append("confirm_finish_search_structure")
            if run_targets.get(21) != "CS_EVENT_040_00" or run_targets.get(22) != "CS_EVENT_070_00" or run_targets.get(23) != "CS_EVENT_120_00" or run_targets.get(24) != "CS_Search_FamTalk_Normal":
                errors.append("confirm_finish_search_targets")
            if if_conds != ["FamInRoom"] or then_show != ["SYS_BAR_FAMROOM_STOOL"]:
                errors.append("confirm_finish_search_stool_branch")
            expected_conds = {
                20: [["DemoBuild", {}], ["HasKey", {"KeyItemID": "KEY_GOLD"}]],
                21: [["HasKey", {"KeyItemID": "KEY_SILVER"}], ["GameLevel", {}]],
                22: [["HasKey", {"KeyItemID": "KEY_GOLD"}], ["GameLevel", {"Value": 2}]],
                23: [["GameLevel", {"Value": 3}], ["HasKey", {"KeyItemID": "KEY_SILVER"}], ["HasKey", {"KeyItemID": "KEY_GOLD"}]],
                24: [],
            }
            if case_conds != expected_conds:
                errors.append("confirm_finish_search_conditions")

        # Prop-less occurrence counts (U06/U10/U15/U16/U17).
        occ_counts = {
            "GameLevel": ["BCS_ChobiCondition_GameLevel", 31, 2],
            "RemainLife": ["BCS_ChobiCondition_RemainLife", 6, 2],
            "ChallengeMode": ["BCS_ChobiCondition_ChallengeMode", 23, 13],
            "FamInRoom": ["BCS_ChobiCondition_FamInRoom", 7, 6],
            "BarDrinkUsed": ["BCS_ChobiCondition_BarDrinkUsed", 15, 15],
            "ResultIndex": ["CBS_Condition_ResultIndex", 70, 19],
            "DemoBuild": ["BCS_ChobiCondition_DemoBuild", 13, 5],
            "ChallengeCanAdvance5": ["BCS_ChobiCondition_ChallengeCanAdvance5", 2, 2],
            "ChallengeCanAdvance10": ["BCS_ChobiCondition_ChallengeCanAdvance10", 2, 2],
            "AdvanceChallengeRounds": ["BCS_ChobiCommand_AdvanceChallengeRounds", 4, 2],
            "SetFamInRoom": ["BCS_ChobiCommand_SetFamInRoom", 5, 3],
            "SetPlayerInFamRoom": ["BCS_ChobiCommand_SetPlayerInFamRoom", 3, 2],
            "ApproveLevelAdvance": ["BCS_ChobiCommand_ApproveLevelAdvance", 1, 1],
            "ChallengeBGMLevel": ["BCS_ChobiCondition_ChallengeBGMLevel", 3, 0],
        }
        occ = {k: [0, 0] for k in occ_counts}
        for a in assets:
            for e in a.get("exports", []):
                cn = e.get("class_name", "")
                for key, (cls_name, _tot, _empty) in occ_counts.items():
                    if cn == cls_name:
                        occ[key][0] += 1
                        if not e.get("properties"):
                            occ[key][1] += 1
        facts["propertyless_occurrences"] = occ
        for key, (cls_name, tot, empty) in occ_counts.items():
            if occ[key] != [tot, empty]:
                errors.append("propertyless_occurrence_counts:" + key)

        # CS_Search_BarDrinkTalk switch + dialogue keys (U21).
        bdt = next((a for a in assets if a["asset_path"].endswith("CS_Search_BarDrinkTalk")), None)
        if bdt is None:
            errors.append("bar_drink_talk_missing")
        else:
            ex = {e["export_index"]: e for e in bdt["exports"]}

            def bprops(e):
                return {p["name"]: p["value"] for p in e.get("properties", [])}

            sw_b = bprops(ex[890])
            switch_cases = [int(x["package_index"]) - 1 for x in sw_b.get("Cases", [])]
            cases = []
            total_candidates = 0
            total_weight_dialogue_refs = 0
            for ce in switch_cases:
                e = ex.get(ce)
                if not e:
                    continue
                pr = bprops(e)
                conds = []
                for cr in pr.get("Conditions", []):
                    c = ex[int(cr["package_index"]) - 1]
                    conds.append([c["class_name"].replace("BCS_ChobiCondition_", ""), bprops(c)])
                clen = 0
                dlg_refs = 0
                for cmdref in pr.get("Commands", []):
                    c2 = ex.get(int(cmdref["package_index"]) - 1)
                    if not c2:
                        continue
                    if c2.get("class_name") == "CBS_Command_Random":
                        for cand in bprops(c2).get("Candidates", []):
                            clen += 1
                            w = ex.get(int(cand["package_index"]) - 1)
                            if w and w.get("class_name") == "CBS_Command_Weight":
                                for wr in bprops(w).get("Commands", []):
                                    wc = ex.get(int(wr["package_index"]) - 1)
                                    if wc and wc.get("class_name") == "BCS_ChobiCommand_Dialogue":
                                        dlg_refs += 1
                total_candidates += clen
                total_weight_dialogue_refs += dlg_refs
                cases.append({"export": ce, "conditions": conds, "candidates": clen, "dialogue_refs": dlg_refs})
            weight_exports = [x for x in bdt["exports"] if x.get("class_name") == "CBS_Command_Weight"]
            for x in bdt["exports"]:
                if x.get("class_name") == "BCS_ChobiCommand_Dialogue":
                    for prop in x.get("properties", []):
                        v = prop.get("value")
                        if isinstance(v, dict) and v.get("history_type") == "StringTableEntry" and v.get("key"):
                            bar_talk_keys.add(v["key"])
            facts["bar_drink_talk"] = {
                "root_export": bdt["root_export_index"],
                "switch_export": 890,
                "case_exports": switch_cases,
                "cases": cases,
                "weight_exports": len(weight_exports),
                "weight_dialogue_refs": total_weight_dialogue_refs,
                "dialogue_keys_unique": len(bar_talk_keys),
            }
            if switch_cases != [858, 859, 862, 863, 864, 865, 866, 867, 868, 869, 860, 861]:
                errors.append("bar_talk_case_order")
            if [c["candidates"] for c in cases] != [13, 12, 27, 26, 19, 15, 14, 14, 13, 13, 12, 0]:
                errors.append("bar_talk_candidate_counts")
            if [c["dialogue_refs"] for c in cases] != [26, 24, 54, 52, 38, 30, 28, 28, 26, 26, 24, 0]:
                errors.append("bar_talk_dialogue_ref_counts")
            if total_candidates != 178 or total_weight_dialogue_refs != 356 or len(weight_exports) != 178 or len(bar_talk_keys) != 200:
                errors.append("bar_talk_totals")
            expected_bdt_conds = [
                [["ChallengeMode", {}], ["FamTableLevel", {"Op": "ECBS_CompareOp::GreaterOrEqual", "Value": 4}], ["TipAcquired", {"ID": "LustSoul"}]],
                [["ChallengeMode", {}], ["FamTableLevel", {"Op": "ECBS_CompareOp::GreaterOrEqual", "Value": 4}], ["TipAcquired", {"ID": "LustSoul", "bNegate": True}]],
                [["ChallengeMode", {}]],
                [["GameLevel", {}]],
                [["GameLevel", {"Value": 2}]],
                [["GameLevel", {"Value": 3}], ["TipAcquired", {"ID": "Memo010"}], ["EverAcquiredKey", {"KeyItemID": "KEY_SILVER"}]],
                [["GameLevel", {"Value": 3}], ["TipAcquired", {"ID": "Memo010", "bNegate": True}], ["EverAcquiredKey", {"KeyItemID": "KEY_SILVER"}]],
                [["GameLevel", {"Value": 3}], ["TipAcquired", {"ID": "Memo010"}], ["EverAcquiredKey", {"KeyItemID": "KEY_SILVER", "bNegate": True}]],
                [["GameLevel", {"Value": 3}], ["TipAcquired", {"ID": "Memo010", "bNegate": True}], ["EverAcquiredKey", {"KeyItemID": "KEY_SILVER", "bNegate": True}]],
                [["GameLevel", {"Value": 4}], ["TipAcquired", {"ID": "LustSoul"}]],
                [["GameLevel", {"Value": 4}], ["TipAcquired", {"ID": "LustSoul", "bNegate": True}]],
                [],
            ]
            if [c["conditions"] for c in cases] != expected_bdt_conds:
                errors.append("bar_talk_case_conditions")

    # BarTalk localization coverage (U21).
    loc_path = root / "analysis/gameplay/extracted/text/DA_LocalizeTextData_BarTalk.json"
    if loc_path.is_file():
        lj = json.loads(loc_path.read_text(encoding="utf-8"))
        entries = lj.get("entries", [])
        langs = lj.get("languages", [])
        empty_cells = 0
        for e in entries:
            for lang in langs:
                if not str(e.get("texts", {}).get(lang, "")).strip():
                    empty_cells += 1
        loc_keys = {e.get("key") for e in entries}
        facts["bar_talk_localization"] = {
            "languages": len(langs),
            "language_codes": langs,
            "entries": len(entries),
            "unique_keys": len(loc_keys),
            "empty_cells": empty_cells,
            "script_key_overlap": len(loc_keys & bar_talk_keys),
        }
        if len(entries) != 200 or len(langs) != 15 or empty_cells != 0:
            errors.append("bar_talk_localization")
        if loc_keys != bar_talk_keys:
            errors.append("bar_talk_keys_vs_localization")

    # U19 data chain and rules data.
    key_path = root / "analysis/gameplay/extracted/data/key_items.json"
    skill_path = root / "analysis/gameplay/extracted/data/skill_items.json"
    rule_path = root / "analysis/gameplay/extracted/data/main_game_rule.json"
    levels_path = root / "analysis/gameplay/extracted/data/game_levels.json"
    souls_path = root / "analysis/gameplay/extracted/data/souls.json"
    if key_path.is_file() and skill_path.is_file():
        kj = json.loads(key_path.read_text(encoding="utf-8"))
        kby = {}
        for a in kj.get("assets", []):
            props = a.get("properties", {})
            kid = props.get("KeyItemID")
            if kid:
                kby[kid] = props
        facts["key_items"] = {
            "count": len(kj.get("assets", [])),
            "ids": sorted(kby.keys()),
            "goddess_grant_target": kby.get("KEY_GODDESS_FRAGMENT", {}).get("GrantOnFamDefeatedBy", {}).get("asset"),
            "goddess_unlock_drinks": kby.get("KEY_GODDESS_FRAGMENT", {}).get("UnlockDrinksOnFirstGrant"),
        }
        if sorted(kby.keys()) != ["KEY_GODDESS_FRAGMENT", "KEY_GOLD", "KEY_SILVER"]:
            errors.append("key_item_ids")
        if not str(kby.get("KEY_GODDESS_FRAGMENT", {}).get("GrantOnFamDefeatedBy", {}).get("asset", "")).endswith("DA_SkillItemV2_0009"):
            errors.append("u19_goddess_skill_link")
        sj = json.loads(skill_path.read_text(encoding="utf-8"))
        v2 = None
        v2p = {}
        for a in sj.get("assets", []):
            if str(a.get("asset", "")).endswith("/DA_SkillItemV2_0009") or str(a.get("asset", "")) == "DA_SkillItemV2_0009":
                v2 = a
                v2p = a.get("properties", {})
        facts["u19_skill_item"] = {
            "asset_present": v2 is not None,
            "asset": v2.get("asset") if v2 else None,
            "skill_item_id": v2p.get("SkillItemID"),
            "bIsSpecial": v2p.get("bIsSpecial"),
            "name_key": (v2p.get("ItemName") or {}).get("key"),
        }
        if v2 is None or v2p.get("SkillItemID") != 9 or v2p.get("bIsSpecial") is not True:
            errors.append("u19_skill_asset_missing")

    if rule_path.is_file():
        rj = json.loads(rule_path.read_text(encoding="utf-8"))
        rp = rj["assets"][0]["properties"]
        facts["main_game_rule"] = {
            "CheckSkillItem": rp.get("CheckSkillItem"),
            "SelfDestructTrick": rp.get("SelfDestructTrick"),
            "SelfDestructUseCount": rp.get("SelfDestructUseCount"),
            "EscapeSpecialSouls": rp.get("EscapeSpecialSouls"),
            "GameLevelDatas": rp.get("GameLevelDatas"),
            "MaxSearchAvailableCount": rp.get("MaxSearchAvailableCount"),
            "SearchAvailableCountDenominator": rp.get("SearchAvailableCountDenominator"),
            "InitialAlcoholMax": rp.get("InitialAlcoholMax"),
            "InitialUnlockedDrinks": rp.get("InitialUnlockedDrinks"),
        }
        ess = rp.get("EscapeSpecialSouls") or []
        if len(ess) != 3 or rp.get("SelfDestructUseCount") != 3:
            errors.append("u11_main_rule_data")
        if rp.get("MaxSearchAvailableCount") != 4 or rp.get("SearchAvailableCountDenominator") != 5:
            errors.append("u09_rule_counts")

    if levels_path.is_file():
        lj = json.loads(levels_path.read_text(encoding="utf-8"))
        summary = {}
        for a in lj.get("assets", []):
            nm = a["asset"].split("/")[-1]
            p = a.get("properties", {})
            ac = p.get("AdvanceCondition", {})
            summary[nm] = {
                "level_index": p.get("LevelIndex"),
                "advance_condition": ac,
                "skip_options": p.get("ChallengeSkipOptions"),
                "lost_keys": [x["asset"].split("/")[-1] for x in p.get("KeyItemsLostOnLevelStart", [])],
                "key_items_returned_on_win": p.get("KeyItemsReturnedOnWin"),
            }
        facts["game_levels"] = summary
        if len(summary) != 5:
            errors.append("game_levels_count")
        l3 = summary.get("DA_GameLevel_03", {})
        if not (l3.get("advance_condition", {}).get("bRequireScriptApproval") is True and l3.get("advance_condition", {}).get("RequiredLevelWinCount") == 3 and l3.get("lost_keys") == ["DA_KeyItem_Silver", "DA_KeyItem_Gold"]):
            errors.append("game_level_3_data")
        r3 = l3.get("key_items_returned_on_win") or []
        if len(r3) != 1 or r3[0].get("LevelWinCount") != 3 or sorted(x["asset"].split("/")[-1] for x in r3[0].get("KeyItems", [])) != ["DA_KeyItem_Gold", "DA_KeyItem_Silver"]:
            errors.append("game_level_3_return_data")
        if summary.get("DA_GameLevel_05", {}).get("advance_condition", {}).get("RequiredLevelWinCount") != 99:
            errors.append("game_level_5_data")

    if souls_path.is_file():
        sj = json.loads(souls_path.read_text(encoding="utf-8"))
        assets = sj.get("assets", [])
        appear_on = []
        fixed = {}
        guaranteed = []
        weights = {}
        cats = {}
        for a in assets:
            p = a.get("properties", {})
            sid = p.get("SoulID")
            if p.get("AppearOn") is not None:
                appear_on.append([sid, p["AppearOn"]])
            if p.get("FixedSpotCandidates"):
                fixed[sid] = p["FixedSpotCandidates"]
            if p.get("bGuaranteedWhenAvailable"):
                guaranteed.append(sid)
            if p.get("DrawWeight") is not None:
                weights[sid] = p["DrawWeight"]
            if p.get("Category") is not None:
                cats[p["Category"]] = cats.get(p["Category"], 0) + 1
        facts["souls"] = {
            "asset_count": len(assets),
            "appear_on_explicit": appear_on,
            "fixed_spot_candidates": fixed,
            "guaranteed_when_available": sorted(guaranteed),
            "draw_weight_assets": len(weights),
            "category_counts": cats,
        }
        if len(assets) != 54:
            errors.append("souls_count")
        if sorted(guaranteed) != ["SOULS_SPECIAL_GOLD01", "SOULS_SPECIAL_SILVER01", "SOULS_UNIQUE_ICE01", "SOULS_UNIQUE_ICE02", "SOULS_UNIQUE_ICE03"]:
            errors.append("souls_guaranteed_set")
        if sorted(sid for sid, _ in appear_on) != ["SOULS_UNIQUE_ICE01", "SOULS_UNIQUE_ICE02", "SOULS_UNIQUE_ICE03"]:
            errors.append("souls_appear_on_set")

    # U14 NoGradient resolution + stale missing-list entry.
    sm_path = root / "analysis/gameplay/search_mode.json"
    tex_path = root / "analysis/textures/texture_inventory.json"
    if sm_path.is_file():
        sm = json.loads(sm_path.read_text(encoding="utf-8"))
        missing = [m.get("package") for m in sm.get("asset_reference_check", {}).get("missing_packages", [])]
        facts["search_mode_missing_packages"] = missing
        if not any("CS_EVENT_060_00" in m for m in missing) or not any("T_SRS_G_NoGradient" in m for m in missing):
            errors.append("search_mode_missing_list_changed")
        mi = None
        for x in sm.get("materials_and_postprocess", []):
            if isinstance(x, dict) and str(x.get("package", "")).endswith("MI_PP_SRSOutline_Search"):
                mi = x
        if mi is not None:
            tpv = mi.get("properties", {}).get("TextureParameterValues", [])
            ng = [e for e in tpv if "T_SRS_G_NoGradient" in json.dumps(e.get("ParameterValue", ""))]
            facts["mi_pp_srsoutline_search"] = {
                "present": True,
                "texture_param_count": len(tpv),
                "nogradient_param_count": len(ng),
                "parameter_names": [e.get("ParameterInfo", {}).get("Name") for e in ng],
            }
            if len(ng) != 14:
                errors.append("nogradient_mi_bindings")
        else:
            errors.append("mi_search_missing")
    if tex_path.is_file():
        tj = json.loads(tex_path.read_text(encoding="utf-8"))
        tex = next((t for t in tj.get("textures", []) if t.get("export_name") == "T_SRS_G_NoGradient"), None)
        if tex is None:
            errors.append("nogradient_texture_missing")
        else:
            facts["nogradient_texture"] = {
                "asset_path": tex.get("asset_path"),
                "status": tex.get("status"),
                "width": tex.get("width"),
                "height": tex.get("height"),
                "mip_count": tex.get("mip_count"),
                "in_asset_registry": tex.get("in_asset_registry"),
                "converted_bytes": tex.get("converted_bytes"),
                "converted_sha256": tex.get("sha256"),
                "converted_filename": tex.get("converted_filename"),
            }
            if not (tex.get("width") == 512 and tex.get("height") == 1 and tex.get("converted_bytes") == 99 and tex.get("sha256") == "11d671d5d086cae69529b514cf18059b3986ce21e9cc0e1b23d977989b2d424e"):
                errors.append("nogradient_texture_mismatch")

    # U07 IMC_Search input modifiers: recompute cooked manifest digests and
    # cross-check the agent-52 static probe evidence (C01 closed).
    cooked_path = root / "analysis/input/cooked_input_assets.json"
    probe_path = root / "analysis/rev/p16_agent52_input_modifier_probe.json"
    if cooked_path.is_file():
        cj = json.loads(cooked_path.read_text(encoding="utf-8"))
        b0 = cj.get("source_batches", [{}])[0]
        raw_sha = b0.get("raw_dump_sha256", "")
        matches = [a for a in cj.get("assets", [])
                   if a.get("package") == "/Game/Bacchus/Gameplay/Input/IMC_Search"]
        u07 = {"raw_dump_sha256": raw_sha, "imc_search_matches": len(matches)}
        if raw_sha != "f82946fecf35ab51642897cd6570f75ed747219c63a0fa25f69e457ad7d28ff0":
            errors.append("u07_raw_dump_sha")
        if len(matches) != 1:
            errors.append("u07_imc_search_lookup")
        else:
            asset = matches[0]
            exports = asset.get("exports", [])
            exports_norm = [
                {"index": e.get("export_index"), "name": e.get("name"),
                 "class": e.get("class"), "properties": e.get("properties", [])}
                for e in exports
            ]
            exports_digest = hashlib.sha256(
                json.dumps(exports_norm, ensure_ascii=False, sort_keys=True,
                           separators=(",", ":")).encode("utf-8")).hexdigest()
            mappings = []
            imc = next((e for e in exports if e.get("name") == "IMC_Search"), None)
            if imc is not None:
                for prop in imc.get("properties", []):
                    if prop.get("name") != "DefaultKeyMappings":
                        continue
                    for item in prop.get("value", {}).get("Mappings", {}).get("items", []):
                        action_ref = item.get("Action", "")
                        am = re.search(r"\.([^.'\"]+)'", action_ref)
                        action = am.group(1) if am else action_ref
                        mods = []
                        for ref in item.get("Modifiers", {}).get("items", []):
                            mm = re.search(r":([^']+)'", ref)
                            mods.append(mm.group(1) if mm else ref)
                        mappings.append({
                            "action": action,
                            "key": item.get("Key", {}).get("KeyName"),
                            "modifiers": mods,
                            "triggers": item.get("Triggers", {}).get("count"),
                            "behavior": item.get("SettingBehavior"),
                        })
            mappings_digest = hashlib.sha256(
                json.dumps(mappings, ensure_ascii=False, sort_keys=True,
                           separators=(",", ":")).encode("utf-8")).hexdigest()
            by_name = {e.get("name"): e for e in exports}
            ls0 = by_name.get("BCS_InputModifier_LookSettings_0", {}).get("properties", [])
            ls1 = by_name.get("BCS_InputModifier_LookSettings_1", {}).get("properties", [])
            neg0 = by_name.get("InputModifierNegate_0", {}).get("properties", [])
            modifier_names = [
                "BCS_InputModifier_LookSettings_0", "InputModifierDeadZone_0",
                "InputModifierDeadZone_1", "InputModifierNegate_1",
                "InputModifierNegate_2", "InputModifierNegate_3",
                "InputModifierNegate_4", "InputModifierScalar_0",
                "InputModifierSwizzleAxis_0", "InputModifierSwizzleAxis_1",
                "InputModifierSwizzleAxis_2", "InputModifierSwizzleAxis_3",
            ]
            empty_modifiers = sorted(
                name for name in modifier_names
                if name in by_name and not by_name[name].get("properties"))
            u07.update({
                "export_count": len(exports),
                "cooked_class": asset.get("cooked_class"),
                "primary_export_index": asset.get("primary_export_index"),
                "exports_digest": exports_digest,
                "mapping_count": len(mappings),
                "mappings_digest": mappings_digest,
                "looksettings_0_props": ls0,
                "looksettings_1_props": ls1,
                "negate_0_props": neg0,
                "empty_modifiers": empty_modifiers,
                "mapping_chains": [
                    {"key": m["key"], "modifiers": m["modifiers"]} for m in mappings
                ],
            })
            if (len(exports) != 15 or asset.get("cooked_class") != "InputMappingContext"
                    or asset.get("primary_export_index") != 2):
                errors.append("u07_imc_identity")
            if exports_digest != "827e06decc4c0be432c49632f916515d31ea7ba35e1791992fd46cf03d031ac3":
                errors.append("u07_exports_digest")
            if len(mappings) != 15 or mappings_digest != "0cee87bed71e64ec21786e768fa48602cebbba4b7ed61ffcbbfbd23268ade50c":
                errors.append("u07_mappings_digest")
            if ls0 != [] or ls1 != [{"name": "Device", "type": "EnumProperty",
                                     "value": "EBCS_LookInputDevice::Gamepad"}]:
                errors.append("u07_looksettings_devices")
            if neg0 != [{"name": "bX", "type": "BoolProperty", "value": False},
                        {"name": "bZ", "type": "BoolProperty", "value": False}]:
                errors.append("u07_negate0_flags")
            if len(empty_modifiers) != 12 or len(by_name) != 15:
                errors.append("u07_empty_modifiers")
        facts["u07_input_modifiers"] = u07
    if probe_path.is_file():
        pj = json.loads(probe_path.read_text(encoding="utf-8"))
        pr = pj.get("result", {})
        probe_summary = {
            "schema": pj.get("schema"),
            "checks_total": pr.get("checks_total"),
            "checks_passed": pr.get("checks_passed"),
            "failed": pr.get("failed"),
            "by_kind": pr.get("by_kind"),
            "model_vectors": len(pj.get("model_vectors", [])),
            "configured_test_only": sorted(
                v["id"] for v in pj.get("model_vectors", []) if v.get("configured_test_only")),
        }
        facts.setdefault("u07_input_modifiers", {})["probe"] = probe_summary
        if (probe_summary["checks_total"] != 174 or probe_summary["checks_passed"] != 174
                or probe_summary["failed"] != [] or probe_summary["model_vectors"] != 30
                or probe_summary["configured_test_only"] != [
                    "imc_rightstick_configured_testonly", "look_mouse_configured_testonly"]):
            errors.append("u07_probe_summary")
    else:
        errors.append("missing:analysis/rev/p16_agent52_input_modifier_probe.json")

    if loc_path.is_file():
        lj = json.loads(loc_path.read_text(encoding="utf-8"))
        loc_keys = {e.get("key") for e in lj.get("entries", [])}
        facts.setdefault("bar_talk_localization", {})["keys"] = len(loc_keys)
        if facts.get("bar_drink_talk"):
            script_keys = set()
            # re-collect exact dialogue keys for cross-check
            if scripts_path.is_file():
                sj = json.loads(scripts_path.read_text(encoding="utf-8"))
                bdt = next((a for a in sj.get("assets", []) if a["asset_path"].endswith("CS_Search_BarDrinkTalk")), None)
                if bdt:
                    for x in bdt["exports"]:
                        if x.get("class_name") == "BCS_ChobiCommand_Dialogue":
                            for prop in x.get("properties", []):
                                v = prop.get("value")
                                if isinstance(v, dict) and v.get("history_type") == "StringTableEntry" and v.get("key"):
                                    script_keys.add(v["key"])
            fact_bt = facts["bar_drink_talk"]
            fact_bt["dialogue_keys_unique"] = len(script_keys)
            fact_bt["localized_overlap"] = len(script_keys & loc_keys)
            if len(script_keys) != 200 or script_keys != loc_keys:
                errors.append("bar_talk_keys_vs_localization")

    return {"ok": not errors, "errors": errors, "pins": pins, "facts": facts}


# ---------------------------------------------------------------------------
# Vector generation
# ---------------------------------------------------------------------------

def _v(vid: str, u: str, rule: str, inp, expected) -> dict:
    return {"id": vid, "u": u, "rule": rule, "input": inp, "expected": expected}


def build_vectors() -> list[dict]:
    vs: list[dict] = []

    # U01
    for name, args, exp in [
        ("no_save", (False, 8, 1), False),
        ("level6", (True, 6, 1), False),
        ("level7_flag0", (True, 7, 0), False),
        ("level7_flag1", (True, 7, 1), True),
        ("level8_flag1", (True, 8, 1), True),
    ]:
        vs.append(_v("U01_can_resume_" + name, "U01", "can_resume_from_save", {"save": args[0], "save_plus_28": args[1], "save_plus_280": args[2]}, exp))
    vs.append(_v("U01_search_resumed_0", "U01", "search_resumed", {"sm_1f0": 0}, False))
    vs.append(_v("U01_search_resumed_1", "U01", "search_resumed", {"sm_1f0": 1}, True))

    # U02 RNG and draw primitives
    for seed in (0, 1, 0x13572468, 0xFFFFFFFF):
        new, frac = lcg_next(seed)
        vs.append(_v("U02_lcg_%08x" % seed, "U02", "lcg_next", {"seed": seed}, {"seed": new, "frac_bits": f32_bits(frac), "index_100": rng_index(seed, 100)[1]}))
    for p3 in (False, True):
        for mode in (0, 1, 2, 3):
            vs.append(_v("U02_mode_p3_%d_m%d" % (int(p3), mode), "U02", "mode_accepts", {"param3_nonzero": p3, "mode": mode}, mode_accepts(p3, mode)))
    vs.append(_v("U02_pass1_single_no_rng", "U02", "pass1_select_byte", {"seed": 0x13572468, "distinct": [5, 5]}, pass1_select_byte(0x13572468, [5, 5])))
    vs.append(_v("U02_pass1_multi_rng", "U02", "pass1_select_byte", {"seed": 0x13572468, "distinct": [5, 7, 9]}, pass1_select_byte(0x13572468, [5, 7, 9])))
    vs.append(_v("U02_pass1_empty", "U02", "pass1_select_byte", {"seed": 1, "distinct": []}, pass1_select_byte(1, [])))
    fy_inp = {"seed": 0x13572468, "items": ["A", "B", "C", "D"]}
    vs.append(_v("U02_fisher_yates", "U02", "fisher_yates_forward", fy_inp, fisher_yates_forward(**fy_inp)))
    cands = [{"id": "s1", "weight": 3, "group_key": 0}, {"id": "s2", "weight": 1, "group_key": 77}, {"id": "s3", "weight": 4, "group_key": 77}, {"id": "s4", "weight": 2, "group_key": 0}]
    vs.append(_v("U02_pick_grouped", "U02", "pick_grouped", {"seed": 0x13572468, "candidates": cands}, pick_grouped(0x13572468, cands)))
    single = [{"id": "g1", "weight": 5, "group_key": 0}]
    vs.append(_v("U02_pick_grouped_single_consumes_2", "U02", "pick_grouped", {"seed": 0x13572468, "candidates": single}, pick_grouped(0x13572468, single)))
    wc = [{"id": "w1", "weight": 10}, {"id": "w2", "weight": 20}, {"id": "w3", "weight": 5}]
    vs.append(_v("U02_pick_weighted", "U02", "pick_weighted", {"seed": 0x13572468, "candidates": wc}, pick_weighted(0x13572468, wc)))
    for cap, a, b in [(100, True, True), (0, True, True), (50, False, True), (50, True, False), (50, False, False)]:
        inp = {"seed": 0x13572468, "cap": cap, "a_nonempty": a, "b_nonempty": b}
        vs.append(_v("U02_slot_cap%d_a%d_b%d" % (cap, int(a), int(b)), "U02", "slot_choice", inp, slot_choice(**inp)))
    vs.append(_v("U02_record_encode", "U02", "draw_record_hex", {"spot_byte": 5, "spot_id": 0x1122334455667788}, draw_record_hex(5, 0x1122334455667788)))

    # U03 AppearOn default / pass1 semantics
    vs.append(_v("U03_omitted_appear_on_no_pass1_bytes", "U03", "pass1_select_byte", {"seed": 7, "distinct": []}, pass1_select_byte(7, [])))
    vs.append(_v("U03_lose_explicit_collected", "U03", "pass1_select_byte", {"seed": 7, "distinct": [2, 2]}, pass1_select_byte(7, [2, 2])))

    # U04 coin requirement / acquirable / eligibility
    for i, (base, mult) in enumerate([(50, None), (50, 1.5), (33, 1.5), (100, 1.25), (-5, 2.0), (INT_MAX, 2.0), (50, float("nan")), (50, float("inf")), (50, -1.0), (1, 0.5)]):
        exp = required_coin(base, mult)
        label = "fallback_none" if mult is None else ("nan" if isinstance(mult, float) and math.isnan(mult) else ("inf" if isinstance(mult, float) and math.isinf(mult) else str(mult)))
        vs.append(_v("U04_required_coin_%02d_%s" % (i, label.replace(".", "_").replace("-", "neg")), "U04", "required_coin", {"base": base, "mult": str(mult)}, exp))
    vs.append(_v("U04_elig_enabled_ok", "U04", "soul_eligibility", {"soul": {"id": "a", "enabled": True, "unique": False}, "ctx": {"acquired": {}, "level": 1, "phase": 0}}, True))
    vs.append(_v("U04_elig_disabled", "U04", "soul_eligibility", {"soul": {"id": "a", "enabled": False}, "ctx": {"acquired": {}, "level": 1, "phase": 0}}, False))
    vs.append(_v("U04_elig_nonunique_owned", "U04", "soul_eligibility", {"soul": {"id": "a", "unique": False}, "ctx": {"acquired": {"a": 1}, "level": 1, "phase": 0}}, False))
    vs.append(_v("U04_elig_unique_owned_ok", "U04", "soul_eligibility", {"soul": {"id": "a", "unique": True}, "ctx": {"acquired": {"a": 3}, "level": 1, "phase": 0}}, True))
    vs.append(_v("U04_elig_negative_owned_ok", "U04", "soul_eligibility", {"soul": {"id": "a", "unique": False}, "ctx": {"acquired": {"a": -3}, "level": 1, "phase": 0}}, True))
    vs.append(_v("U04_elig_req_souls", "U04", "soul_eligibility", {"soul": {"id": "a", "unique": True, "required_souls": ["r1", "r2"]}, "ctx": {"acquired": {"r1": 1, "r2": 1}, "level": 1, "phase": 0}}, True))
    vs.append(_v("U04_elig_req_souls_missing", "U04", "soul_eligibility", {"soul": {"id": "a", "unique": True, "required_souls": ["r1", "r2"]}, "ctx": {"acquired": {"r1": 1}, "level": 1, "phase": 0}}, False))
    vs.append(_v("U04_elig_stage_list_ok", "U04", "soul_eligibility", {"soul": {"id": "a", "unique": True, "min_level": 2, "allowed_levels": [2, 3], "min_phase": 4}, "ctx": {"acquired": {}, "level": 2, "phase": 4}}, True))
    vs.append(_v("U04_elig_stage_list_bad", "U04", "soul_eligibility", {"soul": {"id": "a", "unique": True, "allowed_levels": [2, 3]}, "ctx": {"acquired": {}, "level": 1, "phase": 0}}, False))
    vs.append(_v("U04_elig_final_flag_block", "U04", "soul_eligibility", {"soul": {"id": "a", "unique": True, "final_level_flag": 1}, "ctx": {"acquired": {}, "level": 3, "phase": 0, "has_final_level_flag": True}}, False))
    vs.append(_v("U04_elig_flag_satisfied", "U04", "soul_eligibility", {"soul": {"id": "a", "unique": True, "required_flag": True}, "ctx": {"acquired": {}, "level": 1, "phase": 0, "final_flag": True}}, True))

    # U02 AcquireSoul end-to-end vectors
    base_state = lambda: {"acquired": {}, "recent": [], "spawn": []}
    st = base_state(); st["acquired"] = {"other": 1}
    p = {"coins": 100, "rate": 1.5}
    soul = {"id": "s1", "enabled": True, "unique": False, "base_coin": 50}
    req = acquire_soul(st, soul, p)
    vs.append(_v("U02_acquire_success", "U02", "acquire_soul", {"state": {"acquired": {"other": 1}, "recent": [], "spawn": []}, "soul": soul, "progress": {"coins": 100, "rate": 1.5}}, {"result": req, "after": {"state": st, "progress": p}}))
    st2 = base_state(); p2 = {"coins": 10, "rate": 1.5}
    r2 = acquire_soul(st2, soul, p2)
    vs.append(_v("U02_acquire_insufficient", "U02", "acquire_soul", {"state": {"acquired": {}, "recent": [], "spawn": []}, "soul": soul, "progress": {"coins": 10, "rate": 1.5}}, {"result": r2, "after": {"state": st2, "progress": p2}}))
    st3 = base_state(); st3["acquired"] = {"s1": 2}; r3 = acquire_soul(st3, soul, {"coins": 100, "rate": 1.5})
    vs.append(_v("U02_acquire_nonunique_owned_reject", "U02", "acquire_soul", {"state": {"acquired": {"s1": 2}, "recent": [], "spawn": []}, "soul": soul, "progress": {"coins": 100, "rate": 1.5}}, {"result": r3, "after": {"state": st3, "progress": {"coins": 100, "rate": 1.5}}}))
    su = {"id": "u1", "enabled": True, "unique": True, "base_coin": 10}
    st4 = base_state(); st4["acquired"] = {"u1": 2}; st4["recent"] = ["a", "b", "c", "d", "e"]; p4 = {"coins": 10, "rate": 1.0}
    r4 = acquire_soul(st4, su, p4)
    vs.append(_v("U02_acquire_unique_exact_coins_recent_cap5", "U02", "acquire_soul", {"state": {"acquired": {"u1": 2}, "recent": ["a", "b", "c", "d", "e"], "spawn": []}, "soul": su, "progress": {"coins": 10, "rate": 1.0}}, {"result": r4, "after": {"state": st4, "progress": p4}}))
    st5 = base_state(); st5["acquired"] = {"n1": -3}; p5 = {"coins": 100, "rate": 1.0}
    sn = {"id": "n1", "enabled": True, "unique": False, "base_coin": 1}
    r5 = acquire_soul(st5, sn, p5)
    vs.append(_v("U02_acquire_negative_count_increments", "U02", "acquire_soul", {"state": {"acquired": {"n1": -3}, "recent": [], "spawn": []}, "soul": sn, "progress": {"coins": 100, "rate": 1.0}}, {"result": r5, "after": {"state": st5, "progress": p5}}))
    sg = {"id": "g1", "enabled": True, "unique": True, "base_coin": 0, "spawn_gate": {"f32": 1.0, "d4": 0, "d8": 0, "dc": 0, "d10": 0, "d30": 0}}
    st6 = base_state(); p6 = {"coins": 0, "rate": 1.0}; r6 = acquire_soul(st6, sg, p6)
    vs.append(_v("U02_acquire_gate_true_no_spawn_req0", "U02", "acquire_soul", {"state": {"acquired": {}, "recent": [], "spawn": []}, "soul": sg, "progress": {"coins": 0, "rate": 1.0}}, {"result": r6, "after": {"state": st6, "progress": p6}}))
    sg2 = {"id": "g2", "enabled": True, "unique": True, "base_coin": 0, "spawn_gate": {"f32": 1.5, "d4": 0, "d8": 0, "dc": 0, "d10": 0, "d30": 0}}
    st7 = base_state(); p7 = {"coins": 0, "rate": 1.0}; r7 = acquire_soul(st7, sg2, p7)
    vs.append(_v("U02_acquire_gate_false_spawn_append", "U02", "acquire_soul", {"state": {"acquired": {}, "recent": [], "spawn": []}, "soul": sg2, "progress": {"coins": 0, "rate": 1.0}}, {"result": r7, "after": {"state": st7, "progress": p7}}))

    # U05 rabbit
    vs.append(_v("U05_script_normal_memo", "U05", "rabbit_script_run", {"coin": 100, "challenge_mode": False, "has_memo": True, "already_memoed": False}, rabbit_script_run(100, False, True, False)))
    vs.append(_v("U05_script_challenge_no_memo", "U05", "rabbit_script_run", {"coin": 0, "challenge_mode": True, "has_memo": True, "already_memoed": False}, rabbit_script_run(0, True, True, False)))
    vs.append(_v("U05_script_no_memo", "U05", "rabbit_script_run", {"coin": 250, "challenge_mode": False, "has_memo": False, "already_memoed": True}, rabbit_script_run(250, False, False, True)))
    ent = [{"rabbit": 7, "flag_1c": 0, "value_4": 0x1234}, {"rabbit": 8, "flag_1c": 1, "value_4": 0x9999}]
    vs.append(_v("U05_has_memo_found", "U05", "rabbit_has_memo", {"entries": ent, "rabbit_key": 8}, rabbit_has_memo(ent, 8)))
    vs.append(_v("U05_has_memo_missing", "U05", "rabbit_has_memo", {"entries": ent, "rabbit_key": 9}, rabbit_has_memo(ent, 9)))

    # U06
    vs.append(_v("U06_propertyless_default", "U06", "propertyless_bool_default", {}, False))
    vs.append(_v("U06_set_fam_change_broadcast", "U06", "set_fam_in_room", {"prev": False, "new": True}, set_fam_in_room(False, True)))
    vs.append(_v("U06_set_fam_no_change", "U06", "set_fam_in_room", {"prev": True, "new": True}, set_fam_in_room(True, True)))
    vs.append(_v("U06_set_player_raw", "U06", "set_player_in_fam_room", {"new": False}, set_player_in_fam_room(False)))

    # U07 IMC_Search input modifiers (C01 closed; 28 chains + 2 action sums)
    u07_sw0 = {"kind": "SwizzleAxis", "order": 0}
    u07_neg_all = {"kind": "Negate", "x": True, "y": True, "z": True}
    u07_neg_y = {"kind": "Negate", "x": False, "y": True, "z": False}
    u07_dz = {"kind": "DeadZone"}
    u07_scalar1 = {"kind": "Scalar", "x": 1.0, "y": 1.0, "z": 1.0}
    u07_look_mouse = {"kind": "LookSettings", "device": 0}
    u07_look_pad = {"kind": "LookSettings", "device": 1}
    u07_cfg_table = [0.5, 1.0, 1.5, 2.0, 2.5, 3.0, 3.5, 4.0, 4.5, 5.0]
    u07_cfg_look = {
        "available": True,
        "mouse_values": u07_cfg_table,
        "gamepad_values": u07_cfg_table,
        "mouse_index": 10,
        "gamepad_index": 3,
        "mouse_invert": True,
        "gamepad_invert": False,
    }
    u07_chain_cases = [
        ("imc_W_tag2", [u07_sw0], (1.0, 0.0, 0.0, 2), None),
        ("imc_S_tag2", [u07_sw0, u07_neg_all], (1.0, 0.0, 0.25, 2), None),
        ("imc_A_tag2", [u07_neg_all], (1.0, 0.0, 0.25, 2), None),
        ("imc_D_tag2", [], (1.0, 0.0, 0.0, 2), None),
        ("imc_leftstick_default", [u07_dz, u07_scalar1], (0.5, -0.25, 0.0, 2), None),
        ("imc_rightstick_default", [u07_neg_y, u07_dz, u07_look_pad], (0.25, 0.5, 0.0, 2), None),
        ("imc_mouse_default", [u07_look_mouse], (3.0, -4.0, 0.5, 2), None),
        ("imc_E_tag0", [], (1.0, 2.0, 3.0, 0), None),
        ("look_mouse_configured_testonly", [u07_look_mouse], (2.0, -4.0, 6.0, 3), u07_cfg_look),
        ("imc_rightstick_configured_testonly", [u07_neg_y, u07_dz, u07_look_pad], (0.25, 0.5, 0.0, 2), u07_cfg_look),
        ("look_null_settings_tag2", [u07_look_mouse], (1.25, -2.5, 3.75, 2), {"available": False}),
        ("look_default_tag1", [u07_look_mouse], (1.5, -2.0, 3.0, 1), None),
        ("look_empty_index0", [u07_look_mouse], (1.0, 2.0, 3.0, 3), {"mouse_index": 0, "gamepad_index": 11}),
        ("negate_tag0_to_3", [u07_neg_y], (1.0, 2.0, 3.0, 0), None),
        ("scalar_tag0_copy", [{"kind": "Scalar", "x": 2.0, "y": 3.0, "z": 4.0}], (1.0, 2.0, 3.0, 0), None),
        ("scalar_tag2_scale", [{"kind": "Scalar", "x": 2.0, "y": 0.5, "z": -1.0}], (1.5, -4.0, 3.0, 2), None),
        ("swizzle_tag0_mask", [{"kind": "SwizzleAxis", "order": 1}], (1.0, 2.0, 3.0, 0), None),
        ("swizzle_tag2_mask", [{"kind": "SwizzleAxis", "order": 2}], (1.0, 2.0, 3.0, 2), None),
        ("swizzle_order3_tag3", [{"kind": "SwizzleAxis", "order": 3}], (1.0, 2.0, 3.0, 3), None),
        ("swizzle_order4_tag3", [{"kind": "SwizzleAxis", "order": 4}], (1.0, 2.0, 3.0, 3), None),
        ("swizzle_order5_identity", [{"kind": "SwizzleAxis", "order": 5}], (1.0, 2.0, 3.0, 3), None),
        ("deadzone_tag0_copy", [u07_dz], (1.0, 2.0, 3.0, 0), None),
        ("deadzone_tag1_radial", [u07_dz], (0.5, -0.25, 0.75, 1), None),
        ("deadzone_tag2_radial_inside", [u07_dz], (0.3, 0.4, 0.5, 2), None),
        ("deadzone_tag3_radial_unit", [u07_dz], (0.6, 0.8, 0.0, 3), None),
        ("deadzone_axial_type0", [{"kind": "DeadZone", "type": 0}], (0.5, -0.25, 1.5, 2), None),
        ("deadzone_unscaled_type2", [{"kind": "DeadZone", "type": 2}], (0.3, 0.4, 0.0, 2), None),
        ("deadzone_type3_passthrough", [{"kind": "DeadZone", "type": 3}], (1.0, 2.0, 3.0, 2), None),
    ]
    for vid, chain, raw, look in u07_chain_cases:
        inp = {"chain": chain, "raw": list(raw)}
        if look is not None:
            inp["look_settings"] = look
        if vid.endswith("_configured_testonly"):
            inp["configured_test_only"] = True
        vs.append(_v("U07_" + vid, "U07", "input_modifier_chain", inp,
                     input_modifier_chain(chain, raw, look)))
    u07_sum_cases = [
        ("combined_move_w_d_leftstick", [
            {"chain": [u07_sw0], "raw": [1.0, 0.0, 0.0, 2]},
            {"chain": [], "raw": [1.0, 0.0, 0.0, 2]},
            {"chain": [u07_dz, u07_scalar1], "raw": [0.5, -0.25, 0.0, 2]},
        ]),
        ("combined_look_mouse_rightstick", [
            {"chain": [u07_look_mouse], "raw": [3.0, -4.0, 0.5, 2]},
            {"chain": [u07_neg_y, u07_dz, u07_look_pad], "raw": [0.25, 0.5, 0.0, 2]},
        ]),
    ]
    for vid, comps in u07_sum_cases:
        inp = {"components": comps}
        vs.append(_v("U07_" + vid, "U07", "input_action_sum", inp,
                     input_action_sum(comps)))

    # U08
    for name, dx, dy, fwd, dis, exp in [
        ("disabled", 0, 0, (1, 0), True, True),
        ("ahead", 1, 0, (1, 0), False, True),
        ("behind", -1, 0, (1, 0), False, False),
        ("perpendicular", 0, 1, (1, 0), False, False),
        ("deadzone", 5e-5, -5e-5, (-1, 0), False, True),
        ("yaw_offset_forward", 0.70710678, 0.70710678, (0.70710678, 0.70710678), False, True),
        ("zero_forward", 1, 0, (0, 0), False, False),
    ]:
        inp = {"dx": dx, "dy": dy, "forward_xy": list(fwd), "disabled": dis}
        vs.append(_v("U08_front_" + name, "U08", "front_has_target", inp, front_has_target(dx, dy, fwd, dis)))
    for name, cls, req, ign, exp in [
        ("required_keeps", "Reward", ["Reward", "Rabbit"], [], False),
        ("ignored_wins", "Reward", ["Reward"], ["Reward"], True),
        ("no_match_required", "Other", ["Reward"], [], True),
        ("empty_required_keeps", "Other", [], [], False),
    ]:
        vs.append(_v("U08_actor_class_" + name, "U08", "actor_class_filter", {"class": cls, "required": req, "ignored": ign}, actor_class_filter(cls, req, ign)))
    vs.append(_v("U08_side_mismatch", "U08", "interact_side_filter", {"sub_210": 1, "obj_2e8": 0, "front": True}, interact_side_filter(1, 0, True)))
    vs.append(_v("U08_side_front_ok", "U08", "interact_side_filter", {"sub_210": 0, "obj_2e8": 0, "front": True}, interact_side_filter(0, 0, True)))
    vs.append(_v("U08_side_not_front_filtered", "U08", "interact_side_filter", {"sub_210": 0, "obj_2e8": 0, "front": False}, interact_side_filter(0, 0, False)))
    for name, ad, hits, ign_shape, exp_filter in [
        ("skip_flag", 2, ["nonshape"], True, False),
        ("miss_keep", 0, ["miss"], True, False),
        ("nonshape_occluded", 0, ["nonshape"], True, True),
        ("shape_then_miss_keep", 0, ["shape", "miss"], True, False),
        ("ignore_shape_off_occluded", 0, ["shape"], False, True),
        ("exhausted_32_keep", 0, ["shape"] * 33, True, False),
    ]:
        res = occluded_filter(ad, hits, ign_shape)
        vs.append(_v("U08_occluded_" + name, "U08", "occluded_filter", {"cand_ad": ad, "trace_hits": hits[:3] + (["..."] if len(hits) > 3 else []), "task_ignore_shape": ign_shape}, {"filter": res["filter"], "reason": res["reason"]}))
    sc = {"far": 100.0, "near": 25.0, "mid": 50.0}
    vs.append(_v("U08_sort_ascending", "U08", "sort_by_distance", {"scores": sc, "factor": 1.0, "existing": 0.0}, sort_by_distance(sc, 1.0, 0.0)))
    vs.append(_v("U08_sort_reverse_factor", "U08", "sort_by_distance", {"scores": sc, "factor": -1.0, "existing": 0.0}, sort_by_distance(sc, -1.0, 0.0)))
    vs.append(_v("U08_sort_zero_max", "U08", "sort_by_distance", {"scores": {"a": 0.0, "b": 0.0}, "factor": 1.0, "existing": 0.0}, sort_by_distance({"a": 0.0, "b": 0.0})))
    vs.append(_v("U08_sort_existing_additive", "U08", "sort_by_distance", {"scores": sc, "factor": 1.0, "existing": 0.5}, sort_by_distance(sc, 1.0, 0.5)))

    # U09 (cooked DA_MainGameRule: SearchAvailableCountDenominator=5, MaxSearchAvailableCount=4)
    for name, args, exp in [
        ("alcohol0", (0, 5, 4, None), on_update_alcohol(0, 5, 4, None)),
        ("alcohol5", (5, 5, 4, None), on_update_alcohol(5, 5, 4, None)),
        ("alcohol14", (14, 5, 4, None), on_update_alcohol(14, 5, 4, None)),
        ("alcohol15", (15, 5, 4, None), on_update_alcohol(15, 5, 4, None)),
        ("clamp_max_alcohol20", (20, 5, 4, None), on_update_alcohol(20, 5, 4, None)),
        ("negative_trunc", (-7, 5, 4, None), on_update_alcohol(-7, 5, 4, None)),
        ("change_broadcast", (14, 5, 4, 2), on_update_alcohol(14, 5, 4, 2)),
        ("same_no_broadcast", (14, 5, 4, 3), on_update_alcohol(14, 5, 4, 3)),
    ]:
        vs.append(_v("U09_alcohol_" + name, "U09", "on_update_alcohol", {"alcohol_current_124": args[0], "denominator_208": args[1], "max_204": args[2], "old": args[3]}, exp))
    vs.append(_v("U09_reduce_normal", "U09", "reduce_search_count", {"count": 3, "skip_flag": 0}, reduce_search_count(3, 0)))
    vs.append(_v("U09_reduce_skip_consumed", "U09", "reduce_search_count", {"count": 3, "skip_flag": 1}, reduce_search_count(3, 1)))
    vs.append(_v("U09_reduce_underflow_no_clamp", "U09", "reduce_search_count", {"count": 0, "skip_flag": 0}, reduce_search_count(0, 0)))
    vs.append(_v("U09_can_search_1", "U09", "is_can_search", {"count": 1}, True))
    vs.append(_v("U09_can_search_0", "U09", "is_can_search", {"count": 0}, False))
    vs.append(_v("U09_can_search_negative", "U09", "is_can_search", {"count": -1}, False))
    vs.append(_v("U09_force_end_positive", "U09", "force_end_search", {"count": 2}, force_end_search(2)))
    vs.append(_v("U09_force_end_zero", "U09", "force_end_search", {"count": 0}, force_end_search(0)))
    for v in (-3, 0, 2, 5, 9):
        vs.append(_v("U09_save_clamp_%d" % v, "U09", "save_search_count_clamp", {"sum": v}, save_search_count_clamp(v)))

    # U10 challenge
    l5 = {"max_level": 5, "records": {"5": {"enabled": True, "required_wins": 99}}}
    for name, coins, win, lvl, N, exp in [
        ("ok_5", 400, 0, 5, 5, True),
        ("ok_10", 800, 0, 5, 10, True),
        ("coins_short", 399, 0, 5, 5, False),
        ("win_limit_94", 500, 94, 5, 5, False),
        ("win_limit_93", 500, 93, 5, 5, True),
        ("win_limit_88_10", 900, 88, 5, 10, True),
        ("win_limit_89_10", 900, 89, 5, 10, False),
        ("not_last_level", 900, 0, 4, 5, False),
        ("unknown_count", 900, 0, 5, 7, False),
        ("zero_count", 900, 0, 5, 0, False),
    ]:
        pl = {"coins": coins, "win_count": win, "level": lvl}
        vs.append(_v("U10_can_advance_" + name, "U10", "can_advance_challenge", {"player": pl, "data": l5, "N": N}, can_advance_challenge(pl, l5, N)))
    def _advance_vector(name, player, data, n, cost_arg):
        pl = dict(player)
        res = advance_challenge_rounds(pl, data, n, cost_arg)
        vs.append(_v("U10_advance_" + name, "U10", "advance_challenge_rounds",
                     {"player": dict(player), "data": data, "N": n, "cost_arg": cost_arg},
                     {"result": res, "after": pl}))

    # AdvanceChallengeRounds 0x144e13590 inlines every gate before mutating;
    # these vectors pin each reject reason and the no-mutation guarantee.
    for name, cost_arg in [("ok", 400), ("wrong_cost", 500)]:
        _advance_vector(name, {"coins": 1000, "win_count": 5, "level": 5}, l5, 5, cost_arg)
    _advance_vector("no_data", {"coins": 1000, "win_count": 5, "level": 5}, None, 5, 400)
    _advance_vector("max_level_le_1", {"coins": 1000, "win_count": 0, "level": 1},
                    {"max_level": 1, "records": {"1": {"enabled": True, "required_wins": 99}}}, 5, 400)
    _advance_vector("not_max_level", {"coins": 1000, "win_count": 5, "level": 4}, l5, 5, 400)
    _advance_vector("record_missing", {"coins": 1000, "win_count": 5, "level": 5},
                    {"max_level": 5, "records": {}}, 5, 400)
    _advance_vector("disabled", {"coins": 1000, "win_count": 5, "level": 5},
                    {"max_level": 5, "records": {"5": {"enabled": False, "required_wins": 99}}}, 5, 400)
    _advance_vector("insufficient_coins", {"coins": 300, "win_count": 5, "level": 5}, l5, 5, 400)
    _advance_vector("exceeds_required_wins", {"coins": 1000, "win_count": 95, "level": 5}, l5, 5, 400)
    _advance_vector("boundary_required_wins", {"coins": 1000, "win_count": 93, "level": 5}, l5, 5, 400)
    _advance_vector("win_plus_one_nonpositive", {"coins": 1000, "win_count": -1, "level": 5}, l5, 5, 400)
    _advance_vector("nonpositive_rounds", {"coins": 1000, "win_count": 5, "level": 5},
                    {"max_level": 5, "records": {"5": {"enabled": True, "required_wins": 99,
                                                       "skip_options": {"0": 0}}}}, 0, 0)
    _advance_vector("negative_cost", {"coins": 1000, "win_count": 5, "level": 5},
                    {"max_level": 5, "records": {"5": {"enabled": True, "required_wins": 99,
                                                       "skip_options": {"5": -5}}}}, 5, -5)
    _advance_vector("required_wins_nonpositive", {"coins": 1000, "win_count": 5, "level": 5},
                    {"max_level": 5, "records": {"5": {"enabled": True, "required_wins": 0}}}, 5, 400)
    _advance_vector("missing_skip_negative_cost", {"coins": 1000, "win_count": 5, "level": 5}, l5, 7, -1)
    _advance_vector("integer_overflow_win_plus_one", {"coins": 1000, "win_count": 2147483647, "level": 5},
                    {"max_level": 5, "records": {"5": {"enabled": True, "required_wins": 2147483647}}}, 5, 400)

    # U11
    vs.append(_v("U11_endures_recall_true", "U11", "soul_endures_recall", {"current_keys": ["KEY_SILVER", "KEY_GODDESS_FRAGMENT"]}, True))
    vs.append(_v("U11_endures_recall_false", "U11", "soul_endures_recall", {"current_keys": ["KEY_SILVER", "KEY_GOLD"]}, False))
    esc = [
        {"resolved": True, "class_ok": True, "soul_key_34": 101},
        {"resolved": True, "class_ok": True, "soul_key_34": 202},
        {"resolved": True, "class_ok": True, "soul_key_34": 303},
    ]
    vs.append(_v("U11_escape_all_acquired", "U11", "has_escape_special_soul", {"souls": esc, "acquired": {"101": 1, "202": 2, "303": 1}}, True))
    vs.append(_v("U11_escape_partial", "U11", "has_escape_special_soul", {"souls": esc, "acquired": {"101": 1, "202": 2}}, False))
    esc_bad = [
        {"resolved": True, "class_ok": True, "soul_key_34": 101},
        {"resolved": False, "class_ok": True, "soul_key_34": 202},
    ]
    vs.append(_v("U11_escape_unresolved_entry", "U11", "has_escape_special_soul", {"souls": esc_bad, "acquired": {"101": 1, "202": 1}}, False))

    # U12 BP reward state machine
    for name, effects, spend, fired in [
        ("empty_effects", [], True, True),
        ("valid_spend_granted", [{"valid": True}], True, True),
        ("no_spend_rejected", [{"valid": True}], False, True),
        ("invalid_effect", [{"valid": False}], True, True),
        ("delegate_not_fired", [{"valid": True}], True, False),
    ]:
        inp = {"effects": effects, "spend_search_cost": spend, "delegate_fired": fired}
        vs.append(_v("U12_bp_reward_" + name, "U12", "bp_reward_interaction", inp, bp_reward_interaction(effects, spend, fired)))

    # U18 native reward vtable slots and effect-ended decision
    for (cls_name, slot), _addr in sorted(NATIVE_REWARD_SLOTS.items()):
        vs.append(_v("U18_slot_%s_%d" % (cls_name.lower(), slot), "U18", "native_reward_slot", {"effect_class": cls_name, "slot": slot}, native_reward_slot(cls_name, slot)))
    vs.append(_v("U18_slot_unmapped", "U18", "native_reward_slot", {"effect_class": "AddCoin", "slot": 111}, "unmapped"))
    for name, cnt, spend, ended in [
        ("empty_no_bind", 0, True, True),
        ("single_spend_granted", 1, True, True),
        ("single_no_spend_rejected", 1, False, True),
        ("multi_spend_granted", 2, True, True),
        ("pending_until_ended", 2, True, False),
    ]:
        vs.append(_v("U18_flow_" + name, "U18", "reward_effect_decision", {"effect_count": cnt, "spend_search_cost": spend, "all_ended": ended}, reward_effect_decision(cnt, spend, ended)))

    # U13 quantizer/speed
    for q in (-100, 50, 54, 55, 60, 105, 125, 130, 131, 999):
        vs.append(_v("U13_quantize_%d" % q, "U13", "quantize_search_speed", {"q": q, "min": 50, "max": 130, "interval": 10}, quantize_search_speed(q)))
    for base, pct in [(280, 50), (280, 60), (280, 90), (280, 100), (280, 130), (150, 60), (150, 90)]:
        res = search_speed(base, pct)
        vs.append(_v("U13_speed_%d_%d" % (base, pct), "U13", "search_speed", {"base": base, "pct": pct}, res))
    for base, raw_q in [(280, 50), (280, 60), (280, 105), (280, 125), (150, 55), (150, 999)]:
        q = quantize_search_speed(raw_q)
        res = search_speed(base, q)
        vs.append(_v("U13_speed_quantized_%d_%d" % (base, raw_q), "U13", "search_speed", {"base": base, "raw_percent": raw_q, "quantized_percent": q}, res))

    # U14 confirm finish search
    for name, args in [
        ("fam_in_room", (True, ["KEY_GOLD"], 2, False)),
        ("silver_l1", (False, ["KEY_SILVER"], 1, False)),
        ("gold_l2", (False, ["KEY_GOLD"], 2, False)),
        ("both_l3", (False, ["KEY_SILVER", "KEY_GOLD"], 3, False)),
        ("default_no_keys", (False, [], 1, False)),
        ("silver_l2_default", (False, ["KEY_SILVER"], 2, False)),
        ("demo_build_case0_unreachable", (False, ["KEY_GOLD"], 2, True)),
    ]:
        vs.append(_v("U14_confirm_" + name, "U14", "confirm_finish_search", {"fam_in_room": args[0], "keys": args[1], "level": args[2], "demo_build": args[3]}, confirm_finish_search(*args)))

    # U15 level advance
    levels = {
        1: {"enabled": True, "required_wins": 0, "required_keys": [{"active": True, "resolved_id": "KEY_SILVER"}], "lost_keys": []},
        2: {"enabled": True, "required_wins": 0, "required_keys": [{"active": True, "resolved_id": "KEY_GOLD"}], "lost_keys": []},
        3: {"enabled": True, "require_script_approval": True, "required_wins": 3, "required_keys": [{"active": True, "resolved_id": "KEY_GODDESS_FRAGMENT"}], "lost_keys": ["KEY_SILVER", "KEY_GOLD"]},
        4: {"enabled": True, "required_wins": 3, "required_keys": [], "lost_keys": []},
        5: {"enabled": True, "required_wins": 99, "required_keys": [], "lost_keys": []},
    }
    vs.append(_v("U15_round_add_cleared_lt_current", "U15", "round_start_add", {"cleared": 0, "current": 1}, round_start_add(0, 1)))
    vs.append(_v("U15_round_add_equal", "U15", "round_start_add", {"cleared": 1, "current": 1}, round_start_add(1, 1)))
    vs.append(_v("U15_gate_l1_silver", "U15", "advance_condition_met", {"rec": levels[1], "player": {"win_count": 0}, "soul": {"approved": False}, "add": 0, "owned": ["KEY_SILVER"]}, advance_condition_met(levels[1], {"win_count": 0}, {"approved": False}, 0, ["KEY_SILVER"])))
    vs.append(_v("U15_gate_l1_missing_silver", "U15", "advance_condition_met", {"rec": levels[1], "player": {"win_count": 0}, "soul": {"approved": False}, "add": 0, "owned": []}, advance_condition_met(levels[1], {"win_count": 0}, {"approved": False}, 0, [])))
    vs.append(_v("U15_gate_l3_needs_approval", "U15", "advance_condition_met", {"rec": levels[3], "player": {"win_count": 3}, "soul": {"approved": False}, "add": 0, "owned": ["KEY_GODDESS_FRAGMENT"]}, advance_condition_met(levels[3], {"win_count": 3}, {"approved": False}, 0, ["KEY_GODDESS_FRAGMENT"])))
    vs.append(_v("U15_gate_l3_approved_ok", "U15", "advance_condition_met", {"rec": levels[3], "player": {"win_count": 0}, "soul": {"approved": True}, "add": 0, "owned": ["KEY_GODDESS_FRAGMENT"]}, advance_condition_met(levels[3], {"win_count": 0}, {"approved": True}, 0, ["KEY_GODDESS_FRAGMENT"])))
    vs.append(_v("U15_gate_l4_needs_3_wins", "U15", "advance_condition_met", {"rec": levels[4], "player": {"win_count": 2}, "soul": {"approved": False}, "add": 1, "owned": []}, advance_condition_met(levels[4], {"win_count": 2}, {"approved": False}, 1, [])))
    p_l3 = {"level": 3, "win_count": 0}; s_l3 = {"approved": True}; owned = ["KEY_SILVER", "KEY_GOLD", "KEY_GODDESS_FRAGMENT"]
    r_adv = try_advance_game_level(p_l3, s_l3, levels, owned)
    vs.append(_v("U15_try_advance_l3_to_l4_strip_keys", "U15", "try_advance_game_level", {"player": {"level": 3, "win_count": 0}, "soul": {"approved": True}, "levels": levels, "owned": ["KEY_SILVER", "KEY_GOLD", "KEY_GODDESS_FRAGMENT"]}, {"result": r_adv, "after": {"player": p_l3, "soul": s_l3, "owned": owned}}))
    p_l1 = {"level": 1, "win_count": 0}; s_l1 = {"approved": True}; owned1 = ["KEY_SILVER"]
    r_adv1 = try_advance_game_level(p_l1, s_l1, levels, owned1)
    vs.append(_v("U15_try_advance_l1_clears_approval", "U15", "try_advance_game_level", {"player": {"level": 1, "win_count": 0}, "soul": {"approved": True}, "levels": levels, "owned": ["KEY_SILVER"]}, {"result": r_adv1, "after": {"player": p_l1, "soul": s_l1, "owned": owned1}}))
    p_lock = {"level": 3, "win_count": 0}; s_lock = {"approved": True, "lock_319": True}; owned_lock = ["KEY_SILVER", "KEY_GOLD"]
    r_lock = try_advance_game_level(p_lock, s_lock, levels, owned_lock)
    vs.append(_v("U15_try_advance_locked_clears_approval", "U15", "try_advance_game_level", {"player": {"level": 3, "win_count": 0}, "soul": {"approved": True, "lock_319": True}, "levels": levels, "owned": ["KEY_SILVER", "KEY_GOLD"]}, {"result": r_lock, "after": {"player": p_lock, "soul": s_lock, "owned": owned_lock}}))

    # U16 propertyless condition defaults (GameLevel, RemainLife, ChallengeBGMLevel)
    for kind in ("GameLevel", "RemainLife", "ChallengeBGMLevel"):
        for cur in (0, 1, 2):
            vs.append(_v("U16_%s_default_%d" % (kind.lower(), cur), "U16", "cond_default_compare", {"kind": kind, "current": cur}, cond_default_compare(cur)))
    vs.append(_v("U16_challengebgm_explicit_ge4_on4", "U16", "cond_default_compare", {"kind": "ChallengeBGMLevel", "current": 4, "op": 5, "value": 4}, cond_default_compare(4, 5, 4)))

    # U17 compare helper + ResultIndex condition (Op=0/Value=1 confirmed by ctor 0x14448f6f0)
    for op in range(7):
        for a, b in [(1, 1), (1, 2), (2, 1), (-1, 0)]:
            vs.append(_v("U17_compare_op%d_%d_%d" % (op, a, b), "U17", "compare_op", {"op": op, "a": a, "b": b}, compare_op(op, a, b)))
    vs.append(_v("U17_gamlevel_default_level1", "U17", "cond_game_level", {"current_level": 1}, cond_game_level(1)))
    vs.append(_v("U17_gamlevel_default_level2", "U17", "cond_game_level", {"current_level": 2}, cond_game_level(2)))
    vs.append(_v("U17_gamlevel_explicit_2_level2", "U17", "cond_game_level", {"current_level": 2, "op": 0, "value": 2}, cond_game_level(2, 0, 2)))
    vs.append(_v("U17_result_index_default_current1", "U17", "cond_result_index", {"current": 1}, cond_result_index(1)))
    vs.append(_v("U17_result_index_default_current2", "U17", "cond_result_index", {"current": 2}, cond_result_index(2)))
    vs.append(_v("U17_result_index_value2_current2", "U17", "cond_result_index", {"current": 2, "op": 0, "value": 2}, cond_result_index(2, 0, 2)))
    vs.append(_v("U17_result_index_value3_current2", "U17", "cond_result_index", {"current": 2, "op": 0, "value": 3}, cond_result_index(2, 0, 3)))

    # U19 / U20 key items
    defs = {"KEY_GODDESS_FRAGMENT": {"callbacks": [{"active": True, "id": "drink_0120"}, {"active": False, "id": "inactive"}]}, "KEY_SILVER": {"callbacks": []}}
    st = {"current": [], "ever": [], "has_helper": True}
    prog = {"challenge_mode": False}
    g1 = grant_key_item(dict(st), "KEY_GODDESS_FRAGMENT", defs, dict(prog))
    vs.append(_v("U19_grant_first", "U19", "grant_key_item", {"state": {"current": [], "ever": [], "has_helper": True}, "key": "KEY_GODDESS_FRAGMENT", "defs": defs, "progress": {"challenge_mode": False}}, g1))
    st2 = {"current": ["KEY_SILVER"], "ever": ["KEY_SILVER", "KEY_GODDESS_FRAGMENT"], "has_helper": True}
    g2 = grant_key_item(st2, "KEY_SILVER", defs, dict(prog))
    vs.append(_v("U19_grant_duplicate_returns_true_no_broadcast", "U19", "grant_key_item", {"state": {"current": ["KEY_SILVER"], "ever": ["KEY_SILVER", "KEY_GODDESS_FRAGMENT"], "has_helper": True}, "key": "KEY_SILVER", "defs": defs, "progress": {"challenge_mode": False}}, {"result": g2, "after": st2}))
    g3 = grant_key_item({"current": [], "ever": [], "has_helper": True}, "KEY_GOLD", defs, {"challenge_mode": False})
    vs.append(_v("U19_grant_challenge_gate", "U19", "grant_key_item", {"state": {"current": [], "ever": [], "has_helper": True}, "key": "KEY_GOLD", "defs": defs, "progress": {"challenge_mode": True}}, g3))
    g4 = grant_key_item({"current": [], "ever": [], "has_helper": True}, "KEY_UNKNOWN", defs, {"challenge_mode": False})
    vs.append(_v("U19_grant_unknown_key", "U19", "grant_key_item", {"state": {"current": [], "ever": [], "has_helper": True}, "key": "KEY_UNKNOWN", "defs": defs, "progress": {"challenge_mode": False}}, g4))
    entries = [
        {"key": "KEY_GODDESS_FRAGMENT", "resolved_item_id": 9, "soft_flag_80": 1},
        {"key": "KEY_GOLD", "resolved_item_id": 9, "soft_flag_80": 0},
        {"key": "KEY_SILVER", "resolved_item_id": 3, "soft_flag_80": 1},
        {"key": "KEY_DUP", "resolved_item_id": 9, "soft_flag_80": 1},
    ]
    grant_results = {"KEY_GODDESS_FRAGMENT": False, "KEY_DUP": True}
    calls = []
    nr = notify_fam_defeated_by_skill_item(9, entries, lambda k: (calls.append(k), grant_results.get(k, False))[1])
    vs.append(_v("U19_notify_match_or_accumulate_no_short_circuit", "U19", "notify_fam_defeated_by_skill_item", {"item_id": 9, "entries": entries, "grant_results": grant_results}, {"result": nr, "calls": calls}))
    vs.append(_v("U19_notify_zero_item_id", "U19", "notify_fam_defeated_by_skill_item", {"item_id": 0, "entries": entries, "grant_results": grant_results}, {"result": False, "calls": []}))
    ret_state = {"current": [], "ever": []}
    rr = return_key_item_on_current_win(ret_state, ["KEY_SILVER", "KEY_GOLD"], "KEY_SILVER", defs, {"challenge_mode": False}, {})
    vs.append(_v("U20_return_grant_and_queue", "U20", "return_key_item_on_current_win", {"state": {"current": [], "ever": []}, "return_list": ["KEY_SILVER", "KEY_GOLD"], "key": "KEY_SILVER"}, {"result": rr, "after": ret_state}))
    cur_state = {"current": ["KEY_SILVER"], "ever": ["KEY_SILVER"]}
    rr2 = return_key_item_on_current_win(cur_state, ["KEY_SILVER"], "KEY_SILVER", defs, {"challenge_mode": False}, {})
    vs.append(_v("U20_return_already_current", "U20", "return_key_item_on_current_win", {"state": {"current": ["KEY_SILVER"], "ever": ["KEY_SILVER"]}, "return_list": ["KEY_SILVER"], "key": "KEY_SILVER"}, rr2))
    vs.append(_v("U20_return_not_in_list", "U20", "return_key_item_on_current_win", {"state": {"current": [], "ever": []}, "return_list": ["KEY_GOLD"], "key": "KEY_SILVER"}, return_key_item_on_current_win({"current": [], "ever": []}, ["KEY_GOLD"], "KEY_SILVER", defs, {"challenge_mode": False}, {})))
    vs.append(_v("U20_key_items_return_on_win_true_current", "U20", "key_items_return_on_win", {"state": {"current": ["KEY_GOLD"], "queued_e8": []}, "return_list": ["KEY_GOLD"]}, True))
    vs.append(_v("U20_key_items_return_on_win_false", "U20", "key_items_return_on_win", {"state": {"current": ["KEY_SILVER"], "queued_e8": []}, "return_list": ["KEY_GOLD"]}, False))
    for cleared, current, wc in [(0, 1, 0), (1, 1, 2), (2, 1, 2), (0, 0, 3)]:
        vs.append(_v("U20_group_index_%d_%d_%d" % (cleared, current, wc), "U20", "return_key_group_index", {"cleared": cleared, "current": current, "win_count": wc}, return_key_group_index(cleared, current, wc)))

    # U21 bar talk switch
    states = [
        ("challenge_fam4_tip", {"challenge_mode": True, "fam_level": 4, "tips": ["LustSoul"]}, 0),
        ("challenge_fam4_notip", {"challenge_mode": True, "fam_level": 4, "tips": []}, 1),
        ("challenge_generic", {"challenge_mode": True, "fam_level": 2, "tips": []}, 2),
        ("level1", {"game_level": 1}, 3),
        ("level2", {"game_level": 2}, 4),
        ("level3_tip_ever", {"game_level": 3, "tips": ["Memo010"], "ever_keys": ["KEY_SILVER"]}, 5),
        ("level3_notip_ever", {"game_level": 3, "tips": [], "ever_keys": ["KEY_SILVER"]}, 6),
        ("level3_tip_noever", {"game_level": 3, "tips": ["Memo010"], "ever_keys": []}, 7),
        ("level3_none", {"game_level": 3, "tips": [], "ever_keys": []}, 8),
        ("level4_tip", {"game_level": 4, "tips": ["LustSoul"]}, 9),
        ("level4_notip", {"game_level": 4, "tips": []}, 10),
        ("default_level5", {"game_level": 5, "tips": ["LustSoul"]}, 11),
        ("default_empty", {}, 11),
    ]
    for name, state, exp in states:
        vs.append(_v("U21_bar_talk_" + name, "U21", "bar_talk_select", state, bar_talk_select(state)))

    return vs


# ---------------------------------------------------------------------------
# Document assembly and CLI
# ---------------------------------------------------------------------------

def build_document(root: Path) -> dict:
    evidence = validate_evidence(root)
    vectors = build_vectors()
    by_u: dict[str, int] = {}
    for v in vectors:
        by_u[v["u"]] = by_u.get(v["u"], 0) + 1
    doc = {
        "schema": SCHEMA,
        "generator": GENERATOR,
        "exe": {
            "size": EXE_SIZE,
            "sha256": EXE_SHA256,
            "image_base": hex(IMAGE_BASE),
            "label": "original/PUKEY_GODDESS_SHOT_TRICK/Binaries/Win64/PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe",
        },
        "evidence": evidence,
        "vector_count": len(vectors),
        "vectors_by_u": dict(sorted(by_u.items())),
        "vectors": vectors,
    }
    return doc


def dumps(doc: dict) -> str:
    return json.dumps(doc, ensure_ascii=False, indent=1, sort_keys=True) + "\n"


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--emit", action="store_true", help="write committed vectors JSON")
    ap.add_argument("--check", action="store_true", help="compare generated JSON to committed file")
    ap.add_argument("--json", action="store_true", help="print full JSON")
    ap.add_argument("--root", default=str(REPO_ROOT), help="repo root")
    args = ap.parse_args(argv)

    root = Path(args.root).resolve()
    doc = build_document(root)
    text = dumps(doc)
    ev = doc["evidence"]
    ok = ev["ok"]
    if args.emit:
        out = root / VECTORS_REL
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(text, encoding="utf-8", newline="\n")
        print("wrote %s (%d bytes, sha256 %s)" % (out, len(text.encode("utf-8")), hashlib.sha256(text.encode("utf-8")).hexdigest()))
    if args.check:
        p = root / VECTORS_REL
        if not p.is_file():
            print("CHECK FAIL: missing " + str(p))
            return 1
        actual = p.read_text(encoding="utf-8")
        if actual != text:
            print("CHECK FAIL: committed vectors JSON differs from generated output")
            return 1
        print("CHECK OK: %s sha256=%s" % (VECTORS_REL, hashlib.sha256(text.encode("utf-8")).hexdigest()))
    if not ok:
        print("EVIDENCE FAIL: " + "; ".join(ev["errors"]))
    for u in ("U01", "U02", "U03", "U04", "U05", "U06", "U07", "U08", "U09", "U10", "U11", "U12", "U13", "U14", "U15", "U16", "U17", "U18", "U19", "U20", "U21"):
        if u not in doc["vectors_by_u"]:
            print("MISSING VECTORS FOR " + u)
            ok = False
    if args.json:
        print(text, end="")
    else:
        print("evidence: %s pins=%d facts_groups=%d" % ("PASS" if ev["ok"] else "FAIL", len(ev["pins"]), len(ev["facts"])))
        print("vectors: %d total by_u=%s" % (doc["vector_count"], json.dumps(doc["vectors_by_u"], sort_keys=True)))
        print("RESULT: %s" % ("PASS" if ok else "FAIL"))
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
