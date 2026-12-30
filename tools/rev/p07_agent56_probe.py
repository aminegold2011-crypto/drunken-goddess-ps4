#!/usr/bin/env python3
"""p07 helper (agent-56): deterministic probe for U04/U16/signed-text/result flow.

Scope (disjoint helper slice):
  * U04: MakeLevelUpParamDiff / MakeLevelParamsFromRow / GetLevelParams /
    GetLevelUpParamDiff, including the four-entry descriptor table and exact
    BCS_LevelUpParamDiff element layout/semantics.
  * U16: BCS_GrowthScreenWidget retry/level-up flow
    (ResolveRetryButtonText, IsLevelUpOnly, GetRetryOpenLevelOptions,
    SetupChallengeGameOver, NotifyGrowthFinished, ShowLevelUp, ShowGrowthScreen,
    ApplyGameOverGrowth).
  * BCS_NumberDisplayLibrary::MakeSignedNumberText exact sign/prefix/absolute
    value composition.
  * BCS_OverkillBonusWidget defaults, native widget-tree construction,
    show/hide/tick state and formulas.
  * Read-only cross-checks of shipped EventScript / UI widget / level-table /
    localization JSON already present in the repository.

The binary itself is never committed. When --exe is supplied (or the canonical
cache path exists) the probe verifies SHA-256, PE section mapping, function entry
bytes, literal strings, descriptor-table bytes and selected instruction patterns.
Model tests are stdlib-only and do not need the executable.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import mmap
import struct
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_EXE = Path(
    r"C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64"
    r"\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe"
)

EXE_SIZE = 151_393_064
EXE_SHA256 = "9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082"
IMAGE_BASE = 0x140000000

# Function entry VA -> expected first 16 bytes of the shipped binary.
FUNCTION_ANCHORS = {
    "MakeLevelUpParamDiff": ("0x144e03c10", "4c8bdc45884b204d8943184989531041"),
    "MakeLevelParamsFromRow": ("0x144e03bd0", "40534883ec204533c94c8bc2488bd9e8"),
    "MakeLevelUpParamDiff_wrapper": ("0x144e03bf0", "40534883ec2041b101488bd9e80f0000"),
    "GetLevelParams": ("0x144e0b060", "48895c24084889742418574883ec4048"),
    "GetLevelUpParamDiff": ("0x144e0b1c0", "48895c240848896c2410488974241857"),
    "LevelUpParamDiff_elem_init": ("0x144e03b80", "85d27449574883ec2048895c24308bfa"),
    "MakeSignedNumberText": ("0x144e57270", "48895c240848896c2410565741564881"),
    "MakeSignedNumberText_exec": ("0x144d24680", "48895c24084889742418574883ec4033"),
    "FText_AsNumber": ("0x1411f23c0", "48895c241048896c2418488974242057"),
    "FText_FromString": ("0x1411fdf60", "40534883ec30488bd9488d4c2420e89d"),
    "FText_Format3": ("0x14129e710", "405553565741564157488d6c24d94881"),
    "FText_PrepareFormat": ("0x1411e5ad0", "48895c24104889742420448844241857"),
    "ResolveRetryButtonText": ("0x144e65ec0", "48895c24084889742410574883ec2080"),
    "ResolveRetryButtonText_exec": ("0x144d274e0", "48895c240848896c2418488974242057"),
    "FText_IsEmpty": ("0x141205d30", "40534883ec20488bd9e8a2730000488b"),
    "GetEmptyFText": ("0x1411ffe80", "4883ec288b0d6634970765488b042558"),
    "IsLevelUpOnly_exec": ("0x144d23aa0", "488b42204533c94885c0410f95c14c03"),
    "SetLevelUpOnly": ("0x144e65f50", "889128030000c3cccccccccccccccccc"),
    "SetRetryButtonTextOverride": ("0x144e65f60", "48895c24104889742418574883ec2048"),
    "SetupChallengeGameOver": ("0x144e65fd0", "48895c2408574883ec20488bf9e82e13"),
    "SetupChallengeGameOver_exec": ("0x144d29d10", "40534883ec20488b42204533c94885c0"),
    "ChallengeCheck": ("0x144e0c370", "40534883ec20488bd9e8024367ff84c0"),
    "GetRetryOpenLevelOptions": ("0x144e65a70", "48895c240848896c2410565741564883"),
    "GetRetryOpenLevelOptions_exec": ("0x144d208e0", "48895c2408574883ec304c8b4a2033c0"),
    "NotifyGrowthFinished": ("0x144e65e80", "40534883ec2080b99003000000488bd9"),
    "NotifyGrowthFinished_exec": ("0x144d24c40", "488b42204533c04885c0410f95c04c03"),
    "ShowLevelUp_exec": ("0x144d890b0", "40535741564881ec80000000488bd945"),
    "ShowGrowthScreen_exec": ("0x144d86f30", "405355574883ec70488bd933ede85eff"),
    "ShowGrowthCleanup": ("0x144d86ea0", "40534883ec20488b81a8000000488bd9"),
    "ShowOverkillBonus_exec": ("0x144d8a290", "405356574883ec70488bf933f633c9e8"),
    "HideOverkillBonus_exec": ("0x144d8a200", "40534883ec20488bd933c9e830fff7ff"),
    "Overkill_ctor": ("0x144d0f480", "40534883ec20488b194885db0f84db00"),
    "Overkill_OnPaint": ("0x144e75a80", "405556574156488dac2478ffffff4881"),
    "Overkill_Tick": ("0x144e76130", "40534883ec500f29742440488bd90f29"),
    "Overkill_ShowStart": ("0x144e762c0", "40534883ec300f57c966c781a0040000"),
    "Overkill_Hide": ("0x144e76320", "40534883ec20488bd966c781a0040000"),
    "Overkill_SetText": ("0x144e76380", "48895c2410574883ec30488b99800400"),
    "ApplyGameOverGrowth": ("0x144e05ce0", "48895c2408488974241048897c241855"),
    "ApplyGameOverGrowth_exec": ("0x144d1c0b0", "4c8bdc4881ec98000000488b053f2dad"),
    "CopyGrowth": ("0x144e04cb0", "48895c240848896c2410488974241848"),
    "ResetGrowth": ("0x144e04bc0", "48895c240848896c2410488974241848"),
}

FUNCTION_ROLES = {
    "MakeLevelUpParamDiff": "U04 core builder(out TArray<BCS_LevelUpParamDiff>*, oldRow, newRow, char filterChanged); 4 descriptors at 0x14793c9e0",
    "MakeLevelParamsFromRow": "U04 wrapper: sets filterChanged=0 and calls 0x144e03c10(out,row,row,0)",
    "MakeLevelUpParamDiff_wrapper": "U04 wrapper: sets filterChanged=1 and calls 0x144e03c10(out,oldRow,newRow,1)",
    "GetLevelParams": "U04 executable UFUNCTION helper: lookup row; missing row -> empty TArray",
    "GetLevelUpParamDiff": "U04 executable UFUNCTION helper: lookup old/new rows; either missing -> empty TArray",
    "LevelUpParamDiff_elem_init": "U04 element constructor for 0x28-byte BCS_LevelUpParamDiff",
    "MakeSignedNumberText": "U16/NumberDisplay: builds FText sign + space-prefix + abs(int64)",
    "MakeSignedNumberText_exec": "UFunction thunk for BCS_NumberDisplayLibrary::MakeSignedNumberText",
    "FText_AsNumber": "FText::AsNumber(int64 abs, options=null, default culture from zeroed culture pointer)",
    "FText_FromString": "FText from TCHAR* literal",
    "FText_Format3": "FText::Format with three FFormatArgumentValue arguments",
    "FText_PrepareFormat": "FText format-pattern preparation",
    "ResolveRetryButtonText": "U16 helper: hide -> empty FText; else non-empty override at +0x330 -> default arg",
    "ResolveRetryButtonText_exec": "UFunction thunk for BCS_GrowthScreenWidget::ResolveRetryButtonText",
    "FText_IsEmpty": "FText::IsEmpty helper used on RetryButtonTextOverride (+0x330)",
    "GetEmptyFText": "Returns shared empty FText (_DAT_1488121d0)",
    "IsLevelUpOnly_exec": "UFunction thunk: returns byte [this+0x328]",
    "SetLevelUpOnly": "Writes byte [this+0x328]",
    "SetRetryButtonTextOverride": "Copies FText to [this+0x330], flags/dword to [this+0x338]",
    "SetupChallengeGameOver": "U16 helper: if ChallengeCheck(sub) sets [this+0x341]=1 and optionally calls 0x144e06a20",
    "SetupChallengeGameOver_exec": "UFunction thunk for BCS_GrowthScreenWidget::SetupChallengeGameOver",
    "ChallengeCheck": "Returns 1 iff DemoBuild()==0 and byte [sub+0x3f0]==1",
    "GetRetryOpenLevelOptions": "U16 helper: maps challenge/Continue/NewGame state to option FString",
    "GetRetryOpenLevelOptions_exec": "UFunction thunk for BCS_GrowthScreenWidget::GetRetryOpenLevelOptions",
    "NotifyGrowthFinished": "U16 helper: guarded by +0x390; clears delegate, invokes entries, clears array",
    "NotifyGrowthFinished_exec": "UFunction thunk for BCS_GrowthScreenWidget::NotifyGrowthFinished",
    "ShowLevelUp_exec": "BCS_ChobiCommand_ShowLevelUp exec: creates BCS_GrowthScreenWidget, SetLevelUpOnly(1), binds OnGrowthFinished",
    "ShowGrowthScreen_exec": "BCS_ChobiCommand_ShowGrowthScreen exec: creates BCS_GrowthScreenWidget, SetLevelUpOnly(0), RetryText override",
    "ShowGrowthCleanup": "ShowGrowthScreen cleanup helper for previous active widget",
    "ShowOverkillBonus_exec": "BCS_ChobiCommand_ShowOverkillBonus exec: restarts fade-out widget, sets Text, starts slide-in",
    "HideOverkillBonus_exec": "BCS_ChobiCommand_HideOverkillBonus exec: finds widget and starts fade-out",
    "Overkill_ctor": "BCS_OverkillBonusWidget native constructor and default property initialization",
    "Overkill_OnPaint": "Native widget-tree builder (OverkillRoot/Band/Background/Text) and text formatting",
    "Overkill_Tick": "Native tick: slide-in and fade-out opacity/translation interpolation",
    "Overkill_ShowStart": "Sets state word +0x4a0=1, elapsed=0, opacity=0, translation=(-120,0)",
    "Overkill_Hide": "Sets state word +0x4a0=0x100, saves opacity/translation; immediate removal if fade duration<=0",
    "Overkill_SetText": "Calls UTextBlock vtable+0x350 SetText on [+0x480]",
    "ApplyGameOverGrowth": "U16 helper: copy or reset 0x100-byte growth data, set +0x41c=1, return 0x38-byte status",
    "ApplyGameOverGrowth_exec": "UFunction thunk for ApplyGameOverGrowth",
    "CopyGrowth": "Copies 0x100-byte growth block",
    "ResetGrowth": "Resets 0x100-byte growth block from zeroed struct",
}

# Exact 16-bit TCHAR literals and descriptor-table strings.
LITERALS = [
    ("signed_empty", "0x146922a20", ""),
    ("signed_space", "0x146925788", " "),
    ("signed_minus", "0x1469372b0", "-"),
    ("signed_plus", "0x1469372b8", "+"),
    ("signed_pattern", "0x147120488", "{0}{1}{2}"),
    ("ui_text_table_namespace", "0x14793cb30", "DA_LocalizeTextData_UI"),
    ("desc0_fallback", "0x14793ca40", "酔い度上限"),
    ("desc0_key", "0x14793ca50", "SYS_05BTN_MNU_020"),
    ("desc1_fallback", "0x14793ca78", "初期トリック使用可能数"),
    ("desc1_key", "0x14793ca90", "SYS_05BTN_MNU_022"),
    ("desc2_fallback", "0x14793cab8", "手札上限"),
    ("desc2_key", "0x14793cac8", "SYS_05BTN_MNU_023"),
    ("desc3_fallback", "0x14793caf0", "残機（ロウソクの数）"),
    ("desc3_key", "0x14793cb08", "SYS_05BTN_MNU_021"),
    ("cmd_show_growth_screen", "0x147939418", "ShowGrowthScreen"),
    ("cmd_show_level_up", "0x1479395f8", "ShowLevelUp"),
    ("cmd_show_overkill_bonus", "0x1479396a8", "ShowOverkillBonus"),
    ("cmd_hide_overkill_bonus", "0x1479396d0", "HideOverkillBonus"),
    ("opt_from_continue", "0x14793e968", "From=Continue?"),
    ("opt_from_newgame", "0x14793e988", "From=NewGame?"),
    ("overkill_child_root", "0x14793f550", "OverkillRoot"),
    ("overkill_child_band", "0x14793f570", "OverkillBand"),
    ("overkill_child_background", "0x14793f590", "OverkillBackground"),
    ("overkill_child_text", "0x14793f5b8", "OverkillText"),
]

DESCRIPTOR_TABLE_VA = 0x14793C9E0
DESCRIPTOR_ENTRY_SIZE = 0x18
DESCRIPTOR_RAW_HEX = (
    "40ca93470100000050ca9347010000001000000000000000"
    "78ca93470100000090ca9347010000001400000000000000"
    "b8ca934701000000c8ca9347010000001800000000000000"
    "f0ca93470100000008cb9347010000001c00000000000000"
)

DESCRIPTORS = [
    {
        "field": "AlcoholMax",
        "row_offset": 0x10,
        "key": "SYS_05BTN_MNU_020",
        "fallback": "酔い度上限",
    },
    {
        "field": "TrickCount",
        "row_offset": 0x14,
        "key": "SYS_05BTN_MNU_022",
        "fallback": "初期トリック使用可能数",
    },
    {
        "field": "HandLimit",
        "row_offset": 0x18,
        "key": "SYS_05BTN_MNU_023",
        "fallback": "手札上限",
    },
    {
        "field": "LP",
        "row_offset": 0x1C,
        "key": "SYS_05BTN_MNU_021",
        "fallback": "残機（ロウソクの数）",
    },
]

INSTRUCTION_PATTERNS = [
    {
        "name": "signed_text_movsxd_value",
        "va": "0x144e57285",
        "bytes": "4863ea",
        "meaning": "movsxd rbp, edx (sign-extend int32 value to int64)",
    },
    {
        "name": "signed_text_neg_test",
        "va": "0x144e5729c",
        "bytes": "488bd548f7da85ed",
        "meaning": "mov rdx,rbp; neg rdx; test ebp,ebp (64-bit absolute value prep)",
    },
    {
        "name": "signed_text_cmovns",
        "va": "0x144e572aa",
        "bytes": "480f49d5",
        "meaning": "cmovns rdx,rbp (abs64 = value>=0 ? value : -value)",
    },
    {
        "name": "signed_text_format_call_args",
        "va": "0x144e5731f",
        "bytes": "4c8bcf48897424204c8bc3488bd0498bce",
        "meaning": "r9=prefix, stack=number, r8=sign, rdx=pattern, rcx=out -> {0}{1}{2}",
    },
    {
        "name": "overkill_ctor_slide_duration_0p15",
        "va": "0x144d0f4e9",
        "bytes": "c783700400009a99193e",
        "meaning": "dword [rbx+0x470] = 0x3e19999a (0.15f)",
    },
    {
        "name": "overkill_ctor_slide_offset_neg120",
        "va": "0x144d0f4f3",
        "bytes": "c783740400000000f0c2",
        "meaning": "dword [rbx+0x474] = 0xc2f00000 (-120.0f)",
    },
    {
        "name": "overkill_ctor_fade_duration_0p2",
        "va": "0x144d0f54e",
        "bytes": "c78378040000cdcc4c3e",
        "meaning": "dword [rbx+0x478] = 0x3e4ccccd (0.2f)",
    },
    {
        "name": "overkill_tick_cmp_slide_state",
        "va": "0x144e7614b",
        "bytes": "80bba004000000",
        "meaning": "cmp byte [rbx+0x4a0],0 (slide-in active flag)",
    },
    {
        "name": "overkill_tick_cmp_fade_state",
        "va": "0x144e76158",
        "bytes": "80bba104000000",
        "meaning": "cmp byte [rbx+0x4a1],0 (fade-out active flag)",
    },
    {
        "name": "overkill_show_word_1",
        "va": "0x144e762c9",
        "bytes": "66c781a00400000100",
        "meaning": "word [rcx+0x4a0]=0x0001 (slide-in active, fade-out inactive)",
    },
    {
        "name": "overkill_hide_word_0x100",
        "va": "0x144e76329",
        "bytes": "66c781a00400000001",
        "meaning": "word [rcx+0x4a0]=0x0100 (slide-in inactive, fade-out active)",
    },
]

# Subset of DT_PlayerLevelStatus (verified against the repo JSON in crosscheck).
LEVEL_ROWS = {
    1: {
        "XPToThisLevel": 0,
        "XPToThisLevelHard": 0,
        "AlcoholMax": 15,
        "TrickCount": 0,
        "HandLimit": 2,
        "LP": 0,
        "SoulCapacity": 3,
        "SoulVariety": 7,
    },
    4: {
        "XPToThisLevel": 37,
        "XPToThisLevelHard": 44,
        "AlcoholMax": 18,
        "TrickCount": 0,
        "HandLimit": 3,
        "LP": 1,
        "SoulCapacity": 3,
        "SoulVariety": 7,
    },
    5: {
        "XPToThisLevel": 41,
        "XPToThisLevelHard": 50,
        "AlcoholMax": 19,
        "TrickCount": 0,
        "HandLimit": 3,
        "LP": 1,
        "SoulCapacity": 4,
        "SoulVariety": 7,
    },
    7: {
        "XPToThisLevel": 50,
        "XPToThisLevelHard": 64,
        "AlcoholMax": 21,
        "TrickCount": 1,
        "HandLimit": 4,
        "LP": 2,
        "SoulCapacity": 4,
        "SoulVariety": 7,
    },
    8: {
        "XPToThisLevel": 54,
        "XPToThisLevelHard": 71,
        "AlcoholMax": 22,
        "TrickCount": 1,
        "HandLimit": 4,
        "LP": 2,
        "SoulCapacity": 4,
        "SoulVariety": 10,
    },
    10: {
        "XPToThisLevel": 64,
        "XPToThisLevelHard": 87,
        "AlcoholMax": 24,
        "TrickCount": 1,
        "HandLimit": 4,
        "LP": 3,
        "SoulCapacity": 5,
        "SoulVariety": 10,
    },
    11: {
        "XPToThisLevel": 69,
        "XPToThisLevelHard": 96,
        "AlcoholMax": 25,
        "TrickCount": 1,
        "HandLimit": 5,
        "LP": 3,
        "SoulCapacity": 5,
        "SoulVariety": 10,
    },
}

# Shipped ja values for keys used by U04 (verified against localization JSON).
LOCALIZED_JA = {
    "SYS_05BTN_MNU_020": "酔い度上限",
    "SYS_05BTN_MNU_021": "残機（ロウソクの数）",
    "SYS_05BTN_MNU_022": "初期手札枚数",
    "SYS_05BTN_MNU_023": "手札上限",
}


# ---------------------------------------------------------------------------
# Pure models (semantics recovered from the listed VAs)
# ---------------------------------------------------------------------------


def make_level_params(old_row, new_row=None, changed_only=False, localized=None):
    """Model 0x144e03c10 (filterChanged=0/1) over the four descriptors."""
    if new_row is None:
        new_row = old_row
    out = []
    for desc in DESCRIPTORS:
        old_value = int(old_row[desc["field"]])
        new_value = int(new_row[desc["field"]])
        if changed_only and old_value == new_value:
            continue
        display = desc["fallback"]
        if localized is not None and desc["key"] in localized:
            display = localized[desc["key"]]
        # ParameterName is the FString assigned from the fallback pointer through
        # 0x14115f9e0; DisplayName is the localized FText at +0x10.
        out.append(
            {
                "field": desc["field"],
                "row_offset": desc["row_offset"],
                "ParameterName": desc["fallback"],
                "DisplayName": display,
                "DisplayNameKey": desc["key"],
                "OldValue": old_value,
                "NewValue": new_value,
            }
        )
    return out


def get_level_params(row, localized=None):
    """Model GetLevelParams 0x144e0b060: missing row -> empty TArray."""
    if row is None:
        return []
    return make_level_params(row, row, changed_only=False, localized=localized)


def get_level_up_param_diff(old_row, new_row, localized=None):
    """Model GetLevelUpParamDiff 0x144e0b1c0: either row missing -> empty."""
    if old_row is None or new_row is None:
        return []
    return make_level_params(old_row, new_row, changed_only=True, localized=localized)


def signed_number_components(value, use_space_format):
    """Model sign/prefix/abs portion of MakeSignedNumberText 0x144e57270."""
    if not -(1 << 31) <= value <= (1 << 31) - 1:
        raise ValueError("value must be int32")
    sign = "-" if value < 0 else "+"
    prefix = " " if use_space_format else ""
    abs64 = -value if value < 0 else value
    return {"sign": sign, "prefix": prefix, "abs64": abs64}


def make_signed_number_text(value, use_space_format, format_abs=None):
    """Model final FText string: sign + prefix + AsNumber(abs64).

    Actual numeric rendering is delegated to FText::AsNumber(int64, nullptr,
    default culture); for |N| >= 1000 the culture/grouping output is not
    statically verified (see blocker). `format_abs` lets callers inject the
    unverified AsNumber string; it defaults to identity decimal for small values.
    """
    parts = signed_number_components(value, use_space_format)
    number_text = format_abs(parts["abs64"]) if format_abs else str(parts["abs64"])
    return parts["sign"] + parts["prefix"] + number_text


def resolve_retry_button_text(hide_retry, override, default):
    """Model ResolveRetryButtonText helper 0x144e65ec0."""
    if hide_retry:
        return ""
    return override if override else default


def challenge_check(demo_build, challenge_flag_3f0):
    """Model ChallengeCheck 0x144e0c370."""
    return (not demo_build) and challenge_flag_3f0 == 1


def get_retry_open_level_options(
    has_gi,
    has_subsystem,
    demo_build=False,
    challenge_flag_3f0=0,
    continue_flag_1b7=0,
    flag_1d4=0,
    flag_1b5=0,
):
    """Model GetRetryOpenLevelOptions helper 0x144e65a70."""
    if not has_gi or not has_subsystem:
        return "From=NewGame?"
    if challenge_check(demo_build, challenge_flag_3f0):
        return ""
    if continue_flag_1b7:
        return "From=Continue?"
    if flag_1d4 or flag_1b5:
        return ""
    return "From=NewGame?"


def setup_challenge_game_over(has_gi, has_subsystem, demo_build, challenge_flag_3f0, post_action_returns=True):
    """Model flag/post-action portion of SetupChallengeGameOver 0x144e65fd0.

    Returns (flag_value_after, returned_bool, post_action_invoked).
    The inactive path leaves the caller's pre-existing flag unchanged; this
    helper models the flag as starting at 0 unless set by this call.
    """
    active = bool(has_gi and has_subsystem) and challenge_check(demo_build, challenge_flag_3f0)
    if not active:
        return (False, False, False)
    invoked = bool(post_action_returns)
    return (True, True, invoked)


def notify_growth_finished(already_notified, delegates):
    """Model 0x144e65e80 idempotence guard + delegate broadcast rules."""
    if already_notified:
        return {"notified": True, "invoked": [], "delegate_cleared": False, "array_cleared": False}
    return {
        "notified": True,
        "invoked": list(delegates),
        "delegate_cleared": True,
        "array_cleared": True,
    }


def apply_game_over_growth_path(cond_1b8, cond_1b6, p1c8_present, class_flags_allow, p3d8_present):
    """Model branch selection of ApplyGameOverGrowth 0x144e05ce0.

    Returns path among copy_0x100, reset_zero_0x100, no_widget plus the fixed
    status-struct constants (+0x2c=0x80, +0x30=-1) and +0x41c=1 side effect.
    """
    if cond_1b8 and cond_1b6 and p1c8_present and class_flags_allow and p3d8_present:
        path = "copy_0x100_from_1c8_plus_0x280_to_3d8_plus_0x280"
    elif p3d8_present:
        path = "reset_zero_0x100_at_3d8_plus_0x280"
    else:
        path = "no_widget"
    return {
        "path": path,
        "sets_0x41c": True,
        "status_0x2c": 0x80,
        "status_0x30": -1,
    }


# --- BCS_OverkillBonusWidget model -----------------------------------------

OVERKILL_DEFAULTS = {
    "BandBrush_offset": "0x330",
    "TextFont_offset": "0x3e0",
    "TextColor_offset": "0x440",
    "BandPosition_offset": "0x450",
    "BandPosition": [24.0, 200.0],
    "BandSize_offset": "0x460",
    "BandSize": [300.0, 40.0],
    "SlideInDuration_offset": "0x470",
    "SlideInDuration": 0.15,
    "SlideInOffsetX_offset": "0x474",
    "SlideInOffsetX": -120.0,
    "FadeOutDuration_offset": "0x478",
    "FadeOutDuration": 0.2,
    "BonusText_offset": "0x480",
    "elapsed_offset": "0x488",
    "saved_opacity_offset": "0x48c",
    "saved_translation_offset": "0x490",
    "state_word_offset": "0x4a0",
    "state_word_initial": 0,
}


def overkill_show_start(offset_x=-120.0):
    """Model FUN_144e762c0."""
    return {
        "slide_active": True,
        "fade_active": False,
        "state_word": 0x0001,
        "elapsed": 0.0,
        "opacity": 0.0,
        "translation_x": float(offset_x),
        "translation_y": 0.0,
        "removed": False,
    }


def overkill_hide(state, fade_duration=0.2):
    """Model FUN_144e76320 (save current opacity/translation, start fade)."""
    out = dict(state)
    out["elapsed"] = 0.0
    out["saved_opacity"] = float(state.get("opacity", 0.0))
    out["saved_x"] = float(state.get("translation_x", 0.0))
    out["saved_y"] = float(state.get("translation_y", 0.0))
    if fade_duration <= 0.0:
        out["slide_active"] = False
        out["fade_active"] = False
        out["state_word"] = 0x0000
        out["removed"] = True
    else:
        out["slide_active"] = False
        out["fade_active"] = True
        out["state_word"] = 0x0100
        out["removed"] = False
    return out


def _clamp01(x):
    return 0.0 if x <= 0.0 else (1.0 if x >= 1.0 else x)


def overkill_tick(state, dt, slide_duration=0.15, offset_x=-120.0, fade_duration=0.2):
    """Model FUN_144e76130 float32 slide-in and fade-out interpolation."""
    out = dict(state)
    out["removed"] = False
    if not out.get("slide_active", False) and not out.get("fade_active", False):
        return out
    if out.get("slide_active", False):
        out["elapsed"] = float(out.get("elapsed", 0.0)) + float(dt)
        if slide_duration <= 0.0:
            alpha = 1.0
        else:
            alpha = _clamp01(out["elapsed"] / slide_duration)
        out["opacity"] = alpha
        out["translation_x"] = offset_x - offset_x * alpha
        out["translation_y"] = 0.0
        if alpha >= 1.0:
            out["slide_active"] = False
            out["fade_active"] = False
            out["state_word"] = 0x0000
        return out
    # fade-out branch
    out["elapsed"] = float(out.get("elapsed", 0.0)) + float(dt)
    progress = _clamp01(out["elapsed"] / fade_duration)
    saved_opacity = float(out.get("saved_opacity", 0.0))
    saved_x = float(out.get("saved_x", 0.0))
    saved_y = float(out.get("saved_y", 0.0))
    out["opacity"] = saved_opacity - saved_opacity * progress
    out["translation_x"] = (offset_x - saved_x) * progress + saved_x
    out["translation_y"] = saved_y - saved_y * progress
    if progress >= 1.0:
        out["fade_active"] = False
        out["slide_active"] = False
        out["state_word"] = 0x0000
        out["removed"] = True
    return out


def show_overkill_plan(widget_exists, fade_active):
    """Model show helper 0x144d8a290 widget/restart/text decision."""
    if not widget_exists:
        return {"create_widget": True, "call_show": True, "restart_slide": True, "set_text": True}
    return {
        "create_widget": False,
        "call_show": False,
        "restart_slide": bool(fade_active),
        "set_text": True,
    }


# ---------------------------------------------------------------------------
# Deterministic vectors + model self-tests
# ---------------------------------------------------------------------------


def build_vectors():
    return {
        "u04": {
            "get_level_params_row1_ja": {
                "old_row": "1",
                "new_row": "1",
                "changed_only": False,
                "result": get_level_params(LEVEL_ROWS[1], LOCALIZED_JA),
            },
            "get_level_params_row1_no_localization_fallback": {
                "old_row": "1",
                "new_row": "1",
                "changed_only": False,
                "result": get_level_params(LEVEL_ROWS[1], None),
            },
            "get_level_up_param_diff_row1_to_row10_ja": {
                "old_row": "1",
                "new_row": "10",
                "changed_only": True,
                "result": get_level_up_param_diff(LEVEL_ROWS[1], LEVEL_ROWS[10], LOCALIZED_JA),
            },
            "get_level_up_param_diff_row4_to_row5_ja": {
                "old_row": "4",
                "new_row": "5",
                "changed_only": True,
                "note": "SoulCapacity 3->4 and XP fields change but are not emitted; only AlcoholMax changes",
                "result": get_level_up_param_diff(LEVEL_ROWS[4], LEVEL_ROWS[5], LOCALIZED_JA),
            },
            "get_level_up_param_diff_row7_to_row8_ja": {
                "old_row": "7",
                "new_row": "8",
                "changed_only": True,
                "note": "SoulVariety 7->10 and XP fields change but are not emitted; only AlcoholMax changes",
                "result": get_level_up_param_diff(LEVEL_ROWS[7], LEVEL_ROWS[8], LOCALIZED_JA),
            },
            "get_level_up_param_diff_same_row_empty": {
                "old_row": "10",
                "new_row": "10",
                "changed_only": True,
                "result": get_level_up_param_diff(LEVEL_ROWS[10], LEVEL_ROWS[10], LOCALIZED_JA),
            },
            "missing_row_cases": {
                "get_level_params_missing": get_level_params(None),
                "get_level_up_param_diff_old_missing": get_level_up_param_diff(None, LEVEL_ROWS[10]),
                "get_level_up_param_diff_new_missing": get_level_up_param_diff(LEVEL_ROWS[1], None),
            },
        },
        "signed_number_text": {
            "literal_args": {"pattern": "{0}{1}{2}", "arg0": "sign", "arg1": "space_prefix", "arg2": "abs_number"},
            "verified_scope": (
                "sign/prefix/order and 64-bit absolute value logic; numeric string is "
                "produced by FText::AsNumber(int64, nullptr, default culture), whose "
                "grouping/locale output for |N|>=1000 is runtime-unverified"
            ),
            "vectors": [
                {
                    "value": 0,
                    "use_space_format": False,
                    "components": signed_number_components(0, False),
                    "text_identity_decimal": make_signed_number_text(0, False),
                },
                {
                    "value": 0,
                    "use_space_format": True,
                    "components": signed_number_components(0, True),
                    "text_identity_decimal": make_signed_number_text(0, True),
                },
                {
                    "value": 28,
                    "use_space_format": False,
                    "components": signed_number_components(28, False),
                    "text_identity_decimal": make_signed_number_text(28, False),
                },
                {
                    "value": 28,
                    "use_space_format": True,
                    "components": signed_number_components(28, True),
                    "text_identity_decimal": make_signed_number_text(28, True),
                },
                {
                    "value": -28,
                    "use_space_format": False,
                    "components": signed_number_components(-28, False),
                    "text_identity_decimal": make_signed_number_text(-28, False),
                },
                {
                    "value": -28,
                    "use_space_format": True,
                    "components": signed_number_components(-28, True),
                    "text_identity_decimal": make_signed_number_text(-28, True),
                },
                {
                    "value": -2147483648,
                    "use_space_format": False,
                    "components": signed_number_components(-2147483648, False),
                    "text_identity_decimal": make_signed_number_text(-2147483648, False),
                    "note": "64-bit abs is 2147483648; actual formatted number may include grouping/locale separators",
                },
            ],
        },
        "u16": {
            "resolve_retry_button_text": [
                {"bHideRetryButton": True, "override": "Override", "default": "Default", "result": resolve_retry_button_text(True, "Override", "Default")},
                {"bHideRetryButton": False, "override": "Override", "default": "Default", "result": resolve_retry_button_text(False, "Override", "Default")},
                {"bHideRetryButton": False, "override": "", "default": "Default", "result": resolve_retry_button_text(False, "", "Default")},
                {"bHideRetryButton": False, "override": "", "default": "", "result": resolve_retry_button_text(False, "", "")},
            ],
            "is_level_up_only": [
                {"bLevelUpOnly_0x328": False, "result": False},
                {"bLevelUpOnly_0x328": True, "result": True},
            ],
            "get_retry_open_level_options": [
                {"has_gi": False, "has_subsystem": False, "result": get_retry_open_level_options(False, False)},
                {"has_gi": True, "has_subsystem": False, "result": get_retry_open_level_options(True, False)},
                {"has_gi": True, "has_subsystem": True, "challenge_flag_3f0": 1, "result": get_retry_open_level_options(True, True, challenge_flag_3f0=1)},
                {"has_gi": True, "has_subsystem": True, "challenge_flag_3f0": 1, "continue_flag_1b7": 1, "result": get_retry_open_level_options(True, True, challenge_flag_3f0=1, continue_flag_1b7=1)},
                {"has_gi": True, "has_subsystem": True, "demo_build": True, "challenge_flag_3f0": 1, "result": get_retry_open_level_options(True, True, demo_build=True, challenge_flag_3f0=1)},
                {"has_gi": True, "has_subsystem": True, "continue_flag_1b7": 1, "result": get_retry_open_level_options(True, True, continue_flag_1b7=1)},
                {"has_gi": True, "has_subsystem": True, "flag_1d4": 1, "result": get_retry_open_level_options(True, True, flag_1d4=1)},
                {"has_gi": True, "has_subsystem": True, "flag_1b5": 1, "result": get_retry_open_level_options(True, True, flag_1b5=1)},
                {"has_gi": True, "has_subsystem": True, "result": get_retry_open_level_options(True, True)},
            ],
            "setup_challenge_game_over": [
                {"has_gi": False, "has_subsystem": True, "challenge_flag_3f0": 1, "flag_after": False, "return": False, "post_action_invoked": False},
                {"has_gi": True, "has_subsystem": True, "challenge_flag_3f0": 0, "flag_after": False, "return": False, "post_action_invoked": False},
                {"has_gi": True, "has_subsystem": True, "challenge_flag_3f0": 1, "post_action_returns": False, "flag_after": True, "return": True, "post_action_invoked": False},
                {"has_gi": True, "has_subsystem": True, "challenge_flag_3f0": 1, "post_action_returns": True, "flag_after": True, "return": True, "post_action_invoked": True},
            ],
            "notify_growth_finished": [
                {"already_notified": False, "delegates": ["d0", "d1"], "result": notify_growth_finished(False, ["d0", "d1"])},
                {"already_notified": True, "delegates": ["d0", "d1"], "result": notify_growth_finished(True, ["d0", "d1"])},
            ],
            "apply_game_over_growth": [
                {"conds": [True, True, True, True, True], "result": apply_game_over_growth_path(True, True, True, True, True)},
                {"conds": [False, True, True, True, True], "result": apply_game_over_growth_path(False, True, True, True, True)},
                {"conds": [True, True, True, False, True], "result": apply_game_over_growth_path(True, True, True, False, True)},
                {"conds": [False, True, True, True, False], "result": apply_game_over_growth_path(False, True, True, True, False)},
            ],
        },
        "overkill": {
            "defaults": OVERKILL_DEFAULTS,
            "show_start": overkill_show_start(),
            "tick_slide_in_half": overkill_tick(overkill_show_start(), 0.075),
            "tick_slide_in_done": overkill_tick(overkill_show_start(), 0.15),
            "tick_slide_in_zero_duration": overkill_tick(overkill_show_start(), 0.0, slide_duration=0.0),
            "hide_nonpositive_duration": overkill_hide(overkill_show_start(), fade_duration=0.0),
            "tick_fade_half": overkill_tick(
                overkill_hide(
                    {
                        **overkill_show_start(),
                        "slide_active": True,
                        "opacity": 1.0,
                        "translation_x": 0.0,
                        "translation_y": 0.0,
                        "elapsed": 0.15,
                    },
                    fade_duration=0.2,
                ),
                0.1,
                fade_duration=0.2,
            ),
            "tick_fade_done": overkill_tick(
                overkill_hide(
                    {
                        **overkill_show_start(),
                        "slide_active": True,
                        "opacity": 1.0,
                        "translation_x": 0.0,
                        "translation_y": 0.0,
                        "elapsed": 0.15,
                    },
                    fade_duration=0.2,
                ),
                0.2,
                fade_duration=0.2,
            ),
            "show_plans": [
                {"widget_exists": False, "fade_active": False, "plan": show_overkill_plan(False, False)},
                {"widget_exists": True, "fade_active": True, "plan": show_overkill_plan(True, True)},
                {"widget_exists": True, "fade_active": False, "plan": show_overkill_plan(True, False)},
            ],
        },
    }


def _approx(a, b, tol=1e-6):
    return abs(float(a) - float(b)) <= tol


def run_model_self_tests():
    failures = []
    passed = 0

    def check(name, cond, detail=""):
        nonlocal passed
        if cond:
            passed += 1
        else:
            failures.append({"test": name, "detail": str(detail)})

    # Descriptors
    check("descriptor_count", len(DESCRIPTORS) == 4)
    check(
        "descriptor_order",
        [d["field"] for d in DESCRIPTORS] == ["AlcoholMax", "TrickCount", "HandLimit", "LP"],
    )
    check(
        "descriptor_offsets",
        [d["row_offset"] for d in DESCRIPTORS] == [0x10, 0x14, 0x18, 0x1C],
    )
    check(
        "descriptor_keys",
        [d["key"] for d in DESCRIPTORS]
        == ["SYS_05BTN_MNU_020", "SYS_05BTN_MNU_022", "SYS_05BTN_MNU_023", "SYS_05BTN_MNU_021"],
    )

    v = build_vectors()
    u04 = v["u04"]
    # GetLevelParams row 1: 4 rows, old==new, localized display except fallback param name.
    rows = u04["get_level_params_row1_ja"]["result"]
    check("u04_get_params_count", len(rows) == 4, len(rows))
    check(
        "u04_get_params_field_order",
        [r["field"] for r in rows] == ["AlcoholMax", "TrickCount", "HandLimit", "LP"],
    )
    check(
        "u04_get_params_old_eq_new",
        all(r["OldValue"] == r["NewValue"] for r in rows),
    )
    check(
        "u04_parameter_name_is_fallback",
        rows[1]["ParameterName"] == "初期トリック使用可能数"
        and rows[1]["DisplayName"] == "初期手札枚数"
        and rows[1]["ParameterName"] != rows[1]["DisplayName"],
        rows[1],
    )
    check(
        "u04_display_values_row1",
        [(r["OldValue"], r["NewValue"]) for r in rows] == [(15, 15), (0, 0), (2, 2), (0, 0)],
    )
    fallback_rows = u04["get_level_params_row1_no_localization_fallback"]["result"]
    check(
        "u04_display_fallback_when_no_text_table",
        fallback_rows[1]["DisplayName"] == "初期トリック使用可能数",
    )
    diff_1_10 = u04["get_level_up_param_diff_row1_to_row10_ja"]["result"]
    check("u04_diff_1_10_count", len(diff_1_10) == 4, len(diff_1_10))
    check(
        "u04_diff_1_10_values",
        [(r["field"], r["OldValue"], r["NewValue"]) for r in diff_1_10]
        == [("AlcoholMax", 15, 24), ("TrickCount", 0, 1), ("HandLimit", 2, 4), ("LP", 0, 3)],
    )
    diff_4_5 = u04["get_level_up_param_diff_row4_to_row5_ja"]["result"]
    check(
        "u04_diff_4_5_only_alcoholmax",
        len(diff_4_5) == 1
        and diff_4_5[0]["field"] == "AlcoholMax"
        and (diff_4_5[0]["OldValue"], diff_4_5[0]["NewValue"]) == (18, 19),
        diff_4_5,
    )
    diff_7_8 = u04["get_level_up_param_diff_row7_to_row8_ja"]["result"]
    check(
        "u04_diff_7_8_only_alcoholmax",
        len(diff_7_8) == 1
        and diff_7_8[0]["field"] == "AlcoholMax"
        and (diff_7_8[0]["OldValue"], diff_7_8[0]["NewValue"]) == (21, 22),
        diff_7_8,
    )
    check("u04_diff_same_row_empty", u04["get_level_up_param_diff_same_row_empty"]["result"] == [])
    missing = u04["missing_row_cases"]
    check(
        "u04_missing_rows_empty",
        missing["get_level_params_missing"] == []
        and missing["get_level_up_param_diff_old_missing"] == []
        and missing["get_level_up_param_diff_new_missing"] == [],
    )

    # Signed number text
    sn = v["signed_number_text"]["vectors"]
    expected_texts = {
        (0, False): "+0",
        (0, True): "+ 0",
        (28, False): "+28",
        (28, True): "+ 28",
        (-28, False): "-28",
        (-28, True): "- 28",
        (-2147483648, False): "-2147483648",
    }
    for vector in sn:
        key = (vector["value"], vector["use_space_format"])
        check(f"signed_text_{key}", vector["text_identity_decimal"] == expected_texts[key], vector)
    check("signed_intmin_abs64", signed_number_components(-2147483648, False)["abs64"] == 2147483648)
    check("signed_intmin_sign", signed_number_components(-2147483648, False)["sign"] == "-")
    check("signed_zero_sign", signed_number_components(0, False)["sign"] == "+")
    # Confirm order is sign + prefix + number (not prefix + sign + number).
    check("signed_order_space", make_signed_number_text(-28, True) == "- 28")
    check("signed_format_arg_order_pattern", LITERALS[4] == ("signed_pattern", "0x147120488", "{0}{1}{2}"))
    # Injected unverified formatter proves composition contract.
    check(
        "signed_injected_formatter_contract",
        make_signed_number_text(1000, True, format_abs=lambda n: f"<{n}>") == "+ <1000>",
    )

    # U16
    rbt = {tuple(x[k] for k in ("bHideRetryButton", "override", "default")): x["result"] for x in v["u16"]["resolve_retry_button_text"]}
    check("retry_hide_beats_override", rbt[(True, "Override", "Default")] == "")
    check("retry_nonempty_override_beats_default", rbt[(False, "Override", "Default")] == "Override")
    check("retry_empty_override_uses_default", rbt[(False, "", "Default")] == "Default")
    check("retry_all_empty", rbt[(False, "", "")] == "")
    check("is_level_up_only_false", True not in [x["result"] for x in v["u16"]["is_level_up_only"] if x["bLevelUpOnly_0x328"] is False])
    check("is_level_up_only_true", True in [x["result"] for x in v["u16"]["is_level_up_only"] if x["bLevelUpOnly_0x328"] is True])

    options = v["u16"]["get_retry_open_level_options"]
    expected_options = [
        "From=NewGame?",
        "From=NewGame?",
        "",
        "",
        "From=NewGame?",
        "From=Continue?",
        "",
        "",
        "From=NewGame?",
    ]
    check(
        "retry_open_options_vectors",
        [o["result"] for o in options] == expected_options,
        [o["result"] for o in options],
    )
    check("challenge_demo_false", challenge_check(False, 1) is True)
    check("challenge_demo_true", challenge_check(True, 1) is False)
    check("challenge_flag0", challenge_check(False, 0) is False)

    scg = v["u16"]["setup_challenge_game_over"]
    check("setup_challenge_inactive_no_gi", scg[0]["flag_after"] is False and scg[0]["return"] is False)
    check("setup_challenge_inactive_flag0", scg[1]["flag_after"] is False and scg[1]["return"] is False)
    check("setup_challenge_active_no_post", scg[2]["flag_after"] is True and scg[2]["return"] is True and scg[2]["post_action_invoked"] is False)
    check("setup_challenge_active_post", scg[3]["post_action_invoked"] is True)
    # actual model returns tuple; compare vectors against model
    model_scg = setup_challenge_game_over(True, True, False, 1, post_action_returns=True)
    check("setup_challenge_model_tuple", model_scg == (True, True, True), model_scg)

    ngf = v["u16"]["notify_growth_finished"]
    check("notify_first_broadcasts", ngf[0]["result"]["invoked"] == ["d0", "d1"] and ngf[0]["result"]["notified"] is True)
    check("notify_second_noop", ngf[1]["result"]["invoked"] == [] and ngf[1]["result"]["notified"] is True)

    agg = v["u16"]["apply_game_over_growth"]
    check("growth_copy_path", agg[0]["result"]["path"].startswith("copy_0x100"))
    check("growth_reset_when_b1b8_false", agg[1]["result"]["path"].startswith("reset_zero_0x100"))
    check("growth_reset_when_class_flags_disallow", agg[2]["result"]["path"].startswith("reset_zero_0x100"))
    check("growth_no_widget", agg[3]["result"]["path"] == "no_widget")
    check(
        "growth_status_constants",
        all(r["result"]["sets_0x41c"] is True and r["result"]["status_0x2c"] == 0x80 and r["result"]["status_0x30"] == -1 for r in agg),
    )

    # Overkill
    ov = v["overkill"]
    defaults = ov["defaults"]
    check(
        "overkill_defaults",
        defaults["BandPosition"] == [24.0, 200.0]
        and defaults["BandSize"] == [300.0, 40.0]
        and defaults["SlideInDuration"] == 0.15
        and defaults["SlideInOffsetX"] == -120.0
        and defaults["FadeOutDuration"] == 0.2,
    )
    check(
        "overkill_show_start",
        ov["show_start"]["slide_active"] is True
        and ov["show_start"]["fade_active"] is False
        and ov["show_start"]["state_word"] == 1
        and ov["show_start"]["opacity"] == 0.0
        and ov["show_start"]["translation_x"] == -120.0,
    )
    half = ov["tick_slide_in_half"]
    check(
        "overkill_slide_half",
        _approx(half["opacity"], 0.5)
        and _approx(half["translation_x"], -60.0)
        and _approx(half["translation_y"], 0.0)
        and half["slide_active"] is True,
        half,
    )
    done = ov["tick_slide_in_done"]
    check(
        "overkill_slide_done",
        _approx(done["opacity"], 1.0)
        and _approx(done["translation_x"], 0.0)
        and done["slide_active"] is False
        and done["state_word"] == 0,
        done,
    )
    zd = ov["tick_slide_in_zero_duration"]
    check("overkill_slide_zero_duration", _approx(zd["opacity"], 1.0) and zd["slide_active"] is False)
    hide_immediate = ov["hide_nonpositive_duration"]
    check(
        "overkill_hide_nonpositive_duration",
        hide_immediate["removed"] is True
        and hide_immediate["fade_active"] is False
        and hide_immediate["state_word"] == 0,
        hide_immediate,
    )
    fade_half = ov["tick_fade_half"]
    check(
        "overkill_fade_half",
        _approx(fade_half["opacity"], 0.5)
        and _approx(fade_half["translation_x"], -60.0)
        and _approx(fade_half["translation_y"], 0.0)
        and fade_half["fade_active"] is True
        and fade_half["removed"] is False,
        fade_half,
    )
    fade_done = ov["tick_fade_done"]
    check(
        "overkill_fade_done",
        _approx(fade_done["opacity"], 0.0)
        and _approx(fade_done["translation_x"], -120.0)
        and fade_done["fade_active"] is False
        and fade_done["removed"] is True,
        fade_done,
    )
    plans = ov["show_plans"]
    check("overkill_plan_new", plans[0]["plan"] == {"create_widget": True, "call_show": True, "restart_slide": True, "set_text": True})
    check("overkill_plan_existing_fading", plans[1]["plan"]["restart_slide"] is True and plans[1]["plan"]["create_widget"] is False)
    check("overkill_plan_existing_visible", plans[2]["plan"]["restart_slide"] is False and plans[2]["plan"]["set_text"] is True)

    return {"passed": passed, "failed": len(failures), "failures": failures}


# ---------------------------------------------------------------------------
# Binary verification (optional executable, never committed)
# ---------------------------------------------------------------------------


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


class PEImage:
    def __init__(self, path: Path):
        self.path = Path(path)
        self.fh = open(self.path, "rb")
        self.data = mmap.mmap(self.fh.fileno(), 0, access=mmap.ACCESS_READ)
        if self.data[:2] != b"MZ":
            raise ValueError("not MZ")
        e_lfanew = struct.unpack_from("<I", self.data, 0x3C)[0]
        if self.data[e_lfanew : e_lfanew + 4] != b"PE\0\0":
            raise ValueError("not PE")
        coff = e_lfanew + 4
        self.machine = struct.unpack_from("<H", self.data, coff)[0]
        num_sections = struct.unpack_from("<H", self.data, coff + 2)[0]
        size_opt = struct.unpack_from("<H", self.data, coff + 16)[0]
        opt = coff + 20
        magic = struct.unpack_from("<H", self.data, opt)[0]
        if magic != 0x20B:
            raise ValueError("not PE32+")
        self.image_base = struct.unpack_from("<Q", self.data, opt + 24)[0]
        self.sections = []
        sec_off = opt + size_opt
        for i in range(num_sections):
            base = sec_off + i * 40
            name = bytes(self.data[base : base + 8]).split(b"\0")[0].decode("ascii", "replace")
            vsize, vaddr, raw_size, raw_ptr = struct.unpack_from("<IIII", self.data, base + 8)
            self.sections.append(
                {"name": name, "vsize": vsize, "vaddr": vaddr, "raw_size": raw_size, "raw_ptr": raw_ptr}
            )

    def close(self):
        self.data.close()
        self.fh.close()

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.close()

    def va_to_off(self, va: int) -> int:
        rva = va - self.image_base
        for sec in self.sections:
            span = max(sec["vsize"], sec["raw_size"])
            if sec["vaddr"] <= rva < sec["vaddr"] + span:
                return sec["raw_ptr"] + (rva - sec["vaddr"])
        raise KeyError(f"VA not mapped: {hex(va)}")

    def read_va(self, va: int, n: int) -> bytes:
        off = self.va_to_off(va)
        if off < 0 or off + n > len(self.data):
            raise ValueError(f"read out of range at {hex(va)}")
        return bytes(self.data[off : off + n])

    def read_wstr(self, va: int, max_bytes: int = 512) -> str:
        off = self.va_to_off(va)
        raw = bytearray()
        for _ in range(0, max_bytes, 2):
            chunk = bytes(self.data[off + _ : off + _ + 2])
            if len(chunk) != 2:
                break
            if chunk == b"\0\0":
                return raw.decode("utf-16le")
            raw.extend(chunk)
        raise ValueError(f"unterminated wide string at {hex(va)}")


def verify_binary(exe_path: Path) -> dict:
    exe_path = Path(exe_path)
    if not exe_path.exists():
        raise FileNotFoundError(str(exe_path))
    size = exe_path.stat().st_size
    digest = sha256_file(exe_path)
    if size != EXE_SIZE:
        raise ValueError(f"size mismatch: {size} != {EXE_SIZE}")
    if digest != EXE_SHA256:
        raise ValueError(f"sha256 mismatch: {digest}")

    failures = []
    functions = []
    literals = []
    patterns = []
    with PEImage(exe_path) as pe:
        if pe.image_base != IMAGE_BASE:
            failures.append(f"image_base {hex(pe.image_base)} != {hex(IMAGE_BASE)}")

        for name, (va_str, expected_hex) in FUNCTION_ANCHORS.items():
            va = int(va_str, 16)
            actual = pe.read_va(va, 16)
            ok = actual.hex() == expected_hex
            if not ok:
                failures.append(f"function anchor {name} @ {va_str}: {actual.hex()} != {expected_hex}")
            functions.append(
                {
                    "name": name,
                    "va": va_str,
                    "entry16": actual.hex(),
                    "expected_entry16": expected_hex,
                    "ok": ok,
                    "role": FUNCTION_ROLES.get(name, ""),
                }
            )

        for name, va_str, expected in LITERALS:
            va = int(va_str, 16)
            actual = pe.read_wstr(va)
            ok = actual == expected
            if not ok:
                failures.append(f"literal {name} @ {va_str}: {actual!r} != {expected!r}")
            literals.append(
                {
                    "name": name,
                    "va": va_str,
                    "value": actual,
                    "utf16le_hex": actual.encode("utf-16le").hex(),
                    "ok": ok,
                }
            )

        desc_raw = pe.read_va(DESCRIPTOR_TABLE_VA, DESCRIPTOR_ENTRY_SIZE * len(DESCRIPTORS))
        ok_raw = desc_raw.hex() == DESCRIPTOR_RAW_HEX
        if not ok_raw:
            failures.append("descriptor table raw bytes mismatch")
        parsed = []
        for idx in range(len(DESCRIPTORS)):
            chunk = desc_raw[idx * DESCRIPTOR_ENTRY_SIZE : (idx + 1) * DESCRIPTOR_ENTRY_SIZE]
            fallback_ptr, key_ptr, row_offset = struct.unpack("<QQQ", chunk)
            entry = {
                "index": idx,
                "entry_va": hex(DESCRIPTOR_TABLE_VA + idx * DESCRIPTOR_ENTRY_SIZE),
                "fallback_ptr": hex(fallback_ptr),
                "key_ptr": hex(key_ptr),
                "row_offset": row_offset,
                "row_offset_hex": hex(row_offset),
                "fallback": pe.read_wstr(fallback_ptr),
                "key": pe.read_wstr(key_ptr),
            }
            expected = DESCRIPTORS[idx]
            if (
                entry["row_offset"] != expected["row_offset"]
                or entry["fallback"] != expected["fallback"]
                or entry["key"] != expected["key"]
            ):
                failures.append(f"descriptor {idx} mismatch: {entry}")
            parsed.append(entry)
        descriptor_table = {
            "va": hex(DESCRIPTOR_TABLE_VA),
            "entry_size": DESCRIPTOR_ENTRY_SIZE,
            "count": len(parsed),
            "raw_hex": desc_raw.hex(),
            "raw_ok": ok_raw,
            "entries": parsed,
        }

        for pat in INSTRUCTION_PATTERNS:
            va = int(pat["va"], 16)
            expected_bytes = bytes.fromhex(pat["bytes"])
            actual = pe.read_va(va, len(expected_bytes))
            ok = actual == expected_bytes
            if not ok:
                failures.append(f"instruction pattern {pat['name']} @ {pat['va']}: {actual.hex()} != {pat['bytes']}")
            patterns.append({**pat, "actual_bytes": actual.hex(), "ok": ok})

    if failures:
        raise ValueError("binary verification failed: " + "; ".join(failures[:5]))
    return {
        "status": "verified",
        "path": str(exe_path),
        "size": size,
        "sha256": digest,
        "image_base": hex(IMAGE_BASE),
        "function_anchor_count": len(functions),
        "literal_count": len(literals),
        "instruction_pattern_count": len(patterns),
        "functions": functions,
        "literals": literals,
        "descriptor_table": descriptor_table,
        "instruction_patterns": patterns,
        "failures": failures,
    }


# ---------------------------------------------------------------------------
# Repository asset / script cross-checks
# ---------------------------------------------------------------------------


def _read_json(path: Path):
    with open(path, "r", encoding="utf-8") as fh:
        return json.load(fh)


def crosscheck_repo(repo_root: Path = REPO_ROOT) -> dict:
    failures = []

    def check(name, cond, detail=""):
        if not cond:
            failures.append({"check": name, "detail": str(detail)})
        return {"check": name, "ok": bool(cond), "detail": str(detail)}

    checks = []

    # Level table
    level_path = repo_root / "analysis/gameplay/extracted/data/tables/DT_PlayerLevelStatus.json"
    level_doc = _read_json(level_path)
    rows = level_doc["rows"]
    level_rows = {str(k): rows[str(k)] for k in LEVEL_ROWS}
    rows_match = all(rows[str(k)] == row for k, row in LEVEL_ROWS.items())
    checks.append(check("level_table_rowcount", level_doc.get("rowCount") == 20, level_doc.get("rowCount")))
    checks.append(check("level_table_rowstruct", level_doc.get("rowStruct") == "BCS_PlayerLevelTableRow", level_doc.get("rowStruct")))
    checks.append(check("level_table_vector_rows_match", rows_match))
    level_table = {
        "path": str(level_path.relative_to(repo_root)).replace("\\", "/"),
        "rowCount": level_doc.get("rowCount"),
        "rowStruct": level_doc.get("rowStruct"),
        "vector_rows": {str(k): rows[str(k)] for k in sorted(LEVEL_ROWS)},
    }

    # Localization table
    loc_path = repo_root / "analysis/gameplay/extracted/text/DA_LocalizeTextData_UI.json"
    loc_doc = _read_json(loc_path)
    loc_map = {e["key"]: e["texts"] for e in loc_doc["entries"]}
    needed_keys = [
        "SYS_05BTN_MNU_020",
        "SYS_05BTN_MNU_021",
        "SYS_05BTN_MNU_022",
        "SYS_05BTN_MNU_023",
        "SYS_05BTN_END_020",
        "SYS_05BTN_ING_070",
        "SYS_05BTN_ING_010",
    ]
    entry_present = all(k in loc_map for k in needed_keys)
    ja_match = all(loc_map[k]["ja"] == LOCALIZED_JA[k] for k in LOCALIZED_JA)
    checks.append(check("localization_entry_count", loc_doc.get("entryCount") == 172, loc_doc.get("entryCount")))
    checks.append(check("localization_needed_keys_present", entry_present))
    checks.append(check("localization_ja_vector_values", ja_match))
    checks.append(
        check(
            "localization_mnu022_ja_differs_from_descriptor_fallback",
            loc_map["SYS_05BTN_MNU_022"]["ja"] != DESCRIPTORS[1]["fallback"],
            loc_map["SYS_05BTN_MNU_022"]["ja"],
        )
    )
    localization = {
        "path": str(loc_path.relative_to(repo_root)).replace("\\", "/"),
        "entryCount": loc_doc.get("entryCount"),
        "entries": {k: {"ja": loc_map[k]["ja"], "en": loc_map[k]["en"]} for k in needed_keys},
        "descriptor_mnu022_fallback": DESCRIPTORS[1]["fallback"],
    }

    # Event command schema
    schema_path = repo_root / "analysis/gameplay/event_command_schema.json"
    schema_doc = _read_json(schema_path)
    cmd_names = [
        "BCS_ChobiCommand_ShowGrowthScreen",
        "BCS_ChobiCommand_ShowGrowthScreenLeftOnly",
        "BCS_ChobiCommand_ShowLevelUp",
        "BCS_ChobiCommand_ShowOverkillBonus",
        "BCS_ChobiCommand_HideOverkillBonus",
    ]
    command_classes = {}
    for name in cmd_names:
        rec = schema_doc["classes"].get(name)
        if rec is None:
            checks.append(check(f"schema_class_{name}", False, "missing"))
            continue
        command_classes[name] = {
            "super_type": rec.get("super_type"),
            "own_property_count": rec.get("own_property_count"),
            "total_property_count": rec.get("total_property_count"),
            "properties": rec.get("properties"),
        }
    checks.append(check("schema_show_growth_super", command_classes["BCS_ChobiCommand_ShowGrowthScreen"]["super_type"] == "BCS_ChobiCommand"))
    checks.append(
        check(
            "schema_leftonly_inherits_show_growth",
            command_classes["BCS_ChobiCommand_ShowGrowthScreenLeftOnly"]["super_type"] == "BCS_ChobiCommand_ShowGrowthScreen"
            and command_classes["BCS_ChobiCommand_ShowGrowthScreenLeftOnly"]["own_property_count"] == 0,
        )
    )
    checks.append(
        check(
            "schema_retry_text_property",
            any(p["name"] == "RetryText" and p["type"]["kind"] == "TextProperty" for p in command_classes["BCS_ChobiCommand_ShowGrowthScreen"]["properties"]),
        )
    )
    checks.append(
        check(
            "schema_overkill_text_property",
            any(p["name"] == "Text" and p["type"]["kind"] == "TextProperty" for p in command_classes["BCS_ChobiCommand_ShowOverkillBonus"]["properties"]),
        )
    )

    # Event scripts
    scripts_path = repo_root / "analysis/gameplay/event_scripts_decoded.json"
    scripts_doc = _read_json(scripts_path)
    assets_by_name = {a["asset_path"].split("/")[-1]: a for a in scripts_doc["assets"]}
    target_assets = [
        "CS_Battle_Win",
        "CS_Battle_Draw",
        "CS_Battle_Lose",
        "CS_EVENT_010_00",
        "CS_EVENT_100_00",
        "CS_EVENT_110_00",
        "CS_EVENT_CHALLENGE_100_00",
        "CS_EVENT_END03_00",
        "CS_EVENT_END05_00",
        "CS_EVENT_END06_00",
        "CS_EVENT_END07_01",
        "CS_EVENT_END08_00",
        "CS_EVENT_END09_00",
        "CS_EVENT_END10_00",
    ]
    wanted_command_tokens = ["AddCoinBattleWin", "HideCoinUI", "OverkillBonus", "ShowLevelUp", "ShowGrowthScreen"]
    event_commands = {}
    for name in target_assets:
        asset = assets_by_name.get(name)
        if asset is None:
            checks.append(check(f"event_asset_{name}", False, "missing"))
            continue
        commands = []
        exports_by_idx = {e.get("export_index"): e for e in asset.get("exports", [])}
        for exec_idx, (export_idx, export_name) in enumerate(
            zip(asset.get("execution_order_export_indices", []), asset.get("execution_order_names", []))
        ):
            if not any(tok in export_name for tok in wanted_command_tokens):
                continue
            exp = exports_by_idx.get(export_idx) or {}
            props = {}
            for prop in exp.get("properties", []):
                val = prop.get("value")
                if isinstance(val, dict) and val.get("history_type") == "StringTableEntry":
                    props[prop["name"]] = {
                        "history_type": "StringTableEntry",
                        "table_id": val.get("table_id"),
                        "key": val.get("key"),
                    }
                else:
                    props[prop["name"]] = val
            commands.append(
                {
                    "execution_index": exec_idx,
                    "export_index": export_idx,
                    "export_name": export_name,
                    "class_name": exp.get("class_name"),
                    "properties": props,
                }
            )
        event_commands[name] = {"asset_path": asset["asset_path"], "commands": commands}

    def cmd(asset, exec_idx):
        return next((c for c in event_commands[asset]["commands"] if c["execution_index"] == exec_idx), None)

    win26 = cmd("CS_Battle_Win", 26)
    win53 = cmd("CS_Battle_Win", 53)
    win54 = cmd("CS_Battle_Win", 54)
    win60 = cmd("CS_Battle_Win", 60)
    checks.append(
        check(
            "battle_win_flow",
            bool(win26 and "AddCoinBattleWin" in win26["export_name"])
            and bool(win53 and "HideCoinUI" in win53["export_name"])
            and bool(win54 and win54["class_name"] == "BCS_ChobiCommand_HideOverkillBonus")
            and bool(win60 and win60["class_name"] == "BCS_ChobiCommand_ShowLevelUp"),
        )
    )
    draw26 = cmd("CS_Battle_Draw", 26)
    draw30 = cmd("CS_Battle_Draw", 30)
    checks.append(
        check(
            "battle_draw_flow",
            bool(draw26 and "AddCoinBattleWin" in draw26["export_name"])
            and bool(draw30 and "HideCoinUI" in draw30["export_name"]),
        )
    )
    checks.append(check("battle_lose_no_result_commands", event_commands["CS_Battle_Lose"]["commands"] == []))
    ev100_40 = cmd("CS_EVENT_100_00", 40)
    checks.append(
        check(
            "event100_show_growth_retrytext",
            bool(
                ev100_40
                and ev100_40["class_name"] == "BCS_ChobiCommand_ShowGrowthScreen"
                and ev100_40["properties"].get("RetryText", {}).get("key") == "SYS_05BTN_END_020"
            ),
            ev100_40,
        )
    )
    ev110_39 = cmd("CS_EVENT_110_00", 39)
    ev110_40 = cmd("CS_EVENT_110_00", 40)
    checks.append(
        check(
            "event110_overkill_text_and_coin",
            bool(
                ev110_39
                and ev110_39["class_name"] == "BCS_ChobiCommand_ShowOverkillBonus"
                and ev110_39["properties"].get("Text", {}).get("key") == "SYS_05BTN_ING_070"
                and ev110_40
                and "AddCoinBattleWin" in ev110_40["export_name"]
            ),
        )
    )
    checks.append(
        check(
            "event_challenge_leftonly",
            bool(cmd("CS_EVENT_CHALLENGE_100_00", 74) and cmd("CS_EVENT_CHALLENGE_100_00", 74)["class_name"] == "BCS_ChobiCommand_ShowGrowthScreenLeftOnly"),
        )
    )
    checks.append(
        check(
            "event_end10_leftonly",
            bool(cmd("CS_EVENT_END10_00", 105) and cmd("CS_EVENT_END10_00", 105)["class_name"] == "BCS_ChobiCommand_ShowGrowthScreenLeftOnly"),
        )
    )
    end_growth_assets = {
        "CS_EVENT_END03_00": 77,
        "CS_EVENT_END05_00": 41,
        "CS_EVENT_END06_00": 57,
        "CS_EVENT_END07_01": 86,
        "CS_EVENT_END08_00": 76,
        "CS_EVENT_END09_00": 87,
    }
    end_growth_ok = True
    for aname, idx in end_growth_assets.items():
        c = cmd(aname, idx)
        if not (
            c
            and c["class_name"] == "BCS_ChobiCommand_ShowGrowthScreen"
            and c["properties"].get("RetryText", {}).get("key") == "SYS_05BTN_END_020"
        ):
            end_growth_ok = False
    checks.append(check("event_end_growth_screens_retrytext", end_growth_ok))

    event_section = {
        "event_scripts_path": str(scripts_path.relative_to(repo_root)).replace("\\", "/"),
        "asset_count": scripts_doc.get("counts", {}).get("assets"),
        "export_total": scripts_doc.get("counts", {}).get("exports_total"),
        "assets": event_commands,
    }

    # UI widget assets
    ui_base = repo_root / "analysis/ui/layouts/widgets/Bacchus/Art/UI"
    ui_rel_paths = {
        "WB_GameOver": "GameOver/WB_GameOver.json",
        "WB_GameOver_Gauge": "GameOver/WB_GameOver_Gauge.json",
        "WB_GameOver_StatusUp": "GameOver/WB_GameOver_StatusUp.json",
        "WB_LevelUpOk": "GameOver/WB_LevelUpOk.json",
        "WB_OverkillBonus": "MainGame/WB_OverkillBonus.json",
        "WB_MainGame_DrinkDeckBonus": "MainGame/WB_MainGame_DrinkDeckBonus.json",
    }
    ui = {}
    for name, rel in ui_rel_paths.items():
        p = ui_base / rel
        d = _read_json(p)
        wb = d.get("widget_blueprint", {})
        texts = []
        for t in d.get("texts", []):
            texts.append(
                {
                    "location": t.get("location"),
                    "history_type": t.get("history_type"),
                    "text": t.get("text"),
                    "key": t.get("key"),
                    "table": t.get("table"),
                }
            )
        ui[name] = {
            "path": str(p.relative_to(repo_root)).replace("\\", "/"),
            "class_hierarchy": d.get("class_hierarchy"),
            "parent_class": wb.get("parent_class"),
            "counts": d.get("counts"),
            "root_widget": d.get("root_widget"),
            "widget_names": [w.get("name") for w in d.get("widgets", [])],
            "animation_names": [a.get("name") for a in d.get("animations", [])],
            "defaults": wb.get("defaults"),
            "extra_properties": wb.get("extra_properties"),
            "b_class_requires_native_tick": wb.get("b_class_requires_native_tick"),
            "widget_tree_is_empty": wb.get("widget_tree_is_empty"),
            "dynamic_binding_objects": wb.get("dynamic_binding_objects"),
            "texts": texts,
        }

    go = ui["WB_GameOver"]
    checks.append(
        check(
            "wb_gameover_metadata",
            go["parent_class"] == "BCS_GrowthScreenWidget"
            and go["counts"]["exports"] == 62
            and go["counts"]["widgets"] == 7
            and go["counts"]["animations"] == 2
            and go["defaults"].get("bPlayFadeIn") is True
            and go["defaults"].get("LevelUpOkWidgetClass", {}).get("name") == "WB_LevelUpOk_C"
            and go["root_widget"] == "CanvasPanel_19",
        )
    )
    bindings = []
    for obj in go["dynamic_binding_objects"] or []:
        bindings.extend(obj.get("properties", {}).get("ComponentDelegateBindings", []))
    checks.append(
        check(
            "wb_gameover_skip_binding",
            any(
                b.get("ComponentPropertyName") == "SkipButton"
                and b.get("DelegatePropertyName") == "OnSkipRequested"
                and "BCS_OnSkipRequested" in b.get("FunctionNameToBind", "")
                for b in bindings
            ),
            bindings,
        )
    )
    gauge = ui["WB_GameOver_Gauge"]
    gauge_text_by_widget = {}
    for t in gauge["texts"]:
        loc = t.get("location") or ""
        leaf = loc.split("/")[-1].replace(".Text", "")
        gauge_text_by_widget[leaf] = t.get("text") if t.get("history_type") == "Base" else t.get("key")
    checks.append(
        check(
            "wb_gameover_gauge_metadata",
            gauge["counts"]["exports"] == 62
            and gauge["counts"]["widgets"] == 19
            and gauge["counts"]["texts"] == 7
            and gauge["animation_names"] == ["LevelUp_INST"]
            and gauge["defaults"].get("LevelUp Satus Data", {}).get("name") == "DT_PlayerLevelStatus"
            and gauge_text_by_widget.get("Text_CurrentXP") == "50"
            and gauge_text_by_widget.get("TextBlock") == " / "
            and gauge_text_by_widget.get("Text_NextXP") == "100"
            and "ProgressBar" in gauge["widget_names"]
            and "HelpButton" in gauge["widget_names"],
            gauge_text_by_widget,
        )
    )
    statusup = ui["WB_GameOver_StatusUp"]
    checks.append(
        check(
            "wb_gameover_statusup_metadata",
            statusup["counts"]["exports"] == 35
            and statusup["counts"]["widgets"] == 9
            and statusup["counts"]["texts"] == 3
            and statusup["animation_names"] == ["FadeIn_INST"]
            and statusup["defaults"].get("Category Text") == "最大酔い度",
        )
    )
    levelupok = ui["WB_LevelUpOk"]
    checks.append(
        check(
            "wb_levelupok_metadata",
            levelupok["parent_class"] == "BCS_TutorialDialogWidget"
            and levelupok["counts"]["exports"] == 8
            and levelupok["counts"]["widgets"] == 3
            and levelupok["defaults"].get("HelpNavKind") == "EBCS_HelpKind::Level"
            and levelupok["widget_names"] == ["Root", "OkButton", "HelpNav"],
        )
    )
    ok = ui["WB_OverkillBonus"]
    ok_defaults = ok["defaults"] or {}
    checks.append(
        check(
            "wb_overkill_metadata",
            ok["parent_class"] == "BCS_OverkillBonusWidget"
            and ok["counts"]["exports"] == 3
            and ok["counts"]["widgets"] == 0
            and ok["counts"]["texts"] == 0
            and ok["counts"]["animations"] == 0
            and ok["root_widget"] is None
            and ok["widget_tree_is_empty"] is True
            and ok["b_class_requires_native_tick"] is True
            and ok_defaults.get("BandBrush", {}).get("ImageSize") == {"x": 430.0, "y": 34.0}
            and ok_defaults.get("BandBrush", {}).get("ResourceObject", {}).get("name") == "Bacchus_GUI_01_DaialogueBASE-02_Fam_Obi"
            and ok_defaults.get("TextFont", {}).get("FontObject", {}).get("name") == "Font_Heading"
            and ok_defaults.get("TextFont", {}).get("TypefaceFontName") == "Default"
            and ok_defaults.get("TextFont", {}).get("Size") == 20.0
            and ok_defaults.get("BandPosition") == {"x": 36.0, "y": 290.0}
            and ok_defaults.get("BandSize") == {"x": 430.0, "y": 34.0},
            ok_defaults,
        )
    )
    ddb = ui["WB_MainGame_DrinkDeckBonus"]
    ddb_text_by_widget = {}
    for t in ddb["texts"]:
        loc = t.get("location") or ""
        leaf = loc.split("/")[-1].replace(".Text", "")
        ddb_text_by_widget[leaf] = t.get("text") if t.get("history_type") == "Base" else t.get("key")
    checks.append(
        check(
            "wb_drinkdeckbonus_metadata",
            ddb["counts"]["exports"] == 72
            and ddb["counts"]["widgets"] == 23
            and ddb["counts"]["animations"] == 2
            and ddb_text_by_widget.get("Text_Heading") == "SYS_05BTN_ING_010"
            and ddb_text_by_widget.get("TextBlock_CoinBonus") == "+28",
            ddb_text_by_widget,
        )
    )

    return {
        "status": "verified" if not failures else "failed",
        "checks": checks,
        "failures": failures,
        "level_table": level_table,
        "localization": localization,
        "command_classes": command_classes,
        "event_scripts": event_section,
        "ui_assets": ui,
    }


# ---------------------------------------------------------------------------
# Artifact assembly
# ---------------------------------------------------------------------------


def build_artifact(exe_path: Path, repo_root: Path = REPO_ROOT) -> dict:
    model = run_model_self_tests()
    if model["failed"]:
        raise RuntimeError(f"model self-tests failed: {model['failures'][:3]}")
    binary = verify_binary(exe_path)
    repo_x = crosscheck_repo(repo_root)
    if repo_x["failures"]:
        raise RuntimeError(f"repo cross-checks failed: {repo_x['failures'][:3]}")
    vectors = build_vectors()

    functions_public = [
        {"name": f["name"], "va": f["va"], "entry16": f["entry16"], "role": f["role"]}
        for f in binary["functions"]
    ]

    artifact = {
        "schema": "dgps4.rev.p07_agent56_verify/1",
        "agent": 56,
        "task": "p07",
        "role": "helper",
        "scope": [
            "U04 MakeLevelUpParamDiff/GetLevelParams/GetLevelUpParamDiff",
            "U16 BCS_GrowthScreenWidget retry/level-up/result native flow",
            "BCS_NumberDisplayLibrary::MakeSignedNumberText",
            "BCS_OverkillBonusWidget native layout/show/hide/tick",
            "read-only result-screen EventScript and UI asset cross-checks",
        ],
        "provenance": {
            "binary_name": exe_path.name,
            "binary_size": EXE_SIZE,
            "binary_sha256": EXE_SHA256,
            "image_base": hex(IMAGE_BASE),
            "sha256_verified": True,
            "schema58_source": {
                "ref": "origin/agent-13/p58",
                "commit": "483f654031c43e15f09195fca5950dd19c489062",
                "path": "analysis/gameplay/dataasset_schema.json",
            },
            "p42_dossier_source": {
                "ref": "origin/agent-26/p42",
                "commit": "a774b9d3da2980348c61d77ff65bda9c4fbae887",
                "path": "docs/rev/scoring_dossier.md",
            },
            "model_test_count": model["passed"],
            "repo_crosscheck_count": len(repo_x["checks"]),
            "scope_note": (
                "Static binary evidence only for exe claims; UI/EventScript/level-table/localization "
                "cross-checks are read-only repo-derived evidence. No live runtime capture was done."
            ),
        },
        "functions": functions_public,
        "literals": [
            {
                "name": l["name"],
                "va": l["va"],
                "value": l["value"],
                "utf16le_hex": l["utf16le_hex"],
            }
            for l in binary["literals"]
        ],
        "binary_instruction_patterns": binary["instruction_patterns"],
        "u04": {
            "status": "resolved",
            "core_builder": "0x144e03c10",
            "wrappers": {
                "MakeLevelParamsFromRow": "0x144e03bd0 sets r9d=0 (changed_only=false), calls 0x144e03c10(out,row,row,0)",
                "MakeLevelUpParamDiff": "0x144e03bf0 sets r9b=1 (changed_only=true), calls 0x144e03c10(out,oldRow,newRow,1)",
                "GetLevelParams": "0x144e0b060 looks up one row; missing -> empty TArray; else MakeLevelParamsFromRow",
                "GetLevelUpParamDiff": "0x144e0b1c0 looks up old+new rows; either missing -> empty TArray; else MakeLevelUpParamDiff",
            },
            "descriptor_table": binary["descriptor_table"],
            "element_layout": [
                {"offset": "0x00", "field": "ParameterName", "type": "FString", "size": 0x10, "semantics": "assigned from descriptor fallback TCHAR* via 0x14115f9e0; non-localized JP fallback label"},
                {"offset": "0x10", "field": "DisplayName", "type": "FText", "size": 0x10, "semantics": "localized FText lookup in namespace DA_LocalizeTextData_UI by descriptor key; fallback TCHAR* if lookup fails"},
                {"offset": "0x20", "field": "OldValue", "type": "int32", "size": 4},
                {"offset": "0x24", "field": "NewValue", "type": "int32", "size": 4},
            ],
            "element_size": "0x28",
            "excluded_level_row_fields": ["XPToThisLevel", "XPToThisLevelHard", "SoulCapacity", "SoulVariety"],
            "schema58": {
                "name": "BCS_LevelUpParamDiff",
                "own_property_count": 4,
                "property_count_including_super": 4,
                "properties": [
                    {"index": 0, "name": "ParameterName", "type": "StrProperty"},
                    {"index": 1, "name": "DisplayName", "type": "TextProperty"},
                    {"index": 2, "name": "OldValue", "type": "IntProperty"},
                    {"index": 3, "name": "NewValue", "type": "IntProperty"},
                ],
            },
            "pseudocode": (
                "for desc in DESCRIPTORS: old=*(int32*)(oldRow+desc.row_offset); "
                "new=*(int32*)(newRow+desc.row_offset); if changed_only and old==new: continue; "
                "ParameterName=desc.fallback; DisplayName=Localize(DA_LocalizeTextData_UI,desc.key) or desc.fallback; "
                "OldValue=old; NewValue=new"
            ),
            "vectors": vectors["u04"],
        },
        "signed_number_text": {
            "status": "resolved_except_asnumber_culture_for_large_abs",
            "ufunction": "BCS_NumberDisplayLibrary::MakeSignedNumberText",
            "helper": "0x144e57270",
            "exec_thunk": "0x144d24680",
            "algorithm": (
                "value32 -> signText = value<0 ? '-' : '+'; prefixText = useSpaceFormat ? ' ' : ''; "
                "abs64 = value<0 ? -int64(value) : int64(value); number = FText::AsNumber(abs64,nullptr,default culture); "
                "return FText::Format('{0}{1}{2}', signText, prefixText, number)"
            ),
            "format_argument_order": {"0": "sign", "1": "space_prefix", "2": "abs_number"},
            "int32_min": {"value": -2147483648, "abs64": 2147483648, "sign": "-"},
            "zero_sign": "+",
            "vectors": vectors["signed_number_text"]["vectors"],
            "verified_scope": vectors["signed_number_text"]["verified_scope"],
        },
        "u16": {
            "status": "resolved_core_with_runtime_blockers",
            "class": "BCS_GrowthScreenWidget",
            "property_offsets": {
                "bLevelUpOnly": "0x328",
                "RetryButtonTextOverride": "0x330 (FText, flags/dword at 0x338)",
                "bHideRetryButton": "0x340",
                "bChallengeChoiceOnly": "0x341",
                "LevelUpOkWidgetClass": "0x348",
                "OnGrowthFinished_delegate": "0x350 (cleared by 0x14118e5b0 in NotifyGrowthFinished)",
                "dynamic_delegate_entries": "0x380 (entry stride 0x10, count at 0x388)",
                "notified_guard": "0x390",
            },
            "ufunctions": {
                "GetRetryOpenLevelOptions": {"exec": "0x144d208e0", "helper": "0x144e65a70"},
                "HandleLevelHelpClosed": {"exec": "0x144d226d0", "helper": None},
                "IsLevelUpOnly": {"exec": "0x144d23aa0", "reads": "[this+0x328]"},
                "NotifyGrowthFinished": {"exec": "0x144d24c40", "helper": "0x144e65e80"},
                "ResolveRetryButtonText": {"exec": "0x144d274e0", "helper": "0x144e65ec0"},
                "SetupChallengeGameOver": {"exec": "0x144d29d10", "helper": "0x144e65fd0"},
            },
            "resolve_retry_button_text": {
                "priority": [
                    "if byte [this+0x340] != 0 (bHideRetryButton): return static empty FText from 0x1411ffe80 (0x1488121d0)",
                    "else if FText at [this+0x330] is non-empty (0x141205d30 false): return override",
                    "else: return default FText argument",
                ],
                "vectors": vectors["u16"]["resolve_retry_button_text"],
            },
            "is_level_up_only": {
                "source": "byte [this+0x328]",
                "setter": "0x144e65f50 writes byte [this+0x328]",
                "ShowLevelUp_sets": 1,
                "ShowGrowthScreen_sets": 0,
                "vectors": vectors["u16"]["is_level_up_only"],
            },
            "get_retry_open_level_options": {
                "decision_order": [
                    "no GI (0x143d87310 null) or no subsystem (0x144da8e20 null) -> 'From=NewGame?'",
                    "ChallengeCheck(sub) true -> empty FString",
                    "byte [sub+0x1b7] != 0 -> 'From=Continue?'",
                    "byte [sub+0x1d4] != 0 or byte [sub+0x1b5] != 0 -> empty FString",
                    "else -> 'From=NewGame?'",
                ],
                "challenge_check": "0x144e0c370 returns 1 iff DemoBuild()==0 (0x144480680) and byte [sub+0x3f0]==1",
                "vectors": vectors["u16"]["get_retry_open_level_options"],
            },
            "setup_challenge_game_over": {
                "flow": (
                    "resolve GI/subsystem; if ChallengeCheck(sub) true: set byte [this+0x341]=1; "
                    "if 0x144e106f0(sub) true call 0x144e06a20(sub); return [this+0x341]; "
                    "otherwise leave flag unchanged and return false"
                ),
                "vectors": vectors["u16"]["setup_challenge_game_over"],
            },
            "notify_growth_finished": {
                "flow": (
                    "if byte [this+0x390] != 0 return immediately (idempotent guard); "
                    "else set [this+0x390]=1; clear primary delegate at +0x350 (0x14118e5b0); "
                    "copy dynamic entries (+0x380,count +0x388), for each non-null entry resolve callback and call vtable+0x250; "
                    "clear array via 0x141486b20"
                ),
                "vectors": vectors["u16"]["notify_growth_finished"],
            },
            "apply_game_over_growth": {
                "helper": "0x144e05ce0",
                "flow": (
                    "if byte [this+0x1b8] && [this+0x1b6] && ptr [this+0x1c8] && class flags allow and ptr [this+0x3d8]: "
                    "copy 0x100 bytes [1c8+0x280] -> [3d8+0x280] via 0x144e04cb0; "
                    "else if [this+0x3d8]: reset [3d8+0x280] via 0x144e04bc0 with zeroed 0x100-byte struct; "
                    "set byte [this+0x41c]=1; return zeroed 0x38-byte status with +0x2c=0x80, +0x30=-1"
                ),
                "vectors": vectors["u16"]["apply_game_over_growth"],
            },
            "show_level_up_exec": {
                "va": "0x144d890b0",
                "flow": (
                    "resolve BCS_GrowthScreenWidget class 0x144cffb60; find/create widget via 0x144d61c90; "
                    "set command active-widget slot [param_1+0x14]; SetLevelUpOnly(widget,1); "
                    "bind OnGrowthFinished on widget+0x350 via 0x144485b40(..., FUN_144d89400) and store handle [param_1+0x17]; "
                    "call 0x144d563d0(param_1,[param_1+0x9c]); set [+0x141]=1; show via 0x144d61bc0(widget,'ShowLevelUp' FName 0x1479395f8); "
                    "[+0x141]=0; cancellation byte [+0x145] removes widget via 0x144d61fe0 and clears slot; "
                    "success byte [+0x146] calls 0x144d88b00 and returns 1"
                ),
            },
            "show_growth_screen_exec": {
                "va": "0x144d86f30",
                "flow": (
                    "call cleanup helper 0x144d86ea0 for old widget at command+0xa8; clear command+0xb1; "
                    "resolve BCS_GrowthScreenWidget class 0x144cffb60; find/create widget via 0x144d61c90; "
                    "store command active-widget slot [param_1+0x15]; SetLevelUpOnly(widget,0); "
                    "SetRetryButtonTextOverride(widget, command+0x13 FText RetryText at 0x98); "
                    "call vtable+0x2e8(param_1,widget); call 0x144d563d0(param_1,0); set command+0x16=1; "
                    "show via 0x144d61bc0(widget,'ShowGrowthScreen' FName 0x147939418); command+0x16=0; "
                    "if command+0xb1 !=0: remove widget via 0x144d61fe0, clear active-widget slot and +0xb1, return 1; "
                    "if show failed: remove/release widget and return 0; on success clear subsystem transient widget if present via 0x142f072e0"
                ),
            },
        },
        "overkill_widget": {
            "status": "resolved_core_static_runtime_unverified",
            "class": "BCS_OverkillBonusWidget",
            "vtable": "0x147917ac0",
            "ctor": "0x144d0f480",
            "schema58_properties": [
                "BandBrush (SlateBrush)",
                "TextFont (SlateFontInfo)",
                "TextColor (LinearColor)",
                "BandPosition (Vector2D)",
                "BandSize (Vector2D)",
                "SlideInDuration (float)",
                "SlideInOffsetX (float)",
                "FadeOutDuration (float)",
                "BonusText (ObjectProperty)",
            ],
            "defaults": {
                "BandBrush_offset": "0x330",
                "TextFont_offset": "0x3e0 (initialized by 0x141621de0)",
                "TextColor_offset": "0x440 (ctor copies 16 bytes from rdata 0x14690c580; bytes are two pointer-like values 0x14107db00/0x14107dc40; numeric CDO color not claimed here)",
                "BandPosition_offset": "0x450",
                "BandPosition_ctor_doubles": [24.0, 200.0],
                "BandSize_offset": "0x460",
                "BandSize_ctor_doubles": [300.0, 40.0],
                "SlideInDuration": {"offset": "0x470", "float": 0.15, "bits": "0x3e19999a"},
                "SlideInOffsetX": {"offset": "0x474", "float": -120.0, "bits": "0xc2f00000"},
                "FadeOutDuration": {"offset": "0x478", "float": 0.2, "bits": "0x3e4ccccd"},
                "BonusText": {"offset": "0x480", "initial": None},
                "elapsed_offset": "0x488 (dword, zeroed)",
                "saved_opacity_offset": "0x48c (zeroed with qword +0x488)",
                "saved_translation_offset": "0x490 (ctor copies 16 bytes from rdata 0x147ded190 = two pointer-like values 0x147367d60/0x1460a6c70; runtime overwritten by hide helper, not a numeric default claim)",
                "state_word_offset": "0x4a0 (low byte slide-in active, high byte fade-out active; ctor writes 0)",
            },
            "schema58_cdo_observed": {
                "asset": "WB_OverkillBonus",
                "empty_widget_tree": True,
                "b_class_requires_native_tick": True,
                "BandBrush.ImageSize": [430.0, 34.0],
                "BandBrush.ResourceObject": "Bacchus_GUI_01_DaialogueBASE-02_Fam_Obi",
                "TextFont": {"FontObject": "Font_Heading", "TypefaceFontName": "Default", "Size": 20.0},
                "BandPosition": [36.0, 290.0],
                "BandSize": [430.0, 34.0],
            },
            "vtable_slots": {
                "+0x2b0": "0x143ddd170 (visibility)",
                "+0x2c0": "0x143d9abc0 (finish/remove)",
                "+0x300": "0x143dcdad0 (SetBrush on Image)",
                "+0x340": "0x144e75a80 (OnPaint/native widget-tree builder)",
                "+0x350": "0x143dcf130 (SetText on UTextBlock)",
                "+0x360": "0x144e76130 (Tick)",
                "+0x4d0": "0x144d14830 (destructor variant)",
                "+0x510": "0x144d14824 (destructor variant)",
            },
            "native_children": {
                "condition": "OnPaint 0x144e75a80 builds children only if WidgetTree [this+0x58] root [tree+0x30] is null; otherwise resolves existing 'OverkillText'",
                "names_and_fname_vas": {
                    "OverkillRoot": "0x14793f550",
                    "OverkillBand": "0x14793f570",
                    "OverkillBackground": "0x14793f590",
                    "OverkillText": "0x14793f5b8",
                },
                "bindings": (
                    "OverkillBackground gets BandBrush via vtable+0x300; band slot position/size from +0x450/+0x460; "
                    "OverkillText stored at +0x480, gets TextFont from +0x3e0 and TextColor from +0x440 via 0x143d9cfe0/0x143d9ccc0; "
                    "OverkillText added to OverkillBand and shown"
                ),
            },
            "state_machine": {
                "show_start_0x144e762c0": "word[+0x4a0]=0x0001, elapsed[+0x488]=0, opacity=0, translation=(SlideInOffsetX,0)",
                "hide_0x144e76320": "word[+0x4a0]=0x0100, elapsed=0, save current opacity to +0x48c, save render translation to +0x490; if FadeOutDuration<=0: call vtable+0x2c0 and clear +0x4a1 immediately",
                "tick_slide_in": "elapsed+=dt; alpha = SlideInDuration<=0 ? 1 : clamp(elapsed/SlideInDuration,0,1); opacity=alpha; translation=(SlideInOffsetX*(1-alpha),0); alpha>=1 clears slide flag",
                "tick_fade_out": "elapsed+=dt; progress=clamp(elapsed/FadeOutDuration,0,1); opacity=saved_opacity*(1-progress); translation=((SlideInOffsetX-saved_x)*progress+saved_x, saved_y*(1-progress)); progress>=1 clears fade flag and calls vtable+0x2c0",
                "set_text_0x144e76380": "if UTextBlock ptr [this+0x480] nonnull call its vtable+0x350 SetText(FText)",
                "show_exec_0x144d8a290": "find existing widget; if existing and fade-out active (+0x4a1) restart slide-in via 0x144e762c0; always set Text; newly created widget: show + start slide-in + set Text",
                "hide_exec_0x144d8a200": "find widget and call 0x144e76320",
            },
            "vectors": vectors["overkill"],
        },
        "result_screen_flow": {
            "status": "asset_and_script_flow_crosschecked_blueprint_bytecode_not_redecoded_here",
            "event_flow": {
                "CS_Battle_Win": "exec order 26 AddCoinBattleWin -> 53 HideCoinUI -> 54 HideOverkillBonus -> 60 ShowLevelUp",
                "CS_Battle_Draw": "exec order 26 AddCoinBattleWin -> 30 HideCoinUI",
                "CS_Battle_Lose": "no decoded result commands",
                "CS_EVENT_010_00": "exec order 8 AddCoinBattleWin -> 20 HideCoinUI -> 21 HideOverkillBonus -> 41 HideCoinUI -> 44 ShowLevelUp",
                "CS_EVENT_110_00": "exec order 39 ShowOverkillBonus (Text=StringTableEntry SYS_05BTN_ING_070) -> 40 AddCoinBattleWin",
                "CS_EVENT_100_00": "exec order 40 ShowGrowthScreen (RetryText=StringTableEntry SYS_05BTN_END_020)",
                "CS_EVENT_CHALLENGE_100_00": "exec order 74 ShowGrowthScreenLeftOnly",
                "CS_EVENT_END03_00/END05_00/END06_00/END07_01/END08_00/END09_00": "ShowGrowthScreen with RetryText=StringTableEntry SYS_05BTN_END_020",
                "CS_EVENT_END10_00": "exec order 105 ShowGrowthScreenLeftOnly",
            },
            "command_schema": repo_x["command_classes"],
            "event_scripts": repo_x["event_scripts"],
            "ui_assets": repo_x["ui_assets"],
            "composition_summary": [
                "WB_GameOver (parent BCS_GrowthScreenWidget) is the result/growth screen root: CanvasPanel_19 -> BK, Frame, VerticalBox_67 -> WB_GameOver_Gauge + VerticalBox_StatusUpRoot, and SkipButton bound to OnSkipRequested.",
                "WB_GameOver_Gauge drives XP/level display (DT_PlayerLevelStatus, ProgressBar, LevelUp_INST animation, HelpButton) and exposes OnFinishUpdate/OnLevelUp delegates; default text placeholders are 50 / ' / ' / 100 and LEVEL.",
                "WB_GameOver_StatusUp is a per-stat row template (Category Text default '最大酔い度'; placeholder XXXXXXXXX / 18 / 24) for the BCS_LevelUpParamDiff list built by U04.",
                "WB_LevelUpOk (parent BCS_TutorialDialogWidget) is the level-up-only OK dialog referenced by WB_GameOver.LevelUpOkWidgetClass, with HelpNavKind=EBCS_HelpKind::Level.",
                "WB_OverkillBonus has an empty widget tree by design; native BCS_OverkillBonusWidget::OnPaint 0x144e75a80 constructs OverkillRoot/Band/Background/Text at runtime.",
                "WB_MainGame_DrinkDeckBonus has TextBlock_CoinBonus CDO '+28' which is overwritten at runtime with MakeSignedNumberText(bonus) (signed text model above); Text_Heading key SYS_05BTN_ING_010.",
            ],
        },
        "corrections": [
            {
                "target": "origin/agent-26/p42:docs/rev/scoring_dossier.md",
                "claim": "GetLevelParams / GetLevelUpParamDiff described as an '8-property level param/diff struct' (H4/U04).",
                "correction": "BCS_LevelUpParamDiff has exactly 4 properties in schema58 and the executable descriptor table has exactly 4 entries: AlcoholMax(+0x10,key 020), TrickCount(+0x14,key 022), HandLimit(+0x18,key 023), LP(+0x1c,key 021). XPToThisLevel/XPToThisLevelHard/SoulCapacity/SoulVariety are not emitted.",
                "evidence": ["0x144e03c10", "0x14793c9e0 descriptor table (0x60 bytes)", "schema58@483f6540"],
            },
            {
                "target": "origin/agent-26/p42:docs/rev/scoring_dossier.md",
                "claim": "MakeSignedNumberText summary 'prefix + sign + abs(value)'.",
                "correction": "Output order is sign + prefix + abs(value): pattern {0}{1}{2} receives r8=sign (arg0), r9=prefix (arg1), stack=number (arg2) at 0x144e5731f..330. Examples: '+28'/'+ 28' and '-28'/'- 28'.",
                "evidence": ["0x144e57270", "0x144e5731f..0x144e57330", "literals 0x146925788/0x1469372b0/0x1469372b8/0x147120488"],
            },
            {
                "target": "agent-56 #p07 chat message 07:41:59Z",
                "claim": "ParameterName FString +0x0 'always empty'.",
                "correction": "Incorrect: 0x144e03c10 calls FString assignment 0x14115f9e0 on element+0x0 with descriptor fallback TCHAR* (*puVar9). The built ParameterName is the non-localized JP fallback label (e.g. '初期トリック使用可能数'). DisplayName (+0x10) is localized from DA_LocalizeTextData_UI when key lookup succeeds (e.g. ja SYS_05BTN_MNU_022='初期手札枚数').",
                "evidence": ["0x144e03c10", "0x14115f9e0", "schema58 BCS_LevelUpParamDiff", "DT/text DA_LocalizeTextData_UI entry SYS_05BTN_MNU_022"],
            },
            {
                "target": "general result-screen interpretation",
                "claim": "WB_OverkillBonus has 0 widgets/empty tree, therefore no UI.",
                "correction": "Empty tree is expected: native OnPaint 0x144e75a80 builds OverkillRoot/OverkillBand/OverkillBackground/OverkillText at runtime; CDO still supplies BandBrush texture 430x34, Font_Heading 20, BandPosition (36,290), BandSize (430,34).",
                "evidence": ["0x144e75a80", "0x14793f550..0x14793f5b8", "WB_OverkillBonus.json"],
            },
        ],
        "blockers": [
            {
                "id": "B1",
                "item": "FText::AsNumber default-culture/grouping behavior for |N| >= 1000 (including -2147483648 abs 2147483648)",
                "status": "runtime_unverified",
                "detail": "0x1411f23c0 receives options=nullptr and a zeroed/default culture pointer. The sign/prefix/64-bit-absolute/format-order logic is binary-resolved, but exact group separators/locale digits produced for large magnitudes cannot be confirmed statically from this slice.",
                "next_probe": "Run shipping build in ja and en, call/trigger MakeSignedNumberText on 1000, 1234567, -2147483648 or inspect FTextHistory_Number formatting path (vtable 0x146942cd8) with live culture; capture rendered text.",
            },
            {
                "id": "B2",
                "item": "Live result-screen values, overkill animation timing/rendering, option string consumers, save/autosave transitions",
                "status": "runtime_unverified",
                "detail": "All U16/Overkill/flow claims here are static disassembly + cooked JSON/EventScript evidence. No live gameplay capture or save mutation was performed on this helper slice (agent-24 owns runtime capture).",
                "next_probe": "Integrate agent-24 runtime capture: verify WB_GameOver gauge texts, status-up list from U04 diff, retry button label/visibility, From=Continue?/From=NewGame? map-open branch, and overkill slide/fade screenshots/audio timestamps.",
            },
            {
                "id": "B3",
                "item": "BCS_ChobiCommand_ShowGrowthScreenLeftOnly exec/body (CS_EVENT_CHALLENGE_100_00 idx 74, CS_EVENT_END10_00 idx 105)",
                "status": "not_decoded_in_this_slice",
                "detail": "Schema confirms it is a native subclass of BCS_ChobiCommand_ShowGrowthScreen with 0 own properties (inherits RetryText/ActiveWidget/etc.), but its own handler/exec thunk and left-only widget selection were not decompiled here.",
                "next_probe": "Locate its UFunction/exec thunk in native_functions/classes reflection records and Ghidra-decompile the handler; compare against 0x144d86f30 to isolate left-only behavior.",
            },
            {
                "id": "B4",
                "item": "Blueprint bytecode semantics for WB_GameOver / WB_GameOver_Gauge / WB_OverkillBonus / BP_ChobiCommand_AddCoinBattleWin_C / HideCoinUI_C",
                "status": "secondary_evidence_only",
                "detail": "This probe cross-checks cooked asset metadata/EventScript commands only. Bytecode behavior relies on peer artifacts (agent-4/p09, agent-26/p42, agent-46/p12-WB_Coin) and was not independently decompiled here.",
                "next_probe": "Cross-review peer bytecode dumps against this helper's native VA/offset evidence; run live capture (agent-24) to confirm resulting text/animation states.",
            },
        ],
        "verification": {
            "command": "python tools/rev/p07_agent56_probe.py --exe <shipping exe> --out analysis/rev/p07_agent56_verify.json",
            "model_self_tests": {"passed": model["passed"], "failed": model["failed"]},
            "binary_verification": {
                "status": binary["status"],
                "sha256": binary["sha256"],
                "size": binary["size"],
                "function_anchors_checked": binary["function_anchor_count"],
                "literals_checked": binary["literal_count"],
                "instruction_patterns_checked": binary["instruction_pattern_count"],
                "descriptor_entries_checked": binary["descriptor_table"]["count"],
            },
            "repo_crosscheck": {
                "status": repo_x["status"],
                "checks_passed": sum(1 for c in repo_x["checks"] if c["ok"]),
                "checks_total": len(repo_x["checks"]),
                "failures": repo_x["failures"],
            },
        },
    }
    return artifact


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--exe", type=Path, default=None, help="path to shipping executable (default: canonical cache path)")
    parser.add_argument("--out", type=Path, default=None, help="write deterministic verification JSON to this path")
    parser.add_argument("--self-test", action="store_true", help="run stdlib model tests only (no binary needed)")
    parser.add_argument("--repo-root", type=Path, default=REPO_ROOT)
    args = parser.parse_args(argv)

    if args.self_test:
        result = run_model_self_tests()
        print(f"model self-tests: passed={result['passed']} failed={result['failed']}")
        if result["failures"]:
            for f in result["failures"][:10]:
                print(f"  FAIL {f['test']}: {f['detail']}")
            return 1
        return 0

    exe = args.exe or DEFAULT_EXE
    if not exe.exists():
        print(f"ERROR: shipping exe not found at {exe}; pass --exe or use --self-test", file=sys.stderr)
        return 2

    try:
        artifact = build_artifact(exe, args.repo_root)
    except Exception as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1

    if args.out:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(json.dumps(artifact, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n")

    ver = artifact["verification"]
    print(
        "p07_agent56_probe: "
        f"model_tests={ver['model_self_tests']['passed']}/{ver['model_self_tests']['passed']} "
        f"binary={ver['binary_verification']['status']} "
        f"(anchors={ver['binary_verification']['function_anchors_checked']}, "
        f"literals={ver['binary_verification']['literals_checked']}, "
        f"patterns={ver['binary_verification']['instruction_patterns_checked']}, "
        f"descriptor_entries={ver['binary_verification']['descriptor_entries_checked']}) "
        f"repo_checks={ver['repo_crosscheck']['checks_passed']}/{ver['repo_crosscheck']['checks_total']}"
    )
    if args.out:
        print(f"wrote {args.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
