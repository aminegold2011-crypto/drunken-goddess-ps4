#!/usr/bin/env python3
"""Verify recovered search Blueprint K2 invariants against the committed summary.

The input is ``analysis/gameplay/p06_agent2_search_bp_summary.json`` produced by
``tools/gameplay/k2_bytecode_printer.py --summary-out`` from the derived
``dgps4.search_bp_bytecode/2`` dump of the 11 search-related cooked packages.
Optional ``--raw`` checks the raw derived dump hash/counts as well.

This script only reads derived metadata (no original game files required).
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path
from typing import Any

EXPECTED_RAW_SHA256 = "d16794208a602afddda77c1e5996263c82e6c6fd56a65bb2b750ca6974c26dfc"
EXPECTED_USMAP_SHA256 = "d43af4f51953947968efc9240a9eb132e35e58495910d6eb671f879fc08ad0de"


class Checker:
    def __init__(self) -> None:
        self.passed = 0
        self.failed = 0

    def check(self, name: str, cond: bool, detail: str = "") -> None:
        if cond:
            self.passed += 1
            print(f"[PASS] {name}")
        else:
            self.failed += 1
            print(f"[FAIL] {name}" + (f": {detail}" if detail else ""))

    def eq(self, name: str, actual: Any, expected: Any) -> None:
        self.check(name, actual == expected, f"actual={actual!r} expected={expected!r}")

    def subset(self, name: str, actual: Any, expected: set) -> None:
        missing = sorted(expected - set(actual))
        self.check(name, not missing, f"missing={missing}")


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument(
        "--summary",
        default=str(Path(__file__).resolve().parents[2] / "analysis/gameplay/p06_agent2_search_bp_summary.json"),
        help="path to p06_agent2_search_bp_summary.json",
    )
    ap.add_argument("--raw", default=None, help="optional path to raw search_bp_bytecode_raw.json")
    args = ap.parse_args(argv)

    summary_path = Path(args.summary)
    doc = json.loads(summary_path.read_text(encoding="utf-8"))
    c = Checker()

    c.eq("summary schema", doc.get("schema"), "dgps4.search_bp_bytecode_summary/2")
    c.eq("source schema", doc.get("source_schema"), "dgps4.search_bp_bytecode/2")
    c.eq("raw dump sha256", doc.get("source_dump_sha256"), EXPECTED_RAW_SHA256)
    c.eq("usmap sha256", doc.get("source_usmap_sha256"), EXPECTED_USMAP_SHA256)
    c.eq("cue4parse version", doc.get("cue4parse_version"), "1.2.2.202612")
    c.eq("package count", doc.get("package_count"), 11)
    c.eq("function count", doc.get("function_count"), 74)
    c.eq("bytecode expression count", doc.get("source_bytecode_expression_count"), 1228)
    c.eq("error count", doc.get("source_error_count"), 0)
    c.eq("errors empty", doc.get("source_errors"), [])
    c.eq("EGame", doc.get("source_egame"), "GAME_UE5_8")

    if args.raw:
        raw_path = Path(args.raw)
        raw_bytes = raw_path.read_bytes()
        raw = json.loads(raw_bytes.decode("utf-8"))
        c.eq("raw file sha256", hashlib.sha256(raw_bytes).hexdigest(), EXPECTED_RAW_SHA256)
        c.eq("raw schema", raw.get("schema"), "dgps4.search_bp_bytecode/2")
        c.eq("raw packages", raw.get("package_count"), 11)
        c.eq("raw functions", raw.get("function_count"), 74)
        c.eq("raw bytecode exprs", raw.get("bytecode_expression_count"), 1228)
        c.eq("raw error count", raw.get("error_count"), 0)

    pkg_by_asset: dict[str, dict] = {}
    for p in doc["packages"]:
        pkg_by_asset[Path(p["file"]).name] = p
    c.eq("package assets", sorted(pkg_by_asset), sorted([
        "BP_ApproachMessage.uasset",
        "BP_InteractObjectReward.uasset",
        "BP_InteractObject_Rabbit.uasset",
        "BP_LookPlayerCamera.uasset",
        "BP_Player_Search.uasset",
        "BP_SendEventVolume.uasset",
        "BP_WarpPoint.uasset",
        "GA_SearchMode_Player.uasset",
        "GA_SearchMode_Player_SearchInteractObject.uasset",
        "GA_SearchMode_Player_StartFromLose.uasset",
        "GA_SearchMode_Player_StartFromWin.uasset",
    ]))

    def fn(asset: str, name: str) -> dict:
        p = pkg_by_asset[asset]
        for f in p["functions"]:
            if f["name"] == name:
                return f
        raise AssertionError(f"missing function {asset}::{name}")

    def has_fn(asset: str, name: str) -> bool:
        return any(f["name"] == name for f in pkg_by_asset[asset]["functions"])

    def entries(asset: str, ubergraph: str) -> dict[str, tuple[int, int]]:
        out: dict[str, tuple[int, int]] = {}
        for f in pkg_by_asset[asset]["functions"]:
            for ec in f.get("entry_calls") or []:
                if ec.get("ubergraph") == ubergraph:
                    out[f["name"]] = (ec["byte_offset"], ec["target_statement_index"])
        return out

    def edge_set(f: dict) -> set[tuple[int, str, int, int | None]]:
        out: set[tuple[int, str, int, int | None]] = set()
        for rec in f.get("statement_edges") or []:
            for e in rec.get("edges") or []:
                out.add((rec["statement_index"], e["kind"], e["kind_offset"], e["target_statement_index"]))
        return out

    def default_props(asset: str) -> dict[str, dict]:
        p = pkg_by_asset[asset]
        out: dict[str, dict] = {}
        for d in p.get("defaults") or []:
            props = {}
            for pr in d.get("properties") or []:
                props[pr["name"]] = pr
            out[d["name"]] = props
        return out

    # ---- class hierarchy (BlueprintGeneratedClass SuperStruct) ----
    expected_parents = {
        "BP_LookPlayerCamera.uasset": ("BP_LookPlayerCamera_C", "/Script/Engine.Actor"),
        "BP_ApproachMessage.uasset": ("BP_ApproachMessage_C", "/Script/Bacchus.BCS_ApproachMessageActor"),
        "BP_InteractObjectReward.uasset": ("BP_InteractObjectReward_C", "/Script/Bacchus.BCS_InteractObjectReward"),
        "BP_WarpPoint.uasset": ("BP_WarpPoint_C", "/Script/Engine.Actor"),
        "GA_SearchMode_Player.uasset": ("GA_SearchMode_Player_C", "/Script/Bacchus.BCS_GameplayAbility"),
        "GA_SearchMode_Player_SearchInteractObject.uasset": (
            "GA_SearchMode_Player_SearchInteractObject_C",
            "/Game/Bacchus/Gameplay/Search/Player/Ability/GA_SearchMode_Player.GA_SearchMode_Player_C",
        ),
        "GA_SearchMode_Player_StartFromLose.uasset": (
            "GA_SearchMode_Player_StartFromLose_C",
            "/Game/Bacchus/Gameplay/Search/Player/Ability/GA_SearchMode_Player.GA_SearchMode_Player_C",
        ),
        "GA_SearchMode_Player_StartFromWin.uasset": (
            "GA_SearchMode_Player_StartFromWin_C",
            "/Game/Bacchus/Gameplay/Search/Player/Ability/GA_SearchMode_Player.GA_SearchMode_Player_C",
        ),
        "BP_Player_Search.uasset": ("BP_Player_Search_C", "/Script/Bacchus.BCS_SearchModeCharacter"),
        "BP_InteractObject_Rabbit.uasset": ("BP_InteractObject_Rabbit_C", "/Script/Bacchus.BCS_InteractObject_Rabbit"),
        "BP_SendEventVolume.uasset": ("BP_SendEventVolume_C", "/Script/Engine.Actor"),
    }
    for asset, (cls, super_path) in expected_parents.items():
        classes = pkg_by_asset[asset].get("classes") or []
        ok = any(x.get("name") == cls and x.get("super_path") == super_path for x in classes)
        c.check(f"parent {cls} -> {super_path}", ok, f"classes={classes}")

    # ---- serialized CDO defaults ----
    reward_defaults = default_props("BP_InteractObjectReward.uasset")["Default__BP_InteractObjectReward_C"]
    c.eq("reward System Template", reward_defaults["System Template"]["value"],
         "NiagaraSystem'/Game/Bacchus/Art/NS_AnimeAura_Noise_Hard_Blue.NS_AnimeAura_Noise_Hard_Blue'")
    c.eq("reward Outline Material", reward_defaults["Outline Material"]["value"],
         "MaterialInstanceConstant'/Game/Bacchus/Art/Shared/BaseMaterial/MI_OverlayOutline_Focus_Glow.MI_OverlayOutline_Focus_Glow'")
    c.eq("reward HintOutlineMaterial", reward_defaults["HintOutlineMaterial"]["value"],
         "MaterialInstanceConstant'/Game/Bacchus/Art/Shared/BaseMaterial/MI_OverlayOutline_Hint_SoulGlow_M2.MI_OverlayOutline_Hint_SoulGlow_M2'")
    c.eq("reward Effect Scale", reward_defaults["Effect Scale"]["value"], "0.1")
    c.eq("reward FocusScale", reward_defaults["FocusScale"]["value"], "1")
    c.eq("reward FocusLiftHeight", reward_defaults["FocusLiftHeight"]["value"], "5")
    c.eq("reward InteractActionText", reward_defaults["InteractActionText"]["value"], "確認（仮）")
    c.eq("reward Effect Offset", reward_defaults["Effect Offset"]["value"], "X=0.000 Y=0.000 Z=0.000 (FVector)")
    c.eq("reward Delta Location", reward_defaults["Delta Location"]["value"], "X=0.000 Y=0.000 Z=0.000 (FVector)")

    rabbit_defaults = default_props("BP_InteractObject_Rabbit.uasset")["Default__BP_InteractObject_Rabbit_C"]
    c.eq("rabbit Script", rabbit_defaults["Script"]["value"],
         "/Game/Bacchus/EventScript/Search/CS_Search_Rabbit.CS_Search_Rabbit")
    c.eq("rabbit FocusSound", rabbit_defaults["FocusSound"]["value"],
         "SoundWave'/Game/Bacchus/Audio/SE/SearchFocus.SearchFocus'")
    c.eq("rabbit InteractSound", rabbit_defaults["InteractSound"]["value"],
         "SoundWave'/Game/Bacchus/Audio/SE/CheckButton.CheckButton'")
    c.eq("rabbit InteractActionText", rabbit_defaults["InteractActionText"]["value"], "")
    c.check("rabbit RootComponent is InteractBox",
            "Default__BP_InteractObject_Rabbit_C:InteractBox" in rabbit_defaults["RootComponent"]["value"])
    c.check("rabbit components present",
            all(k in rabbit_defaults for k in ("RabbitSprite", "MemoSprite", "SmokeFlipbook", "InteractBox")))

    player_defaults = default_props("BP_Player_Search.uasset")["Default__BP_Player_Search_C"]
    c.eq("player Is Won default", player_defaults["Is Won"]["value"], "True")
    c.eq("player Search Mode UI Class default", player_defaults["Search Mode UI Class"]["value"],
         "/Game/Bacchus/Art/UI/SeachMode/WB_SearchMode.WB_SearchMode_C")
    c.check("player SearchModeCharacterDataAsset default",
            "/Game/Bacchus/Gameplay/Search/Player/Data_PlayerSearch.Data_PlayerSearch"
            in player_defaults["SearchModeCharacterDataAsset"]["value"])
    c.check("player components present",
            all(k in player_defaults for k in ("AbilitySystem", "SteamNativeBridge", "Mesh", "CharacterMovement", "CapsuleComponent")))

    look_defaults = default_props("BP_LookPlayerCamera.uasset")["Default__BP_LookPlayerCamera_C"]
    c.check("look camera Texture default",
            "/Game/Bacchus/Art/Character/Fam/Texture/T_FAM_STAND/T_FAM_STAND1_I_TYPEA.T_FAM_STAND1_I_TYPEA"
            in look_defaults["Texture"]["value"])
    c.eq("warp point defaults only empty CDO",
         [(d["name"], d["properties"]) for d in pkg_by_asset["BP_WarpPoint.uasset"]["defaults"]],
         [("Default__BP_WarpPoint_C", [])])
    c.eq("warp point has no functions", pkg_by_asset["BP_WarpPoint.uasset"]["functions"], [])
    c.eq("approach message defaults only UberGraphFrame",
         sorted(default_props("BP_ApproachMessage.uasset")["Default__BP_ApproachMessage_C"]), ["UberGraphFrame"])
    c.eq("send event volume defaults only UberGraphFrame",
         sorted(default_props("BP_SendEventVolume.uasset")["Default__BP_SendEventVolume_C"]), ["UberGraphFrame"])

    # ---- BP_InteractObjectReward: functions, entry map, control flow ----
    reward_ug = fn("BP_InteractObjectReward.uasset", "ExecuteUbergraph_BP_InteractObjectReward")
    c.eq("reward ubergraph statement count", reward_ug["bytecode_count"], 239)
    expected_reward_entries = {
        "ChobiStopAura": (6605, 235),
        "EndFocus": (891, 42),
        "Interacted": (1003, 47),
        "On Confierm Reward": (2857, 121),
        "OnAccept": (1946, 83),
        "OnEndedDelegate_Event": (4164, 171),
        "OnEndSearchMode": (4035, 163),
        "OnReject": (2046, 89),
        "OnStartSearchMode": (3985, 161),
        "ReceiveBeginPlay": (2628, 111),
        "ShowChoiseWidget": (4774, 190),
        "ShowDialogueForSearch": (4591, 185),
        "StartFocus": (1941, 82),
        "UpdateSoulTransform": (5923, 219),
    }
    c.eq("reward event entry map", entries("BP_InteractObjectReward.uasset", "ExecuteUbergraph_BP_InteractObjectReward"),
         expected_reward_entries)
    c.eq("reward function set", sorted(f["name"] for f in pkg_by_asset["BP_InteractObjectReward.uasset"]["functions"]), sorted([
        "ApplyFocusOverlay", "ApplyHintOutline", "BeginFocusExit", "CanGetAnyAward", "CanInteract",
        "ChobiStopAura", "ClearHintOutline", "EndFocus", "ExecuteUbergraph_BP_InteractObjectReward",
        "HasAnyWardData", "HideDialogueForSearch", "HideSoul", "Interacted", "On Confierm Reward",
        "OnAccept", "OnEndedDelegate_Event", "OnEndSearchMode", "OnReject", "OnStartSearchMode",
        "ReceiveBeginPlay", "ReducePlayerAlcohol", "RefreshHintOutline", "Remove Widgets",
        "ShowChoiseWidget", "ShowDialogueForSearch", "StartFocus", "Stop Aura", "StopSoulLoopSE",
        "UpdateSoulTransform", "UserConstructionScript",
    ]))

    reward_edges = edge_set(reward_ug)
    reward_required_edges = {
        (0, "EX_PushExecutionFlow", 6620, 237),      # return target
        (31, "EX_Jump", 515, 22),                    # EndFocus delay-block entry loop
        (35, "EX_PushExecutionFlow", 855, 40),       # StartFocus play SE
        (45, "EX_SkipOffsetConst", 708, 31),         # RetriggerableDelay(FocusExitDuration) -> @515
        (53, "EX_JumpIfNot", 1240, 58),              # bIsSkipRewardChoiceUI -> soul/UI path
        (58, "EX_PushExecutionFlow", 1802, 79),      # RunScript CS_Search_InteractSoul
        (59, "EX_PushExecutionFlow", 1666, 74),      # input mode + CurrentInteractingObject
        (82, "EX_Jump", 713, 32),                    # StartFocus -> parent StartFocus
        (98, "EX_PushExecutionFlow", 2451, 106),     # OnReject -> WB_Coin.End
        (104, "EX_SkipOffsetConst", 476, 20),        # Delay(1.0) -> deactivate SoulAura_Loop
        (111, "EX_PushExecutionFlow", 2822, 119),    # BeginPlay -> PF_GHOST_A.SetVisibility(false)
        (121, "EX_PushExecutionFlow", 2935, 125),    # On Confierm Reward -> loop init
        (131, "EX_PushExecutionFlow", 3366, 138),    # reward-effect loop body continuation
        (140, "EX_Jump", 2981, 127),                 # reward-effect loop back edge
        (141, "EX_JumpIfNot", 3959, 158),            # !bIsSpendSearchCost -> reject branch
        (161, "EX_SkipOffsetConst", 15, 2),          # OnStartSearchMode DelayUntilNextTick
        (163, "EX_PushExecutionFlow", 4113, 168),    # OnEndSearchMode cleanup
        (171, "EX_PushExecutionFlow", 4174, 173),    # OnEndedDelegate_Event return -> cleanup
        (172, "EX_Jump", 3440, 141),                 # OnEndedDelegate_Event -> grant/reject block
        (183, "EX_SkipOffsetConst", 669, 29),        # cleanup Delay(1.0) -> SoulAura_Loop.SetActive(false)
    }
    c.subset("reward control-flow edges", reward_edges, reward_required_edges)
    c.eq("reward switch internal unresolved offsets", reward_ug["unresolved_targets"], [5237, 5251, 5260])

    can_interact = fn("BP_InteractObjectReward.uasset", "CanInteract")
    c.eq("reward CanInteract calls", can_interact["calls"], [
        "BCS_SearchModeSubsystem.IsCanSearch", "KismetMathLibrary.BooleanAND",
        "KismetMathLibrary.Not_PreBool", "SubsystemBlueprintLibrary.GetWorldSubsystem",
    ])
    c.check("reward CanInteract reads bIsEventScene",
            any(v["property"] == "BCS_SearchModeSubsystem.bIsEventScene" for v in can_interact["instance_variables"]))

    half = fn("BP_InteractObjectReward.uasset", "ApplyFocusOverlay")
    c.subset("ApplyFocusOverlay calls", half["calls"], {
        "KismetSystemLibrary.GetObjectName", "KismetMathLibrary.BooleanOR",
        "KismetMaterialLibrary.CreateDynamicMaterialInstance", "MaterialInstanceDynamic.SetScalarParameterValue",
        "MeshComponent.SetOverlayMaterial", "KismetSystemLibrary.IsValid",
    })
    c.subset("ApplyFocusOverlay names", half["name_constants"], {"FocusStartTime", "FocusEndTime"})
    c.eq("ApplyFocusOverlay -10000 constant", half["float_constants"], [-10000.0])
    c.subset("ApplyFocusOverlay early-out edges", edge_set(half), {
        (6, "EX_JumpIfNot", 305, 10), (11, "EX_JumpIfNot", 510, 16),
    })

    hint = fn("BP_InteractObjectReward.uasset", "ApplyHintOutline")
    c.subset("ApplyHintOutline calls", hint["calls"], {
        "KismetSystemLibrary.IsValid", "KismetMathLibrary.BooleanOR", "KismetMathLibrary.BooleanAND",
        "KismetMathLibrary.NotEqual_ObjectObject", "MeshComponent.SetOverlayMaterial",
    })
    c.check("ApplyHintOutline reads bShowHintOutlineWithoutAura",
            any(v["property"] == "bShowHintOutlineWithoutAura" for v in hint["instance_variables"]))
    bfe = fn("BP_InteractObjectReward.uasset", "BeginFocusExit")
    c.subset("BeginFocusExit names", bfe["name_constants"], {"ExitDuration", "FocusEndTime"})
    c.subset("BeginFocusExit calls", bfe["calls"], {
        "KismetSystemLibrary.IsValid", "MaterialInstanceDynamic.SetScalarParameterValue",
        "MaterialInstanceDynamic.K2_GetScalarParameterValue",
    })

    cga = fn("BP_InteractObjectReward.uasset", "CanGetAnyAward")
    c.subset("CanGetAnyAward calls", cga["calls"], {
        "KismetArrayLibrary.Array_Length", "KismetArrayLibrary.Array_Get", "KismetSystemLibrary.IsValid",
    })
    c.check("CanGetAnyAward reads InteractPointData",
            any(v["property"] == "BCS_InteractObject.InteractPointData" for v in cga["instance_variables"]))
    hass = fn("BP_InteractObjectReward.uasset", "HasAnyWardData")
    c.eq("HasAnyWardData calls", hass["calls"], ["KismetArrayLibrary.Array_IsNotEmpty"])
    c.check("HasAnyWardData reads InteractPointData",
            any(v["property"] == "BCS_InteractObject.InteractPointData" for v in hass["instance_variables"]))

    c.check("OnEndedDelegate_Event stores EndedObject local",
            "EndedObject" in fn("BP_InteractObjectReward.uasset", "OnEndedDelegate_Event")["local_variables"])
    c.subset("ClearHintOutline calls", fn("BP_InteractObjectReward.uasset", "ClearHintOutline")["calls"], {
        "KismetSystemLibrary.IsValid", "MeshComponent.GetOverlayMaterial", "KismetMathLibrary.EqualEqual_ObjectObject",
        "MeshComponent.SetOverlayMaterial",
    })
    c.subset("RefreshHintOutline calls", fn("BP_InteractObjectReward.uasset", "RefreshHintOutline")["calls"], {
        "KismetSystemLibrary.IsValid", "KismetMathLibrary.BooleanAND", "MeshComponent.SetOverlayMaterial",
    })
    c.subset("Stop Aura virtual calls", fn("BP_InteractObjectReward.uasset", "Stop Aura")["virtual_calls"], {
        "Deactivate", "ClearHintOutline",
    })
    c.eq("StopSoulLoopSE calls", fn("BP_InteractObjectReward.uasset", "StopSoulLoopSE")["calls"], [])
    c.subset("StopSoulLoopSE float constants", fn("BP_InteractObjectReward.uasset", "StopSoulLoopSE")["float_constants"], {1.0})
    c.subset("Remove Widgets virtual calls", fn("BP_InteractObjectReward.uasset", "Remove Widgets")["virtual_calls"], {"RemoveFromParent"})

    c.subset("reward ubergraph calls", reward_ug["calls"], {
        "ActorComponent.K2_DestroyComponent", "BCS_AudioLibrary.PlaySE",
        "BCS_GlobalAbilitySystem.SendGameplayEventToAll", "BCS_InteractObject.CanAcceptInteractInput",
        "BCS_InteractObject.EndFocus", "BCS_InteractObject.Interacted", "BCS_InteractObject.StartFocus",
        "BCS_InteractObjectReward.BroadcastRewardAcquired", "BCS_InteractObjectReward.BroadcastRewardRejected",
        "BCS_InteractObjectReward.ClearChoiceDialogueText", "BCS_InteractObjectReward.GetChoiceAcceptText",
        "BCS_InteractObjectReward.GetChoiceRejectText", "BCS_InteractObjectReward.HideSoulWithFade",
        "BCS_InteractObjectReward.ShowSoulWithFade", "BCS_SoulSubsystem.GetAssignedSoul",
        "BCS_SoulSubsystem.GetSoulIconFlipbook", "CBS_ScriptLibrary.RunScript",
        "GameplayStatics.GetPlayerCameraManager", "GameplayStatics.GetPlayerController",
        "KismetArrayLibrary.Array_Get", "KismetArrayLibrary.Array_Length", "KismetMathLibrary.Add_IntInt",
        "KismetMathLibrary.Add_VectorVector", "KismetMathLibrary.BooleanAND",
        "KismetMathLibrary.Conv_DoubleToVector", "KismetMathLibrary.FindLookAtRotation",
        "KismetMathLibrary.GetForwardVector", "KismetMathLibrary.Greater_IntInt",
        "KismetMathLibrary.Less_IntInt", "KismetMathLibrary.MakeVector",
        "KismetMathLibrary.Multiply_VectorVector", "KismetMathLibrary.Not_PreBool",
        "KismetSystemLibrary.Delay", "KismetSystemLibrary.DelayUntilNextTick",
        "KismetSystemLibrary.IsValid", "KismetSystemLibrary.MakeLiteralText",
        "KismetSystemLibrary.RetriggerableDelay", "KismetSystemLibrary.SetBoolPropertyByName",
        "KismetSystemLibrary.SetIntPropertyByName", "KismetSystemLibrary.SetStructurePropertyByName",
        "KismetSystemLibrary.SetTextPropertyByName", "MeshComponent.SetOverlayMaterial",
        "NiagaraFunctionLibrary.SpawnSystemAttached", "SceneComponent.K2_AddLocalOffset",
        "SceneComponent.K2_GetComponentLocation", "SceneComponent.K2_SetWorldLocation",
        "SceneComponent.K2_SetWorldRotation", "SceneComponent.SetVisibility",
        "SubsystemBlueprintLibrary.GetGameInstanceSubsystem", "SubsystemBlueprintLibrary.GetWorldSubsystem",
        "UserWidget.AddToPlayerScreen", "WidgetBlueprintLibrary.Create",
        "WidgetBlueprintLibrary.GetAllWidgetsOfClass", "WidgetBlueprintLibrary.SetInputMode_GameAndUIEx",
    })
    c.subset("reward ubergraph virtual calls", reward_ug["virtual_calls"], {
        "Activate", "ApplyFocusOverlay", "ApplyHintOutline", "BeginFocusExit", "CanGetAnyAward",
        "CanInteract", "ClearHintOutline", "Deactivate", "End", "FadeOut", "GetCameraLocation",
        "GetCameraRotation", "HasAnyWardData", "On Confierm Reward", "RefreshHintOutline",
        "Remove Widgets", "RemoveFromParent", "SetActive", "SetCanInteract", "SetFlipbook",
        "Start", "Stop Aura", "UpdateSoulTransform",
    })
    c.subset("reward ubergraph object constants", [o["name"] for o in reward_ug["object_constants"]], {
        "BCS_GlobalAbilitySystem", "BCS_SearchModeSubsystem", "BCS_SoulSubsystem",
        "CS_Search_InteractSoul", "CheckButton", "SearchFocus", "Soul_Interact",
        "WB_Choise_C", "WB_CommonDialogue_ForSearch_C", "WB_SearchMode_C",
    })
    c.subset("reward ubergraph name constants", reward_ug["name_constants"], {
        "Bacchus.Event.InteractReward.Granted", "ExecuteUbergraph_BP_InteractObjectReward",
        "InteractPointData", "Text_Left", "Text_Right", "UseMoney",
        "UseMoneyCountRight", "UseMoneyRight", "bReturnPressesLeft",
    })
    c.subset("reward ubergraph localization keys", reward_ug["string_constants"], {
        "DA_LocalizeTextData_UI", "SYS_05BTN_DRK_SOUL_010", "SYS_05BTN_DRK_SOUL_000",
    })
    reward_texts = [t.get("key") for t in reward_ug["text_constants"] if t.get("key")]
    c.eq("reward ubergraph text constants", reward_texts,
         ["SYS_05BTN_DRK_SOUL_010", "SYS_05BTN_DRK_SOUL_000"])
    c.check("reward ubergraph has empty TEXT('') constant",
            any(not t.get("key") and not t.get("table") for t in reward_ug["text_constants"]))
    c.subset("reward ubergraph float constants", reward_ug["float_constants"], {0.0, 1.0, 15.0, 150.0})
    c.subset("reward ubergraph instance variables", [v["property"] for v in reward_ug["instance_variables"]], {
        "bUseAuraEffect", "SpawnedAuraEffect", "OutlineActor", "System Template",
        "StaticMeshActor.StaticMeshComponent", "SoulAura_Loop", "BCS_InteractObject.bIsFocused",
        "Outline Material", "FocusExitDuration", "Soul DataAsset",
        "BCS_SearchModeSubsystem.CurrentInteractingObject", "BCS_InteractObject.InteractPointID",
        "BCS_InteractObject.InteractPointData", "PF_GHOST_A", "WB Choise", "WB Dialoge",
        "OnPressedLeft", "OnPressedRight", "SoulRoot", "WB_Coin",
        "BCS_InstancedObject.OnEndedDelegate", "BCS_GamePhaseSubsystem.OnStartGamePhase",
        "BCS_GamePhaseSubsystem.OnEndGamePhase",
    })

    rpa = fn("BP_InteractObjectReward.uasset", "ReducePlayerAlcohol")
    c.subset("ReducePlayerAlcohol calls", rpa["calls"], {
        "BCS_DrinkerStatusComponent.AddCurrentAlcohol", "KismetMathLibrary.Multiply_IntInt",
    })
    c.check("ReducePlayerAlcohol negates Value", -1 in rpa["int_constants"])

    ucs = fn("BP_InteractObjectReward.uasset", "UserConstructionScript")
    c.subset("reward UserConstructionScript calls", ucs["calls"], {
        "SceneComponent.K2_AddLocalOffset", "SceneComponent.SetRelativeScale3D",
    })

    # play SE / checkbutton / CS_Search_InteractSoul linkage: encoded in names/objects/edges above
    c.check("Interacted calls CS_Search_InteractSoul script",
            any(o["name"] == "CS_Search_InteractSoul" and "CS_Search_InteractSoul" in o["path"]
                for o in reward_ug["object_constants"]))

    # ---- BP_InteractObject_Rabbit ----
    c.check("rabbit has no ubergraph", not any(f["name"].startswith("ExecuteUbergraph") for f in pkg_by_asset["BP_InteractObject_Rabbit.uasset"]["functions"]))
    c.eq("rabbit functions", sorted(f["name"] for f in pkg_by_asset["BP_InteractObject_Rabbit.uasset"]["functions"]),
         ["HideCoinPanel", "ShowCoinPanel"])
    hide_coin = fn("BP_InteractObject_Rabbit.uasset", "HideCoinPanel")
    show_coin = fn("BP_InteractObject_Rabbit.uasset", "ShowCoinPanel")
    for label, f, vcall in (("HideCoinPanel", hide_coin, "End"), ("ShowCoinPanel", show_coin, "Start")):
        c.eq(f"rabbit {label} statement count", f["bytecode_count"], 18)
        c.subset(f"rabbit {label} calls", f["calls"], {
            "WidgetBlueprintLibrary.GetAllWidgetsOfClass", "KismetArrayLibrary.Array_Get",
            "KismetArrayLibrary.Array_Length", "KismetMathLibrary.Less_IntInt",
            "KismetMathLibrary.Add_IntInt",
        })
        c.eq(f"rabbit {label} virtual call", f["virtual_calls"], [vcall])
        c.check(f"rabbit {label} WB_SearchMode_C + WB_Coin",
                any(o["name"] == "WB_SearchMode_C" for o in f["object_constants"])
                and any(v["property"] == "WB_Coin" for v in f["instance_variables"]))
        c.subset(f"rabbit {label} loop edge", edge_set(f), {(15, "EX_Jump", 114, 5)})

    # ---- BP_Player_Search ----
    player_pkg = pkg_by_asset["BP_Player_Search.uasset"]
    c.eq("player function set", sorted(f["name"] for f in player_pkg["functions"]), sorted([
        "End Search Mode", "ExecuteUbergraph_BP_Player_Search",
        "InpActEvt_IA_Interact_K2Node_EnhancedInputActionEvent_0",
        "InpActEvt_IA_Look_K2Node_EnhancedInputActionEvent_1",
        "InpActEvt_IA_Move_K2Node_EnhancedInputActionEvent_2",
        "On Serach Exhaused", "On Start Search", "OnChangeSearchableCount",
        "ReceiveBeginPlay", "Reset Talk Last", "SetupCommon", "SetupLight",
        "Start Event Phase", "Start Search Phase", "Talk Last Search Turn",
    ]))
    player_ug = fn("BP_Player_Search.uasset", "ExecuteUbergraph_BP_Player_Search")
    c.eq("player ubergraph statement count", player_ug["bytecode_count"], 278)
    c.eq("player event entry map", entries("BP_Player_Search.uasset", "ExecuteUbergraph_BP_Player_Search"), {
        "End Search Mode": (4532, 192),
        "InpActEvt_IA_Interact_K2Node_EnhancedInputActionEvent_0": (6746, 268),
        "InpActEvt_IA_Look_K2Node_EnhancedInputActionEvent_1": (5233, 215),
        "InpActEvt_IA_Move_K2Node_EnhancedInputActionEvent_2": (6546, 260),
        "On Serach Exhaused": (5433, 223),
        "On Start Search": (4527, 191),
        "OnChangeSearchableCount": (5671, 231),
        "ReceiveBeginPlay": (4229, 181),
        "Reset Talk Last": (5959, 239),
        "Start Event Phase": (5969, 241),
        "Start Search Phase": (5964, 240),
        "Talk Last Search Turn": (5730, 235),
    })
    c.subset("player control-flow edges", edge_set(player_ug), {
        (2, "EX_PushExecutionFlow", 40, 6), (3, "EX_PushExecutionFlow", 52, 8),
        (4, "EX_JumpIfNot", 108, 16), (8, "EX_JumpIfNot", 67, 10),
        (11, "EX_JumpIfNot", 96, 14), (40, "EX_PushExecutionFlow", 1003, 44),
        (44, "EX_SkipOffsetConst", 1058, 46), (48, "EX_SkipOffsetConst", 1226, 50),
        (65, "EX_JumpIfNot", 1642, 68), (79, "EX_JumpIfNot", 2233, 93),
        (93, "EX_PushExecutionFlow", 2807, 112), (94, "EX_PushExecutionFlow", 2836, 115),
        (114, "EX_Jump", 1657, 70), (121, "EX_SkipOffsetConst", 1422, 59),
        (126, "EX_Jump", 1768, 75), (127, "EX_JumpIfNot", 3178, 125),
        (129, "EX_JumpIfNot", 3224, 131), (134, "EX_Jump", 3166, 123),
        (147, "EX_PushExecutionFlow", 3209, 129), (148, "EX_Jump", 3194, 127),
        (150, "EX_PushExecutionFlow", 3835, 157), (153, "EX_JumpIfNot", 3739, 154),
        (161, "EX_PushExecutionFlow", 4126, 172), (162, "EX_PushExecutionFlow", 3975, 164),
        (163, "EX_Jump", 20, 3), (165, "EX_PushExecutionFlow", 4071, 170),
        (168, "EX_JumpIfNot", 3637, 149), (170, "EX_SkipOffsetConst", 15, 2),
        (172, "EX_PushExecutionFlow", 4136, 174), (173, "EX_Jump", 20, 3),
        (180, "EX_Jump", 4148, 176), (189, "EX_SkipOffsetConst", 1241, 52),
        (191, "EX_Jump", 1561, 64), (192, "EX_PushExecutionFlow", 4782, 202),
        (193, "EX_PushExecutionFlow", 4923, 204), (194, "EX_PushExecutionFlow", 5200, 213),
        (201, "EX_Jump", 4185, 178), (222, "EX_Jump", 3252, 135),
        (226, "EX_PushExecutionFlow", 5616, 229), (227, "EX_SkipOffsetConst", 376, 28),
        (229, "EX_SkipOffsetConst", 884, 40), (235, "EX_Jump", 3627, 147),
        (239, "EX_Jump", 3236, 133), (240, "EX_Jump", 1782, 78),
        (241, "EX_PushExecutionFlow", 133, 20), (254, "EX_Jump", 3960, 161),
        (259, "EX_Jump", 6282, 250), (267, "EX_Jump", 6414, 255),
        (275, "EX_Jump", 5735, 236),
    })
    # note: tuple above for edge 259/267 is (statement, kind, kind_offset, target_statement_index)
    c.check("player switch unresolved offsets", player_ug["unresolved_targets"] == [2516, 2530, 2539],
            f"actual={player_ug['unresolved_targets']}")
    c.subset("player ubergraph calls", player_ug["calls"], {
        "AbilitySystemComponent.ClearAllAbilities", "AbilitySystemComponent.K2_GiveAbilityAndActivateOnce",
        "Actor.GetActorForwardVector", "Actor.GetActorRightVector", "Actor.GetTransform",
        "Actor.K2_SetActorTransform", "BCS_AudioLibrary.PlaySE",
        "BCS_GlobalAbilitySystem.SendGameplayEventToAll", "EnhancedInputLibrary.Conv_InputActionValueToAxis2D",
        "EnhancedInputLibrary.Conv_InputActionValueToBool", "GameplayStatics.GetAllActorsOfClass",
        "GameplayStatics.GetAllActorsOfClassWithTag", "GameplayStatics.GetPlayerCameraManager",
        "GameplayStatics.GetPlayerController", "GameplayStatics.GetStreamingLevel",
        "GameplayStatics.LoadStreamLevelBySoftObjectPtr", "GameplayStatics.UnloadStreamLevelBySoftObjectPtr",
        "KismetArrayLibrary.Array_Get", "KismetArrayLibrary.Array_IsValidIndex",
        "KismetMathLibrary.BreakTransform", "KismetMathLibrary.BreakVector2D",
        "KismetMathLibrary.Conv_BoolToInt", "KismetMathLibrary.EqualEqual_IntInt",
        "KismetMathLibrary.MakeTransform", "KismetMathLibrary.Multiply_DoubleDouble",
        "KismetMathLibrary.Not_PreBool", "KismetMathLibrary.Vector_IsNearlyZero",
        "KismetSystemLibrary.Conv_SoftClassReferenceToClass", "KismetSystemLibrary.Delay",
        "KismetSystemLibrary.IsValid", "KismetSystemLibrary.LoadClassAsset_Blocking",
        "LevelStreaming.SetShouldBeVisible", "Pawn.GetController",
        "SceneComponent.K2_GetComponentRotation", "SceneComponent.SetVisibility",
        "SubsystemBlueprintLibrary.GetLocalPlayerSubSystemFromPlayerController",
        "SubsystemBlueprintLibrary.GetWorldSubsystem", "UserWidget.AddToPlayerScreen",
        "WidgetBlueprintLibrary.Create",
    })
    c.subset("player virtual calls", player_ug["virtual_calls"], {
        "AddControllerPitchInput", "AddControllerYawInput", "AddMovementInput", "End Search Mode",
        "GetVelocity", "RemoveFromParent", "RemoveMappingContext", "Reset Talk Last",
        "SetActorTickEnabled", "SetControlRotation", "SetIntParameter", "SetShouldBeLoaded",
        "SetupCommon", "SetupLight", "Start Event Phase", "Start Search Phase",
        "StartCameraFade", "Talk Last Search Turn",
    })
    c.subset("player name constants", player_ug["name_constants"], {
        "AfterInteractGlass", "Bacchus.Input.Interact", "IsRight", "Type",
        "LV_Sandbox_MainGame_Fog_MainGame", "LV_Sandbox_MainGame_Fog_Seach_Lose",
        "LV_Sandbox_MainGame_Fog_Seach_Win",
    })
    c.check("player loads SearchMode_Fam level",
            "/Game/Bacchus/Maps/Sandbox/MainGame/LV_Sandbox_SearchMode_Fam.LV_Sandbox_SearchMode_Fam"
            in player_ug["string_constants"])
    c.subset("player ubergraph float constants", player_ug["float_constants"], {-1.0, 0.0, 0.0001, 0.5, 1.0})
    c.subset("player ubergraph object constants", [o["name"] for o in player_ug["object_constants"]], {
        "BCS_GlobalAbilitySystem", "BCS_SearchModeSubsystem", "BP_SRS_Fog_C", "BP_WarpPoint_C",
        "EnhancedInputLocalPlayerSubsystem", "GA_SearchMode_Player_StartFromLose_C",
        "GA_SearchMode_Player_StartFromWin_C", "IMC_Search", "SC_MainGame_Serach_FootStep",
    })
    c.subset("player instance variables", [v["property"] for v in player_ug["instance_variables"]], {
        "Search Mode UI Class", "Serach Mode UI", "Camera", "Fog",
        "BCS_SearchModeSubsystem.bIsEventScene", "BCS_SearchModeSubsystem.MaxSearchCount",
        "BCS_SearchModeSubsystem.OnSearchExhausted", "Is Won", "BCS_SearchModeSubsystem.bIsWon",
        "BCS_SearchModeCharacter.AbilitySystem", "BCS_SearchModeSubsystem.OnSearchCountChanged",
        "BCS_SearchModeCharacter.CameraRotationSpeedRate", "Save Spawn Transform",
        "BCS_GamePhaseSubsystem.OnStartGamePhase", "BCS_GamePhaseSubsystem.OnEndGamePhase", "SpotLight",
    })

    setup_common = fn("BP_Player_Search.uasset", "SetupCommon")
    c.subset("SetupCommon calls", setup_common["calls"], {
        "GameplayStatics.GetPlayerController", "Controller.Possess",
        "SubsystemBlueprintLibrary.GetLocalPlayerSubSystemFromPlayerController",
        "AbilitySystemComponent.K2_GiveAbilityAndActivateOnce", "SceneComponent.SetVisibility",
    })
    c.eq("SetupCommon virtual calls", setup_common["virtual_calls"], ["AddMappingContext"])
    c.subset("SetupCommon objects", [o["name"] for o in setup_common["object_constants"]], {
        "EnhancedInputLocalPlayerSubsystem", "GA_SearchMode_Player_SearchInteractObject_C", "IMC_Search",
    })
    c.subset("SetupCommon int constants", setup_common["int_constants"], {0, 1, -1})
    c.subset("SetupCommon edges", edge_set(setup_common), {
        (0, "EX_PushExecutionFlow", 360, 12), (1, "EX_PushExecutionFlow", 325, 10),
    })

    setup_light = fn("BP_Player_Search.uasset", "SetupLight")
    c.subset("SetupLight names", setup_light["name_constants"], {
        "LV_Sandbox_MainGame_Light_MainGame_Backup", "LV_Sandbox_MainGame_Light_Search_Backup",
    })
    c.eq("SetupLight virtual calls", setup_light["virtual_calls"], ["SetShouldBeLoaded"])

    # ---- GA_SearchMode_Player family ----
    ga_parent = fn("GA_SearchMode_Player.uasset", "ExecuteUbergraph_GA_SearchMode_Player")
    c.eq("GA_SearchMode_Player entry", entries("GA_SearchMode_Player.uasset", "ExecuteUbergraph_GA_SearchMode_Player"),
         {"K2_ActivateAbility": (133, 7)})
    c.eq("GA_SearchMode_Player calls", ga_parent["calls"], ["GameplayAbility.GetAvatarActorFromActorInfo"])
    c.check("GA_SearchMode_Player dynamic cast local to BP_Player_Search",
            "K2Node_DynamicCast_AsBP_Player_Search" in ga_parent["local_variables"])
    c.check("GA_SearchMode_Player reads Player Search",
            any(v["property"] == "Player Search" for v in ga_parent["instance_variables"]))

    ga_interact = fn("GA_SearchMode_Player_SearchInteractObject.uasset",
                     "ExecuteUbergraph_GA_SearchMode_Player_SearchInteractObject")
    c.eq("GA SearchInteractObject statement count", ga_interact["bytecode_count"], 124)
    c.eq("GA SearchInteractObject entry map", entries(
        "GA_SearchMode_Player_SearchInteractObject.uasset",
        "ExecuteUbergraph_GA_SearchMode_Player_SearchInteractObject"), {
        "EventReceived_0C6F902B4AB8CB09E9AD1AB2825F070B": (2612, 120),
        "EventReceived_69E738684EF9D676F133AA88164D4CDE": (317, 16),
        "K2_ActivateAbility": (2497, 110),
        "K2_OnEndAbility": (2492, 109),
        "OnRejected": (2559, 117),
        "OnTargetReady_7169C5C148BE1136BD4FAF97D3C00D7F": (2517, 113),
    })
    c.subset("GA SearchInteractObject edges", edge_set(ga_interact), {
        (0, "EX_PushExecutionFlow", 2644, 122), (57, "EX_PushExecutionFlow", 1680, 71),
        (62, "EX_JumpIfNot", 1902, 80), (69, "EX_PushExecutionFlow", 1924, 84),
        (70, "EX_Jump", 15, 2), (74, "EX_JumpIfNot", 1882, 78),
        (80, "EX_PushExecutionFlow", 1912, 82), (81, "EX_Jump", 166, 9),
        (93, "EX_Jump", 714, 31), (95, "EX_Jump", 925, 40), (98, "EX_Jump", 2205, 94),
        (99, "EX_PushExecutionFlow", 407, 20), (100, "EX_PushExecutionFlow", 2305, 102),
        (101, "EX_Jump", 1712, 72), (109, "EX_Jump", 849, 36),
        (111, "EX_PushExecutionFlow", 2290, 99), (112, "EX_Jump", 594, 27),
        (114, "EX_Jump", 1315, 57), (115, "EX_PushExecutionFlow", 1001, 44),
        (116, "EX_Jump", 2246, 96), (119, "EX_Jump", 1180, 52),
        (121, "EX_Jump", 2549, 115),
    })
    c.subset("GA SearchInteractObject calls", ga_interact["calls"], {
        "AbilityTask_PerformTargeting.PerformTargetingRequest", "AbilityTask_WaitGameplayEvent.WaitGameplayEvent",
        "BCS_InteractObject.GetInteractActionText", "BCS_SearchModeSubsystem.ReduceSearchCount",
        "GA_SearchMode_Player_C.K2_ActivateAbility", "GameplayTask.EndTask", "GameplayTask.ReadyForActivation",
        "KismetArrayLibrary.Array_Get", "KismetArrayLibrary.Array_IsNotEmpty",
        "KismetMathLibrary.EqualEqual_ObjectObject", "KismetMathLibrary.NotEqual_ObjectObject",
        "KismetSystemLibrary.IsValid", "SubsystemBlueprintLibrary.GetGameInstanceSubsystem",
        "SubsystemBlueprintLibrary.GetWorldSubsystem", "TargetingSubsystem.GetTargetingResultsActors",
        "UserWidget.AddToPlayerScreen", "WidgetBlueprintLibrary.Create",
    })
    c.subset("GA SearchInteractObject virtual calls", ga_interact["virtual_calls"], {
        "End", "EndFocus", "Interacted", "RemoveFromParent", "Start", "StartFocus",
    })
    c.subset("GA SearchInteractObject names", ga_interact["name_constants"], {
        "Bacchus.Event.InteractReward.Granted", "Bacchus.Input.Interact",
    })
    c.subset("GA SearchInteractObject objects", [o["name"] for o in ga_interact["object_constants"]], {
        "BCS_SearchModeSubsystem", "DT_TargetPreset_Interact", "TargetingSubsystem",
        "WB_InteractInputButton_C",
    })
    c.subset("GA SearchInteractObject ivars", [v["property"] for v in ga_interact["instance_variables"]], {
        "Current Intractable Object", "WB Interact Input",
        "AbilityTask_WaitGameplayEvent.EventReceived", "BCS_InteractObjectReward.OnRewardRejected",
        "Async Task Targeting", "AbilityTask_PerformTargeting.OnTargetReady",
    })

    ga_win = fn("GA_SearchMode_Player_StartFromWin.uasset", "ExecuteUbergraph_GA_SearchMode_Player_StartFromWin")
    c.eq("GA StartFromWin statement count", ga_win["bytecode_count"], 29)
    c.eq("GA StartFromWin entry map", entries(
        "GA_SearchMode_Player_StartFromWin.uasset", "ExecuteUbergraph_GA_SearchMode_Player_StartFromWin"),
        {"K2_ActivateAbility": (865, 26)})
    c.subset("GA StartFromWin edges", edge_set(ga_win), {
        (0, "EX_PushExecutionFlow", 870, 27), (7, "EX_PushExecutionFlow", 609, 17),
        (23, "EX_Jump", 15, 2), (25, "EX_Jump", 226, 7), (26, "EX_Jump", 850, 24),
    })
    c.subset("GA StartFromWin calls", ga_win["calls"], {
        "GA_SearchMode_Player_C.K2_ActivateAbility", "Actor.K2_SetActorTransform",
        "KismetMathLibrary.BreakTransform", "Pawn.GetController", "GameplayStatics.GetStreamingLevel",
        "BCS_SearchModeSubsystem.ActivateInteractPointsByWin",
        "BCS_DrinkerStatusComponent.SetCurrentAlcohol",
        "BCS_PlayerProgressSubsystem.AdvanceClearedRoundIndex",
        "BCS_PlayerProgressSubsystem.AsyncSaveData", "CBS_ScriptLibrary.RunScript",
    })
    c.subset("GA StartFromWin objects", [o["name"] for o in ga_win["object_constants"]], {
        "CS_Search_StartFromWin", "BCS_SearchModeSubsystem", "BCS_MainGameSubsystem",
        "BCS_PlayerProgressSubsystem",
    })
    c.check("GA StartFromWin Fog_Seach_Win level",
            "LV_Sandbox_MainGame_Fog_Seach_Win" in ga_win["name_constants"])
    c.subset("GA StartFromWin ivars", [v["property"] for v in ga_win["instance_variables"]], {
        "Player Search", "Save Spawn Transform", "BCS_MainGameSubsystem.Bartender",
        "BCS_Drinker.DrinkerStatus",
    })

    ga_lose = fn("GA_SearchMode_Player_StartFromLose.uasset", "ExecuteUbergraph_GA_SearchMode_Player_StartFromLose")
    c.eq("GA StartFromLose statement count", ga_lose["bytecode_count"], 85)
    c.eq("GA StartFromLose entry map", entries(
        "GA_SearchMode_Player_StartFromLose.uasset", "ExecuteUbergraph_GA_SearchMode_Player_StartFromLose"), {
        "K2_ActivateAbility": (2145, 75),
        "On Intearcted Door To Bar": (2027, 72),
        "OnFinish_0C6C2012487C48766F48198991DA00A7": (1304, 45),
        "OnFinish_4E29B63D433C4E902A81AE8BDC233AFE": (1010, 32),
        "OnFinish_CD3AAC1546A40C7B0952E6B00A9AC9A6": (567, 14),
        "OnFinish_F1DB4C7846646A87071E2B898AF9EB79": (15, 2),
    })
    c.subset("GA StartFromLose edges", edge_set(ga_lose), {
        (0, "EX_PushExecutionFlow", 2308, 83), (14, "EX_PushExecutionFlow", 686, 18),
        (47, "EX_Jump", 1142, 38), (62, "EX_JumpIfNot", 1422, 48),
        (64, "EX_PushExecutionFlow", 848, 25), (74, "EX_Jump", 1860, 64),
        (76, "EX_PushExecutionFlow", 1634, 57), (77, "EX_PushExecutionFlow", 1571, 54),
        (82, "EX_Jump", 1773, 60),
    })
    c.subset("GA StartFromLose calls", ga_lose["calls"], {
        "GA_SearchMode_Player_C.K2_ActivateAbility", "GameplayStatics.GetStreamingLevel",
        "BCS_SearchModeSubsystem.IsResumedFromSave", "BCS_PlayerProgressSubsystem.DecreaseLP",
        "BCS_PlayerProgressSubsystem.AsyncSaveData",
        "BCS_SearchModeSubsystem.ActivateInteractPointsByLose", "CBS_ScriptLibrary.RunScript",
        "GameplayAbility.GetAvatarActorFromActorInfo", "GameplayStatics.GetPlayerCameraManager",
        "GameplayStatics.GetAllActorsOfClassWithTag", "Actor.GetTransform",
        "Actor.K2_SetActorTransform", "KismetMathLibrary.BreakTransform",
        "KismetMathLibrary.MakeTransform", "Pawn.GetController",
        "SceneComponent.K2_GetComponentRotation", "AbilityTask_WaitDelay.WaitDelay",
    })
    c.subset("GA StartFromLose virtual calls", ga_lose["virtual_calls"], {
        "DecreseFamAlcohol", "End Search Mode", "SetControlRotation",
        "SetShouldBeLoaded", "StartCameraFade",
    })
    c.subset("GA StartFromLose objects", [o["name"] for o in ga_lose["object_constants"]], {
        "BP_WarpPoint_C", "CS_Search_StartFromLose", "BCS_PlayerProgressSubsystem", "BCS_SearchModeSubsystem",
    })
    c.subset("GA StartFromLose names", ga_lose["name_constants"], {
        "AfterInteractGlass", "LV_Sandbox_MainGame_Fog_MainGame",
    })
    c.subset("GA StartFromLose floats", ga_lose["float_constants"], {0.0, 0.5, 1.0})
    dfr = fn("GA_SearchMode_Player_StartFromLose.uasset", "DecreseFamAlcohol")
    c.eq("DecreseFamAlcohol calls", dfr["calls"], [
        "BCS_DrinkerStatusComponent.SetCurrentAlcohol", "KismetMathLibrary.Conv_IntToDouble",
        "KismetMathLibrary.FTrunc", "KismetMathLibrary.Multiply_DoubleDouble",
        "SubsystemBlueprintLibrary.GetWorldSubsystem",
    ])
    c.eq("DecreseFamAlcohol 0.1 factor", dfr["float_constants"], [0.1])
    c.check("DecreseFamAlcohol reads AlcoholCurrent",
            any(v["property"] == "BCS_DrinkerStatusComponent.AlcoholCurrent" for v in dfr["instance_variables"]))

    # ---- other search BP packages ----
    volume_ug = fn("BP_SendEventVolume.uasset", "ExecuteUbergraph_BP_SendEventVolume")
    c.eq("SendEventVolume entry map", entries("BP_SendEventVolume.uasset", "ExecuteUbergraph_BP_SendEventVolume"),
         {"BndEvt__BP_SendEventVolume_Box_K2Node_ComponentBoundEvent_0_ComponentBeginOverlapSignature__DelegateSignature": (68, 7)})
    c.eq("SendEventVolume calls", volume_ug["calls"], ["BCS_ChobiLibrary.SendChobiEvent"])
    c.eq("SendEventVolume tag", volume_ug["name_constants"], ["Bacchus.Event.Script.Event010.00"])
    c.subset("SendEventVolume one-shot gate edges", edge_set(volume_ug), {
        (0, "EX_PushExecutionFlow", 135, 16), (7, "EX_PushExecutionFlow", 88, 10),
        (8, "EX_JumpIfNot", 119, 14), (10, "EX_JumpIfNot", 103, 12),
        (13, "EX_Jump", 15, 2), (15, "EX_Jump", 54, 4),
    })

    approach_ug = fn("BP_ApproachMessage.uasset", "ExecuteUbergraph_BP_ApproachMessage")
    c.eq("ApproachMessage ubergraph is empty return", approach_ug["bytecode_count"], 3)
    c.eq("ApproachMessage calls empty", approach_ug["calls"], [])
    c.eq("ApproachMessage entry", entries("BP_ApproachMessage.uasset", "ExecuteUbergraph_BP_ApproachMessage"),
         {"ReceiveActorBeginOverlap": (10, 1)})
    c.check("ApproachMessage has Trigger BoxComponent export",
            any(e["name"] == "Trigger_GEN_VARIABLE" and e["type"] == "BoxComponent" for e in pkg_by_asset["BP_ApproachMessage.uasset"]["exports"]))

    look_ug = fn("BP_LookPlayerCamera.uasset", "ExecuteUbergraph_BP_LookPlayerCamera")
    c.eq("LookPlayerCamera entry map", entries("BP_LookPlayerCamera.uasset", "ExecuteUbergraph_BP_LookPlayerCamera"),
         {"ReceiveBeginPlay": (1055, 23), "ReceiveTick": (10, 1)})
    c.eq("LookPlayerCamera tick statement count", look_ug["bytecode_count"], 43)
    c.subset("LookPlayerCamera calls", look_ug["calls"], {
        "GameplayStatics.GetPlayerCameraManager", "Actor.K2_GetActorLocation",
        "KismetMathLibrary.ProjectPointOnToPlane", "KismetMathLibrary.FindLookAtRotation",
        "KismetMathLibrary.ComposeRotators", "Actor.K2_SetActorRotation",
        "BCS_PlayerProgressSubsystem.GetFamTableGameLevel",
        "BCS_PlayerProgressSubsystem.GetGameLevelData", "KismetSystemLibrary.IsValid",
        "KismetSystemLibrary.IsValidSoftObjectReference", "KismetSystemLibrary.LoadAsset_Blocking",
        "MaterialInstanceDynamic.SetTextureParameterValue", "Texture.Blueprint_GetBuiltTextureSize",
        "SceneComponent.SetRelativeScale3D", "SceneComponent.K2_SetRelativeLocation",
    })
    c.subset("LookPlayerCamera names", look_ug["name_constants"], {"Texture"})
    c.check("LookPlayerCamera uses BaseM_UnLitMasked_RemovePostProcess",
            any(o["name"] == "BaseM_UnLitMasked_RemovePostProcess" for o in look_ug["object_constants"]))
    c.check("LookPlayerCamera reads SearchFamTexture",
            any(v["property"] == "BCS_GameLevelDataAsset.SearchFamTexture" for v in look_ug["instance_variables"]))
    look_ucs = fn("BP_LookPlayerCamera.uasset", "UserConstructionScript")
    c.subset("LookPlayerCamera UCS calls", look_ucs["calls"], {
        "SceneComponent.SetRelativeScale3D", "SceneComponent.K2_SetRelativeLocation",
        "KismetMathLibrary.Divide_VectorVector", "KismetMathLibrary.Multiply_DoubleDouble",
        "Texture.Blueprint_GetBuiltTextureSize", "MaterialInstanceDynamic.SetTextureParameterValue",
    })

    # Global: only the two known nested EX_SwitchValue internal targets are unresolved.
    unresolved = {
        (Path(p["file"]).name, f["name"], tuple(f["unresolved_targets"]))
        for p in doc["packages"] for f in p["functions"] if f["unresolved_targets"]
    }
    c.eq("only nested switch internal unresolved targets", unresolved, {
        ("BP_InteractObjectReward.uasset", "ExecuteUbergraph_BP_InteractObjectReward", (5237, 5251, 5260)),
        ("BP_Player_Search.uasset", "ExecuteUbergraph_BP_Player_Search", (2516, 2530, 2539)),
    })

    print(f"\nSummary: {c.passed} passed, {c.failed} failed")
    return 1 if c.failed else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
