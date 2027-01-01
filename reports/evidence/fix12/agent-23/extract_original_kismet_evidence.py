#!/usr/bin/env python3
"""fix12 helper agent-23: regenerate compact original-Kismet lifecycle evidence.

Reads the original UE 5.8 shipping assets through tools/gameplay/state_probe
(CUE4Parse, Kismet bytecode listing) and emits a small, reviewable JSON file
for the par03 lifecycle mismatches (F1/F2/F5/F7) with exact global offsets.

The raw state_probe JSON is NOT committed (it contains large raw Kismet
listings derived from the original game). Run this script to regenerate it
from C:\\dgps4-cache\\original; pass --probe-json to reuse an existing raw
probe file instead of re-running state_probe.

Every key statement below is pinned by (global offset + required tokens); the
script fails (exit 1) if a pinned statement does not contain its tokens, so the
compact evidence can never drift silently from the raw Kismet listing.

Usage:
  python reports/evidence/fix12/agent-23/extract_original_kismet_evidence.py \
      --out reports/evidence/fix12/agent-23/original_kismet_lifecycle_evidence.json
  python reports/evidence/fix12/agent-23/extract_original_kismet_evidence.py \
      --probe-json C:\\path\\to\\state_probe.json --out ...
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[4]
ORIGINAL_CACHE_DEFAULT = Path(r"C:\dgps4-cache\original")
GAME_ROOT = "PUKEY_GODDESS_SHOT_TRICK"

ASSET_FILES = [
    "Bacchus/Gameplay/MainGame/State/GA_MainGameState_GameOver.uasset",
    "Bacchus/Gameplay/MainGame/State/GA_MainGameState_BustBartender.uasset",
    "Bacchus/Gameplay/MainGame/State/GA_MainGameState_BustBoth.uasset",
    "Bacchus/Gameplay/MainGame/State/GA_MainGameState_BustPlayer.uasset",
    "Bacchus/Gameplay/MainGame/State/ED/GA_MainGameState_Ending_01.uasset",
    "Bacchus/Gameplay/MainGame/State/ED/GA_MainGameState_Ending_02.uasset",
    "Bacchus/Gameplay/MainGame/State/ED/GA_MainGameState_Ending.uasset",
    "Bacchus/Gameplay/MainGame/State/ED/WB_Ending_Kari.uasset",
    "Bacchus/Art/UI/GameOver/WB_GameOver.uasset",
]


# ---------------------------------------------------------------------------
# Pinned Kismet statement rules
# ---------------------------------------------------------------------------
# Each entry: (key, offset, [required tokens in the compacted listing], meaning)
RULES = {
    "GA_MainGameState_GameOver.uasset": {
        "functions_expected": {
            "K2_ActivateAbility": 775,
            "OnStarted_8AC13DF9477DCD07D111A5ABE76AAB6B": 736,
            "OnCompleted_8AC13DF9477DCD07D111A5ABE76AAB6B": 712,
            "OnAborted_8AC13DF9477DCD07D111A5ABE76AAB6B": 688,
            "OnFailed_8AC13DF9477DCD07D111A5ABE76AAB6B": 489,
        },
        "statements": [
            ("script_run_async", 108, ["RunScriptAsync", "CS_Battle_GameOver", "EX_ObjectConst"],
             "RunScriptAsync(CS_Battle_GameOver) at K2_ActivateAbility path (@760/@775 -> @10 -> @108)"),
            ("is_valid", 149, ["IsValid", "CallFunc_RunScriptAsync_ReturnValue"],
             "IsValid(RunScriptAsync return)"),
            ("jump_if_invalid", 178, ["JumpIfNot", "CodeOffset=780"], "if invalid exit ubergraph @780"),
            ("bind_on_started", 192, ["BindDelegate", "OnStarted_"], "bind OnStarted delegate"),
            ("add_on_started", 215, ["AddMulticastDelegate", "OnStarted"], "OnStarted += handler"),
            ("bind_on_completed", 256, ["BindDelegate", "OnCompleted_"], "bind OnCompleted delegate"),
            ("add_on_completed", 279, ["AddMulticastDelegate", "OnCompleted"], "OnCompleted += handler"),
            ("bind_on_aborted", 320, ["BindDelegate", "OnAborted_"], "bind OnAborted delegate"),
            ("add_on_aborted", 343, ["AddMulticastDelegate", "OnAborted"], "OnAborted += handler"),
            ("bind_on_failed", 384, ["BindDelegate", "OnFailed_"], "bind OnFailed delegate"),
            ("add_on_failed", 407, ["AddMulticastDelegate", "OnFailed"], "OnFailed += handler"),
            ("activate", 448, ["Activate", "CallFunc_RunScriptAsync_ReturnValue"], "Activate the async script task"),
            ("jump_exit_484", 484, ["EX_Jump", "CodeOffset=780"], "entry path exits ubergraph"),
            ("stub_on_failed_entry_489", 489, ["K2Node_CustomEvent_Instance_3"],
             "OnFailed handler entry (export 5 -> ExecuteUbergraph(489)); PopExecutionFlow stub falls through to @508"),
            ("create_wb_gameover", 508, ["WidgetBlueprintGeneratedClass", "WB_GameOver", "Create"],
             "Create WB_GameOver_C (shared completion block; reached from OnFailed @489, OnAborted @707, OnCompleted @731)"),
            ("setup_challenge_gameover", 561, ["SetupChallengeGameOver"],
             "SetupChallengeGameOver on the created WB_GameOver"),
            ("b_play_fade_in_false", 603, ["EX_False", "bPlayFadeIn"],
             "set WB_GameOver.bPlayFadeIn = false (EX_False)"),
            ("add_to_player_screen", 636, ["AddToPlayerScreen", "EX_IntConst(Value=0)"], "AddToPlayerScreen(0)"),
            ("jump_exit_683", 683, ["EX_Jump", "CodeOffset=780"], "completion block exits ubergraph"),
            ("stub_on_aborted_entry_688", 688, ["K2Node_CustomEvent_Instance_2"],
             "OnAborted handler entry (export 3 -> ExecuteUbergraph(688)) pops to @707 -> @508"),
            ("jump_to_508_from_aborted", 707, ["EX_Jump", "CodeOffset=508"], "OnAborted jumps to shared completion block @508"),
            ("stub_on_completed_entry_712", 712, ["K2Node_CustomEvent_Instance_1"],
             "OnCompleted handler entry (export 4 -> ExecuteUbergraph(712)) pops to @731 -> @508"),
            ("jump_to_508_from_completed", 731, ["EX_Jump", "CodeOffset=508"], "OnCompleted jumps to shared completion block @508"),
            ("stub_on_started_entry_736", 736, ["K2Node_CustomEvent_Instance"],
             "OnStarted handler entry (export 6 -> ExecuteUbergraph(736)) pops to @755 -> @780 (NO-OP, no widget)"),
            ("jump_to_780_from_started", 755, ["EX_Jump", "CodeOffset=780"], "OnStarted jumps to exit @780"),
            ("k2_activate_ability_stub", 760, ["K2_ActivateAbility"], "K2_ActivateAbility thunk"),
            ("jump_to_10", 770, ["EX_Jump", "CodeOffset=10"], "K2_ActivateAbility thunk -> @10 script args"),
            ("entry_775", 775, ["EX_Jump", "CodeOffset=760"], "K2_ActivateAbility entry 775 -> 760 -> 770 -> 10 -> 108"),
            ("return_780", 780, ["EX_Return"], "ubergraph return"),
        ],
    },
    "GA_MainGameState_BustBoth.uasset": {
        "functions_expected": {
            "K2_ActivateAbility": 604,
            "OnStarted_01403D9A4A349D33227A68B66A3057ED": 580,
            "OnCompleted_01403D9A4A349D33227A68B66A3057ED": 556,
            "OnAborted_01403D9A4A349D33227A68B66A3057ED": 532,
            "OnFailed_01403D9A4A349D33227A68B66A3057ED": 508,
        },
        "statements": [
            ("script_run_async", 127, ["RunScriptAsync", "CS_Battle_Draw", "EX_ObjectConst"],
             "RunScriptAsync(CS_Battle_Draw) at K2_ActivateAbility path (entry 604 -> @29 -> @127)"),
            ("is_valid", 168, ["IsValid", "CallFunc_RunScriptAsync_ReturnValue"], "IsValid(RunScriptAsync return)"),
            ("jump_if_invalid", 197, ["JumpIfNot", "CodeOffset=609"], "if invalid exit ubergraph @609"),
            ("bind_on_started", 211, ["BindDelegate", "OnStarted_"], "bind OnStarted delegate"),
            ("add_on_started", 234, ["AddMulticastDelegate", "OnStarted"], "OnStarted += handler"),
            ("bind_on_completed", 275, ["BindDelegate", "OnCompleted_"], "bind OnCompleted delegate"),
            ("add_on_completed", 298, ["AddMulticastDelegate", "OnCompleted"], "OnCompleted += handler"),
            ("bind_on_aborted", 339, ["BindDelegate", "OnAborted_"], "bind OnAborted delegate"),
            ("add_on_aborted", 362, ["AddMulticastDelegate", "OnAborted"], "OnAborted += handler"),
            ("bind_on_failed", 403, ["BindDelegate", "OnFailed_"], "bind OnFailed delegate"),
            ("add_on_failed", 426, ["AddMulticastDelegate", "OnFailed"], "OnFailed += handler"),
            ("activate", 467, ["Activate", "CallFunc_RunScriptAsync_ReturnValue"], "Activate the async script task"),
            ("jump_exit_503", 503, ["EX_Jump", "CodeOffset=609"], "entry path exits ubergraph"),
            ("stub_on_failed_entry_508", 508, ["K2Node_CustomEvent_Instance_3"], "OnFailed entry (export 5 -> 508)"),
            ("jump_to_endability_from_failed", 527, ["EX_Jump", "CodeOffset=10"], "OnFailed -> K2_EndAbility @10"),
            ("stub_on_aborted_entry_532", 532, ["K2Node_CustomEvent_Instance_2"], "OnAborted entry (export 3 -> 532)"),
            ("jump_to_endability_from_aborted", 551, ["EX_Jump", "CodeOffset=10"], "OnAborted -> K2_EndAbility @10"),
            ("stub_on_completed_entry_556", 556, ["K2Node_CustomEvent_Instance_1"], "OnCompleted entry (export 4 -> 556)"),
            ("jump_to_endability_from_completed", 575, ["EX_Jump", "CodeOffset=10"], "OnCompleted -> K2_EndAbility @10"),
            ("stub_on_started_entry_580", 580, ["K2Node_CustomEvent_Instance"], "OnStarted entry (export 6 -> 580)"),
            ("jump_exit_from_started", 599, ["EX_Jump", "CodeOffset=609"], "OnStarted -> exit @609 (no-op)"),
            ("entry_604", 604, ["EX_Jump", "CodeOffset=29"], "K2_ActivateAbility entry 604 -> @29 script args"),
            ("k2_end_ability", 10, ["K2_EndAbility"], "K2_EndAbility called by all three completion callbacks"),
        ],
    },
    "GA_MainGameState_BustBartender.uasset": {
        "functions_expected": {
            "K2_ActivateAbility": 6087,
            "Bust": 6909,
            "Start CoinFlip": 7297,
            "OnPressedAccept": 6828,
            "OnStarted_9DDB310C496DD206FCBDC2B570A3F23B": 4299,
            "OnCompleted_9DDB310C496DD206FCBDC2B570A3F23B": 4279,
            "OnAborted_9DDB310C496DD206FCBDC2B570A3F23B": 4259,
            "OnFailed_9DDB310C496DD206FCBDC2B570A3F23B": 4239,
            "OnTimelineFinished_6DCE9B88444703BF4A4526BED5D1E9C7": 3988,
            "OnTimelineUpdate_6DCE9B88444703BF4A4526BED5D1E9C7": 4207,
        },
        "statements": [
            ("entry_6087_get_main_game_subsystem", 6087, ["GetWorldSubsystem", "BCS_MainGameSubsystem"],
             "K2_ActivateAbility entry 6087: GetWorldSubsystem(BCS_MainGameSubsystem)"),
            ("branch_b_is_recover_coin_flip", 6117, ["JumpIfNot", "bIsRecoverCoinFlip", "CodeOffset=6168"],
             "if !bIsRecoverCoinFlip -> @6168 Bust; else @6153 Start CoinFlip"),
            ("start_coinflip", 6153, ["Start CoinFlip"], "Start CoinFlip path"),
            ("bust_call", 6168, ["Bust"], "Bust local call (export 4 -> ExecuteUbergraph(6909))"),
            ("jump_from_bust_to_4319", 6183, ["EX_Jump", "CodeOffset=4319"],
             "after Bust: @6183 -> @4319 MarkFamWon/script/widget block"),
            ("bust_entry_6909", 6909, ["EX_Jump", "CodeOffset=6183"], "Bust export 4 -> ExecuteUbergraph(6909) -> 6183 -> 4319"),
            ("get_progress_subsystem", 4319, ["GetGameInstanceSubsystem", "BCS_PlayerProgressSubsystem"],
             "GetGameInstanceSubsystem(BCS_PlayerProgressSubsystem)"),
            ("mark_fam_won", 4349, ["MarkFamWon", "BCS_PlayerProgressSubsystem"],
             "MarkFamWon() on PlayerProgressSubsystem"),
            ("mark_fam_won_to_temp_bool", 4391, ["CallFunc_MarkFamWon_ReturnValue", "Temp_bool_Variable"],
             "Temp_bool_Variable = MarkFamWon() return value"),
            ("cs_event_010_00_object", 4410, ["CS_EVENT_010_00", "EX_ObjectConst"],
             "Temp_object_Variable_1 = CS_EVENT_010_00 script asset"),
            ("cs_battle_win_object", 4429, ["CS_Battle_Win", "EX_ObjectConst"],
             "Temp_object_Variable_2 = CS_Battle_Win script asset"),
            ("script_args_struct", 4448, ["CBS_ScriptArgs", "EX_StructConst"], "script args struct"),
            ("run_script_async_switch", 4546, ["RunScriptAsync", "EX_SwitchValue", "EX_False", "EX_True"],
             "RunScriptAsync(EX_SwitchValue(MarkFamWon ? CS_EVENT_010_00 : CS_Battle_Win)) - exactly one script"),
            ("is_valid", 4631, ["IsValid", "CallFunc_RunScriptAsync_ReturnValue"], "IsValid(RunScriptAsync return)"),
            ("bind_on_started", 4670, ["BindDelegate", "OnStarted_"], "bind OnStarted delegate"),
            ("add_on_started", 4693, ["AddMulticastDelegate", "OnStarted"], "OnStarted += handler"),
            ("bind_on_completed", 4734, ["BindDelegate", "OnCompleted_"], "bind OnCompleted delegate"),
            ("add_on_completed", 4757, ["AddMulticastDelegate", "OnCompleted"], "OnCompleted += handler"),
            ("bind_on_aborted", 4798, ["BindDelegate", "OnAborted_"], "bind OnAborted delegate"),
            ("add_on_aborted", 4821, ["AddMulticastDelegate", "OnAborted"], "OnAborted += handler"),
            ("bind_on_failed", 4862, ["BindDelegate", "OnFailed_"], "bind OnFailed delegate"),
            ("add_on_failed", 4885, ["AddMulticastDelegate", "OnFailed"], "OnFailed += handler"),
            ("activate", 4926, ["Activate", "CallFunc_RunScriptAsync_ReturnValue"], "Activate the async script task"),
            ("pop_flow_4962", 4962, ["PopExecutionFlow"], "pop execution flow before creating widget"),
            ("create_wb_coinflip", 4963, ["WB_CoinFlip", "Create"], "Create WB_CoinFlip_C"),
            ("store_wb_coinflip", 5016, ["WB CoinFlip"], "store WB CoinFlip instance variable"),
            ("add_to_viewport", 5035, ["AddToViewport", "EX_IntConst(Value=0)"], "WB_CoinFlip AddToViewport(0)"),
            ("coin_block_start_1367", 1367, ["GetAllWidgetsOfClass_FoundWidgets_1", "SetArray"],
             "separate bytecode block @1367 (not referenced by the 6087->Bust->4319 entry path)"),
            ("coin_block_get_widgets", 1378, ["GetAllWidgetsOfClass", "WB_MainGame"],
             "GetAllWidgetsOfClass(WB_MainGame) inside @1367 block"),
            ("coin_block_out_coin_ui", 1485, ["Out Coin UI"], "Out Coin UI on WB_MainGame widget"),
            ("coin_block_on_pressed_accept", 1521, ["OnPressedAccept"], "OnPressedAccept (export 15 -> ExecuteUbergraph(6828))"),
            ("coin_block_pop_1535", 1535, ["PopExecutionFlow"], "pop execution flow ending @1367-@1535 block"),
            ("coin_block_calc_reward", 1596, ["CalcVictoryCoinReward", "BCS_MainGameSubsystem"],
             "CalcVictoryCoinReward() at @1596 (in @1536-@1741 block after the @1535 pop)"),
            ("coin_block_add_coin", 1646, ["AddCoin", "BCS_PlayerProgressSubsystem"],
             "AddCoin(CalcVictoryCoinReward()) at @1646"),
            ("coin_block_delay_3s", 1687, ["Delay", "EX_FloatConst(Value=3)", "EX_SkipOffsetConst(Value=1367)"],
             "Delay(3.0) @1687 with SkipOffset=1367 (resumes at @1367)"),
            ("timeline_float_win_item_drop", 3758, ["CurveFloat_WinItemDrop", "TimelineFloat"],
             "TimelineFloat over CurveFloat_WinItemDrop @3758"),
            ("timeline_ready_for_activation", 3955, ["ReadyForActivation"], "timeline ReadyForActivation @3955"),
            ("stub_on_timeline_finished", 3988, ["K2Node_CustomEvent_Value_1"], "OnTimelineFinished entry (export 21 -> 3988)"),
            ("stub_on_timeline_update", 4207, ["K2Node_CustomEvent_Value"], "OnTimelineUpdate entry (export 22 -> 4207)"),
            ("stub_on_failed", 4239, ["K2Node_CustomEvent_Instance_3"], "OnFailed entry (export 13 -> 4239)"),
            ("pop_on_failed", 4258, ["PopExecutionFlow"], "OnFailed stub pops execution flow"),
            ("stub_on_aborted", 4259, ["K2Node_CustomEvent_Instance_2"], "OnAborted entry (export 11 -> 4259)"),
            ("pop_on_aborted", 4278, ["PopExecutionFlow"], "OnAborted stub pops execution flow"),
            ("stub_on_completed", 4279, ["K2Node_CustomEvent_Instance_1"], "OnCompleted entry (export 12 -> 4279)"),
            ("pop_on_completed", 4298, ["PopExecutionFlow"], "OnCompleted stub pops execution flow"),
            ("stub_on_started", 4299, ["K2Node_CustomEvent_Instance"], "OnStarted entry (export 20 -> 4299)"),
            ("pop_on_started", 4318, ["PopExecutionFlow"], "OnStarted stub pops execution flow"),
        ],
    },
    "WB_Ending_Kari.uasset": {
        "functions_expected": {
            "Construct": 146,
            "To GameOver": 885,
        },
        "statements": [
            ("construct_script_args_struct", 146, ["CBS_ScriptArgs", "EX_StructConst"],
             "Construct (entry 146) script args struct"),
            ("run_script_cs_battle_gameover", 244, ["RunScript", "CS_Battle_GameOver"],
             "RunScript(CS_Battle_GameOver) - synchronous call, once, from Construct flow"),
            ("format_ending_id", 563, ["A277EB524F4944BE08AEC28EB59328A1", "Ending ID {ID}"],
             "Format text key A277EB524F4944BE08AEC28EB59328A1 'Ending ID {ID}'"),
            ("set_endid_text", 654, ["SetText", "TextBlock_EndingID"], "TextBlock_EndingID.SetText(formatted ID)"),
            ("set_message_text", 699, ["SetText", "TextBlock_EndingMessage"], "TextBlock_EndingMessage.SetText(Message)"),
            ("delay_5s", 744, ["Delay", "EX_FloatConst(Value=5)", "EX_SkipOffsetConst(Value=30)"],
             "Delay(5.0) @744 SkipOffset=30 -> resumes at @30 'To GameOver'"),
            ("pop_798", 798, ["PopExecutionFlow"], "pop execution flow"),
            ("get_progress_subsystem", 799, ["GetGameInstanceSubsystem", "BCS_PlayerProgressSubsystem"],
             "GetGameInstanceSubsystem(BCS_PlayerProgressSubsystem)"),
            ("achieve_ending", 829, ["AchieveEnding", "Ending ID"], "AchieveEnding(Ending ID)"),
            ("jump_870_to_45", 870, ["EX_Jump", "CodeOffset=45"], "jump to @45 WB_GameOver creation"),
            ("push_15", 875, ["PushExecutionFlow", "15"], "push execution flow to @15 RemoveFromParent"),
            ("jump_880_to_799", 880, ["EX_Jump", "CodeOffset=799"], "jump to @799 AchieveEnding path"),
            ("jump_885_to_875", 885, ["EX_Jump", "CodeOffset=875"], "To GameOver entry 885 -> 875 -> 799"),
            ("create_wb_gameover", 45, ["WidgetBlueprintGeneratedClass", "WB_GameOver", "Create"],
             "Create WB_GameOver_C directly (no GA_MainGameState_GameOver state)"),
            ("add_wb_gameover_to_screen", 98, ["AddToPlayerScreen", "EX_IntConst(Value=0)"],
             "WB_GameOver AddToPlayerScreen(0)"),
            ("to_game_over_label", 30, ["To GameOver"], "To GameOver local function call (export 5 -> ExecuteUbergraph(885))"),
            ("remove_from_parent", 15, ["RemoveFromParent"], "WB_Ending_Kari RemoveFromParent"),
            ("return_890", 890, ["EX_Return"], "ubergraph return"),
        ],
    },
    "GA_MainGameState_Ending_01.uasset": {
        "functions_expected": {
            "K2_ActivateAbility": 328,
        },
        "statements": [
            ("create_wb_ending_kari", 10, ["WidgetBlueprintGeneratedClass", "WB_Ending_Kari", "Create"],
             "Create WB_Ending_Kari_C"),
            ("set_ending_id", 63, ["SetIntPropertyByName", "Ending ID"], "SetIntPropertyByName(Ending ID)"),
            ("ending_message_text", 104, ["D7C4F3C04187C6B2839848BE2A35306E", "EX_TextConst"],
             "Ending_01 message TextConst key D7C4F3C04187C6B2839848BE2A35306E"),
            ("set_message", 235, ["SetTextPropertyByName", "Message"], "SetTextPropertyByName(Message)"),
            ("add_to_player_screen", 276, ["AddToPlayerScreen", "EX_IntConst(Value=0)"], "WB_Ending_Kari AddToPlayerScreen(0)"),
            ("jump_323_to_343", 323, ["EX_Jump", "CodeOffset=343"], "jump to return @343"),
            ("k2_activate_stub_328", 328, ["K2_ActivateAbility"], "K2_ActivateAbility thunk (export 2 entry 328)"),
            ("jump_338_to_10", 338, ["EX_Jump", "CodeOffset=10"], "K2_ActivateAbility thunk -> @10 create WB_Ending_Kari"),
        ],
    },
    "WB_GameOver.uasset": {
        "functions_expected": {},
        "statements": [
            ("get_run_alcohol_consumed", 710, ["GetRunAlcoholConsumed", "BCS_PlayerProgressSubsystem"],
             "GetRunAlcoholConsumed()"),
            ("add_battle_xp", 760, ["AddBattleXP", "BCS_PlayerProgressSubsystem"],
             "AddBattleXP(GetRunAlcoholConsumed()) on PlayerProgressSubsystem"),
            ("status_up_param_store", 819, ["CallFunc_AddBattleXP_ReturnValue", "Status Up Param"],
             "Status Up Param = AddBattleXP return"),
            ("async_save_data_growth", 1040, ["AsyncSaveData"], "AsyncSaveData after growth"),
            ("skip_available_true", 1114, ["SetSkipAvailable", "EX_True"], "SkipButton.SetSkipAvailable(true)"),
            ("reset_progress_for_new_game", 1252, ["ResetProgressForNewGame", "BCS_PlayerProgressSubsystem"],
             "On Retry: ResetProgressForNewGame()"),
            ("async_save_data_retry", 1324, ["AsyncSaveData"], "On Retry: AsyncSaveData()"),
            ("not_challenge_choice_only", 1396, ["Not_PreBool", "bChallengeChoiceOnly"],
             "Not_PreBool(bChallengeChoiceOnly)"),
            ("set_b_start_new_game", 1425, ["bStartNewGame"], "set bStartNewGame = !bChallengeChoiceOnly"),
            ("get_retry_open_level_options", 1466, ["GetRetryOpenLevelOptions", "BCS_GrowthScreenWidget"],
             "GetRetryOpenLevelOptions() (F6 unresolved raw options)"),
            ("open_retry_map", 1494, ["OpenLevelBySoftObjectPtr", "LV_Sandbox_MainGame"],
             "OpenLevelBySoftObjectPtr(LV_Sandbox_MainGame) on retry"),
            ("open_title_map", 1594, ["OpenLevel", "/Game/Bacchus/Maps/Boot.Boot", "From=Menu?"],
             "OpenLevel(Boot, From=Menu?) on title"),
            ("branch_challenge_choice_only", 2371, ["JumpIfNot", "bChallengeChoiceOnly", "CodeOffset=2466"],
             "Construct: if !bChallengeChoiceOnly skip @2423 SetVisibility"),
            ("show_skip_button", 2423, ["SetVisibility", "SkipButton"], "conditional skip button visibility"),
            ("create_wb_choise", 2771, ["WB_Choise", "Create"], "Create WB_Choise_C choice dialog"),
            ("delay_0_6_retry", 4312, ["Delay", "EX_FloatConst(Value=0.6)", "EX_SkipOffsetConst(Value=1222)"],
             "On Retry WB_Choise: Fade Out + Delay(0.6)"),
            ("skip_growth", 4460, ["SkipGrowth"], "SkipGrowth()"),
        ],
    },
}

DECODED_INTEREST = re.compile(
    r"AddCoinBattleWin|HideCoinUI|HideOverkillBonus|ShowLevelUp|StartSearchMode|"
    r"RestartMainGame|PopCoinUI|AchieveEnding|ShowEnding|HideEnding|WaitNext"
)


def compact(text: str) -> str:
    """Collapse whitespace and shorten New:{Path:[...]} owner noise."""
    text = re.sub(r"New:\{Path:\[([^\]]*)\][^}]*\}", r"\1", text)
    text = re.sub(r"ResolvedOwner:[^,}\]]*", "", text)
    return re.sub(r"\s+", " ", text).strip()


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def parse_offset(stmt: str) -> int:
    match = re.match(r"\s*(EX_\w+).*?@(\d+)", stmt)
    if not match:
        raise ValueError(f"cannot parse offset from: {stmt[:120]}")
    return int(match.group(2))


def parse_expr_kind(stmt: str) -> str:
    match = re.match(r"\s*(EX_\w+)", stmt)
    return match.group(1) if match else "?"


def find_asset(raw: dict, suffix: str) -> dict:
    matches = [a for a in raw.get("assets", []) if a.get("file", "").endswith(suffix)]
    if len(matches) != 1:
        raise ValueError(f"expected exactly one asset ending {suffix}, got {len(matches)}")
    return matches[0]


def extract_functions(asset: dict) -> dict:
    funcs = {}
    for exp in asset.get("exports", []):
        if exp.get("kind") != "function":
            continue
        entry = None
        for stmt in exp.get("kismet") or []:
            if "ExecuteUbergraph" not in stmt:
                continue
            match = re.search(r"EX_IntConst\(Value=(\d+)\)", stmt)
            if match:
                entry = int(match.group(1))
        funcs[exp.get("name", "?")] = {
            "export_index": exp.get("export_index"),
            "entry_offset": entry,
            "expression_count": len(exp.get("kismet") or []),
        }
    return funcs


def extract_ubergraph(asset: dict, rules: dict) -> dict:
    uber = None
    for exp in asset.get("exports", []):
        if exp.get("kind") == "function" and (exp.get("name") or "").startswith("ExecuteUbergraph_"):
            uber = exp
            break
    if uber is None:
        raise ValueError(f"no ExecuteUbergraph in {asset.get('file')}")
    stmts = uber.get("kismet") or []
    by_offset = {}
    for idx, stmt in enumerate(stmts):
        off = parse_offset(stmt)
        if off in by_offset:
            raise ValueError(f"duplicate offset {off} in {asset['file']}")
        by_offset[off] = (idx, stmt)

    pinned = []
    for key, offset, tokens, meaning in rules["statements"]:
        if offset not in by_offset:
            raise ValueError(f"{asset['file']}: offset {offset} ({key}) not found")
        idx, raw_stmt = by_offset[offset]
        text = compact(raw_stmt)
        missing = [t for t in tokens if t not in text]
        if missing:
            raise ValueError(
                f"{asset['file']}: statement @{offset} ({key}) missing tokens {missing}; "
                f"listing: {text[:300]}"
            )
        pinned.append({
            "key": key,
            "offset": offset,
            "statement_index": idx,
            "expr_kind": parse_expr_kind(raw_stmt),
            "meaning": meaning,
            "verified_tokens": tokens,
            "excerpt": text[:260],
        })

    return {
        "ubergraph_export_index": uber.get("export_index"),
        "ubergraph_expression_count": len(stmts),
        "statements": pinned,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--probe-json", type=Path, default=None,
                        help="reuse an existing raw state_probe JSON instead of running state_probe")
    parser.add_argument("--original-root", type=Path, default=ORIGINAL_CACHE_DEFAULT,
                        help=f"original cache root (default {ORIGINAL_CACHE_DEFAULT})")
    parser.add_argument("--out", type=Path, default=None,
                        help="output compact evidence JSON (default alongside this script)")
    args = parser.parse_args()

    out_path = args.out or (Path(__file__).resolve().parent / "original_kismet_lifecycle_evidence.json")
    original_root = args.original_root
    paks_dir = original_root / GAME_ROOT / "Content" / "Paks"

    temp_probe = None
    if args.probe_json is not None:
        raw_path = args.probe_json
        if not raw_path.exists():
            raise SystemExit(f"probe json not found: {raw_path}")
        raw_sha = sha256_file(raw_path)
        source = "supplied --probe-json (raw Kismet drain not committed)"
    else:
        fd, tmp_name = tempfile.mkstemp(prefix="fix12_agent23_state_probe_", suffix=".json")
        os.close(fd)
        temp_probe = Path(tmp_name)
        assets = ";".join(ASSET_FILES)
        dll = REPO_ROOT / "tools" / "gameplay" / "state_probe" / "bin" / "Release" / "net10.0" / "StateProbe.dll"
        if dll.exists():
            cmd = ["dotnet", str(dll), "--paks", str(paks_dir), "--out", str(temp_probe), "--assets", assets]
        else:
            cmd = ["dotnet", "run", "--project", str(REPO_ROOT / "tools" / "gameplay" / "state_probe"),
                   "-c", "Release", "--", "--paks", str(paks_dir), "--out", str(temp_probe),
                   "--assets", assets]
        print("running state_probe over", len(ASSET_FILES), "original assets ...")
        proc = subprocess.run(cmd, cwd=str(REPO_ROOT), capture_output=True, text=True)
        if proc.returncode != 0:
            print(proc.stdout[-2000:], file=sys.stderr)
            print(proc.stderr[-2000:], file=sys.stderr)
            raise SystemExit(f"state_probe failed rc={proc.returncode}")
        raw_path = temp_probe
        raw_sha = sha256_file(raw_path)
        source = "regenerated by this script via tools/gameplay/state_probe (raw JSON not committed)"

    try:
        raw = json.loads(raw_path.read_text(encoding="utf-8"))
    finally:
        if temp_probe is not None:
            try:
                temp_probe.unlink()
            except OSError:
                pass

    if raw.get("loaded_count") != len(ASSET_FILES) or raw.get("failed_count") != 0:
        raise SystemExit(
            f"state_probe did not load all assets: loaded={raw.get('loaded_count')} "
            f"failed={raw.get('failed_count')} requested={raw.get('requested_count')}"
        )

    # Original container/exe hashes (derived evidence only; no original bytes).
    exe_path = original_root / GAME_ROOT / "Binaries" / "Win64" / "PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe"
    if not exe_path.exists():
        exe_path = original_root / "PUKEY_GODDESS_SHOT_TRICK.exe"
    provenance = {
        "source": source,
        "state_probe_tool": raw.get("tool"),
        "cue4parse_version": raw.get("cue4parse_version"),
        "engine": raw.get("engine"),
        "raw_probe_json_sha256": raw_sha,
        "requested_count": raw.get("requested_count"),
        "loaded_count": raw.get("loaded_count"),
        "failed_count": raw.get("failed_count"),
        "original_exe": {
            "path": str(exe_path),
            "size": exe_path.stat().st_size if exe_path.exists() else None,
            "sha256": sha256_file(exe_path) if exe_path.exists() else None,
        },
        "original_paks": {},
        "note": "Raw Kismet dump is not committed; rerun this script to regenerate it from the original cache.",
    }
    if paks_dir.is_dir():
        for item in sorted(paks_dir.iterdir()):
            if item.is_file():
                provenance["original_paks"][item.name] = {
                    "size": item.stat().st_size,
                    "sha256": sha256_file(item),
                }

    assets_summary = []
    findings = {}
    total_rules = 0
    for suffix, rules in RULES.items():
        asset = find_asset(raw, suffix)
        funcs = extract_functions(asset)
        for name, expected in rules["functions_expected"].items():
            got = funcs.get(name, {}).get("entry_offset")
            if got != expected:
                raise ValueError(f"{suffix}: function {name} entry expected {expected}, got {got}")
        uber = extract_ubergraph(asset, rules)
        total_rules += len(uber["statements"])
        assets_summary.append({
            "file": asset.get("file"),
            "asset_path": asset.get("asset_path"),
            "export_count": asset.get("export_count"),
            "function_count": asset.get("function_count"),
            "widget_count": asset.get("widget_count"),
            "ubergraph_expression_count": uber["ubergraph_expression_count"],
        })
        findings[suffix] = {
            "functions": funcs,
            "ubergraph": uber,
        }

    # Ending and Ending_02: record that they have no state ubergraph/K2_ActivateAbility.
    for suffix in ("GA_MainGameState_Ending.uasset", "GA_MainGameState_Ending_02.uasset"):
        asset = find_asset(raw, suffix)
        funcs = extract_functions(asset)
        exports = [e.get("name") for e in asset.get("exports", [])]
        findings[suffix] = {
            "functions": funcs,
            "exports": exports,
            "note": "No ExecuteUbergraph/K2_ActivateAbility state logic (only CDO/helper GetDisplayText); "
                    "endings are driven by WB_Ending_Kari_C (see WB_Ending_Kari/Ending_01).",
        }

    # Decoded EventScript commands relevant to F1/F2 (from committed derived JSON).
    decoded_path = REPO_ROOT / "analysis" / "gameplay" / "event_scripts_decoded.json"
    decoded = {}
    if decoded_path.exists():
        decoded_raw = json.loads(decoded_path.read_text(encoding="utf-8"))
        for script_name in ("CS_Battle_Draw", "CS_Battle_Win", "CS_Battle_GameOver", "CS_EVENT_010_00"):
            match = [a for a in decoded_raw.get("assets", []) if (a.get("asset_path") or "").endswith("/" + script_name)]
            if len(match) != 1:
                raise ValueError(f"decoded scripts: expected one {script_name}, got {len(match)}")
            script = match[0]
            ex_by_idx = {e.get("export_index"): e for e in script.get("exports", [])}
            order_idx = script.get("execution_order_export_indices") or []
            order_names = script.get("execution_order_names") or []
            commands = []
            for pos, exp_idx in enumerate(order_idx):
                exp = ex_by_idx.get(exp_idx, {})
                cls = exp.get("class_name") or ""
                name = order_names[pos] if pos < len(order_names) else exp.get("name")
                if script_name == "CS_Battle_Draw":
                    if cls.startswith("CBS_Command_Comment"):
                        continue
                    include = True
                elif script_name == "CS_Battle_GameOver":
                    if cls.startswith("CBS_Command_Comment"):
                        continue
                    include = True
                else:
                    include = bool(DECODED_INTEREST.search(cls) or DECODED_INTEREST.search(name or ""))
                if not include:
                    continue
                props = exp.get("properties") or []
                commands.append({
                    "order_position": pos,
                    "order_name": name,
                    "export_index": exp_idx,
                    "class_name": cls,
                    "properties": props[:6] if script_name != "CS_Battle_Draw" else [],
                })
            decoded[script_name] = {
                "execution_order_length": len(order_idx),
                "key_commands": commands,
            }

    corrections = [
        {
            "id": "F5-wb-gameover-callback",
            "par03_claim": "GameOver enter shows WB_GameOver immediately instead of in the RunScriptAsync(CS_Battle_GameOver) OnFailed handler",
            "original_evidence": (
                "GA_MainGameState_GameOver: K2_ActivateAbility entry 775 -> @760 K2_ActivateAbility -> @770 jump 10 -> "
                "@108 RunScriptAsync(CS_Battle_GameOver), bind OnStarted @192/215, OnCompleted @256/279, "
                "OnAborted @320/343, OnFailed @384/407, Activate @448, exit @780. Exported handler entries: "
                "OnStarted @736 -> @755 jump 780 (NO-OP); OnCompleted @712 -> @731 jump 508; OnAborted @688 -> @707 jump 508; "
                "OnFailed @489 falls through to @508. @508 Create WB_GameOver_C, @561 SetupChallengeGameOver, "
                "@603 bPlayFadeIn=false (EX_False), @636 AddToPlayerScreen(0), @683 jump 780."
            ),
            "correction": (
                "WB_GameOver creation is shared by ALL non-started completion handlers (OnCompleted/OnAborted/OnFailed), "
                "not only OnFailed; OnStarted is the no-op. Original also sets bPlayFadeIn=false @603."
            ),
            "classification": "correction",
        },
        {
            "id": "F7-ending01-single-script-direct-gameover",
            "par03_claim": "Endings / T29 / CS_Battle_GameOver legacy hook duplicates",
            "original_evidence": (
                "GA_MainGameState_Ending_01 K2_ActivateAbility 328 -> @10 Create WB_Ending_Kari_C, @63 set Ending ID, "
                "@104 message key D7C4F3C04187C6B2839848BE2A35306E, @235 set Message, @276 AddToPlayerScreen(0). "
                "WB_Ending_Kari Construct entry 146 -> @146 args -> @244 RunScript(CS_Battle_GameOver) once (sync) -> "
                "@563 Format 'Ending ID {ID}' -> @654/@699 SetText -> @744 Delay(5.0) SkipOffset=30 -> @30 To GameOver "
                "(export 5 -> 885 -> 875 push 15 -> 880 jump 799) -> @799 GetGameInstanceSubsystem -> @829 AchieveEnding -> "
                "@870 jump 45 -> @45 Create WB_GameOver_C -> @98 AddToPlayerScreen(0) -> @145 pop -> @15 RemoveFromParent -> "
                "@29 pop -> return 890. GA_MainGameState_Ending has only GetDisplayText; Ending_02 has no functions."
            ),
            "correction": (
                "Ending_01 runs CS_Battle_GameOver once (sync) and creates WB_GameOver directly; it does not enter "
                "GameOver/GA_MainGameState_GameOver and must not run CS_Battle_GameOver a second time. Port currently "
                "invokes CS_Battle_GameOver sync in Ending_01 and async again via GameOverState transition (2 calls, "
                "WB_GameOver shown twice)."
            ),
            "classification": "confirmed-with-precise-model",
        },
        {
            "id": "F2-bustbartender-entry-script-selection",
            "par03_claim": (
                "Original order CalcVictoryCoinReward @1596 -> AddCoin(reward) @1646 -> Delay 3s @1687 -> "
                "TimelineFloat(CurveFloat_WinItemDrop) @3758-3955 -> MarkFamWon @4349 -> RunScript(CS_Battle_Win) @4429"
            ),
            "original_evidence": (
                "GA_MainGameState_BustBartender K2_ActivateAbility entry 6087 -> @6117 JumpIfNot bIsRecoverCoinFlip "
                "-> @6153 Start CoinFlip or @6168 Bust (export 4 -> ExecuteUbergraph(6909)) -> @6909 jump 6183 -> "
                "@6183 jump 4319 -> @4319 GetGameInstanceSubsystem -> @4349 MarkFamWon() -> @4391 Temp_bool = return -> "
                "@4410 CS_EVENT_010_00 object / @4429 CS_Battle_Win object -> @4546 RunScriptAsync(EX_SwitchValue(False->"
                "CS_Battle_Win, True->CS_EVENT_010_00)) -> bind OnStarted/OnCompleted/OnAborted/OnFailed @4670-4885 -> "
                "@4926 Activate -> @4963 Create WB_CoinFlip_C -> @5016 store -> @5035 AddToViewport(0). "
                "CalcVictoryCoinReward @1596 / AddCoin @1646 / Delay(3.0, SkipOffset=1367) @1687 sit in the separate "
                "bytecode block @1367-@1741 (GetAllWidgets WB_MainGame @1378 -> Out Coin UI @1485 -> OnPressedAccept @1521 -> "
                "PopExecutionFlow @1535 -> @1536.. @1596/@1646 -> @1687 Delay -> pop @1741); no jump/push from the entry "
                "path targets @1367/@1536. TimelineFloat(CurveFloat_WinItemDrop) @3758-3955 has callbacks "
                "OnTimelineFinished entry 3988 and OnTimelineUpdate entry 4207."
            ),
            "correction": (
                "The par03 linear reward->timeline->MarkFamWon->CS_Battle_Win order is not supported by the ubergraph "
                "bytecode. The entry path is MarkFamWon -> SwitchValue -> single RunScriptAsync -> WB_CoinFlip_C; "
                "the selected script depends on MarkFamWon() (true = CS_EVENT_010_00, false = CS_Battle_Win), not always "
                "CS_Battle_Win. Coin calc/AddCoin/Delay(3) are in the separate @1367-@1741 coin-UI continuation. "
                "Port confirmed mismatch: invokes CS_EVENT_010_00 async AND CS_Battle_Win sync before victory_coin/"
                "add_coin/mark_fam_won and transitions synchronously instead of waiting for RunScriptAsync. "
                "Double-award remains unresolved (needs runtime capture)."
            ),
            "classification": "correction",
        },
        {
            "id": "F1-F7-bustboth-t27",
            "par03_claim": "BustBoth/T27 CS_Battle_Draw decoded exec [26,30] = AddCoinBattleWin + HideCoinUI before restart",
            "original_evidence": (
                "GA_MainGameState_BustBoth K2_ActivateAbility entry 604 -> @29 args -> @127 RunScriptAsync(CS_Battle_Draw), "
                "bind OnStarted @211/234, OnCompleted @275/298, OnAborted @339/362, OnFailed @403/426, Activate @467, "
                "jump exit @609. Handler entries: OnStarted 580 -> @599 jump 609 (no-op); OnFailed 508 -> @527 jump 10 "
                "K2_EndAbility; OnAborted 532 -> @551 jump 10; OnCompleted 556 -> @575 jump 10. No WB_Ending_Kari or "
                "GameOver transition exists in this state. Decoded CS_Battle_Draw (execution_order 48 entries) places "
                "BP_ChobiCommand_AddCoinBattleWin_C_1 at order position 26, BCS_ChobiCommand_FadeOut_2 at 27, "
                "BP_ChobiCommand_HideCoinUI_C_1 at 30 and BCS_ChobiCommand_RestartMainGame_1 export 18 later in the order."
            ),
            "correction": (
                "Confirmed: no ending widget here; the state only starts CS_Battle_Draw and ends the ability on any "
                "completion callback. Port currently hardcodes RestartMainGame/StartGamePhase synchronously on enter, "
                "before CS_Battle_Draw completion, and emits no AddCoinBattleWin/HideCoinUI effect on the recorded "
                "session path (F1/F8 effect bridge still open)."
            ),
            "classification": "confirmed",
        },
        {
            "id": "F5-wb-gameover-widget-lifecycle",
            "par03_claim": "WB_GameOver gauge/save/choice lifecycle order differs",
            "original_evidence": (
                "WB_GameOver ExecuteUbergraph: @710 GetRunAlcoholConsumed -> @760 AddBattleXP -> @819 Status Up Param; "
                "@1040 AsyncSaveData; @1114 SkipButton.SetSkipAvailable(true); Construct path @2371 JumpIfNot "
                "bChallengeChoiceOnly -> @2423 SetVisibility SkipButton; @2771 Create WB_Choise_C; On Retry @1252 "
                "ResetProgressForNewGame -> @1324 AsyncSaveData -> @1396 Not_PreBool(bChallengeChoiceOnly) -> "
                "@1425 bStartNewGame -> @1466 GetRetryOpenLevelOptions -> @1494 OpenLevelBySoftObjectPtr(LV_Sandbox_MainGame); "
                "Title @1594 OpenLevel(Boot, From=Menu?); @4312 Delay(0.6); @4460 SkipGrowth. Also @83 JumpIfNot "
                "bPlayFadeIn -> @2660 (Set by GA_MainGameState_GameOver @603 to false, skipping fade-in animation @2500)."
            ),
            "correction": (
                "Recorded exact offsets for F5/WB_GameOver lifecycle; these run only after GA_MainGameState_GameOver "
                "creates the widget on script completion."
            ),
            "classification": "confirmed",
        },
    ]

    output = {
        "schema": "fix12.agent23.original_kismet_lifecycle_evidence.v1",
        "generated_by": "reports/evidence/fix12/agent-23/extract_original_kismet_evidence.py",
        "provenance": provenance,
        "assets": assets_summary,
        "decoded_scripts": decoded,
        "findings": findings,
        "par03_corrections": corrections,
        "verification": {
            "pinned_statement_rules_checked": total_rules,
            "all_tokens_verified": True,
            "functions_entries_checked": sum(len(r["functions_expected"]) for r in RULES.values()),
            "loaded_assets": raw.get("loaded_count"),
            "failed_assets": raw.get("failed_count"),
        },
    }

    out_path.parent.mkdir(parents=True, exist_ok=True)
    with out_path.open("w", encoding="utf-8", newline="\n") as fh:
        json.dump(output, fh, indent=2, ensure_ascii=True)
        fh.write("\n")
    print(
        f"wrote {out_path} ({out_path.stat().st_size} bytes): "
        f"{total_rules} pinned statements, {output['verification']['functions_entries_checked']} function entries verified"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
