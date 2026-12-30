#!/usr/bin/env python3
"""p15 agent-36 probe: T12 SuggestChangeRules guard + Q8 ending command wrappers.

Deterministic, dependency-free (stdlib only) verifier for two disjoint p15
reverse-engineering slices:

  1. T12 (BCS_MainGameState_SuggestChangeRules Kismet): full entry table of
     ExecuteUbergraph, predicate/branch anchors, jump edges, delay chain and
     call-site offsets. Derived from the StateProbe JSON dump of the cooked
     asset `GA_MainGameState_SuggestChangeRules.uasset` (the raw dump itself is
     NOT committed; only the derived projection lives in the evidence JSON).
  2. Q8 ending native command wrappers `BCS_ChobiCommand_ShowEnding`,
     `BCS_ChobiCommand_HideEnding`, `BCS_ChobiCommand_AchieveEnding` (plus the
     shared `BCS_ChobiCommand` vtable slot-84 dispatch): property offsets and
     ctor defaults, vtable overrides, wait-binding/callback plumbing and the
     AchieveEnding progress path, anchored to the shipping executable
     (sha256 9c657b78...).

Usage (from the repo root):
  python tools/gameplay/p15_agent36_t12_ending_probe.py --check
  python tools/gameplay/p15_agent36_t12_ending_probe.py --check --exe <path> --kismet <state_probe.json>
  python tools/gameplay/p15_agent36_t12_ending_probe.py --emit --exe <path> --kismet <state_probe.json> --out <json>

Exit code 0 = RESULT=PASS, 1 = RESULT=FAIL. Missing original sources are
reported as SKIPPED unless --require-exe/--require-kismet is passed.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import struct
import sys
from pathlib import Path

SCHEMA = "dgps4.p15_agent36.t12_ending/1"
TOOL_VERSION = "1.0.0"
DEFAULT_EXE_REL = (
    "PUKEY_GODDESS_SHOT_TRICK/Binaries/Win64/"
    "PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe"
)
EXPECTED_EXE_SHA256 = (
    "9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082"
)
EXPECTED_ASSET_FILE = (
    "Bacchus/Gameplay/MainGame/State/GA_MainGameState_SuggestChangeRules.uasset"
)
EXPECTED_PACKAGE = (
    "/Game/Bacchus/Gameplay/MainGame/State/GA_MainGameState_SuggestChangeRules"
)
DEFAULT_EVIDENCE = (
    Path(__file__).resolve().parents[2]
    / "analysis"
    / "gameplay"
    / "p15_agent36_t12_q8_evidence.json"
)

# ---------------------------------------------------------------------------
# Executable anchors (shipping exe sha256 EXPECTED_EXE_SHA256).
# Function anchors hash the first N bytes at the VA; class anchors hash the
# full reflection registration function (size from classes.json).
# ---------------------------------------------------------------------------
EXE_FUNC_ANCHORS = [
    ("ShowEnding_ctor", 0x144D86520, 32, "f74120b5f31a2f1d54d208ecc6a1d26142bae83a38b3abb22adb5104c58895b3"),
    ("ShowEnding_exec", 0x144D86610, 32, "25b5b2dd94e2747636df3ff00e4f1ebcf3cbff6b05cf70323d8e1705fc5f0d34"),
    ("ShowEnding_callback", 0x144D86940, 32, "f441a04625b2847b1614003014ee10e0fa221b0b7e55a9011b06cf98e31d349a"),
    ("HideEnding_ctor", 0x144D7EF80, 32, "79a0cc1f64bf6682d1e951e4acaf85f423e5a4bbabeaeea6d323f72ec0573491"),
    ("HideEnding_exec", 0x144D7F010, 32, "c54e75f58c85a928f3591796132d663d0a93b3c1bd71216e6da22132fc7d48d7"),
    ("HideEnding_callback", 0x144D7F1F0, 32, "a6968be5c64c5b36b4a7764adb3e76788c86b9620fe6fd1eee77ba559293a8c2"),
    ("AchieveEnding_ctor", 0x144D72160, 32, "d1e4b54b72971a2be3ea5c199a3a18b9fe348830661f5eedef89172e9b7f377c"),
    ("AchieveEnding_exec", 0x144D72190, 32, "470dfcd08d3572ec4ed0426d1c7d3b5bc997754e64c7a223401388473e45a436"),
    ("CBS_Command_wait_complete", 0x144D56700, 32, "891b37bbaf140e863ae4abad8686db879f1030cd611793b7e7ac257badb88148"),
    ("ShowEnding_widget_show", 0x144D99E70, 32, "08f366366d5a872b6399e99eb35d5196c55dc6fb8c665337e0ebec1afffca7c3"),
    ("HideEnding_widget_hide", 0x144D99770, 32, "fc215eaf4b569276bb766d9efc5de5c91dfa60b27b1492bcf529ab118de252ff"),
    ("Wait_bind_helper", 0x144485B40, 32, "c38a1c7670e23be99695263cced24c8884e1fcd0fc526f922ee26e83d55d7ab9"),
    ("Delegate_unbind", 0x141176CC0, 32, "bd6792097299608f18bdaa97b937b2c27a7f7bb5982ce01967b7fe323719d51d"),
    ("ChobiSettings_singleton", 0x144CEE190, 32, "e69b89c87f86c1514c895b2537f964eac351b42f8a2e7d45aa55287766e62259"),
    ("Widget_find_by_name", 0x144D61F60, 32, "d6e3464081f304b03488569032a64384596e5fad9dce67984c94c28331e88775"),
    ("Widget_get_or_create", 0x144D61D40, 32, "b9fbe5ac845ea416bcd68f8d3fa9542ff0f05bf34560649fc7d297b9078c0db4"),
    ("Widget_create_helper", 0x144D61C90, 32, "4c1fd0a6fa7f7f0e632a36110110b486375e061b42989da37e5f28a56a8bb1cd"),
    ("EndingWidget_static_class", 0x144CE8290, 32, "8e8f9862f0cca8e87ffad579dd201d04920012ab95df730d3e95e183eefe072a"),
    ("UserWidget_static_class", 0x143DBE0A0, 32, "b5cab3e37ef51525e4aecfc60fc446febd285946afe1cc5b5fd4e481b5f181ce"),
    ("Texture2D_static_class", 0x142F1E400, 32, "390a0e2faeb866d0df2551e7dbc26b77b9190570ea0580bfa93bcdceff2c0d05"),
    ("Image_instanced_resolve", 0x144484390, 32, "2bab277cba66049e3d6fc1caedea03cb2f2a6342f3491eb7d8af97bd358e291a"),
    ("Image_instanced_resolve_impl", 0x144484570, 32, "96ac49870de765a5e5220e3779b27e135a612cac567fcf584a4955c71f52ff89"),
    ("AchievementSubsystem_static_class", 0x144CBF6B0, 225, "8a3a2a84176b0b55152089615b5c87b40cf7b02f4ec869896299e40b73f0b308"),
    ("PlayerProgress_AchieveEnding", 0x144E051A0, 32, "5cb85668e5441aaccde90fbc1694a671e02d35dd8fde6a20294164072107e33f"),
    ("Subsystem_lookup", 0x142F072E0, 32, "68a332ca0c1a96c7ca7451f31650f1bf8b480cde66e1c9ef114f7f22d203c09d"),
    ("AssetSource_resolve", 0x14447CBB0, 32, "3cb0c3314a532d21577b8d6c17bc89d9346bb59d05cb8dd6004c8bfbe22434a3"),
    ("Key_build_helper", 0x144B64F60, 32, "31a20ff47a98b10c8fc0ed889fe8964409cbe27aad3a8abeae95f10fe781ff3c"),
    ("EndingWidget_register_check", 0x143DC4F40, 32, "2687a434ed4000192381cdf7be00f73131633a271b5bf800abbf317c91288275"),
    ("Base_exec_slot84", 0x144486700, 32, "4d3f4816cc6b78e085eec7f838a20bac98aa8937acdca772f7ff64a8723b2098"),
    ("Wait_start", 0x144D563D0, 32, "5310cdcc55c49435b0a02a2758c6027fd5673c7119b6be1d42c9e3dff0e827d9"),
    ("BCS_ChobiCommand_ctor", 0x144D56330, 32, "120c8bb75b0d4ac788d5f792bef378ac36c1b5773cca14e229e667c8e5a98b2b"),
    ("ShowEnding_class_reg", 0x144CD3A70, 221, "1213f50ba50bb8d1ad3752eb662f9ae059decd1dd6771e421868655355dc1dd8"),
    ("HideEnding_class_reg", 0x144CC3AC0, 221, "03ef065d311ae3f22e01d4fa6033b436f83d1a7c47bdcf0aef65eae92270233e"),
    ("AchieveEnding_class_reg", 0x144CBF500, 221, "0c5c78340f0573724f60b75d0c6c9a274deeb819ae6ed05c7dd5b9b01cbdb054"),
    ("StartSearchMode_class_reg", 0x144CDE530, 221, "310763b0c103b4b1c3679ff01573c54d8930b848a96d3d8353fe7a07f9b0e1bd"),
    ("BCS_ChobiCommand_class_reg", 0x144CBEDA0, 225, "fa89945d27d046e9d31288651045b2ab29f2af6a9b9cd54eacd07a75067969e1"),
    ("PlayerProgressSubsystem_class_reg", 0x144CFBA40, 225, "8b5b0bca68df94a109675a00689bf7ae1362cfcc210cce537bf13072686f5f4a"),
]

# Raw instruction-byte anchors: property offsets, defaults, wait plumbing.
EXE_PATTERNS = [
    ("ShowEnding.ctor.FadeSeconds_default_0.5", 0x144D8656A, "c783d80000000000003f"),
    ("ShowEnding.ctor.Layout_default_0", 0x144D86585, "c683dc00000000"),
    ("ShowEnding.ctor.Zoom_default_1.0", 0x144D8658C, "c783e00000000000803f"),
    ("ShowEnding.ctor.FocusX_default_0.5", 0x144D86596, "c783e40000000000003f"),
    ("ShowEnding.ctor.FocusY_default_0.5", 0x144D865A0, "c783e80000000000003f"),
    ("ShowEnding.ctor.Wait_default_true", 0x144D865AA, "c683ec00000001"),
    ("HideEnding.ctor.Wait_default_true", 0x144D7EF95, "c683a000000001"),
    ("HideEnding.ctor.FadeKeep_zero", 0x144D7EFA1, "48898398000000"),
    ("AchieveEnding.ctor.EndingID_default_0", 0x144D72175, "c7839800000000000000"),
    ("ShowEnding.exec.Focus_pair_cvtps2pd", 0x144D86869, "0f5a83e400000048"),
    ("ShowEnding.exec.Wait_test", 0x144D868C9, "4438b3ec00"),
    ("ShowEnding.exec.widget_instant_test", 0x144D868D2, "4438b7b403"),
    ("ShowEnding.exec.store_ActiveWidget", 0x144D868EF, "4889bbf000000048"),
    ("HideEnding.exec.KeepBackSeconds_xmm2", 0x144D7F15F, "f30f10939c000000"),
    ("HideEnding.exec.FadeSeconds_xmm1", 0x144D7F16A, "f30f108b98000000"),
    ("HideEnding.exec.Wait_test", 0x144D7F177, "80bba00000"),
    ("HideEnding.exec.widget_instant_test", 0x144D7F180, "80bfb40300"),
    ("AchieveEnding.exec.ActiveEndingID_load", 0x144D722B1, "8bbe98000000"),
    ("AchieveEnding.exec.EndingID_gt_zero_guard", 0x144D722B7, "85ff0f8e"),
    ("AchieveEnding.exec.entry_flag_byte", 0x144D72334, "3859187505"),
    ("AchieveEnding.exec.entry_id_cmp", 0x144D72339, "3979207410"),
    ("AchieveEnding.exec.getworld_vtable", 0x144D721AE, "ff90700100"),
]

# Direct rel32 call sites: (name, call_va, expected_target_va).
EXE_CALLS = [
    ("ShowEnding.exec.call_widget_show", 0x144D868C4, 0x144D99E70),
    ("ShowEnding.exec.call_wait_bind", 0x144D86913, 0x144485B40),
    ("HideEnding.exec.call_widget_hide", 0x144D7F172, 0x144D99770),
    ("HideEnding.exec.call_wait_bind", 0x144D7F1C2, 0x144485B40),
    ("AchieveEnding.exec.call_AchieveEnding", 0x144D72391, 0x144E051A0),
]

# Vtable slots: (name, vtable_va, {slot_index: expected_target_va}).
EXE_VTABLES = [
    ("CBS_Command", 0x147562518, {84: 0x144486700, 85: 0x1444862C0}),
    ("BCS_ChobiCommand", 0x14785DFA8, {84: 0x144486700, 85: 0x144D563A0}),
    ("ShowEnding", 0x147881858, {0: 0x144CDB820, 84: 0x144D86610, 85: 0x144D865C0}),
    ("HideEnding", 0x147865FC0, {0: 0x144CCBEC0, 84: 0x144D7F010, 85: 0x144D7EFC0}),
    ("AchieveEnding", 0x14785E2C8, {0: 0x144CCBB20, 84: 0x144D72190, 85: 0x144D563A0}),
]

# ---------------------------------------------------------------------------
# T12 Kismet projection.
# ---------------------------------------------------------------------------
KISMET_TOKENS = [
    "IsFamRuleGaugeFull",
    "ForceSuggest",
    "BooleanOR",
    "JumpIfNot",
    "BeginFamTrickSuggestGlow",
    "EndFamTrickSuggestGlow",
    "Suggest Rule",
    "SelectRandomFamSkillItem",
    "Fam Skill Data",
    "MarkFamRuleSuggestSeen",
    "GetSuggestedFamSkillPartnerID",
    "CS_Battle_FamRule_Suggest",
    "CS_Battle_FamRule_CutIn",
    "PlayFamAnimaiton",
    "Bacchus.Anim.Fam.MainGame.Idle",
    "Bacchus.Anim.Fam.MainGame.Suggest",
    "Bacchus.Anim.Fam.MainGame.Suggest.Yes",
    "WB_MainGame_SuggestFamRule",
    "WB_Choise",
    "WB_MainGame_C",
    "ShowSuggestPartnerDialog",
    "GetFamTrickSuggestUIDelay",
    "WaitDelay",
    "Pop Coin UI",
    "IsNoLoop",
    "SYS_05BTN_ING_050",
    "SYS_05BTN_ING_051",
    "OnPressedLeft",
    "OnPressedRightFast",
    "OnPressedRight",
    "PayFamRuleChangeCost",
    "GetFamRuleChangeCost",
    "GetCoin",
    "Disable Press Left",
    "RemoveFromParent",
    "NotifyFamTrickSuggestChanged",
    "ApplyFamSkill",
    "PlayFamTrickActivateGlow",
    "ResetFamRuleGauge",
    "TransitionToNextState",
    "DelayFrames",
    "KismetSystemLibrary:Delay",
    "Multiply_DoubleDouble",
    "AddCurrentTurn",
    "SendGameplayEventToAll",
    "Bacchus.Event.CoolOff.Finish",
]

# (offset, required substrings in the expression at that offset)
T12_ANCHORS = [
    (5673, ["GetWorldSubsystem", "BCS_MainGameSubsystem"]),
    (5703, ["IsFamRuleGaugeFull", "BCS_MainGameSubsystem:IsFamRuleGaugeFull"]),
    (5745, ["BooleanOR", "ForceSuggest", "CallFunc_IsFamRuleGaugeFull_ReturnValue"]),
    (5783, ["EX_JumpIfNot", "CallFunc_BooleanOR_ReturnValue", "CodeOffset=2641"]),
    (5797, ["BeginFamTrickSuggestGlow"]),
    (5808, ["Suggest Rule"]),
    (5823, ["CodeOffset=5308"]),
    (5828, ["RemoveFromParent", "WB_Choise"]),
    (5308, ["PushingAddress=5318"]),
    (5318, ["CodeOffset=2321"]),
    (3002, ["SelectRandomFamSkillItem"]),
    (3093, ["MarkFamRuleSuggestSeen"]),
    (3172, ["GetSuggestedFamSkillPartnerID"]),
    (3394, ["EX_PopExecutionFlow"]),
    (3395, ["GetWorldSubsystem", "BCS_MainGameSubsystem"]),
    (3354, ["CS_Battle_FamRule_Suggest", "CBS_ScriptLibrary:RunScript"]),
    (2321, ["PlayFamAnimaiton", "Bacchus.Anim.Fam.MainGame.Suggest"]),
    (2605, ["ReadyForActivation"]),
    (2641, ["PlayFamAnimaiton", "Bacchus.Anim.Fam.MainGame.Idle"]),
    (2961, ["TransitionToNextState"]),
    (2972, ["GetWorldSubsystem", "BCS_MainGameSubsystem"]),
    (3910, ["IsValid", "WB_Choise"]),
    (4007, ["SYS_05BTN_ING_050"]),
    (4119, ["SYS_05BTN_ING_051"]),
    (4231, ["IsNoLoop"]),
    (4498, ["FunctionName=Change"]),
    (4521, ["OnPressedLeft"]),
    (4562, ["FunctionName=Accept"]),
    (4585, ["OnPressedRightFast"]),
    (4626, ["FunctionName=On"]),
    (4649, ["OnPressedRight"]),
    (4691, ["GetAllWidgetsOfClass_FoundWidgets"]),
    (4702, ["WB_MainGame_C", "GetAllWidgetsOfClass"]),
    (4809, ["Pop Coin UI"]),
    (4846, ["On Pressed Right Fast"]),
    (4869, ["OnPressedRightFast"]),
    (5323, ["GetAllWidgetsOfClass_FoundWidgets_1"]),
    (5478, ["WB_MainGame_SuggestFamRule", "WidgetBlueprintLibrary:Create"]),
    (5638, ["ShowSuggestPartnerDialog"]),
    (1257, ["GetWorldSubsystem", "BCS_MainGameSubsystem"]),
    (940, ["PlayFamAnimaiton", "Bacchus.Anim.Fam.MainGame.Suggest.Yes"]),
    (1287, ["ApplyFamSkill"]),
    (1328, ["PlayFamTrickActivateGlow"]),
    (1637, ["PushingAddress=477"]),
    (477, ["WaitDelay"]),
    (935, ["PushingAddress=1257"]),
    (1340, ["WaitDelay"]),
    (3425, ["PayFamRuleChangeCost"]),
    (3505, ["GetFamRuleChangeCost"]),
    (3555, ["GetFamRuleChangeCost"]),
    (3710, ["GetCoin"]),
    (3760, ["GetCoin", "GetFamRuleChangeCost"]),
    (3812, ["Disable Press Left"]),
    (3848, ["RemoveFromParent", "WB_Skill"]),
    (3884, ["NotifyFamTrickSuggestChanged"]),
    (1502, ["Multiply_DoubleDouble", "0.041667"]),
    (1577, ["KismetSystemLibrary:Delay", "EX_SkipOffsetConst(Value=15)"]),
    (15, ["Multiply_DoubleDouble", "0.041667"]),
    (149, ["DelayFrames", "EX_SkipOffsetConst(Value=204)"]),
    (204, ["GetWorldSubsystem", "BCS_MainGameSubsystem"]),
    (234, ["ResetFamRuleGauge"]),
    (266, ["TransitionToNextState"]),
    (4911, ["GetWorldSubsystem", "BCS_MainGameSubsystem"]),
    (4941, ["AddCurrentTurn"]),
    (5008, ["SendGameplayEventToAll", "Bacchus.Event.CoolOff.Finish"]),
    (5201, ["EndFamTrickSuggestGlow"]),
    (5864, ["RemoveFromParent", "WB_Skill"]),
    (5922, ["EX_Return"]),
]

DELAY_CHAIN_OFFSETS = [1502, 1577, 15, 149, 204, 234, 266, 276]

# sha256 of canonical JSON (sort_keys, compact separators) of the whole
# derived T12 projection (25 functions, 25 entry states, 22 jump edges and
# 68 anchors). Freezing the digest makes an offline --check tamper-evident
# even when the raw StateProbe dump is unavailable.
T12_DERIVED_SHA256 = (
    "8b956f9a5d699ed1905d4fac752b92a9bd013e19bad3ae04a21488660b915829"
)

T12_EXPECTED = {
    "entry_jump_targets": {
        "Accept": 1340,
        "Change": 3395,
        "K2_ActivateAbility": 5673,
        "K2_OnEndAbility": 4911,
        "OnFinish_8EAEC39545520C19D3A511AEE3DAC817": 1502,
        "OnFinish_A5D0DFBF4C0CFA17204718A784EDCFBD": 3910,
        "OnFinish_E1EB912B412C8B3AA70240A997F9BBA1": 5478,
        "Suggest Rule": 5308,
    },
    "entry_states": {
        "OnFinish_347A07654BCF6520A1C1FB9B7D3359F7": {
            "entry_offset": 935,
            "kind": "EX_PushExecutionFlow",
        },
        "OnPlayed_FFB99B584B7F69788AD42A800176344D": {
            "entry_offset": 2116,
            "kind": "EX_PushExecutionFlow",
        },
        "OnPressedRightFast_Event": {
            "entry_offset": 5911,
            "kind": "EX_PopExecutionFlow",
        },
        "On Accept Slow": {
            "entry_offset": 5828,
            "kind": "EX_Context",
        },
    },
    "jump_edges": [
        [5783, 2641],
        [5823, 5308],
        [5308, 5318],
        [5318, 2321],
        [5303, 1502],
        [5906, 5673],
        [5901, 4911],
        [5912, 3910],
        [5917, 5478],
        [4493, 4691],
        [4488, 4846],
        [935, 1257],
        [1637, 477],
        [2116, 277],
    ],
    "delay_chain_offsets": DELAY_CHAIN_OFFSETS,
    "required_name_hits": [
        "IsFamRuleGaugeFull",
        "ForceSuggest",
        "BooleanOR",
        "BeginFamTrickSuggestGlow",
        "EndFamTrickSuggestGlow",
        "CS_Battle_FamRule_Suggest",
        "CS_Battle_FamRule_CutIn",
        "ResetFamRuleGauge",
        "TransitionToNextState",
        "WB_Choise",
        "WB_MainGame_SuggestFamRule",
    ],
}


def sha256_hex(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def canonical_t12_sha256(derived: dict) -> str:
    canon = json.dumps(derived, sort_keys=True, separators=(",", ":"))
    return sha256_hex(canon.encode("utf-8"))


def derive_t12(kismet_doc: dict) -> dict:
    """Derive the deterministic T12 projection from a StateProbe JSON dump."""
    assets = kismet_doc.get("assets") or []
    matches = [
        a
        for a in assets
        if a.get("file") == EXPECTED_ASSET_FILE
        or str(a.get("package", "")).endswith(
            "GA_MainGameState_SuggestChangeRules"
        )
    ]
    if len(matches) != 1:
        raise ValueError(
            f"expected exactly one SuggestChangeRules asset, got {len(matches)}"
        )
    asset = matches[0]
    exports = asset.get("exports") or []
    ubergraph = None
    functions = []
    for exp in exports:
        if exp.get("export_type") != "Function":
            continue
        if exp["name"].startswith("ExecuteUbergraph_"):
            ubergraph = exp
            continue
        entry = None
        for expr in exp.get("kismet", []):
            m = re.search(r"Parameters=\[EX_IntConst\(Value=(\d+)\)\]", expr)
            if m:
                entry = int(m.group(1))
                break
        functions.append(
            {
                "export_index": exp["export_index"],
                "name": exp["name"],
                "entry_offset": entry,
            }
        )
    if ubergraph is None:
        raise ValueError("ExecuteUbergraph function export not found")
    functions.sort(key=lambda f: f["export_index"])

    exprs = {}
    for expr in ubergraph.get("kismet", []):
        m = re.match(r"(\w+)<[^>]*>@(\d+)", expr)
        if not m:
            raise ValueError(f"unparseable kismet expression: {expr[:80]!r}")
        offset = int(m.group(2))
        if offset in exprs:
            raise ValueError(f"duplicate kismet offset {offset}")
        exprs[offset] = {"kind": m.group(1), "text": expr}

    entry_states = []
    for fn in functions:
        ent = fn["entry_offset"]
        if ent is None:
            continue
        item = {
            "name": fn["name"],
            "entry_offset": ent,
            "kind": exprs[ent]["kind"] if ent in exprs else None,
        }
        if ent in exprs:
            m = re.search(r"CodeOffset=(\d+)", exprs[ent]["text"])
            if m:
                item["jump_target"] = int(m.group(1))
        entry_states.append(item)

    jump_edges = []
    for off in sorted(exprs):
        item = exprs[off]
        if item["kind"] in ("EX_Jump", "EX_JumpIfNot"):
            m = re.search(r"CodeOffset=(\d+)", item["text"])
            if m:
                jump_edges.append(
                    {"at": off, "kind": item["kind"], "target": int(m.group(1))}
                )
        elif item["kind"] == "EX_PushExecutionFlow":
            m = re.search(r"PushingAddress=(\d+)", item["text"])
            if m:
                jump_edges.append(
                    {"at": off, "kind": item["kind"], "target": int(m.group(1))}
                )

    anchors = []
    for off, tokens in T12_ANCHORS:
        item = exprs.get(off)
        if item is None:
            raise ValueError(f"missing T12 anchor offset {off}")
        anchors.append(
            {
                "offset": off,
                "kind": item["kind"],
                "sha256": sha256_hex(item["text"].encode("utf-8")),
                "must_contain": list(tokens),
                "all_present": all(tok in item["text"] for tok in tokens),
            }
        )

    name_offsets = {}
    for tok in KISMET_TOKENS:
        name_offsets[tok] = [
            off for off in sorted(exprs) if tok in exprs[off]["text"]
        ]

    delay_chain = []
    for off in DELAY_CHAIN_OFFSETS:
        item = exprs.get(off)
        if item is None:
            raise ValueError(f"missing delay-chain offset {off}")
        rec = {"offset": off, "kind": item["kind"]}
        stack = re.findall(
            r"StackNode=(?:Class|Function)'([^']+)'", item["text"]
        )
        if stack:
            rec["stack_nodes"] = sorted(set(stack))
        skip = re.search(r"EX_SkipOffsetConst\(Value=(\d+)\)", item["text"])
        if skip:
            rec["skip_offset"] = int(skip.group(1))
        delay_chain.append(rec)

    return {
        "asset_file": asset.get("file"),
        "package": asset.get("package"),
        "export_count": len(exports),
        "function_count": asset.get("function_count"),
        "ubergraph_expression_count": len(exprs),
        "functions": functions,
        "entry_states": entry_states,
        "jump_edges": jump_edges,
        "anchors": anchors,
        "name_offsets": name_offsets,
        "delay_chain": delay_chain,
    }


def validate_t12_derived(derived: dict) -> list[str]:
    """Check the derived projection against the frozen T12 expectations."""
    errs = []
    if not isinstance(derived, dict):
        return ["t12.derived is not an object"]
    if derived.get("asset_file") != EXPECTED_ASSET_FILE:
        errs.append("t12.asset_file mismatch")
    if derived.get("package") != EXPECTED_PACKAGE:
        errs.append("t12.package mismatch")
    if derived.get("export_count") != 28:
        errs.append(f"t12.export_count={derived.get('export_count')} != 28")
    if derived.get("function_count") != 26:
        errs.append(f"t12.function_count={derived.get('function_count')} != 26")
    if derived.get("ubergraph_expression_count") != 224:
        errs.append(
            "t12.ubergraph_expression_count="
            f"{derived.get('ubergraph_expression_count')} != 224"
        )
    digest = canonical_t12_sha256(derived)
    if digest != T12_DERIVED_SHA256:
        errs.append(
            f"t12 derived canonical sha256 {digest} != {T12_DERIVED_SHA256}"
        )
    if len(derived.get("functions", [])) != 25:
        errs.append(
            f"t12 functions count {len(derived.get('functions', []))} != 25"
        )
    if len(derived.get("entry_states", [])) != 25:
        errs.append(
            "t12 entry_states count "
            f"{len(derived.get('entry_states', []))} != 25"
        )
    if len(derived.get("jump_edges", [])) != 22:
        errs.append(
            f"t12 jump_edges count {len(derived.get('jump_edges', []))} != 22"
        )
    states = {
        e["name"]: e
        for e in derived.get("entry_states", [])
        if isinstance(e, dict) and "name" in e
    }
    for name, target in T12_EXPECTED["entry_jump_targets"].items():
        st = states.get(name)
        if not st or st.get("jump_target") != target:
            errs.append(
                f"t12 entry {name!r} jump_target="
                f"{st.get('jump_target') if st else None} != {target}"
            )
    for name, expect in T12_EXPECTED["entry_states"].items():
        st = states.get(name)
        if (
            not st
            or st.get("entry_offset") != expect["entry_offset"]
            or st.get("kind") != expect["kind"]
        ):
            errs.append(f"t12 entry {name!r} state mismatch: {st!r}")
    anchors = {
        a["offset"]: a for a in derived.get("anchors", []) if isinstance(a, dict)
    }
    for off, _tokens in T12_ANCHORS:
        a = anchors.get(off)
        if not a or not a.get("all_present"):
            errs.append(f"t12 anchor offset {off} missing or token missing")
    if len(anchors) != len(T12_ANCHORS):
        errs.append("t12 anchor count mismatch")
    name_offsets = derived.get("name_offsets", {})
    for tok in T12_EXPECTED["required_name_hits"]:
        if not name_offsets.get(tok):
            errs.append(f"t12 required token {tok!r} has no offset hits")
    for tok, hits in name_offsets.items():
        if not isinstance(hits, list) or any(
            not isinstance(o, int) for o in hits
        ):
            errs.append(f"t12 name_offsets[{tok!r}] malformed")
        elif hits != sorted(hits) or len(set(hits)) != len(hits):
            errs.append(f"t12 name_offsets[{tok!r}] not strictly sorted")
    chain = derived.get("delay_chain", [])
    if [c.get("offset") for c in chain] != DELAY_CHAIN_OFFSETS:
        errs.append("t12 delay_chain offsets mismatch")
    # Cross-check jump edges contain the predicate skip, delay chain and binds.
    edges = {(e.get("at"), e.get("target")) for e in derived.get("jump_edges", [])}
    for pair in T12_EXPECTED["jump_edges"]:
        if tuple(pair) not in edges:
            errs.append(f"t12 jump_edges missing {tuple(pair)}")
    return errs


# ---------------------------------------------------------------------------
# Q8 semantics (derived from exe disassembly + cooked usmap reflection).
# ---------------------------------------------------------------------------
Q8_SEMANTICS = {
    "dispatch": {
        "owner_class": "BCS_ChobiCommand",
        "owner_vtable_va": 0x14785DFA8,
        "base_class": "CBS_Command",
        "base_vtable_va": 0x147562518,
        "slot": 84,
        "slot_byte_offset": 0x2A0,
        "base_chobi_slot84_va": 0x144486700,
        "base_chobi_slot84_effect": "returns true (al=1) after calling 0x1444807a0",
        "note": (
            "Exec dispatch is vtable slot 84 with rcx=command object. Ending "
            "overrides read typed UPROPERTY fields at fixed offsets; all three "
            "wrappers return bool al (Show/Hide true only when Wait callback "
            "bound, Achieve always false)."
        ),
    },
    "widget_internal": {
        "widget_class": "BCS_EndingWidget",
        "widget_static_class_va": 0x144CE8290,
        "widget_static_class_reg_va": 0x144CE8290,
        "related_blueprint": "/Game/Bacchus/Art/UI/Ending/WB_Ending",
        "properties": [
            {
                "name": "InstantFlag_0x3b4",
                "offset": 0x3B4,
                "type": "bool_byte",
                "meaning": "1 when FadeSeconds <= 0 (no fade running; set by 0x144d99e70 show and 0x144d99770 hide)",
            },
            {
                "name": "OnFinishedDelegate_0x380",
                "offset": 0x380,
                "type": "delegate_container",
                "meaning": "delegate container bound/unbound via 0x144485b40 / 0x141176cc0",
            },
            {
                "name": "ShowFadeSeconds_0x3a8",
                "offset": 0x3A8,
                "type": "float",
            },
            {
                "name": "HideKeepBackSeconds_0x3b0",
                "offset": 0x3B0,
                "type": "float",
            },
        ],
        "hide_core_va": 0x144D99770,
        "show_core_va": 0x144D99E70,
    },
    "wait_plumbing": {
        "bind_helper_va": 0x144485B40,
        "unbind_va": 0x141176CC0,
        "start_wait_va": 0x144D563D0,
        "wait_complete_va": 0x144D56700,
        "note": (
            "Bind helper 0x144485b40(container=widget+0x380, out_handle, object=this, "
            "callback) creates a small UObject delegate (size 0x28, vtable 0x14756c100) "
            "storing object at +0x18 and callback at +0x20; the handle lands in the "
            "wrapper's private non-reflected qword (ShowEnding +0xf8 / HideEnding +0xb0). "
            "Unbind 0x141176cc0(container, handle). Wait start 0x144d563d0(this, 0.0) "
            "resets [this+0x90]=0. Callbacks clear ActiveWidget/handle and tail-jmp "
            "0x144d56700 (command wait-complete notifier)."
        ),
    },
    "classes": {
        "BCS_ChobiCommand_ShowEnding": {
            "record_name": "UBCS_ChobiCommand_ShowEnding",
            "parent": "BCS_ChobiCommand",
            "registration_va": 0x144CD3A70,
            "registration_size": 221,
            "class_slot_va": 0x148AFB028,
            "record_file_offset": 0x7866850,
            "vtable_va": 0x147881858,
            "vtable_slot0_va": 0x144CDB820,
            "ctor_va": 0x144D86520,
            "exec_va": 0x144D86610,
            "callback_va": 0x144D86940,
            "lookup_name": "ShowEnding",
            "property_layout": [
                {"name": "Image", "offset": 0x98, "size": 16, "type": "StructProperty<InstancedStruct>", "default": "empty (ctor 0x14115eda0)", "reflected": True, "resolution": "0x144484390(&Image,this,UTexture2D::StaticClass 0x142f1e400) -> UObject* (impl 0x144484570); IsA Texture2D required"},
                {"name": "Heading", "offset": 0xA8, "size": 16, "type": "TextProperty", "default": "empty FText (ctor 0x1411e5940)", "reflected": True},
                {"name": "Voice", "offset": 0xB8, "size": 16, "type": "TextProperty", "default": "empty FText", "reflected": True},
                {"name": "Name", "offset": 0xC8, "size": 16, "type": "TextProperty", "default": "empty FText", "reflected": True},
                {"name": "FadeSeconds", "offset": 0xD8, "size": 4, "type": "FloatProperty", "default": 0.5, "reflected": True},
                {"name": "Layout", "offset": 0xDC, "size": 1, "type": "EnumProperty<EBCS_EndingLayout>", "default": 0, "reflected": True},
                {"name": "Zoom", "offset": 0xE0, "size": 4, "type": "FloatProperty", "default": 1.0, "reflected": True},
                {"name": "FocusX", "offset": 0xE4, "size": 4, "type": "FloatProperty", "default": 0.5, "reflected": True},
                {"name": "FocusY", "offset": 0xE8, "size": 4, "type": "FloatProperty", "default": 0.5, "reflected": True},
                {"name": "Wait", "offset": 0xEC, "size": 1, "type": "BoolProperty", "default": True, "reflected": True},
                {"name": "ActiveWidget", "offset": 0xF0, "size": 8, "type": "ObjectProperty", "default": None, "reflected": True},
                {"name": "WaitDelegateHandle", "offset": 0xF8, "size": 8, "type": "delegate_handle_private", "default": 0, "reflected": False},
            ],
            "exec_flow": [
                "1. Clear prior wait binding: if ActiveWidget[+0xf0] && handle[+0xf8] -> 0x141176cc0(widget+0x380, handle); zero both.",
                "2. Guard Image: texture = 0x144484390(&this+0x98, this, UTexture2D::StaticClass 0x142f1e400); null -> return false; class-slot IsA check against Texture2D -> fail return false.",
                "3. Widget lookup: settings singleton 0x144cee190 -> lazy [singleton+0x118] via 0x1413ee610; if present build key 0x144b64f60([mgr+0x118]+0x388) and 0x144d61f60(out,key,'ShowEnding'), else zero-key 0x141178c10 + 0x144d61f60; result must be nonnull and IsA UserWidget (StaticClass 0x143dbe0a0).",
                "4. World resolve: weakref to found widget; GetWorld via this->vtable[0x170]; 0x144d61d40(world,&weak,'ShowEnding'); if null 0x144d61c90(world,&weak,'ShowEnding') then 0x143dc4f40(widget,0); result must be nonnull and IsA BCS_EndingWidget (StaticClass 0x144ce8290).",
                "5. Call widget show 0x144d99e70(widget, texture, &Heading[+0xa8], &Voice[+0xb8], &Name[+0xc8], FadeSeconds[+0xd8], (u8)Layout[+0xdc], Zoom[+0xe0], &(double pair from cvtps2pd of {FocusX[+0xe4],FocusY[+0xe8]})); callee stores FadeSeconds/mode/instant flag and starts fade/timers.",
                "6. Wait: if Wait[+0xec]==0 -> return false; if widget instant flag [+0x3b4]!=0 -> return false; else ActiveWidget[+0xf0]=widget; 0x144d563d0(this,0.0); 0x144485b40(widget+0x380,&handle,this,0x144d86940); handle->[+0xf8]; return true.",
                "7. Callback 0x144d86940: unbind/zero ActiveWidget+handle, tail-jmp 0x144d56700 (wait-complete notifier).",
            ],
        },
        "BCS_ChobiCommand_HideEnding": {
            "record_name": "UBCS_ChobiCommand_HideEnding",
            "parent": "BCS_ChobiCommand",
            "registration_va": 0x144CC3AC0,
            "registration_size": 221,
            "class_slot_va": 0x148AFA530,
            "record_file_offset": 0x7849400,
            "vtable_va": 0x147865FC0,
            "vtable_slot0_va": 0x144CCBEC0,
            "ctor_va": 0x144D7EF80,
            "exec_va": 0x144D7F010,
            "callback_va": 0x144D7F1F0,
            "lookup_name": "HideEnding",
            "property_layout": [
                {"name": "FadeSeconds", "offset": 0x98, "size": 4, "type": "FloatProperty", "default": 0.0, "reflected": True},
                {"name": "KeepBackSeconds", "offset": 0x9C, "size": 4, "type": "FloatProperty", "default": 0.0, "reflected": True},
                {"name": "Wait", "offset": 0xA0, "size": 1, "type": "BoolProperty", "default": True, "reflected": True},
                {"name": "ActiveWidget", "offset": 0xA8, "size": 8, "type": "ObjectProperty", "default": None, "reflected": True},
                {"name": "WaitDelegateHandle", "offset": 0xB0, "size": 8, "type": "delegate_handle_private", "default": 0, "reflected": False},
            ],
            "exec_flow": [
                "1. Clear prior wait binding: if ActiveWidget[+0xa8] && handle[+0xb0] -> 0x141176cc0(widget+0x380, handle); zero both.",
                "2. Widget lookup: settings singleton 0x144cee190 -> lazy [+0x118]; require [mgr+0x118] nonnull and [mgr+0x390]!=0; 0x144d61f60(out, mgr+0x388, 'HideEnding'); result nonnull and IsA UserWidget (0x143dbe0a0).",
                "3. World resolve: weakref; GetWorld via vtable[0x170]; 0x144d61d40(world,&weak,'HideEnding'); null -> return false (no create fallback); result must be nonnull and IsA BCS_EndingWidget (0x144ce8290).",
                "4. Call widget hide 0x144d99770(widget, FadeSeconds[+0x98], KeepBackSeconds[+0x9c]); callee sets [+0x3a8]=max(fade,0), [+0x3b0]=max(keepback,0), [+0x3b4]=(fade<=0 instant flag), [+0x3b8]=3 if keepback>0 else 2, computes end time and broadcasts widget+0x380 when instant/non-fade.",
                "5. Wait: if Wait[+0xa0]==0 -> return false; if widget instant flag [+0x3b4]!=0 -> return false; else ActiveWidget[+0xa8]=widget; 0x144d563d0(this,0.0); 0x144485b40(widget+0x380,&handle,this,0x144d7f1f0); handle->[+0xb0]; return true. Default FadeSeconds=0 => instant => returns false.",
                "6. Callback 0x144d7f1f0: unbind/zero ActiveWidget+handle, tail-jmp 0x144d56700 (wait-complete notifier).",
            ],
        },
        "BCS_ChobiCommand_AchieveEnding": {
            "record_name": "UBCS_ChobiCommand_AchieveEnding",
            "parent": "BCS_ChobiCommand",
            "registration_va": 0x144CBF500,
            "registration_size": 221,
            "class_slot_va": 0x148AF9F00,
            "record_file_offset": 0x783FCE8,
            "vtable_va": 0x14785E2C8,
            "vtable_slot0_va": 0x144CCBB20,
            "ctor_va": 0x144D72160,
            "exec_va": 0x144D72190,
            "callback_va": None,
            "lookup_name": None,
            "property_layout": [
                {"name": "EndingID", "offset": 0x98, "size": 4, "type": "IntProperty", "default": 0, "reflected": True},
            ],
            "exec_flow": [
                "1. If this->GetWorld() (vtable[0x170]) is null -> return false; gameInstance=[world+0x228]; null -> return false; subsystem collection = [gameInstance+0x100].",
                "2. progress = SubsystemLookup(collection, BCS_PlayerProgressSubsystem::StaticClass 0x144cfba40) via 0x142f072e0; achievement = SubsystemLookup(collection, BCS_AchievementSubsystem::StaticClass 0x144cbf6b0); if either null -> return false.",
                "3. EndingID = dword[this+0x98]; if <= 0 skip scan.",
                "4. Copy BCS_AchievementSubsystem TArray (data [ach+0x68], count [ach+0x70], 0x38-byte elements) with 0x14115d520/0x144cc7d10; scan copy for entry with byte[+0x18]==0 && dword[+0x20]==EndingID; free copy with 0x144cc7f10.",
                "5. Only if a matching entry was found: call 0x144e051a0(progress, EndingID) = BCS_PlayerProgressSubsystem::AchieveEnding (early-returns if EndingID==0; appends ID to progress+0x158 and [progress+0x3d8]+0x168 TArrays with dedup, sets dirty flag [progress+0x41a], broadcasts, calls 0x14211c740(progress+0xe0, EndingID)).",
                "6. Wrapper always returns false (al=0).",
            ],
        },
    },
    "related_classes": {
        "BCS_ChobiCommand_StartSearchMode": {
            "note": "Observed via StateProbe --dump-mappings only (property mapping owned by agent-52).",
            "registration_va": 0x144CDE530,
            "class_slot_va": 0x148AFBD60,
            "record_file_offset": 0x78846F8,
            "properties": ["Win:BoolProperty", "EventScene:BoolProperty"],
        }
    },
}


# ---------------------------------------------------------------------------
# Minimal PE reader (no third-party dependencies).
# ---------------------------------------------------------------------------
class PEImage:
    def __init__(self, data: bytes):
        self.data = data
        if data[:2] != b"MZ":
            raise ValueError("not a PE file (missing MZ)")
        pe_off = struct.unpack_from("<I", data, 0x3C)[0]
        if data[pe_off : pe_off + 4] != b"PE\x00\x00":
            raise ValueError("not a PE file (missing PE signature)")
        nsec = struct.unpack_from("<H", data, pe_off + 6)[0]
        opt_size = struct.unpack_from("<H", data, pe_off + 20)[0]
        opt = pe_off + 24
        magic = struct.unpack_from("<H", data, opt)[0]
        if magic != 0x20B:
            raise ValueError(f"expected PE32+ optional header, got {magic:#x}")
        self.image_base = struct.unpack_from("<Q", data, opt + 24)[0]
        self.size_of_image = struct.unpack_from("<I", data, opt + 56)[0]
        self.sections = []
        sec_off = opt + opt_size
        for i in range(nsec):
            off = sec_off + 40 * i
            vsize, vaddr, raw_size, raw_ptr = struct.unpack_from(
                "<IIII", data, off + 8
            )
            self.sections.append(
                {
                    "name": data[off : off + 8].rstrip(b"\x00").decode(
                        "ascii", "replace"
                    ),
                    "va": vaddr,
                    "vsize": vsize,
                    "raw_ptr": raw_ptr,
                    "raw_size": raw_size,
                }
            )

    def read(self, va: int, size: int) -> bytes:
        if va < self.image_base:
            raise ValueError(f"VA {va:#x} below image base")
        rva = va - self.image_base
        for sec in self.sections:
            span = max(sec["vsize"], sec["raw_size"])
            if sec["va"] <= rva < sec["va"] + span:
                off = sec["raw_ptr"] + (rva - sec["va"])
                end = off + size
                if off < 0 or end > len(self.data):
                    raise ValueError(f"VA {va:#x}+{size} outside file")
                return self.data[off:end]
        raise ValueError(f"VA {va:#x} not mapped by any section")

    def u64(self, va: int) -> int:
        return struct.unpack("<Q", self.read(va, 8))[0]


def verify_exe(exe_bytes: bytes) -> tuple[dict, list[str]]:
    """Verify all exe anchors; returns (result, failures)."""
    failures = []
    img = PEImage(exe_bytes)
    functions = {}
    for name, va, size, expected in EXE_FUNC_ANCHORS:
        actual = sha256_hex(img.read(va, size))
        functions[name] = {
            "va": va,
            "size": size,
            "sha256": actual,
            "ok": actual == expected,
        }
        if actual != expected:
            failures.append(
                f"function anchor {name} @{va:#x} sha256 {actual} != {expected}"
            )
    patterns = {}
    for name, va, expected_hex in EXE_PATTERNS:
        raw = img.read(va, len(expected_hex) // 2)
        actual = raw.hex()
        patterns[name] = {
            "va": va,
            "bytes": actual,
            "ok": actual == expected_hex,
        }
        if actual != expected_hex:
            failures.append(
                f"pattern anchor {name} @{va:#x} {actual} != {expected_hex}"
            )
    calls = {}
    for name, va, target in EXE_CALLS:
        raw = img.read(va, 5)
        opcode_ok = raw[0] == 0xE8
        rel = struct.unpack_from("<i", raw, 1)[0]
        actual_target = va + 5 + rel
        ok = opcode_ok and actual_target == target
        calls[name] = {
            "call_va": va,
            "target_va": actual_target,
            "expected_va": target,
            "ok": ok,
        }
        if not ok:
            failures.append(
                f"call anchor {name} @{va:#x} -> {actual_target:#x} != {target:#x}"
            )
    vtables = {}
    for name, vt_va, slots in EXE_VTABLES:
        resolved = {}
        ok_all = True
        for slot, expected in slots.items():
            actual = img.u64(vt_va + 8 * slot)
            ok = actual == expected
            resolved[str(slot)] = {
                "offset": 8 * slot,
                "target_va": actual,
                "expected_va": expected,
                "ok": ok,
            }
            if not ok:
                ok_all = False
                failures.append(
                    f"vtable {name} slot {slot}: {actual:#x} != {expected:#x}"
                )
        vtables[name] = {"vtable_va": vt_va, "slots": resolved, "ok": ok_all}
    result = {
        "functions": functions,
        "patterns": patterns,
        "calls": calls,
        "vtables": vtables,
        "counts": {
            "functions": len(functions),
            "patterns": len(patterns),
            "calls": len(calls),
            "vtables": len(vtables),
            "vtable_slots": sum(len(v["slots"]) for v in vtables.values()),
        },
    }
    return result, failures


# ---------------------------------------------------------------------------
# Paths and CLI.
# ---------------------------------------------------------------------------
def default_cache_exe() -> Path | None:
    roots = []
    if os.environ.get("DGPS4_ORIGINAL_ROOT"):
        roots.append(Path(os.environ["DGPS4_ORIGINAL_ROOT"]))
    roots.append(Path(r"C:\dgps4-cache\original"))
    for root in roots:
        cand = root / DEFAULT_EXE_REL
        if cand.is_file():
            return cand
    return None


def build_evidence(exe_bytes: bytes, exe_path: str, kismet_doc: dict, kismet_bytes: bytes) -> tuple[dict, list[str]]:
    exe_sha = sha256_hex(exe_bytes)
    failures = []
    if exe_sha != EXPECTED_EXE_SHA256:
        failures.append(f"exe sha256 {exe_sha} != {EXPECTED_EXE_SHA256}")
    exe_result, exe_failures = verify_exe(exe_bytes)
    failures.extend(exe_failures)
    derived = derive_t12(kismet_doc)
    t12_failures = validate_t12_derived(derived)
    failures.extend(t12_failures)
    t12_sha = canonical_t12_sha256(derived)
    evidence = {
        "schema": SCHEMA,
        "tool": {
            "name": "tools/gameplay/p15_agent36_t12_ending_probe.py",
            "version": TOOL_VERSION,
        },
        "sources": {
            "exe": {
                "relative_path": DEFAULT_EXE_REL,
                "size": len(exe_bytes),
                "sha256": exe_sha,
            },
            "kismet_dump": {
                "asset_file": EXPECTED_ASSET_FILE,
                "package": EXPECTED_PACKAGE,
                "probe_schema": kismet_doc.get("schema"),
                "probe_tool": kismet_doc.get("tool"),
                "json_bytes": len(kismet_bytes),
                "json_sha256": sha256_hex(kismet_bytes),
                "note": "raw dump not committed; pass --kismet to re-derive",
            },
        },
        "t12": {
            "status": "confirmed_from_kismet",
            "derived_canonical_sha256": t12_sha,
            "summary": (
                "K2_ActivateAbility entry 5906->5673 computes predicate "
                "BooleanOR(BCS_MainGameSubsystem::IsFamRuleGaugeFull(), this.ForceSuggest) "
                "@5703/@5745 and JumpIfNot->2641 @5783. FALSE (no gauge-full and "
                "!ForceSuggest): @2641 PlayFamAnimaiton(Idle,0) -> bind 9BAB callbacks -> "
                "ReadyForActivation -> @2961 TransitionToNextState -> Pop (this is the "
                "idle/skip branch, not the suggestion main path). TRUE: @5797 "
                "BeginFamTrickSuggestGlow -> LocalVirtualFunction 'Suggest Rule' "
                "(5823->5308 push 5318 / jump 2972 SelectRandomFamSkillItem -> Fam Skill "
                "Data, MarkFamRuleSuggestSeen -> IsFirst, GetSuggestedFamSkillPartnerID, "
                "MakeMap{IsFirst; FamSkillID, PartnerFamSkillID}, @3354 RunScript("
                "CS_Battle_FamRule_Suggest) -> pop 5318 -> @2321 "
                "PlayFamAnimaiton(Suggest,0)); OnPlayed_FFB9 schedules UI delays 0.2s/0.4s "
                "-> WB_MainGame_SuggestFamRule + WB_Choise; Accept -> WaitDelay(0.5) -> "
                "PlayFamAnimaiton(Suggest.Yes,0) -> ApplyFamSkill + "
                "PlayFamTrickActivateGlow -> OnFinished_AE9C RunScriptAsync("
                "CS_Battle_FamRule_CutIn) + WaitDelay(0.9) -> OnFinish_8EAE delay chain "
                "@1502/1577 0.166668s -> @15 0.083334s -> @149 DelayFrames(2) -> @204/"
                "234 ResetFamRuleGauge -> @266 TransitionToNextState. Change re-rolls via "
                "Suggest Rule; K2_OnEndAbility AddCurrentTurn(1) + SendGameplayEventToAll"
                "(Bacchus.Event.CoolOff.Finish) + EndFamTrickSuggestGlow."
            ),
            "derived": derived,
        },
        "q8": {
            "status": "confirmed_from_exe_disassembly_and_cooked_usmap",
            "semantics": Q8_SEMANTICS,
            "exe_verification": exe_result,
        },
    }
    return evidence, failures


def check_evidence(evidence: dict, exe_bytes: bytes | None, kismet_doc: dict | None, kismet_bytes: bytes | None, require_exe: bool, require_kismet: bool) -> tuple[list[str], dict]:
    failures = []
    notes = []
    counts = {"checks": 0, "passed": 0}
    def check(cond: bool, msg: str):
        counts["checks"] += 1
        if cond:
            counts["passed"] += 1
        else:
            failures.append(msg)

    check(evidence.get("schema") == SCHEMA, f"schema {evidence.get('schema')!r} != {SCHEMA!r}")
    check(evidence.get("tool", {}).get("version") == TOOL_VERSION, "tool version mismatch")
    check(evidence.get("q8", {}).get("semantics") == Q8_SEMANTICS, "q8.semantics differs from probe constants")
    t12 = evidence.get("t12", {})
    derived = t12.get("derived")
    t12_errs = validate_t12_derived(derived)
    check(not t12_errs, "t12 stored-derived invariants: " + "; ".join(t12_errs))
    check(
        isinstance(derived, dict)
        and t12.get("derived_canonical_sha256") == canonical_t12_sha256(derived),
        "t12.derived_canonical_sha256 mismatch",
    )
    # Q8: validate stored exe verification snapshot equals live re-derivation.
    stored_exe = evidence.get("q8", {}).get("exe_verification", {})
    if exe_bytes is not None:
        exe_sha = sha256_hex(exe_bytes)
        check(exe_sha == EXPECTED_EXE_SHA256, f"exe sha256 {exe_sha} != {EXPECTED_EXE_SHA256}")
        check(evidence.get("sources", {}).get("exe", {}).get("sha256") == exe_sha, "sources.exe.sha256 mismatch")
        check(evidence.get("sources", {}).get("exe", {}).get("size") == len(exe_bytes), "sources.exe.size mismatch")
        live_exe, exe_failures = verify_exe(exe_bytes)
        check(not exe_failures, "live exe anchors: " + "; ".join(exe_failures[:5]))
        check(stored_exe == live_exe, "stored q8.exe_verification differs from live exe anchors")
        c = live_exe["counts"]
        notes.append(
            "exe anchors OK: functions={functions} patterns={patterns} calls={calls} "
            "vtables={vtables} slots={vtable_slots}".format(**c)
        )
    else:
        if require_exe:
            failures.append("exe not provided and --require-exe set")
        else:
            notes.append("exe anchors SKIPPED (no --exe / original cache)")
        # Even without exe, stored snapshot must be internally marked ok.
        funcs = stored_exe.get("functions", {})
        check(bool(funcs) and all(v.get("ok") for v in funcs.values()), "stored exe function anchors not all ok")
        pats = stored_exe.get("patterns", {})
        check(bool(pats) and all(v.get("ok") for v in pats.values()), "stored exe pattern anchors not all ok")
        calls = stored_exe.get("calls", {})
        check(bool(calls) and all(v.get("ok") for v in calls.values()), "stored exe call anchors not all ok")
        vts = stored_exe.get("vtables", {})
        check(bool(vts) and all(v.get("ok") for v in vts.values()), "stored exe vtable anchors not all ok")

    if kismet_doc is not None and kismet_bytes is not None:
        live_sha = sha256_hex(kismet_bytes)
        check(live_sha == evidence.get("sources", {}).get("kismet_dump", {}).get("json_sha256"), "kismet json sha256 mismatch")
        live_t12 = derive_t12(kismet_doc)
        check(live_t12 == derived, "t12.derived differs from live kismet re-derivation")
        check(not validate_t12_derived(live_t12), "live t12 invariants failed")
        na = sum(1 for a in derived["anchors"] if a["all_present"])
        notes.append(
            f"kismet re-derivation OK: exports={derived['export_count']} "
            f"functions={derived['function_count']} bool_exprs={derived['ubergraph_expression_count']} "
            f"anchors={na}/{len(derived['anchors'])} jump_edges={len(derived['jump_edges'])} "
            f"tokens={len(derived['name_offsets'])}"
        )
    else:
        if require_kismet:
            failures.append("kismet dump not provided and --require-kismet set")
        else:
            notes.append("kismet re-derivation SKIPPED (no --kismet state_probe dump)")

    # Q8 semantic sanity checks that do not require the exe.
    sem = evidence.get("q8", {}).get("semantics", {})
    classes = sem.get("classes", {})
    for cname, exec_va in (
        ("BCS_ChobiCommand_ShowEnding", 0x144D86610),
        ("BCS_ChobiCommand_HideEnding", 0x144D7F010),
        ("BCS_ChobiCommand_AchieveEnding", 0x144D72190),
    ):
        c = classes.get(cname, {})
        check(c.get("exec_va") == exec_va, f"{cname} exec_va mismatch")
        check(c.get("vtable_va") in [vt[1] for vt in EXE_VTABLES], f"{cname} vtable not in exe anchors")
        props = c.get("property_layout", [])
        check(bool(props), f"{cname} property_layout empty")
        for p in props:
            check(isinstance(p.get("offset"), int) and p["offset"] >= 0x98, f"{cname} property {p.get('name')} offset invalid")
    return failures, {"counts": counts, "notes": notes}


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--check", action="store_true", help="verify committed evidence against sources/anchors")
    ap.add_argument("--emit", action="store_true", help="emit evidence JSON (requires --exe and --kismet)")
    ap.add_argument("--exe", type=Path, help="path to shipping executable")
    ap.add_argument("--kismet", type=Path, help="StateProbe JSON dump of GA_MainGameState_SuggestChangeRules")
    ap.add_argument("--out", type=Path, default=DEFAULT_EVIDENCE, help="evidence JSON path (emit) / source (check)")
    ap.add_argument("--evidence", type=Path, default=None, help="evidence JSON path for --check (defaults to --out)")
    ap.add_argument("--require-exe", action="store_true")
    ap.add_argument("--require-kismet", action="store_true")
    args = ap.parse_args(argv)
    if not args.check and not args.emit:
        ap.error("select --check or --emit")

    if args.emit:
        if args.exe is None or args.kismet is None:
            ap.error("--emit requires --exe and --kismet")
        exe_bytes = args.exe.read_bytes()
        kismet_bytes = args.kismet.read_bytes()
        kismet_doc = json.loads(kismet_bytes.decode("utf-8"))
        evidence, failures = build_evidence(exe_bytes, str(args.exe), kismet_doc, kismet_bytes)
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(json.dumps(evidence, indent=2, sort_keys=True) + "\n", encoding="utf-8")
        print(f"WROTE {args.out} ({args.out.stat().st_size} bytes)")
        print(f"RESULT={'PASS' if not failures else 'FAIL'} failures={len(failures)}")
        for f in failures:
            print("FAIL:", f)
        return 0 if not failures else 1

    ev_path = args.evidence or args.out
    evidence = json.loads(ev_path.read_text(encoding="utf-8"))
    exe_path = args.exe
    if exe_path is None:
        exe_path = default_cache_exe()
    exe_bytes = exe_path.read_bytes() if exe_path is not None and exe_path.is_file() else None
    kismet_doc = kismet_bytes = None
    if args.kismet is not None:
        kismet_bytes = args.kismet.read_bytes()
        kismet_doc = json.loads(kismet_bytes.decode("utf-8"))
    failures, info = check_evidence(
        evidence, exe_bytes, kismet_doc, kismet_bytes, args.require_exe, args.require_kismet
    )
    counts = info["counts"]
    for n in info["notes"]:
        print("NOTE:", n)
    for f in failures:
        print("FAIL:", f)
    print(
        f"SUMMARY checks={counts['checks']} passed={counts['passed']} "
        f"failed={counts['checks'] - counts['passed']} "
        f"exe={'live' if exe_bytes is not None else 'skipped'} "
        f"kismet={'live' if kismet_doc is not None else 'skipped'}"
    )
    print(f"RESULT={'PASS' if not failures else 'FAIL'}")
    return 0 if not failures else 1


if __name__ == "__main__":
    sys.exit(main())
