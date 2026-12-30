#!/usr/bin/env python3
"""Deterministic reference model for p06 agent-44 slice (U11 + U20).

Recovered from the shipping UE5 executable
PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe (sha256 9c657b78...):
  U11: BCS_MainGameRuleDataAsset fields EscapeSpecialSouls (+0x238),
       CheckSkillItem (+0x1d0), SelfDestructTrick (+0x258),
       SelfDestructUseCount (+0x280); ChobiCondition_HasEscapeSpecialSoul
       0x144d91a70, ChobiCondition_SoulEnduresRecall 0x144d92950,
       and the two CheckSkillItem consumers 0x144dd2e50 / 0x144dd5ff0.
  U20: TryAdvanceGameLevelOnRoundStart 0x144e35b20,
       SoulAdvancePrereq 0x144e2e820, RemoveKeyItem 0x144e342a0,
       ReturnKeyItemOnCurrentWin 0x144e35a30, KeyItemsReturnOnWin 0x144e35d20,
       GatherReturnKeys 0x144e2b060, ExtractKeyId 0x144e34710,
       GrantKeyItem 0x144e2e240, SpitImpl 0x144e35de0 (partial boundary).

The model is pure Python and contains no game data beyond symbolic IDs
matching the cooked asset names in analysis/gameplay/extracted/data/.
All mutable state passed in is plain dict/list JSON-compatible data.
"""

from __future__ import annotations

import copy
import json
import math
import sys
from typing import Any, Dict, List, Optional

KEY_SILVER = "KEY_SILVER"
KEY_GOLD = "KEY_GOLD"
KEY_GODDESS_FRAGMENT = "KEY_GODDESS_FRAGMENT"
SPECIAL_GRANT_NOTIFY_KEYS = (KEY_SILVER, KEY_GOLD, KEY_GODDESS_FRAGMENT)

# Constants read directly from the executable.
F32_ONE = 1.0                  # 0x146926338 = 0x3f800000
F32_INV_32768 = 1.0 / 32768.0  # 0x146952cb4 = 0x38000100


# ---------------------------------------------------------------------------
# Small helpers
# ---------------------------------------------------------------------------

class ScriptedRng:
    """Deterministic replay of the two RNG entry points used by the code.

    rand_int: 0x141ea8830(ecx=lo, edx=hi) inclusive integer draw.
    rand15:   CRT rand() (IAT slot 0x1468f2e28) masked with 0x7fff.
    """

    def __init__(self, rand_int=None, rand15=None):
        self._rand_int = list(rand_int or [])
        self._rand15 = list(rand15 or [])
        self.calls = []

    def int(self, lo: int, hi: int) -> int:
        if not self._rand_int:
            raise RuntimeError("rand_int script exhausted")
        v = self._rand_int.pop(0)
        self.calls.append(["rand_int", lo, hi, v])
        if not (lo <= v <= hi):
            raise RuntimeError("scripted rand_int out of range")
        return v

    def rand15_draw(self) -> int:
        if not self._rand15:
            raise RuntimeError("rand15 script exhausted")
        v = self._rand15.pop(0)
        self.calls.append(["rand15", v])
        return v

    def unit(self) -> float:
        return (self.rand15_draw() & 0x7FFF) * F32_INV_32768


def _levels(rule: Optional[dict]) -> list:
    if not rule:
        return []
    lv = rule.get("levels")
    return lv if isinstance(lv, list) else []


def get_level(rule: Optional[dict], one_based_level: int) -> Optional[dict]:
    lv = _levels(rule)
    idx = one_based_level - 1
    if 0 <= idx < len(lv):
        return lv[idx]
    return None


def max_level(progress: Optional[dict], rule: Optional[dict]) -> int:
    """0x144e0b640: [progress+0x2d0] level table ? max(dword[table+0x120], 1) : 1.

    The model accepts an explicit `max_level_table` value on progress; when it
    is absent it falls back to len(rule["levels"]) (the table built from the
    cooked GameLevelDatas list).
    """
    if progress is None:
        return 1
    if "max_level_table" in progress:
        return max(int(progress["max_level_table"]), 1)
    n = 0
    if progress.get("has_rule", True) and rule is not None:
        n = len(_levels(rule))
    return max(n, 1)


def has_final_level_flag(progress: Optional[dict], rule: Optional[dict]) -> bool:
    """0x144e0c540 (demo stub 0x144480680 false): table && max > 1 && current == max."""
    if progress is None or not progress.get("has_rule", True):
        return False
    n = max_level(progress, rule)
    if n <= 1:
        return False
    return progress.get("current_level") == n


# ---------------------------------------------------------------------------
# Weak key-item entry resolution (shared by GatherReturnKeys / ExtractKeyId /
# SoulAdvancePrereq).  Entry layout observed in all three callers:
#   +0x00 weak object ptr handle, +0x08 raw object ptr; resolved object must be
#   a BCS_KeyItemDataAsset (class getter 0x144d053b0); KeyItemID at obj+0x2c.
# DemoBuild stub 0x144480680 is 32 C0 C3 CC (returns false as shipped).
# ---------------------------------------------------------------------------

def entry_key_id(entry: Optional[dict]) -> Optional[str]:
    if not entry:
        return None
    if not entry.get("raw_ptr", False):
        return None
    if entry.get("demo", False):
        return None
    if not entry.get("weak_resolves", False):
        return None
    if not entry.get("class_ok", False):
        return None
    kid = entry.get("key_id")
    return kid if kid else None


# ---------------------------------------------------------------------------
# U11: EscapeSpecialSouls / SoulEnduresRecall / CheckSkillItem
# ---------------------------------------------------------------------------

def has_escape_special_soul(rule: Optional[dict], soul: dict) -> bool:
    """0x144d91a70.

    Pass 1: every EscapeSpecialSouls element (stride 0x28, class
    BCS_SoulDataAsset via 0x144d063e0) must resolve and have nonzero SoulID at
    +0x34. Pass 2: re-resolve/class-check and require
    max(AcquiredSoulCounts[SoulID], 0) > 0 for ALL elements (0x144e2ea20).
    Empty list -> false. Count > 1 is not required.
    """
    if rule is None:
        return False
    entries = rule.get("escape_special_souls") or []
    if len(entries) == 0:
        return False
    counts = soul.get("acquired_soul_counts") or {}
    for e in entries:
        if not (e.get("resolved", False) and e.get("class_ok", False)):
            return False
        sid = e.get("soul_id")
        if not sid:
            return False
    for e in entries:
        if not (e.get("resolved", False) and e.get("class_ok", False)):
            return False
        count = counts.get(e["soul_id"], 0)
        if not (max(int(count), 0) > 0):
            return False
    return True


def has_key_item(soul: dict, key_id: Optional[str]) -> bool:
    """0x144e2e7e0: null id -> false; linear exact scan of owned keys +0xc8."""
    if not key_id:
        return False
    return key_id in (soul.get("owned_keys") or [])


def soul_endures_recall(rule: Optional[dict], soul: dict) -> bool:
    """0x144d92950: world+0x228 -> SoulSubsystem -> HasKeyItem(KEY_GODDESS_FRAGMENT).

    `rule` is unused by the native body (kept in signature for symmetry).
    """
    return has_key_item(soul, KEY_GODDESS_FRAGMENT)


def _resolve_check_skill_item_id(rule_check_id: Optional[int], override: Optional[dict]) -> int:
    """Weak override at this+0x4e8 (A) / +0x4f0 (B); else GameRule+0x1d0.

    Raw weak sibling (+0x4f0 / +0x4f8) decides whether the local override slot
    is active. Resolution is via 0x1414ae5b0, class getter 0x144cff420
    (BCS_SkillItemDataAsset), SkillItemID read at obj+0x34; default -1.
    """
    if override is not None and override.get("raw_present", False):
        if override.get("resolves", False) and override.get("class_ok", False):
            return override.get("id", -1)
        return -1
    if rule_check_id is None:
        return -1
    return int(rule_check_id)


def _filter_pred(c: dict) -> bool:
    """Candidate predicate shared by A (0x144dd310e/0x144dd3142) and
    B (0x144dd625f/0x144dd62a2): kept iff
      c != null && byte[c+0x130] == 0 && helper_0x144dd00d0(c) != 0.
    Both consumers stable-partition/compact the array keeping predicate-true
    entries (B run-compaction at 0x144dd62c0..0x144dd6300)."""
    return (bool(c.get("non_null", True))
            and int(c.get("byte130", 0)) == 0
            and bool(c.get("helper_true", False)))


def _survivors_after_filter(candidates: List[dict]) -> List[dict]:
    return [copy.deepcopy(c) for c in (candidates or []) if _filter_pred(c)]


def check_skill_item_consumer_a(
    candidates: List[dict],
    rule_check_id: Optional[int] = None,
    override: Optional[dict] = None,
    reroll_threshold: float = 0.0,
    rng: Optional[ScriptedRng] = None,
) -> dict:
    """0x144dd2e50 (2479 B) single-pick consumer with preferred-item reroll.

    - Prefers local override weak slot (+0x4e8/+0x4f0) else GameRule+0x1d0.
    - Keeps candidates with non-null && byte[obj+0x130]==0 &&
      0x144dd00d0(obj)!=0.  The optional `second_filter` flag models the
      sub-list boundary (0x144ded680 body not decoded): when any survivor has
      it set, the pick pool is restricted to those survivors (the broadcast
      "others" list still comes from all survivors).
    - Dedupes pick pool by SkillItemID preserving first occurrence.
    - Picks uniform index via 0x141ea8830(0, n-1).
    - If the picked ID equals CheckSkillItemID: reroll once with probability
      clamp(this+0x510, 0, 1) (>=1 rerolls without calling rand; <=0 keeps
      without calling rand; 0<t<1 draws rand()&0x7fff / 32768 and rerolls iff
      draw < t).
    - Other surviving candidates with ID != selected ID are broadcast via
      0x144df74b0 and pushed (weak refs) to this+0x518.
    """
    rng = rng or ScriptedRng()
    preferred = _resolve_check_skill_item_id(rule_check_id, override)
    survivors = _survivors_after_filter(candidates)
    if not survivors:
        return {"outcome": "empty_filtered", "selected": None, "others": [], "broadcast": False}

    filtered = [c for c in survivors if c.get("second_filter", False)]
    pool = filtered if filtered else survivors
    ids = []
    ptrs = []
    for c in pool:
        if c["id"] not in ids:
            ids.append(c["id"])
            ptrs.append(c["id"])
    idx = rng.int(0, len(ids) - 1)
    if preferred != -1 and ids[idx] == preferred:
        t = float(reroll_threshold)
        do_reroll = False
        if t >= F32_ONE:
            do_reroll = True
        elif t > 0.0:
            u = rng.unit()
            if u < t:
                do_reroll = True
        if do_reroll:
            idx = rng.int(0, len(ids) - 1)
    selected = ids[idx]
    others = [c["id"] for c in survivors if c["id"] != selected]
    broadcast = len(others) > 0
    return {
        "outcome": "selected",
        "selected": selected,
        "others": others,
        "broadcast": broadcast,
        "survivor_ids": [c["id"] for c in survivors],
        "pool_ids": ids,
    }


def check_skill_item_consumer_b(
    candidates: List[dict],
    rule_check_id: Optional[int] = None,
    override: Optional[dict] = None,
    prob_default: float = 0.0,
    prob_preferred: float = 0.25,
    rng: Optional[ScriptedRng] = None,
) -> dict:
    """0x144dd5ff0 (1683 B) per-candidate probabilistic filter + broadcast.

    - Prefers local override weak slot (+0x4f0/+0x4f8) else GameRule+0x1d0.
    - Keeps the same non-null && byte[+0x130]==0 && 0x144dd00d0(obj)!=0
      survivors.  Constructor 0x144dd5fc0 initialises this+0x518 = 0.25f
      (0x3e800000), hence prob_preferred default 0.25; +0x4e8 default comes
      from the constructor prologue and is passed as prob_default.
    - Each surviving candidate is included with probability p:
        p = this+0x518 if its ID == effective CheckSkillItemID,
            this+0x4e8 otherwise.
      p >= 1 -> include (no rand call); p <= 0 -> exclude (no rand call);
      else draw rand()&0x7fff / 32768 and include iff draw < p.
    - If the included list is empty and survivors exist, append one uniformly
      chosen survivor: idx = min(trunc(rand()&0x7fff/32768 * n), n-1).
    - Broadcasts the included list via 0x144df74b0 and pushes weak refs to
      this+0x520.
    """
    rng = rng or ScriptedRng()
    preferred = _resolve_check_skill_item_id(rule_check_id, override)
    survivors = _survivors_after_filter(candidates)
    if not survivors:
        return {"outcome": "empty_filtered", "selected_ids": [], "broadcast": False}

    chosen = []
    for c in survivors:
        if preferred != -1 and c["id"] == preferred:
            p = float(prob_preferred)
        else:
            p = float(prob_default)
        include = False
        if p >= F32_ONE:
            include = True
        elif p > 0.0:
            u = rng.unit()
            if u < p:
                include = True
        if include:
            chosen.append(c["id"])
    fallback = False
    if not chosen:
        fallback = True
        n = len(survivors)
        u = rng.unit()
        idx = int(math.trunc(u * n))
        if idx > n - 1:
            idx = n - 1
        if idx < 0:
            idx = 0
        chosen.append(survivors[idx]["id"])
    return {
        "outcome": "selected",
        "selected_ids": chosen,
        "fallback": fallback,
        "broadcast": True,
        "survivor_ids": [c["id"] for c in survivors],
    }


# ---------------------------------------------------------------------------
# U20: key item loss / return / spit timing
# ---------------------------------------------------------------------------

def gather_return_keys(progress: Optional[dict], soul: dict, rule: Optional[dict]) -> List[str]:
    """0x144e2b060.

    progress = get_progress(soul) (0x144e2dc40); null -> empty.
    level = level_data(progress, [progress+0x19c]) (0x144e0a880); null -> empty.
    target_round = [progress+0x274] + ([progress+0x270] < [progress+0x26c]).
    Iterate level+0x80 stages (stride 0x18, count +0x88): stage round at +0x0
    (dword) must equal target_round; each stage holds a weak-entry array
    (stride 0x28, ptr +0x8, count +0x10, cap +0x14). Resolve entries as
    BCS_KeyItemDataAsset, read KeyItemID at +0x2c, skip zero/invalid, dedupe
    preserving first occurrence.
    """
    if progress is None or rule is None:
        return []
    level = get_level(rule, progress.get("current_level", 0))
    if level is None:
        return []
    bonus = 1 if progress.get("cleared_round", 0) < progress.get("current_round", 0) else 0
    target = progress.get("current_level_win_count", 0) + bonus
    out: List[str] = []
    for stage in level.get("return_schedule", []) or []:
        if stage.get("round") != target:
            continue
        for entry in stage.get("entries", []) or []:
            kid = entry_key_id(entry)
            if kid and kid not in out:
                out.append(kid)
    return out


def remove_key_item(soul: dict, key_id: Optional[str]) -> int:
    """0x144e342a0 in-place two-pointer removal of ALL matching owned keys.

    Empty owned array -> 0. Preserves order of survivors; returns removed count.
    Caller broadcasts soul+0x58 only when removed > 0 (see
    remove_key_item_and_broadcast / TryAdvance).
    """
    owned = soul.get("owned_keys") or []
    if len(owned) == 0:
        return 0
    kept = [k for k in owned if k != key_id]
    removed = len(owned) - len(kept)
    soul["owned_keys"] = kept
    return removed


def remove_key_item_and_broadcast(soul: dict, key_id: Optional[str]) -> bool:
    """0x144e342a0 wrapper semantics: broadcast soul+0x58 iff removed > 0."""
    removed = remove_key_item(soul, key_id)
    if removed > 0:
        soul.setdefault("broadcasts", []).append("soul+0x58")
        return True
    return False


def lookup_key_data_asset(soul: dict, key_id: Optional[str]) -> Optional[dict]:
    """0x144e2cfd0: map soul+0x370 lookup (lazy rebuild flag +0x3c0/+0x3c1)."""
    if not key_id:
        return None
    assets = soul.get("key_items") or {}
    ent = assets.get(key_id)
    if not ent:
        return None
    if ent.get("exists", True) is False:
        return None
    return ent


def grant_key_item(
    progress: Optional[dict],
    soul: dict,
    key_id: Optional[str],
    rule: Optional[dict],
) -> bool:
    """0x144e2e240.

    1. progress = get_progress(soul); if progress && has_final_level_flag
       (0x144e0c540) -> false.
    2. asset = lookup key data asset (0x144e2cfd0); null -> false.
    3. If world/stat subsystem present and id is KEY_SILVER / KEY_GOLD /
       KEY_GODDESS_FRAGMENT -> 0x144dd9de0(stats, id, 1) (logged).
    4. Append to owned +0xc8 if absent; append to ever-acquired +0xd8 if absent.
    5. If progress present, loop asset+0x68/+0x70 (stride 0x28) resolving entries
       via 0x144e0c900 and call 0x144e136c0(progress, obj) (unlock drinks).
    6. Broadcast soul+0x58 iff owned OR ever list gained an entry.
    Returns true even if nothing was appended (duplicate grant).
    """
    if progress is not None and has_final_level_flag(progress, rule):
        return False
    asset = lookup_key_data_asset(soul, key_id)
    if asset is None:
        return False
    if key_id in SPECIAL_GRANT_NOTIFY_KEYS and soul.get("stats_available", True):
        soul.setdefault("special_key_notifications", []).append(key_id)
    new_owned = False
    owned = soul.setdefault("owned_keys", [])
    if key_id not in owned:
        owned.append(key_id)
        new_owned = True
    new_ever = False
    ever = soul.setdefault("ever_acquired_keys", [])
    if key_id not in ever:
        ever.append(key_id)
        new_ever = True
    if progress is not None:
        unlocked = soul.setdefault("unlocked_drinks", [])
        for drink in asset.get("unlock_drinks", []) or []:
            if drink:
                unlocked.append(drink)
    if new_owned or new_ever:
        soul.setdefault("broadcasts", []).append("soul+0x58")
    return True


def return_key_item_on_current_win(
    progress: Optional[dict],
    soul: dict,
    key_id: Optional[str],
    rule: Optional[dict],
) -> bool:
    """0x144e35a30.

    - null key id -> false (and GatherReturnKeys is not called).
    - Gather target return list (0x144e2b060); id not in list -> false.
    - Id already in owned +0xc8 -> true (no grant, nothing appended to +0xe8).
    - Otherwise call GrantKeyItem(0x144e2e240) and UNCONDITIONALLY append the
      id to soul+0xe8 (KeyItemsReturnedThisWin) and return true; the native
      caller ignores GrantKeyItem's return value (so a refused grant on the
      final level / missing asset still marks the key returned this win).
    """
    if not key_id:
        return False
    gathered = gather_return_keys(progress, soul, rule)
    if key_id not in gathered:
        return False
    owned = soul.get("owned_keys") or []
    if key_id in owned:
        return True
    grant_key_item(progress, soul, key_id, rule)
    soul.setdefault("returned_this_win", []).append(key_id)
    return True


def key_items_return_on_win(progress: Optional[dict], soul: dict, rule: Optional[dict]) -> bool:
    """0x144e35d20 (invoked by ChobiCondition 0x144d921a0).

    gather = GatherReturnKeys(...). Empty -> false.
    Returns true iff there exists an entry e in gather such that:
      - e is null (defensive branch observed; Gather never emits null), OR
      - e is NOT in owned +0xc8 (missing / needs return), OR
      - e IS in owned +0xc8 AND e is in returned_this_win +0xe8.
    Returns false when every gathered key is owned and none is in
    KeyItemsReturnedThisWin (+0xe8).
    """
    gathered = gather_return_keys(progress, soul, rule)
    if not gathered:
        return False
    owned = soul.get("owned_keys") or []
    returned = soul.get("returned_this_win") or []
    for key_id in gathered:
        if key_id is None:
            return True
        if key_id not in owned:
            return True
        if key_id in returned:
            return True
    return False


def key_item_spit_on_win_impl(soul: dict, collected_candidates_count: Optional[int] = None) -> bool:
    """0x144e35de0 SpitImpl guard (full Collector 0x144e2b260 not modeled).

    If soul+0x100 (KeyItemsSpitThisWin count at +0xf8) != 0 -> true.
    Otherwise result = (0x144e2b260(soul, &out, arg).count != 0).
    The collector body is deliberately left as an explicit input boundary;
    pass collected_candidates_count=None to simulate an unresolved provider.
    """
    if len(soul.get("spit_this_win") or []) != 0:
        return True
    if collected_candidates_count is None:
        raise NotImplementedError("0x144e2b260 collector body is an explicit blocker")
    return collected_candidates_count != 0


def soul_advance_prereq(
    progress: Optional[dict],
    soul: dict,
    rule: Optional[dict],
    add_wins: int = 0,
) -> bool:
    """0x144e2e820 (U15/U20 gate used by TryAdvance with add_wins=0).

    - progress null -> false.
    - level = level_data(progress, min(max_level, [progress+0x19c])), null ->
      false.
    - byte[level+0x90] must be nonzero.
    - If byte[level+0x91] != 0: require soul+0x31a approval and skip the
      win-count check. Else require [progress+0x274] + add_wins >=
      [level+0xa8].
    - Iterate level+0x98 required key entries (stride 0x28, count +0xa0):
      raw ptr (+0x8) null -> skip satisfied; otherwise entry must resolve to
      BCS_KeyItemDataAsset with nonzero KeyItemID (+0x2c) and that ID must be
      in owned keys +0xc8; any failure -> false. All pass -> true.
    """
    if progress is None or rule is None:
        return False
    mx = max_level(progress, rule)
    lvl_idx = min(mx, progress.get("current_level", 0))
    ld = get_level(rule, lvl_idx)
    if ld is None:
        return False
    if not ld.get("flag_90", False):
        return False
    if ld.get("flag_91", False):
        if not soul.get("approval_flag_31a", False):
            return False
    else:
        if progress.get("current_level_win_count", 0) + add_wins < ld.get("threshold_a8", 0):
            return False
    for entry in ld.get("required_keys", []) or []:
        if not entry.get("raw_ptr", False):
            continue
        if entry.get("demo", False):
            return False
        kid = entry_key_id(entry)
        if not kid:
            return False
        if kid not in (soul.get("owned_keys") or []):
            return False
    return True


def set_current_level(progress: dict, target_level: int, rule: Optional[dict]) -> bool:
    """0x144e12940: clamp to [1, max_level]; on change set +0x19c, zero +0x274,
    broadcast progress+0x120 {old,new}; first change (flag +0x41a==0) sets it
    and broadcasts progress+0xb0 {1}."""
    mx = max_level(progress, rule)
    new = min(max(int(target_level), 1), mx)
    old = progress.get("current_level", 1)
    if new == old:
        return False
    progress["current_level"] = new
    progress["current_level_win_count"] = 0
    progress.setdefault("broadcasts", []).append("progress+0x120")
    if not progress.get("flag_41a", False):
        progress["flag_41a"] = True
        progress.setdefault("broadcasts", []).append("progress+0xb0")
    return True


def try_advance_game_level_on_round_start(
    progress: Optional[dict],
    soul: dict,
    rule: Optional[dict],
) -> bool:
    """0x144e35b20.

    Exact order (all failure exits set byte[soul+0x31a]=0 and return false):
      1. byte[soul+0x319] != 0 -> fail.
      2. progress = get_progress(soul); null -> fail.
      3. current = [progress+0x19c]; max = 0x144e0b640(progress); if
         current >= max -> fail.
      4. if !SoulAdvancePrereq(soul, progress, 0) -> fail.
      5. SetCurrentLevel(progress, current+1); if [progress+0x19c] == current
         -> fail.
      6. level = level_data(progress, [progress+0x19c]); null -> SUCCESS.
      7. For each entry in level+0x70 (stride 0x28, count +0x78): out_id =
         ExtractKeyId(soul, entry) (class BCS_KeyItemDataAsset, KeyItemID
         +0x2c, 0 if invalid). If out_id != 0 && owned count [soul+0xd0] != 0:
         remove ALL occurrences of out_id from owned [soul+0xc8], store new
         count, and broadcast soul+0x58 iff removed > 0.
      8. Success: byte[soul+0x31a]=0; return true.
    """
    if soul.get("key_removal_flag_319", False):
        soul["approval_flag_31a"] = False
        return False
    if progress is None:
        soul["approval_flag_31a"] = False
        return False
    old_level = progress.get("current_level", 0)
    if old_level >= max_level(progress, rule):
        soul["approval_flag_31a"] = False
        return False
    if not soul_advance_prereq(progress, soul, rule, 0):
        soul["approval_flag_31a"] = False
        return False
    set_current_level(progress, old_level + 1, rule)
    new_level = progress.get("current_level", 0)
    if new_level == old_level:
        soul["approval_flag_31a"] = False
        return False
    ld = get_level(rule, new_level)
    if ld is not None:
        for entry in ld.get("strip_keys", []) or []:
            kid = entry_key_id(entry)
            if kid and (soul.get("owned_keys") or []):
                remove_key_item_and_broadcast(soul, kid)
    soul["approval_flag_31a"] = False
    return True


# ---------------------------------------------------------------------------
# Deterministic vector set (embedded in analysis/rev/p06_agent44_u11_u20.json)
# ---------------------------------------------------------------------------

def _weak_key(kid: str, **over) -> dict:
    e = {"raw_ptr": True, "demo": False, "weak_resolves": True, "class_ok": True, "key_id": kid}
    e.update(over)
    return e


def _level(**over) -> dict:
    lv = {
        "flag_90": True,
        "flag_91": False,
        "threshold_a8": 0,
        "strip_keys": [],
        "required_keys": [],
        "return_schedule": [],
    }
    lv.update(over)
    return lv


def _soul(**over) -> dict:
    s = {
        "owned_keys": [],
        "ever_acquired_keys": [],
        "returned_this_win": [],
        "spit_this_win": [],
        "acquired_soul_counts": {},
        "approval_flag_31a": False,
        "key_removal_flag_319": False,
        "broadcasts": [],
        "key_items": {},
    }
    s.update(over)
    return s


def _progress(**over) -> dict:
    p = {
        "current_level": 1,
        "current_round": 1,
        "cleared_round": 1,
        "current_level_win_count": 0,
        "has_rule": True,
        "flag_41a": False,
        "broadcasts": [],
    }
    p.update(over)
    return p


def generate_vectors() -> List[dict]:
    vectors: List[dict] = []

    def add(vid: str, group: str, inputs: Any, expected: Any, output: Any):
        vectors.append({
            "id": vid,
            "group": group,
            "input": inputs,
            "expected": expected,
            "actual": output,
            "pass": output == expected,
        })

    def esc(entries, counts):
        rule = {"escape_special_souls": entries}
        soul = {"acquired_soul_counts": counts}
        return has_escape_special_soul(rule, soul)

    ok_e = {"resolved": True, "class_ok": True, "soul_id": "S1"}
    add("u11_esc_empty", "u11_escape", {"entries": [], "counts": {}},
        False, esc([], {}))
    add("u11_esc_all_one", "u11_escape", {"entries": [ok_e], "counts": {"S1": 1}},
        True, esc([ok_e], {"S1": 1}))
    add("u11_esc_missing_count", "u11_escape", {"entries": [ok_e], "counts": {}},
        False, esc([ok_e], {}))
    add("u11_esc_zero_count", "u11_escape", {"entries": [ok_e], "counts": {"S1": 0}},
        False, esc([ok_e], {"S1": 0}))
    add("u11_esc_negative_count", "u11_escape", {"entries": [ok_e], "counts": {"S1": -2}},
        False, esc([ok_e], {"S1": -2}))
    add("u11_esc_count_gt1", "u11_escape", {"entries": [ok_e], "counts": {"S1": 3}},
        True, esc([ok_e], {"S1": 3}))
    add("u11_esc_zero_soul_id", "u11_escape",
        {"entries": [{"resolved": True, "class_ok": True, "soul_id": ""}], "counts": {}},
        False, esc([{"resolved": True, "class_ok": True, "soul_id": ""}], {}))
    add("u11_esc_bad_class", "u11_escape",
        {"entries": [{"resolved": True, "class_ok": False, "soul_id": "S1"}], "counts": {"S1": 1}},
        False, esc([{"resolved": True, "class_ok": False, "soul_id": "S1"}], {"S1": 1}))
    add("u11_esc_two_one_missing", "u11_escape",
        {"entries": [ok_e, {"resolved": True, "class_ok": True, "soul_id": "S2"}],
         "counts": {"S1": 1}},
        False, esc([ok_e, {"resolved": True, "class_ok": True, "soul_id": "S2"}], {"S1": 1}))
    add("u11_esc_two_all", "u11_escape",
        {"entries": [ok_e, {"resolved": True, "class_ok": True, "soul_id": "S2"}],
         "counts": {"S1": 1, "S2": 2}},
        True, esc([ok_e, {"resolved": True, "class_ok": True, "soul_id": "S2"}], {"S1": 1, "S2": 2}))

    add("u11_recall_present", "u11_recall", {"owned_keys": [KEY_GODDESS_FRAGMENT]},
        True, soul_endures_recall(None, _soul(owned_keys=[KEY_GODDESS_FRAGMENT])))
    add("u11_recall_absent_other_keys", "u11_recall", {"owned_keys": [KEY_GOLD]},
        False, soul_endures_recall(None, _soul(owned_keys=[KEY_GOLD])))
    add("u11_has_key_null", "u11_recall", {"key_id": None},
        False, has_key_item(_soul(owned_keys=[KEY_GOLD]), None))

    # --- CheckSkillItem consumer A ---
    cand = [
        {"id": 1, "byte130": 1, "helper_true": True},               # dropped: 0x130 != 0
        {"id": 2, "byte130": 0, "helper_true": True},               # kept
        {"id": 3, "byte130": 0, "helper_true": False},              # dropped: helper false
        {"id": 4, "non_null": False, "byte130": 0, "helper_true": True},  # dropped: null
        {"id": 5, "byte130": 0, "helper_true": True},               # kept
    ]
    out = check_skill_item_consumer_a(
        cand, rule_check_id=1, reroll_threshold=0.0,
        rng=ScriptedRng(rand_int=[0]))
    add("u11_checkA_filter_and_pick", "u11_check_skill",
        {"candidates": cand, "rule_check_id": 1, "reroll_threshold": 0.0, "rand_int": [0]},
        {"outcome": "selected", "selected": 2, "others": [5], "broadcast": True,
         "survivor_ids": [2, 5], "pool_ids": [2, 5]}, out)

    # preferred id 3 picked, threshold 0 -> no reroll, no rand15 call
    cand2 = [{"id": 2, "byte130": 0, "helper_true": True},
             {"id": 3, "byte130": 0, "helper_true": True}]
    out = check_skill_item_consumer_a(
        cand2, rule_check_id=3, reroll_threshold=0.0,
        rng=ScriptedRng(rand_int=[1], rand15=[1234]))
    add("u11_checkA_threshold_zero_no_reroll", "u11_check_skill",
        {"candidates": cand2, "rule_check_id": 3, "reroll_threshold": 0.0,
         "rand_int": [1], "rand15": [1234]},
        {"outcome": "selected", "selected": 3, "others": [2], "broadcast": True,
         "survivor_ids": [2, 3], "pool_ids": [2, 3]}, out)

    # preferred id 3 picked, threshold 0.5, rand15=0 -> u=0 < 0.5 -> reroll to index 0
    out = check_skill_item_consumer_a(
        cand2, rule_check_id=3, reroll_threshold=0.5,
        rng=ScriptedRng(rand_int=[1, 0], rand15=[0]))
    add("u11_checkA_threshold_half_reroll", "u11_check_skill",
        {"candidates": cand2, "rule_check_id": 3, "reroll_threshold": 0.5,
         "rand_int": [1, 0], "rand15": [0]},
        {"outcome": "selected", "selected": 2, "others": [3], "broadcast": True,
         "survivor_ids": [2, 3], "pool_ids": [2, 3]}, out)

    # threshold 0.5, rand15=16384 -> u=0.5 not < 0.5 -> keep
    out = check_skill_item_consumer_a(
        cand2, rule_check_id=3, reroll_threshold=0.5,
        rng=ScriptedRng(rand_int=[1], rand15=[16384]))
    add("u11_checkA_threshold_half_keep", "u11_check_skill",
        {"candidates": cand2, "rule_check_id": 3, "reroll_threshold": 0.5,
         "rand_int": [1], "rand15": [16384]},
        {"outcome": "selected", "selected": 3, "others": [2], "broadcast": True,
         "survivor_ids": [2, 3], "pool_ids": [2, 3]}, out)

    # threshold 1.0 -> unconditional reroll without rand15
    out = check_skill_item_consumer_a(
        cand2, rule_check_id=3, reroll_threshold=1.0,
        rng=ScriptedRng(rand_int=[1, 0]))
    add("u11_checkA_threshold_one_reroll", "u11_check_skill",
        {"candidates": cand2, "rule_check_id": 3, "reroll_threshold": 1.0, "rand_int": [1, 0]},
        {"outcome": "selected", "selected": 2, "others": [3], "broadcast": True,
         "survivor_ids": [2, 3], "pool_ids": [2, 3]}, out)

    # override weak present + resolves -> overrides rule_check_id (rule id 2, override 3)
    out = check_skill_item_consumer_a(
        cand2, rule_check_id=2,
        override={"raw_present": True, "resolves": True, "class_ok": True, "id": 3},
        reroll_threshold=0.0, rng=ScriptedRng(rand_int=[1]))
    add("u11_checkA_override_weak", "u11_check_skill",
        {"candidates": cand2, "rule_check_id": 2,
         "override": {"raw_present": True, "resolves": True, "class_ok": True, "id": 3},
         "reroll_threshold": 0.0, "rand_int": [1]},
        {"outcome": "selected", "selected": 3, "others": [2], "broadcast": True,
         "survivor_ids": [2, 3], "pool_ids": [2, 3]}, out)

    # override raw present but unresolved -> preferred = -1 (not fallback to rule)
    out = check_skill_item_consumer_a(
        cand2, rule_check_id=3,
        override={"raw_present": True, "resolves": False, "class_ok": False, "id": 3},
        reroll_threshold=1.0, rng=ScriptedRng(rand_int=[1]))
    add("u11_checkA_override_unresolved_no_reroll", "u11_check_skill",
        {"candidates": cand2, "rule_check_id": 3,
         "override": {"raw_present": True, "resolves": False, "class_ok": False, "id": 3},
         "reroll_threshold": 1.0, "rand_int": [1]},
        {"outcome": "selected", "selected": 3, "others": [2], "broadcast": True,
         "survivor_ids": [2, 3], "pool_ids": [2, 3]}, out)

    # second_filter nonempty restricts pool; others still from survivors
    cand3 = [
        {"id": 5, "byte130": 0, "helper_true": True, "second_filter": False},
        {"id": 6, "byte130": 0, "helper_true": True, "second_filter": True},
        {"id": 7, "byte130": 0, "helper_true": True, "second_filter": True},
    ]
    out = check_skill_item_consumer_a(
        cand3, rule_check_id=-1, reroll_threshold=0.0,
        rng=ScriptedRng(rand_int=[0]))
    add("u11_checkA_second_filter_pool", "u11_check_skill",
        {"candidates": cand3, "rule_check_id": -1, "reroll_threshold": 0.0,
         "rand_int": [0]},
        {"outcome": "selected", "selected": 6, "others": [5, 7], "broadcast": True,
         "survivor_ids": [5, 6, 7], "pool_ids": [6, 7]}, out)

    # empty after filter
    out = check_skill_item_consumer_a(
        [{"id": 1, "byte130": 1, "helper_true": True}], rule_check_id=-1,
        rng=ScriptedRng())
    add("u11_checkA_empty", "u11_check_skill",
        {"candidates": [{"id": 1, "byte130": 1, "helper_true": True}],
         "rule_check_id": -1},
        {"outcome": "empty_filtered", "selected": None, "others": [], "broadcast": False}, out)

    # --- CheckSkillItem consumer B ---
    # preferred id 3 gets p=1.0, id 2 gets p=0.5 with rand15=100 -> u<0.5 include
    out = check_skill_item_consumer_b(
        cand2, rule_check_id=3, prob_default=0.5, prob_preferred=1.0,
        rng=ScriptedRng(rand15=[100]))
    add("u11_checkB_prob_include", "u11_check_skill",
        {"candidates": cand2, "rule_check_id": 3, "prob_default": 0.5,
         "prob_preferred": 1.0, "rand15": [100]},
        {"outcome": "selected", "selected_ids": [2, 3], "fallback": False,
         "broadcast": True, "survivor_ids": [2, 3]}, out)

    # id 2 p=0.5 rand15=20000 -> u>=0.5 exclude; id 3 p=1 include
    out = check_skill_item_consumer_b(
        cand2, rule_check_id=3, prob_default=0.5, prob_preferred=1.0,
        rng=ScriptedRng(rand15=[20000]))
    add("u11_checkB_prob_exclude", "u11_check_skill",
        {"candidates": cand2, "rule_check_id": 3, "prob_default": 0.5,
         "prob_preferred": 1.0, "rand15": [20000]},
        {"outcome": "selected", "selected_ids": [3], "fallback": False,
         "broadcast": True, "survivor_ids": [2, 3]}, out)

    # all excluded p=0 -> fallback uniform: rand15=32767 -> u*n=1.9999 -> idx 1
    out = check_skill_item_consumer_b(
        cand2, rule_check_id=-1, prob_default=0.0, prob_preferred=0.0,
        rng=ScriptedRng(rand15=[32767]))
    add("u11_checkB_fallback_uniform", "u11_check_skill",
        {"candidates": cand2, "rule_check_id": -1, "prob_default": 0.0,
         "prob_preferred": 0.0, "rand15": [32767]},
        {"outcome": "selected", "selected_ids": [3], "fallback": True,
         "broadcast": True, "survivor_ids": [2, 3]}, out)

    out = check_skill_item_consumer_b([], rule_check_id=-1, rng=ScriptedRng())
    add("u11_checkB_empty", "u11_check_skill", {"candidates": [], "rule_check_id": -1},
        {"outcome": "empty_filtered", "selected_ids": [], "broadcast": False}, out)

    # --- U20 GatherReturnKeys ---
    schedule = [
        {"round": 1, "entries": [_weak_key("KEY_A"), _weak_key("KEY_A"), _weak_key("KEY_B")]},
        {"round": 2, "entries": [_weak_key("KEY_C")]},
    ]
    lv = _level(return_schedule=schedule)
    rule = {"levels": [lv]}
    p = _progress(current_level=1, current_round=5, cleared_round=4, current_level_win_count=1)
    add("u20_gather_win_plus_one", "u20_gather",
        {"progress": p, "schedule": schedule},
        ["KEY_C"], gather_return_keys(p, _soul(), rule))
    p = _progress(current_level=1, current_round=4, cleared_round=4, current_level_win_count=1)
    add("u20_gather_no_bonus", "u20_gather",
        {"progress": p, "schedule": schedule},
        ["KEY_A", "KEY_B"], gather_return_keys(p, _soul(), rule))
    p = _progress(current_level=1, current_round=5, cleared_round=4, current_level_win_count=0)
    add("u20_gather_target_one", "u20_gather",
        {"progress": p, "schedule": schedule},
        ["KEY_A", "KEY_B"], gather_return_keys(p, _soul(), rule))
    schedule_invalid = [
        {"round": 2, "entries": [
            _weak_key("KEY_X", demo=True),
            _weak_key("KEY_Y", class_ok=False),
            _weak_key("KEY_Z", raw_ptr=False),
            _weak_key("KEY_OK"),
        ]},
    ]
    rule_inv = {"levels": [_level(return_schedule=schedule_invalid)]}
    p = _progress(current_level=1, current_round=1, cleared_round=1, current_level_win_count=2)
    add("u20_gather_skip_invalid_dedupe", "u20_gather",
        {"progress": p, "schedule": schedule_invalid},
        ["KEY_OK"], gather_return_keys(p, _soul(), rule_inv))
    add("u20_gather_no_progress", "u20_gather", {"progress": None, "schedule": schedule},
        [], gather_return_keys(None, _soul(), rule))
    add("u20_gather_missing_level", "u20_gather",
        {"progress": {"current_level": 9}, "schedule": schedule},
        [], gather_return_keys({"current_level": 9}, _soul(), rule))

    # --- U20 RemoveKeyItem ---
    s = _soul(owned_keys=["A", "B", "A", "C", "A"])
    ok = remove_key_item_and_broadcast(s, "A")
    add("u20_remove_all_occurrences", "u20_remove",
        {"owned_keys": ["A", "B", "A", "C", "A"], "key_id": "A"},
        {"result": True, "owned_keys": ["B", "C"], "broadcasts": ["soul+0x58"]},
        {"result": ok, "owned_keys": s["owned_keys"], "broadcasts": s["broadcasts"]})
    s = _soul(owned_keys=["A", "B"])
    ok = remove_key_item_and_broadcast(s, "Z")
    add("u20_remove_absent", "u20_remove",
        {"owned_keys": ["A", "B"], "key_id": "Z"},
        {"result": False, "owned_keys": ["A", "B"], "broadcasts": []},
        {"result": ok, "owned_keys": s["owned_keys"], "broadcasts": s["broadcasts"]})
    s = _soul(owned_keys=[])
    ok = remove_key_item_and_broadcast(s, "A")
    add("u20_remove_empty", "u20_remove",
        {"owned_keys": [], "key_id": "A"},
        {"result": False, "owned_keys": [], "broadcasts": []},
        {"result": ok, "owned_keys": s["owned_keys"], "broadcasts": s["broadcasts"]})

    # --- U20 GrantKeyItem ---
    rules_two = {"levels": [_level(), _level()]}
    s = _soul(key_items={"KEY_GOLD": {"exists": True, "unlock_drinks": ["DRINK1"]}})
    p = _progress(current_level=1)
    res = grant_key_item(p, s, "KEY_GOLD", rules_two)
    add("u20_grant_new_key", "u20_grant", {"key": "KEY_GOLD", "level": 1},
        {"result": True, "owned_keys": ["KEY_GOLD"], "ever_acquired_keys": ["KEY_GOLD"],
         "unlocked_drinks": ["DRINK1"], "broadcasts": ["soul+0x58"],
         "special_key_notifications": ["KEY_GOLD"]},
        {"result": res, "owned_keys": s["owned_keys"],
         "ever_acquired_keys": s["ever_acquired_keys"],
         "unlocked_drinks": s["unlocked_drinks"], "broadcasts": s["broadcasts"],
         "special_key_notifications": s["special_key_notifications"]})
    # duplicate grant: no broadcast, no extra entries, still returns true
    res = grant_key_item(p, s, "KEY_GOLD", rules_two)
    add("u20_grant_duplicate", "u20_grant", {"key": "KEY_GOLD", "duplicate": True},
        {"result": True, "owned_keys": ["KEY_GOLD"], "ever_acquired_keys": ["KEY_GOLD"],
         "broadcasts": ["soul+0x58"], "unlocked_drinks": ["DRINK1", "DRINK1"]},
        {"result": res, "owned_keys": s["owned_keys"],
         "ever_acquired_keys": s["ever_acquired_keys"],
         "broadcasts": s["broadcasts"], "unlocked_drinks": s["unlocked_drinks"]})
    # final level (current == max > 1) refuses grant
    s = _soul(key_items={"KEY_GOLD": {"exists": True}})
    p = _progress(current_level=2)
    res = grant_key_item(p, s, "KEY_GOLD", rules_two)
    add("u20_grant_refused_final_level", "u20_grant",
        {"key": "KEY_GOLD", "level": 2, "levels": 2},
        {"result": False, "owned_keys": [], "broadcasts": []},
        {"result": res, "owned_keys": s["owned_keys"], "broadcasts": s["broadcasts"]})
    # single-level rule: final-flag requires >1 levels, so grant allowed
    s = _soul(key_items={"KEY_GOLD": {"exists": True}})
    p = _progress(current_level=1)
    res = grant_key_item(p, s, "KEY_GOLD", {"levels": [_level()]})
    add("u20_grant_single_level_allowed", "u20_grant", {"key": "KEY_GOLD", "levels": 1},
        {"result": True, "owned_keys": ["KEY_GOLD"]},
        {"result": res, "owned_keys": s["owned_keys"]})
    # missing key data asset -> false
    s = _soul(key_items={})
    res = grant_key_item(_progress(current_level=1), s, "KEY_GOLD", rules_two)
    add("u20_grant_missing_asset", "u20_grant", {"key": "KEY_GOLD", "asset": "missing"},
        {"result": False, "owned_keys": []}, {"result": res, "owned_keys": s["owned_keys"]})

    # --- U20 ReturnKeyItemOnCurrentWin / KeyItemsReturnOnWin ---
    sched2 = [{"round": 2, "entries": [_weak_key("KEY_GOLD")]}]
    # Three levels so level 2 is NOT the final level (0x144e0c540 refuses
    # GrantKeyItem when current level equals the last level of a >1-level rule).
    rule_ret = {"levels": [_level(), _level(return_schedule=sched2), _level()]}
    p = _progress(current_level=2, current_round=1, cleared_round=1,
                  current_level_win_count=1)  # no bonus -> target 1; need target 2
    p2 = _progress(current_level=2, current_round=2, cleared_round=1,
                   current_level_win_count=1)  # bonus 1 -> target 2
    s = _soul(key_items={"KEY_GOLD": {"exists": True}})
    res = return_key_item_on_current_win(p2, s, "KEY_GOLD", rule_ret)
    add("u20_return_grant_and_mark", "u20_return",
        {"progress": {"current_level": 2, "current_round": 2, "cleared_round": 1,
                      "current_level_win_count": 1}, "key": "KEY_GOLD",
         "owned": [], "asset": "present"},
        {"result": True, "owned_keys": ["KEY_GOLD"], "returned_this_win": ["KEY_GOLD"],
         "broadcasts": ["soul+0x58"]},
        {"result": res, "owned_keys": s["owned_keys"],
         "returned_this_win": s["returned_this_win"], "broadcasts": s["broadcasts"]})
    # not in gather -> false
    s = _soul(key_items={"KEY_GOLD": {"exists": True}})
    res = return_key_item_on_current_win(p, s, "KEY_GOLD", rule_ret)
    add("u20_return_not_in_gather", "u20_return",
        {"progress": {"current_level": 2, "current_round": 1, "cleared_round": 1,
                      "current_level_win_count": 1}, "key": "KEY_GOLD"},
        {"result": False, "owned_keys": [], "returned_this_win": []},
        {"result": res, "owned_keys": s["owned_keys"],
         "returned_this_win": s["returned_this_win"]})
    # null key -> false, no gather
    s = _soul()
    res = return_key_item_on_current_win(p2, s, None, rule_ret)
    add("u20_return_null_key", "u20_return", {"key": None},
        False, res)
    # already owned -> true, no +0xe8 append, no broadcast
    s = _soul(owned_keys=["KEY_GOLD"], key_items={"KEY_GOLD": {"exists": True}})
    res = return_key_item_on_current_win(p2, s, "KEY_GOLD", rule_ret)
    add("u20_return_already_owned", "u20_return",
        {"progress": {"current_level": 2, "current_round": 2, "cleared_round": 1,
                      "current_level_win_count": 1}, "key": "KEY_GOLD", "owned": ["KEY_GOLD"]},
        {"result": True, "owned_keys": ["KEY_GOLD"], "returned_this_win": [],
         "broadcasts": []},
        {"result": res, "owned_keys": s["owned_keys"],
         "returned_this_win": s["returned_this_win"], "broadcasts": s["broadcasts"]})
    # grant refused (final level) but caller still appends +0xe8 and returns true
    rule_final = {"levels": [_level(), _level(return_schedule=sched2)]}
    p_final = _progress(current_level=2, current_round=2, cleared_round=1,
                        current_level_win_count=1)  # level 2 == max 2 -> final flag
    s = _soul(key_items={"KEY_GOLD": {"exists": True}})
    res = return_key_item_on_current_win(p_final, s, "KEY_GOLD", rule_final)
    add("u20_return_grant_refused_still_marks", "u20_return",
        {"progress": {"current_level": 2, "current_round": 2, "cleared_round": 1,
                      "current_level_win_count": 1, "levels": 2},
         "key": "KEY_GOLD", "owned": [], "grant_refused": True},
        {"result": True, "owned_keys": [], "returned_this_win": ["KEY_GOLD"],
         "broadcasts": []},
        {"result": res, "owned_keys": s["owned_keys"],
         "returned_this_win": s["returned_this_win"], "broadcasts": s["broadcasts"]})

    # KeyItemsReturnOnWin predicate
    base_in = {"current_level": 2, "current_round": 2, "cleared_round": 1,
               "current_level_win_count": 1}
    p_ = _progress(current_level=2, current_round=2, cleared_round=1, current_level_win_count=1)
    add("u20_cond_return_unowned_true", "u20_cond_return",
        {"progress": base_in, "owned": [], "returned_this_win": []},
        True, key_items_return_on_win(p_, _soul(owned_keys=[]), rule_ret))
    add("u20_cond_return_owned_not_returned_false", "u20_cond_return",
        {"progress": base_in, "owned": ["KEY_GOLD"], "returned_this_win": []},
        False, key_items_return_on_win(p_, _soul(owned_keys=["KEY_GOLD"]), rule_ret))
    add("u20_cond_return_owned_returned_true", "u20_cond_return",
        {"progress": base_in, "owned": ["KEY_GOLD"], "returned_this_win": ["KEY_GOLD"]},
        True, key_items_return_on_win(
            p_, _soul(owned_keys=["KEY_GOLD"], returned_this_win=["KEY_GOLD"]), rule_ret))
    add("u20_cond_return_empty_false", "u20_cond_return",
        {"progress": base_in, "gather": []},
        False, key_items_return_on_win(p_, _soul(), {"levels": [_level(), _level()]}))

    # --- U20 SoulAdvancePrereq and TryAdvance ---
    req_key = _weak_key("KEY_GOLD")
    lv_req = _level(flag_90=True, flag_91=False, threshold_a8=2, required_keys=[req_key])
    rule2 = {"levels": [_level(), lv_req]}
    p_ = _progress(current_level=2, current_level_win_count=1)
    add("u20_prereq_win_short", "u20_prereq",
        {"current_level": 2, "win_count": 1, "threshold": 2, "owned": ["KEY_GOLD"]},
        False, soul_advance_prereq(p_, _soul(owned_keys=["KEY_GOLD"]), rule2, 0))
    p_ = _progress(current_level=2, current_level_win_count=2)
    add("u20_prereq_missing_key", "u20_prereq",
        {"current_level": 2, "win_count": 2, "threshold": 2, "owned": []},
        False, soul_advance_prereq(p_, _soul(owned_keys=[]), rule2, 0))
    add("u20_prereq_ok", "u20_prereq",
        {"current_level": 2, "win_count": 2, "threshold": 2, "owned": ["KEY_GOLD"]},
        True, soul_advance_prereq(p_, _soul(owned_keys=["KEY_GOLD"]), rule2, 0))
    # flag_91 requires approval and skips win-count check
    lv_approve = _level(flag_90=True, flag_91=True, threshold_a8=99, required_keys=[])
    rule_ap = {"levels": [_level(), lv_approve]}
    p_ = _progress(current_level=2, current_level_win_count=0)
    add("u20_prereq_approval_required", "u20_prereq",
        {"flag_91": True, "approval": False, "win_count": 0},
        False, soul_advance_prereq(p_, _soul(approval_flag_31a=False), rule_ap, 0))
    add("u20_prereq_approval_ok", "u20_prereq",
        {"flag_91": True, "approval": True, "win_count": 0, "threshold": 99},
        True, soul_advance_prereq(p_, _soul(approval_flag_31a=True), rule_ap, 0))
    # flag_90 false always false
    rule_no90 = {"levels": [_level(), _level(flag_90=False)]}
    add("u20_prereq_flag91_false", "u20_prereq",
        {"flag_90": False},
        False, soul_advance_prereq(p_, _soul(approval_flag_31a=True), rule_no90, 0))
    # required entry raw null -> skipped satisfied; demo true -> false
    lv_null_req = _level(flag_90=True, flag_91=False, threshold_a8=0,
                         required_keys=[{"raw_ptr": False}, _weak_key("KEY_GOLD")])
    add("u20_prereq_null_entry_skipped", "u20_prereq",
        {"required": ["raw_null", "KEY_GOLD"], "owned": ["KEY_GOLD"]},
        True, soul_advance_prereq(_progress(current_level=1, current_level_win_count=0),
                                  _soul(owned_keys=["KEY_GOLD"]),
                                  {"levels": [lv_null_req]}, 0))
    lv_demo_req = _level(flag_90=True, flag_91=False, threshold_a8=0,
                         required_keys=[_weak_key("KEY_GOLD", demo=False),
                                        _weak_key("KEY_GOLD", key_id="")])
    add("u20_prereq_zero_key_id_false", "u20_prereq",
        {"required": ["KEY_GOLD", "zero_id"], "owned": ["KEY_GOLD"]},
        False, soul_advance_prereq(_progress(current_level=1, current_level_win_count=0),
                                   _soul(owned_keys=["KEY_GOLD"]),
                                   {"levels": [lv_demo_req]}, 0))

    # TryAdvance: success strips keys of NEW level and resets win count
    lv1 = _level(flag_90=True, flag_91=False, threshold_a8=0)
    lv2 = _level(flag_90=False, flag_91=False, threshold_a8=0,
                 strip_keys=[_weak_key("KEY_A"), _weak_key("KEY_B"), _weak_key("KEY_A")])
    rule_adv = {"levels": [lv1, lv2, _level()]}
    p_ = _progress(current_level=1, current_level_win_count=3, approval_flag_31a=True)
    s_ = _soul(owned_keys=["KEY_A", "KEY_X", "KEY_A", "KEY_B"], approval_flag_31a=True)
    res = try_advance_game_level_on_round_start(p_, s_, rule_adv)
    add("u20_advance_success_strip", "u20_advance",
        {"levels": 3, "current_level": 1, "win_count": 3,
         "owned": ["KEY_A", "KEY_X", "KEY_A", "KEY_B"], "approval": True,
         "new_level_strip": ["KEY_A", "KEY_B"]},
        {"result": True, "current_level": 2, "win_count": 0, "approval": False,
         "owned_keys": ["KEY_X"], "soul_broadcasts": ["soul+0x58", "soul+0x58"],
         "progress_broadcasts": ["progress+0x120", "progress+0xb0"]},
        {"result": res, "current_level": p_["current_level"],
         "win_count": p_["current_level_win_count"],
         "approval": s_["approval_flag_31a"], "owned_keys": s_["owned_keys"],
         "soul_broadcasts": s_["broadcasts"],
         "progress_broadcasts": p_["broadcasts"]})
    # flag 0x319 set -> skip and clear approval
    p_ = _progress(current_level=1, current_level_win_count=0)
    s_ = _soul(approval_flag_31a=True, key_removal_flag_319=True)
    res = try_advance_game_level_on_round_start(p_, s_, rule_adv)
    add("u20_advance_flag319_skip", "u20_advance",
        {"key_removal_flag_319": True, "approval": True},
        {"result": False, "current_level": 1, "approval": False, "progress_broadcasts": []},
        {"result": res, "current_level": p_["current_level"],
         "approval": s_["approval_flag_31a"], "progress_broadcasts": p_["broadcasts"]})
    # at max level -> fail, clear approval
    p_ = _progress(current_level=3, current_level_win_count=0)
    s_ = _soul(approval_flag_31a=True)
    res = try_advance_game_level_on_round_start(p_, s_, rule_adv)
    add("u20_advance_at_max", "u20_advance",
        {"levels": 3, "current_level": 3, "approval": True},
        {"result": False, "current_level": 3, "approval": False},
        {"result": res, "current_level": p_["current_level"],
         "approval": s_["approval_flag_31a"]})
    # prereq fails (flag_90 false on current level)
    p_ = _progress(current_level=1, current_level_win_count=0)
    s_ = _soul(approval_flag_31a=True)
    res = try_advance_game_level_on_round_start(p_, s_, {"levels": [_level(flag_90=False), _level()]})
    add("u20_advance_prereq_fail", "u20_advance",
        {"levels": 2, "current_level": 1, "level1_flag_90": False, "approval": True},
        {"result": False, "current_level": 1, "approval": False},
        {"result": res, "current_level": p_["current_level"],
         "approval": s_["approval_flag_31a"]})
    # new level data null (past GameLevelDatas array due to stale rule?) but max permits?
    # level_count=2, current_level=1 -> new level 2 exists. To exercise null-level success
    # branch we use a rule whose levels list has len 2 but get_level returns None impossible;
    # instead test null progress path.
    s_ = _soul(approval_flag_31a=True)
    res = try_advance_game_level_on_round_start(None, s_, rule_adv)
    add("u20_advance_no_progress", "u20_advance",
        {"progress": None, "approval": True},
        {"result": False, "approval": False}, {"result": res, "approval": s_["approval_flag_31a"]})
    # no owned keys -> strip loop skipped, success, no soul broadcast
    lv2_nokeys = _level(strip_keys=[_weak_key("KEY_A")])
    p_ = _progress(current_level=1, current_level_win_count=0)
    s_ = _soul(owned_keys=[], approval_flag_31a=True)
    res = try_advance_game_level_on_round_start(p_, s_, {"levels": [lv1, lv2_nokeys]})
    add("u20_advance_no_owned_keys_no_strip", "u20_advance",
        {"current_level": 1, "owned": [], "new_level_strip": ["KEY_A"]},
        {"result": True, "current_level": 2, "win_count": 0, "approval": False,
         "owned_keys": [], "soul_broadcasts": []},
        {"result": res, "current_level": p_["current_level"],
         "win_count": p_["current_level_win_count"], "approval": s_["approval_flag_31a"],
         "owned_keys": s_["owned_keys"], "soul_broadcasts": s_["broadcasts"]})
    # previous +0x31a approval cleared on success even if it was true
    # (already asserted above). Also index 0x41a broadcast only once across two advances.
    rule_3 = {"levels": [_level(), _level(), _level()]}
    p_ = _progress(current_level=1, current_level_win_count=0, flag_41a=False)
    s_ = _soul()
    r1 = try_advance_game_level_on_round_start(p_, s_, rule_3)
    s_["approval_flag_31a"] = True
    r2 = try_advance_game_level_on_round_start(p_, s_, rule_3)
    add("u20_advance_twice_flag41a_once", "u20_advance",
        {"levels": 3, "two_advances": True},
        {"results": [True, True], "current_level": 3, "flag_41a": True,
         "progress_broadcasts": ["progress+0x120", "progress+0xb0", "progress+0x120"]},
        {"results": [r1, r2], "current_level": p_["current_level"],
         "flag_41a": p_["flag_41a"], "progress_broadcasts": p_["broadcasts"]})

    # SpitImpl explicit boundary (only non-empty list / injected count)
    add("u20_spit_nonempty_list_true", "u20_spit",
        {"spit_this_win": ["KEY_A"]},
        True, key_item_spit_on_win_impl(_soul(spit_this_win=["KEY_A"])))
    add("u20_spit_empty_list_no_candidates", "u20_spit",
        {"spit_this_win": [], "collected_candidates_count": 0},
        False, key_item_spit_on_win_impl(_soul(spit_this_win=[]), 0))
    add("u20_spit_empty_list_candidates", "u20_spit",
        {"spit_this_win": [], "collected_candidates_count": 2},
        True, key_item_spit_on_win_impl(_soul(spit_this_win=[]), 2))

    return vectors


def vector_summary(vectors: Optional[List[dict]] = None) -> dict:
    vs = vectors if vectors is not None else generate_vectors()
    total = len(vs)
    passed = sum(1 for v in vs if v["pass"])
    return {"total": total, "passed": passed, "failed": total - passed,
            "groups": sorted(set(v["group"] for v in vs))}


def main(argv=None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    vs = generate_vectors()
    summary = vector_summary(vs)
    if "--json" in argv:
        print(json.dumps({"summary": summary, "vectors": vs}, indent=1, sort_keys=True))
    else:
        for v in vs:
            print(("PASS" if v["pass"] else "FAIL"), v["id"])
        print(json.dumps(summary, sort_keys=True))
    return 0 if summary["failed"] == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
