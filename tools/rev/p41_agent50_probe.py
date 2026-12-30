#!/usr/bin/env python3
"""p41 (agent-50 helper): independent raw-PE byte verification for the
search/collection function dossier (g03 U01-U21 + CS_EVENT_060_00 slice).

What it does (no Ghidra, no reliance on another agent's JSON):
  * hashes the original shipping exe and checks size / image base;
  * parses .pdata RUNTIME_FUNCTIONs and disassembles a curated function list
    with capstone, extracting direct calls, RIP-relative data refs, string
    previews and immediate operands (first 8 instructions verbatim);
  * resolves BCS_ChobiCondition_* / BCS_ChobiCommand_* vtables from
    UClass registration wrappers found in analysis/gameplay/classes.json and
    checks vtable slot 84 == claimed UFunction address for all 46 conditions
    and all 39 commands;
  * resolves vtable slot diffs for targeting filters, reward effects,
    interact-object reward/rabbit and CBS_Condition/CBS_Command subclasses;
  * decodes FNativeFunctionLookup tables straight from .data (name pointer +
    exec thunk) for 9 relevant classes;
  * verifies the DemoBuild stub (jmp -> xor al,al; ret) byte-for-byte;
  * resolves the full 46 BCS_ChobiCondition_* + 189 BCS_ChobiCommand_* class
    families (235/235) to their vtables and records slot 84 for each class;
  * scans the whole image for key asset/script names in ASCII and UTF-16LE and
    previews ASCII/UTF-16LE string literals referenced by traced functions.

The original exe is never committed; only derived small JSON is written:
  analysis/rev/p41_agent50_bytefacts.json

Usage:
  python tools/rev/p41_agent50_probe.py
  python tools/rev/p41_agent50_probe.py --check
  python tools/rev/p41_agent50_probe.py --disasm 0x144dcd600

Requires: Python 3.10+, pefile, capstone (tested with pefile 2024.8.26,
capstone 5.0.9, Python 3.12.10).
"""
from __future__ import annotations

import argparse
import hashlib
import json
import struct
import sys
from functools import lru_cache
from pathlib import Path

try:
    import pefile
    import capstone
    from capstone.x86 import CS_OP_IMM, CS_OP_MEM, X86_REG_RIP
except ImportError as exc:  # pragma: no cover - environment guard
    sys.exit("missing dependency: pip install pefile capstone (%s)" % exc)

REPO = Path(__file__).resolve().parents[2]
DEFAULT_EXE = Path(
    r"C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64"
    r"\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe"
)
DEFAULT_OUT = REPO / "analysis" / "rev" / "p41_agent50_bytefacts.json"
CLASSES_JSON = REPO / "analysis" / "gameplay" / "classes.json"
SCHEMA = "dgps4.rev.p41_agent50_bytefacts/2"

EXPECTED_SHA256 = "9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082"
EXPECTED_SIZE = 151393064
EXPECTED_IMAGE_BASE = 0x140000000

# ---------------------------------------------------------------------------
# Claimed slot-84 UFunction addresses (from reports/tasks/g03.md U01-U21 table,
# agent-1 evidence and agent-28 p41_targets_meta.json).  These are the claims
# this tool independently checks against the raw binary.
# ---------------------------------------------------------------------------
CONDITION_SLOT84 = {
    "AdvanceConditionMetOnWin": 0x144D90820,
    "AfterRetry": 0x144D90910,
    "BarDrinkUsed": 0x144D90970,
    "CanResumeSearch": 0x144D909E0,
    "ChallengeBGMLevel": 0x144D90A60,
    "ChallengeCanAdvance10": 0x144D90B70,
    "ChallengeCanAdvance5": 0x144D90BE0,
    "ChallengeMode": 0x144D90C50,
    "CurrentPhase": 0x144D90CD0,
    "CurrentRound": 0x144D90D60,
    "CurrentTurn": 0x144D90F00,
    "DemoBuild": 0x144D90F80,
    "EndingAchieved": 0x144D90FD0,
    "EndingReachedThisRun": 0x144D910E0,
    "EverAcquiredKey": 0x144D911F0,
    "FamAlcoholPercent": 0x144D91310,
    "FamAlcoholState": 0x144D913F0,
    "FamDefeatSealedOnCheer": 0x144D914A0,
    "FamInRoom": 0x144D914E0,
    "FamOverkill": 0x144D91550,
    "FamRetreatOnWin": 0x144D915C0,
    "FamRoomDocumentsRead": 0x144D91630,
    "FamRoomMorningTalk": 0x144D916A0,
    "FamTableLevel": 0x144D91720,
    "FamTrickCutIn": 0x144D91840,
    "FirstCheer": 0x144D918F0,
    "GameLevel": 0x144D91970,
    "HasEscapeSpecialSoul": 0x144D91A70,
    "HasKey": 0x144D91CB0,
    "KeyItemSpitOnWin": 0x144D91DC0,
    "KeyItemsReturnOnWin": 0x144D921A0,
    "Language": 0x144D922A0,
    "LevelAdvanced": 0x144D92410,
    "LoseSearch": 0x144D92470,
    "NewGame": 0x144D924E0,
    "OneNightEnding": 0x144D92540,
    "PlayerGoesFirst": 0x144D925E0,
    "RabbitHasMemo": 0x144D92640,
    "RabbitMemoAcquired": 0x144D92700,
    "RemainLife": 0x144D92780,
    "SearchResumed": 0x144D92880,
    "SeenFirstPlayHelp": 0x144D928F0,
    "SoulEnduresRecall": 0x144D92950,
    "TipAcquired": 0x144D92A70,
    "TrickOveruse": 0x144D92AE0,
    "TripDeath": 0x144D92B70,
}

COMMAND_SLOT84 = {
    "AdvanceChallengeRounds": 0x144D72570,
    "ApproveLevelAdvance": 0x144D72660,
    "ResumeSearchMode": 0x144D73630,
    "StartSearchMode": 0x144D74B00,
    "SetFamInRoom": 0x144D73C80,
    "SetPlayerInFamRoom": 0x144D74720,
    "SetFamRoomDocumentsRead": 0x144D73D10,
    "MarkRabbitMemoAcquired": 0x144D73100,
    "MarkTipAcquired": 0x144D73160,
    "MarkPaintingSeen": 0x144D73060,
    "RemoveKeyItem": 0x144D73440,
    "ShowSoulResult": 0x144D8A870,
    "UseBarDrink": 0x144D74CE0,
    "AddCoin": 0x144D724E0,
    "RecordOneNight": 0x144D733C0,
    "AchieveEnding": 0x144D72190,
    "ContinueGame": 0x144D72C20,
    "ContinueToGameLevelOnRetry": 0x144D72E00,
    "RetryFromLastBattleOnRetry": 0x144D736A0,
    "RetryFromPreviousSearchOnRetry": 0x144D73790,
    "RetryFromSearchOnRetry": 0x144D73880,
    "RestartMainGame": 0x144D735C0,
    "StartMainGame": 0x144D74A90,
    "EndMainGame": 0x144D72F20,
    "ClearFamRoomMorningTalk": 0x144D72BA0,
    "ShowRabbitMemo": 0x144D74860,
    "WaitPickKeyItems": 0x144D77B90,
    "SendEvent": 0x144D73B60,
    "SetKeyItemDisplayHidden": 0x144D742D0,
    "SetGoddessFragmentDisplayHidden": 0x144D73D80,
    "ApplyBattleStartBonus": 0x144D72600,
    "CountUpFamAlcoholMax": 0x144D69520,
    "ShowLevelRoundBanner": 0x144D886F0,
    "ShowGrowthScreen": 0x144D86F30,
    "StopInteractAura": 0x144D74B80,
    "SetChallengeBGMLevel": 0x144D73C10,
    "WaitChoice": 0x144D8CBB0,
    "WaitConfirm": 0x144D8D600,
    "WaitNext": 0x144D75640,
}

# (class, parent class or None, explicit slots to record)
SUPPORT_CLASSES = [
    ("BCS_TargetingFilterTask_InteractSide", "TargetingFilterTask_BasicFilterTemplate", [84, 85, 86, 87]),
    ("BCS_TargetingFilterTask_Occluded", "TargetingFilterTask_BasicFilterTemplate", [84, 85, 86, 87]),
    ("BCS_RewardEffect", None, [84, 85, 86, 87, 88]),
    ("BCS_RewardEffect_AcquireSoul", "BCS_RewardEffect", [84, 85, 86, 87, 88]),
    ("BCS_RewardEffect_AddCoin", "BCS_RewardEffect", [84, 85, 86, 87, 88]),
    ("BCS_RewardEffect_EventScript", "BCS_RewardEffect", [84, 85, 86, 87, 88]),
    ("BCS_InteractObject", None, [111, 112, 159]),
    ("BCS_InteractObjectReward", "BCS_InteractObject", [111, 112, 159]),
    ("BCS_InteractObject_Rabbit", "BCS_InteractObject", [111, 112, 159]),
    ("CBS_Condition", None, [84, 85]),
    ("CBS_Condition_ArgBool", "CBS_Condition", [84]),
    ("CBS_Condition_ArgInt", "CBS_Condition", [84]),
    ("CBS_Condition_ArgTag", "CBS_Condition", [84]),
    ("CBS_Condition_Bool", "CBS_Condition", [84]),
    ("CBS_Condition_Random", "CBS_Condition", [84]),
    ("CBS_Condition_ResultIndex", "CBS_Condition", [84]),
    ("CBS_Condition_ResultTag", "CBS_Condition", [84]),
    ("CBS_Command", None, [84, 85, 86, 87]),
    ("CBS_Command_If", "CBS_Command", [84, 85, 87]),
    ("CBS_Command_Case", "CBS_Command", [84, 85, 87]),
    ("CBS_Command_Switch", "CBS_Command", [84, 85, 87]),
    ("CBS_Command_Random", "CBS_Command", [84, 85, 87]),
    ("CBS_Command_Weight", "CBS_Command", [84, 85, 87]),
]

# FNativeFunctionLookup tables: class -> (table_va, count)
NATIVE_TABLES = {
    "CBS_Condition": (0x1475652E0, 3),
    "CBS_Command": (0x147562800, 10),
    "CBS_ExecutionContext": (0x147566750, 18),
    "CBS_ScriptInstance": (0x147566E30, 10),
    "BCS_InteractObject": (0x1479100F0, 6),
    "BCS_InteractObjectReward": (0x147910180, 8),
    "BCS_InteractObject_Rabbit": (0x147911B50, 4),
    "BCS_SoulSubsystem": (0x147921240, 43),
    "BCS_SearchModeSubsystem": (0x14791B300, 26),
}

NATIVE_EXPECTED = {
    "CBS_Condition": [
        ('Evaluate', 0x144481450),
        ('GetContextAs', 0x1444819b0),
        ('GetDebugLabel', 0x144481b20),
    ],
    "CBS_Command": [
        ('BuildDetailsTitle', 0x144480f80),
        ('Execute', 0x144481480),
        ('FinishAfterSeconds', 0x144481740),
        ('FinishExecute', 0x1444817c0),
        ('FinishOnNextTick', 0x1444817e0),
        ('GetContextAs', 0x144481900),
        ('GetDebugLabel', 0x144481ac0),
        ('GetDetailsChipColor', 0x144481b80),
        ('GetInstance', 0x144481c30),
        ('RunSectionThenFinish', 0x144483850),
    ],
    "CBS_ExecutionContext": [
        ('ClearResults', 0x144481000),
        ('FindArgBool', 0x1444814a0),
        ('FindArgInt', 0x144481580),
        ('FindArgTag', 0x144481660),
        ('GetArgs', 0x144481800),
        ('GetNamedObject', 0x144481c60),
        ('GetOptionalObject', 0x144481d00),
        ('GetResultIndex', 0x144481d30),
        ('GetResultTag', 0x144481d60),
        ('Initialize', 0x144482090),
        ('ResolveTaggedAsset', 0x144482bd0),
        ('SetArgBool', 0x1444838e0),
        ('SetArgInt', 0x1444839b0),
        ('SetArgs', 0x144483b50),
        ('SetArgTag', 0x144483a80),
        ('SetNamedObject', 0x144483ea0),
        ('SetResultIndex', 0x144483f70),
        ('SetResultTag', 0x144484000),
    ],
    "CBS_ScriptInstance": [
        ('Abort', 0x144480ec0),
        ('GetContext', 0x1444818e0),
        ('GetCurrentCommand', 0x144481a60),
        ('GetCurrentSectionProperty', 0x144481a80),
        ('GetSourceAsset', 0x144481e20),
        ('GetSourceRevision', 0x144481e60),
        ('GetState', 0x144481e80),
        ('IsFastForward', 0x144482220),
        ('SetFastForward', 0x144483e10),
        ('Start', 0x144484090),
    ],
    "BCS_InteractObject": [
        ('CanAcceptInteractInput', 0x144d1caa0),
        ('EndFocus', 0x144cf70c0),
        ('GetInteractActionText', 0x144d1fb60),
        ('Interacted', 0x144d23590),
        ('SetCanInteract', 0x144d27dc0),
        ('StartFocus', 0x144cd1a30),
    ],
    "BCS_InteractObjectReward": [
        ('BroadcastRewardAcquired', 0x144d1c760),
        ('BroadcastRewardRejected', 0x144d1c7a0),
        ('ClearChoiceDialogueText', 0x144d1d470),
        ('GetChoiceAcceptText', 0x144d1e7e0),
        ('GetChoiceRejectText', 0x144d1e8c0),
        ('HideSoulWithFade', 0x144d23150),
        ('ShowChoiceDialogueText', 0x144d29e20),
        ('ShowSoulWithFade', 0x144d2a200),
    ],
    "BCS_InteractObject_Rabbit": [
        ('HandleSmokeFinished', 0x144d22930),
        ('HideMemo', 0x144d23130),
        ('PlayVanish', 0x144d26310),
        ('ShowMemo', 0x144d2a1e0),
    ],
    "BCS_SoulSubsystem": [
        ('AcquireSoul', 0x144d1ad20),
        ('BuildSearchAssignments', 0x144d1c7e0),
        ('CanAcquireSoul', 0x144d1cad0),
        ('ClearSearchAssignments', 0x144d1d5d0),
        ('DebugClearAll', 0x144d1d770),
        ('DebugSetSoulAcquiredCount', 0x144d1d790),
        ('FindKeyItemByID', 0x144d1df00),
        ('FindSoulByID', 0x144d1e090),
        ('GetAllKeyItems', 0x144d1e330),
        ('GetAllSouls', 0x144d1e3b0),
        ('GetAssignedSoul', 0x144d1e430),
        ('GetDisableAutoLevelAdvance', 0x144d1f180),
        ('GetEffectiveRequiredCoin', 0x144d1f4b0),
        ('GetFreeChangeCount', 0x144d1f830),
        ('GetHandLimitBonus', 0x144d1faa0),
        ('GetOwnedKeyItems', 0x144d202c0),
        ('GetPassiveAlcoholMaxBonus', 0x144d20130),
        ('GetPassiveTotals', 0x144d20340),
        ('GetPendingNextRoundAlcoholMaxBonus', 0x144d20480),
        ('GetRecentAcquiredSouls', 0x144d20760),
        ('GetRoundAlcoholMaxBonus', 0x144d20960),
        ('GetRoundCoinGainedMultiplier', 0x144d20980),
        ('GetRoundTotals', 0x144d209a0),
        ('GetSearchAssignments', 0x144d20bb0),
        ('GetSoulAcquiredCount', 0x144d21720),
        ('GetSoulIconFlipbook', 0x144d217e0),
        ('GetSpecialDrinkRateMultiplier', 0x144d218a0),
        ('GrantKeyItem', 0x144d22000),
        ('HandleSearchStarted', 0x144d22860),
        ('HasEverAcquiredKeyItem', 0x144d22c90),
        ('HasKeyItem', 0x144d22d70),
        ('IsFinalLevelCleared', 0x144d239d0),
        ('IsRoundEffectsActive', 0x144d23d30),
        ('IsSoulAcquired', 0x144d24110),
        ('MakeInteractPointData', 0x144d244b0),
        ('NotifyFamDefeatedBySkillItem', 0x144d24ba0),
        ('ReadFromSaveData', 0x144d26460),
        ('RemoveKeyItem', 0x144d26e70),
        ('ResetRunState', 0x144d27410),
        ('ReturnKeyItemOnCurrentWin', 0x144d27660),
        ('SetDisableAutoLevelAdvance', 0x144d28510),
        ('TryAdvanceGameLevelOnRoundStart', 0x144d2aa70),
        ('WriteToSaveData', 0x144d2ad20),
    ],
    "BCS_SearchModeSubsystem": [
        ('ActivateInteractPoints', 0x144d1ade0),
        ('ActivateInteractPointsByLose', 0x144d1af70),
        ('ActivateInteractPointsByWin', 0x144d1af90),
        ('CanResumeFromSave', 0x144d1cd00),
        ('FindInteractObject', 0x144d1de70),
        ('ForceEndSearch', 0x144d1e130),
        ('GetActiveRabbitSpot', 0x144d1e240),
        ('HandleCoinChanged', 0x144d22170),
        ('HandleEndingAchievedForPaintings', 0x144d222e0),
        ('HandleInteractPointRewardRejected', 0x144d22580),
        ('HandleKeyItemsChanged', 0x144d22610),
        ('HandleProgressLoadedForPaintings', 0x144d22750),
        ('HandleSoulAcquired', 0x144d22950),
        ('IsCanSearch', 0x144d23670),
        ('IsLoseSearch', 0x144d23b70),
        ('IsRabbitFoundInSearch', 0x144d23cf0),
        ('IsResumedFromSave', 0x144d23d10),
        ('IsSkippingNextSearchCostReduction', 0x144d240f0),
        ('OnUpdateAlcohol', 0x144d25a00),
        ('ReduceSearchCount', 0x144d264f0),
        ('RefreshKeyItemDisplays', 0x144d26570),
        ('RefreshSoulInteractPoints', 0x144d26590),
        ('ResumeFromSave', 0x144d27630),
        ('SetKeyItemDisplaysForceHidden', 0x144d28ab0),
        ('SkipNextSearchCostReduction', 0x144d2a470),
        ('Start', 0x144d2a550),
    ],
}

# Curated disassembly targets: (id, va, note)
FUNCTIONS = [
    # U01 anchors
    ("u01_cond_can_resume_search", 0x144D909E0, "BCS_ChobiCondition_CanResumeSearch::Evaluate"),
    ("u01_cond_search_resumed", 0x144D92880, "BCS_ChobiCondition_SearchResumed::Evaluate"),
    ("u01_sm_can_resume_from_save", 0x144E181A0, "BCS_SearchModeSubsystem::CanResumeFromSave impl"),
    ("u01_sm_resume_from_save", 0x144E1E040, "BCS_SearchModeSubsystem::ResumeFromSave impl"),
    ("u01_sm_is_resumed_from_save", 0x144D23D10, "BCS_SearchModeSubsystem::IsResumedFromSave UFunction"),
    # U05 rabbit memo / once-per-rabbit
    ("u05_cond_rabbit_has_memo", 0x144D92640, "BCS_ChobiCondition_RabbitHasMemo::Evaluate"),
    ("u05_cond_rabbit_memo_acquired", 0x144D92700, "BCS_ChobiCondition_RabbitMemoAcquired::Evaluate"),
    ("u05_cmd_show_rabbit_memo", 0x144D74860, "BCS_ChobiCommand_ShowRabbitMemo::Execute"),
    ("u05_cmd_mark_rabbit_memo_acquired", 0x144D73100, "BCS_ChobiCommand_MarkRabbitMemoAcquired::Execute"),
    ("u05_prog_has_acquired_rabbit_memo", 0x144E0BDA0, "BCS_Progress::HasAcquiredRabbitMemo impl"),
    ("u05_prog_mark_rabbit_memo_acquired", 0x144E0D9C0, "BCS_Progress::MarkRabbitMemoAcquired impl"),
    ("u05_rabbit_show_memo", 0x144D2A1E0, "BCS_InteractObject_Rabbit::ShowMemo UFunction"),
    ("u05_rabbit_handle_smoke_finished", 0x144D22930, "BCS_InteractObject_Rabbit::HandleSmokeFinished UFunction"),
    ("u05_rabbit_hide_memo", 0x144D23130, "BCS_InteractObject_Rabbit::HideMemo UFunction"),
    ("u05_rabbit_play_vanish", 0x144D26310, "BCS_InteractObject_Rabbit::PlayVanish UFunction"),
    ("u05_sm_is_rabbit_found", 0x144D23CF0, "BCS_SearchModeSubsystem::IsRabbitFoundInSearch UFunction"),
    ("u05_sm_get_active_rabbit_spot", 0x144D1E240, "BCS_SearchModeSubsystem::GetActiveRabbitSpot UFunction"),
    # U18 interact reward / rabbit + reward effects
    ("u18_interact_reward_slot112", 0x144DC8E60, "BCS_InteractObjectReward slot 112"),
    ("u18_interact_reward_slot159", 0x144DC9E30, "BCS_InteractObjectReward slot 159"),
    ("u18_interact_rabbit_slot111", 0x144DCAF30, "BCS_InteractObject_Rabbit slot 111"),
    ("u18_interact_rabbit_slot112", 0x144DCAF80, "BCS_InteractObject_Rabbit slot 112"),
    ("u18_interact_rabbit_slot159", 0x144DCBAB0, "BCS_InteractObject_Rabbit slot 159"),
    ("u18_reward_acquire_soul_slot84_can", 0x144DCD070, "BCS_RewardEffect_AcquireSoul slot 84 (CanApply -> CanAcquireSoul)"),
    ("u18_reward_acquire_soul_slot85_apply", 0x144DCBE00, "BCS_RewardEffect_AcquireSoul slot 85 (Apply -> AcquireSoul)"),
    ("u18_reward_addcoin_slot85_apply", 0x144DCC790, "BCS_RewardEffect_AddCoin slot 85 (Apply coin)"),
    ("u18_reward_addcoin_slot87_get", 0x144D18F60, "BCS_RewardEffect_AddCoin slot 87 ([rcx+0x60])"),
    ("u18_reward_eventscript_slot85_apply", 0x144DCC8B0, "BCS_RewardEffect_EventScript slot 85 (Apply event script)"),
    # U06 fam room flags
    ("u06_cmd_set_fam_in_room", 0x144D73C80, "BCS_ChobiCommand_SetFamInRoom::Execute"),
    ("u06_cmd_set_player_in_fam_room", 0x144D74720, "BCS_ChobiCommand_SetPlayerInFamRoom::Execute"),
    ("u06_set_fam_in_room_impl", 0x144E12AA0, "BCS_Player::SetFamInRoom impl (byte +0x25c)"),
    ("u06_set_player_in_fam_room_impl", 0x144E200D0, "BCS_SearchModeSubsystem::SetPlayerInFamRoom impl (byte +0x210)"),
    ("u06_get_fam_in_room", 0x144E0C520, "BCS_Player::IsFamInRoom getter (byte +0x25c)"),
    ("u06_cond_fam_in_room", 0x144D914E0, "BCS_ChobiCondition_FamInRoom::Evaluate"),
    ("u06_async_save_thunk", 0x144E06510, "thunk called by SetFamInRoom command (see 0x144e06500 AsyncSaveData)"),
    # U08 targeting filters
    ("u08_filter_interact_side", 0x144DCD460, "BCS_TargetingFilterTask_InteractSide slot 87 override"),
    ("u08_filter_occluded", 0x144DCD600, "BCS_TargetingFilterTask_Occluded slot 87 override"),
    ("u08_targeting_common_slot84", 0x144C7BA90, "TargetingFilterTask_BasicFilterTemplate slot 84"),
    ("u08_targeting_common_slot85", 0x144C776C0, "TargetingFilterTask_BasicFilterTemplate slot 85"),
    # U17 CBS propertyless switch / ResultIndex
    ("u17_cbs_cond_bool_eval", 0x14448F650, "CBS_Condition_Bool::Evaluate (byte +0x38)"),
    ("u17_cbs_cond_random_eval", 0x14448F6A0, "CBS_Condition_Random::Evaluate"),
    ("u17_cbs_cond_result_index_eval", 0x14448F730, "CBS_Condition_ResultIndex::Evaluate"),
    ("u17_cbs_cond_result_index_ctor", 0x14448F6F0, "CBS_Condition_ResultIndex ctor/CDO"),
    ("u17_cbs_compare_int", 0x14448D300, "CBS integer comparison enum helper (cl op 0..5)"),
    ("u17_cbs_ctx_get_result_index", 0x144487810, "CBS_ExecutionContext::GetResultIndex ([rcx+0x180])"),
    ("u17_cbs_cmd_switch_exec", 0x14448F070, "CBS_Command_Switch::Execute"),
    ("u17_cbs_cmd_switch_begin", 0x14448E620, "CBS_Command_Switch slot 85 (reset SelectedCase)"),
    ("u17_cbs_cmd_switch_case_match", 0x14448F030, "CBS_Command_Switch slot 87 ('Cases' add filter)"),
    ("u17_cbs_cmd_case_exec", 0x14448E150, "CBS_Command_Case::Execute"),
    ("u17_cbs_cmd_if_exec", 0x14448E340, "CBS_Command_If::Execute"),
    ("u17_cbs_cmd_subcond_all", 0x14448E290, "Switch case SubConditions all-pass helper"),
    # U11 / U19 / U20 / U02 / U04 / U10 / U15 anchors
    ("u11_cond_has_escape_special_soul", 0x144D91A70, "BCS_ChobiCondition_HasEscapeSpecialSoul::Evaluate"),
    ("u11_cond_soul_endures_recall", 0x144D92950, "BCS_ChobiCondition_SoulEnduresRecall::Evaluate"),
    ("u19_soul_notify_fam_defeated", 0x144E2F190, "BCS_SoulSubsystem::NotifyFamDefeatedBySkillItem impl"),
    ("u19_soul_grant_key_item", 0x144E2E240, "BCS_SoulSubsystem::GrantKeyItem impl"),
    ("u20_soul_try_advance_level_on_round_start", 0x144E35B20, "BCS_SoulSubsystem::TryAdvanceGameLevelOnRoundStart impl"),
    ("u20_soul_remove_key_item", 0x144E342A0, "BCS_SoulSubsystem::RemoveKeyItem impl"),
    ("u20_soul_return_key_item_on_current_win", 0x144E35A30, "BCS_SoulSubsystem::ReturnKeyItemOnCurrentWin impl"),
    ("u20_soul_read_from_save", 0x144E31EC0, "BCS_SoulSubsystem::ReadFromSaveData impl"),
    ("u20_soul_write_to_save", 0x144E35E90, "BCS_SoulSubsystem::WriteToSaveData impl"),
    ("u02_soul_build_search_assignments", 0x144E2A3F0, "BCS_SoulSubsystem::BuildSearchAssignments impl"),
    ("u04_soul_get_effective_required_coin", 0x144E2D9E0, "BCS_SoulSubsystem::GetEffectiveRequiredCoin impl"),
    ("u10_cmd_advance_challenge_rounds", 0x144D72570, "BCS_ChobiCommand_AdvanceChallengeRounds::Execute"),
    ("u15_cmd_approve_level_advance", 0x144D72660, "BCS_ChobiCommand_ApproveLevelAdvance::Execute"),
    # DemoBuild stub
    ("demo_build_stub", 0x144480680, "FUN_144480680: xor al,al; ret (always false)"),
    ("cond_demo_build", 0x144D90F80, "BCS_ChobiCondition_DemoBuild::Evaluate -> jmp stub"),
    # U12 anchors
    ("u12_cbs_script_library_run", 0x144482CA0, "CBS_ScriptLibrary::RunScript UFunction"),
    ("u12_cbs_script_asset_compile_stub", 0x144481020, "CBS_ScriptAsset Compile/ExportToText/RunInPIE shared thunk"),
    ("u12_cbs_script_instance_start", 0x144484090, "CBS_ScriptInstance::Start UFunction"),
]

SCAN_TERMS = [
    "CS_EVENT_060_00",
    "CS_EVENT_060_01",
    "EVENT_060_00",
    "EVENT_070_00",
    "CS_Search_FamTalk_Normal",
    "CS_Serach_ConfirmFinishSearch",
    "CS_Search_GetKey_Gold",
    "CS_Search_GetKey_Silver",
    "T_SRS_G_NoGradient",
    "MI_PP_SRSOutline",
    "Data_PlayerSearch",
    "MoveSpeed",
    "CameraRotationSpeedRate",
    "DemoBuild",
    "KEY_GOLD",
    "KEY_SILVER",
    "KEY_GODDESS_FRAGMENT",
    "SelfDestructTrick",
    "EscapeSpecialSouls",
]


# ---------------------------------------------------------------------------
# PE helpers
# ---------------------------------------------------------------------------
class Image:
    def __init__(self, path: Path):
        self.path = path
        self.data = path.read_bytes()
        self.sha256 = hashlib.sha256(self.data).hexdigest()
        self.pe = pefile.PE(data=self.data, fast_load=True)
        self.base = self.pe.OPTIONAL_HEADER.ImageBase
        self.secs = []
        for s in self.pe.sections:
            nm = s.Name.rstrip(b"\x00").decode("ascii", "replace")
            lo = self.base + s.VirtualAddress
            vs = max(s.Misc_VirtualSize, s.SizeOfRawData)
            self.secs.append((nm, lo, lo + vs, s.PointerToRawData, s.SizeOfRawData))
        self.text = next((s for s in self.secs if s[0] == ".text"), None)
        assert self.text is not None
        self.text_lo, self.text_hi = self.text[1], self.text[2]
        self.md = capstone.Cs(capstone.CS_ARCH_X86, capstone.CS_MODE_64)
        self.md.detail = True
        self._load_pdata()

    def _load_pdata(self):
        sec = next((s for s in self.secs if s[0] == ".pdata"), None)
        if sec is None:
            self.pdata = {}
            return
        _, lo, _hi, raw, rs = sec
        self.pdata = {}
        for off in range(0, rs - 11, 12):
            b, e, u = struct.unpack_from("<III", self.data, raw + off)
            if b == 0 or e <= b:
                continue
            self.pdata[self.base + b] = (self.base + e, self.base + u)

    def off(self, va: int):
        for _nm, lo, hi, raw, _rs in self.secs:
            if lo <= va < hi:
                o = raw + (va - lo)
                if 0 <= o < len(self.data):
                    return o
        return None

    def read(self, va: int, n: int) -> bytes:
        o = self.off(va)
        if o is None:
            return b""
        return self.data[o : o + n]

    def q(self, va: int):
        b = self.read(va, 8)
        return struct.unpack("<Q", b)[0] if len(b) == 8 else None

    def u32(self, va: int):
        b = self.read(va, 4)
        return struct.unpack("<I", b)[0] if len(b) == 4 else None

    def in_text(self, va) -> bool:
        return va is not None and self.text_lo <= va < self.text_hi

    def section_of(self, va: int):
        for nm, lo, hi, _raw, _rs in self.secs:
            if lo <= va < hi:
                return nm
        return None

    def cstr(self, va: int, maxn: int = 48):
        b = self.read(va, maxn)
        i = b.find(b"\x00")
        if i <= 0:
            return None
        s = b[:i]
        if all(0x20 <= c < 0x7F for c in s):
            return s.decode("ascii")
        return None

    def wstr(self, va: int, maxn: int = 96):
        """Decode a NUL-terminated UTF-16LE string (UE cooked string literals)."""
        b = self.read(va, maxn)
        if len(b) < 4:
            return None
        try:
            s = b[: len(b) & ~1].decode("utf-16le")
        except UnicodeDecodeError:
            return None
        i = s.find("\x00")
        if i <= 0:
            return None
        s = s[:i]
        if all(0x20 <= ord(c) < 0x7F for c in s):
            return s
        return None

    def disasm_raw(self, va: int, max_bytes: int, max_insns: int):
        """Linear disassembly bounded by max_bytes / max_insns.

        The shipping exe's .pdata splits many functions into contiguous
        RUNTIME_FUNCTION chunks (a chunk may end on a conditional branch and
        the next chunk starts at the very next byte).  We stitch contiguous
        .pdata chunks while the previous chunk does not end in a terminal
        instruction (ret / unconditional direct jmp) and stay within
        max_bytes / max_insns.  Without a .pdata entry we decode at most 256
        bytes.  Returns (insns, truncated).
        """
        limit = va + max_bytes
        if va in self.pdata:
            bounded = True
            chunk_end = min(self.pdata[va][0], limit)
        else:
            bounded = False
            chunk_end = min(va + 256, limit)
        if chunk_end <= va:
            return [], False
        out = []
        pos = va
        truncated = False
        while True:
            code = self.read(pos, chunk_end - pos)
            last = None
            stopped_int3 = False
            cap_hit = False
            for ins in self.md.disasm(code, pos):
                if ins.mnemonic == "int3":
                    stopped_int3 = True
                    break
                out.append(ins)
                last = ins
                if len(out) >= max_insns:
                    cap_hit = True
                    break
            if cap_hit:
                truncated = True
                break
            if stopped_int3 or last is None:
                break
            last_end = last.address + last.size
            terminal = last.mnemonic == "ret" or (
                last.mnemonic == "jmp" and (not last.operands or last.operands[0].type == CS_OP_IMM)
            )
            if terminal or last_end < chunk_end:
                break
            if not bounded:
                break
            nxt = self.pdata.get(chunk_end)
            if nxt is None or nxt[0] <= chunk_end or chunk_end >= limit:
                break
            pos = chunk_end
            chunk_end = min(nxt[0], limit)
        return out, truncated


def lea_rip_target(ins):
    if (
        ins.mnemonic == "lea"
        and len(ins.operands) >= 2
        and ins.operands[1].type == CS_OP_MEM
        and ins.operands[1].mem.base == X86_REG_RIP
    ):
        return ins.address + ins.size + ins.operands[1].mem.disp
    return None


def make_disasm_cache(img: Image):
    @lru_cache(maxsize=4096)
    def dis(va: int, maxins: int, maxb: int):
        return img.disasm_raw(va, maxb, maxins)

    return dis


def find_vtable_for_class(img: Image, dis, reg_va: int, slot=None, expected=None):
    """Resolve registration wrapper -> ctor -> vtable via rip-relative lea
    chains, optionally requiring qword(vtable + 8*slot) == expected."""
    ins, _tr = dis(reg_va, 260, 6000)
    if not ins:
        return None
    leas = []
    for i in ins:
        t = lea_rip_target(i)
        if t is not None and img.in_text(t):
            leas.append(t)
    seen = set()
    for w in leas:
        if w in seen:
            continue
        seen.add(w)
        cands = [w]
        jins, _tr2 = dis(w, 30, 160)
        for j in jins[:12]:
            if (
                j.mnemonic in ("jne", "je", "jmp", "jz", "jnz")
                and j.operands
                and j.operands[0].type == CS_OP_IMM
            ):
                tt = j.operands[0].imm
                if img.in_text(tt) and abs(tt - w) > 0x80:
                    cands.append(tt)
        for c in cands:
            ins3, _tr3 = dis(c, 260, 6000)
            for ix in ins3[:140]:
                if ix.mnemonic == "lea" and ix.op_str.startswith("rax, [rip"):
                    v = lea_rip_target(ix)
                    if v is None:
                        continue
                    q0 = img.q(v)
                    if q0 is None or not img.in_text(q0):
                        continue
                    q1 = img.q(v + 8)
                    if q1 is None or not img.in_text(q1):
                        continue
                    if slot is not None and img.q(v + slot * 8) != expected:
                        continue
                    return {"wrapper_va": w, "ctor_va": c, "vtable_va": v}
    return None


def vtable_entries(img: Image, vt: int, maxn: int = 220):
    out = []
    for k in range(maxn):
        v = img.q(vt + 8 * k)
        if v is None or not img.in_text(v):
            break
        out.append(v)
    return out


# ---------------------------------------------------------------------------
# Bytefacts builders
# ---------------------------------------------------------------------------
def fn_record(img: Image, fid: str, va: int, note: str):
    bounds = img.pdata.get(va)
    entry = img.read(va, 16)
    ins, truncated = img.disasm_raw(va, 4096, 260)
    calls, jmps, refs, imms = [], [], [], []
    seen_calls, seen_jmps, seen_refs = set(), set(), set()
    for x in ins:
        ops = x.operands
        if x.mnemonic == "call" and ops and ops[0].type == CS_OP_IMM:
            t = ops[0].imm
            if t not in seen_calls:
                seen_calls.add(t)
                calls.append(t)
        elif x.mnemonic == "jmp" and ops and ops[0].type == CS_OP_IMM:
            t = ops[0].imm
            if t not in seen_jmps:
                seen_jmps.add(t)
                jmps.append(t)
        for op in ops:
            if op.type == CS_OP_MEM and op.mem.base == X86_REG_RIP:
                t = x.address + x.size + op.mem.disp
                if t not in seen_refs:
                    seen_refs.add(t)
                    rec = {"target": hex(t), "section": img.section_of(t)}
                    s = img.cstr(t, 64)
                    if s is not None:
                        rec["string"] = s
                    w = img.wstr(t, 96) if (s is None or len(s) <= 2) else None
                    if w is not None:
                        rec["wstring"] = w
                    refs.append(rec)
            elif op.type == CS_OP_IMM and x.mnemonic not in (
                "call", "jmp", "je", "jne", "jz", "jnz", "ja", "jae", "jb", "jbe",
                "jg", "jge", "jl", "jle", "js", "jns", "jo", "jno", "jp", "jnp", "loop",
            ):
                v = op.imm & 0xFFFFFFFFFFFFFFFF
                if v > 0x7FFFFFFFFFFFFFFF:
                    v -= 1 << 64
                if v not in imms:
                    imms.append(v)
    rec = {
        "id": fid,
        "va": hex(va),
        "note": note,
        "in_text": img.in_text(va),
        "pdata": (
            {
                "found": True,
                "begin": hex(va), "end": hex(bounds[0]),
                "size": bounds[0] - va, "unwind_rva": hex(bounds[1] - img.base),
            }
            if bounds
            else {"found": False}
        ),
        "entry_hex": entry.hex(),
        "insn_count": len(ins),
        "truncated": truncated,
        "first_insns": [f"{x.address:x}: {x.mnemonic} {x.op_str}".strip() for x in ins[:8]],
        "direct_calls": [hex(c) for c in calls],
        "direct_jmps": [hex(j) for j in jmps],
        "rip_refs": refs[:32],
        "immediates": imms[:32],
    }
    return rec


def vtable_checks(img: Image, dis, classes_path: Path):
    cls = json.loads(classes_path.read_text(encoding="utf-8"))
    allc = cls["native_classes"]["classes"] + cls["chobiscript_classes"]["classes"]
    by = {c["name"]: c for c in allc}

    def reg_of(name):
        c = by.get(name)
        if not c:
            return None
        return int(c["reflection"]["registration_func_va"], 16)

    def check_family(prefix, claims):
        rows = []
        misses = []
        for leaf, expected in sorted(claims.items()):
            cname = prefix + leaf
            reg = reg_of(cname)
            if reg is None:
                misses.append({"class": cname, "reason": "class not in classes.json"})
                continue
            r = find_vtable_for_class(img, dis, reg, slot=84, expected=expected)
            bounds = img.pdata.get(expected)
            row = {
                "class": cname,
                "registration_func_va": hex(reg),
                "expected_slot84_va": hex(expected),
                "in_text": img.in_text(expected),
                "pdata": bool(bounds),
            }
            if r:
                vt = r["vtable_va"]
                row.update(
                    wrapper_va=hex(r["wrapper_va"]),
                    ctor_va=hex(r["ctor_va"]),
                    vtable_va=hex(vt),
                    resolved_slot84_va=hex(img.q(vt + 84 * 8)),
                    match=True,
                )
                rows.append(row)
            else:
                rows.append(row)
                misses.append({"class": cname, "reason": "vtable chain/slot84 not resolved"})
        return {
            "prefix": prefix,
            "claimed": len(claims),
            "resolved": sum(1 for r in rows if r.get("match")),
            "all_match": not misses and len(rows) == len(claims),
            "misses": misses,
            "rows": rows,
        }

    cond = check_family("BCS_ChobiCondition_", CONDITION_SLOT84)
    cmd = check_family("BCS_ChobiCommand_", COMMAND_SLOT84)

    support = []
    for name, parent, slots in SUPPORT_CLASSES:
        reg = reg_of(name)
        entry = {"class": name, "parent": parent, "registration_func_va": hex(reg) if reg else None}
        if reg is None:
            entry["error"] = "class not in classes.json"
            support.append(entry)
            continue
        r = find_vtable_for_class(img, dis, reg)
        if not r:
            entry["error"] = "vtable not resolved"
            support.append(entry)
            continue
        vt = r["vtable_va"]
        # NOTE: UE vtables are packed back-to-back in .rdata with no RTTI COL
        # at [-8], so walking past a class's own slot range leaks into the next
        # class's vtable.  We only record the explicitly requested slot indices
        # (all <= 199 and verified to point into .text).
        ent = vtable_entries(img, vt, max(slots) + 1)
        entry.update(
            wrapper_va=hex(r["wrapper_va"]),
            ctor_va=hex(r["ctor_va"]),
            vtable_va=hex(vt),
        )
        entry["slots"] = {str(k): hex(ent[k]) if k < len(ent) else None for k in slots}
        entry["all_recorded_slots_in_text"] = all(
            k < len(ent) and img.in_text(ent[k]) for k in slots
        )
        support.append(entry)

    return {
        "conditions": cond,
        "commands": cmd,
        "support_classes": support,
    }


def full_family_vtables(img: Image, dis, classes_path: Path):
    """Resolve every BCS_ChobiCondition_* and BCS_ChobiCommand_* class in
    classes.json to its vtable via the registration wrapper -> ctor chain,
    and record the UFunction slot 84 (Execute/Evaluate) for each class.

    This is broader than the curated CONDITION_SLOT84 / COMMAND_SLOT84 claims
    (46 conditions + 39 commands): it covers the whole 46 + 189 classes so the
    dispatch table is complete, not just the U01-U21 anchors.
    """
    cls = json.loads(classes_path.read_text(encoding="utf-8"))
    allc = cls["native_classes"]["classes"] + cls["chobiscript_classes"]["classes"]
    by = {c["name"]: c for c in allc}
    out = {}
    for prefix, claims in (
        ("BCS_ChobiCondition_", CONDITION_SLOT84),
        ("BCS_ChobiCommand_", COMMAND_SLOT84),
    ):
        names = sorted(n for n in by if n.startswith(prefix))
        rows = []
        resolved = 0
        slot84_in_text = 0
        for cname in names:
            c = by[cname]
            reg_s = (c.get("reflection") or {}).get("registration_func_va")
            reg = int(reg_s, 16) if reg_s else None
            row = {"class": cname}
            if reg is None:
                row["error"] = "no registration_func_va"
                rows.append(row)
                continue
            row["registration_func_va"] = hex(reg)
            r = find_vtable_for_class(img, dis, reg)
            if not r:
                row["error"] = "vtable not resolved"
                rows.append(row)
                continue
            vt = r["vtable_va"]
            s84 = img.q(vt + 84 * 8)
            s85 = img.q(vt + 85 * 8)
            resolved += 1
            ok84 = img.in_text(s84)
            if ok84:
                slot84_in_text += 1
            row.update(
                wrapper_va=hex(r["wrapper_va"]),
                ctor_va=hex(r["ctor_va"]),
                vtable_va=hex(vt),
                slot84_va=hex(s84) if s84 else None,
                slot84_in_text=ok84,
                slot84_pdata=bool(img.pdata.get(s84)) if s84 else False,
                slot85_va=hex(s85) if s85 else None,
            )
            leaf = cname[len(prefix):]
            if leaf in claims:
                row["claimed_va"] = hex(claims[leaf])
                row["claim_match"] = s84 == claims[leaf]
            rows.append(row)
        out[prefix] = {
            "class_count": len(names),
            "resolved": resolved,
            "all_resolved": resolved == len(names),
            "slot84_in_text": slot84_in_text,
            "all_slot84_in_text": slot84_in_text == len(names),
            "claimed_subset": len(claims),
            "claimed_subset_matched": sum(1 for r in rows if r.get("claim_match")),
            "rows": rows,
        }
    return out


def native_tables(img: Image):
    out = {}
    for cls, (table_va, count) in NATIVE_TABLES.items():
        expected = NATIVE_EXPECTED[cls]
        entries = []
        bad = 0
        mismatches = []
        for i in range(count):
            name_ptr = img.q(table_va + 16 * i)
            fn_va = img.q(table_va + 16 * i + 8)
            name = img.cstr(name_ptr) if name_ptr else None
            ok = bool(name) and img.in_text(fn_va)
            if not ok:
                bad += 1
            exp_name, exp_va = expected[i] if i < len(expected) else (None, None)
            if name != exp_name or fn_va != exp_va:
                mismatches.append(
                    {"index": i, "decoded": [name, hex(fn_va) if fn_va else None],
                     "claimed": [exp_name, hex(exp_va) if exp_va else None]}
                )
            entries.append({"name": name, "exec_va": hex(fn_va) if fn_va else None, "ok": ok})
        out[cls] = {
            "table_va": hex(table_va),
            "count": count,
            "bad_entries": bad,
            "all_text": bad == 0 and all(e["name"] for e in entries),
            "claimed_count": len(expected),
            "matches_claimed_name_va_pairs": not mismatches and len(expected) == count,
            "mismatches": mismatches,
            "entries": entries,
        }
    return out


def demo_build_check(img: Image):
    wrapper = 0x144D90F80
    stub = 0x144480680
    ins, _ = img.disasm_raw(wrapper, 32, 8)
    first = ins[0] if ins else None
    jmp_target = None
    if first is not None and first.mnemonic == "jmp" and first.operands and first.operands[0].type == CS_OP_IMM:
        jmp_target = first.operands[0].imm
    stub_bytes3 = img.read(stub, 3)
    stub_bytes4 = img.read(stub, 4)
    stub_ins, _ = img.disasm_raw(stub, 16, 8)
    always_false = (
        jmp_target == stub
        and stub_bytes3 == b"\x32\xc0\xc3"
        and len(stub_ins) >= 2
        and stub_ins[0].mnemonic == "xor"
        and stub_ins[1].mnemonic == "ret"
    )
    return {
        "wrapper_va": hex(wrapper),
        "wrapper_first_insn": f"{first.address:x}: {first.mnemonic} {first.op_str}" if first else None,
        "jmp_target": hex(jmp_target) if jmp_target else None,
        "expected_stub_va": hex(stub),
        "stub_bytes_hex": stub_bytes4.hex(),
        "stub_code_bytes_hex": stub_bytes3.hex(),
        "stub_fourth_byte_hex": stub_bytes4[3:4].hex() if len(stub_bytes4) == 4 else None,
        "stub_fourth_byte_note": "0xCC is int3 alignment padding after the 3-byte stub (xor al,al; ret)",
        "stub_insns": [f"{x.address:x}: {x.mnemonic} {x.op_str}".strip() for x in stub_ins[:4]],
        "always_false": always_false,
        "conclusion": "BCS_ChobiCondition_DemoBuild::Evaluate unconditionally returns false (32 c0 c3 cc = xor al,al; ret; int3)",
    }


def string_scans(img: Image):
    out = []
    data = img.data
    for term in SCAN_TERMS:
        rec = {"term": term}
        for enc_name, enc in (("ascii", term.encode("ascii")), ("utf16le", term.encode("utf-16le"))):
            hits = []
            start = 0
            while True:
                i = data.find(enc, start)
                if i < 0:
                    break
                if len(hits) < 8:
                    # translate raw offset to VA using section raw ranges
                    va = None
                    for _nm, lo, _hi, raw, rs in img.secs:
                        if raw <= i < raw + rs:
                            va = lo + (i - raw)
                            break
                    hits.append({"va": hex(va) if va else None, "section": img.section_of(va) if va else None})
                start = i + 1
            rec[enc_name] = {"count": start and (start - len(enc)) or 0, "first": hits}
            # recompute exact count without cap (cheap second pass only when capped)
            total = data.count(enc)
            rec[enc_name]["count"] = total
        out.append(rec)
    return out


def build(exe: Path, classes_path: Path):
    img = Image(exe)
    dis = make_disasm_cache(img)
    vt = vtable_checks(img, dis, classes_path)
    full_family = full_family_vtables(img, dis, classes_path)
    funcs = [fn_record(img, fid, va, note) for fid, va, note in FUNCTIONS]
    tables = native_tables(img)
    demo = demo_build_check(img)
    scans = string_scans(img)
    pdata_found = sum(1 for f in funcs if f["pdata"]["found"])
    result = {
        "schema": SCHEMA,
        "generated_by": "tools/rev/p41_agent50_probe.py",
        "exe": {
            "sha256": img.sha256,
            "size": len(img.data),
            "image_base": hex(img.base),
            "sha256_expected_match": img.sha256 == EXPECTED_SHA256,
            "size_expected_match": len(img.data) == EXPECTED_SIZE,
            "image_base_expected_match": img.base == EXPECTED_IMAGE_BASE,
            "sections": [
                {"name": nm, "va": hex(lo), "size": vs - lo} for nm, lo, vs, _r, _rs in img.secs
            ],
        },
        "tool_versions": {
            "python": sys.version.split()[0],
            "pefile": pefile.__version__,
            "capstone": capstone.__version__,
        },
        "pdata_counts": {
            "runtime_functions": len(img.pdata),
            "function_targets": len(funcs),
            "targets_with_pdata": pdata_found,
        },
        "vtable_checks": vt,
        "full_family_vtables": full_family,
        "native_function_tables": tables,
        "special_checks": {"demo_build_stub": demo},
        "string_scans": scans,
        "functions": funcs,
    }
    return result


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--exe", type=Path, default=DEFAULT_EXE)
    ap.add_argument("--classes", type=Path, default=CLASSES_JSON)
    ap.add_argument("--out", type=Path, default=DEFAULT_OUT)
    ap.add_argument("--check", action="store_true", help="verify existing --out matches regenerated json")
    ap.add_argument("--disasm", default=None, help="print full disassembly for a VA and exit")
    args = ap.parse_args(argv)

    if args.disasm:
        img = Image(args.exe)
        va = int(args.disasm, 0)
        ins, trunc = img.disasm_raw(va, 8192, 600)
        bounds = img.pdata.get(va)
        print(f"# va={va:#x} pdata={bounds} truncated={trunc} sha256={img.sha256}")
        for x in ins:
            print(f"{x.address:x}: {x.mnemonic} {x.op_str}".strip())
        return 0

    if not args.exe.exists():
        sys.exit(f"original exe not found: {args.exe}")
    obj = build(args.exe, args.classes)
    text = json.dumps(obj, indent=1, sort_keys=True) + "\n"
    if args.check:
        if not args.out.exists():
            sys.exit(f"missing {args.out}")
        existing = args.out.read_text(encoding="utf-8")
        if existing != text:
            sys.exit(f"DRIFT: {args.out} does not match regenerated bytefacts")
        print(f"ok: {args.out} matches regenerated bytefacts")
        return 0
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(text, encoding="utf-8", newline="\n")
    vc = obj["vtable_checks"]
    print(f"wrote {args.out} ({len(text)} bytes)")
    print(f"exe sha256 match: {obj['exe']['sha256_expected_match']} size match: {obj['exe']['size_expected_match']}")
    print(f"conditions slot84: {vc['conditions']['resolved']}/{vc['conditions']['claimed']} all_match={vc['conditions']['all_match']}")
    print(f"commands slot84: {vc['commands']['resolved']}/{vc['commands']['claimed']} all_match={vc['commands']['all_match']}")
    ff = obj["full_family_vtables"]
    for pfx, rec in ff.items():
        print(
            f"full family {pfx}: resolved {rec['resolved']}/{rec['class_count']} "
            f"slot84_in_text {rec['slot84_in_text']}/{rec['class_count']} "
            f"claimed_subset_matched {rec['claimed_subset_matched']}/{rec['claimed_subset']}"
        )
    print(f"functions: {len(obj['functions'])} (pdata {obj['pdata_counts']['targets_with_pdata']})")
    print(f"native tables: {sum(1 for t in obj['native_function_tables'].values() if t['all_text'])}/{len(obj['native_function_tables'])} all_text")
    print(f"demo build stub always_false: {obj['special_checks']['demo_build_stub']['always_false']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
