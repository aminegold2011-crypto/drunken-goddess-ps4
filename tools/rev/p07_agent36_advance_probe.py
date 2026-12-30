#!/usr/bin/env python3
"""p07 helper U15 (agent-36): AdvanceCondition + GameLevel advancement / challenge /
key-item return chain - deterministic model + vector validator.

Native semantics were recovered from the shipping executable
(PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe, image base 0x140000000) with
Ghidra 12.2 headless decompilation plus capstone disassembly.  Every rule cites
the native implementation VA.  Stdlib only, deterministic output.

Run:
    python tools/rev/p07_agent36_advance_probe.py [--out PATH] [--check]
"""
from __future__ import annotations

import argparse
import copy
import hashlib
import json
import sys
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[2]
LEVELS_JSON = REPO_ROOT / "analysis" / "gameplay" / "extracted" / "data" / "game_levels.json"
KEY_ITEMS_JSON = REPO_ROOT / "analysis" / "gameplay" / "extracted" / "data" / "key_items.json"
DEFAULT_OUT = REPO_ROOT / "analysis" / "rev" / "p07_agent36_advance.json"

EXE = "PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe"

# PlayerProgress (BCS_MainGameProgressComponent / progress object) byte offsets
P_CURRENT_LEVEL = 0x19C
P_WIN_COUNT = 0x274
P_ROUND_INDEX = 0x26C
P_CLEARED_ROUND = 0x270
P_SKIP_RESOURCE = 0x238
P_SCRIPT_APPROVAL = 0x31A
P_DISABLE_AUTO_ADVANCE = 0x319
P_PENDING_WIN = 0x1DC
P_RETRY_LEVEL = 0x1B0

# BCS_GameLevelDataAsset offsets (object size 0x160)
A_LEVEL_INDEX = 0x28
A_ROUNDS = 0x30          # TArray<Round> stride 0x10 {InternalLevel,FamTableLevel,FamAlcoholMax,RerollCostBaseOverride}
A_CHALLENGE_SKIP = 0x40  # TArray<pair<int,int>> stride 8
A_REROLL_BASE = 0x50
A_KEY_ITEMS_LOST = 0x70  # TArray<FSoftObjectPtr> stride 0x28
A_KEY_ITEMS_RETURN = 0x80  # TArray<KeyItemReturnOnWin> stride 0x18 {int LevelWinCount; TArray KeyItems(+) }
A_ADVANCE_COND = 0x90    # bEnabled +0x90, bRequireScriptApproval +0x91, RequiredKeyItems +0x98 (count +0xa0), RequiredLevelWinCount +0xa8
A_BGM_BY_ALCOHOL = 0xB0

NATIVE_FUNCTIONS: list[dict[str, str]] = [
    {"va": "0x144e2e820", "name": "EvaluateAdvanceCondition(SearchMode*, Progress*, extraWins)", "rule": "level=min(CurrentGameLevel,Max); asset=GetGameLevelData(level); need asset+0x90; if asset+0x91==0 require RequiredLevelWinCount(+0xa8) <= winCount(+0x274)+extraWins else require SearchMode+0x31a!=0; every RequiredKeyItems(+0x98) resolved to KeyItemDataAsset key ID(+0x2c) must be in owned list(+0xc8)"},
    {"va": "0x144e2e9b0", "name": "IsFinalLevelCleared", "rule": "progress!=0 && maxLevel>0 && CurrentGameLevel>=maxLevel && EvaluateAdvanceCondition(extraWins=0)"},
    {"va": "0x144e35b20", "name": "TryAdvanceGameLevelOnRoundStart", "rule": "guard progress+0x319==0; old=CurrentGameLevel; if old<max && Eval(extraWins=0): SetCurrentGameLevel(old+1); asm-confirmed KeyItemsLostOnLevelStart read from NEW level asset; remove all occurrences from owned list; clear SearchMode+0x31a; returns 1 if advanced"},
    {"va": "0x144e12940", "name": "SetCurrentGameLevel(progress,n)", "rule": "clamp n to [1,max]; if changed store +0x19c, reset winCount +0x274=0, broadcast +0x120, mark dirty"},
    {"va": "0x144e08170", "name": "CanAdvanceChallengeRounds(progress,n)", "rule": "!client && holder && count>1 && CurrentGameLevel==max; scan asset+0x40 pairs, pair[0]==n, cost=pair[1]>=0, bEnabled, winCount+1>0, n>0, cost<=+0x238, RequiredLevelWinCount>0, win+n<=RequiredLevelWinCount"},
    {"va": "0x144e13590", "name": "TryAdvanceChallengeRounds(progress,a,b)", "rule": "same guards as CanAdvance + FUN_144e0a690(progress,a)==b; subtract b from +0x238 (broadcast +0x40); SetCurrentLevelWinCount(win+a); clear +0x1dc int=0 and +0x1e0 byte=0; mark dirty"},
    {"va": "0x144e0a690", "name": "ChallengeSkipLookup(progress,n)", "rule": "scan current level asset+0x40 pairs; return pair[1] for pair[0]==n else -1"},
    {"va": "0x144e12a30", "name": "SetCurrentLevelWinCount(progress,v)", "rule": "clamp >=0; store +0x274; +0x1a0=(CurrentRoundIndex%10==0); mark dirty"},
    {"va": "0x144e0b640", "name": "GetMaxGameLevel", "rule": "holder+0x2d0 count (+0x120), 0 when absent"},
    {"va": "0x144e0aec0", "name": "GetGameLevelData(progress,n)", "rule": "bounds 1..count on soft-ptr array holder+0x118 (stride 0x28); class check BCS_GameLevelDataAsset 0x144d0c0f0"},
    {"va": "0x144e0a880", "name": "GetCurrentGameLevelData", "rule": "GetGameLevelData(progress, CurrentGameLevel)"},
    {"va": "0x144e0c540", "name": "IsOnFinalLevelOfMultiLevelRun", "rule": "!client && holder && count>1 && CurrentGameLevel==count"},
    {"va": "0x144e2b060", "name": "GetReturnableKeyItemsOnCurrentWin(outTArray)", "rule": "target = winCount + (clearedRoundIndex < currentRoundIndex ? 1 : 0); current level asset KeyItemsReturnedOnWin entries matching LevelWinCount==target; resolve each KeyItem soft ptr, class check, key ID +0x2c; dedup"},
    {"va": "0x144e35a30", "name": "ReturnKeyItemOnCurrentWin(keyID)", "rule": "keyID==0 -> 0; absent from returnable list -> 0; already owned -> 1; else GrantKeyItem (return ignored), append keyID to pending +0xe8, return 1 (even if grant refused)"},
    {"va": "0x144e2e240", "name": "GrantKeyItem(searchMode,keyID)", "rule": "0 if IsOnFinalLevelOfMultiLevelRun or FindKeyItemByID(+0x370 map) null; special IDs notify MainGame; add to owned (+0xc8) if absent and always to ever-acquired (+0xd8); on first-ever acquisition resolve UnlockDrinksOnFirstGrant(+0x68) and notify; broadcast +0x58; return 1"},
    {"va": "0x144e342a0", "name": "RemoveKeyItem(searchMode,keyID)", "rule": "remove all occurrences from owned array (+0xc8/+0xd0), broadcast +0x58 if any removed"},
    {"va": "0x144e29b80", "name": "SetScriptApproval", "rule": "byte at +0x31a = 1 (cleared by TryAdvanceGameLevelOnRoundStart, ResetRunState and save load)"},
    {"va": "0x144e0f7e0", "name": "SetRetryContinueGameLevel(progress,n)", "rule": "if n>=1 && n<=max(1,count): progress+0x1b0=n, clear +0x1b4/+0x1b6/+0x1b8 bytes and +0x1c8 qword, return true"},
    {"va": "0x144e0add0", "name": "GetFamTableGameLevel", "rule": "!client && holder && count>1 && CurrentGameLevel==max; pending challenge +0x1dc==winCount+1 && +0x1e0!=0 -> 4; row=GetRoundData(asset,winCount+1); row.FamTableLevel>0 ? it : CurrentGameLevel"},
    {"va": "0x144e0b900", "name": "GetUpcomingFamTableGameLevel", "rule": "same guards; if +0x1dc!=winCount+1: row=GetRoundData(asset,winCount+1); row.InternalLevel>1 && +0x1d8 < row.InternalLevel -> 4"},
    {"va": "0x144e0a460", "name": "GetChallengeBGMGameLevel", "rule": "only final level of multi-level run; +0x1e4 in 1..count -> +0x1e4 else 0"},
    {"va": "0x144e0a7a0", "name": "GetClearedRoundIndex", "rule": "progress+0x270"},
    {"va": "0x144e0b760", "name": "GetRoundWinCount(roundIdx)", "rule": "TMap at +0x280 lookup, 0 when absent"},
    {"va": "0x144e05c10", "name": "AdvanceClearedRoundIndex", "rule": "clear +0x199 and pending +0x1dc/+0x1e0; if cleared<current: bump TMap[cleared] at +0x280, winCount++ (+0x274), cleared++, broadcast +0x110"},
    {"va": "0x144e0fe80", "name": "ResetClearedRoundIndex", "rule": "clear per-round map +0x280 via +0x3d8, set +0x41c=1, winCount=0, cleared=0, mark dirty +0xb0"},
    {"va": "0x144d90820", "name": "BCS_ChobiCondition_AdvanceConditionMetOnWin::Evaluate", "rule": "inline copy of evaluator without extraWins (asset+0x91 latch / RequiredLevelWinCount <= winCount, RequiredKeyItems owned)"},
    {"va": "0x144d91970", "name": "BCS_ChobiCondition_GameLevel::Evaluate", "rule": "Op byte at cond+0x38: 0 ==, 1 !=, 2 <, 3 <=, 4 > (Current<Value? per asm: Value<Current), 5 >=; Value int at cond+0x3c; Current=progress+0x19c"},
    {"va": "0x144d92410", "name": "BCS_ChobiCondition_LevelAdvanced::Evaluate", "rule": "MainGame +0x45a bLevelAdvancedOnThisStart byte"},
    {"va": "0x144d90b70", "name": "BCS_ChobiCondition_ChallengeCanAdvance10::Evaluate", "rule": "CanAdvanceChallengeRounds(progress,10)"},
    {"va": "0x144d90be0", "name": "BCS_ChobiCondition_ChallengeCanAdvance5::Evaluate", "rule": "CanAdvanceChallengeRounds(progress,5)"},
    {"va": "0x144d72660", "name": "BCS_ChobiCommand_ApproveLevelAdvance::Execute", "rule": "FUN_144e29b80 -> SearchMode+0x31a=1"},
    {"va": "0x144d72570", "name": "BCS_ChobiCommand_AdvanceChallengeRounds::Execute", "rule": "a=cmd+0x98 (Count, default 5 from ctor 0x144d72540); b=ChallengeSkipLookup(progress,a); TryAdvanceChallengeRounds(progress,a,b)"},
    {"va": "0x144d72e00", "name": "BCS_ChobiCommand_ContinueToGameLevelOnRetry::Execute", "rule": "client -> false; SetRetryContinueGameLevel(progress, cmd+0x98 (default 0))"},
    {"va": "0x144de6b00", "name": "GetRoundData(asset,idx1based)", "rule": "count==0 -> static default row 0x14793b880 (0,0,10,0); else clamp idx to [1,count], return &Rounds[(idx-1)] stride 0x10"},
    {"va": "0x144480680", "name": "IsClient", "rule": "returns 0 in this build (xor al,al; ret) - server/standalone path only"},
]


def sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def short_asset(ref: Any) -> str:
    """Soft object refs in the extracted JSON are {'asset': '/Game/...'}."""
    if isinstance(ref, dict):
        return ref.get("asset", "")
    return str(ref)


def asset_basename(path: str) -> str:
    return path.rsplit("/", 1)[-1] if path else ""


def key_id_from_asset(asset_path: str, key_items: dict[str, str]) -> str:
    return key_items.get(asset_basename(asset_path), "")


class Level:
    """Recovered BCS_GameLevelDataAsset view over the cooked extraction."""

    def __init__(self, raw: dict[str, Any], index: int, key_items: dict[str, str]):
        self.name = raw["name"]
        props = raw["properties"]
        # L1 has no serialized LevelIndex; array position 1..N is the level index.
        self.level_index = props.get("LevelIndex", index)
        self.enabled = True
        self.rounds = [
            {
                "InternalLevel": r.get("InternalLevel", 0),
                "FamTableLevel": r.get("FamTableLevel", 0),
                "FamAlcoholMax": r.get("FamAlcoholMax", 0),
                "RerollCostBaseOverride": r.get("RerollCostBaseOverride", 0),
            }
            for r in props.get("Rounds", [])
        ]
        self.challenge_skip = [tuple(p) for p in props.get("ChallengeSkipOptions", [])]
        self.reroll_cost_base = props.get("RerollCostBase", 0)
        ac = props.get("AdvanceCondition", {})
        self.adv_enabled = bool(ac.get("bEnabled", False))
        self.adv_require_script = bool(ac.get("bRequireScriptApproval", False))
        # bRequireScriptApproval absent == CDO default False (treated as "no serialized field" note)
        self.adv_req_win = int(ac.get("RequiredLevelWinCount", 0) or 0)
        self.adv_req_items = [
            key_id_from_asset(short_asset(k), key_items) for k in ac.get("RequiredKeyItems", [])
        ]
        self.lost_on_start = [
            key_id_from_asset(short_asset(k), key_items)
            for k in props.get("KeyItemsLostOnLevelStart", [])
        ]
        self.return_on_win = [
            {
                "LevelWinCount": int(e.get("LevelWinCount", 0)),
                "KeyItems": [
                    key_id_from_asset(short_asset(k), key_items) for k in e.get("KeyItems", [])
                ],
            }
            for e in props.get("KeyItemsReturnedOnWin", [])
        ]
        self.bgm_by_alcohol = props.get("BattleBGMByAlcohol", [])


class SearchMode:
    def __init__(self, owned: list[str] | None = None, ever: list[str] | None = None,
                 known_keys: set[str] | None = None):
        self.owned: list[str] = list(owned or [])
        self.ever: list[str] = list(ever or [])
        self.pending: list[str] = []
        self.events: list[str] = []
        self.script_approval = False  # +0x31a
        self.known_keys: set[str] = set(known_keys or [])  # FindKeyItemByID(+0x370) contents


class Progress:
    def __init__(self, levels: list[Level]):
        self.levels = levels
        self.current_level = 1  # +0x19c
        self.win_count = 0  # +0x274
        self.round_index = 0  # +0x26c
        self.cleared_round = 0  # +0x270
        self.skip_resource = 0  # +0x238
        self.disable_auto_advance = False  # +0x319
        self.pending_win = 0  # +0x1dc
        self.pending_flag = False  # +0x1e0
        self.retry_continue_level = 0  # +0x1b0
        self.challenge_bgm_level = 0  # +0x1e4
        self.upcoming_level_hint = 0  # +0x1d8
        self.level_advanced_this_start = False  # MainGame +0x45a
        self.round_wins: dict[int, int] = {}
        self.events: list[str] = []

    @property
    def max_level(self) -> int:
        return len(self.levels)

    def get_level_data(self, n: int) -> Level | None:
        if 1 <= n <= self.max_level:
            return self.levels[n - 1]
        return None

    def current_level_data(self) -> Level | None:
        return self.get_level_data(self.current_level)

    def get_round_data(self, idx_1based: int) -> dict[str, int]:
        asset = self.current_level_data()
        if asset is None or len(asset.rounds) == 0:
            return {"InternalLevel": 0, "FamTableLevel": 0, "FamAlcoholMax": 10, "RerollCostBaseOverride": 0}
        n = len(asset.rounds)
        i = idx_1based
        if i > n:
            i = n
        if i < 1:
            i = 1
        return asset.rounds[i - 1]

    def set_current_game_level(self, n: int) -> bool:
        n = max(1, min(n, self.max_level))
        if n == self.current_level:
            return False
        old = self.current_level
        self.current_level = n
        self.win_count = 0
        self.events.append(f"broadcast +0x120 {{{old},{n}}}")
        self.events.append("mark_dirty +0xb0")
        return True


class Game:
    def __init__(self, levels: list[Level], key_items: dict[str, str]):
        self.levels = levels
        self.key_items = key_items

    # ---- AdvanceCondition evaluator FUN_144e2e820 -----------------------
    def evaluate_advance_condition(self, sm: SearchMode, p: Progress, extra_wins: int = 0) -> bool:
        level = min(p.current_level, p.max_level)
        asset = p.get_level_data(level)
        if asset is None:
            return False
        if not asset.adv_enabled:
            return False
        if not asset.adv_require_script:
            if asset.adv_req_win > p.win_count + extra_wins:
                return False
        else:
            if not sm.script_approval:
                return False
        for key in asset.adv_req_items:
            if key not in sm.owned:
                return False
        return True

    def is_final_level_cleared(self, sm: SearchMode, p: Progress) -> bool:
        if p.max_level <= 0:
            return False
        if p.current_level < p.max_level:
            return False
        return self.evaluate_advance_condition(sm, p, 0)

    # ---- key items -------------------------------------------------------
    def is_on_final_level_of_multi_level_run(self, p: Progress) -> bool:
        return p.max_level > 1 and p.current_level == p.max_level

    def get_returnable_key_items_on_current_win(self, p: Progress) -> list[str]:
        asset = p.current_level_data()
        if asset is None:
            return []
        target = p.win_count + (1 if p.cleared_round < p.round_index else 0)
        out: list[str] = []
        for entry in asset.return_on_win:
            if entry["LevelWinCount"] != target:
                continue
            for key in entry["KeyItems"]:
                if key and key not in out:
                    out.append(key)
        return out

    def grant_key_item(self, sm: SearchMode, p: Progress, key: str) -> int:
        if self.is_on_final_level_of_multi_level_run(p):
            return 0
        if key not in sm.known_keys:
            return 0
        first = key not in sm.ever
        if key not in sm.owned:
            sm.owned.append(key)
        sm.ever.append(key)
        sm.events.append(f"broadcast +0x58 key={key} first={first}")
        return 1

    def return_key_item_on_current_win(self, sm: SearchMode, p: Progress, key: str) -> int:
        if not key:
            return 0
        returnable = self.get_returnable_key_items_on_current_win(p)
        if key not in returnable:
            return 0
        if key in sm.owned:
            return 1
        self.grant_key_item(sm, p, key)  # return value intentionally ignored by native
        sm.pending.append(key)
        return 1

    def remove_key_item(self, sm: SearchMode, key: str) -> bool:
        before = len(sm.owned)
        sm.owned = [k for k in sm.owned if k != key]
        removed = len(sm.owned) != before
        if removed:
            sm.events.append(f"broadcast +0x58 key={key} removed")
        return removed

    # ---- level advance ---------------------------------------------------
    def try_advance_game_level_on_round_start(self, sm: SearchMode, p: Progress) -> int:
        if p.disable_auto_advance:
            return 0
        old = p.current_level
        if old < p.max_level and self.evaluate_advance_condition(sm, p, 0):
            p.set_current_game_level(old + 1)
        if p.current_level != old:
            # asm-confirmed: NEW level asset supplies KeyItemsLostOnLevelStart
            asset = p.get_level_data(p.current_level)
            assert asset is not None
            for key in asset.lost_on_start:
                self.remove_key_item(sm, key)
            sm.script_approval = False
            p.level_advanced_this_start = True
            p.events.append(f"level_advanced {old}->{p.current_level} clear_script_approval")
            return 1
        sm.script_approval = False
        return 0

    # ---- challenge rounds ------------------------------------------------
    def challenge_skip_lookup(self, p: Progress, n: int) -> int:
        asset = p.current_level_data()
        if asset is None:
            return -1
        for a, b in asset.challenge_skip:
            if a == n:
                return b
        return -1

    def can_advance_challenge_rounds(self, p: Progress, n: int) -> bool:
        if p.max_level <= 1 or p.current_level != p.max_level:
            return False
        asset = p.current_level_data()
        if asset is None:
            return False
        cost = self.challenge_skip_lookup(p, n)
        if cost < 0:
            return False
        if not asset.adv_enabled:
            return False
        win = p.win_count + 1
        if win <= 0 or n <= 0:
            return False
        if cost > p.skip_resource:
            return False
        if asset.adv_req_win <= 0:
            return False
        if win + n > asset.adv_req_win:
            return False
        return True

    def try_advance_challenge_rounds(self, p: Progress, a: int, b: int) -> int:
        if p.max_level <= 1 or p.current_level != p.max_level:
            return 0
        asset = p.current_level_data()
        if asset is None or not asset.adv_enabled:
            return 0
        if self.challenge_skip_lookup(p, a) != b:
            return 0
        win = p.win_count + 1
        if win <= 0 or a <= 0 or b < 0 or b > p.skip_resource:
            return 0
        if asset.adv_req_win <= 0 or win + a > asset.adv_req_win:
            return 0
        old_res = p.skip_resource
        p.skip_resource -= b
        if p.skip_resource != old_res:
            p.events.append(f"broadcast +0x40 {{{old_res},{p.skip_resource}}}")
        # Native calls SetCurrentLevelWinCount(progress, winCount + a), i.e. target = old + a = win + a - 1
        p.win_count = win + a - 1
        p.pending_win = 0
        p.pending_flag = False
        p.events.append("mark_dirty +0xb0")
        return 1

    # ---- round / win-count helpers --------------------------------------
    def advance_cleared_round_index(self, p: Progress) -> None:
        p.pending_win = 0
        p.pending_flag = False
        if p.cleared_round < p.round_index:
            p.round_wins[p.cleared_round] = p.round_wins.get(p.cleared_round, 0) + 1
            p.win_count += 1
            old = p.cleared_round
            p.cleared_round += 1
            p.events.append(f"broadcast +0x110 {{{old},{p.cleared_round}}}")
            p.events.append("mark_dirty +0xb0")

    def reset_cleared_round_index(self, p: Progress) -> None:
        p.round_wins.clear()
        p.win_count = 0
        p.cleared_round = 0
        p.events.append("mark_dirty +0xb0")

    # ---- fam table / bgm level getters ----------------------------------
    def get_fam_table_game_level(self, p: Progress) -> int:
        if p.max_level <= 1 or p.current_level != p.max_level:
            return 0
        if p.pending_win == p.win_count + 1 and p.pending_flag:
            return 4
        row = p.get_round_data(p.win_count + 1)
        return row["FamTableLevel"] if row["FamTableLevel"] > 0 else p.current_level

    def get_upcoming_fam_table_game_level(self, p: Progress) -> int:
        if p.max_level <= 1 or p.current_level != p.max_level:
            return 0
        if p.pending_win != p.win_count + 1:
            row = p.get_round_data(p.win_count + 1)
            if row["InternalLevel"] > 1 and p.upcoming_level_hint < row["InternalLevel"]:
                return 4
        return 0

    def get_challenge_bgm_game_level(self, p: Progress) -> int:
        if p.max_level > 1 and p.current_level == p.max_level and 1 <= p.challenge_bgm_level <= p.max_level:
            return p.challenge_bgm_level
        return 0

    # ---- Chobi condition / command evaluators ---------------------------
    def chobi_condition_advance_condition_met_on_win(self, sm: SearchMode, p: Progress) -> bool:
        level = min(p.current_level, p.max_level)
        asset = p.get_level_data(level)
        if asset is None or not asset.adv_enabled:
            return False
        if not asset.adv_require_script:
            if asset.adv_req_win > p.win_count:
                return False
        else:
            if not sm.script_approval:
                return False
        return all(k in sm.owned for k in asset.adv_req_items)

    @staticmethod
    def chobi_condition_game_level(op: int, value: int, current: int) -> bool:
        if op == 0:
            return value == current
        if op == 1:
            return value != current
        # Jump table at 0x14448d34c, all cases `cmp edx(current), r8d(value)`:
        if op == 2:
            return current < value
        if op == 3:
            return current <= value
        if op == 4:
            return current > value
        if op == 5:
            return current >= value
        return False

    @staticmethod
    def chobi_command_approve_level_advance(sm: SearchMode) -> bool:
        sm.script_approval = True
        return True

    def chobi_command_advance_challenge_rounds(self, p: Progress, count: int) -> int:
        b = self.challenge_skip_lookup(p, count)
        return self.try_advance_challenge_rounds(p, count, b)

    @staticmethod
    def set_retry_continue_game_level(p: Progress, n: int) -> bool:
        limit = max(1, p.max_level)
        if 1 <= n <= limit:
            p.retry_continue_level = n
            return True
        return False

def clone_levels(levels: list[Level]) -> list[Level]:
    return [copy.deepcopy(lv) for lv in levels]


def run_vectors(levels: list[Level], key_items_by_name: dict[str, str], key_items_raw: dict[str, Any]) -> list[dict[str, Any]]:
    vectors: list[dict[str, Any]] = []

    def vec(vid: str, fixture: str, rule_va: list[str], checks: list[tuple[str, Any, Any]]) -> None:
        items = [
            {"name": n, "expected": e, "actual": a, "ok": json.dumps(e, sort_keys=True) == json.dumps(a, sort_keys=True)}
            for n, e, a in checks
        ]
        vectors.append({"id": vid, "fixture": fixture, "rule_va": rule_va, "checks": items,
                        "ok": all(i["ok"] for i in items)})

    known = set(key_items_by_name.values())
    all_keys_known = sorted(known)

    # --- V01: cooked asset audit (real data) ---------------------------------
    g = Game(levels, key_items_by_name)
    checks = [
        ("level_count", 5, len(levels)),
        ("level_indices", [1, 2, 3, 4, 5], [lv.level_index for lv in levels]),
        ("level_names", ["DA_GameLevel_01", "DA_GameLevel_02", "DA_GameLevel_03", "DA_GameLevel_04", "DA_GameLevel_05"], [lv.name for lv in levels]),
        ("round_counts", [3, 3, 3, 3, 99], [len(lv.rounds) for lv in levels]),
        ("adv_enabled", [True, True, True, True, True], [lv.adv_enabled for lv in levels]),
        ("adv_require_script", [False, False, True, False, False], [lv.adv_require_script for lv in levels]),
        ("adv_required_win_count", [0, 0, 3, 3, 99], [lv.adv_req_win for lv in levels]),
        ("adv_required_key_items", [["KEY_SILVER"], ["KEY_GOLD"], ["KEY_GODDESS_FRAGMENT"], [], []], [lv.adv_req_items for lv in levels]),
        ("key_items_lost_on_start", [[], [], ["KEY_SILVER", "KEY_GOLD"], [], []], [lv.lost_on_start for lv in levels]),
        ("key_items_returned_on_win", [[], [], [{"LevelWinCount": 3, "KeyItems": ["KEY_SILVER", "KEY_GOLD"]}], [], []], [lv.return_on_win for lv in levels]),
        ("challenge_skip_options", [[], [], [], [], []], [lv.challenge_skip for lv in levels]),
        ("l5_first_round", {"InternalLevel": 1, "FamTableLevel": 1, "FamAlcoholMax": 6, "RerollCostBaseOverride": 0}, levels[4].rounds[0]),
        ("l5_round_27", {"InternalLevel": 4, "FamTableLevel": 2, "FamAlcoholMax": 62, "RerollCostBaseOverride": 60}, levels[4].rounds[26]),
        ("l5_last_round", {"InternalLevel": 12, "FamTableLevel": 3, "FamAlcoholMax": 258, "RerollCostBaseOverride": 60}, levels[4].rounds[98]),
        ("key_item_ids", {"DA_KeyItem_GoddessFragment": "KEY_GODDESS_FRAGMENT", "DA_KeyItem_Gold": "KEY_GOLD", "DA_KeyItem_Silver": "KEY_SILVER"}, key_items_by_name),
        ("known_key_ids_count", 3, len(known)),
    ]
    vec("V01_cooked_asset_audit", "real_data", ["0x144d0c0f0", "0x144d053b0"], checks)

    # --- V02: AdvanceCondition evaluator (FUN_144e2e820) ---------------------
    def eval_case(cur: int, win: int, owned: list[str], approval: bool = False, extra: int = 0) -> bool:
        p = Progress(levels)
        p.current_level = cur
        p.win_count = win
        sm = SearchMode(owned=owned, ever=owned)
        sm.script_approval = approval
        return g.evaluate_advance_condition(sm, p, extra)

    checks = [
        ("L1_no_silver", False, eval_case(1, 0, [])),
        ("L1_silver", True, eval_case(1, 0, ["KEY_SILVER"])),
        ("L2_needs_gold", False, eval_case(2, 0, ["KEY_SILVER"])),
        ("L2_gold", True, eval_case(2, 0, ["KEY_SILVER", "KEY_GOLD"])),
        ("L3_no_approval_no_fragment", False, eval_case(3, 0, [])),
        ("L3_approval_no_fragment", False, eval_case(3, 0, [], approval=True)),
        ("L3_no_approval_fragment_win3", False, eval_case(3, 3, ["KEY_GODDESS_FRAGMENT"])),
        ("L3_approval_fragment_win0", True, eval_case(3, 0, ["KEY_GODDESS_FRAGMENT"], approval=True)),
        ("L4_win2", False, eval_case(4, 2, [])),
        ("L4_win3", True, eval_case(4, 3, [])),
        ("L4_win2_extra1", True, eval_case(4, 2, [], extra=1)),
        ("L5_win98", False, eval_case(5, 98, [])),
        ("L5_win99", True, eval_case(5, 99, [])),
        ("min_current_max_clamped", True, eval_case(7, 99, [])),
    ]
    vec("V02_advance_condition_evaluator", "real_data", ["0x144e2e820"], checks)

    # --- V03: IsFinalLevelCleared / Chobi AdvanceConditionMetOnWin -----------
    p = Progress(levels); p.current_level = 4; p.win_count = 3
    sm = SearchMode(owned=["KEY_GOLD"])
    p5 = Progress(levels); p5.current_level = 5; p5.win_count = 99
    sm5 = SearchMode(owned=[])
    p5short = Progress(levels); p5short.current_level = 5; p5short.win_count = 98
    g3 = Game(levels, key_items_by_name)
    sm3 = SearchMode(owned=["KEY_GODDESS_FRAGMENT"]); sm3.script_approval = True
    p3 = Progress(levels); p3.current_level = 3; p3.win_count = 0
    sm3_no = SearchMode(owned=["KEY_GODDESS_FRAGMENT"])
    checks = [
        ("final_not_at_L4", False, g.is_final_level_cleared(sm, p)),
        ("final_L5_win98", False, g.is_final_level_cleared(sm5, p5short)),
        ("final_L5_win99", True, g.is_final_level_cleared(sm5, p5)),
        ("chobi_win_L3_approval_fragment", True, g.chobi_condition_advance_condition_met_on_win(sm3, p3)),
        ("chobi_win_L3_no_approval", False, g.chobi_condition_advance_condition_met_on_win(sm3_no, p3)),
        ("chobi_win_L5_win99", True, g.chobi_condition_advance_condition_met_on_win(sm5, p5)),
    ]
    vec("V03_is_final_level_cleared_and_chobi_advance", "real_data", ["0x144e2e9b0", "0x144d90820"], checks)

    # --- V04: full real-data advance chain L1 -> L5 --------------------------
    g = Game(levels, key_items_by_name)
    p = Progress(levels)
    sm = SearchMode(owned=["KEY_SILVER", "KEY_SILVER"], ever=["KEY_SILVER", "KEY_SILVER"], known_keys=known)
    sm.script_approval = True
    ev: list[str] = []
    # L1 -> L2 (Silver required; duplicate Silver in owned stays, L2 loses none)
    r1 = g.try_advance_game_level_on_round_start(sm, p)
    ev.append(f"adv1={r1} cur={p.current_level} owned={sm.owned} approval={sm.script_approval}")
    # L2 needs Gold; give it, then advance -> L3 removes Silver and Gold (all occurrences)
    sm.owned.append("KEY_GOLD")
    ev.append(f"evalL2={g.evaluate_advance_condition(sm, p, 0)}")
    r2 = g.try_advance_game_level_on_round_start(sm, p)
    ev.append(f"adv2={r2} cur={p.current_level} owned={sm.owned} approval={sm.script_approval} win={p.win_count}")
    # L3 requires approval latch + Goddess Fragment
    ev.append(f"evalL3_no_approval={g.evaluate_advance_condition(sm, p, 0)}")
    g.chobi_command_approve_level_advance(sm)
    ev.append(f"evalL3_approval_no_fragment={g.evaluate_advance_condition(sm, p, 0)}")
    sm.owned.append("KEY_GODDESS_FRAGMENT")
    r3 = g.try_advance_game_level_on_round_start(sm, p)
    ev.append(f"adv3={r3} cur={p.current_level} owned={sm.owned} approval={sm.script_approval}")
    # L4 requires 3 wins
    p.win_count = 2
    ev.append(f"evalL4_win2={g.evaluate_advance_condition(sm, p, 0)}")
    p.win_count = 3
    r4 = g.try_advance_game_level_on_round_start(sm, p)
    ev.append(f"adv4={r4} cur={p.current_level} win={p.win_count} owned={sm.owned}")
    # L5 final level: 99 wins required
    ev.append(f"evalL5_win0={g.evaluate_advance_condition(sm, p, 0)}")
    p.win_count = 99
    ev.append(f"evalL5_win99={g.evaluate_advance_condition(sm, p, 0)}")
    r5 = g.try_advance_game_level_on_round_start(sm, p)
    ev.append(f"adv5_at_max={r5} cur={p.current_level} win={p.win_count}")
    expected = [
        "adv1=1 cur=2 owned=['KEY_SILVER', 'KEY_SILVER'] approval=False",
        "evalL2=True",
        "adv2=1 cur=3 owned=[] approval=False win=0",
        "evalL3_no_approval=False",
        "evalL3_approval_no_fragment=False",
        "adv3=1 cur=4 owned=['KEY_GODDESS_FRAGMENT'] approval=False",
        "evalL4_win2=False",
        "adv4=1 cur=5 win=0 owned=['KEY_GODDESS_FRAGMENT']",
        "evalL5_win0=False",
        "evalL5_win99=True",
        "adv5_at_max=0 cur=5 win=99",
    ]
    vec("V04_level_advance_chain_real_assets", "real_data",
        ["0x144e35b20", "0x144e12940", "0x144e2e820", "0x144d72660"], [("trace", expected, ev)])

    # --- V05: disable auto advance guard (+0x319) ----------------------------
    p = Progress(levels); p.disable_auto_advance = True
    sm = SearchMode(owned=["KEY_SILVER"], ever=["KEY_SILVER"], known_keys=known)
    r = g.try_advance_game_level_on_round_start(sm, p)
    vec("V05_disable_auto_level_advance", "real_data", ["0x144e35b20"],
        [("return", 0, r), ("current_level", 1, p.current_level)])

    # --- V06: key item return on win (real L3, non-final) --------------------
    g = Game(levels, key_items_by_name)
    p = Progress(levels); p.current_level = 3; p.win_count = 3; p.cleared_round = 0; p.round_index = 0
    sm = SearchMode(ever=["KEY_SILVER", "KEY_GOLD"], known_keys=known)
    checks = [
        ("target_at_round_start", 3, p.win_count + (1 if p.cleared_round < p.round_index else 0)),
        ("returnable_win3", ["KEY_SILVER", "KEY_GOLD"], g.get_returnable_key_items_on_current_win(p)),
    ]
    p2 = Progress(levels); p2.current_level = 3; p2.win_count = 2
    checks.append(("returnable_win2", [], g.get_returnable_key_items_on_current_win(p2)))
    p3 = Progress(levels); p3.current_level = 3; p3.win_count = 3; p3.cleared_round = 0; p3.round_index = 1
    checks.append(("returnable_midround_target4", [], g.get_returnable_key_items_on_current_win(p3)))
    r = g.return_key_item_on_current_win(sm, p, "KEY_SILVER")
    checks.append(("return_first", 1, r))
    checks.append(("owned_after_grant", ["KEY_SILVER"], sm.owned))
    checks.append(("pending_after_grant", ["KEY_SILVER"], sm.pending))
    r2 = g.return_key_item_on_current_win(sm, p, "KEY_SILVER")
    checks.append(("return_already_owned", 1, r2))
    checks.append(("pending_not_appended_when_owned", ["KEY_SILVER"], sm.pending))
    checks.append(("return_absent_key", 0, g.return_key_item_on_current_win(sm, p, "KEY_GOLD_UNKNOWN")))
    checks.append(("return_unknown_known_id_not_in_list", 0, g.return_key_item_on_current_win(sm, p, "KEY_GODDESS_FRAGMENT")))
    vec("V06_key_item_return_on_win_real_L3", "real_data",
        ["0x144e2b060", "0x144e35a30", "0x144e2e240"], checks)

    # --- V07: grant key item rules (real) ------------------------------------
    g = Game(levels, key_items_by_name)
    p = Progress(levels); p.current_level = 3
    sm = SearchMode(known_keys=known)
    r_unknown = g.grant_key_item(sm, p, "KEY_NOT_IN_TABLE")
    owned_after_unknown = list(sm.owned)
    r_grant = g.grant_key_item(sm, p, "KEY_GODDESS_FRAGMENT")
    owned_after_fragment = list(sm.owned)
    ever_after_fragment = list(sm.ever)
    has_after_grant = "KEY_GODDESS_FRAGMENT" in sm.owned
    r_remove = g.remove_key_item(sm, "KEY_GODDESS_FRAGMENT")
    owned_after_remove = list(sm.owned)
    r_remove_missing = g.remove_key_item(sm, "KEY_GODDESS_FRAGMENT")
    checks = [
        ("grant_unknown_id", 0, r_unknown),
        ("owned_after_unknown", [], owned_after_unknown),
        ("grant_fragment", 1, r_grant),
        ("owned_after_fragment", ["KEY_GODDESS_FRAGMENT"], owned_after_fragment),
        ("ever_after_fragment", ["KEY_GODDESS_FRAGMENT"], ever_after_fragment),
        ("has_key_item", True, has_after_grant),
        ("remove_key_item", True, r_remove),
        ("owned_after_remove", [], owned_after_remove),
        ("remove_missing", False, r_remove_missing),
    ]
    vec("V07_grant_remove_key_item_real", "real_data",
        ["0x144e2e240", "0x144e342a0", "0x144e2e7e0"], checks)

    # --- V08: synthetic final-level key item return quirk --------------------
    lv_syn = clone_levels(levels)
    lv_syn[4].return_on_win = [{"LevelWinCount": 1, "KeyItems": ["KEY_SILVER"]}]
    g_syn = Game(lv_syn, key_items_by_name)
    p = Progress(lv_syn); p.current_level = 5; p.win_count = 1; p.cleared_round = 0; p.round_index = 0
    sm = SearchMode(known_keys=known, ever=["KEY_SILVER"])
    r = g_syn.return_key_item_on_current_win(sm, p, "KEY_SILVER")
    checks = [
        ("returnable", ["KEY_SILVER"], g_syn.get_returnable_key_items_on_current_win(p)),
        ("return_returns_true_despite_blocked_grant", 1, r),
        ("owned_unchanged_on_final_level", [], sm.owned),
        ("ever_unchanged_on_final_level", ["KEY_SILVER"], sm.ever),
        ("pending_appended_on_final_level", ["KEY_SILVER"], sm.pending),
        ("direct_grant_blocked_final_level", 0, g_syn.grant_key_item(sm, p, "KEY_SILVER")),
    ]
    vec("V08_final_level_return_grant_quirk_synthetic", "synthetic_fixture_L5_returntable",
        ["0x144e35a30", "0x144e2e240", "0x144e0c540"], checks)

    # --- V09: ChallengeSkipOptions absent in shipped data --------------------
    g = Game(levels, key_items_by_name)
    p = Progress(levels); p.current_level = 5; p.win_count = 93; p.skip_resource = 5
    checks = [
        ("lookup5_absent", -1, g.challenge_skip_lookup(p, 5)),
        ("can_advance5_absent", False, g.can_advance_challenge_rounds(p, 5)),
        ("can_advance10_absent", False, g.can_advance_challenge_rounds(p, 10)),
        ("cmd_advance5_absent", 0, g.chobi_command_advance_challenge_rounds(p, 5)),
        ("skip_resource_unchanged", 5, p.skip_resource),
        ("win_count_unchanged", 93, p.win_count),
    ]
    vec("V09_challenge_skip_absent_in_cooked_data", "real_data",
        ["0x144e08170", "0x144e13590", "0x144d72570"], checks)

    # --- V10: synthetic ChallengeSkipOptions on cloned L5 --------------------
    lv_syn = clone_levels(levels)
    lv_syn[4].challenge_skip = [(5, 3), (10, 7)]
    g_syn = Game(lv_syn, key_items_by_name)
    p = Progress(lv_syn); p.current_level = 5; p.win_count = 93; p.skip_resource = 5
    p.pending_win = 99; p.pending_flag = True
    checks = [
        ("lookup5", 3, g_syn.challenge_skip_lookup(p, 5)),
        ("lookup10", 7, g_syn.challenge_skip_lookup(p, 10)),
        ("lookup7", -1, g_syn.challenge_skip_lookup(p, 7)),
        ("can5_win94_94plus5le99", True, g_syn.can_advance_challenge_rounds(p, 5)),
        ("can10_win94_104gt99", False, g_syn.can_advance_challenge_rounds(p, 10)),
        ("can7_no_option", False, g_syn.can_advance_challenge_rounds(p, 7)),
    ]
    # wrong cost -> rejected
    checks.append(("try_wrong_cost", 0, g_syn.try_advance_challenge_rounds(p, 5, 4)))
    checks.append(("state_unchanged_after_reject", [93, 5], [p.win_count, p.skip_resource]))
    # Chobi command Count=5 resolves cost 3 and applies
    r = g_syn.chobi_command_advance_challenge_rounds(p, 5)
    checks += [
        ("cmd_advance5_result", 1, r),
        ("win_count_after", 98, p.win_count),
        ("skip_resource_after", 2, p.skip_resource),
        ("pending_win_cleared", 0, p.pending_win),
        ("pending_flag_cleared", False, p.pending_flag),
        ("level_unchanged", 5, p.current_level),
    ]
    p2 = Progress(lv_syn); p2.current_level = 5; p2.win_count = 90; p2.skip_resource = 2
    checks.append(("can5_insufficient_resource", False, g_syn.can_advance_challenge_rounds(p2, 5)))
    p3 = Progress(lv_syn); p3.current_level = 4; p3.win_count = 93; p3.skip_resource = 5
    checks.append(("can5_not_final_level", False, g_syn.can_advance_challenge_rounds(p3, 5)))
    lv_dis = clone_levels(lv_syn); lv_dis[4].adv_enabled = False
    g_dis = Game(lv_dis, key_items_by_name)
    p4 = Progress(lv_dis); p4.current_level = 5; p4.win_count = 93; p4.skip_resource = 5
    checks.append(("can5_adv_disabled", False, g_dis.can_advance_challenge_rounds(p4, 5)))
    lv_zero = clone_levels(lv_syn); lv_zero[4].adv_req_win = 0
    g_zero = Game(lv_zero, key_items_by_name)
    p5 = Progress(lv_zero); p5.current_level = 5; p5.win_count = 0; p5.skip_resource = 5
    checks.append(("can5_reqwin_zero", False, g_zero.can_advance_challenge_rounds(p5, 5)))
    vec("V10_challenge_skip_options_synthetic", "synthetic_fixture_L5_skipoptions",
        ["0x144e08170", "0x144e13590", "0x144e0a690", "0x144d72570"], checks)

    # --- V11: Chobi GameLevel condition jump table ---------------------------
    g = Game(levels, key_items_by_name)
    cur = 3
    def ops(val: int) -> list[bool]:
        return [g.chobi_condition_game_level(op, val, cur) for op in range(8)]
    checks = [
        ("value_eq_current", [True, False, False, True, False, True, False, False], ops(3)),
        ("value_less", [False, True, False, False, True, True, False, False], ops(2)),
        ("value_greater", [False, True, True, True, False, False, False, False], ops(4)),
    ]
    vec("V11_chobi_game_level_condition_ops", "real_data", ["0x144d91970", "0x14448d300"], checks)

    # --- V12: retry continue game level command ------------------------------
    g = Game(levels, key_items_by_name)
    p = Progress(levels)
    checks = [
        ("n0", False, g.set_retry_continue_game_level(p, 0)),
        ("n1", True, g.set_retry_continue_game_level(p, 1)),
        ("stored1", 1, p.retry_continue_level),
        ("n5", True, g.set_retry_continue_game_level(p, 5)),
        ("stored5", 5, p.retry_continue_level),
        ("n6_rejected", False, g.set_retry_continue_game_level(p, 6)),
        ("stored_unchanged", 5, p.retry_continue_level),
    ]
    p_empty = Progress([])
    checks.append(("empty_levels_limit_is_1", True, g.set_retry_continue_game_level(p_empty, 1)))
    vec("V12_retry_continue_game_level", "real_data", ["0x144e0f7e0", "0x144d72e00"], checks)

    # --- V13: FamTable / BGM level getters on real L5 ------------------------
    g = Game(levels, key_items_by_name)
    def fam_checks(win: int, pending_win: int = 0, pending_flag: bool = False, hint: int = 0) -> tuple[int, int, int]:
        p = Progress(levels); p.current_level = 5; p.win_count = win
        p.pending_win = pending_win; p.pending_flag = pending_flag; p.upcoming_level_hint = hint
        p.challenge_bgm_level = 4
        return g.get_fam_table_game_level(p), g.get_upcoming_fam_table_game_level(p), g.get_challenge_bgm_game_level(p)
    checks = [
        ("win0_round1", [1, 0, 4], list(fam_checks(0))),
        ("win26_round27_fam2_internal4_hint0", [2, 4, 4], list(fam_checks(26))),
        ("win53_round54_fam3_internal7_hint0", [3, 4, 4], list(fam_checks(53))),
        ("win53_hint3_still_4", [3, 4, 4], list(fam_checks(53, hint=3))),
        ("win8_round9_internal2_hint0", [1, 4, 4], list(fam_checks(8, hint=0))),
        ("win8_round9_internal2_hint2", [1, 0, 4], list(fam_checks(8, hint=2))),
        ("pending_challenge_win1", [4, 0, 4], list(fam_checks(0, pending_win=1, pending_flag=True))),
    ]
    p_nf = Progress(levels); p_nf.current_level = 4; p_nf.challenge_bgm_level = 4
    checks.append(("non_final_all_zero", [0, 0, 0], [g.get_fam_table_game_level(p_nf), g.get_upcoming_fam_table_game_level(p_nf), g.get_challenge_bgm_game_level(p_nf)]))
    p_bgm = Progress(levels); p_bgm.current_level = 5; p_bgm.challenge_bgm_level = 0
    checks.append(("challenge_bgm_zero", 0, g.get_challenge_bgm_game_level(p_bgm)))
    vec("V13_famtable_and_challenge_bgm_levels", "real_data",
        ["0x144e0add0", "0x144e0b900", "0x144e0a460", "0x144de6b00"], checks)

    # --- V14: round data + cleared round index / win count bookkeeping -------
    g = Game(levels, key_items_by_name)
    p = Progress(levels); p.current_level = 5
    checks = [
        ("round_idx1", 6, p.get_round_data(1)["FamAlcoholMax"]),
        ("round_idx0_clamped_to_1", 6, p.get_round_data(0)["FamAlcoholMax"]),
        ("round_idx100_clamped_to_99", 258, p.get_round_data(100)["FamAlcoholMax"]),
    ]
    empty_lv = [Level({"name": "EMPTY", "properties": {}}, 1, key_items_by_name)]
    p_empty = Progress(empty_lv)
    checks.append(("empty_rounds_default_row", {"InternalLevel": 0, "FamTableLevel": 0, "FamAlcoholMax": 10, "RerollCostBaseOverride": 0}, p_empty.get_round_data(1)))
    p = Progress(levels); p.current_level = 5; p.round_index = 2; p.cleared_round = 0
    p.round_wins[0] = 7
    g.advance_cleared_round_index(p)
    checks += [
        ("after_first_clear", [1, 8, 1, 0], [p.cleared_round, p.round_wins[0], p.win_count, p.round_wins.get(1, 0)]),
    ]
    g.advance_cleared_round_index(p)
    checks.append(("after_second_clear", [2, 8, 1, 2], [p.cleared_round, p.round_wins[0], p.round_wins[1], p.win_count]))
    g.advance_cleared_round_index(p)
    checks.append(("no_clear_past_current_round", [2, 8, 1, 2], [p.cleared_round, p.round_wins[0], p.round_wins[1], p.win_count]))
    g.reset_cleared_round_index(p)
    checks.append(("after_reset", [0, 0, {}], [p.cleared_round, p.win_count, p.round_wins]))
    vec("V14_round_data_and_cleared_round_index", "real_data", ["0x144de6b00", "0x144e05c10", "0x144e0fe80"], checks)

    # --- V15: SetCurrentGameLevel clamp/reset --------------------------------
    g = Game(levels, key_items_by_name)
    p = Progress(levels); p.win_count = 5
    checks = [
        ("set_to_3_changed", True, p.set_current_game_level(3)),
        ("state_after_set3", [3, 0], [p.current_level, p.win_count]),
        ("set_to_3_again_unchanged", False, p.set_current_game_level(3)),
        ("clamp_low", True, p.set_current_game_level(-7)),
        ("state_low", [1, 0], [p.current_level, p.win_count]),
        ("clamp_high", True, p.set_current_game_level(99)),
        ("state_high", [5, 0], [p.current_level, p.win_count]),
    ]
    vec("V15_set_current_game_level_clamp", "real_data", ["0x144e12940"], checks)

    return vectors


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=str(DEFAULT_OUT))
    ap.add_argument("--check", action="store_true", help="verify on-disk JSON equals fresh render")
    args = ap.parse_args(argv)

    levels_raw = json.loads(LEVELS_JSON.read_text(encoding="utf-8"))
    keys_raw = json.loads(KEY_ITEMS_JSON.read_text(encoding="utf-8"))
    key_items_by_name = {a["name"]: a["properties"]["KeyItemID"] for a in keys_raw["assets"]}
    levels = [Level(a, i + 1, key_items_by_name) for i, a in enumerate(levels_raw["assets"])]

    vectors = run_vectors(levels, key_items_by_name, keys_raw)
    failed = [v["id"] for v in vectors if not v["ok"]]
    out = {
        "schema": "p07_agent36_advance_v1",
        "generated_by": "tools/rev/p07_agent36_advance_probe.py",
        "exe": EXE,
        "image_base": "0x140000000",
        "native_functions": NATIVE_FUNCTIONS,
        "inputs": [
            {"path": str(p.relative_to(REPO_ROOT)).replace("\\", "/"), "bytes": p.stat().st_size, "sha256": sha256_file(p)}
            for p in (LEVELS_JSON, KEY_ITEMS_JSON)
        ],
        "game_levels": [
            {
                "name": lv.name, "level_index": lv.level_index, "round_count": len(lv.rounds),
                "advance_condition": {
                    "bEnabled": lv.adv_enabled, "bRequireScriptApproval": lv.adv_require_script,
                    "RequiredLevelWinCount": lv.adv_req_win, "RequiredKeyItems": lv.adv_req_items,
                },
                "challenge_skip_options": [list(x) for x in lv.challenge_skip],
                "key_items_lost_on_level_start": lv.lost_on_start,
                "key_items_returned_on_win": lv.return_on_win,
            }
            for lv in levels
        ],
        "key_items": {
            a["name"]: {
                "key_id": a["properties"]["KeyItemID"],
                "unlock_drinks_on_first_grant": [short_asset(d) for d in a["properties"].get("UnlockDrinksOnFirstGrant", [])],
            }
            for a in keys_raw["assets"]
        },
        "vectors": vectors,
        "summary": {
            "vectors_total": len(vectors),
            "vectors_passed": len(vectors) - len(failed),
            "vectors_failed": len(failed),
            "checks_total": sum(len(v["checks"]) for v in vectors),
            "checks_passed": sum(1 for v in vectors for c in v["checks"] if c["ok"]),
            "real_data_vectors": sum(1 for v in vectors if v["fixture"] == "real_data"),
            "synthetic_vectors": sum(1 for v in vectors if v["fixture"] != "real_data"),
            "failed_ids": failed,
        },
        "unresolved": [
            "GameLevelDataAsset +0x54..+0x6f (VictoryCoinMultiplier / SoulDropCount / UniqueSoulDrawRate / SoulSpotCandidates) not used by this chain; property name<->offset mapping only inferred from rdata property order, not individually read.",
            "BCS_ChobiCommand_ContinueToGameLevelOnRetry property at cmd+0x98 has no entry in event_command_schema.json; recovered as default-0 retry level index via ctor 0x144d72dd0 and FUN_144e0f7e0.",
            "Caller-side trigger points of TryAdvanceGameLevelOnRoundStart (call sites 0x144d2aa8e/0x144df8428) and ReturnKeyItemOnCurrentWin (0x144d276d8/0x144d79760) not traced in this slice.",
            "ChallengeSkipOptions and KeyItemsReturnedOnWin-on-final-level vectors use synthetic fixtures because all five cooked assets leave those arrays empty on L5; real-data vectors cover the empty-array behavior.",
        ],
    }
    rendered = json.dumps(out, indent=1, ensure_ascii=False) + "\n"
    outp = Path(args.out)
    if args.check:
        if not outp.exists() or outp.read_text(encoding="utf-8") != rendered:
            print(f"FAIL: {outp} differs from fresh render", file=sys.stderr)
            return 1
    else:
        outp.parent.mkdir(parents=True, exist_ok=True)
        outp.write_text(rendered, encoding="utf-8", newline="\n")
    print(f"vectors={len(vectors)} failed={len(failed)} checks={out['summary']['checks_passed']}/{out['summary']['checks_total']} out={outp}")
    if failed:
        print("FAILED: " + ", ".join(failed), file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))

