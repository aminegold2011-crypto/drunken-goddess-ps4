"""p15 / agent-8 helper probe: U16 residual slice.

U16 = "Search modes 4/5, SelfDestruct 0003, disabled rules 0005/0016".

This tool is a helper-owned addendum to the p04/p15 bar rules dossier
(docs/gameplay/bar_rules_recovered.md, unit U16).  It is pure standard-library
Python and performs three independent jobs:

1. ``--check`` / ``--emit`` (requires the original shipping exe, never
   committed): re-reads exact bytes at every VA cited by the U16 recovery
   (native functions, wide/ASCII FName strings, and FProperty records whose
   packed +0x30 qword encodes the BCS_MainGameRuleDataAsset field offsets),
   then optionally writes a deterministic evidence JSON.
2. ``--self-test`` / ``--check-evidence`` (offline, no exe): executes the
   recovered integer/boolean/control-flow models on the replayable vector
   suite stored in the evidence JSON and checks the committed evidence cannot
   drift from the embedded anchor table.
3. ``--check-data`` (offline): re-reads the repo's extracted cooked-data JSON
   (analysis/gameplay/extracted/...; derived metadata, not original game
   files) and verifies every U16 cooked-data claim (rule fields, disabled
   Fam-skill flags, SelfDestructTrick = DA_SkillItemV2_0003, localized text,
   TrickOveruse event-script reference).

Recovered native findings (see evidence JSON for full pseudocode):
  * Search modes 4/5 are not an enum: they are BCS_ChobiCommand_StartSearchMode
    event-script instances _4/_5 in CS_Battle_Win with default Win=true,
    EventScene=false.  Command impl 0x144d74b00 forwards cmd+0x98 (Win) to
    Start arg1 and cmd+0x99 (EventScene) to Start arg2 of
    0x144e200f0 (BCS_SearchModeSubsystem::Start).
  * Start 0x144e200f0 guards/handles EventScene (early +0xc8/+0x78=1), stores
    Win at +0x70, resolves context 0x144d49b10(0x142f07690(this)), stores weak
    world ctx[+0xb0] at +0x68, resets status via 0x144dab010(status,0,0) when
    Win==0 and +0x1f0==0, calls search count updater 0x144e20da0, filters
    status[+0xd0] weak entries, broadcasts FName "OnUpdateAlcohol"
    (0x14793ce00), tail-jumps vtable[+0x2f0].
  * Count updater 0x144e20da0 computes, with no zero-denominator guard,
    count = max(1, min(rule[+0x204], trunc_i32(status[+0x124] /
    rule[+0x208]) + 1)) and writes BOTH +0x74 (MaxSearchAvailableCount UI
    copy) and +0x78 (current search count); notifies +0x90/+0x80 on change.
  * GetMainGameRule 0x144e03a70 resolves holder[+0x38] through 0x144e03b00
    (class BCS_MainGameRuleDataAsset).
  * 0x144df2830 and 0x144df0120 implement the BCS_ChobiCondition_TrickOveruse
    self-destruct predicate: rule[+0x260] (SelfDestructTrick soft path first
    qword) != 0 AND status[+0x12c] (AlcoholMax) <= 0.  The *r9 == 1 / == 2
    branches in 0x144df0120 are dead because entry zeroes *r9 and its sole
    caller 0x144d92ae0 passes three distinct zeroed stack ints.
  * SelectRandomFamSkillItem 0x144df6270 resolves each candidate through
    0x144df2960 (class-checks BCS_FamSkillItemDataAsset via 0x144cfc2d0),
    then skips unless byte[item+0x30] != 0 (bIsEnabled); cooked data has
    bIsEnabled=false on DA_FamSkillItem_0005 / _0016 / _0010 (0010 is not in
    FamSkillItemDataAssets), so 0005/0016 can never be random candidates in
    the shipping data.
  * SelfDestructTrick cooked target is DA_SkillItemV2_0003 ("Cool Off",
    SkillItemID 3, 4 ranks, SkillScript CS_Trick_CoolDown, ReactionScript
    CS_Trick_CoolDown_Reaction, video T_PLAYER_ICEPICK_A).  SelfDestructUseCount
    (+0x280 = 3) has no native reader among the 24 direct GetMainGameRule
    callers scanned; likely Blueprint/UI-side (explicit unresolved gap).

Source of truth:
  C:/dgps4-cache/original/PUKEY_GODDESS_SHOT_TRICK/Binaries/Win64/
      PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe
  sha256 9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082

Usage:
  python tools/gameplay/p15_agent8_u16_probe.py --check
  python tools/gameplay/p15_agent8_u16_probe.py --emit
  python tools/gameplay/p15_agent8_u16_probe.py --self-test
  python tools/gameplay/p15_agent8_u16_probe.py --check-evidence
  python tools/gameplay/p15_agent8_u16_probe.py --check-data
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import struct
import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))
import p15_agent8_u16_anchors as anchors_mod  # noqa: E402

EXE_SHA256 = anchors_mod.EXE_SHA256
EXE_SIZE = anchors_mod.EXE_SIZE
IMAGE_BASE = anchors_mod.IMAGE_BASE
ANCHORS = anchors_mod.ANCHORS
RECORD_CHECKS = anchors_mod.RECORD_CHECKS

REPO_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_EXE = Path(
    r"C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64"
    r"\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe"
)
EVIDENCE_PATH = (
    REPO_ROOT / "analysis" / "gameplay" / "p15_agent8_u16_evidence.json"
)

INT32_MIN = -0x80000000
INT32_MAX = 0x7FFFFFFF

# Rule-field readers among the 24 direct callers of GetMainGameRule
# (0x144e03a70), scanned with capstone over merged .pdata chunks.  None reads
# rule+0x280 (SelfDestructUseCount).  This is static evidence only.
GET_MAIN_GAME_RULE_CALLERS = [
    "0x144d8876a", "0x144d91b23", "0x144d9255f", "0x144d92599",
    "0x144d92bb7", "0x144d92bdb", "0x144da066f", "0x144dd304a",
    "0x144dd6195", "0x144df0149", "0x144df28d9", "0x144df7f0d",
    "0x144df8175", "0x144df844d", "0x144dfbf76", "0x144dfc532",
    "0x144dfc69b", "0x144dfce2a", "0x144e00e68", "0x144e0c146",
    "0x144e16bae", "0x144e20e31", "0x144e62108", "0x144e69ce1",
]

# ---------------------------------------------------------------------------
# Cooked-data summary (from repo extracted derived metadata, not game files)
# ---------------------------------------------------------------------------
COOKED_SUMMARY: Dict[str, Any] = {
    "main_game_rule": {
        "asset": "/Game/Bacchus/Gameplay/MainGame/DA_MainGameRule",
        "class": "BCS_MainGameRuleDataAsset",
        "MaxSearchAvailableCount": 4,
        "SearchAvailableCountDenominator": 5,
        "SelfDestructTrick": "/Game/Bacchus/Gameplay/MainGame/SkillItem/DA_SkillItemV2_0003",
        "SelfDestructUseCount": 3,
        "FamRoomRetreatTrick": None,
        "FamRoomRetreatMinGameLevel": None,
        "CheckSkillItem": "/Game/Bacchus/Gameplay/MainGame/SkillItem/DA_SkillItemV2_0001",
        "FamSkillItemDataAssets_ids": [1, 2, 3, 4, 5, 6, 7, 8, 9, 11, 12, 13, 14, 15, 16, 17, 18, 19],
    },
    "fam_skills": {
        "asset_count": 19,
        "bIsEnabled_false_ids": [5, 10, 16],
        "DA_FamSkillItem_0005": {
            "bIsEnabled": False,
            "RequiredUnlockedSpecialDrinkCount": 1,
            "ItemName": {"table": "DA_LocalizeTextData_FamRule", "key": "SYS_01RUL_05_00"},
            "effect_class": "BCS_SkillEffect_ActivateDirectorAbility_Fam",
            "ability_asset": "/Game/Bacchus/Gameplay/MainGame/SkillItem/Skill/Ability/FamSkilllAbility/GA_FamSkillEffect_InfernoSeven",
            "ability_class": "GA_FamSkillEffect_InfernoSeven_C",
            "cdo_modifier": {"SpecialDrinkRateMultiplier": 2.0, "bIgnoreBaseDrinkMinRate": True},
        },
        "DA_FamSkillItem_0016": {
            "bIsEnabled": False,
            "CutInCategory": "EBCS_FamTrickCategory::Card",
            "ItemName": {"table": "DA_LocalizeTextData_FamRule", "key": "SYS_01RUL_16_00"},
            "effect_class": "BCS_SkillEffect_ActivateDirectorAbility_Fam",
            "ability_class": "BCS_FamSkillAbility_BlindShuffleTricks",
            "ability_native_module": "/Script/Bacchus",
        },
    },
    "self_destruct_trick": {
        "asset": "/Game/Bacchus/Gameplay/MainGame/SkillItem/DA_SkillItemV2_0003",
        "class": "BCS_SkillItemDataAsset",
        "SkillItemID": 3,
        "ItemName": {"table": "DA_LocalizeTextData_Trick", "key": "SYS_00TRK_03_00"},
        "Icon": "/Game/Bacchus/Art/Prop/Card/T_CARD_I_01_Cooldown_030_LEVEL1",
        "RandomDrawRate": 10,
        "HandCountDrawDecay": 0.7,
        "RequiredAlcohol": 2,
        "RankRequiredAlcohol": [2, 14, 26, 38],
        "SkillScript": "/Game/Bacchus/EventScript/Trick/CS_Trick_CoolDown",
        "ReactionScript": "/Game/Bacchus/EventScript/Trick/CS_Trick_CoolDown_Reaction",
        "SkillVideo": "/Game/Bacchus/Movie/Player/T_PLAYER_ICEPICK_A",
        "rank_effect_class_pairs": [
            ["BP_SkillEffect_AddAlcoholToPlayer_C", "BP_SkillEffect_AddAlcoholMax_C"],
            ["BP_SkillEffect_AddAlcoholToPlayer_C", "BP_SkillEffect_AddAlcoholMax_C"],
            ["BP_SkillEffect_AddAlcoholToPlayer_C", "BP_SkillEffect_AddAlcoholMax_C"],
            ["BP_SkillEffect_AddAlcoholToPlayer_C", "BP_SkillEffect_AddAlcoholMax_C"],
        ],
        "object_count": 8,
    },
    "localized_en": {
        "SYS_01RUL_05_00": "Inferno Seven",
        "SYS_01RUL_05_01": "House Special drinks are twice as likely to show up.",
        "SYS_01RUL_16_00": "Blind Shuffle",
        "SYS_01RUL_16_01": "Your usable Drunken Deception cards are turned face down and shuffled.",
        "SYS_00TRK_03_00": "Cool Off",
        "SYS_00TRK_03_01": "Use an ice pick to cool off.\nReduce your intoxication by 8. Reduce your max intoxication by 3",
    },
    "event_script_usage": {
        "condition_class": "BCS_ChobiCondition_TrickOveruse",
        "instance_name": "BCS_ChobiCondition_TrickOveruse_0",
        "references_in_decoded_scripts": 3,
        "script": "CS_Battle_Glass_Wait_Select",
    },
}


# ---------------------------------------------------------------------------
# Recovered models (pure Python; x86 int32/int64/float32 semantics emulated)
# ---------------------------------------------------------------------------
def s32(x: int) -> int:
    x &= 0xFFFFFFFF
    return x - 0x100000000 if x & 0x80000000 else x


def s64(x: int) -> int:
    x &= 0xFFFFFFFFFFFFFFFF
    return x - 0x10000000000000000 if x & 0x8000000000000000 else x


def f32(x: float) -> float:
    return struct.unpack("<f", struct.pack("<f", float(x)))[0]


class SearchCountDivideFault(Exception):
    """x86 #DE from idiv: denominator 0 or INT_MIN / -1 overflow."""


def trunc_div_i32(num: int, den: int) -> int:
    """Signed 32-bit idiv truncation toward zero (0x144e20e44 cdq/idiv)."""
    a = s32(num)
    b = s32(den)
    if b == 0:
        raise SearchCountDivideFault("divide by zero")
    if a == INT32_MIN and b == -1:
        raise SearchCountDivideFault("idiv overflow INT_MIN/-1")
    q = abs(a) // abs(b)
    if (a < 0) != (b < 0):
        q = -q
    return s32(q)


def search_count_update(
    *,
    alcohol_current: int,
    max_available: int,
    denominator: int,
    rule_present: bool = True,
    flag_1f2: bool = False,
    flag_213: bool = False,
    weak_world_valid: bool = True,
    status_present: bool = True,
    old_max: int = 0,
    old_current: int = 0,
) -> Dict[str, Any]:
    """0x144e20da0 refresh search counts.

    Guards: byte[this+0x1f2]!=0 or byte[this+0x213]!=0 -> return;
    IsValid(weak[this+0x68]) false -> return; Get(weak)[+0x340]==0 -> return;
    GetMainGameRule()==0 -> return.  Otherwise:
        eax = trunc_i32(status[+0x124] / rule[+0x208])   # idiv, no zero guard
        eax = eax + 1                                    # inc eax, int32 wrap
        ecx = rule[+0x204]
        if eax < ecx: ecx = eax                          # cmovl signed
        eax = 1
        if ecx > 1: eax = ecx                            # cmovg signed
        this[+0x74] = eax; this[+0x78] = eax
        if old_max != eax: notify(this+0x90, old_max, eax)   # 0x142302eb0
        if old_current != eax: notify(this+0x80, old_current, eax)
    """
    old_max = s32(old_max)
    old_current = s32(old_current)
    res: Dict[str, Any] = {
        "updated": False,
        "fault": None,
        "max_count": old_max,
        "current_count": old_current,
        "notify_max": None,
        "notify_current": None,
    }
    if flag_1f2 or flag_213:
        return res
    if (not weak_world_valid) or (not status_present):
        return res
    if not rule_present:
        return res
    num = s32(alcohol_current)
    den = s32(denominator)
    if den == 0 or (num == INT32_MIN and den == -1):
        # CPU faults before any write; memory keeps the old values in the model.
        res["fault"] = "DE"
        return res
    eax = s32(trunc_div_i32(num, den) + 1)  # inc eax wraps int32
    max_c = s32(max_available)
    ecx = eax if eax < max_c else max_c  # cmp eax, ecx ; cmovl ecx, eax
    final = ecx if ecx > 1 else 1  # mov eax,1 ; cmp ecx,eax ; cmovg eax,ecx
    res["updated"] = True
    res["max_count"] = final
    res["current_count"] = final
    if old_max != final:
        res["notify_max"] = [old_max, final]
    if old_current != final:
        res["notify_current"] = [old_current, final]
    return res


def trick_overuse_self_destruct_pending(
    *,
    subsystem_found: bool = True,
    map_entry_found: bool = True,
    holder_present: bool = True,
    status_present: bool = True,
    rule_present: bool = True,
    self_destruct_trick_configured: bool = True,
    alcohol_max: int = 0,
    guard_stub_returns: bool = False,
) -> bool:
    """0x144df2830 predicate (role inferred from sole TrickOveruse caller).

    Resolves subsystem via 0x14304a500 and map entry at subsystem+0x9e8 via
    0x142f072e0; reads rule[+0x260] (SelfDestructTrick FSoftObjectPtr first
    qword / path-name non-zero) and status holder[+0xb0]->[+0x340]->[+0x12c]
    (AlcoholMax).  Guard 0x144480680 is constant false.
    Returns true iff all resource checks pass, rule[+0x260]!=0 and
    alcohol_max <= 0 (signed jg fail).
    """
    if guard_stub_returns:
        return False
    if not (subsystem_found and map_entry_found):
        return False
    if not (holder_present and status_present):
        return False
    if not rule_present:
        return False
    if not self_destruct_trick_configured:
        return False
    return s32(alcohol_max) <= 0


def trick_overuse_condition_evaluate(
    *,
    condition_attached: bool = True,
    holder_present: bool = True,
    status_present: bool = True,
    rule_present: bool = True,
    self_destruct_trick_configured: bool = True,
    alcohol_max: int = 0,
    guard_stub_returns: bool = False,
) -> Dict[str, Any]:
    """BCS_ChobiCondition_TrickOveruse helper 0x144df0120 + caller 0x144d92ae0.

    Entry zeroes *r8 (aux) and *r9 (flag), resolves GetMainGameRule(), writes
    *rdx = status[+0x12c] if holder[+0xb0] and [+0x340] exist else 0, calls
    constant-false guard 0x144480680, then checks holder/status presence.
    The inner branches on *r9 == 1 (true) and *r9 == 2 (false) are dead in the
    real caller because 0x144d92ae0 passes three distinct zeroed stack ints
    (rsp+0x38/rsp+0x40/rsp+0x48) and the helper itself zeroes *r9 at entry.
    Effective predicate equals 0x144df2830.
    """
    out: Dict[str, Any] = {
        "attached": bool(condition_attached),
        "out_max": 0,
        "out_aux": 0,
        "out_flag": 0,
        "result": False,
    }
    if not condition_attached:
        return out
    # *r8 = 0, *r9 = 0 at entry; *rdx written from holder/status before guard.
    out_max = s32(alcohol_max) if (holder_present and status_present) else 0
    out["out_max"] = out_max
    if guard_stub_returns:
        return out
    if not (holder_present and status_present):
        return out
    # *r9 is always 0 here for the real caller (distinct zeroed stack ints).
    flag = out["out_flag"]
    if flag == 1:
        out["result"] = True
        return out
    if flag == 2:
        return out
    if rule_present and self_destruct_trick_configured and out_max <= 0:
        out["result"] = True
    return out


def fam_item_random_eligible(
    *,
    item_present: bool = True,
    weight: float = 1.0,
    enabled: bool = True,
    unlocked_ok: bool = True,
    required_fam_alcohol_percent: int = 0,
    fam_cur: int = 0,
    fam_max: int = 0,
    bypass_percent: bool = False,
) -> bool:
    """Subset of SelectRandomFamSkillItem 0x144df6270 candidate gating.

    Order: weight[+0x28] > 0 (comiss/jae skip); resolve 0x144df2960 (null ->
    skip); byte[item+0x30] != 0 (bIsEnabled gate at 0x144df6494); U02 gate
    0x144dcda50(item, unlocked, cur, max, bypass=0x144de6360(ctx,item)) ->
    skip if false.  (Chance product 0x144ded240*weight follows after this.)
    """
    if not item_present:
        return False
    if not (float(f32(weight)) > 0.0):
        return False
    if not enabled:
        return False
    if not unlocked_ok:
        return False
    if bypass_percent:
        return True
    pct = s32(required_fam_alcohol_percent)
    if pct <= 0:
        return True
    mx = s32(fam_max)
    if mx <= 0:
        return False
    return s64(s32(fam_cur)) * 100 >= s64(pct) * s64(mx)


@dataclass
class SearchStatusModel:
    alcohol_current: int = 0
    alcohol_prev: int = 0
    alcohol_max: int = 20
    alcohol_ratio: float = 0.0
    alcohol_state: int = 0
    entries: List[Dict[str, Any]] = field(default_factory=list)


@dataclass
class StartSearchState:
    flag_1f1: bool = False
    flag_1f0: bool = False
    win_flag: bool = False
    event_scene_flag: bool = False
    current_search: int = 0
    max_search: int = 0
    a2a0_object: bool = True
    a2a0_object_flag_41c: bool = False
    ctx_present: bool = True
    world_present: bool = True
    status: Optional[SearchStatusModel] = None
    notify_target_present: bool = True
    rule_present: bool = True
    max_available: int = 4
    denominator: int = 5
    counts_flag_1f2: bool = False
    counts_flag_213: bool = False


def start_search_mode(
    st: StartSearchState, win: bool, event_scene: bool
) -> Dict[str, Any]:
    """0x144e200f0 BCS_SearchModeSubsystem::Start(this=st, arg1=win, arg2=event_scene)."""
    events: List[str] = []
    win = bool(win)
    event_scene = bool(event_scene)
    early = False
    if st.flag_1f1 or event_scene:
        early = True
    else:
        st.flag_1f0 = False  # 0x144e20111
        events.append("clear:+0x1f0=0")
        if not st.a2a0_object:
            events.append("a2a0_null")
            early = True  # je 0x144e203ec
        else:
            st.a2a0_object_flag_41c = event_scene  # 0x144e2012e (+0x41c=bl)
            st.event_scene_flag = event_scene  # 0x144e20134 (+0xc8=bl)
            events.append("normal:+0x41c=0")
    if early:
        # 0x144e203ec: [rdi+0xc8]=bl; if bl!=0 { [rdi+0x78]=1; goto tail; }
        st.event_scene_flag = event_scene
        events.append(f"early:+0xc8={int(event_scene)}")
        if event_scene:
            st.current_search = 1
            events.append("early:+0x78=1")
            events.append("tail:vtable+0x2f0")
            return {
                "events": events,
                "count_update": None,
                "removed": [],
                "max_search": st.max_search,
                "current_search": st.current_search,
                "win_flag": st.win_flag,
                "event_scene_flag": st.event_scene_flag,
                "flag_1f0": st.flag_1f0,
                "flag_1f1": st.flag_1f1,
                "flag_41c": st.a2a0_object_flag_41c,
                "alcohol_current": st.status.alcohol_current if st.status else None,
                "alcohol_prev": st.status.alcohol_prev if st.status else None,
                "entries": [e.get("name") for e in st.status.entries] if st.status else [],
            }
    # 0x144e2013a: cmp [rdi+0x1f1],0 ; r15d=1 ; [rdi+0x70]=sil ; jne 0x144e201be
    st.win_flag = win
    events.append(f"at_2013a:+0x70={int(win)}")
    if st.flag_1f1:
        events.append("skip_notifications")
    else:
        if st.notify_target_present:
            events.append("notify:SEARCH_COUNT")
            if not win:
                events.append("notify:TOILET_SEARCH")
        else:
            events.append("notify_target_null")
    # 0x144e201be
    if not st.ctx_present:
        events.append("ctx_null")
        events.append("tail:vtable+0x2f0")
        return {
            "events": events,
            "count_update": None,
            "removed": [],
            "max_search": st.max_search,
            "current_search": st.current_search,
            "win_flag": st.win_flag,
            "event_scene_flag": st.event_scene_flag,
            "flag_1f0": st.flag_1f0,
            "flag_1f1": st.flag_1f1,
            "flag_41c": st.a2a0_object_flag_41c,
            "alcohol_current": st.status.alcohol_current if st.status else None,
            "alcohol_prev": st.status.alcohol_prev if st.status else None,
            "entries": [e.get("name") for e in st.status.entries] if st.status else [],
        }
    weak_valid = bool(st.world_present)  # weak ptr stored from ctx[+0xb0]
    events.append(f"store_weak_world(valid={int(weak_valid)})")
    status = st.status
    if (not win) and (not st.flag_1f0) and weak_valid and status is not None:
        # 0x144e2028e call 0x144dab010(status, new=0, keepPrev=0)
        status.alcohol_prev = status.alcohol_current
        status.alcohol_current = 0
        status.alcohol_prev = 0
        status.alcohol_ratio = 0.0
        status.alcohol_state = 0
        events.append("set_current_alcohol(0,keepPrev=False)")
    # 0x144e20296 call 0x144e20da0
    cur = status.alcohol_current if status is not None else 0
    count_result = search_count_update(
        alcohol_current=cur,
        max_available=st.max_available,
        denominator=st.denominator,
        rule_present=st.rule_present,
        flag_1f2=st.counts_flag_1f2,
        flag_213=st.counts_flag_213,
        weak_world_valid=weak_valid,
        status_present=status is not None,
        old_max=st.max_search,
        old_current=st.current_search,
    )
    st.max_search = count_result["max_count"]
    st.current_search = count_result["current_count"]
    events.append("refresh_search_counts")
    removed: List[Dict[str, Any]] = []
    if weak_valid and status is not None:
        keep: List[Dict[str, Any]] = []
        for idx, entry in enumerate(status.entries):
            name = entry.get("name", f"#{idx}")
            if entry.get("get_is_this"):
                removed.append({"name": name, "reason": "Get(entry)==this"})
            elif not entry.get("extra_nonzero"):
                removed.append({"name": name, "reason": "[entry+8]==0"})
            elif not entry.get("weak_valid"):
                removed.append({"name": name, "reason": "0x141504b00(entry,1)==0"})
            else:
                keep.append(entry)
        status.entries = keep
        events.append("filter_entries")
        events.append("broadcast:OnUpdateAlcohol")
    else:
        events.append("skip_filter_broadcast")
    events.append("tail:vtable+0x2f0")
    return {
        "events": events,
        "count_update": count_result,
        "removed": removed,
        "max_search": st.max_search,
        "current_search": st.current_search,
        "win_flag": st.win_flag,
        "event_scene_flag": st.event_scene_flag,
        "flag_1f0": st.flag_1f0,
        "flag_1f1": st.flag_1f1,
        "flag_41c": st.a2a0_object_flag_41c,
        "alcohol_current": status.alcohol_current if status else None,
        "alcohol_prev": status.alcohol_prev if status else None,
        "entries": [e.get("name") for e in status.entries] if status else [],
    }


# ---------------------------------------------------------------------------
# Model vector suite (deterministic, replayable offline)
# ---------------------------------------------------------------------------
def _default_status(entries: Optional[List[Dict[str, Any]]] = None) -> SearchStatusModel:
    if entries is None:
        entries = [
            {"name": "self", "get_is_this": True, "extra_nonzero": True, "weak_valid": True},
            {"name": "zero_extra", "get_is_this": False, "extra_nonzero": False, "weak_valid": True},
            {"name": "dead_weak", "get_is_this": False, "extra_nonzero": True, "weak_valid": False},
            {"name": "other_alive", "get_is_this": False, "extra_nonzero": True, "weak_valid": True},
        ]
    return SearchStatusModel(alcohol_current=14, alcohol_prev=14, alcohol_max=20, entries=list(entries))


def run_model_vectors() -> Dict[str, Any]:
    vectors: List[Dict[str, Any]] = []

    def add(vid: str, unit: str, inputs: Any, expected: Any, actual: Any) -> None:
        vectors.append(
            {
                "id": vid,
                "unit": unit,
                "inputs": inputs,
                "expected": expected,
                "actual": actual,
                "ok": actual == expected,
            }
        )

    # --- Search count updater 0x144e20da0 ---------------------------------
    sc_cases = [
        # id, alcohol, max_available, denom, kwargs, expected (without updated/fault defaults)
        ("sc_zero_cooked", 0, 4, 5, {}, (True, None, 1, 1, [0, 1], [0, 1])),
        ("sc_4_cooked", 4, 4, 5, {}, (True, None, 1, 1, [0, 1], [0, 1])),
        ("sc_5_cooked", 5, 4, 5, {}, (True, None, 2, 2, [0, 2], [0, 2])),
        ("sc_14_cooked", 14, 4, 5, {}, (True, None, 3, 3, [0, 3], [0, 3])),
        ("sc_15_cooked", 15, 4, 5, {}, (True, None, 4, 4, [0, 4], [0, 4])),
        ("sc_19_cooked", 19, 4, 5, {}, (True, None, 4, 4, [0, 4], [0, 4])),
        ("sc_20_cooked_clamp_max", 20, 4, 5, {}, (True, None, 4, 4, [0, 4], [0, 4])),
        ("sc_100_cooked_clamp_max", 100, 4, 5, {}, (True, None, 4, 4, [0, 4], [0, 4])),
        ("sc_neg1_trunc", -1, 4, 5, {}, (True, None, 1, 1, [0, 1], [0, 1])),
        ("sc_neg5_trunc", -5, 4, 5, {}, (True, None, 1, 1, [0, 1], [0, 1])),
        ("sc_neg25_trunc", -25, 4, 5, {}, (True, None, 1, 1, [0, 1], [0, 1])),
        ("sc_max_zero_floor1", 14, 0, 5, {}, (True, None, 1, 1, [0, 1], [0, 1])),
        ("sc_max_neg_floor1", 14, -3, 5, {}, (True, None, 1, 1, [0, 1], [0, 1])),
        ("sc_max_one", 100, 1, 5, {}, (True, None, 1, 1, [0, 1], [0, 1])),
        ("sc_neg_denom_trunc", 14, 4, -5, {}, (True, None, 1, 1, [0, 1], [0, 1])),
        ("sc_neg_denom_neg_result", 6, 4, -2, {}, (True, None, 1, 1, [0, 1], [0, 1])),
        ("sc_denom_zero_fault", 14, 4, 0, {}, (False, "DE", 0, 0, None, None)),
        ("sc_idiv_overflow_fault", INT32_MIN, 4, -1, {}, (False, "DE", 0, 0, None, None)),
        ("sc_inc_wrap_intmax", INT32_MAX, 4, 1, {}, (True, None, 1, 1, [0, 1], [0, 1])),
        ("sc_flag_1f2_early", 14, 4, 0, {"flag_1f2": True}, (False, None, 0, 0, None, None)),
        ("sc_flag_213_early", 14, 4, 0, {"flag_213": True}, (False, None, 0, 0, None, None)),
        ("sc_weak_invalid_early", 14, 4, 0, {"weak_world_valid": False}, (False, None, 0, 0, None, None)),
        ("sc_status_missing_early", 14, 4, 0, {"status_present": False}, (False, None, 0, 0, None, None)),
        ("sc_rule_null_no_fault", 14, 4, 0, {"rule_present": False}, (False, None, 0, 0, None, None)),
        ("sc_old_max_same_cur_diff", 14, 4, 5, {"old_max": 3, "old_current": 0}, (True, None, 3, 3, None, [0, 3])),
        ("sc_old_both_same_no_notify", 14, 4, 5, {"old_max": 3, "old_current": 3}, (True, None, 3, 3, None, None)),
    ]
    for vid, alc, mx, den, kw, exp in sc_cases:
        old_max = kw.get("old_max", 0)
        old_cur = kw.get("old_current", 0)
        r = search_count_update(
            alcohol_current=alc, max_available=mx, denominator=den, **kw
        )
        actual = (r["updated"], r["fault"], r["max_count"], r["current_count"], r["notify_max"], r["notify_current"])
        add(
            vid,
            "search_count_update",
            {"alcohol_current": alc, "max_available": mx, "denominator": den, "old_max": old_max, "old_current": old_cur, **{k: v for k, v in kw.items() if k not in ("old_max", "old_current")}},
            list(exp),
            list(actual),
        )
    # Cooked-rule sweep 0..24 every value (25 vectors, deterministic).
    for alc in range(0, 25):
        exp = max(1, min(4, alc // 5 + 1))
        r = search_count_update(alcohol_current=alc, max_available=4, denominator=5)
        add(
            f"sc_cooked_sweep_{alc:02d}",
            "search_count_update",
            {"alcohol_current": alc, "max_available": 4, "denominator": 5, "old_max": 0, "old_current": 0},
            [True, None, exp, exp, [0, exp], [0, exp]],
            [r["updated"], r["fault"], r["max_count"], r["current_count"], r["notify_max"], r["notify_current"]],
        )

    # --- TrickOveruse / SelfDestruct predicate 0x144df2830 ----------------
    pend_cases = [
        ("pend_max_zero_true", {"alcohol_max": 0}, True),
        ("pend_max_neg_true", {"alcohol_max": -5}, True),
        ("pend_max_intmin_true", {"alcohol_max": INT32_MIN}, True),
        ("pend_max_one_false", {"alcohol_max": 1}, False),
        ("pend_max_14_false", {"alcohol_max": 14}, False),
        ("pend_config_missing_false", {"alcohol_max": 0, "self_destruct_trick_configured": False}, False),
        ("pend_rule_missing_false", {"alcohol_max": 0, "rule_present": False}, False),
        ("pend_holder_missing_false", {"alcohol_max": 0, "holder_present": False}, False),
        ("pend_status_missing_false", {"alcohol_max": 0, "status_present": False}, False),
        ("pend_subsystem_missing_false", {"alcohol_max": 0, "subsystem_found": False}, False),
        ("pend_map_entry_missing_false", {"alcohol_max": 0, "map_entry_found": False}, False),
        ("pend_guard_stub_true_forces_false", {"alcohol_max": 0, "guard_stub_returns": True}, False),
    ]
    for vid, kw, exp in pend_cases:
        add(vid, "trick_overuse_pending", kw, exp, trick_overuse_self_destruct_pending(**kw))

    cond_cases = [
        ("cond_max_zero_true", {"alcohol_max": 0}, {"attached": True, "out_max": 0, "out_aux": 0, "out_flag": 0, "result": True}),
        ("cond_max_neg_true", {"alcohol_max": -7}, {"attached": True, "out_max": -7, "out_aux": 0, "out_flag": 0, "result": True}),
        ("cond_max_one_false", {"alcohol_max": 1}, {"attached": True, "out_max": 1, "out_aux": 0, "out_flag": 0, "result": False}),
        ("cond_max_14_false", {"alcohol_max": 14}, {"attached": True, "out_max": 14, "out_aux": 0, "out_flag": 0, "result": False}),
        ("cond_holder_missing_false", {"holder_present": False, "alcohol_max": 0}, {"attached": True, "out_max": 0, "out_aux": 0, "out_flag": 0, "result": False}),
        ("cond_status_missing_false", {"status_present": False, "alcohol_max": 0}, {"attached": True, "out_max": 0, "out_aux": 0, "out_flag": 0, "result": False}),
        ("cond_not_attached_false", {"condition_attached": False, "alcohol_max": 0}, {"attached": False, "out_max": 0, "out_aux": 0, "out_flag": 0, "result": False}),
        ("cond_config_missing_false", {"alcohol_max": 0, "self_destruct_trick_configured": False}, {"attached": True, "out_max": 0, "out_aux": 0, "out_flag": 0, "result": False}),
        ("cond_guard_stub_false", {"alcohol_max": 0, "guard_stub_returns": True}, {"attached": True, "out_max": 0, "out_aux": 0, "out_flag": 0, "result": False}),
    ]
    for vid, kw, exp in cond_cases:
        add(vid, "trick_overuse_condition_evaluate", kw, exp, trick_overuse_condition_evaluate(**kw))

    # --- Disabled Fam rule / random candidate gate 0x144df6270 ------------
    elig_cases = [
        # id, inputs, expected
        ("fam_0005_disabled_bypass_true", {"enabled": False, "weight": 1.0, "unlocked_ok": True, "required_fam_alcohol_percent": 0, "fam_cur": 100, "fam_max": 100, "bypass_percent": True}, False),
        ("fam_0005_disabled_unlocked_false", {"enabled": False, "weight": 1.0, "unlocked_ok": False, "required_fam_alcohol_percent": 0, "fam_cur": 0, "fam_max": 100, "bypass_percent": False}, False),
        ("fam_0016_disabled_bypass_true", {"enabled": False, "weight": 2.0, "unlocked_ok": True, "required_fam_alcohol_percent": 0, "fam_cur": 50, "fam_max": 100, "bypass_percent": True}, False),
        ("fam_0005_hypothetical_enabled_unlock_blocked", {"enabled": True, "weight": 1.0, "unlocked_ok": False, "required_fam_alcohol_percent": 0, "fam_cur": 100, "fam_max": 100, "bypass_percent": True}, False),
        ("fam_0005_hypothetical_enabled_unlocked", {"enabled": True, "weight": 1.0, "unlocked_ok": True, "required_fam_alcohol_percent": 0, "fam_cur": 0, "fam_max": 100, "bypass_percent": False}, True),
        ("fam_0016_hypothetical_enabled", {"enabled": True, "weight": 0.5, "unlocked_ok": True, "required_fam_alcohol_percent": 0, "fam_cur": 0, "fam_max": 100, "bypass_percent": False}, True),
        ("fam_0006_cooked_60_of_120", {"enabled": True, "weight": 1.0, "unlocked_ok": True, "required_fam_alcohol_percent": 50, "fam_cur": 60, "fam_max": 120, "bypass_percent": False}, True),
        ("fam_0006_cooked_59_of_120", {"enabled": True, "weight": 1.0, "unlocked_ok": True, "required_fam_alcohol_percent": 50, "fam_cur": 59, "fam_max": 120, "bypass_percent": False}, False),
        ("fam_0006_bypass_skips_pct", {"enabled": True, "weight": 1.0, "unlocked_ok": True, "required_fam_alcohol_percent": 50, "fam_cur": 0, "fam_max": 120, "bypass_percent": True}, True),
        ("fam_0006_unlocked_false_bypass_true", {"enabled": True, "weight": 1.0, "unlocked_ok": False, "required_fam_alcohol_percent": 50, "fam_cur": 0, "fam_max": 120, "bypass_percent": True}, False),
        ("fam_weight_zero_skip", {"enabled": True, "weight": 0.0, "unlocked_ok": True, "required_fam_alcohol_percent": 0, "fam_cur": 100, "fam_max": 100, "bypass_percent": True}, False),
        ("fam_weight_neg_skip", {"enabled": True, "weight": -1.0, "unlocked_ok": True, "required_fam_alcohol_percent": 0, "fam_cur": 100, "fam_max": 100, "bypass_percent": True}, False),
        ("fam_item_missing_skip", {"item_present": False, "enabled": True, "weight": 1.0, "unlocked_ok": True, "required_fam_alcohol_percent": 0, "fam_cur": 100, "fam_max": 100, "bypass_percent": True}, False),
        ("fam_pct_max_zero_false", {"enabled": True, "weight": 1.0, "unlocked_ok": True, "required_fam_alcohol_percent": 50, "fam_cur": 0, "fam_max": 0, "bypass_percent": False}, False),
    ]
    for vid, kw, exp in elig_cases:
        add(vid, "fam_item_random_eligible", kw, exp, fam_item_random_eligible(**kw))

    # --- Start 0x144e200f0 flow vectors -----------------------------------
    def run_start(win: bool, event_scene: bool, mutate: Any = None) -> Tuple[Dict[str, Any], StartSearchState]:
        st = StartSearchState(status=_default_status())
        if mutate is not None:
            mutate(st)
        res = start_search_mode(st, win, event_scene)
        return res, st

    # 1. Battle Win default (Win=true, EventScene=false)
    res, st = run_start(True, False)
    add(
        "start_win_default",
        "start_search_mode",
        {"win": True, "event_scene": False, "alcohol_current": 14, "old_counts": [0, 0]},
        {
            "events": [
                "clear:+0x1f0=0",
                "normal:+0x41c=0",
                "at_2013a:+0x70=1",
                "notify:SEARCH_COUNT",
                "store_weak_world(valid=1)",
                "refresh_search_counts",
                "filter_entries",
                "broadcast:OnUpdateAlcohol",
                "tail:vtable+0x2f0",
            ],
            "win_flag": True,
            "event_scene_flag": False,
            "flag_41c": False,
            "max_search": 3,
            "current_search": 3,
            "alcohol_current": 14,
            "alcohol_prev": 14,
            "entries": ["other_alive"],
            "removed": [
                {"name": "self", "reason": "Get(entry)==this"},
                {"name": "zero_extra", "reason": "[entry+8]==0"},
                {"name": "dead_weak", "reason": "0x141504b00(entry,1)==0"},
            ],
            "count_notify_max": [0, 3],
            "count_notify_current": [0, 3],
        },
        {
            "events": res["events"],
            "win_flag": res["win_flag"],
            "event_scene_flag": res["event_scene_flag"],
            "flag_41c": res["flag_41c"],
            "max_search": res["max_search"],
            "current_search": res["current_search"],
            "alcohol_current": res["alcohol_current"],
            "alcohol_prev": res["alcohol_prev"],
            "entries": res["entries"],
            "removed": res["removed"],
            "count_notify_max": res["count_update"]["notify_max"],
            "count_notify_current": res["count_update"]["notify_current"],
        },
    )

    # 2. Battle Lose (Win=false): reset status before count refresh.
    res, st = run_start(False, False)
    add(
        "start_lose_resets_alcohol_then_counts",
        "start_search_mode",
        {"win": False, "event_scene": False, "alcohol_current": 14, "old_counts": [0, 0]},
        {
            "events": [
                "clear:+0x1f0=0",
                "normal:+0x41c=0",
                "at_2013a:+0x70=0",
                "notify:SEARCH_COUNT",
                "notify:TOILET_SEARCH",
                "store_weak_world(valid=1)",
                "set_current_alcohol(0,keepPrev=False)",
                "refresh_search_counts",
                "filter_entries",
                "broadcast:OnUpdateAlcohol",
                "tail:vtable+0x2f0",
            ],
            "win_flag": False,
            "event_scene_flag": False,
            "max_search": 1,
            "current_search": 1,
            "alcohol_current": 0,
            "alcohol_prev": 0,
            "state": 0,
            "ratio": 0.0,
            "entries": ["other_alive"],
            "count_notify_max": [0, 1],
            "count_notify_current": [0, 1],
        },
        {
            "events": res["events"],
            "win_flag": res["win_flag"],
            "event_scene_flag": res["event_scene_flag"],
            "max_search": res["max_search"],
            "current_search": res["current_search"],
            "alcohol_current": res["alcohol_current"],
            "alcohol_prev": res["alcohol_prev"],
            "state": st.status.alcohol_state,
            "ratio": st.status.alcohol_ratio,
            "entries": res["entries"],
            "count_notify_max": res["count_update"]["notify_max"],
            "count_notify_current": res["count_update"]["notify_current"],
        },
    )

    # 3. EventScene=true: early path, +0xc8=1, +0x78=1, tail only.
    res, st = run_start(True, True)
    add(
        "start_event_scene_early_tail",
        "start_search_mode",
        {"win": True, "event_scene": True, "alcohol_current": 14, "old_counts": [0, 0]},
        {
            "events": ["early:+0xc8=1", "early:+0x78=1", "tail:vtable+0x2f0"],
            "win_flag": False,
            "event_scene_flag": True,
            "max_search": 0,
            "current_search": 1,
            "alcohol_current": 14,
            "entries": ["self", "zero_extra", "dead_weak", "other_alive"],
            "count_update": None,
        },
        {
            "events": res["events"],
            "win_flag": res["win_flag"],
            "event_scene_flag": res["event_scene_flag"],
            "max_search": res["max_search"],
            "current_search": res["current_search"],
            "alcohol_current": res["alcohol_current"],
            "entries": res["entries"],
            "count_update": res["count_update"],
        },
    )

    # 4. Normal entry with event_scene=true clears +0x1f0 then jumps early.
    def _mut_none(st: StartSearchState) -> None:
        return None

    res, st = run_start(True, True, _mut_none)
    # (uses same default state; flag_1f0 already False; covered by #3 path choice:
    #  event_scene is tested before clear, so normal path is never taken.)

    # 5. flag_1f1=true, event_scene=false, win=false, flag_1f0=true:
    #    early fallthrough -> +0x70=0, notifications skipped, reset skipped,
    #    count refresh and filter still run.
    def _mut_1f1(st: StartSearchState) -> None:
        st.flag_1f1 = True
        st.flag_1f0 = True

    res, st = run_start(False, False, _mut_1f1)
    add(
        "start_1f1_fallthrough_no_reset_no_notify",
        "start_search_mode",
        {"win": False, "event_scene": False, "flag_1f1": True, "flag_1f0": True, "alcohol_current": 14},
        {
            "events": [
                "early:+0xc8=0",
                "at_2013a:+0x70=0",
                "skip_notifications",
                "store_weak_world(valid=1)",
                "refresh_search_counts",
                "filter_entries",
                "broadcast:OnUpdateAlcohol",
                "tail:vtable+0x2f0",
            ],
            "win_flag": False,
            "event_scene_flag": False,
            "max_search": 3,
            "current_search": 3,
            "alcohol_current": 14,
            "entries": ["other_alive"],
        },
        {
            "events": res["events"],
            "win_flag": res["win_flag"],
            "event_scene_flag": res["event_scene_flag"],
            "max_search": res["max_search"],
            "current_search": res["current_search"],
            "alcohol_current": res["alcohol_current"],
            "entries": res["entries"],
        },
    )

    # 6. a2a0 null: +0x1f0 cleared, no +0x41c write, fallthrough to 0x144e2013a.
    def _mut_a2a0(st: StartSearchState) -> None:
        st.a2a0_object = False
        st.current_search = 10
        st.max_search = 10

    res, st = run_start(10 and True, False, _mut_a2a0)
    add(
        "start_a2a0_null_fallthrough",
        "start_search_mode",
        {"win": True, "event_scene": False, "a2a0_object": False, "old_counts": [10, 10]},
        {
            "events": [
                "clear:+0x1f0=0",
                "a2a0_null",
                "early:+0xc8=0",
                "at_2013a:+0x70=1",
                "notify:SEARCH_COUNT",
                "store_weak_world(valid=1)",
                "refresh_search_counts",
                "filter_entries",
                "broadcast:OnUpdateAlcohol",
                "tail:vtable+0x2f0",
            ],
            "flag_1f0": False,
            "flag_41c": False,
            "max_search": 3,
            "current_search": 3,
            "count_notify_max": [10, 3],
            "count_notify_current": [10, 3],
        },
        {
            "events": res["events"],
            "flag_1f0": res["flag_1f0"],
            "flag_41c": res["flag_41c"],
            "max_search": res["max_search"],
            "current_search": res["current_search"],
            "count_notify_max": res["count_update"]["notify_max"],
            "count_notify_current": res["count_update"]["notify_current"],
        },
    )

    # 7. ctx null: notifications already fired, then jump to tail before update.
    def _mut_ctx_null(st: StartSearchState) -> None:
        st.ctx_present = False

    res, st = run_start(True, False, _mut_ctx_null)
    add(
        "start_ctx_null_skips_update_and_filter",
        "start_search_mode",
        {"win": True, "event_scene": False, "ctx_present": False, "old_counts": [0, 0]},
        {
            "events": [
                "clear:+0x1f0=0",
                "normal:+0x41c=0",
                "at_2013a:+0x70=1",
                "notify:SEARCH_COUNT",
                "ctx_null",
                "tail:vtable+0x2f0",
            ],
            "count_update": None,
            "max_search": 0,
            "current_search": 0,
            "alcohol_current": 14,
            "entries": ["self", "zero_extra", "dead_weak", "other_alive"],
        },
        {
            "events": res["events"],
            "count_update": res["count_update"],
            "max_search": res["max_search"],
            "current_search": res["current_search"],
            "alcohol_current": res["alcohol_current"],
            "entries": res["entries"],
        },
    )

    # 8. Lose with world null: weak invalid -> no reset, count early return,
    #    no filter/broadcast.
    def _mut_world_null(st: StartSearchState) -> None:
        st.world_present = False

    res, st = run_start(False, False, _mut_world_null)
    add(
        "start_lose_world_null_no_reset",
        "start_search_mode",
        {"win": False, "event_scene": False, "world_present": False, "alcohol_current": 14},
        {
            "events": [
                "clear:+0x1f0=0",
                "normal:+0x41c=0",
                "at_2013a:+0x70=0",
                "notify:SEARCH_COUNT",
                "notify:TOILET_SEARCH",
                "store_weak_world(valid=0)",
                "refresh_search_counts",
                "skip_filter_broadcast",
                "tail:vtable+0x2f0",
            ],
            "max_search": 0,
            "current_search": 0,
            "alcohol_current": 14,
            "entries": ["self", "zero_extra", "dead_weak", "other_alive"],
        },
        {
            "events": res["events"],
            "max_search": res["max_search"],
            "current_search": res["current_search"],
            "alcohol_current": res["alcohol_current"],
            "entries": res["entries"],
        },
    )

    # 9. Status null: weak valid, no reset, count early return, skip filter.
    def _mut_status_null(st: StartSearchState) -> None:
        st.status = None

    res, st = run_start(False, False, _mut_status_null)
    add(
        "start_status_null_skips_all_status_paths",
        "start_search_mode",
        {"win": False, "event_scene": False, "status_present": False},
        {
            "events": [
                "clear:+0x1f0=0",
                "normal:+0x41c=0",
                "at_2013a:+0x70=0",
                "notify:SEARCH_COUNT",
                "notify:TOILET_SEARCH",
                "store_weak_world(valid=1)",
                "refresh_search_counts",
                "skip_filter_broadcast",
                "tail:vtable+0x2f0",
            ],
            "max_search": 0,
            "current_search": 0,
            "entries": [],
        },
        {
            "events": res["events"],
            "max_search": res["max_search"],
            "current_search": res["current_search"],
            "entries": res["entries"],
        },
    )

    # 10. Count flag +0x1f2 set: count refresh early return, filter still runs.
    def _mut_count_flag(st: StartSearchState) -> None:
        st.counts_flag_1f2 = True
        st.current_search = 9
        st.max_search = 9

    res, st = run_start(True, False, _mut_count_flag)
    add(
        "start_count_flag_skips_refresh_but_filters",
        "start_search_mode",
        {"win": True, "event_scene": False, "counts_flag_1f2": True, "old_counts": [9, 9]},
        {
            "events": [
                "clear:+0x1f0=0",
                "normal:+0x41c=0",
                "at_2013a:+0x70=1",
                "notify:SEARCH_COUNT",
                "store_weak_world(valid=1)",
                "refresh_search_counts",
                "filter_entries",
                "broadcast:OnUpdateAlcohol",
                "tail:vtable+0x2f0",
            ],
            "max_search": 9,
            "current_search": 9,
            "entries": ["other_alive"],
            "count_updated": False,
            "count_notify_max": None,
        },
        {
            "events": res["events"],
            "max_search": res["max_search"],
            "current_search": res["current_search"],
            "entries": res["entries"],
            "count_updated": res["count_update"]["updated"],
            "count_notify_max": res["count_update"]["notify_max"],
        },
    )

    # 11. Old counts already equal new -> no notify callbacks.
    def _mut_same_counts(st: StartSearchState) -> None:
        st.status.alcohol_current = 3
        st.status.alcohol_prev = 3
        st.current_search = 1
        st.max_search = 1

    res, st = run_start(True, False, _mut_same_counts)
    add(
        "start_old_counts_equal_new_no_notify",
        "start_search_mode",
        {"win": True, "alcohol_current": 3, "old_counts": [1, 1]},
        {"max_search": 1, "current_search": 1, "count_notify_max": None, "count_notify_current": None},
        {
            "max_search": res["max_search"],
            "current_search": res["current_search"],
            "count_notify_max": res["count_update"]["notify_max"],
            "count_notify_current": res["count_update"]["notify_current"],
        },
    )

    total = len(vectors)
    passed = sum(1 for v in vectors if v["ok"])
    failed = total - passed
    return {
        "total": total,
        "passed": passed,
        "failed": failed,
        "vectors": vectors,
    }


# ---------------------------------------------------------------------------
# Minimal PE mapping (pure standard library)
# ---------------------------------------------------------------------------
class PeImage:
    def __init__(self, path: Path):
        self.path = path
        self.data = path.read_bytes()
        self.sha256 = hashlib.sha256(self.data).hexdigest()
        self.size = len(self.data)
        if self.data[:2] != b"MZ":
            raise ValueError("not a PE file")
        e_lfanew = struct.unpack_from("<I", self.data, 0x3C)[0]
        if self.data[e_lfanew : e_lfanew + 4] != b"PE\x00\x00":
            raise ValueError("missing PE signature")
        coff = e_lfanew + 4
        self.n_sections = struct.unpack_from("<H", self.data, coff + 2)[0]
        opt_size = struct.unpack_from("<H", self.data, coff + 16)[0]
        opt = coff + 20
        magic = struct.unpack_from("<H", self.data, opt)[0]
        if magic != 0x20B:
            raise ValueError("expected PE32+ (x64)")
        self.image_base = struct.unpack_from("<Q", self.data, opt + 24)[0]
        sec_off = opt + opt_size
        self.sections: List[Tuple[str, int, int, int, int]] = []
        for i in range(self.n_sections):
            off = sec_off + i * 40
            name = self.data[off : off + 8].rstrip(b"\x00").decode("ascii", "replace")
            vsize = struct.unpack_from("<I", self.data, off + 8)[0]
            vaddr = struct.unpack_from("<I", self.data, off + 12)[0]
            raw_size = struct.unpack_from("<I", self.data, off + 16)[0]
            raw_ptr = struct.unpack_from("<I", self.data, off + 20)[0]
            self.sections.append((name, vaddr, vsize, raw_ptr, raw_size))

    def va2off(self, va: int) -> Optional[int]:
        rva = va - self.image_base
        for _name, vaddr, vsize, raw_ptr, raw_size in self.sections:
            span = min(vsize, raw_size)
            if vaddr <= rva < vaddr + span:
                return raw_ptr + (rva - vaddr)
        return None

    def read(self, va: int, size: int) -> bytes:
        off = self.va2off(va)
        if off is None:
            raise ValueError(f"VA {va:#x} is not mapped to file data")
        out = self.data[off : off + size]
        if len(out) != size:
            raise ValueError(f"short read at {va:#x} ({size} bytes)")
        return out


# ---------------------------------------------------------------------------
# Shipping-exe verification
# ---------------------------------------------------------------------------
def verify_exe(exe_path: Path) -> Dict[str, Any]:
    pe = PeImage(exe_path)
    checks: List[Dict[str, Any]] = []

    def add(group: str, name: str, expected: Any, actual: Any) -> None:
        checks.append(
            {
                "group": group,
                "name": name,
                "expected": expected,
                "actual": actual,
                "ok": actual == expected,
            }
        )

    add("exe", "sha256", EXE_SHA256, pe.sha256)
    add("exe", "size", EXE_SIZE, pe.size)
    add("exe", "image_base", hex(IMAGE_BASE), hex(pe.image_base))

    for anchor in ANCHORS:
        va = int(anchor["va"], 16)
        size = int(anchor["size"])
        actual = pe.read(va, size).hex()
        add("anchor", anchor["name"], anchor["hex"], actual)

    for rec in RECORD_CHECKS:
        rec_va = int(rec["record_va"], 16)
        raw = pe.read(rec_va, 0x48)
        actual_hex = raw.hex()
        add("property_record", f"{rec['name']}.raw", rec["hex"], actual_hex)
        nameptr = struct.unpack_from("<Q", raw, 0)[0]
        add("property_record", f"{rec['name']}.nameptr", rec["nameptr"], hex(nameptr))
        packed = struct.unpack_from("<Q", raw, 0x30)[0]
        add("property_record", f"{rec['name']}.packed", rec["expected_packed"], hex(packed))
        add("property_record", f"{rec['name']}.offset", rec["expected_offset"], packed >> 16)

    failed = sum(1 for c in checks if not c["ok"])
    return {
        "path": str(exe_path),
        "sha256": pe.sha256,
        "size": pe.size,
        "checks_total": len(checks),
        "checks_passed": len(checks) - failed,
        "checks_failed": failed,
        "checks": checks,
    }


# ---------------------------------------------------------------------------
# Cooked-data verification (repo extracted derived metadata only)
# ---------------------------------------------------------------------------
def _load_json(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


def verify_cooked_data(repo_root: Path = REPO_ROOT) -> Dict[str, Any]:
    checks: List[Dict[str, Any]] = []

    def add(name: str, expected: Any, actual: Any) -> None:
        checks.append(
            {
                "name": name,
                "expected": expected,
                "actual": actual,
                "ok": actual == expected,
            }
        )

    data_dir = repo_root / "analysis" / "gameplay" / "extracted"
    rule_path = data_dir / "data" / "main_game_rule.json"
    fam_path = data_dir / "data" / "fam_skills.json"
    skill_path = data_dir / "data" / "skill_items.json"
    fam_text_path = data_dir / "text" / "DA_LocalizeTextData_FamRule.json"
    trick_text_path = data_dir / "text" / "DA_LocalizeTextData_Trick.json"
    decoded_path = repo_root / "analysis" / "gameplay" / "event_scripts_decoded.json"

    rule_asset = _load_json(rule_path)["assets"][0]
    rp = rule_asset["properties"]
    add("rule.asset", COOKED_SUMMARY["main_game_rule"]["asset"], rule_asset["asset"])
    add("rule.class", COOKED_SUMMARY["main_game_rule"]["class"], rule_asset["className"])
    add("rule.MaxSearchAvailableCount", 4, rp.get("MaxSearchAvailableCount"))
    add("rule.SearchAvailableCountDenominator", 5, rp.get("SearchAvailableCountDenominator"))
    add("rule.SelfDestructTrick", COOKED_SUMMARY["main_game_rule"]["SelfDestructTrick"], (rp.get("SelfDestructTrick") or {}).get("asset"))
    add("rule.SelfDestructUseCount", 3, rp.get("SelfDestructUseCount"))
    add("rule.FamRoomRetreatTrick", None, rp.get("FamRoomRetreatTrick"))
    add("rule.FamRoomRetreatMinGameLevel", None, rp.get("FamRoomRetreatMinGameLevel"))
    add("rule.CheckSkillItem", COOKED_SUMMARY["main_game_rule"]["CheckSkillItem"], (rp.get("CheckSkillItem") or {}).get("asset"))
    ids = []
    for ref in rp.get("FamSkillItemDataAssets", []):
        asset = ref.get("asset", "") if isinstance(ref, dict) else str(ref)
        tail = asset.rsplit("/", 1)[-1]
        if tail.startswith("DA_FamSkillItem_"):
            ids.append(int(tail.rsplit("_", 1)[-1]))
    add("rule.FamSkillItemDataAssets_ids", COOKED_SUMMARY["main_game_rule"]["FamSkillItemDataAssets_ids"], ids)

    fam = _load_json(fam_path)["assets"]
    fam_by_name = {a["name"]: a for a in fam}
    add("fam.asset_count", 19, len(fam))
    disabled = []
    for a in fam:
        val = a.get("properties", {}).get("bIsEnabled")
        if val is False:
            disabled.append(int(a["properties"]["SkillItemID"]))
    add("fam.bIsEnabled_false_ids", [5, 10, 16], sorted(disabled))

    f5 = fam_by_name["DA_FamSkillItem_0005"]
    f5p = f5["properties"]
    add("fam.0005.bIsEnabled", False, f5p.get("bIsEnabled"))
    add("fam.0005.RequiredUnlockedSpecialDrinkCount", 1, f5p.get("RequiredUnlockedSpecialDrinkCount"))
    add("fam.0005.ItemName", COOKED_SUMMARY["fam_skills"]["DA_FamSkillItem_0005"]["ItemName"], f5p.get("ItemName"))
    f5_eff = f5["objects"]["1"]
    add("fam.0005.effect_class", "BCS_SkillEffect_ActivateDirectorAbility_Fam", f5_eff.get("className"))
    f5_ability = f5_eff.get("properties", {}).get("FamAbilityClass", {})
    add("fam.0005.ability_asset", COOKED_SUMMARY["fam_skills"]["DA_FamSkillItem_0005"]["ability_asset"], f5_ability.get("asset"))
    add("fam.0005.ability_class", "GA_FamSkillEffect_InfernoSeven_C", f5_ability.get("name"))

    f16 = fam_by_name["DA_FamSkillItem_0016"]
    f16p = f16["properties"]
    add("fam.0016.bIsEnabled", False, f16p.get("bIsEnabled"))
    add("fam.0016.CutInCategory", "EBCS_FamTrickCategory::Card", f16p.get("CutInCategory"))
    f16_eff = f16["objects"]["1"]
    f16_ability = f16_eff.get("properties", {}).get("FamAbilityClass", {})
    add("fam.0016.ability_class", "BCS_FamSkillAbility_BlindShuffleTricks", f16_ability.get("name"))
    add("fam.0016.ability_native_module", "/Script/Bacchus", f16_ability.get("nativeModule"))

    skills = _load_json(skill_path)["assets"]
    skill_by_name = {a["name"]: a for a in skills}
    a3 = skill_by_name["DA_SkillItemV2_0003"]
    s3p = a3["properties"]
    add("skill0003.class", "BCS_SkillItemDataAsset", a3["className"])
    add("skill0003.SkillItemID", 3, s3p.get("SkillItemID"))
    add("skill0003.ItemName", COOKED_SUMMARY["self_destruct_trick"]["ItemName"], s3p.get("ItemName"))
    add("skill0003.Icon", COOKED_SUMMARY["self_destruct_trick"]["Icon"], (s3p.get("Icon") or {}).get("asset"))
    add("skill0003.RandomDrawRate", 10, s3p.get("RandomDrawRate"))
    add("skill0003.HandCountDrawDecay", 0.7, s3p.get("HandCountDrawDecay"))
    add("skill0003.RequiredAlcohol", 2, s3p.get("RequiredAlcohol"))
    add("skill0003.RankRequiredAlcohol", [2, 14, 26, 38], s3p.get("RankRequiredAlcohol"))
    sdm = s3p.get("SkillDataMap", [])
    val = sdm[0]["Value"] if sdm else {}
    add("skill0003.SkillScript", COOKED_SUMMARY["self_destruct_trick"]["SkillScript"], (val.get("SkillScript") or {}).get("asset"))
    add("skill0003.ReactionScript", COOKED_SUMMARY["self_destruct_trick"]["ReactionScript"], (val.get("ReactionScript") or {}).get("asset"))
    add("skill0003.SkillVideo", COOKED_SUMMARY["self_destruct_trick"]["SkillVideo"], (val.get("SkillVideo") or {}).get("asset"))
    refkey = "$ref"
    pairs = []
    for rd in val.get("RankDataMap", []):
        pair = []
        for eff in rd["Value"].get("SkillEffects", []):
            obj = a3["objects"][eff[refkey].rsplit("/", 1)[-1]]
            pair.append(obj["className"])
        pairs.append(pair)
    add("skill0003.rank_effect_class_pairs", COOKED_SUMMARY["self_destruct_trick"]["rank_effect_class_pairs"], pairs)
    add("skill0003.object_count", 8, len(a3.get("objects", {})))
    add("skill0003.all_instance_props_empty", True, all(not o.get("properties") for o in a3.get("objects", {}).values()))

    fam_text = {e["key"]: e["texts"].get("en") for e in _load_json(fam_text_path)["entries"]}
    trick_text = {e["key"]: e["texts"].get("en") for e in _load_json(trick_text_path)["entries"]}
    add("text.SYS_01RUL_05_00", COOKED_SUMMARY["localized_en"]["SYS_01RUL_05_00"], fam_text.get("SYS_01RUL_05_00"))
    add("text.SYS_01RUL_05_01", COOKED_SUMMARY["localized_en"]["SYS_01RUL_05_01"], fam_text.get("SYS_01RUL_05_01"))
    add("text.SYS_01RUL_16_00", COOKED_SUMMARY["localized_en"]["SYS_01RUL_16_00"], fam_text.get("SYS_01RUL_16_00"))
    add("text.SYS_01RUL_16_01", COOKED_SUMMARY["localized_en"]["SYS_01RUL_16_01"], fam_text.get("SYS_01RUL_16_01"))
    add("text.SYS_00TRK_03_00", COOKED_SUMMARY["localized_en"]["SYS_00TRK_03_00"], trick_text.get("SYS_00TRK_03_00"))
    add("text.SYS_00TRK_03_01", COOKED_SUMMARY["localized_en"]["SYS_00TRK_03_01"], trick_text.get("SYS_00TRK_03_01"))

    decoded_raw = decoded_path.read_text(encoding="utf-8")
    add("event_scripts.TrickOveruse_refs", 3, decoded_raw.count("BCS_ChobiCondition_TrickOveruse"))
    add("event_scripts.GlassWaitSelect_present", True, "CS_Battle_Glass_Wait_Select" in decoded_raw)
    add("event_scripts.instance_name_present", True, "BCS_ChobiCondition_TrickOveruse_0" in decoded_raw)

    failed = sum(1 for c in checks if not c["ok"])
    return {
        "total": len(checks),
        "passed": len(checks) - failed,
        "failed": failed,
        "checks": checks,
    }


# ---------------------------------------------------------------------------
# Evidence builder / verifier
# ---------------------------------------------------------------------------
def build_evidence(verify: Dict[str, Any], vectors: Dict[str, Any]) -> Dict[str, Any]:
    return {
        "schema": "p15_agent8_u16_evidence_v1",
        "task": "p15",
        "helper": "agent-8",
        "base_branch": "agent-20/p15",
        "source_exe": {
            "name": "PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe",
            "sha256": EXE_SHA256,
            "size": EXE_SIZE,
            "image_base": "0x140000000",
        },
        "summary": {
            "U16": "Native + cooked evidence for search modes 4/5, SelfDestruct trick 0003 and disabled Fam rules 0005/0016: Start flow and search count formula recovered from 0x144e200f0/0x144e20da0; mode 4/5 are StartSearchMode command instance names with Win/EventScene bools (no mode enum); TrickOveruse SelfDestruct predicate recovered at 0x144df2830/0x144df0120 (SelfDestructTrick configured && AlcoholMax<=0); random Fam candidate gate skips byte[item+0x30]==0 (bIsEnabled false on 0005/0016).",
            "scope_note": "Helper-only additive slice using new p15_agent8_* files; owner files (src/gameplay/*, docs, generator) were not modified.",
        },
        "units": {
            "U16": {
                "old_status": "blocked",
                "new_status": "resolved_native_with_explicit_gaps",
                "confidence": "high for native code/data gates (exact shipping-exe bytes + reflection records + cooked data); medium for semantic labels of helper functions/vtable slot; no runtime breakpoint executed",
                "search_modes_4_5": {
                    "answer": "There is no native search-mode enum. 'Search modes 4/5' are BCS_ChobiCommand_StartSearchMode event-script instances _4/_5 (plus _1) in CS_Battle_Win with empty properties, i.e. constructor defaults Win=true (+0x98), EventScene=false (+0x99). The command impl 0x144d74b00 reads cmd+0x98 -> edx (Start arg1) and cmd+0x99 -> r8b (Start arg2) and calls 0x144e200f0. Mapping was independently resolved by agent-52 (reports/helpers/p15-agent-52.md, analysis/rev/p15_agent52_startsearchmode_q3.json).",
                    "command_impl": "0x144d74b00",
                    "start_impl": "0x144e200f0",
                    "script_instances": [
                        {"script": "Battle/CS_Battle_Lose", "export": 24, "win": False, "event_scene": False},
                        {"script": "Battle/CS_Battle_Win", "exports": [70, 71, 72], "names": ["_1", "_4", "_5"], "win": True, "event_scene": False},
                        {"script": "Event/EVENT_000/CS_EVENT_000_00", "export": 29, "win": True, "event_scene": True},
                        {"script": "Event/EVENT_010/CS_EVENT_010_00", "export": 28, "win": True, "event_scene": False},
                    ],
                    "start_flow_pseudocode": [
                        "Start(this=rcx, arg1=dl Win, arg2=r8b EventScene):",
                        "  if byte[this+0x1f1]!=0 or EventScene!=0: goto early",
                        "  byte[this+0x1f0]=0",
                        "  a = 0x144e1a2a0(); if a==0: goto early",
                        "  byte[a+0x41c]=EventScene; byte[this+0xc8]=EventScene; byte[this+0x70]=Win",
                        "  if byte[this+0x1f1]!=0: goto after_notify",
                        "  obj = 0x144de9ec0([0x142f07690(this)+0x228]); if obj: notify 0x144dd9de0(obj, FName 'SEARCH_COUNT', 1); if Win==0: notify(..., FName 'TOILET_SEARCH', 1)",
                        "after_notify:",
                        "  ctx = 0x144d49b10(0x142f07690(this)); if !ctx: goto tail",
                        "  weak[this+0x68] = 0x141502df0(&ctx[+0xb0]); world = ctx[+0xb0]",
                        "  if Win==0 && byte[this+0x1f0]==0 && IsValid(weak[this+0x68]) && Get(weak)[+0x340]: 0x144dab010(Get(weak)[+0x340], 0, keepPrev=0)",
                        "  0x144e20da0(this)",
                        "  if IsValid(weak[this+0x68]) && status=Get(weak)[+0x340]:",
                        "    TArray at status+0xd0 (16-byte entries): remove entry if Get(entry)==this OR [entry+8]==0 OR 0x141504b00(entry,1)==0; memmove + shrink",
                        "    0x144c9b3c0(status, this, FName 'OnUpdateAlcohol')",
                        "tail: jmp vtable[+0x2f0]",
                        "early: byte[this+0xc8]=EventScene; if EventScene!=0 { dword[this+0x78]=1; goto tail } else goto after_2013a",
                    ],
                },
                "search_count_formula": {
                    "va": "0x144e20da0",
                    "fields": {
                        "this+0x1f2": "byte guard (return early if nonzero)",
                        "this+0x213": "byte guard (return early if nonzero)",
                        "this+0x68": "TWeakObjectPtr world (validated 0x141505fd0, Get 0x141504aa0)",
                        "world+0x340": "status object (DrinkerStatus; +0x124 AlcoholCurrent, +0x12c AlcoholMax, +0xd0 weak-entry TArray)",
                        "this+0x74": "MaxSearchAvailableCount UI copy (old value read at entry)",
                        "this+0x78": "current search count (old value read at entry)",
                        "this+0x90 / this+0x80": "notify targets passed to 0x142302eb0(old, new)",
                        "rule+0x204": "MaxSearchAvailableCount (cooked 4)",
                        "rule+0x208": "SearchAvailableCountDenominator (cooked 5)",
                    },
                    "pseudocode": [
                        "if byte[this+0x1f2]!=0 or byte[this+0x213]!=0: return",
                        "if !IsValid(weak[this+0x68]): return",
                        "status = Get(weak[this+0x68])[+0x340]; if !status: return",
                        "old_max = dword[this+0x74]; old_cur = dword[this+0x78]",
                        "rule = GetMainGameRule(); if !rule: return",
                        "eax = idiv(dword[status+0x124], dword[rule+0x208])   // cdq; idiv; trunc toward zero; #DE if denom 0",
                        "eax = eax + 1                                        // inc eax (int32 wrap)",
                        "ecx = dword[rule+0x204]",
                        "if eax < ecx: ecx = eax                              // cmovl signed",
                        "eax = 1; if ecx > 1: eax = ecx                       // cmovg signed",
                        "dword[this+0x74] = eax; dword[this+0x78] = eax",
                        "if old_max != eax: 0x142302eb0(this+0x90, old_max, eax)",
                        "if old_cur != eax: 0x142302eb0(this+0x80, old_cur, eax)",
                    ],
                    "formula": "count = max_s32(1, min_s32(rule[+0x204], trunc_i32(status[+0x124] / rule[+0x208]) + 1)) written to both +0x74 and +0x78; no denominator<=0 guard (signed idiv #DE on 0)",
                    "cooked_eval_alcohol_14": 3,
                },
                "self_destruct_0003": {
                    "rule_offsets": {
                        "SelfDestructTrick": "0x258 (FSoftObjectPtr; AssetPathName first qword at +0x260, non-zero = configured)",
                        "SelfDestructUseCount": "0x280 (int32, cooked 3; NO native reader found among 24 GetMainGameRule callers)",
                    },
                    "get_main_game_rule": "0x144e03a70: 0x144cea210(0)->[+0x118] (lazy init 0x1413ee610); dead guard 0x144480680; resolve holder[+0x38] via 0x144e03b00 with class check BCS_MainGameRuleDataAsset (0x144d040b0)",
                    "predicate_0x144df2830": {
                        "va": "0x144df2830",
                        "pseudocode": [
                            "subsystem = 0x14304a500([global class], arg, 0)",
                            "validated = static-class validation via 0x144d01be0(0)/0x14141a2a0; entry = 0x142f072e0(subsystem+0x9e8, key); if !entry: return false",
                            "rule = GetMainGameRule(); holder = entry[+0xb0]; max = (holder && holder[+0x340]) ? dword[holder[+0x340]+0x12c] : 0",
                            "if 0x144480680()!=0: return false  // constant-false stub",
                            "if !holder || !holder[+0x340] || !rule || qword[rule+0x260]==0 || max > 0: return false",
                            "return true",
                        ],
                        "formula": "pending = rule[+0x260]!=0 && AlcoholMax(+0x12c) <= 0 (given valid subsystem entry/status and constant-false guard)",
                    },
                    "condition_0x144df0120": {
                        "va": "0x144df0120",
                        "caller": "0x144d92ae0 (sole call xref 0x144d92b1b; vtable slot 0x14789c8e0 of BCS_ChobiCondition_TrickOveruse; used once in CS_Battle_Glass_Wait_Select as instance BCS_ChobiCondition_TrickOveruse_0)",
                        "pseudocode": [
                            "0x144d92ae0: if !0x144d56780() or !0x144d56ca0(): return false; pass 3 zeroed stack ints r8/r9/rdx to 0x144df0120; return result",
                            "0x144df0120: *r8=0; *r9=0; rule=GetMainGameRule(); *rdx = (holder && holder[+0x340]) ? dword[holder[+0x340]+0x12c] : 0",
                            "if 0x144480680()!=0: return false; if !holder || !holder[+0x340]: return false",
                            "if *r9==1: return true; if *r9==2: return false;  // dead: *r9 zeroed at entry and caller cells distinct",
                            "return rule && qword[rule+0x260]!=0 && *rdx <= 0",
                        ],
                        "dead_flag_branches": "*r9==1 (true) and *r9==2 (false) cannot be taken by the sole caller 0x144d92ae0, which zeroes three distinct stack ints and the helper itself zeroes *r9 at entry; do not model an override input.",
                    },
                    "self_destruct_use_count_scan": {
                        "method": "static capstone scan of all .pdata function chunks reachable from the 24 direct call xrefs of GetMainGameRule 0x144e03a70 (list below); checked displacement reads of rule+0x280/+0x284",
                        "callers": GET_MAIN_GAME_RULE_CALLERS,
                        "result": "No access to rule+0x280 (SelfDestructUseCount) found; fields read by these callers: +0x204/+0x208, +0x260, +0x288/+0x290/+0x2b0, +0x2b4, and non-U16 fields. SelfDestructUseCount consumption is unresolved (likely Blueprint/UI bytecode, not extracted).",
                    },
                    "cooked_target": {
                        "SelfDestructTrick": "/Game/Bacchus/Gameplay/MainGame/SkillItem/DA_SkillItemV2_0003",
                        "name_en": "Cool Off",
                        "SkillItemID": 3,
                        "SkillScript": "/Game/Bacchus/EventScript/Trick/CS_Trick_CoolDown",
                        "ReactionScript": "/Game/Bacchus/EventScript/Trick/CS_Trick_CoolDown_Reaction",
                        "SkillVideo": "/Game/Bacchus/Movie/Player/T_PLAYER_ICEPICK_A",
                    },
                },
                "disabled_rules_0005_0016": {
                    "gate_va": "0x144df6270 (SelectRandomFamSkillItem) at 0x144df6494: cmp byte ptr [rax+0x30], 0; je skip",
                    "resolver_va": "0x144df2960 resolves FSoftObjectPtr via 0x1414ae5b0/0x1414d5a90 and class-validates against BCS_FamSkillItemDataAsset (static class 0x144cfc2d0)",
                    "pseudocode": [
                        "for candidate in item.Data[+0x138](count[+0x140], stride 0x38):",
                        "  if weight[+0x28] <= 0: continue",
                        "  item = 0x144df2960(candidate.soft_ref); if !item: continue",
                        "  if byte[item+0x30]==0: continue          // bIsEnabled gate",
                        "  bypass = 0x144de6360(ctx, item)",
                        "  if !0x144dcda50(item, unlocked, fam_cur, fam_max, bypass): continue",
                        "  chance = 0x144ded240(item, fam_cur, fam_max); entry = item; weight = chance * candidate[+0x28]",
                    ],
                    "field_note": "byte[+0x30] is identified as inherited BCS_SkillItemDataAsset.bIsEnabled (schema index 0 BoolProperty; cooked data explicitly serializes bIsEnabled=false only on 0005/0010/0016, and the loop rejects the item before the U02 fam-eligibility gate).",
                    "cooked_flags": {
                        "DA_FamSkillItem_0005": {"bIsEnabled": False, "RequiredUnlockedSpecialDrinkCount": 1, "en": "Inferno Seven", "effect": "BCS_SkillEffect_ActivateDirectorAbility_Fam -> GA_FamSkillEffect_InfernoSeven_C"},
                        "DA_FamSkillItem_0016": {"bIsEnabled": False, "CutInCategory": "EBCS_FamTrickCategory::Card", "en": "Blind Shuffle", "effect": "BCS_SkillEffect_ActivateDirectorAbility_Fam -> native BCS_FamSkillAbility_BlindShuffleTricks (/Script/Bacchus)"},
                        "DA_FamSkillItem_0010": {"bIsEnabled": False, "note": "not present in FamSkillItemDataAssets list (18 ids exclude 0010)"},
                    },
                    "answer": "In shipping cooked data 0005 and 0016 can never be selected as random Fam-skill candidates because the bIsEnabled byte gate fails before any eligibility/chance roll. If a patch set bIsEnabled=true, 0005 would additionally need RequiredUnlockedSpecialDrinkCount=1 (0x144dce0f0 unlocked gate) and 0016 would run BlindShuffleTricks; their Blueprint/native body effects were not needed to prove the shipping gate.",
                },
                "unresolved": [
                    "SelfDestructUseCount (+0x280=3): no native reader found among 24 GetMainGameRule callers; consumer likely Blueprint/UI bytecode (not extracted). Exact gameplay use count (how many times Cool Off/slot may trigger) is not claimed.",
                    "GA_FamSkillEffect_InfernoSeven_C / GA_FamSkillEffect_Chaser_C Blueprint graphs: only CDO modifier fields were extracted (InfernoSeven Modifier {SpecialDrinkRateMultiplier=2.0, bIgnoreBaseDrinkMinRate=true}); Blueprint event logic for 0005/0003 not disassembled.",
                    "Native class body of BCS_FamSkillAbility_BlindShuffleTricks (0016) was not disassembled; only class registration metadata and cooked ability reference are recorded.",
                    "BP_SkillEffect_AddAlcoholToPlayer_C / BP_SkillEffect_AddAlcoholMax_C instances in DA_SkillItemV2_0003 have empty own properties (template CDOs); effect amounts live in Blueprint graphs (localized text says rank 0/1/2 reduce intoxication by 8 and max by 3/2/1; rank 3 by 10 and 1).",
                    "No runtime breakpoint/live-game trace was executed by agent-8; all findings are static exe bytes + property records + extracted cooked metadata.",
                ],
                "handoff_to_owner": [
                    "bar_rules: encode search count formula max(1, min(MaxSearchAvailableCount, trunc(AlcoholCurrent/SearchAvailableCountDenominator)+1)) written to both max and current counters; treat denominator<=0 as fault/never expected.",
                    "search runtime: Start(win,event_scene) semantics: event_scene=true short-circuits to +0xc8=1/+0x78=1; win=false (Lose) resets status AlcoholCurrent/Prev/ratio/state via 0x144dab010 BEFORE count refresh; refresh filters status+0xd0 weak entries and broadcasts OnUpdateAlcohol.",
                    "TrickOveruse SelfDestruct predicate: rule.SelfDestructTrick configured (path qword[+0x260]!=0) AND player's status AlcoholMax(+0x12c) <= 0; *r9 override flags are dead.",
                    "Fam candidate gating: bIsEnabled byte check precedes U02 gate; disabled 0005/0016 rejected in shipping data; bIsEnabled absent in cooked JSON means class default (enabled), only explicit false on 0005/0010/0016.",
                    "Search mode 4/5: do not add a mode enum; use StartSearchMode command instances Win/EventScene per agent-52 mapping.",
                ],
            },
        },
        "cooked_data": {
            "sources": [
                "analysis/gameplay/extracted/data/main_game_rule.json",
                "analysis/gameplay/extracted/data/fam_skills.json",
                "analysis/gameplay/extracted/data/skill_items.json",
                "analysis/gameplay/extracted/text/DA_LocalizeTextData_FamRule.json",
                "analysis/gameplay/extracted/text/DA_LocalizeTextData_Trick.json",
                "analysis/gameplay/extracted/event_scripts_decoded.json",
            ],
            "declared": COOKED_SUMMARY,
            "note": "Derived metadata only; original game files are not committed. Run --check-data to verify against the repo extracted JSON.",
        },
        "model": {
            "note": "Integer/boolean/control-flow semantics mirrored in tools/gameplay/p15_agent8_u16_probe.py; vectors are replayable offline via --self-test, --check-evidence and tests/gameplay/test_p15_agent8_u16.py",
            "vectors_total": vectors["total"],
            "vectors_passed": vectors["passed"],
            "vectors_failed": vectors["failed"],
            "vectors": vectors["vectors"],
        },
        "verification": {
            "exe_checks_total": verify["checks_total"],
            "exe_checks_passed": verify["checks_passed"],
            "exe_checks_failed": verify["checks_failed"],
            "groups": {
                g: sum(1 for c in verify["checks"] if c["group"] == g)
                for g in sorted({c["group"] for c in verify["checks"]})
            },
            "checks": verify["checks"],
        },
        "commands": {
            "check": "python tools/gameplay/p15_agent8_u16_probe.py --check",
            "emit": "python tools/gameplay/p15_agent8_u16_probe.py --emit",
            "self_test": "python tools/gameplay/p15_agent8_u16_probe.py --self-test",
            "check_evidence": "python tools/gameplay/p15_agent8_u16_probe.py --check-evidence",
            "check_data": "python tools/gameplay/p15_agent8_u16_probe.py --check-data",
            "tests": "python -m unittest tests.gameplay.test_p15_agent8_u16 -v  (or: python tests/gameplay/test_p15_agent8_u16.py -v)",
        },
        "hypotheses": [
            "Semantic labels 'Status/DrinkerStatus' for object at +0x340 and 'world' for ctx[+0xb0] follow the p04 metadata naming; code only proves offsets +0x124 (current), +0x12c (max) and +0xd0 TArray.",
            "bIsEnabled offset +0x30 for BCS_FamSkillItemDataAsset is inferred from schema index 0 BoolProperty + explicit false serialization on 0005/0010/0016 + pre-gate rejection; no setter thunk was anchored.",
            "TrickOveruse condition role for 0x144df2830 is inferred from its call chain (0x144e8d500/0x144e8e6e0 and CS_Battle_Glass_Wait_Select BCS_ChobiCondition_TrickOveruse instance); the native function name is stripped.",
        ],
        "non_claims": [
            "No claim of exhaustive scan outside the 24 GetMainGameRule callers for SelfDestructUseCount (+0x280); e.g. reflection/Blueprint bytecode readers are not covered.",
            "No claim that Blueprint graphs GA_FamSkillEffect_InfernoSeven / GA_FamSkillEffect_Chaser / BlindShuffleTricks are fully recovered; only cooked CDO/reference data recorded.",
            "No runtime breakpoint/live-game trace was executed by agent-8.",
            "No owner files (src/gameplay/*, docs, generator) were modified by this helper slice.",
        ],
    }


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------
def resolve_exe(arg: Optional[str]) -> Path:
    if arg:
        return Path(arg)
    env = os.environ.get("DG_ORIGINAL_EXE")
    if env:
        return Path(env)
    return DEFAULT_EXE


def emit_evidence(path: Path) -> Tuple[int, Dict[str, Any]]:
    exe = resolve_exe(None)
    verify = verify_exe(exe)
    vectors = run_model_vectors()
    evidence = build_evidence(verify, vectors)
    path.parent.mkdir(parents=True, exist_ok=True)
    text = json.dumps(evidence, indent=2, ensure_ascii=True) + "\n"
    # Write LF explicitly so the on-disk bytes and hash are identical on
    # Windows and Linux (Path.write_text would translate \n to \r\n on Windows).
    path.write_bytes(text.encode("utf-8"))
    ok = verify["checks_failed"] == 0 and vectors["failed"] == 0
    return (0 if ok else 1), evidence


def check_evidence_file(path: Path) -> int:
    if not path.exists():
        print(f"FAIL missing evidence file {path}")
        return 1
    evidence = json.loads(path.read_text(encoding="utf-8"))
    errors: List[str] = []
    if evidence.get("schema") != "p15_agent8_u16_evidence_v1":
        errors.append("schema mismatch")
    if evidence.get("helper") != "agent-8" or evidence.get("task") != "p15":
        errors.append("task/helper mismatch")
    exe = evidence.get("source_exe", {})
    if exe.get("sha256") != EXE_SHA256 or exe.get("size") != EXE_SIZE:
        errors.append("source_exe mismatch")
    checks = evidence.get("verification", {}).get("checks", [])
    anchor_checks = {c["name"]: c for c in checks if c.get("group") == "anchor"}
    for a in ANCHORS:
        c = anchor_checks.get(a["name"])
        if c is None:
            errors.append(f"missing anchor check {a['name']}")
            continue
        if c.get("expected") != a["hex"] or c.get("ok") is not True:
            errors.append(f"anchor mismatch {a['name']}")
    if len(anchor_checks) != len(ANCHORS):
        errors.append(f"anchor check count {len(anchor_checks)} != {len(ANCHORS)}")
    rec_checks = [c for c in checks if c.get("group") == "property_record"]
    for rec in RECORD_CHECKS:
        prefix = f"{rec['name']}."
        found = [c for c in rec_checks if c["name"].startswith(prefix)]
        if len(found) != 4 or any(c.get("ok") is not True for c in found):
            errors.append(f"property record check failed {prefix}")
    exe_checks = [c for c in checks if c.get("group") == "exe"]
    if len(exe_checks) != 3 or any(c.get("ok") is not True for c in exe_checks):
        errors.append("exe checks missing/not ok")
    if evidence.get("verification", {}).get("exe_checks_failed") != 0:
        errors.append("verification.exe_checks_failed != 0")
    if evidence.get("verification", {}).get("exe_checks_total") != len(checks):
        errors.append("verification.exe_checks_total mismatch")
    if evidence.get("cooked_data", {}).get("declared") != COOKED_SUMMARY:
        errors.append("cooked_data.declared mismatch")
    offline = run_model_vectors()
    if offline["failed"] != 0:
        errors.append(f"offline self-test failed {offline['failed']}/{offline['total']}")
    model = evidence.get("model", {})
    stored = model.get("vectors", [])
    if model.get("vectors_total") != offline["total"] or model.get("vectors_failed") != 0:
        errors.append("stored model summary mismatch")
    if len(stored) != len(offline["vectors"]):
        errors.append(f"stored vector count {len(stored)} != {len(offline['vectors'])}")
    else:
        for s, o in zip(stored, offline["vectors"]):
            if (s.get("id"), s.get("unit"), s.get("expected"), s.get("actual"), s.get("ok")) != (
                o["id"], o["unit"], o["expected"], o["actual"], o["ok"]
            ):
                errors.append(f"stored vector mismatch {o['id']}")
    if errors:
        for e in errors:
            print(f"FAIL {e}")
        print(f"RESULT=FAIL errors={len(errors)}")
        return 1
    print(
        f"EVIDENCE_OK anchors={len(ANCHORS)} records={len(RECORD_CHECKS)} "
        f"vectors={offline['total']} exe_checks={evidence['verification']['exe_checks_total']} "
        f"RESULT=PASS"
    )
    return 0


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--exe", help="path to original shipping exe (never commit)")
    parser.add_argument("--check", action="store_true", help="verify all shipping-exe anchors and property records")
    parser.add_argument("--emit", action="store_true", help="verify and write evidence JSON")
    parser.add_argument("--out", help="evidence JSON output path (default analysis/gameplay/p15_agent8_u16_evidence.json)")
    parser.add_argument("--self-test", action="store_true", help="offline model vector self-test")
    parser.add_argument("--check-evidence", action="store_true", help="offline consistency check of committed evidence JSON")
    parser.add_argument("--check-data", action="store_true", help="offline check of cooked-data claims against repo extracted JSON")
    args = parser.parse_args(argv)

    if not (args.check or args.emit or args.self_test or args.check_evidence or args.check_data):
        parser.print_help()
        return 2

    rc = 0
    if args.self_test:
        vectors = run_model_vectors()
        print(
            f"SELF_TEST total={vectors['total']} passed={vectors['passed']} "
            f"failed={vectors['failed']} RESULT={'PASS' if vectors['failed'] == 0 else 'FAIL'}"
        )
        if vectors["failed"]:
            for v in vectors["vectors"]:
                if not v["ok"]:
                    print(f"  FAIL {v['id']} inputs={v['inputs']} expected={v['expected']} actual={v['actual']}")
            rc = 1

    if args.check or args.emit:
        exe = resolve_exe(args.exe)
        try:
            verify = verify_exe(exe)
        except Exception as exc:  # noqa: BLE001 - report exact path/error
            print(f"ERROR cannot verify exe {exe}: {exc}")
            return 1
        print(
            f"EXE sha256={verify['sha256']} size={verify['size']} "
            f"checks={verify['checks_passed']}/{verify['checks_total']} failed={verify['checks_failed']}"
        )
        for c in verify["checks"]:
            if not c["ok"]:
                print(f"  FAIL [{c['group']}] {c['name']} expected={c['expected']} actual={c['actual']}")
        print(f"RESULT={'PASS' if verify['checks_failed'] == 0 else 'FAIL'}")
        if verify["checks_failed"]:
            rc = 1
        if args.emit:
            vectors = run_model_vectors()
            evidence = build_evidence(verify, vectors)
            out = Path(args.out) if args.out else EVIDENCE_PATH
            out.parent.mkdir(parents=True, exist_ok=True)
            text = json.dumps(evidence, indent=2, ensure_ascii=True) + "\n"
            raw = text.encode("utf-8")
            out.write_bytes(raw)
            digest = hashlib.sha256(raw).hexdigest()
            print(f"WROTE {out} bytes={len(raw)} sha256={digest} vectors={vectors['passed']}/{vectors['total']}")
            if vectors["failed"]:
                rc = 1

    if args.check_evidence:
        rc = max(rc, check_evidence_file(EVIDENCE_PATH))

    if args.check_data:
        data = verify_cooked_data(REPO_ROOT)
        print(f"DATA checks={data['passed']}/{data['total']} failed={data['failed']}")
        for c in data["checks"]:
            if not c["ok"]:
                print(f"  FAIL {c['name']} expected={c['expected']!r} actual={c['actual']!r}")
        print(f"RESULT={'PASS' if data['failed'] == 0 else 'FAIL'}")
        if data["failed"]:
            rc = 1

    return rc


if __name__ == "__main__":
    sys.exit(main())
