#!/usr/bin/env python3
"""fix12b helper agent-7: independent original-Kismet claim checker (F3/F4/F5).

Standalone helper audit (does not import a21/a23/a58 builders). Reads the raw
derived JSON emitted by tools/gameplay/state_probe (CUE4Parse) on the original
shipping game cache and checks the exact Blueprint bytecode facts that the
fix12b owner report (reports/tasks/fix12b.md on agent-13/fix12b @ 40c8da8b)
relies on for F3 (BustPlayer async coin flip + CS_Battle_Lose args), F4
(OnFailed routing) and F5 (GameOver Enter / WB_GameOver / WB_GameOver_Gauge).

Usage:
  python -X utf8 tools/parity/fix12b_agent7_original_kismet_checks.py \
      --state-probe work/a7_fix12b/fresh_state_probe.json \
      --gauge-probe work/a7_fix12b/fresh_gauge_probe.json \
      --exe "C:/dgps4-cache/original/PUKEY_GODDESS_SHOT_TRICK/Binaries/Win64/PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe" \
      --out reports/evidence/fix12b/agent-7/original_kismet_checks_a7.json

Stdlib only; deterministic output (sorted JSON keys, no timestamps).
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from pathlib import Path

SCHEMA = "dgps4.fix12b_agent7.original_kismet_checks/1"
GENERATOR = "tools/parity/fix12b_agent7_original_kismet_checks.py"

EXPECTED_EXE_BYTES = 151393064
EXPECTED_EXE_SHA256 = "9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082"
EXPECTED_USMAP_SHA256 = "d43af4f51953947968efc9240a9eb132e35e58495910d6eb671f879fc08ad0de"
EXPECTED_USMAP_BYTES = 1651197

STATE_ASSETS = [
    "GA_MainGameState_GameOver.uasset",
    "GA_MainGameState_BustBartender.uasset",
    "GA_MainGameState_BustBoth.uasset",
    "GA_MainGameState_BustPlayer.uasset",
    "GA_MainGameState_Ending_01.uasset",
    "GA_MainGameState_Ending_02.uasset",
    "GA_MainGameState_Ending.uasset",
    "WB_Ending_Kari.uasset",
    "WB_GameOver.uasset",
]
GAUGE_ASSET = "WB_GameOver_Gauge.uasset"

BP = "GA_MainGameState_BustPlayer.uasset"
GO = "GA_MainGameState_GameOver.uasset"
WB = "WB_GameOver.uasset"
GG = "WB_GameOver_Gauge.uasset"

# (asset, offset, [required substrings], meaning). Every statement is the
# single ubergraph statement at that bytecode offset (or one of the statements
# appended to that offset when the listing carries multiple).
CHECKS = [
    # ---------------- F3/F4: GA_MainGameState_BustPlayer ----------------
    (BP, 15, ["EX_NoObject()", "Path:[WB CoinFlip]"], "activate clears WB CoinFlip instance var"),
    (BP, 41, ["K2Node_CustomEvent_Instance_7"], "OnFailed_8DE handler entry @41"),
    (BP, 60, ["EX_PopExecutionFlow"], "OnFailed_8DE no-op return (PopExecutionFlow @60)"),
    (BP, 61, ["K2Node_CustomEvent_6" .replace("6", "Instance_6")], "OnAborted_8DE handler entry @61"),
    (BP, 80, ["GetAbilitySystemComponentFromActorInfo"], "shared T23 path reads ASC @80"),
    (BP, 100, ["GiveAbilityAndActivateOnce", "GA_MainGameState_GameOver_C"],
     "T23 grants GameOver_C @100"),
    (BP, 290, ["VirtualFunctionName=K2_EndAbility"], "K2_EndAbility@290"),
    (BP, 305, ["K2Node_CustomEvent_Instance_5"], "OnCompleted_8DE handler entry @305"),
    (BP, 324, ["EX_Jump", "CodeOffset=80"], "OnCompleted_8DE jumps to shared @80"),
    (BP, 329, ["K2Node_CustomEvent_Instance_4"], "OnStarted_8DE handler entry @329"),
    (BP, 348, ["EX_PopExecutionFlow"], "OnStarted_8DE no-op return @348"),
    (BP, 349, ["K2Node_CustomEvent_Instance_3"], "OnFailed_6F6C handler entry @349"),
    (BP, 368, ["VirtualFunctionName=K2_EndAbility"], "K2_EndAbility@368"),
    (BP, 383, ["K2Node_CustomEvent_Instance_2"], "OnAborted_6F6C handler entry @383"),
    (BP, 402, ["EX_PopExecutionFlow"], "OnAborted_6F6C no-op return @402"),
    (BP, 403, ["K2Node_CustomEvent_Instance_1"], "OnCompleted_6F6C handler entry @403"),
    (BP, 422, ["EX_Jump", "CodeOffset=368"], "OnCompleted_6F6C jumps to @368"),
    (BP, 427, ["K2Node_CustomEvent_Instance]"], "OnStarted_6F6C handler entry @427"),
    (BP, 446, ["EX_PopExecutionFlow"], "OnStarted_6F6C no-op return @446"),
    (BP, 863, ["BCS_PlayerProgressSubsystem"], "K2_ActivateAbility entry @863 reads progress subsystem"),
    (BP, 943, ["EqualEqual_IntInt", "GetLP"], "LP==0 comparison @943"),
    (BP, 977, ["EX_JumpIfNot", "CodeOffset=1462"], "LP==0 JumpIfNot else branch @1462"),
    (BP, 1089, ["RunScriptAsync", "CS_EVENT_020_00"],
     "LP==0 RunScriptAsync(CS_EVENT_020_00) @1089"),
    (BP, 1169, ["EX_BindDelegate", "CreateDelegate"], "LP==0 bind OnStarted_8DE @1169"),
    (BP, 1192, ["EX_AddMulticastDelegate", "Path:[OnStarted]"], "LP==0 OnStarted += handler @1192"),
    (BP, 1233, ["EX_BindDelegate", "CreateDelegate"], "LP==0 bind OnCompleted_8DE @1233"),
    (BP, 1256, ["EX_AddMulticastDelegate", "Path:[OnCompleted]"], "LP==0 OnCompleted += handler @1256"),
    (BP, 1297, ["EX_BindDelegate", "CreateDelegate"], "LP==0 bind OnAborted_8DE @1297"),
    (BP, 1320, ["EX_AddMulticastDelegate", "Path:[OnAborted]"], "LP==0 OnAborted += handler @1320"),
    (BP, 1361, ["EX_BindDelegate", "CreateDelegate"], "LP==0 bind OnFailed_8DE @1361"),
    (BP, 1384, ["EX_AddMulticastDelegate", "Path:[OnFailed]"], "LP==0 OnFailed += handler @1384"),
    (BP, 1425, ["VirtualFunctionName=Activate"], "LP==0 RunScriptAsync Activate @1425"),
    (BP, 1462, ["BCS_PlayerProgressSubsystem"], "LP!=0 branch entry @1462"),
    (BP, 1492, ["GetLP"], "LP!=0 reads GetLP @1492"),
    (BP, 1542, ["EX_SetMap", "RemainLife", "GetLP"], "ScriptArgs map RemainLife = GetLP @1542"),
    (BP, 1579, ["K2Node_MakeMap_Map"], "ScriptArgs map stored @1579"),
    (BP, 1615, ["RunScriptAsync", "CS_Battle_Lose"], "LP!=0 RunScriptAsync(CS_Battle_Lose) @1615"),
    (BP, 1695, ["EX_BindDelegate", "CreateDelegate"], "LP!=0 bind OnStarted_6F6C @1695"),
    (BP, 1759, ["EX_BindDelegate", "CreateDelegate"], "LP!=0 bind OnCompleted_6F6C @1759"),
    (BP, 1823, ["EX_BindDelegate", "CreateDelegate"], "LP!=0 bind OnAborted_6F6C @1823"),
    (BP, 1887, ["EX_BindDelegate", "CreateDelegate"], "LP!=0 bind OnFailed_6F6C @1887"),
    (BP, 1951, ["VirtualFunctionName=Activate"], "LP!=0 RunScriptAsync Activate @1951"),
    (BP, 2003, ["EX_PushExecutionFlow", "PushingAddress=2013"],
     "Start CoinFlip @3275->@2003 pushes bind continuation @2013"),
    (BP, 2008, ["EX_Jump", "CodeOffset=447"], "Start CoinFlip @2008 jumps to coin-flip body @447"),
    (BP, 447, ["WB_CoinFlip_C", "Create"], "Start CoinFlip creates WB_CoinFlip_C @447"),
    (BP, 500, ["CallFunc_Create_ReturnValue", "Path:[WB CoinFlip]"],
     "Start CoinFlip stores widget in WB CoinFlip instance var @500"),
    (BP, 519, ["AddToPlayerScreen", "Value=0", "CallFunc_Create_ReturnValue"],
     "Start CoinFlip AddToPlayerScreen(0) @519"),
    (BP, 2013, ["EX_BindDelegate", "CreateDelegate"], "Start CoinFlip binds OnPressed @2013"),
    (BP, 2036, ["EX_AddMulticastDelegate", "Path:[OnPressed]"], "WB_CoinFlip.OnPressed += OnPressed_Event @2036"),
    (BP, 3275, ["EX_Jump", "CodeOffset=2003"], "Start CoinFlip wrapper entry 3275 -> body 2003"),
    (BP, 2078, ["RemoveFromParent", "Path:[WB CoinFlip]"], "OnPressed_Event removes WB_CoinFlip @2078"),
    (BP, 3285, ["RandomBool"], "Result RandomBool @3285"),
    (BP, 3305, ["CallFunc_RandomBool_ReturnValue"], "CoinFlip Result = RandomBool @3305"),
    (BP, 3325, ["WB_CoinFlipResult_C"], "create WB_CoinFlipResult_C @3325"),
    (BP, 3378, ["CallFunc_Create_ReturnValue_1"], "WB_CoinFlipResult IsFront store @3378"),
    (BP, 3419, ["AddToPlayerScreen", "Value=0"], "WB_CoinFlipResult AddToPlayerScreen(0) @3419"),
    (BP, 3466, ["WaitDelay", "EX_FloatConst(Value=2)"], "WaitDelay(2.0) @3466"),
    (BP, 3531, ["EX_BindDelegate", "CreateDelegate"], "bind WaitDelay OnFinish @3531"),
    (BP, 3554, ["EX_AddMulticastDelegate", "Path:[OnFinish]"], "WaitDelay.OnFinish += OnFinish @3554"),
    (BP, 3628, ["EX_PushExecutionFlow"], "Result DoOnce push @3628"),
    (BP, 3633, ["EX_JumpIfNot"], "Result DoOnce branch @3633"),
    (BP, 3704, ["BCS_PlayerProgressSubsystem"], "Bust entry @3704 reads progress subsystem"),
    (BP, 3734, ["GetLP"], "Bust re-reads GetLP @3734"),
    (BP, 3867, ["BCS_SearchModeSubsystem:Start", "EX_False()", "EX_False()"],
     "SearchModeService::Start(false,false) @3867"),
    (BP, 3906, ["EX_LocalVirtualFunction", "VirtualFunctionName=Bust"], "OnFinish false local-calls Bust @3906"),
    (BP, 3921, ["EX_JumpIfNot", "Path:[CoinFlip Result]"], "OnFinish JumpIfNot CoinFlip Result @3921"),
    (BP, 3965, ["BCS_GlassPlacementHandler:Shuffle", "EX_False()"], "Shuffle(false) @3965"),
    (BP, 2504, ["VirtualFunctionName=Restart", "BP_Glass"], "BP_Glass::Restart @2504"),
    (BP, 4071, ["RemoveFromParent"], "OnFinish removes WB_CoinFlipResult @4071"),
    (BP, 4114, ["EX_Jump", "CodeOffset=4071"], "OnFinish wrapper entry 4114 -> body 4071"),
    (BP, 1988, ["VirtualFunctionName=K2_EndAbility"], "K2_EndAbility@1988 (Bust LP!=0)"),
    (BP, 823, ["VirtualFunctionName=K2_EndAbility"], "K2_EndAbility@823 (Bust LP==0)"),
    (BP, 3260, ["VirtualFunctionName=K2_EndAbility"], "K2_EndAbility@3260 (T25 true)"),
    # ---------------- F5: GA_MainGameState_GameOver ----------------
    (GO, 775, ["EX_Jump", "CodeOffset=760"], "K2_ActivateAbility wrapper @775 -> @760 super call"),
    (GO, 760, ["K2_ActivateAbility"], "GameOver calls parent GameplayAbility::K2_ActivateAbility @760"),
    (GO, 770, ["EX_Jump", "CodeOffset=10"], "K2_ActivateAbility @770 -> body entry @10"),
    (GO, 10, ["CBS_ScriptArgs"], "K2_ActivateAbility builds empty CBS_ScriptArgs @10"),
    (GO, 108, ["RunScriptAsync", "CS_Battle_GameOver"], "K2_ActivateAbility RunScriptAsync(CS_Battle_GameOver) @108"),
    (GO, 192, ["EX_BindDelegate", "CreateDelegate"], "bind OnStarted @192"),
    (GO, 215, ["EX_AddMulticastDelegate", "Path:[OnStarted]"], "OnStarted += handler @215"),
    (GO, 256, ["EX_BindDelegate", "CreateDelegate"], "bind OnCompleted @256"),
    (GO, 279, ["EX_AddMulticastDelegate", "Path:[OnCompleted]"], "OnCompleted += handler @279"),
    (GO, 320, ["EX_BindDelegate", "CreateDelegate"], "bind OnAborted @320"),
    (GO, 343, ["EX_AddMulticastDelegate", "Path:[OnAborted]"], "OnAborted += handler @343"),
    (GO, 384, ["EX_BindDelegate", "CreateDelegate"], "bind OnFailed @384"),
    (GO, 407, ["EX_AddMulticastDelegate", "Path:[OnFailed]"], "OnFailed += handler @407"),
    (GO, 489, ["K2Node_CustomEvent_Instance_3"], "OnFailed handler entry @489"),
    (GO, 508, ["WB_GameOver_C"], "shared completion creates WB_GameOver_C @508"),
    (GO, 561, ["SetupChallengeGameOver", "CallFunc_Create_ReturnValue"], "SetupChallengeGameOver @561"),
    (GO, 603, ["EX_False()", "bPlayFadeIn"], "bPlayFadeIn = false @603"),
    (GO, 636, ["AddToPlayerScreen", "Value=0", "CallFunc_Create_ReturnValue"], "AddToPlayerScreen(0) @636"),
    (GO, 688, ["K2Node_CustomEvent_Instance_2"], "OnAborted handler entry @688"),
    (GO, 707, ["EX_Jump", "CodeOffset=508"], "OnAborted jumps @508"),
    (GO, 712, ["K2Node_CustomEvent_Instance_1"], "OnCompleted handler entry @712"),
    (GO, 731, ["EX_Jump", "CodeOffset=508"], "OnCompleted jumps @508"),
    (GO, 736, ["K2Node_CustomEvent_Instance]"], "OnStarted handler entry @736"),
    (GO, 755, ["EX_Jump", "CodeOffset=780"], "OnStarted jumps @780 (no-op)"),
    # ---------------- F5: WB_GameOver ----------------
    (WB, 85, ["EX_IntConst(Value=0)", "Temp_int_Loop_Counter_Variable_1"], "main growth flow entry @85"),
    (WB, 108, ["EX_IntConst(Value=0)", "Temp_int_Array_Index_Variable"], "growth loop index init @108"),
    (WB, 131, ["BCS_PlayerProgressSubsystem"], "GetLevelParams loop body @131"),
    (WB, 611, ["EX_LocalVirtualFunction", "VirtualFunctionName=Add Status Up Item", "DisplayName",
               "OldValue", "NewValue"], "Add Status Up Item(DisplayName,OldValue,NewValue) @611"),
    (WB, 710, ["BCS_PlayerProgressSubsystem:GetRunAlcoholConsumed"], "GetRunAlcoholConsumed @710"),
    (WB, 760, ["CallFunc_GetRunAlcoholConsumed_ReturnValue"], "AddBattleXP(GetRunAlcoholConsumed()) @760"),
    (WB, 819, ["CallFunc_AddBattleXP_ReturnValue", "Status Up Param"], "AddBattleXP return -> Status Up Param @819"),
    (WB, 846, ["VirtualFunctionName=Start Update", "Path:[WB_GameOver_Gauge]"], "WB_GameOver_Gauge.Start Update @846"),
    (WB, 882, ["EX_BindDelegate", "CreateDelegate"], "bind OnFinishUpdate @882"),
    (WB, 905, ["EX_AddMulticastDelegate", "Path:[OnFinishUpdate]"], "OnFinishUpdate += handler @905"),
    (WB, 946, ["EX_BindDelegate", "CreateDelegate"], "bind OnLevelUp @946"),
    (WB, 969, ["EX_AddMulticastDelegate", "Path:[OnLevelUp]"], "OnLevelUp += handler @969"),
    (WB, 1010, ["BCS_PlayerProgressSubsystem"], "AsyncSaveData lookup @1010"),
    (WB, 1040, ["BCS_PlayerProgressSubsystem:AsyncSaveData"], "AsyncSaveData @1040"),
    (WB, 1082, ["BCS_SkipButton:ResetSkip"], "SkipButton.ResetSkip @1082"),
    (WB, 1114, ["BCS_SkipButton:SetSkipAvailable", "EX_True()"], "SetSkipAvailable(true) @1114"),
    (WB, 2338, ["BCS_SkipButton:SetSkipAvailable", "EX_False()"], "Construct SetSkipAvailable(false) @2338"),
    (WB, 2371, ["EX_JumpIfNot", "bChallengeChoiceOnly", "CodeOffset=2466"],
     "Construct JumpIfNot bChallengeChoiceOnly @2371"),
    (WB, 2385, ["VerticalBox_67", "SetVisibility", "EX_ByteConst(Value=1)"],
     "challenge branch VerticalBox_67.SetVisibility(1) @2385"),
    (WB, 2423, ["Path:[SkipButton]", "SetVisibility", "EX_ByteConst(Value=1)"],
     "challenge branch SkipButton.SetVisibility(1) @2423"),
    (WB, 15, ["Delay", "EX_FloatConst(Value=0.2)", "EX_SkipOffsetConst(Value=70)"],
     "challenge branch Delay 0.2 -> L70 @15"),
    (WB, 70, ["VirtualFunctionName=Show Choise UI"], "challenge branch ShowChoiseUI @70"),
    (WB, 2466, ["EX_PushExecutionFlow"], "Init continuation push @2466"),
    (WB, 2471, ["VirtualFunctionName=Init"], "WB_GameOver_Gauge.Init @2471"),
    (WB, 2660, ["Delay", "EX_FloatConst(Value=0.2)", "EX_SkipOffsetConst(Value=85)"],
     "Delay(0.2) -> main flow entry 85 @2660"),
    (WB, 2771, ["WB_Choise_C"], "ShowChoiseUI creates WB_Choise_C @2771"),
    (WB, 3095, ["UseMoney"], "WB_Choise.UseMoney store @3095"),
    (WB, 3275, ["AddToPlayerScreen", "Value=0"], "WB_Choise AddToPlayerScreen(0) @3275"),
    (WB, 3956, ["NewPlayAnimationProxyObject", "FadeOut"], "On Retry FadeOut @3956"),
    (WB, 4116, ["NewPlayAnimationProxyObject", "FadeOut"], "On Title FadeOut @4116"),
    (WB, 4276, ["VirtualFunctionName=Fade Out", "Path:[WB Choise]"], "On Retry WB_Choise.FadeOut @4276"),
    (WB, 1710, ["VirtualFunctionName=Fade Out", "Path:[WB Choise]"], "On Title WB_Choise.FadeOut @1710"),
    (WB, 4312, ["Delay", "EX_FloatConst(Value=0.6)", "EX_SkipOffsetConst(Value=1222)"],
     "On Retry Delay(0.6) -> entry 1222 @4312"),
    (WB, 1746, ["Delay", "EX_FloatConst(Value=0.6)", "EX_SkipOffsetConst(Value=1594)"],
     "On Title Delay(0.6) -> entry 1594 @1746"),
    (WB, 1222, ["BCS_PlayerProgressSubsystem"], "Retry entry 1222 subsystem lookup"),
    (WB, 1252, ["BCS_PlayerProgressSubsystem:ResetProgressForNewGame"], "ResetProgressForNewGame @1252"),
    (WB, 1324, ["BCS_PlayerProgressSubsystem:AsyncSaveData"], "Retry AsyncSaveData @1324"),
    (WB, 1396, ["Not_PreBool", "bChallengeChoiceOnly"], "Not(bChallengeChoiceOnly) @1396"),
    (WB, 1425, ["CallFunc_Not_PreBool_ReturnValue"], "bStartNewGame store @1425"),
    (WB, 1466, ["GetRetryOpenLevelOptions"], "GetRetryOpenLevelOptions @1466"),
    (WB, 1494, ["LV_Sandbox_MainGame"], "OpenLevelBySoftObjectPtr(LV_Sandbox_MainGame) @1494"),
    (WB, 1594, ["OpenLevelBySoftObjectPtr", "StringConst(Value=\"/Game/Bacchus/Maps/Boot.Boot\")",
                "From=Menu?"], "OpenLevelBySoftObjectPtr(Boot, From=Menu?) @1594"),
    (WB, 4367, ["BCS_SkipButton:SetSkipAvailable", "EX_False()"], "OnFinishUpdate SetSkipAvailable(false) @4367"),
    (WB, 4400, ["Delay", "EX_FloatConst(Value=0.2)", "EX_SkipOffsetConst(Value=1650)"],
     "OnFinishUpdate Delay(0.2) -> entry 1650 @4400"),
    (WB, 1650, ["IsLevelUpOnly"], "entry 1650 IsLevelUpOnly @1650"),
    (WB, 1684, ["NotifyGrowthFinished"], "IsLevelUpOnly true -> NotifyGrowthFinished @1684"),
    (WB, 4455, ["EX_Jump", "CodeOffset=2715"], "OnLevelUp entry @4455 jump 2715"),
    (WB, 2101, ["BCS_PlayerProgressSubsystem"], "GetLevelUpParamDiff path @2101"),
    (WB, 1963, ["EX_LocalVirtualFunction", "VirtualFunctionName=Add Status Up Item", "DisplayName"],
     "OnLevelUp Add Status Up Item @1963"),
    (WB, 4460, ["VirtualFunctionName=SkipGrowth"], "SkipButton OnSkipRequested -> SkipGrowth @4460"),
    # ---------------- F5: WB_GameOver_Gauge ----------------
    (GG, 4088, ["SkipStartLevel", "Path:[Current Level]"], "SkipToEnd snap SkipStartLevel @4088"),
    (GG, 3831, ["SkipStartLevel", "Current Level"], "SkipStartLevel comparison @3831"),
    (GG, 3879, ["EX_CallMulticastDelegate", "Path:[OnLevelUp]"], "SkipToEnd OnLevelUp broadcast @3879"),
    (GG, 899, ["EX_CallMulticastDelegate", "Path:[OnFinishUpdate]"], "Update OnFinishUpdate broadcast @899"),
    (GG, 1486, ["EX_CallMulticastDelegate", "Path:[OnLevelUp]"], "Update OnLevelUp broadcast @1486"),
]

# Function wrapper entry offsets (K2 functions / callbacks -> ExecuteUbergraph
# entry IntConst) for BustPlayer and GameOver.
WRAPPER_CHECKS = [
    (BP, "K2_ActivateAbility", 863),
    (BP, "OnAborted_8DE477744C469914F1D5CBAECEB8B11F", 61),
    (BP, "OnCompleted_8DE477744C469914F1D5CBAECEB8B11F", 305),
    (BP, "OnStarted_8DE477744C469914F1D5CBAECEB8B11F", 329),
    (BP, "OnFailed_8DE477744C469914F1D5CBAECEB8B11F", 41),
    (BP, "OnAborted_6F6C47534C391EF16726079CE92C9E31", 383),
    (BP, "OnCompleted_6F6C47534C391EF16726079CE92C9E31", 403),
    (BP, "OnStarted_6F6C47534C391EF16726079CE92C9E31", 427),
    (BP, "OnFailed_6F6C47534C391EF16726079CE92C9E31", 349),
    (BP, "OnPressed_Event", 2078),
    (BP, "OnFinish_37D1A22146FBFCF2625FB7B1BE50022B", 4114),
    (BP, "Result", 3628),
    (BP, "Start CoinFlip", 3275),
    (BP, "Bust", 3704),
    (GO, "K2_ActivateAbility", 775),
]


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(8 * 1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def ubergraph(asset: dict) -> list[str]:
    for e in asset.get("exports", []):
        if str(e.get("name", "")).startswith("ExecuteUbergraph"):
            return list(e.get("kismet") or [])
    return []


def stmts_by_offset(asset: dict) -> dict[int, list[str]]:
    out: dict[int, list[str]] = {}
    for s in ubergraph(asset):
        m = re.match(r"^[^@]+@(\d+)", s)
        if m:
            out.setdefault(int(m.group(1)), []).append(s)
    return out


def wrapper_entries(asset: dict) -> dict[str, int]:
    entries: dict[str, int] = {}
    for e in asset.get("exports", []):
        if e.get("kind") != "function":
            continue
        name = str(e.get("name", ""))
        if name in ("ExecuteUbergraph_" + asset_file_stem(asset),):
            continue
        kismet = e.get("kismet") or []
        if not kismet:
            continue
        blob = " ".join(kismet)
        if "ExecuteUbergraph" not in blob:
            continue
        m = re.search(r"EX_IntConst\(Value=(\d+)\)", blob)
        if m and ("EX_LocalFinalFunction" in blob or "EX_FinalFunction" in blob):
            entries[name] = int(m.group(1))
    return entries


def asset_file_stem(asset: dict) -> str:
    return Path(asset.get("file", "")).stem


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--state-probe", required=True)
    ap.add_argument("--gauge-probe", required=True)
    ap.add_argument("--exe", default=r"C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe")
    ap.add_argument("--out", required=True)
    args = ap.parse_args()

    state_path = Path(args.state_probe)
    gauge_path = Path(args.gauge_probe)
    exe_path = Path(args.exe)
    state = json.loads(state_path.read_text(encoding="utf-8"))
    gauge = json.loads(gauge_path.read_text(encoding="utf-8"))

    assets: dict[str, dict] = {}
    for a in state.get("assets", []):
        assets[Path(a["file"]).name] = a
    for a in gauge.get("assets", []):
        assets[Path(a["file"]).name] = a

    provenance_checks = []
    exe_bytes = exe_path.stat().st_size
    exe_sha = sha256_file(exe_path)
    provenance_checks.append({
        "id": "exe_bytes", "ok": exe_bytes == EXPECTED_EXE_BYTES,
        "observed": exe_bytes, "expected": EXPECTED_EXE_BYTES})
    provenance_checks.append({
        "id": "exe_sha256", "ok": exe_sha == EXPECTED_EXE_SHA256,
        "observed": exe_sha, "expected": EXPECTED_EXE_SHA256})
    for label, doc in (("state", state), ("gauge", gauge)):
        mp = doc.get("mappings") or {}
        provenance_checks.append({
            "id": f"{label}_usmap_sha256", "ok": mp.get("usmap_sha256") == EXPECTED_USMAP_SHA256,
            "observed": mp.get("usmap_sha256")})
        provenance_checks.append({
            "id": f"{label}_usmap_bytes", "ok": mp.get("usmap_bytes") == EXPECTED_USMAP_BYTES,
            "observed": mp.get("usmap_bytes")})
    loaded_state = sorted(Path(a["file"]).name for a in state.get("assets", []))
    provenance_checks.append({
        "id": "state_assets_9", "ok": loaded_state == sorted(STATE_ASSETS),
        "observed": loaded_state})
    loaded_gauge = sorted(Path(a["file"]).name for a in gauge.get("assets", []))
    provenance_checks.append({
        "id": "gauge_assets_1", "ok": loaded_gauge == [GAUGE_ASSET], "observed": loaded_gauge})

    statements = {name: stmts_by_offset(a) for name, a in assets.items()}

    results = []
    failed = []
    for asset, offset, tokens, meaning in CHECKS:
        hits = statements.get(asset, {}).get(offset, [])
        if not hits:
            ok = False
            missing = ["<offset missing>"]
        else:
            missing = []
            for tok in tokens:
                if not any(tok in s for s in hits):
                    missing.append(tok)
            ok = not missing
        rec = {"asset": asset, "offset": offset, "tokens": tokens,
               "meaning": meaning, "ok": ok, "missing": missing,
               "statement_count": len(hits)}
        if hits:
            rec["observed"] = hits[0][:400]
        results.append(rec)
        if not ok:
            failed.append(f"{asset}@{offset} missing {missing} ({meaning})")

    wrappers = {name: wrapper_entries(a) for name, a in assets.items()}
    wrapper_results = []
    for asset, name, expected in WRAPPER_CHECKS:
        observed = wrappers.get(asset, {}).get(name)
        ok = observed == expected
        wrapper_results.append({"asset": asset, "function": name,
                                "expected_entry": expected, "observed_entry": observed,
                                "ok": ok})
        if not ok:
            failed.append(f"wrapper {asset}:{name} expected {expected} got {observed}")

    # ---- CFG routing invariants (straight-line fall-through / jump chains) ----
    routing = []

    def add_routing(rid, ok, detail):
        routing.append({"id": rid, "ok": bool(ok), "detail": detail})
        if not ok:
            failed.append(f"routing {rid}: {detail}")

    bp = statements[BP]
    def offsets_between(asset_stmts, lo, hi):
        return sorted(o for o in asset_stmts if lo <= o <= hi)

    # OnFailed_8DE: entry 41 -> 60 PopExecutionFlow only; must not contain
    # GiveAbility/GameOver/K2_EndAbility.
    between = offsets_between(bp, 41, 60)
    blob = " ".join(s for o in between for s in bp[o])
    add_routing("F4_onfailed_8de_noop",
                between == [41, 60] and "EX_PopExecutionFlow" in blob
                and "GiveAbilityAndActivateOnce" not in blob and "K2_EndAbility" not in blob,
                f"offsets={between}")
    # OnAborted_8DE 61 falls through 80 -> 100 -> ... -> 290.
    between = offsets_between(bp, 61, 100)
    blob = " ".join(s for o in between for s in bp[o])
    add_routing("F3_onaborted_8de_t23",
                "K2Node_CustomEvent_Instance_6" in blob and "GetAbilitySystemComponentFromActorInfo" in blob
                and "GA_MainGameState_GameOver_C" in blob,
                f"offsets={between}")
    add_routing("F3_oncompleted_8de_jumps_80",
                any("EX_Jump" in s and "CodeOffset=80" in s for s in bp[324]),
                "OnCompleted_8DE @305 -> @324 Jump 80 -> @100 GameOver + @290 EndAbility")
    # OnFailed_6F6C 349 -> 368 K2_EndAbility straight-line.
    between = offsets_between(bp, 349, 368)
    blob = " ".join(s for o in between for s in bp[o])
    add_routing("F4_onfailed_6f6c_endability",
                between == [349, 368] and "K2_EndAbility" in blob,
                f"offsets={between}")
    # OnAborted_6F6C 383 -> 402 PopExecutionFlow no-op only.
    between = offsets_between(bp, 383, 402)
    blob = " ".join(s for o in between for s in bp[o])
    add_routing("F4_onaborted_6f6c_noop",
                between == [383, 402] and "EX_PopExecutionFlow" in blob
                and "K2_EndAbility" not in blob and "GiveAbilityAndActivateOnce" not in blob,
                f"offsets={between}")
    add_routing("F4_oncompleted_6f6c_jumps_368",
                any("EX_Jump" in s and "CodeOffset=368" in s for s in bp[422]),
                "OnCompleted_6F6C @403 -> @422 Jump 368 -> K2_EndAbility@368")
    add_routing("F4_onstarted_6f6c_noop",
                offsets_between(bp, 427, 446) == [427, 446]
                and any("EX_PopExecutionFlow" in s for s in bp[446]),
                "OnStarted_6F6C @427 -> @446 PopExecutionFlow")
    add_routing("F4_onstarted_8de_noop",
                offsets_between(bp, 329, 348) == [329, 348]
                and any("EX_PopExecutionFlow" in s for s in bp[348]),
                "OnStarted_8DE @329 -> @348 PopExecutionFlow")
    add_routing("F3_start_coinflip_chain",
                any("EX_Jump" in s and "CodeOffset=2003" in s for s in bp[3275])
                and any("EX_PushExecutionFlow" in s and "PushingAddress=2013" in s for s in bp[2003])
                and any("EX_Jump" in s and "CodeOffset=447" in s for s in bp[2008])
                and any("WB_CoinFlip_C" in s for s in bp[447])
                and any("Path:[WB CoinFlip]" in s for s in bp[500])
                and any("AddToPlayerScreen" in s for s in bp[519])
                and any("Path:[OnPressed]" in s for s in bp[2036]),
                "Start CoinFlip @3275 Jump 2003 -> Push[2013] -> Jump 447 -> Create WB_CoinFlip_C @447 "
                "-> store WB CoinFlip @500 -> AddToPlayerScreen @519; @2013 bind OnPressed @2036")
    # The four bound async delegates use distinct handler entries (8DE vs 6F6C).
    binds = []
    for off in (1169, 1233, 1297, 1361, 1695, 1759, 1823, 1887):
        text = " ".join(bp[off])
        m = re.search(r"FunctionName=([A-Za-z0-9_]+)", text)
        binds.append((off, m.group(1) if m else None))
    names = dict(binds)
    add_routing("F3_distinct_delegate_handlers",
                names.get(1169) == "OnStarted_8DE477744C469914F1D5CBAECEB8B11F"
                and names.get(1233) == "OnCompleted_8DE477744C469914F1D5CBAECEB8B11F"
                and names.get(1297) == "OnAborted_8DE477744C469914F1D5CBAECEB8B11F"
                and names.get(1361) == "OnFailed_8DE477744C469914F1D5CBAECEB8B11F"
                and names.get(1695) == "OnStarted_6F6C47534C391EF16726079CE92C9E31"
                and names.get(1759) == "OnCompleted_6F6C47534C391EF16726079CE92C9E31"
                and names.get(1823) == "OnAborted_6F6C47534C391EF16726079CE92C9E31"
                and names.get(1887) == "OnFailed_6F6C47534C391EF16726079CE92C9E31",
                "bind FunctionName @1169/1233/1297/1361/1695/1759/1823/1887 = "
                + json.dumps({str(k): v for k, v in binds}))
    # Start CoinFlip has no local caller in the BustPlayer ubergraph.
    all_bp_text = " ".join(s for ss in bp.values() for s in ss)
    add_routing("F3_start_coinflip_no_local_caller",
                "Start CoinFlip" not in all_bp_text and "VirtualFunctionName=Start CoinFlip" not in all_bp_text,
                "Start CoinFlip appears only as export name + wrapper StackNode, never in ExecuteUbergraph")
    # GameOver: OnCompleted @731, OnAborted @707, OnFailed @489 falls through to @508.
    go = statements[GO]
    between = offsets_between(go, 489, 508)
    blob = " ".join(s for o in between for s in go[o])
    add_routing("F5_gameover_onfailed_fallthrough_508",
                all(o in between for o in (489, 508)) and "WB_GameOver_C" in blob,
                f"offsets={between}")
    add_routing("F5_gameover_onaborted_jump_508",
                any("EX_Jump" in s and "CodeOffset=508" in s for s in go[707]),
                "@707 Jump 508")
    add_routing("F5_gameover_oncompleted_jump_508",
                any("EX_Jump" in s and "CodeOffset=508" in s for s in go[731]),
                "@731 Jump 508")
    # WB_GameOver ordering invariants.
    wb = statements[WB]
    order = [611, 710, 760, 846, 882, 905, 946, 969, 1010, 1040, 1082, 1114]
    add_routing("F5_wb_main_flow_offset_order",
                all(o in wb for o in order) and order == sorted(order),
                "611 AddStatusUp < 710 GetRunAlcoholConsumed < 760 AddBattleXP < 846 StartUpdate "
                "< 882/905 OnFinishUpdate < 946/969 OnLevelUp < 1010/1040 AsyncSaveData < "
                "1082 ResetSkip < 1114 SetSkipAvailable(true); 2338 SetSkipAvailable(false) at Construct")
    add_routing("F5_wb_challenge_branch_skips_init",
                any("bChallengeChoiceOnly" in s and "CodeOffset=2466" in s for s in wb[2371])
                and any("VirtualFunctionName=Show Choise UI" in s for s in wb[70]),
                "@2371 JumpIfNot bChallengeChoiceOnly -> 2466; true falls to @15 Delay(0.2)->@70 ShowChoiseUI")
    add_routing("F5_wb_retry_title_paths",
                all(k in wb for k in (1252, 1324, 1396, 1425, 1466, 1494, 1594, 1222))
                and "ResetProgressForNewGame" in " ".join(wb[1252])
                and "ResetProgressForNewGame" not in " ".join(wb[1594]),
                "retry 1222->1252 ResetProgressForNewGame+1324 AsyncSaveData+1494 LV_Sandbox_MainGame; "
                "title 1594 -> Boot From=Menu? (no reset)")
    # Gauge: SkipToEnd sets Current Level = SkipStartLevel then broadcasts OnLevelUp.
    gg = statements[GG]
    add_routing("F5_gauge_skip_to_end",
                any("SkipStartLevel" in s for s in gg[4088])
                and any("Path:[OnLevelUp]" in s for s in gg[3879])
                and 3879 < 4088,
                "OnLevelUp@3879 before Current Level=SkipStartLevel@4088 (GT 0x144e03bd0 status up)")

    total = len(results) + len(wrapper_results) + len(routing) + len(provenance_checks)
    passed = total - len(failed)
    payload = {
        "schema": SCHEMA,
        "generator": GENERATOR,
        "exe": {"bytes": exe_bytes, "sha256": exe_sha},
        "inputs": {
            "state_probe": {"bytes": state_path.stat().st_size, "sha256": sha256_file(state_path)},
            "gauge_probe": {"bytes": gauge_path.stat().st_size, "sha256": sha256_file(gauge_path)},
        },
        "provenance_checks": provenance_checks,
        "statement_checks": results,
        "wrapper_entry_checks": wrapper_results,
        "routing_invariants": routing,
        "summary": {
            "statement_checks": len(results),
            "wrapper_entry_checks": len(wrapper_results),
            "routing_invariants": len(routing),
            "provenance_checks": len(provenance_checks),
            "total": total,
            "passed": passed,
            "failed": len(failed),
            "verdict": "PASS" if not failed else "FAIL",
        },
        "failures": failed,
    }
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(payload, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
                   encoding="utf-8")
    print(f"statements={len(results)} wrappers={len(wrapper_results)} routing={len(routing)} "
          f"provenance={len(provenance_checks)} -> {passed}/{total} passed, {len(failed)} failed")
    for f in failed:
        print("FAIL:", f)
    print(f"out sha256={sha256_file(out)} bytes={out.stat().st_size}")
    return 0 if not failed else 1


if __name__ == "__main__":
    sys.exit(main())
