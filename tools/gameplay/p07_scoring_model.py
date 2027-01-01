#!/usr/bin/env python3
"""p07 reference model: recovered scoring, difficulty, rank and result-screen logic.

Pure-stdlib Python reference implementation of the native functions recovered
from the shipping Windows UE 5.8 build

    PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe
    sha256 9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082

Every function below maps 1:1 to a shipping-exe implementation VA documented in
analysis/gameplay/scoring_recovered.json and docs/gameplay/scoring_recovered.md.
Fidelity notes:
  * float32 operands are emulated with struct pack/unpack where the native code
    uses SSE single precision (movss/mulss/subss/addss/cvtss2si).
  * roundpd imm=1 is floor (x86 ROUND_DOWN), followed by clamp [0, INT_MAX] and
    cvttsd2si.  That is modelled by floor_clamp_i32().
  * int32 wrap/clamp points are modelled explicitly where the native code has
    them (AddCoin thunk clamps to int32 before the helper).
No values here are invented: behaviour that the exe does not settle is listed
in BLOCKERS and never silently guessed.
"""
from __future__ import annotations

import json
import math
import struct
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Sequence, Tuple

REPO_ROOT = Path(__file__).resolve().parents[2]
DATA_DIR = REPO_ROOT / "analysis" / "gameplay" / "extracted" / "data"

INT_MAX = 2147483647
INT_MIN = -2147483648

# Difficulty enum (EBCS_Difficulty): Normal=0, Hard=1
DIFFICULTY_NORMAL = 0
DIFFICULTY_HARD = 1

# ---------------------------------------------------------------------------
# Constants recovered from the shipping exe
# ---------------------------------------------------------------------------

# BCS_MainGameRuleDataAsset effective shipped values on DA_MainGameRule: real
# ctor body 0x144de7ff0 (thunk 0x144d0f1c0) writes the constructor defaults and
# the shipped asset serializes InitialAlcoholMax=14, HardModifiers (7 floats
# at rule+0x70..0x88, FamAlcoholMaxMultiplier=1.5) and GameLevelDatas (5 soft
# refs -> TArray ptr rule+0x118 / count rule+0x120).  Offset is the byte offset
# from the rule object start.
RULE_CDO_DEFAULTS: Dict[int, Any] = {
    0x70: 1.0,    # HardModifiers.SpecialDrinkRateMultiplier
    0x74: 1.0,    # HardModifiers.DrinkRerollCostMultiplier
    0x78: 1.0,    # HardModifiers.FamRuleChangeCostMultiplier
    0x7C: 1.0,    # HardModifiers.TrickUseCoinCostMultiplier
    0x80: 1.0,    # HardModifiers.SoulCostMultiplier
    0x84: 1.0,    # HardModifiers.XPMultiplier (used by GetEffectiveTotalXP when Hard)
    0x88: 1.5,    # HardModifiers.FamAlcoholMaxMultiplier (serialized 1.5; ctor 1.0)
    0xD8: 100,
    0xDC: 100,
    0xE0: 300,    # InitialCoins
    0xE4: 999,    # MaxCoins
    0xE8: 20,     # HandDiscardCoinPerCard
    0xEC: 10,     # OverkillAlcoholMargin
    0xF0: 5,      # OverkillCoinPerAlcohol
    0xF4: 14,     # InitialAlcoholMax (ctor 10, shipped DA_MainGameRule serializes 14)
    0xF8: 99,     # MaxAlcoholMax
    0x110: 3,
    0x120: 5,     # GameLevelDatas.Num() (serialized 5; TArray ptr at +0x118)
    0x180: 0,     # MaxPlayerLevelOverride (values < 1 ignored)
    0x184: 10,
    0x188: 50,
    0x18C: 50,
    0x190: 60,
    0x1B8: 0.5,
    0x1BC: 1.0,
    0x1F8: 3,
    0x1FC: 1,
    0x200: 5,
    0x204: 5,
    0x208: 3,
    0x20C: 0.3,
    0x230: 0.5,
    0x248: 10,
    0x24C: 0.5,
    0x250: 0.05,
    0x254: 5,
    0x2B0: 3,
    0x2B4: 3,
}

# BCS_DifficultyModifiers layout (p58 schema) and HardModifiers CDO defaults.
# The struct starts at rule+0x40; its 7 float fields are written 1.0f by the
# MainGameRule ctor at rule+0x70..0x88 and the static default block 0x14874f600
# holds 3 empty TArrays + 7 x 1.0f.  HardModifiers.XPMultiplier is therefore
# rule+0x84 (the field read by GetEffectiveTotalXP when difficulty==Hard).
MODIFIER_FLOAT_OFFSETS: Dict[str, int] = {
    "SpecialDrinkRateMultiplier": 0x30,
    "DrinkRerollCostMultiplier": 0x34,
    "FamRuleChangeCostMultiplier": 0x38,
    "TrickUseCoinCostMultiplier": 0x3C,
    "SoulCostMultiplier": 0x40,
    "XPMultiplier": 0x44,
    "FamAlcoholMaxMultiplier": 0x48,
}
MODIFIER_RULE_OFFSETS: Dict[str, int] = {
    name: 0x40 + off for name, off in MODIFIER_FLOAT_OFFSETS.items()
}

DEFAULT_MODIFIERS: Dict[str, Any] = {
    "FamSkillWeightMultipliers": [],
    "FamSkillsIgnoringFamAlcoholCondition": [],
    "FamSkillComboWeightMultipliers": [],
    **{name: 1.0 for name in MODIFIER_FLOAT_OFFSETS},
}
DEFAULT_MODIFIERS_OFFSETS: Dict[int, float] = {
    0x30: 1.0, 0x34: 1.0, 0x38: 1.0, 0x3C: 1.0,
    0x40: 1.0, 0x44: 1.0, 0x48: 1.0,
}

# Level-param descriptor table at 0x14793c9e0: 4 entries of 0x18 bytes
# {u64 fallback JP TCHAR*, u64 key TCHAR*, u32 rowFieldOffset, u32 pad}.
LEVEL_PARAM_DESCRIPTORS: List[Dict[str, Any]] = [
    {"row_offset": 0x10, "field": "AlcoholMax", "key": "SYS_05BTN_MNU_020", "key_va": 0x14793CA50,
     "fallback": "酔い度上限", "fallback_va": 0x14793CA40},
    {"row_offset": 0x14, "field": "TrickCount", "key": "SYS_05BTN_MNU_022", "key_va": 0x14793CA90,
     "fallback": "初期トリック使用可能数", "fallback_va": 0x14793CA78},
    {"row_offset": 0x18, "field": "HandLimit", "key": "SYS_05BTN_MNU_023", "key_va": 0x14793CAC8,
     "fallback": "手札上限", "fallback_va": 0x14793CAB8},
    # exe descriptor table @0x14793c9e0 entry 4 (qword @0x14793ca28) = 0x14793caf0
    # (JP string "残機（ロウソクの数）"); 0x14793cae0 is the interior of the
    # HandLimit key string "SYS_05BTN_MNU_023" ("U_023"), not a fallback ptr.
    {"row_offset": 0x1C, "field": "LP", "key": "SYS_05BTN_MNU_021", "key_va": 0x14793CB08,
     "fallback": "残機（ロウソクの数）", "fallback_va": 0x14793CAF0},
]

# BCS_OverkillBonusWidget constructor defaults (ctor 0x144d0f480, vtable
# 0x147917ac0) vs serialized CDO values observed in WB_OverkillBonus.json.
OVERKILL_WIDGET_DEFAULTS: Dict[str, Any] = {
    "class": "BCS_OverkillBonusWidget",
    "vtable_va": 0x147917AC0,
    "ctor_va": 0x144D0F480,
    "SlideInDuration_offset": 0x470,
    "SlideInDuration": 0.15,
    "SlideInOffsetX_offset": 0x474,
    "SlideInOffsetX": -120.0,
    "FadeOutDuration_offset": 0x478,
    "FadeOutDuration": 0.2,
    "BandPosition_offset": 0x450,
    "BandPosition_ctor": [24.0, 200.0],
    "BandSize_offset": 0x460,
    "BandSize_ctor": [300.0, 40.0],
    "BonusText_offset": 0x480,
    "elapsed_offset": 0x488,
    "saved_opacity_offset": 0x48C,
    "saved_translation_offset": 0x490,
    "state_word_offset": 0x4A0,
    "cdo_serialized": {
        "BandBrush_ImageSize": [430.0, 34.0],
        "BandBrush_ResourceObject": "Bacchus_GUI_01_DaialogueBASE-02_Fam_Obi",
        "TextFont": {"FontObject": "Font_Heading", "TypefaceFontName": "Default", "Size": 20.0},
        "BandPosition": [36.0, 290.0],
        "BandSize": [430.0, 34.0],
    },
    "native_children": ["OverkillRoot", "OverkillBand", "OverkillBackground", "OverkillText"],
}
assert [d["key"] for d in LEVEL_PARAM_DESCRIPTORS] == [
    "SYS_05BTN_MNU_020", "SYS_05BTN_MNU_022",
    "SYS_05BTN_MNU_023", "SYS_05BTN_MNU_021",
]
assert [d["row_offset"] for d in LEVEL_PARAM_DESCRIPTORS] == [0x10, 0x14, 0x18, 0x1C]

# Shipped DA_GameLevel_NN Schema-verified fields; +0x54 is VictoryCoinMultiplier
# (IntProperty) and is not serialized in any of the 5 shipped level assets.
GAME_LEVEL_VICTORY_COIN_MULTIPLIER_OFFSET = 0x54
GAME_LEVEL_VICTORY_COIN_MULTIPLIER_FALLBACK = 2

# Recovered entry fingerprints (first 16 bytes) of every native function cited by
# p07.  The optional --exe verification compares these against the real exe.
FUNCTION_FINGERPRINTS: Dict[str, Dict[str, Any]] = {
    "ShippingDemoFlag": {"va": 0x144480680, "entry16": "32c0c3cccccccccccccccccccccccccc"},
    "GetDifficulty": {"va": 0x144E0AAD0, "entry16": "40534883ec20488bd9e8a25b67ff84c0"},
    "GetEffectiveTotalXP": {"va": 0x144E0AD70, "entry16": "40534883ec20488bd9e8025967ff84c0"},
    "GetEffectiveTotalXP_impl": {"va": 0x144E07F00, "entry16": "48895c24084889742410574883ec300f"},
    "GetDefaultDifficultyModifiers": {"va": 0x144DE61C0, "entry16": "4883ec288b0d26d1d80365488b042558"},
    "GetCumulativeXPTable": {"va": 0x144E0A7B0, "entry16": "48895c241848896c2420565741564883"},
    "GetMaxPlayerLevel": {"va": 0x144E0B670, "entry16": "48895c24104889742418574883ec3033"},
    "GetLevelRow": {"va": 0x144E0B130, "entry16": "40574883ec40488bb9d802000033c048"},
    "CalcLevelForXP": {"va": 0x144E07FB0, "entry16": "8954241053415541574883ec604883b9"},
    "ApplyLevelRow": {"va": 0x144E05E50, "entry16": "48895c24104889742418574883ec2048"},
    "AddBattleXP": {"va": 0x144E05570, "entry16": "4c8bdc5556574883ec608b8158020000"},
    "GetLevelParams": {"va": 0x144E0B060, "entry16": "48895c24084889742418574883ec4048"},
    "GetLevelUpParamDiff": {"va": 0x144E0B1C0, "entry16": "48895c240848896c2410488974241857"},
    "MakeLevelParamsFromRow": {"va": 0x144E03BD0, "entry16": "40534883ec204533c94c8bc2488bd9e8"},
    "MakeLevelUpParamDiff_raw": {"va": 0x144E03C10, "entry16": "4c8bdc45884b204d8943184989531041"},
    "MakeLevelUpParamDiff": {"va": 0x144E03BF0, "entry16": "40534883ec2041b101488bd9e80f0000"},
    "GetRunAlcoholConsumed": {"va": 0x144E0B7E0, "entry16": "8b8158020000c3cccccccccccccccccc"},
    "GetDifficultyPreview": {"va": 0x144E0ABB0, "entry16": "48895c240848896c2410488974241857"},
    "AddCoinHelper": {"va": 0x144E12820, "entry16": "48895c2420565741564883ec20488b81"},
    "AddCoin_thunk": {"va": 0x144D1B310, "entry16": "48895c24104889742418574883ec2033"},
    "SetCoin_thunk": {"va": 0x144D28010, "entry16": "48895c24084889742418574883ec2033"},
    "AddCoin_wrapper": {"va": 0x144E12810, "entry16": "41b001e908000000cccccccccccccccc"},
    "IsFamOverkill": {"va": 0x144DF26B0, "entry16": "48895c24084889742410574883ec2048"},
    "GetExcessAlcohol": {"va": 0x144DAA4D0, "entry16": "8b912401000033c02b912c01000085d2"},
    "CalcVictoryCoinReward": {"va": 0x144DED2B0, "entry16": "48895c240848896c2410488974241848"},
    "ApplyCoinGainedMultiplier": {"va": 0x144DEB5F0, "entry16": "48895c2408574883ec508bda488bf985"},
    "CalcDrinkDeckBonus": {"va": 0x144DECDE0, "entry16": "4c8bdc55498d6b884881ec7001000048"},
    "MakeSignedNumberText": {"va": 0x144E57270, "entry16": "48895c240848896c2410565741564881"},
    "MakeSignedNumberTextWrapper": {"va": 0x144D24680, "entry16": "48895c24084889742418574883ec4033"},
    "BCS_StatusCheckButton_HandleClicked": {"va": 0x144E88F00, "entry16": "40534883ec20488b01488bd9ff907001"},
    "OpenHandCheck": {"va": 0x144E8D6A0, "entry16": "48895c24084889742410574883ec2048"},
    "OpenStatusCheck": {"va": 0x144E8E1B0, "entry16": "48895c24084889742410574883ec2048"},
    "IsHandCheckAvailable": {"va": 0x144E8D380, "entry16": "48895c2408574883ec2080796100488b"},
    "GetSkillRankFromMap": {"va": 0x144E0B7F0, "entry16": "8b81400300004c8bc93b816c03000074"},
    "GetSkillRankByAsset": {"va": 0x144E0B860, "entry16": "4885d274088b5234e983ffffff33c0c3"},
    "IsPctOrOffsetMode": {"va": 0x144DD0190, "entry16": "83b9980000000075080fb68188000000"},
    "IsFamSkillItemAsset": {"va": 0x144DCE5B0, "entry16": "40534883ec20488bd933c9e810ddf2ff"},
    "GetEffectiveTrickRank": {"va": 0x144DCE5F0, "entry16": "4c8bdc5641564883ec78488b05ff07a2"},
    "BuildRankThresholds": {"va": 0x144DCFC10, "entry16": "48895c24088b8198000000458bd04c8b"},
    "RankAdjustmentHelper": {"va": 0x144DCE9D0, "entry16": "48895c2418488974242055574156488d"},
    "GetEffectiveTrickRequiredAlcohol": {"va": 0x144DCE860, "entry16": "4056574883ec58488b059205a2034833"},
    "RankAlcoholFromThreshold": {"va": 0x144DF1890, "entry16": "f30f1015984bb301f30f58c9660f6ec1"},
    "RankUpSkill": {"va": 0x144E0E920, "entry16": "48895c2408574883ec208bda488bf9e8"},
    "ResetSkillRank": {"va": 0x144E11620, "entry16": "4533c0e928150000cccccccccccccccc"},
    "SetSkillRank": {"va": 0x144E12B50, "entry16": "85d20f84500100008954241053574883"},
    "ResolveRetryButtonText": {"va": 0x144E65EC0, "entry16": "48895c24084889742410574883ec2080"},
    "SetupChallengeGameOver": {"va": 0x144E65FD0, "entry16": "48895c2408574883ec20488bf9e82e13"},
    "GetRetryOpenLevelOptions": {"va": 0x144E65A70, "entry16": "48895c240848896c2410565741564883"},
    "ChallengeCheck": {"va": 0x144E0C370, "entry16": "40534883ec20488bd9e8024367ff84c0"},
    "IsLevelUpOnly": {"va": 0x144D23AA0, "entry16": "488b42204533c94885c0410f95c14c03"},
    "SetLevelUpOnly": {"va": 0x144E65F50, "entry16": "889128030000c3cccccccccccccccccc"},
    "NotifyGrowthFinished": {"va": 0x144E65E80, "entry16": "40534883ec2080b99003000000488bd9"},
    "ShowLevelUp": {"va": 0x144D890B0, "entry16": "40535741564881ec80000000488bd945"},
    "ShowGrowthScreen": {"va": 0x144D86F30, "entry16": "405355574883ec70488bd933ede85eff"},
    "ApplyGameOverGrowth": {"va": 0x144E05CE0, "entry16": "48895c2408488974241048897c241855"},
    "ShowOverkillBonus": {"va": 0x144D8A290, "entry16": "405356574883ec70488bf933f633c9e8"},
    "HideOverkillBonus": {"va": 0x144D8A200, "entry16": "40534883ec20488bd933c9e830fff7ff"},
    "BCS_OverkillBonusWidget_ctor": {"va": 0x144D0F480, "entry16": "40534883ec20488b194885db0f84db00"},
    "Overkill_OnPaint": {"va": 0x144E75A80, "entry16": "405556574156488dac2478ffffff4881"},
    "Overkill_Tick": {"va": 0x144E76130, "entry16": "40534883ec500f29742440488bd90f29"},
    "Overkill_ShowStart": {"va": 0x144E762C0, "entry16": "40534883ec300f57c966c781a0040000"},
    "Overkill_Hide": {"va": 0x144E76320, "entry16": "40534883ec20488bd966c781a0040000"},
    "Overkill_SetText": {"va": 0x144E76380, "entry16": "48895c2410574883ec30488b99800400"},
    "EvaluateAdvanceCondition": {"va": 0x144E2E820, "entry16": "48895c240848896c2418488974242057"},
    "GetGameLevelData": {"va": 0x144E0AEC0, "entry16": "4883ec284c8b81d00200004d85c00f84"},
    "GetMaxGameLevel": {"va": 0x144E0B640, "entry16": "488b81d00200004885c074118b802001"},
    "TryAdvanceGameLevelOnRoundStart": {"va": 0x144E35B20, "entry16": "48894c24085356574883ec6080b91903"},
    "SetCurrentGameLevel": {"va": 0x144E12940, "entry16": "48895c2420574883ec20488b81d00200"},
    "IsFinalLevelCleared": {"va": 0x144E2E9B0, "entry16": "4889742410574883ec20488bf1e87ef2"},
    "ChallengeSkipLookup": {"va": 0x144E0A690, "entry16": "40534883ec208bda8b919c010000e81d"},
    "CanAdvanceChallengeRounds": {"va": 0x144E08170, "entry16": "48895c24084889742410574883ec2048"},
    "TryAdvanceChallengeRounds": {"va": 0x144E13590, "entry16": "48895c240848896c2410488974241857"},
    "GetRoundData": {"va": 0x144DE6B00, "entry16": "448b41384c8bc94585c07508488d056d"},
    "ReturnKeyItemOnCurrentWin": {"va": 0x144E35A30, "entry16": "48895c24084889742420488954241057"},
    "AdvanceClearedRoundIndex": {"va": 0x144E05C10, "entry16": "40534883ec2083b9dc01000000488bd9"},
    "ResetClearedRoundIndex": {"va": 0x144E0FE80, "entry16": "48895c241048897c241855488bec4883"},
    "GetFamTableGameLevel": {"va": 0x144E0ADD0, "entry16": "40534883ec20488bd9e8a25867ff84c0"},
    "GetUpcomingFamTableGameLevel": {"va": 0x144E0B900, "entry16": "40534883ec20488bd9e8724d67ff84c0"},
    "GetChallengeBGMGameLevel": {"va": 0x144E0A460, "entry16": "40534883ec20488bd9e8126267ff84c0"},
    "RemoveKeyItem": {"va": 0x144E342A0, "entry16": "4c8bdc49894b08534883ec50486381d0"},
    "ApproveLevelAdvance": {"va": 0x144E29B80, "entry16": "c6811a03000001c3cccccccccccccccc"},
    "StartNewGameWithDifficulty_exec": {"va": 0x144D2A650, "entry16": "48895c24084889742418574883ec2049"},
    "StartNewGameWithDifficulty_impl": {"va": 0x144E13350, "entry16": "48895c2418564883ec2080b918040000"},
    "PlayerProgressSubsystem_ctor_thunk": {"va": 0x144D0F5C0, "entry16": "488b014885c0740b488bd1488bc8e98d"},
    "PlayerProgressSubsystem_ctor": {"va": 0x144D11460, "entry16": "48895c2408574883ec20488bd9e8fefa"},
    "ResetOrTransitionCore": {"va": 0x144E106F0, "entry16": "40555657488d6c24d04881ec30010000"},
    "NotifyHelper_0x144e124c0": {"va": 0x144E124C0, "entry16": "4885c90f848c000000574883ec20488b"},
    "DeleteOldSave_0x144e11540": {"va": 0x144E11540, "entry16": "48895c240848897c241055488bec4883"},
}

# Key .rdata constants checked against the exe by the validator (--exe):
#   name -> (va, byte length, expected hex, description)
EXE_DATA_CHECKS: Dict[str, Dict[str, Any]] = {
    "default_modifiers_block": {
        "va": 0x14874F600, "len": 0x50,
        "hex": "00" * 0x30 + "0000803f" * 7 + "00000000",
        "note": "GetDefaultDifficultyModifiers static block: 3 empty TArrays + 7 x 1.0f",
    },
    "max_int_double": {
        "va": 0x14695A190, "len": 8, "hex": "0000c0ffffffdf41",
        "note": "2147483647.0 double used by floor+clamp tails",
    },
    "percent_fallback_const_a": {
        "va": 0x146926430, "len": 4, "hex": "000000bf",
        "note": "-0.5f used by BuildRankThresholds percentage fallback",
    },
    "percent_fallback_const_b": {
        "va": 0x146A81350, "len": 4, "hex": "0ad7a33c",
        "note": "0.02f used by BuildRankThresholds percentage fallback",
    },
    "level_param_descriptor_table": {
        "va": 0x14793C9E0, "len": 0x60,
        "hex": (
            "40ca93470100000050ca9347010000001000000000000000"
            "78ca93470100000090ca9347010000001400000000000000"
            "b8ca934701000000c8ca9347010000001800000000000000"
            "f0ca93470100000008cb9347010000001c00000000000000"
        ),
        "note": "4 x {q0,q8,rowOffset} descriptors at 0x14793c9e0",
    },
    "param_key_020": {"va": 0x14793CA50, "len": 34, "hex": "SYS_05BTN_MNU_020".encode("utf-16le").hex()},
    "param_key_022": {"va": 0x14793CA90, "len": 34, "hex": "SYS_05BTN_MNU_022".encode("utf-16le").hex()},
    "param_key_023": {"va": 0x14793CAC8, "len": 34, "hex": "SYS_05BTN_MNU_023".encode("utf-16le").hex()},
    "param_key_021": {"va": 0x14793CB08, "len": 34, "hex": "SYS_05BTN_MNU_021".encode("utf-16le").hex()},
    "signed_format": {"va": 0x147120488, "len": 18, "hex": "{0}{1}{2}".encode("utf-16le").hex()},
    "signed_plus": {"va": 0x1469372B8, "len": 4, "hex": "+".encode("utf-16le").hex() + "0000"},
    "signed_minus": {"va": 0x1469372B0, "len": 4, "hex": "-".encode("utf-16le").hex() + "0000"},
    "signed_space": {"va": 0x146925788, "len": 4, "hex": " ".encode("utf-16le").hex() + "0000"},
    "signed_empty": {"va": 0x146922A20, "len": 4, "hex": "00000000"},
}

# Explicit technical blockers carried by p07.  Every unresolved/partial unit in
# analysis/gameplay/scoring_recovered.json must reference at least one of these.
BLOCKERS: Dict[str, Dict[str, str]] = {
    "B_OVERKILL_RUNTIME": {
        "title": "WB_OverkillBonus runtime visibility/animation not captured live (static core resolved)",
        "detail": "WB_OverkillBonus ships an empty widget tree by design; native OnPaint 0x144e75a80 builds "
                  "OverkillRoot/OverkillBand/OverkillBackground/OverkillText. Ctor defaults 0.15/-120/0.2 at "
                  "+0x470/+0x474/+0x478 and the slide-in/fade-out state machine are decoded (agent-56). No "
                  "instrumented runtime capture of ShowOverkillBonus/HideOverkillBonus exists.",
        "next_probe": "Breakpoint Overkill_ShowStart 0x144e762c0 during CS_EVENT_110_00 and capture the "
                      "rendered band + Tick timeline on a live overkill win.",
    },
    "B_LEVEL_MULT_RUNTIME": {
        "title": "VictoryCoinMultiplier (+0x54) CDO=2 is static/reflection-confirmed; no shipped level overrides it",
        "detail": "BCS_GameLevelDataAsset ctor 0x144de68b6 writes 2 at +0x54; CalcVictoryCoinReward reads "
                  "asset+0x54 at 0x144ded330 with fallback 2 (agent-14). All 5 shipped level assets omit the "
                  "property, so the level multiplier is 2 for every shipped level; live-CDO dump not yet done.",
        "next_probe": "Breakpoint 0x144ded330 on a live battle win and log eax (should be 2 for each level 1..5).",
    },
    "B_RULE_UNSERIALIZED": {
        "title": "30 BCS_MainGameRuleDataAsset properties and 7 BCS_DifficultyModifiers fields have no serialized values",
        "detail": "Values used by scoring code come from the MainGameRule ctor 0x144de7ff0 (see "
                  "RULE_CDO_DEFAULTS) plus the shipped serialized InitialAlcoholMax=14, HardModifiers "
                  "FamAlcoholMaxMultiplier=1.5, FamSkillComboWeightMultipliers[{0006:2.0}], "
                  "FamSkillsIgnoringFamAlcoholCondition[0006], and GameLevelDatas[5].",
        "next_probe": "Dump the live DA_MainGameRule CDO via UE reflection or debugger to confirm which "
                      "constructor defaults survive the shipped data asset.",
    },
    "B_BOARD_DURATION": {
        "title": "AlcoholUpdateEffectDuration FloatInterval is un-serialized and its getter is not mapped",
        "detail": "WB_MainGame_Board_Score CountUpPlayRate algebra / FloatInterval getter fallback owned by "
                  "helper agent-27 (pending).",
        "next_probe": "Find the getter for AlcoholUpdateEffectDuration, dump its CDO FloatInterval and "
                      "breakpoint WB_MainGame_Board_Score's CountUpPlayRate assignment.",
    },
    "B_RANK_HELPER": {
        "title": "RankAdjustmentHelper returns soul[+0x2bc]; semantic writer of that field is unresolved",
        "detail": "RankAdjustmentHelper 0x144dce9d0 returns 0 unless this/item non-null, item is not "
                  "percentage/offset mode and not a FamSkill asset, owner (vtable+0x170) and [owner+0x228] "
                  "resolve, and BCS_SoulSubsystem resolves; then it returns int32 [soul+0x2bc] unchanged "
                  "(reads 0x2b0..0x2c8, calls 0x141189300 with const 0x14692ab90, returns the saved "
                  "original). MainGameSubsystem ctor 0x144d10d50: player scale +0x47c=1.0f, sign base "
                  "+0x488=0; SoulSubsystem ctor 0x144d12190: +0x2b0/+0x2b8=0 (+0x2bc=0), +0x2c0=1.0f. "
                  "No sibling writer of soul+0x2bc was identified (0x144d209a0 is a snapshot helper).",
        "next_probe": "Set a read watchpoint on SoulSubsystem+0x2bc in a live session (rank check) and log "
                      "the writer + value; confirm whether any shipped path ever sets it non-zero.",
    },
    "B_RANK_PERCENT_BRANCH": {
        "title": "BuildRankThresholds count==0 percentage branch is never exercised by shipped assets",
        "detail": "Formula is decoded: -(cvtss2si(-0.5f - 0.02f*alcoholMax*RequiredAlcohol) >> 1) repeated 4x "
                  "when item+0x98==0 and item+0x88!=0; otherwise all 4 = RequiredAlcohol (no clamp). "
                  "All shipped skill rows either carry RankRequiredAlcohol arrays (IDs 1-10; row 9 uses "
                  "OffsetFromAlcoholMax) or have empty arrays with RequiredAlcohol=0 (IDs 0101..0204).",
        "next_probe": "Load a synthetic skill data asset with empty RankRequiredAlcohol and percent=1 and "
                      "compare a live GetEffectiveTrickRank against the synthetic vectors here.",
    },
    "B_SHOW_GROWTH_LEFT": {
        "title": "ShowGrowthScreenLeftOnly command (exec 74/105) body not decoded",
        "detail": "CS_EVENT_CHALLENGE_100_00 and CS_EVENT_END10_00 execute ShowGrowthScreenLeftOnly; its exec "
                  "thunk/body and the exact GrowthScreen fields it sets were not recovered in p07.",
        "next_probe": "Resolve the command class via its slot-84 exec thunk (p06 command table) and decompile "
                      "the exec body; compare with ShowGrowthScreen 0x144d86f30 (sets +0x328=0).",
    },
    "B_BP_BYTECODE": {
        "title": "Result-screen blueprint bytecode (BP_ChobiCommand_AddCoinBattleWin_C etc.) relies on peer evidence",
        "detail": "CS_* script command order and AddCoinBattleWin_C PopCoinUI -> Delay(0.5) -> "
                  "CalcVictoryCoinReward -> AddCoin -> FinishExecute come from p09/p42/agent-56/agent-4 "
                  "bytecode extraction, not from a re-decode in this owner deliverable (agent-4 slice pending).",
        "next_probe": "Cross-check the decoded K2 bytecode against agent-4's independent extraction when "
                      "origin/agent-4/help-p07 is pushed.",
    },
    "B_RUNTIME_CAPTURE": {
        "title": "No live before/after save + result screen capture in this owner deliverable",
        "detail": "Helper agent-24 owns the live runtime capture slice; owner evidence is static exe + "
                  "cooked data + peer bytecode. Console/PS4 runtime evidence remains PENDING.",
        "next_probe": "Integrate agent-24's live capture when pushed: read Coins/TotalXP/PlayerLevel/LP/"
                      "Difficulty/RunAlcoholConsumed from the autosave before/after a round and compare with p07 vectors.",
    },
    "B_AUDIO_ORDER": {
        "title": "WB_GameOver_Gauge audio ordering at gauge finish/skip is bytecode-only",
        "detail": "Decoded bytecode order: ExpGauge_Loop SE @378, StopManagedSEOfOwner @968, ExpGauge_Stop @1044, "
                  "level-up animation @1523, LevelUp SE @1608, LevelCountUp SE @1714, skip path @3478 plays "
                  "LevelCountUp then LevelUp. No instrumented runtime audio capture exists.",
        "next_probe": "Instrument PlayManagedSE / StopManagedSEOfOwner with timestamps on a live win "
                      "with and without skip; compare observed order with bytecode.",
    },
    "B_DIFFICULTY_FINAL_LEVEL": {
        "title": "GetDifficulty forces Hard on the final GameLevel only verified statically",
        "detail": "0x144e0aad0: if rule && rule+0x120>1 && state+0x19c==rule+0x120 -> return Hard (1), "
                  "else byte[state+0x254]. Shipped rule has 5 GameLevelDatas, so level 5 forces Hard "
                  "regardless of the selected difficulty; no live difficulty readback yet.",
        "next_probe": "On a live save at GameLevel 5 with Easy/Normal selected, breakpoint GetDifficulty "
                      "0x144e0aad0 and confirm return 1 + XPMultiplier applied.",
    },
    "B_RETRY_OPTION_BYTES": {
        "title": "GetRetryOpenLevelOptions controlling subsystem bytes +0x1b7/+0x1d4/+0x1b5 semantics unresolved",
        "detail": "Branch structure and literals are verified ('From=Continue?' @0x14793e968, "
                  "'From=NewGame?' @0x14793e988, challenge -> empty). The state variables stored in those "
                  "three bytes are only partly mapped.",
        "next_probe": "Xref writes to subsystem+0x1b7/+0x1d4/+0x1b5 and log their values at each result screen.",
    },
    "B_BUST_BRANCH": {
        "title": "GA_MainGameState_BustPlayer RandomBool branches not fully traced",
        "detail": "CS_Battle_Win and CS_Battle_Draw both call BP_ChobiCommand_AddCoinBattleWin_C then "
                  "HideCoinUI_C; CS_Battle_Lose has no AddCoin command. The BustPlayer RandomBool branches "
                  "that choose battle outcomes are outside the p07 owner slice.",
        "next_probe": "Decode BustPlayer @3285..@3921 bytecode and correlate each RandomBool outcome with "
                      "the executed command list (Win/Draw/Lose).",
    },
    "B_DIFFICULTY_SAVE": {
        "title": "BCS_SaveGame.Difficulty serialization/writer not located in the scoring functions",
        "detail": "g02 recorded a discrepancy: BCS_SaveGame declares Difficulty (EBCS_Difficulty) and "
                  "b20_token_evidence confirms the property, but save_schema.json's 56-byte token scan did "
                  "not list it. GetDifficulty 0x144e0aad0 reads state byte +0x254; the serialization and "
                  "reload path for that byte were not decompiled in p07.",
        "next_probe": "Decompile the BCS_PlayerProgressSubsystem save/load writer (WriteToSaveData/"
                      "ReadFromSaveData) and diff a live save before/after switching Normal->Hard; "
                      "confirm the Difficulty property name/offset and round-trip value.",
    },
    "B_COIN_END_SEMANTIC": {
        "title": "WB_Coin End animation replays In (PingPong, 2x) instead of Out; visual intent unverified live",
        "detail": "WB_Coin bytecode End @2164 plays the In animation through WidgetAnimationPlayCallbackProxy "
                  "with PlayMode PingPong=1 and PlaybackSpeed 2.0 (@2271), then the Finished handler branches "
                  "on bCoinShown and may SetVisibility(1=Collapsed). Out_INST exists with zero bindings and "
                  "is unused. The primitive bytecode is confirmed; no live rendered capture exists.",
        "next_probe": "Trigger a coin change in a live run and record WB_Coin visibility/animation over the "
                      "PingPong 2.0 End sequence; confirm final visibility matches bCoinShown branch.",
    },
}


# ---------------------------------------------------------------------------
# Small numeric helpers emulating x86/SSE semantics
# ---------------------------------------------------------------------------

def f32(x: float) -> float:
    """Round a Python float to IEEE-754 binary32 (SSE single precision)."""
    return struct.unpack("<f", struct.pack("<f", float(x)))[0]


def _minss(a: float, b: float) -> float:
    """x86 MINSS dst, src: NaN in either operand yields src (second operand)."""
    if math.isnan(a) or math.isnan(b):
        return b
    return a if a < b else b


def _maxss(a: float, b: float) -> float:
    """x86 MAXSS dst, src: NaN in either operand yields src (second operand)."""
    if math.isnan(a) or math.isnan(b):
        return b
    return a if a > b else b


def _divss(a: float, b: float) -> float:
    """IEEE-754 binary32 DIVSS without Python ZeroDivisionError."""
    a = f32(a)
    b = f32(b)
    if math.isnan(a) or math.isnan(b):
        return float("nan")
    if b == 0.0:
        if a == 0.0:
            return float("nan")
        return math.copysign(float("inf"), a) * math.copysign(1.0, b)
    if math.isinf(a) and math.isinf(b):
        return float("nan")
    if math.isinf(a):
        return math.copysign(float("inf"), a) * math.copysign(1.0, b)
    if math.isinf(b):
        return math.copysign(0.0, a) * math.copysign(1.0, b)
    return f32(a / b)


def _f32_finite_nonneg_or_one(x: float) -> float:
    """Real _finite gate at 0x144e07f57 / 0x144e07f5d / 0x144e07f61.

    ``call qword ptr [rip+0x1aea9b3]`` -> IAT 0x1468f2910
    ``api-ms-win-crt-math-l1-1-0.dll!_finite`` on cvtps2pd(m): ``test eax,eax;
    je fallback`` replaces non-finite (+inf, -inf, NaN) with 1.0f at
    0x146926338; otherwise ``xorps xmm0,xmm0; comiss xmm6,xmm0; jae keep``
    keeps every finite value >= 0.0 (including -0.0), and negative finite
    values fall through to 1.0f.
    """
    v = f32(x)
    if not math.isfinite(v) or v < 0.0:
        return 1.0
    return v


def _floor_clamp_i32(x: float) -> int:
    """roundpd imm=1 (floor), clamp [0, 2147483647.0], cvttsd2si."""
    if math.isnan(x):
        return 0
    if x <= 0.0:
        return 0
    if x >= float(INT_MAX):
        return INT_MAX
    return int(math.floor(x))


def _clamp_i32(x: int) -> int:
    if x < INT_MIN:
        return INT_MIN
    if x > INT_MAX:
        return INT_MAX
    return x


def s32(x: int) -> int:
    """Two's-complement 32-bit wrap."""
    x &= 0xFFFFFFFF
    return x - 0x100000000 if x & 0x80000000 else x


def s64(x: int) -> int:
    """Two's-complement 64-bit wrap."""
    x &= 0xFFFFFFFFFFFFFFFF
    return x - 0x10000000000000000 if x & 0x8000000000000000 else x


def _round_half_even_f32(x: float) -> int:
    """cvtss2si with default MXCSR round-to-nearest-even (x already f32)."""
    return int(round(f32(x)))


def _trunc_i32_from_double(x: float) -> int:
    """cvttsd2si behaviour for doubles: truncate toward zero; out of range -> INT_MIN."""
    if math.isnan(x) or x >= 2147483648.0 or x <= -2147483649.0:
        return INT_MIN
    return int(math.trunc(x))


def _sar(x: int, n: int) -> int:
    """Arithmetic shift right on int32."""
    return x >> n


# ---------------------------------------------------------------------------
# State containers
# ---------------------------------------------------------------------------

class Rule:
    """BCS_MainGameRuleDataAsset values needed by scoring (defaults from ctor)."""

    def __init__(self, overrides: Optional[Dict[str, Any]] = None):
        self.values: Dict[int, Any] = dict(RULE_CDO_DEFAULTS)
        # Shipped DA_MainGameRule serialized replacements:
        self.values[0xF4] = 14  # InitialAlcoholMax = 14 serialized (ctor 10)
        self.modifiers: Dict[str, Any] = dict(DEFAULT_MODIFIERS)
        # Mirror the 7 HardModifiers floats into the rule byte offsets
        # (rule+0x70..0x88, see MODIFIER_RULE_OFFSETS) so the single source of
        # truth is the rule object layout read by the native code.
        for name, off in MODIFIER_FLOAT_OFFSETS.items():
            self.values[0x40 + off] = self.modifiers[name]
        if overrides:
            def _num(x: Any) -> Any:
                # Strict-JSON vector inputs encode non-finite floats as
                # "nan"/"inf"/"-inf" strings.
                if isinstance(x, str) and x in ("nan", "inf", "-inf"):
                    return float(x)
                return x
            for k, v in overrides.items():
                if k == "modifiers":
                    self.modifiers.update({mk: _num(mv) for mk, mv in v.items()})
                    for name, off in MODIFIER_FLOAT_OFFSETS.items():
                        if name in v:
                            self.values[0x40 + off] = _num(v[name])
                elif isinstance(k, int):
                    self.values[k] = _num(v)
                elif isinstance(k, str) and k.startswith("0x"):
                    self.values[int(k, 16)] = _num(v)
                elif k in MODIFIER_RULE_OFFSETS:
                    self.values[MODIFIER_RULE_OFFSETS[k]] = _num(v)
                elif k in MODIFIER_FLOAT_OFFSETS:
                    self.values[0x40 + MODIFIER_FLOAT_OFFSETS[k]] = _num(v)
                else:
                    self.modifiers[k] = _num(v)

    def i32(self, offset: int) -> int:
        return int(self.values[offset])

    def f(self, offset: int) -> float:
        return f32(self.values[offset])

    @property
    def max_coins(self) -> int:
        return self.i32(0xE4)

    @property
    def overkill_margin(self) -> int:
        return self.i32(0xEC)

    @property
    def overkill_coin_per_alcohol(self) -> int:
        return self.i32(0xF0)

    @property
    def max_alcohol_max(self) -> int:
        return self.i32(0xF8)

    @property
    def max_player_level_override(self) -> int:
        return self.i32(0x180)

    @property
    def initial_alcohol_max(self) -> int:
        return self.i32(0xF4)

    @property
    def game_level_count(self) -> int:
        """rule+0x120 GameLevelDatas.Num() (single empty TArray -> 0 in ctor)."""
        return self.i32(0x120) if 0x120 in self.values else 5

    @property
    def xp_multiplier(self) -> float:
        """HardModifiers.XPMultiplier at rule+0x84 (8th BCS_DifficultyModifiers float)."""
        return f32(self.values[0x84])


class PlayerState:
    """Mutable slice of BCS_PlayerProgressSubsystem state used by scoring."""

    def __init__(
        self,
        total_xp: int = 0,
        level: int = 1,
        coin: int = 300,
        lp: int = 0,
        max_lp: int = 0,
        alcohol_max: int = 0,
        trick_count: int = 0,
        hand_limit: int = 0,
        soul_capacity: int = 0,
        soul_variety: int = 0,
        difficulty: int = DIFFICULTY_NORMAL,
        current_game_level: int = 1,
        run_alcohol_consumed: int = 0,
        broadcast_flag: int = 0,
        cached_alcohol_flag: int = 0,
        cached_alcohol: int = 0,
        alcohol_max_base: int = 0,
    ):
        self.total_xp = total_xp              # +0x250
        self.level = level                    # +0x24c
        self.coin = coin                      # +0x238
        self.lp = lp                          # +0x244
        self.max_lp = max_lp                  # +0x248
        self.alcohol_max = alcohol_max        # +0x23c
        self.trick_count = trick_count        # +0x278
        self.hand_limit = hand_limit          # +0x234
        self.soul_capacity = soul_capacity    # +0x264
        self.soul_variety = soul_variety      # +0x268
        self.difficulty = difficulty          # +0x254 (persisted difficulty byte)
        self.current_game_level = current_game_level  # +0x19c (1-based GameLevel)
        self.run_alcohol_consumed = run_alcohol_consumed  # +0x258
        self.broadcast_flag = broadcast_flag  # +0x41a
        self.cached_alcohol_flag = cached_alcohol_flag  # +0x1ec (byte)
        self.cached_alcohol = cached_alcohol  # +0x1e8
        self.alcohol_max_base = alcohol_max_base  # +0x240 (BaseAlcoholMax)
        self.events: List[Tuple[str, Any]] = []

    def as_dict(self) -> Dict[str, int]:
        return {
            "total_xp": self.total_xp, "level": self.level, "coin": self.coin,
            "lp": self.lp, "max_lp": self.max_lp, "alcohol_max": self.alcohol_max,
            "trick_count": self.trick_count, "hand_limit": self.hand_limit,
            "soul_capacity": self.soul_capacity, "soul_variety": self.soul_variety,
            "difficulty": self.difficulty,
            "current_game_level": self.current_game_level,
            "run_alcohol_consumed": self.run_alcohol_consumed,
            "broadcast_flag": self.broadcast_flag,
            "cached_alcohol_flag": self.cached_alcohol_flag,
            "cached_alcohol": self.cached_alcohol,
            "alcohol_max_base": self.alcohol_max_base,
        }


# ---------------------------------------------------------------------------
# Data loading from committed extracted tables
# ---------------------------------------------------------------------------

def load_level_rows(data_dir: Path = DATA_DIR) -> List[Dict[str, int]]:
    path = data_dir / "tables" / "DT_PlayerLevelStatus.json"
    doc = json.loads(path.read_text(encoding="utf-8"))
    rows = doc["rows"]
    out: List[Dict[str, int]] = []
    for i in range(1, int(doc["rowCount"]) + 1):
        out.append({k: int(v) for k, v in rows[str(i)].items()})
    return out


def load_skill_items(data_dir: Path = DATA_DIR) -> Dict[int, Dict[str, Any]]:
    path = data_dir / "skill_items.json"
    doc = json.loads(path.read_text(encoding="utf-8"))
    out: Dict[int, Dict[str, Any]] = {}
    for asset in doc["assets"]:
        props = asset["properties"]
        if "SkillItemID" not in props:
            continue
        # DA_SkillItem_0006..0008 are legacy duplicates without rank data; keep the
        # V2 rows (DA_SkillItemV2_NNNN) when both exist.
        if not asset["name"].startswith("DA_SkillItemV2_"):
            continue
        sid = int(props["SkillItemID"])
        out[sid] = {
            "asset": asset["name"],
            "skill_item_id": sid,
            "required_alcohol": props.get("RequiredAlcohol"),
            "rank_required_alcohol": list(props.get("RankRequiredAlcohol") or []),
            "rank_required_alcohol_percent": bool(props.get("bRequiredAlcoholIsPercentage", False)),
            "mode": parse_rank_mode(props.get("RankRequiredAlcoholMode")),
            "mode_name": props.get("RankRequiredAlcoholMode", "EBCS_RankRequiredAlcoholMode::Fixed"),
        }
    return out


def parse_rank_mode(value: Any) -> int:
    """EBCS_RankRequiredAlcoholMode: Fixed=0, OffsetFromAlcoholMax=1."""
    if value is None:
        return 0
    if isinstance(value, bool):
        return int(value)
    if isinstance(value, int):
        return value & 0xFF
    s = str(value)
    if s.endswith("OffsetFromAlcoholMax"):
        return 1
    if s == "1":
        return 1
    return 0


def load_game_levels(data_dir: Path = DATA_DIR) -> List[Dict[str, Any]]:
    path = data_dir / "game_levels.json"
    doc = json.loads(path.read_text(encoding="utf-8"))
    out = []
    for asset in doc["assets"]:
        p = asset["properties"]
        out.append({
            "name": asset["name"],
            # LevelIndex is serialized only for levels 2-5; DA_GameLevel_01 omits
            # it and falls back to the int default (1).
            "level_index": int(p.get("LevelIndex", 1)),
            "victory_coin_multiplier": p.get("VictoryCoinMultiplier"),
            "advance_condition": p.get("AdvanceCondition"),
            "rounds": p.get("Rounds"),
            "reroll_cost_base": int(p.get("RerollCostBase", 0) or 0),
            "challenge_skip_options": p.get("ChallengeSkipOptions"),
            "key_items_lost_on_level_start": p.get("KeyItemsLostOnLevelStart"),
            "key_items_returned_on_win": p.get("KeyItemsReturnedOnWin"),
        })
    return out


def load_key_items(data_dir: Path = DATA_DIR) -> Dict[str, Dict[str, Any]]:
    """Map key-item asset basename (e.g. DA_KeyItem_Silver) -> properties."""
    path = data_dir / "key_items.json"
    doc = json.loads(path.read_text(encoding="utf-8"))
    out: Dict[str, Dict[str, Any]] = {}
    for asset in doc.get("assets", []):
        out[asset["name"]] = dict(asset.get("properties") or {})
    return out


def _key_id_from_ref(ref: Any, key_items: Dict[str, Dict[str, Any]]) -> Optional[str]:
    if ref is None:
        return None
    if isinstance(ref, str):
        if ref in key_items:
            return key_items[ref].get("KeyItemID")
        base = ref.rsplit("/", 1)[-1].split(".", 1)[0]
        if base in key_items:
            return key_items[base].get("KeyItemID")
        return ref if ref.startswith("KEY_") else None
    if isinstance(ref, dict):
        if "KeyItemID" in ref:
            return ref["KeyItemID"]
        if "asset" in ref:
            return _key_id_from_ref(ref["asset"], key_items)
        if "KeyItems" in ref:  # noqa: defensive
            return None
    return None


def _key_ids_from_list(refs: Any, key_items: Dict[str, Dict[str, Any]]) -> List[str]:
    out: List[str] = []
    for ref in refs or []:
        kid = _key_id_from_ref(ref, key_items)
        if kid is not None:
            out.append(kid)
    return out


def normalize_game_levels(
    levels: Sequence[Dict[str, Any]],
    key_items: Optional[Dict[str, Dict[str, Any]]] = None,
) -> List[Dict[str, Any]]:
    """Attach normalized U15 fields (resolved key IDs, skip pairs, advance cond)."""
    if key_items is None:
        key_items = load_key_items()
    out = []
    for lv in levels:
        ac = lv.get("advance_condition") or {}
        if not isinstance(ac, dict):
            ac = {}
        skip_raw = lv.get("challenge_skip_options") or []
        skips: List[List[int]] = []
        for entry in skip_raw:
            if isinstance(entry, dict):
                vals = list(entry.values())
                if len(vals) >= 2:
                    skips.append([int(vals[0]), int(vals[1])])
            elif entry is not None and len(entry) >= 2:
                skips.append([int(entry[0]), int(entry[1])])
        returns = []
        for e in lv.get("key_items_returned_on_win") or []:
            if isinstance(e, dict):
                returns.append({
                    "level_win_count": int(e.get("LevelWinCount", 0) or 0),
                    "key_items": _key_ids_from_list(e.get("KeyItems"), key_items),
                })
        out.append({
            **lv,
            "norm": {
                "advance_condition": {
                    "bEnabled": bool(ac.get("bEnabled", False)),
                    "bRequireScriptApproval": bool(ac.get("bRequireScriptApproval", False)),
                    "RequiredLevelWinCount": int(ac.get("RequiredLevelWinCount", 0) or 0),
                    "RequiredKeyItems": _key_ids_from_list(
                        ac.get("RequiredKeyItems"), key_items),
                },
                "challenge_skip_options": skips,
                "key_items_lost_on_level_start": _key_ids_from_list(
                    lv.get("key_items_lost_on_level_start"), key_items),
                "key_items_returned_on_win": returns,
                "rounds": list(lv.get("rounds") or []),
            },
        })
    return out


def load_rule_asset(data_dir: Path = DATA_DIR) -> Dict[str, Any]:
    path = data_dir / "main_game_rule.json"
    doc = json.loads(path.read_text(encoding="utf-8"))
    return doc["assets"][0]["properties"]


# ---------------------------------------------------------------------------
# Level / XP functions (BCS_PlayerProgressSubsystem)
# ---------------------------------------------------------------------------

def get_level_row(rows: Optional[Sequence[Dict[str, int]]], level: int) -> Optional[Dict[str, int]]:
    """GetLevelRow 0x144e0b130: 1-based row lookup; None if out of range."""
    if rows is None:
        return None
    if level < 1 or level > len(rows):
        return None
    return rows[level - 1]


def max_player_level(rows: Optional[Sequence[Dict[str, int]]], rule: Optional[Rule]) -> int:
    """GetMaxPlayerLevel 0x144e0b670."""
    if rows is None:
        count = 20
    else:
        count = len(rows)
    count = max(count, 1)
    if rule is not None:
        override = rule.max_player_level_override
        if override >= 1:
            return min(override, count)
    return count


def get_cumulative_xp_table(
    rows: Optional[Sequence[Dict[str, int]]],
    difficulty: int,
    rule: Optional[Rule] = None,
) -> List[int]:
    """GetCumulativeXPTable 0x144e0a7b0.

    Prefix sums over level rows 1..GetMaxPlayerLevel(); per-row Hard value is
    used only when difficulty==Hard and row.XPToThisLevelHard >= 0.  If a row is
    missing the loop stops early (partial table).  ShippingDemoFlag forces Normal.
    The accumulator is int32: 0x144e0a828 ``add edi, ecx`` (32-bit wrap) and
    0x144e0a84e ``mov dword ptr [rax+rcx*4], edi`` stores the wrapped value.
    """
    out: List[int] = []
    if rows is None:
        return out
    hard = ((int(difficulty) & 0xFF) == DIFFICULTY_HARD)  # movzx esi, r8b
    max_level = max_player_level(rows, rule)
    acc = 0
    for i in range(1, max_level + 1):
        row = get_level_row(rows, i)
        if row is None:
            break
        if hard and row["XPToThisLevelHard"] >= 0:
            inc = row["XPToThisLevelHard"]
        else:
            inc = row["XPToThisLevel"]
        acc = s32(acc + s32(inc))
        out.append(acc)
    return out


def effective_total_xp(total_xp: int, difficulty: int, rule: Optional[Rule]) -> int:
    """GetEffectiveTotalXP (thunk 0x144e0ad70 -> impl 0x144e07f00).

    exe 0x144e07f17 ``movzx ebx, dl`` (uint8 difficulty) -> Hard when low
    byte == 1 and rule != null, multiplier = f32[rule+0x84], else default 1.0f.
    0x144e07f57 ``call qword ptr [rip+0x1aea9b3]`` -> IAT 0x1468f2910
    ``_finite``; ``test eax,eax; je 0x144e07f69`` replaces non-finite (+inf,
    -inf, NaN) with 1.0f (0x146926338); otherwise ``xorps xmm0,xmm0; comiss
    xmm6,xmm0; jae`` keeps finite values >= 0.0 (including -0.0) and replaces
    negative finite values with 1.0f.  Product is double(raw) * double(m).
    0x144e07f97 ``minsd xmm3, 2147483647.0`` returns the source INT_MAX for
    NaN and caps <=INT_MAX; ``maxsd xmm3, 0.0`` floors negatives at 0;
    ``cvttsd2si`` truncates.
    """
    diff = int(difficulty) & 0xFF
    if diff == DIFFICULTY_HARD and rule is not None:
        m = rule.xp_multiplier  # HardModifiers.XPMultiplier (rule+0x84)
    else:
        m = 1.0  # GetDefaultDifficultyModifiers() +0x44 == 1.0f
    m = _f32_finite_nonneg_or_one(m)
    raw = total_xp if total_xp >= 0 else 0
    prod = float(raw) * float(m)
    if math.isnan(prod) or math.isinf(prod) or prod >= float(INT_MAX):
        return INT_MAX
    if prod <= 0.0:
        return 0
    return int(math.floor(prod))


def calc_level_for_xp(
    xp: int,
    difficulty: int,
    rows: Optional[Sequence[Dict[str, int]]],
    rule: Optional[Rule] = None,
) -> int:
    """CalcLevelForXP 0x144e07fb0.

    Returns 1 if there is no DataTable.  Otherwise sums the per-row XP column
    directly (not GetCumulativeXPTable!) for rows 1..max_level and returns
    max(1, i-1) at the first i where xp < accumulated sum; max_level if the loop
    finishes (or a row is missing).  Both xp and the accumulator are int32:
    0x144e080c3 ``add esi, eax`` wraps, and 0x144e080c5 ``cmp [rsp+0x88], esi;
    jl`` is a signed 32-bit comparison against the stored xp dword.
    """
    if rows is None:
        return 1
    xp = s32(int(xp))
    diff = int(difficulty) & 0xFF  # movzx r8b
    max_level = max_player_level(rows, rule)
    acc = 0
    for i in range(1, max_level + 1):
        row = get_level_row(rows, i)
        if row is None:
            break
        if diff == DIFFICULTY_HARD and row["XPToThisLevelHard"] >= 0:
            inc = row["XPToThisLevelHard"]
        else:
            inc = row["XPToThisLevel"]
        acc = s32(acc + s32(inc))
        if xp < acc:
            return max(1, i - 1)
    return max_level


def calc_cached_alcohol(
    state: PlayerState,
    rule: Optional[Rule],
    progress_2b0: int = 0,
    progress_248: int = 0,
) -> int:
    """CalcCachedAlcohol 0x144e07e80 (wrapper 0x144e0a180 jmp).

    sum (int64) = s32[state+0x240] + s32[state+0x23c]
                  + (lookup 0x144e0b870(state) != 0
                     ? s32[progress+0x2b0] + s32[progress+0x248] : 0)
    cap = rule ? s32[rule+0xf8] : INT_MAX; negative cap -> 0
    result = max(0, min(sum, cap))   (<= INT_MAX, returned as int32).
    The caller-supplied progress_2b0/progress_248 model the external
    BCS progress object (0 when the lookup returns null).
    """
    total = int(state.alcohol_max_base) + int(state.alcohol_max)
    total += int(progress_2b0) + int(progress_248)
    cap = int(rule.max_alcohol_max) if rule is not None else INT_MAX
    if cap < 0:
        cap = 0
    if total > cap:
        total = cap
    return total if total > 0 else 0


def apply_level_row(
    state: PlayerState,
    row: Dict[str, int],
    rule: Optional[Rule],
    progress_2b0: int = 0,
    progress_248: int = 0,
) -> None:
    """ApplyLevelRow 0x144e05e50 (state + ordered delegate broadcasts).

    Order of side effects from the exe body:
      1. alcohol_max = max(0, min(rule+0xf8 or INT_MAX, row+0x10)); on change
         store +0x23c and, if byte[+0x41a] == 0, set it to 1 and broadcast
         delegate +0xb0 with byte 1.
      2. if byte[+0x1ec] == 0: call CalcCachedAlcohol 0x144e07e80; if the result
         differs from s32[+0x1e8], store +0x1e8 and broadcast delegate +0xa0
         with pair {old, new}.
      3. max_lp(+0x248) = lp(+0x244) = row+0x1c; trick_count(+0x278) =
         clamp(row+0x14, 0, 5) (signed).
      4. if byte[+0x41a] == 0 (still): set to 1 and broadcast +0xb0 byte 1.
      5. hand_limit(+0x234) = max(0, row+0x18); soul_capacity(+0x264) =
         row+0x20; soul_variety(+0x268) = row+0x24.
    """
    cap = rule.max_alcohol_max if rule is not None else INT_MAX
    new_alcohol_max = max(0, min(cap, row["AlcoholMax"]))
    if state.alcohol_max != new_alcohol_max:
        state.alcohol_max = new_alcohol_max
        if state.broadcast_flag == 0:
            state.broadcast_flag = 1
            state.events.append(("one_shot_flag_broadcast", True))
    if state.cached_alcohol_flag == 0:
        old_cached = state.cached_alcohol
        new_cached = calc_cached_alcohol(state, rule, progress_2b0, progress_248)
        if old_cached != new_cached:
            state.cached_alcohol = new_cached
            state.events.append(("cached_alcohol_changed", (old_cached, new_cached)))
    state.max_lp = row["LP"]               # +0x248
    state.lp = row["LP"]                   # +0x244
    state.trick_count = max(0, min(5, row["TrickCount"]))  # +0x278
    if state.broadcast_flag == 0:
        state.broadcast_flag = 1
        state.events.append(("one_shot_flag_broadcast", True))
    state.hand_limit = max(0, row["HandLimit"])            # +0x234
    state.soul_capacity = row["SoulCapacity"]              # +0x264
    state.soul_variety = row["SoulVariety"]                # +0x268


def _level_param_element(desc: Dict[str, Any], old_v: int, new_v: int) -> Dict[str, Any]:
    """One 0x28-byte BCS_LevelUpParamDiff element (1215f9e0 / 0x1411fdf60)."""
    return {
        "field": desc["field"],
        "row_offset": desc["row_offset"],
        # ParameterName FString (+0x00): non-localized JP fallback from the
        # descriptor table, assigned via FString-from-TCHAR* 0x14115f9e0.
        "parameter_name": desc["fallback"],
        "parameter_name_va": desc["fallback_va"],
        # DisplayName FText (+0x10): localized lookup of descriptor key in
        # DA_LocalizeTextData_UI, falling back to the same JP string.
        "display_key": desc["key"],
        "display_key_va": desc["key_va"],
        "display_fallback": desc["fallback"],
        "old_value": old_v,   # +0x20
        "new_value": new_v,   # +0x24
    }


def make_level_params_from_row(row: Dict[str, int]) -> List[Dict[str, Any]]:
    """MakeLevelParamsFromRow 0x144e03bd0 (flag=0 -> all 4 descriptors, old==new)."""
    out = []
    for desc in LEVEL_PARAM_DESCRIPTORS:
        v = int(row[desc["field"]])
        out.append(_level_param_element(desc, v, v))
    return out


def make_level_up_param_diff(old_row: Dict[str, int], new_row: Dict[str, int]) -> List[Dict[str, Any]]:
    """MakeLevelUpParamDiff 0x144e03bf0 -> raw builder 0x144e03c10 (flag=1).

    Filters to descriptors whose old != new.  Only the 4 descriptors in the
    table 0x14793c9e0 are emitted; SoulCapacity/SoulVariety/XP are NOT included.
    """
    out = []
    for desc in LEVEL_PARAM_DESCRIPTORS:
        old_v = int(old_row[desc["field"]])
        new_v = int(new_row[desc["field"]])
        if old_v != new_v:
            out.append(_level_param_element(desc, old_v, new_v))
    return out


def add_battle_xp(
    state: PlayerState,
    amount: int,
    rows: Optional[Sequence[Dict[str, int]]],
    rule: Optional[Rule],
    difficulty: Optional[int] = None,
) -> Dict[str, Any]:
    """AddBattleXP 0x144e05570.

    The second native argument (difficulty) is NOT an input: the function calls
    GetDifficulty (+0x144e0aad0) internally for both effective XP and level
    calculation.  An optional ``difficulty`` parameter is accepted only for
    call-site compatibility and is ignored.

    Side effects on state (verified against the 0x144e05570 disassembly):
      * run_alcohol_consumed (+0x258) is always read and zeroed first.
      * amount < 0 is clamped to 0.
      * Early-out (amount <= 0 or no DataTable at +0x2d8): no XP/level change;
        returns empty TArray; the +0x41a one-shot flag broadcast fires only if
        the saved run-alcohol value was nonzero and +0x41a was still 0.
      * Main path:
          sum64 = signext(int32 total_xp) + signext(int32 amount);
          total_xp = (sum64 < INT_MAX) ? low32(sum64) : INT_MAX   (no lower clamp!)
          eff = GetEffectiveTotalXP(this)          -> broadcast +0x158 {eff}
          diff = GetDifficulty(this); new_level = CalcLevelForXP(this, eff, diff)
          if new_level > old_level:
              old_row = GetLevelRow(old_level)
              state.level = new_level
              new_row = GetLevelRow(new_level)
              if new_row:
                  old_lp = state.lp; old_max_lp = state.max_lp
                  ApplyLevelRow(new_row)    -> +0xb0 (byte 1) and/or +0xa0 {old,new}
                                               emitted in ApplyLevelRow order
                  lp = max(0, min(new_max_lp, old_lp + max(0, new_max_lp-old_max_lp)))
                  store +0x244; broadcast LP change (+0xc0) {old,lp} if changed
                  if old_row: diff = MakeLevelUpParamDiff(old_row, new_row)
              broadcast level change (+0x148) {old,new}
          if byte[+0x41a] == 0: set 1 and broadcast +0xb0 byte 1
          (only possible when no new row ran, since ApplyLevelRow sets it).
    """
    diff: List[Dict[str, Any]] = []
    old_run = state.run_alcohol_consumed
    state.run_alcohol_consumed = 0
    if amount < 0:
        amount = 0
    if amount <= 0 or rows is None:
        if old_run != 0 and state.broadcast_flag == 0:
            state.broadcast_flag = 1
            state.events.append(("one_shot_flag_broadcast", True))
        return {
            "total_xp": state.total_xp, "effective_xp": None,
            "level": state.level, "leveled_up": False, "level_up_params": diff,
        }
    # 64-bit signed sum, cmovl against INT_MAX, then low-32 store.
    sum64 = int(state.total_xp) + int(amount)
    if sum64 < INT_MAX:
        lo = sum64 & 0xFFFFFFFF
        raw = lo - 0x100000000 if (lo & 0x80000000) else lo
    else:
        raw = INT_MAX
    state.total_xp = raw
    diff_level = get_difficulty(state, rule)  # internal call; arg ignored
    eff = effective_total_xp(raw, diff_level, rule)
    state.events.append(("effective_xp_changed", eff))
    new_level = calc_level_for_xp(eff, diff_level, rows, rule)
    old_level = state.level
    leveled = new_level > old_level
    if leveled:
        old_row = get_level_row(rows, old_level)
        old_lp = s32(state.lp)
        state.level = new_level
        new_row = get_level_row(rows, new_level)
        if new_row is not None:
            old_max_lp = s32(state.max_lp)
            apply_level_row(state, new_row, rule)
            new_max_lp = s32(state.max_lp)
            # 0x144e05691 sub eax, ebx; cmovs (0x144e05693) -> int32 wrap,
            # negative -> 0.  0x144e05697 add eax, r8d wraps old_lp + gain;
            # 0x144e0569a cmp/cmovl takes signed min with new_max_lp (edx);
            # 0x144e056a2 test/cmovg floors negatives at 0.
            gain = max(0, s32(new_max_lp - old_max_lp))
            lp = s32(old_lp + gain)
            lp = min(lp, new_max_lp)
            if lp < 0:
                lp = 0
            if lp != old_lp:
                state.events.append(("lp_changed", (old_lp, lp)))
            state.lp = lp
            if old_row is not None:
                diff = make_level_up_param_diff(old_row, new_row)
        state.events.append(("level_changed", (old_level, new_level)))
    if state.broadcast_flag == 0:
        state.broadcast_flag = 1
        state.events.append(("one_shot_flag_broadcast", True))
    return {
        "total_xp": state.total_xp,
        "effective_xp": eff,
        "level": state.level,
        "leveled_up": leveled,
        "level_up_params": diff,
    }


def get_difficulty_preview(
    state: PlayerState,
    difficulty: int,
    rows: Optional[Sequence[Dict[str, int]]],
    rule: Optional[Rule],
) -> List[int]:
    """GetDifficultyPreview 0x144e0abb0 -> 12 int32 values.

    [0] Level           = clamp((rows? CalcLevelForXP(eff): state.level), 1, MaxLevel)
    [1] MaxLevel        = GetMaxPlayerLevel()
    [2] EffectiveTotalXP= GetEffectiveTotalXP(state.total_xp)
    [3] Coin            = state.coin (+0x238)
    [4] AlcoholMax      = max(0, min(rule+0xf8 or INT_MAX, row.AlcoholMax))
    [5] LP              = row.LP (raw)
    [6] TrickCount      = row.TrickCount (raw, NOT clamped to 5; observed at 0x144e0ac8f)
    [7] HandLimit       = max(0, row.HandLimit)
    [8..11] Bonuses     = max(0, s32(preview[4..7] - level-1 row value))
                           (for AlcoholMax the level-1 row value is itself capped/clamped;
                            HandLimit level-1 is clamped >=0; LP/Trick raw).
                           The exe computes each delta with a 32-bit ``sub``
                           followed by ``cmovs`` (0x144e0acc6/0x144e0accb,
                           0x144e0acce/0x144e0acd5, 0x144e0acde/0x144e0ace2,
                           0x144e0acf1/0x144e0acf3): the difference wraps to
                           int32 first and is then replaced by 0 when its sign
                           bit is set.
    If the preview or level-1 row is null, remaining fields are 0.
    """
    difficulty = int(difficulty) & 0xFF  # movzx esi, r8b at 0x144e0abd0
    cap = rule.max_alcohol_max if rule is not None else INT_MAX
    max_level = max_player_level(rows, rule)
    eff = effective_total_xp(state.total_xp, difficulty, rule)
    coin = state.coin
    if rows is not None:
        raw_level = calc_level_for_xp(eff, difficulty, rows, rule)
    else:
        raw_level = state.level
    level = max(1, min(raw_level, max_level))
    out = [level, max_level, eff, coin, 0, 0, 0, 0, 0, 0, 0, 0]
    row = get_level_row(rows, level)
    if row is None:
        return out
    alcohol_max = max(0, min(cap, row["AlcoholMax"]))
    out[4] = alcohol_max
    out[5] = row["LP"]
    out[6] = row["TrickCount"]
    out[7] = max(0, row["HandLimit"])
    row1 = get_level_row(rows, 1)
    if row1 is None:
        return out
    base_alc = max(0, min(cap, row1["AlcoholMax"]))
    out[8] = max(0, s32(out[4] - base_alc))
    out[9] = max(0, s32(out[5] - row1["LP"]))
    out[10] = max(0, s32(out[6] - row1["TrickCount"]))
    out[11] = max(0, s32(out[7] - max(0, row1["HandLimit"])))
    return out


# ---------------------------------------------------------------------------
# Coin functions
# ---------------------------------------------------------------------------

def _add_coin_helper(state: PlayerState, edx: int, rule: Optional[Rule], broadcast_gain: bool) -> int:
    """AddCoinHelper 0x144e12820 (shared by AddCoin 0x144d1b310 and SetCoin 0x144d28010).

    cap = rule ? int32[rule+0xe4] : INT_MAX; new = max(0, min(cap, edx)).
    If new == old the helper returns immediately: no store, no +0x40 broadcast,
    no COIN_ZERO/COIN_EARNED events and no +0x41a one-shot broadcast.
    Otherwise store +0x238, broadcast +0x40 {old,new}; if a listener context is
    resolvable: old>0 && new==0 -> FName COIN_ZERO (0x14793cbd8), and
    (r8b=broadcast_gain) && new>old -> FName COIN_EARNED (0x14793cbf0) with
    amount new-old; finally if byte[+0x41a]==0 set 1 and broadcast +0xb0 {1}.
    """
    old = int(state.coin)
    cap = rule.max_coins if rule is not None else INT_MAX
    new = max(0, min(cap, int(edx)))
    if new == old:
        return new
    state.coin = new
    state.events.append(("coin_changed_0x40", (old, new)))
    if old > 0 and new == 0:
        # 0x144e128c6 mov r8d, 1 (AddSaveStat value); SetCoin wrapper
        # 0x144e12810 also sets r8b=1.
        state.events.append(("COIN_ZERO", {"fname_va": 0x14793CBD8, "value": 1}))
    if broadcast_gain and new > old:
        state.events.append(("COIN_EARNED", {
            "fname_va": 0x14793CBF0, "amount": new - old}))
    if state.broadcast_flag == 0:
        state.broadcast_flag = 1
        state.events.append(("one_shot_flag_broadcast", True))
    return new


def add_coin(state: PlayerState, delta: int, rule: Optional[Rule], broadcast_gain: bool = True) -> int:
    """AddCoin thunk 0x144d1b310 -> wrapper 0x144e12810 -> AddCoinHelper 0x144e12820.

    Thunk: sum64 = signext(int32[state+0x238]) + signext(int32 delta);
    rax = (sum64 < INT_MAX) ? sum64 : INT_MAX;
    edx = (rax > INT_MIN) ? low32(rax) : INT_MIN  == clamp(sum64, INT_MIN, INT_MAX).
    """
    d = int(delta) & 0xFFFFFFFF
    if d & 0x80000000:
        d -= 0x100000000
    coin = int(state.coin) & 0xFFFFFFFF
    if coin & 0x80000000:
        coin -= 0x100000000
    pre = _clamp_i32(coin + d)
    return _add_coin_helper(state, pre, rule, broadcast_gain)


def set_coin(state: PlayerState, value: int, rule: Optional[Rule]) -> int:
    """SetCoin thunk 0x144d28010 -> wrapper 0x144e12810(r8b=1) -> AddCoinHelper."""
    v = int(value) & 0xFFFFFFFF
    if v & 0x80000000:
        v -= 0x100000000
    return _add_coin_helper(state, v, rule, True)


def get_excess_alcohol(fam: Optional[Dict[str, int]]) -> int:
    """GetExcessAlcohol 0x144daa4d0: signed int32 max(0, +0x124 - +0x12c)."""
    if fam is None:
        return 0
    d = s32(s32(int(fam["alcohol"])) - s32(int(fam["alcohol_max"])))
    return d if d > 0 else 0


def is_fam_overkill(fam: Optional[Dict[str, int]], player_status: Optional[Dict[str, Any]], rule: Optional[Rule]) -> bool:
    """IsFamOverkill 0x144df26b0.

    fam: {'alcohol': +0x124, 'alcohol_max': +0x12c} or None (component missing).
    player_status: {'byte_0x120': int} or None (status/component missing).
    margin = rule ? max(1, rule+0xec) : 10.
    True iff fam component present, player status component present,
    excess >= margin and player_status.byte_0x120 == 0.
    """
    if fam is None or player_status is None:
        return False
    excess = get_excess_alcohol(fam)
    margin = max(1, rule.overkill_margin) if rule is not None else 10
    return excess >= margin and int(player_status["byte_0x120"]) == 0


def apply_coin_gained_multiplier(reward: int, mult_a: float, mult_b: float) -> int:
    """ApplyCoinGainedMultiplier 0x144deb5f0.

    edx = s32 reward; if reward <= 0 returns reward unchanged (signed).
    x = f32[this+0x398], y = f32[this+0x3a0]; each passes _finite && >= 0 else
    falls back to 1.0f (0x146926338).
    SSE order: z = (double(reward) * double(x)) * double(y);
    floor(z) (roundpd imm=1), minsd 2147483647.0, maxsd 0.0, cvttsd2si.
    """
    reward = s32(reward)
    if reward <= 0:
        return reward
    a = _f32_finite_nonneg_or_one(mult_a)
    b = _f32_finite_nonneg_or_one(mult_b)
    return _floor_clamp_i32((float(reward) * float(a)) * float(b))


def calc_victory_coin_reward(
    fam: Optional[Dict[str, int]],
    player: Optional[Dict[str, int]],
    level_multiplier: Optional[int],
    rule: Optional[Rule],
    mult_a: float = 1.0,
    mult_b: float = 1.0,
    player_status: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """CalcVictoryCoinReward 0x144ded2b0.

    fam/player components expose +0x124 current alcohol; level_multiplier is the
    level asset IntProperty +0x54 (None -> fallback 2; negative -> 0).
    base = mult * (fam_alcohol + player_alcohol); if IsFamOverkill add
    excess * max(0, rule+0xf0 or 5); floor+clamp; then ApplyCoinGainedMultiplier
    with this+0x398 and this+0x3a0.
    """
    fam_alc = s32(int(fam["alcohol"])) if fam is not None else 0
    player_alc = s32(int(player["alcohol"])) if player is not None else 0
    if level_multiplier is None:
        mult = GAME_LEVEL_VICTORY_COIN_MULTIPLIER_FALLBACK  # 2
    else:
        mult = s32(int(level_multiplier))
        if mult < 0:
            mult = 0
    # eax = playerAlcohol + famAlcohol is a 32-bit LEA (wraps); movsxd rcx, eax;
    # rbp = int64(mult) * int64(alc_sum).
    alc_sum = s32(player_alc + fam_alc)
    base = s64(int(mult) * int(alc_sum))
    overkill = is_fam_overkill(fam, player_status, rule)
    if overkill:
        excess = get_excess_alcohol(fam)
        if rule is not None:
            per = s32(rule.overkill_coin_per_alcohol)
            if per < 0:
                per = 0
        else:
            per = 5
        base = s64(base + s64(int(per) * int(excess)))
    floored = _floor_clamp_i32(float(base))
    final = apply_coin_gained_multiplier(floored, mult_a, mult_b)
    return {
        "multiplier": mult,
        "alcohol_sum": alc_sum,
        "base": base,
        "overkill": overkill,
        "pre_multiplier_reward": floored,
        "reward": final,
    }


def calc_drink_deck_bonus(
    components: Sequence[Optional[Dict[str, Any]]],
    mult_a: float = 1.0,
    mult_b: float = 1.0,
) -> Dict[str, int]:
    """CalcDrinkDeckBonus 0x144decde0.

    components[i] exposes +0x4c alcohol (int) and +0x48 isSpecial (byte != 0;
    exe 0x144deceb6 ``cmp byte ptr [rsi+0x48], 0``, so only the low 8 bits
    count: 256/512/0x10000 -> 0, 257 -> 1).
    sum = sum(alcohol); special = count(isSpecial); same = max multiplicity of
    an alcohol value.  base = sum + 5*special; if same==2 base2 =
    trunc_to_i32(double(base)*1.5); if same==3 base2 = int32(base*2); else base.
    bonus = max(0, base2); if bonus>0: floor(bonus * a * b) clamped [0,INT_MAX]
    (a/b float32 finite && >=0 else 1.0).
    """
    total = 0
    special = 0
    counts: Dict[int, int] = {}
    for comp in components:
        if comp is None:
            continue
        alc = s32(int(comp["alcohol"]))
        total = s32(total + alc)
        if int(comp.get("is_special", 0)) & 0xFF:
            special += 1
        counts[alc] = counts.get(alc, 0) + 1
    same = max(counts.values()) if counts else 0
    base = s32(total + 5 * special)  # lea edx,[rax+rcx*4]; add edx,ecx
    if same == 2:
        scaled = _trunc_i32_from_double(float(base) * 1.5)  # cvtdq2pd, mulsd 1.5, cvttsd2si
    elif same == 3:
        scaled = s32(base + base)                           # add edx, edx
    else:
        scaled = base
    bonus = scaled if scaled > 0 else 0
    if bonus > 0:
        a = _f32_finite_nonneg_or_one(mult_a)
        b = _f32_finite_nonneg_or_one(mult_b)
        bonus = _floor_clamp_i32((float(bonus) * float(a)) * float(b))
    return {
        "sum_alcohol": total,
        "special_count": special,
        "same_alcohol_count": same,
        "bonus": bonus,
    }


# ---------------------------------------------------------------------------
# Signed text / rank functions
# ---------------------------------------------------------------------------

def make_signed_number_text(value: int, leading_space: bool) -> str:
    """MakeSignedNumberText 0x144e57270.

    digits = FText::AsNumber(abs64(value)) with Options=nullptr and an empty
    TargetCulture. 0x1411f23c0 resolves the default culture, calls vtable+0x80
    for its number formatter and, because Options==nullptr, copies the
    FNumberFormattingOptions at formatter+0x8c. The formatter constructor
    0x1411b7960 calls 0x1411e52f0, which writes FNumberFormattingOptions::
    Default (UseGrouping=1, MinIntegralDigits=1, MaxIntegralDigits=324,
    MinFractionalDigits=0, MaxFractionalDigits=3). The number builder
    0x1411cc9f0 tests options+1 and 0x1411ccb50 inserts the culture group
    separator [formatter+0x70] every 3 digits; for the en/invariant default
    culture that separator is ',' (fallback constants 0x2c/0x2e at
    0x1411c14ad/0x1411c150f). sign = '+' if value>=0 else '-'; prefix = ' '
    if leadingSpace else ''; returns Format("{0}{1}{2}", sign, prefix, digits).
    Verified by tools/rev/p16_agent45_signed_number_exe_probe.py (static +
    Unicorn number-builder scenarios).
    """
    value = int(value)
    raw_digits = str(abs(value))
    groups = []
    for index, ch in enumerate(raw_digits):
        if index and (len(raw_digits) - index) % 3 == 0:
            groups.append(",")
        groups.append(ch)
    digits = "".join(groups)
    sign = "+" if value >= 0 else "-"
    prefix = " " if leading_space else ""
    return f"{sign}{prefix}{digits}"


def build_rank_thresholds(item: Dict[str, Any], max_alcohol: int) -> List[int]:
    """BuildRankThresholds 0x144dcfc10(item rcx, out int32[4] rdx, maxAlcohol r8d).

    count = len(RankRequiredAlcohol) (item+0x98).
    count == 0:
      base = item.RequiredAlcohol (item+0x84).
      percentage byte (item+0x88) == 0 -> [base, base, base, base] (NO clamp;
      a negative scalar stays negative).
      percentage && max_alcohol <= 0 -> [0,0,0,0].
      percentage otherwise:
        X = f32(f32(f32(max_alcohol) * 0.02f) * f32(base))
        v = -(cvtss2si(f32(-0.5f - X)) >> 1); out = [v,v,v,v]
        (constants 0.146926430=-0.5f, 0x146a81350=0.02f; unexercised by shipped
        items but exercised by synthetic vectors).
    count != 0:
      offset_mode = (byte[item+0xa0] == 1) (OffsetFromAlcoholMax).
      For i=0..3: idx = min(count-1, i); v = s32(arr[idx]);
        if offset_mode: v = (max_alcohol <= 0) ? 0 : s32(v + max_alcohol);
        if v < 0: v = 0;
      out[0]=v0; out[i] = max(out[i-1], v_i) (cumulative monotonic max).
    """
    arr = [int(x) for x in (item.get("rank_required_alcohol") or [])]
    count = len(arr)
    max_alcohol = s32(int(max_alcohol))
    if count == 0:
        base = s32(int(item.get("required_alcohol") or 0))
        if not bool(item.get("rank_required_alcohol_percent", False)):
            return [base, base, base, base]
        if max_alcohol <= 0:
            return [0, 0, 0, 0]
        x = f32(f32(f32(float(max_alcohol)) * f32(0.02)) * f32(float(base)))
        y = f32(f32(-0.5) - x)
        v = -(round(y) >> 1)
        return [v, v, v, v]
    offset_mode = parse_rank_mode(item.get("mode", 0)) == 1

    def raw_val(idx: int) -> int:
        v = s32(arr[idx])
        if offset_mode:
            if max_alcohol <= 0:
                return 0
            v = s32(v + max_alcohol)
        return 0 if v < 0 else v

    out = [raw_val(0)]
    for i in (1, 2, 3):
        out.append(max(out[-1], raw_val(min(count - 1, i))))
    return out


def is_pct_or_offset_mode(item: Dict[str, Any]) -> int:
    """IsPctOrOffsetMode 0x144dd0190: count==0 ? byte[+0x88] : byte[+0xa0]==1."""
    arr = item.get("rank_required_alcohol") or []
    if len(arr) == 0:
        return 1 if bool(item.get("rank_required_alcohol_percent", False)) else 0
    return 1 if parse_rank_mode(item.get("mode", 0)) == 1 else 0


def rank_req_value(thr: int, scale: float, base: int, adj: int) -> int:
    """Shared threshold->required-alcohol formula.

    Used by GetEffectiveTrickRank (0x144dce7df..), GetEffectiveTrickRequiredAlcohol
    (0x144dce978..) and RankAlcoholFromThreshold 0x144df1890:
      two_scale = f32(f32(scale) + f32(scale))
      prod      = f32(f32(s32(thr)) * two_scale)
      x         = f32(-0.5f - prod)          # 0x146926430 is -0.5f (NOT 1.0f)
      raw       = cvtss2si(x)                # round-nearest-even
      req       = s32(s32(base) - (raw >> 1))
      if adj != 0: req = max(0, s32(req + s32(adj)))
      (adj == 0 leaves negative requirements unclamped)
    """
    scale = f32(scale)
    two_scale = f32(scale + scale)
    prod = f32(f32(float(s32(int(thr)))) * two_scale)
    x = f32(f32(-0.5) - prod)
    eax = _round_half_even_f32(x) >> 1
    ecx = s32(s32(int(base)) - eax)
    adj = s32(int(adj))
    if adj != 0:
        eax = s32(ecx + adj)
        return 0 if eax < 0 else eax
    return ecx


def rank_adjustment_helper(
    this_present: bool,
    item: Optional[Dict[str, Any]],
    owner_present: bool,
    owner_228_present: bool,
    soul_subsystem_present: bool,
    soul_field_2bc: int,
    is_fam_skill: bool,
) -> int:
    """RankAdjustmentHelper 0x144dce9d0(this rcx, param rdx).

    Returns 0 if this/item is null, IsPctOrOffsetMode(item) != 0,
    IsFamSkillItemAsset(item) != 0, owner (vtable+0x170) or [owner+0x228]
    missing, or the BCS_SoulSubsystem lookup (class 0x144cff6e0) fails.
    Otherwise reads soul+0x2b0..+0x2c8, calls 0x141189300 with the 16-byte
    constant at 0x14692ab90 and returns the saved original int32 [soul+0x2bc]
    unchanged.
    """
    if not this_present or item is None:
        return 0
    if is_pct_or_offset_mode(item) != 0:
        return 0
    if is_fam_skill:
        return 0
    if not owner_present or not owner_228_present:
        return 0
    if not soul_subsystem_present:
        return 0
    return s32(int(soul_field_2bc))


def get_effective_trick_rank(
    this_present: bool,
    item: Optional[Dict[str, Any]],
    stored_rank: int,
    progress_present: bool,
    owner_present: bool,
    owner_228_present: bool,
    main_present: bool,
    player_present: bool,
    status_present: bool,
    current_alcohol: int,
    max_alcohol: int,
    scale: float,
    sign_base: int,
    soul_subsystem_present: bool = False,
    soul_field_2bc: int = 0,
    is_fam_skill: bool = False,
) -> int:
    """GetEffectiveTrickRank 0x144dce5f0(this rcx, param rdx).

    stored = (this && owner && owner+0x228 && progress)
             ? GetSkillRank(progress, item+0x34) : 0
    if !this || !item -> 0
    if IsFamSkillItemAsset(item) -> return stored (no clamp; can be <0 or >3)
    if !owner -> return stored
    if !main || !main+0xb0 || !playerStatus(+0x340) -> return stored
    currentAlcohol = [status+0x124]; scale = f32[main+0x47c];
    sign_base = int32[main+0x488]; adj = RankAdjustmentHelper(this,item);
    thresholds = BuildRankThresholds(item, [status+0x12c])
    r = clamp(stored, 0, 3); if r <= 0 -> 0
    for rank=r..1:
      req = rank_req_value(thresholds[rank], scale, sign_base, adj)
      if currentAlcohol >= req: return rank
    return 0
    """
    if not this_present or item is None:
        return 0
    stored = s32(int(stored_rank)) if (owner_present and owner_228_present and progress_present) else 0
    if is_fam_skill:
        return stored
    if not owner_present:
        return stored
    if not main_present or not player_present or not status_present:
        return stored
    adj = rank_adjustment_helper(
        this_present, item, owner_present, owner_228_present,
        soul_subsystem_present, soul_field_2bc, is_fam_skill)
    thresholds = build_rank_thresholds(item, max_alcohol)
    r = min(3, stored)
    if r < 0:
        r = 0
    if r <= 0:
        return 0
    current = s32(int(current_alcohol))
    while r > 0:
        req = rank_req_value(thresholds[min(3, r)], scale, sign_base, adj)
        if current >= req:
            return r
        r -= 1
    return 0


def get_effective_trick_required_alcohol(
    this_present: bool,
    item: Optional[Dict[str, Any]],
    stored_rank: int,
    progress_present: bool,
    owner_present: bool,
    owner_228_present: bool,
    main_present: bool,
    player_present: bool,
    status_present: bool,
    current_alcohol: int,
    max_alcohol: int,
    scale: float,
    sign_base: int,
    soul_subsystem_present: bool = False,
    soul_field_2bc: int = 0,
    is_fam_skill: bool = False,
) -> int:
    """GetEffectiveTrickRequiredAlcohol 0x144dce860(this rcx, param rdx).

    - null item -> 0
    - rank = GetEffectiveTrickRank(...)
    - live player status (main && player && status):
        thresholds = BuildRankThresholds(item, max_alcohol); scale/base from main
      else main resolved but player/status missing:
        thresholds = BuildRankThresholds(item, 0); still uses main scale/base
      else (no main resolved):
        thresholds = BuildRankThresholds(item, 0); scale = 1.0f (0x146926338), base = 0
    - adj = RankAdjustmentHelper(this,item)
    - idx = clamp(rank, 0, 3)
    - return rank_req_value(thresholds[idx], scale, base, adj)
    """
    if item is None:
        return 0
    rank = get_effective_trick_rank(
        this_present, item, stored_rank, progress_present, owner_present,
        owner_228_present, main_present, player_present, status_present,
        current_alcohol, max_alcohol, scale, sign_base, soul_subsystem_present,
        soul_field_2bc, is_fam_skill)
    main_resolved = this_present and owner_present and main_present
    live = main_resolved and player_present and status_present
    if live:
        thresholds = build_rank_thresholds(item, max_alcohol)
        sc, base = scale, sign_base
    elif main_resolved:
        thresholds = build_rank_thresholds(item, 0)
        sc, base = scale, sign_base
    else:
        thresholds = build_rank_thresholds(item, 0)
        sc, base = 1.0, 0
    adj = rank_adjustment_helper(
        this_present, item, owner_present, owner_228_present,
        soul_subsystem_present, soul_field_2bc, is_fam_skill)
    idx = min(3, s32(int(rank)))
    if idx < 0:
        idx = 0
    return rank_req_value(thresholds[idx], sc, base, adj)


def get_skill_rank_from_map(rank_map: Dict[int, int], skill_id: int) -> int:
    """GetSkillRankFromMap 0x144e0b7f0: open-addressed map, default 0."""
    return int(rank_map.get(int(skill_id), 0))


def rank_up_skill(rank_map: Dict[int, int], skill_id: int) -> int:
    """RankUpSkill 0x144e0e920: newRank=clamp(old+1,0,3); SetSkillRank; return new rank."""
    if int(skill_id) == 0:
        return 0
    old = get_skill_rank_from_map(rank_map, skill_id)
    new = max(0, min(3, old + 1))
    if new != old:
        if new == 0:
            rank_map.pop(int(skill_id), None)
        else:
            rank_map[int(skill_id)] = new
    return new


def reset_skill_rank(rank_map: Dict[int, int], skill_id: int) -> int:
    """ResetSkillRank 0x144e11620 -> SetSkillRank(this, skill_id, 0)."""
    if int(skill_id) == 0:
        return 0
    rank_map.pop(int(skill_id), None)
    return 0


def set_skill_rank(rank_map: Dict[int, int], skill_id: int, rank: int) -> int:
    """SetSkillRank 0x144e12b50: skillID==0 no-op; rank=clamp(rank,0,3);
    updates map (removing entry when rank==0); returns new rank."""
    if int(skill_id) == 0:
        return 0
    new = max(0, min(3, int(rank)))
    old = get_skill_rank_from_map(rank_map, skill_id)
    if new == old:
        return new
    if new == 0:
        rank_map.pop(int(skill_id), None)
    else:
        rank_map[int(skill_id)] = new
    return new


# ---------------------------------------------------------------------------
# Difficulty / GrowthScreen result-flow helpers
# ---------------------------------------------------------------------------

def get_difficulty(state: PlayerState, rule: Optional[Rule], demo_build: bool = False) -> int:
    """GetDifficulty 0x144e0aad0.

    ShippingDemoFlag (0x144480680) returns 0 in the shipped exe.
      if ShippingDemoFlag(): return 0
      if rule != null and int32[rule+0x120] > 1 and int32[state+0x19c] == int32[rule+0x120]:
          return 1 (Hard)   # final game level is forced Hard
      return byte[state+0x254]  # persisted difficulty selection
    """
    if demo_build:
        return 0
    if rule is not None:
        count = rule.game_level_count
        if count > 1 and int(state.current_game_level) == count:
            return DIFFICULTY_HARD
    return int(state.difficulty) & 0xFF


def resolve_retry_button_text(
    hide_retry_button: bool,
    override_text: Optional[str],
    default_text: str,
) -> str:
    """ResolveRetryButtonText 0x144e65ec0.

    if byte[this+0x340] (bHideRetryButton) != 0 -> static empty FText
    (0x1411ffe80 / 0x1488121d0);
    else if FText override at this+0x330 is non-empty (0x141205d30 false) ->
      override;
    else default FText argument.
    """
    if hide_retry_button:
        return ""
    if override_text:
        return override_text
    return default_text


def is_level_up_only(flag_byte_0x328: int) -> bool:
    """IsLevelUpOnly exec 0x144d23aa0: movzx eax, byte [rcx+0x328]."""
    return bool(flag_byte_0x328 & 0xFF)


def set_level_up_only(flag_byte_0x328: int, value: bool) -> int:
    """SetLevelUpOnly 0x144e65f50: mov [rcx+0x328], dl; ret."""
    return (int(flag_byte_0x328) & ~0xFF) | (1 if value else 0)


def challenge_check(
    subsystem_present: bool,
    challenge_flag_3f0: int,
    demo_build: bool = False,
) -> bool:
    """ChallengeCheck 0x144e0c370: !ShippingDemoFlag() && byte[sub+0x3f0]==1."""
    if demo_build or not subsystem_present:
        return False
    return (int(challenge_flag_3f0) & 0xFF) == 1


def get_retry_open_level_options(
    has_gi: bool = True,
    has_subsystem: bool = True,
    challenge_flag_3f0: int = 0,
    continue_flag_1b7: int = 0,
    flag_1d4: int = 0,
    flag_1b5: int = 0,
    demo_build: bool = False,
) -> str:
    """GetRetryOpenLevelOptions helper 0x144e65a70.

    no GameInstance (0x143d87310 null) or no subsystem (0x144da8e20 null)
      -> "From=NewGame?" (literal 0x14793e988);
    ChallengeCheck(sub) true -> "" (static empty FString);
    byte[sub+0x1b7] != 0 -> "From=Continue?" (literal 0x14793e968);
    byte[sub+0x1d4] != 0 or byte[sub+0x1b5] != 0 -> "";
    else -> "From=NewGame?".
    """
    if not has_gi or not has_subsystem:
        return "From=NewGame?"
    if challenge_check(has_subsystem, challenge_flag_3f0, demo_build):
        return ""
    if int(continue_flag_1b7) & 0xFF:
        return "From=Continue?"
    if (int(flag_1d4) & 0xFF) or (int(flag_1b5) & 0xFF):
        return ""
    return "From=NewGame?"


def setup_challenge_game_over(
    has_gi: bool = True,
    has_subsystem: bool = True,
    challenge_flag_3f0: int = 0,
    post_action_fn=None,
    post_action_returns: bool = False,
    demo_build: bool = False,
    flag_0x341: bool = False,
) -> Dict[str, Any]:
    """SetupChallengeGameOver 0x144e65fd0(this rcx).

    resolve GI 0x143d87310 -> subsystem 0x144da8e20; if either is null or
    ChallengeCheck(sub) is false: flag +0x341 is unchanged and the function
    returns false.  Otherwise byte[this+0x341]=1, call 0x144e106f0(sub); when
    that returns true call 0x144e06a20(sub); returns byte[this+0x341].
    """
    flag = bool(flag_0x341)
    if not has_gi or not has_subsystem:
        return {"flag_after": flag, "return": False, "post_action_invoked": False}
    if not challenge_check(has_subsystem, challenge_flag_3f0, demo_build):
        return {"flag_after": flag, "return": False, "post_action_invoked": False}
    flag = True
    if post_action_fn is not None:
        reset = bool(post_action_fn())
    else:
        reset = bool(post_action_returns)
    return {"flag_after": flag, "return": True, "post_action_invoked": reset}


def notify_growth_finished(already_notified: bool, delegates: Sequence[Any]) -> Dict[str, Any]:
    """NotifyGrowthFinished helper 0x144e65e80.

    if byte[this+0x390] != 0 return immediately.  Else set +0x390=1, clear
    primary OnGrowthFinished delegate (+0x350), copy dynamic delegate entries
    (+0x380, count +0x388), invoke each non-null entry via vtable+0x250, clear
    the array (0x141486b20).
    """
    if already_notified:
        return {"notified": True, "invoked": [], "delegate_cleared": False,
                "array_cleared": False}
    invoked = [d for d in delegates if d is not None]
    return {"notified": True, "invoked": invoked, "delegate_cleared": True,
            "array_cleared": True}


def apply_game_over_growth(conds: Sequence[bool]) -> Dict[str, Any]:
    """ApplyGameOverGrowth helper 0x144e05ce0.

    conds = [byte[+0x1b8], byte[+0x1b6], ptr[+0x1c8], class_flags_allow,
             ptr[+0x3d8]].  All five true -> copy 0x100 bytes [1c8+0x280] ->
    [3d8+0x280] (0x144e04cb0); elif ptr[+0x3d8] -> reset [3d8+0x280] with
    zeroed 0x100-byte struct (0x144e04bc0); else no widget.  Always sets
    byte[+0x41c]=1 and returns zeroed 0x38-byte status with +0x2c=0x80,
    +0x30=-1.
    """
    c = [bool(x) for x in conds]
    while len(c) < 5:
        c.append(False)
    if c[0] and c[1] and c[2] and c[3] and c[4]:
        path = "copy_0x100_from_1c8_plus_0x280_to_3d8_plus_0x280"
    elif c[4]:
        path = "reset_zero_0x100_at_3d8_plus_0x280"
    else:
        path = "no_widget"
    return {"path": path, "sets_0x41c": True, "status_0x2c": 128, "status_0x30": -1}


# ---------------------------------------------------------------------------
# U15 GameLevel advance chain (agent-36 verified; cooked levels normalized)
# ---------------------------------------------------------------------------

def get_max_game_level(rule: Optional[Rule]) -> int:
    """GetMaxGameLevel 0x144e0b640: rule ? max(1, int32[rule+0x120]) : 1."""
    if rule is None:
        return 1
    return max(1, rule.game_level_count)


def get_game_level_data(levels: Sequence[Dict[str, Any]], level: int) -> Optional[Dict[str, Any]]:
    """GetGameLevelData 0x144e0aec0: 1-based lookup in rule+0x118 (array of 5 refs)."""
    if level < 1 or level > len(levels):
        return None
    return levels[level - 1]


class SearchState:
    """SearchMode view on the fields touched by the U15 advance chain."""

    def __init__(self, owned: Optional[Sequence[str]] = None,
                 ever: Optional[Sequence[str]] = None,
                 known_keys: Optional[Sequence[str]] = None):
        self.owned: List[str] = list(owned or [])       # +0xc8 key-id array
        self.ever: List[str] = list(ever or [])         # +0xd8 ever-owned array
        self.pending: List[str] = []                    # +0xe8 pending grant array
        self.script_approval = False                    # +0x31a latch
        self.known_keys = set(known_keys or [])         # +0x370 TSet from key items
        self.events: List[str] = []


class GameProgress:
    """PlayerProgressSubsystem GameLevel fields touched by the U15 chain."""

    def __init__(self, current_level: int = 1, win_count: int = 0,
                 round_index: int = 0, cleared_round: int = 0,
                 skip_resource: int = 0, disable_auto_advance: bool = False,
                 pending_win: int = 0, pending_flag: bool = False,
                 retry_continue_level: int = 0, challenge_bgm_level: int = 0,
                 upcoming_level_hint: int = 0):
        self.current_level = current_level            # +0x19c
        self.win_count = win_count                    # +0x274
        self.round_index = round_index                # +0x26c
        self.cleared_round = cleared_round            # +0x270
        self.skip_resource = skip_resource            # +0x238 (challenge skip coins)
        self.disable_auto_advance = disable_auto_advance  # +0x319
        self.pending_win = pending_win                # +0x1dc
        self.pending_flag = pending_flag              # +0x1e0
        self.retry_continue_level = retry_continue_level  # +0x1b0
        self.challenge_bgm_level = challenge_bgm_level    # +0x1e4
        self.upcoming_level_hint = upcoming_level_hint    # +0x1d8
        self.level_advanced_this_start = False        # MainGame +0x45a
        self.round_wins: Dict[int, int] = {}
        self.events: List[str] = []


def evaluate_advance_condition(
    levels: Sequence[Dict[str, Any]],
    sm: SearchState,
    prog: GameProgress,
    extra_wins: int = 0,
) -> bool:
    """EvaluateAdvanceCondition 0x144e2e820.

    level = min(current, max), asset = GetGameLevelData(level); requires
    AdvanceCondition.bEnabled (+0x90).  If bRequireScriptApproval (+0x91)==0
    requires RequiredLevelWinCount (+0xa8) <= winCount (+0x274) + extra_wins;
    else requires SearchMode+0x31a != 0.  Every RequiredKeyItems (+0x98)
    resolved key ID (+0x2c) must be in owned list (+0xc8) in BOTH branches.
    """
    level = min(prog.current_level, len(levels))
    asset = get_game_level_data(levels, level)
    if asset is None:
        return False
    ac = asset["norm"]["advance_condition"]
    if not ac["bEnabled"]:
        return False
    if not ac["bRequireScriptApproval"]:
        if ac["RequiredLevelWinCount"] > prog.win_count + extra_wins:
            return False
    else:
        if not sm.script_approval:
            return False
    for key in ac["RequiredKeyItems"]:
        if key not in sm.owned:
            return False
    return True


def is_final_level_cleared(
    levels: Sequence[Dict[str, Any]], sm: SearchState, prog: GameProgress,
) -> bool:
    """IsFinalLevelCleared 0x144e2e9b0."""
    max_level = len(levels)
    if max_level <= 0:
        return False
    if prog.current_level < max_level:
        return False
    return evaluate_advance_condition(levels, sm, prog, 0)


def set_current_game_level(
    levels: Sequence[Dict[str, Any]], prog: GameProgress, n: int,
) -> bool:
    """SetCurrentGameLevel 0x144e12940: clamp 1..max; if changed store +0x19c,
    reset winCount +0x274=0, broadcast +0x120 {old,new}, mark dirty +0xb0."""
    limit = max(1, len(levels))
    n = max(1, min(int(n), limit))
    if n == prog.current_level:
        return False
    old = prog.current_level
    prog.current_level = n
    prog.win_count = 0
    prog.events.append(f"broadcast +0x120 {{{old},{n}}}")
    prog.events.append("mark_dirty +0xb0")
    return True


def remove_key_item(sm: SearchState, key: str) -> bool:
    """RemoveKeyItem 0x144e342a0 helper: remove all occurrences, broadcast +0x58."""
    before = len(sm.owned)
    sm.owned = [k for k in sm.owned if k != key]
    if len(sm.owned) != before:
        sm.events.append(f"broadcast +0x58 key={key} removed")
        return True
    return False


def try_advance_game_level_on_round_start(
    levels: Sequence[Dict[str, Any]], sm: SearchState, prog: GameProgress,
) -> int:
    """TryAdvanceGameLevelOnRoundStart 0x144e35b20.

    guard progress+0x319==0; old=CurrentGameLevel(+0x19c); if old<max &&
    EvaluateAdvanceCondition(extraWins=0): SetCurrentGameLevel(old+1).  If the
    level changed: the NEW level asset's KeyItemsLostOnLevelStart removes every
    listed key from owned (+0xc8); MainGame+0x45a LevelAdvanced set; search
    latch +0x31a cleared; returns 1.  If unchanged: latch +0x31a is still
    cleared and 0 is returned.
    """
    if prog.disable_auto_advance:
        return 0
    old = prog.current_level
    if old < len(levels) and evaluate_advance_condition(levels, sm, prog, 0):
        set_current_game_level(levels, prog, old + 1)
    if prog.current_level != old:
        asset = get_game_level_data(levels, prog.current_level)
        assert asset is not None
        for key in asset["norm"]["key_items_lost_on_level_start"]:
            remove_key_item(sm, key)
        sm.script_approval = False
        prog.level_advanced_this_start = True
        prog.events.append(f"level_advanced {old}->{prog.current_level} clear_script_approval")
        return 1
    sm.script_approval = False
    return 0


def _is_final_level_of_multi_level_run(
    levels: Sequence[Dict[str, Any]], prog: GameProgress,
) -> bool:
    return len(levels) > 1 and prog.current_level == len(levels)


def get_returnable_key_items_on_current_win(
    levels: Sequence[Dict[str, Any]], prog: GameProgress,
) -> List[str]:
    """GetReturnableKeyItemsOnCurrentWin helper.

    target = winCount(+0x274) + (clearedRound(+0x270) < roundIndex(+0x26c) ? 1:0);
    collect KeyItems from KeyItemsReturnedOnWin entries whose LevelWinCount==target.
    """
    asset = get_game_level_data(levels, prog.current_level)
    if asset is None:
        return []
    target = prog.win_count + (1 if prog.cleared_round < prog.round_index else 0)
    out: List[str] = []
    for entry in asset["norm"]["key_items_returned_on_win"]:
        if entry["level_win_count"] != target:
            continue
        for key in entry["key_items"]:
            if key and key not in out:
                out.append(key)
    return out


def grant_key_item(
    levels: Sequence[Dict[str, Any]], sm: SearchState, prog: GameProgress, key: str,
) -> int:
    """GrantKeyItem 0x144e2e240: blocked on final level of a multi-level run;
    unknown key -> 0; else add owned/ever and broadcast +0x58, return 1."""
    if _is_final_level_of_multi_level_run(levels, prog):
        return 0
    if key not in sm.known_keys:
        return 0
    first = key not in sm.ever
    if key not in sm.owned:
        sm.owned.append(key)
    sm.ever.append(key)
    sm.events.append(f"broadcast +0x58 key={key} first={first}")
    return 1


def return_key_item_on_current_win(
    levels: Sequence[Dict[str, Any]], sm: SearchState, prog: GameProgress, key: str,
) -> int:
    """ReturnKeyItemOnCurrentWin 0x144e35a30: key not returnable -> 0; already
    owned -> 1; else GrantKeyItem (return value ignored) + pending +0xe8 append
    and return 1."""
    if not key:
        return 0
    returnable = get_returnable_key_items_on_current_win(levels, prog)
    if key not in returnable:
        return 0
    if key in sm.owned:
        return 1
    grant_key_item(levels, sm, prog, key)
    sm.pending.append(key)
    return 1


def get_round_data(
    levels: Sequence[Dict[str, Any]], prog: GameProgress, idx_1based: int,
) -> Dict[str, int]:
    """GetRoundData 0x144de6b00: 1-based clamp into current level Rounds; default
    row (0, 0, 10, 0) when asset/rounds missing (CDO at 0x14793b880)."""
    default = {"InternalLevel": 0, "FamTableLevel": 0, "FamAlcoholMax": 10,
               "RerollCostBaseOverride": 0}
    asset = get_game_level_data(levels, prog.current_level)
    if asset is None:
        return default
    rounds = asset["norm"]["rounds"]
    if not rounds:
        return default
    n = len(rounds)
    i = min(max(int(idx_1based), 1), n)
    r = rounds[i - 1]
    return {
        "InternalLevel": int(r.get("InternalLevel", 0)),
        "FamTableLevel": int(r.get("FamTableLevel", 0)),
        "FamAlcoholMax": int(r.get("FamAlcoholMax", 0)),
        "RerollCostBaseOverride": int(r.get("RerollCostBaseOverride", 0)),
    }


def challenge_skip_lookup(
    levels: Sequence[Dict[str, Any]], prog: GameProgress, n: int,
) -> int:
    """ChallengeSkipLookup 0x144e0a690: scan asset+0x40 pairs; pair[0]==n -> cost else -1."""
    asset = get_game_level_data(levels, prog.current_level)
    if asset is None:
        return -1
    for rounds, cost in asset["norm"]["challenge_skip_options"]:
        if rounds == n:
            return cost
    return -1


def can_advance_challenge_rounds(
    levels: Sequence[Dict[str, Any]], prog: GameProgress, n: int,
    client: bool = False,
) -> bool:
    """CanAdvanceChallengeRounds 0x144e08170.

    !client && maxLevel>1 && current==max && asset; lookup(n)=cost >=0;
    AdvanceCondition.bEnabled; winCount+1 > 0; n > 0; cost <= +0x238;
    RequiredLevelWinCount > 0; winCount+1+n <= RequiredLevelWinCount.
    """
    if client:
        return False
    if len(levels) <= 1 or prog.current_level != len(levels):
        return False
    asset = get_game_level_data(levels, prog.current_level)
    if asset is None:
        return False
    cost = challenge_skip_lookup(levels, prog, n)
    if cost < 0:
        return False
    ac = asset["norm"]["advance_condition"]
    if not ac["bEnabled"]:
        return False
    win = prog.win_count + 1
    if win <= 0 or n <= 0:
        return False
    if cost > prog.skip_resource:
        return False
    if ac["RequiredLevelWinCount"] <= 0:
        return False
    if win + n > ac["RequiredLevelWinCount"]:
        return False
    return True


def try_advance_challenge_rounds(
    levels: Sequence[Dict[str, Any]], prog: GameProgress, a: int, b: int,
    client: bool = False,
) -> int:
    """TryAdvanceChallengeRounds 0x144e13590.

    Same guards as CanAdvance plus ChallengeSkipLookup(progress,a)==b; subtract
    b from +0x238 (broadcast +0x40), SetCurrentLevelWinCount(win+a) [target
    old+a = win+a-1], clear pending +0x1dc/+0x1e0, mark dirty +0xb0, return 1.
    """
    if client:
        return 0
    if len(levels) <= 1 or prog.current_level != len(levels):
        return 0
    asset = get_game_level_data(levels, prog.current_level)
    if asset is None:
        return 0
    ac = asset["norm"]["advance_condition"]
    if not ac["bEnabled"]:
        return 0
    if challenge_skip_lookup(levels, prog, a) != b:
        return 0
    win = prog.win_count + 1
    if win <= 0 or a <= 0 or b < 0 or b > prog.skip_resource:
        return 0
    if ac["RequiredLevelWinCount"] <= 0 or win + a > ac["RequiredLevelWinCount"]:
        return 0
    old_res = prog.skip_resource
    prog.skip_resource -= b
    if prog.skip_resource != old_res:
        prog.events.append(f"broadcast +0x40 {{{old_res},{prog.skip_resource}}}")
    prog.win_count = win + a - 1
    prog.pending_win = 0
    prog.pending_flag = False
    prog.events.append("mark_dirty +0xb0")
    return 1


def advance_cleared_round_index(prog: GameProgress) -> None:
    """AdvanceClearedRoundIndex 0x144e05c10: clear pending; if cleared<round
    increment round win map + winCount, cleared++, broadcast +0x110, dirty +0xb0."""
    prog.pending_win = 0
    prog.pending_flag = False
    if prog.cleared_round < prog.round_index:
        prog.round_wins[prog.cleared_round] = prog.round_wins.get(prog.cleared_round, 0) + 1
        prog.win_count += 1
        old = prog.cleared_round
        prog.cleared_round += 1
        prog.events.append(f"broadcast +0x110 {{{old},{prog.cleared_round}}}")
        prog.events.append("mark_dirty +0xb0")


def reset_cleared_round_index(prog: GameProgress) -> None:
    """ResetClearedRoundIndex 0x144e0fe80."""
    prog.round_wins.clear()
    prog.win_count = 0
    prog.cleared_round = 0
    prog.events.append("mark_dirty +0xb0")


def get_fam_table_game_level(levels: Sequence[Dict[str, Any]], prog: GameProgress) -> int:
    """GetFamTableGameLevel 0x144e0add0."""
    if len(levels) <= 1 or prog.current_level != len(levels):
        return 0
    if prog.pending_win == prog.win_count + 1 and prog.pending_flag:
        return 4
    row = get_round_data(levels, prog, prog.win_count + 1)
    return row["FamTableLevel"] if row["FamTableLevel"] > 0 else prog.current_level


def get_upcoming_fam_table_game_level(
    levels: Sequence[Dict[str, Any]], prog: GameProgress,
) -> int:
    """GetUpcomingFamTableGameLevel 0x144e0b900."""
    if len(levels) <= 1 or prog.current_level != len(levels):
        return 0
    if prog.pending_win != prog.win_count + 1:
        row = get_round_data(levels, prog, prog.win_count + 1)
        if row["InternalLevel"] > 1 and prog.upcoming_level_hint < row["InternalLevel"]:
            return 4
    return 0


def get_challenge_bgm_game_level(
    levels: Sequence[Dict[str, Any]], prog: GameProgress,
) -> int:
    """GetChallengeBGMGameLevel 0x144e0a460."""
    if (len(levels) > 1 and prog.current_level == len(levels)
            and 1 <= prog.challenge_bgm_level <= len(levels)):
        return prog.challenge_bgm_level
    return 0


def chobi_game_level_condition(op: int, value: int, current: int) -> bool:
    """Chobi GameLevel condition 0x144d91970, jump table 0x14448d300:
    0=='==', 1='!=', 2='<', 3='<=', 4='>', 5='>=' (current vs value)."""
    if op == 0:
        return value == current
    if op == 1:
        return value != current
    if op == 2:
        return current < value
    if op == 3:
        return current <= value
    if op == 4:
        return current > value
    if op == 5:
        return current >= value
    return False


def approve_level_advance(sm: SearchState) -> bool:
    """ApproveLevelAdvance 0x144e29b80: mov byte [rcx+0x31a],1; ret."""
    sm.script_approval = True
    return True


def advance_challenge_rounds(
    levels: Sequence[Dict[str, Any]], prog: GameProgress, count: int = 5,
) -> int:
    """BP Chobi AdvanceChallengeRounds: lookup cost for count then TryAdvance."""
    b = challenge_skip_lookup(levels, prog, count)
    return try_advance_challenge_rounds(levels, prog, count, b)


# ---------------------------------------------------------------------------
# BCS_OverkillBonusWidget state machine (agent-56 verified, static)
# ---------------------------------------------------------------------------

class OverkillWidgetState:
    """Pure model of BCS_OverkillBonusWidget 0x144d0f480 vtable 0x147917ac0.

    Fields: state_word (+0x4a0, low byte slide-in active, high byte fade-out
    active), elapsed (+0x488 dword), opacity, translation (x, y), saved opacity
    (+0x48c), saved translation (+0x490), BonusText (+0x480), removed flag.
    """

    def __init__(self, slide_duration: float = 0.15, slide_offset_x: float = -120.0,
                 fade_duration: float = 0.2):
        self.slide_duration = f32(slide_duration)    # +0x470
        self.slide_offset_x = f32(slide_offset_x)    # +0x474
        self.fade_duration = f32(fade_duration)      # +0x478
        self.bonus_text: Optional[str] = None        # +0x480
        self.elapsed = 0.0                           # +0x488
        self.saved_opacity = 0.0                     # +0x48c
        self.saved_x = 0.0                           # +0x490
        self.saved_y = 0.0
        self.state_word = 0                          # +0x4a0
        self.opacity = 0.0
        self.x = 0.0
        self.y = 0.0
        self.removed = False

    @property
    def slide_active(self) -> bool:
        return bool(self.state_word & 0xFF)

    @property
    def fade_active(self) -> bool:
        return bool((self.state_word >> 8) & 0xFF)

    def show_start(self) -> None:
        """Overkill_ShowStart 0x144e762c0 (restart slide-in)."""
        self.state_word = 0x0001
        self.elapsed = 0.0
        self.opacity = 0.0
        self.x = self.slide_offset_x
        self.y = 0.0
        self.removed = False

    def hide(self) -> None:
        """Overkill_Hide 0x144e76320."""
        self.state_word = 0x0100
        self.elapsed = 0.0
        self.saved_opacity = self.opacity
        self.saved_x = self.x
        self.saved_y = self.y
        if self.fade_duration <= 0.0:
            self.state_word = 0
            self.removed = True

    def tick(self, dt: float) -> None:
        """Overkill_Tick 0x144e76130, exact SSE order from the native body.

        Prologue calls helper 0x143dd2680 (early-returns when byte[this+0x2e0]
        == 0), then slide byte +0x4a0 has priority over fade byte +0x4a1.

        Slide branch 0x144e76229: `addss xmm7,[+0x488]`; `movss` elapsed;
        `comiss dur,0; jbe` -> alpha=1.0 (duration<=0 OR NaN); else
        `divss xmm7,dur; minss xmm7,1.0; maxss xmm7,0.0` (SSE NaN rules:
        MINSS/MAXSS return the second operand on unordered/NaN, so NaN elapsed
        or NaN dt clamps to 1.0); opacity=alpha; translation x is float32
        `offset - (offset * alpha)` (`mulss`/`subss`), y=0; if alpha>=1.0
        (`comiss alpha,1.0; jb`) clear slide byte only.

        Fade branch 0x144e76165: no duration guard; `addss`; `movss` elapsed;
        `divss xmm7,fadeDuration; minss 1.0; maxss 0.0` (so fadeDuration NaN or
        0 yields alpha 1.0/NaN-clamped); opacity is float32
        `saved_opacity - (saved_opacity * alpha)` (`mulss`/`subss`); translation
        is DOUBLE precision (`cvtps2pd` offset, `cvtss2sd` alpha, `subsd`,
        `mulsd`, `addsd`): x = (offset - saved_x)*alpha + saved_x,
        y = saved_y - saved_y*alpha; if alpha>=1.0 clear fade byte and
        tail-jump remove (vtable+0x2c0).
        """
        dt = f32(dt)
        if self.slide_active:
            self.elapsed = f32(dt + self.elapsed)
            if self.slide_duration > 0.0:  # comiss dur,0.0; jbe -> alpha=1.0
                alpha = _minss(_divss(self.elapsed, self.slide_duration), 1.0)
                alpha = _maxss(alpha, 0.0)
            else:
                alpha = 1.0
            self.opacity = alpha
            self.x = f32(self.slide_offset_x - f32(self.slide_offset_x * alpha))
            self.y = 0.0
            if alpha >= 1.0:
                self.state_word &= ~0x00FF
        elif self.fade_active:
            self.elapsed = f32(dt + self.elapsed)
            alpha = _minss(_divss(self.elapsed, self.fade_duration), 1.0)
            alpha = _maxss(alpha, 0.0)
            self.opacity = f32(self.saved_opacity - f32(self.saved_opacity * alpha))
            a_d = float(alpha)
            self.x = ((float(self.slide_offset_x) - self.saved_x) * a_d) + self.saved_x
            self.y = self.saved_y - (self.saved_y * a_d)
            if alpha >= 1.0:
                self.state_word &= ~0xFF00
                self.removed = True

    def set_text(self, text: str) -> bool:
        """Overkill_SetText 0x144e76380: void; call only if BonusText (+0x480)
        non-null. Returns presence and stores the text for the model."""
        if self.bonus_text is None:
            return False
        self.bonus_text = text
        return True

    def as_dict(self) -> Dict[str, Any]:
        return {
            "slide_active": self.slide_active,
            "fade_active": self.fade_active,
            "state_word": self.state_word,
            "elapsed": self.elapsed,
            "opacity": self.opacity,
            "translation_x": self.x,
            "translation_y": self.y,
            "removed": self.removed,
            "saved_opacity": self.saved_opacity,
            "saved_x": self.saved_x,
            "saved_y": self.saved_y,
        }


def plan_show_overkill_bonus(widget_exists: bool, fade_active: bool) -> Dict[str, bool]:
    """ShowOverkillBonus exec 0x144d8a290: absent -> create+show+restartSlide+setText;
    exists and fade-out active -> restartSlide+setText; exists and not fading ->
    setText only.  HideOverkillBonus 0x144d8a200 calls widget->Hide."""
    if not widget_exists:
        return {"create_widget": True, "call_show": True, "restart_slide": True,
                "set_text": True}
    if fade_active:
        return {"create_widget": False, "call_show": False, "restart_slide": True,
                "set_text": True}
    return {"create_widget": False, "call_show": False, "restart_slide": False,
            "set_text": True}


# ---------------------------------------------------------------------------
# WB_Coin count-up step / tick (U12; bytecode g02 WB_Coin)
# ---------------------------------------------------------------------------

def wb_coin_step(current: int, goal: int) -> int:
    """WB_Coin On Update Coin: max(1, (abs(Goal-Current)+24) / 25) integer div."""
    return max(1, (abs(int(goal) - int(current)) + 24) // 25)


def wb_coin_tick(current: int, goal: int) -> int:
    """WB_Coin Tick: move Current toward Goal by Step without overshoot.

    Bytecode @2448 clamps Goal into [Current-Step, Current+Step] and stores the
    clamped value into Current (equivalent to min(goal, current+step) when
    goal>current, max(goal, current-step) when goal<current, unchanged equal).
    """
    current = int(current)
    goal = int(goal)
    step = wb_coin_step(current, goal)
    lo = current - step
    hi = current + step
    return max(lo, min(hi, goal))


# ---------------------------------------------------------------------------
# Result-screen composition flow (peer-verified bytecode, see JSON)
# ---------------------------------------------------------------------------

RESULT_FLOW = {
    "event_scripts": {
        "CS_Battle_Win": {
            "exec_order": [26, 53, 54, 60],
            "commands": ["AddCoinBattleWin", "HideCoinUI", "HideOverkillBonus", "ShowLevelUp"],
        },
        "CS_Battle_Draw": {
            "exec_order": [26, 30],
            "commands": ["AddCoinBattleWin", "HideCoinUI"],
            "note": "Shares AddCoinBattleWin_C with Win; battle restarts after coin grant.",
        },
        "CS_Battle_Lose": {"exec_order": [], "commands": [],
                           "note": "No decoded result commands; Lose proceeds to search mode."},
        "CS_EVENT_010_00": {
            "exec_order": [8, 20, 21, 41, 44],
            "commands": ["AddCoinBattleWin", "HideCoinUI", "HideOverkillBonus",
                         "HideCoinUI", "ShowLevelUp"],
        },
        "CS_EVENT_110_00": {
            "exec_order": [39, 40],
            "commands": ["ShowOverkillBonus(Text=SYS_05BTN_ING_070)", "AddCoinBattleWin"],
        },
        "CS_EVENT_100_00": {
            "exec_order": [40],
            "commands": ["ShowGrowthScreen(RetryText=SYS_05BTN_END_020)"],
        },
        "CS_EVENT_CHALLENGE_100_00": {
            "exec_order": [74], "commands": ["ShowGrowthScreenLeftOnly"],
        },
        "CS_EVENT_END10_00": {
            "exec_order": [105], "commands": ["ShowGrowthScreenLeftOnly"],
        },
        "CS_EVENT_END03_00/END05_00/END06_00/END07_01/END08_00/END09_00": {
            "commands": ["ShowGrowthScreen(RetryText=SYS_05BTN_END_020)"],
        },
    },
    "add_coin_battle_win_bytecode": [
        "CBS_Command::Execute",
        "GetAllWidgetsOfClass(WB_MainGame_C)[0].PopCoinUI()",
        "Delay(0.5)",
        "GetWorldSubsystem(BCS_MainGameSubsystem).CalcVictoryCoinReward()",
        "GetGameInstanceSubsystem(BCS_PlayerProgressSubsystem).AddCoin(reward)",
        "FinishExecute",
    ],
    "command_schemas": {
        "ShowGrowthScreen": ["RetryText", "ActiveWidget", "RequiredContextClass",
                             "ActiveInstance", "TimerWorld"],
        "ShowLevelUp": ["FadeSeconds", "MaxWaitSeconds", "ActiveWidget", "OkDialog",
                        "RequiredContextClass", "ActiveInstance", "TimerWorld"],
        "ShowOverkillBonus": ["Text", "ActiveWidget", "RequiredContextClass", "ActiveInstance"],
        "HideOverkillBonus": ["ActiveWidget", "RequiredContextClass", "ActiveInstance"],
    },
    "native_show_flows": {
        "ShowGrowthScreen_0x144d86f30": "sets IsLevelUpOnly (+0x328)=0; setter "
            "0x144e65f60 stores RetryText override (+0x330); builds WB_GameOver",
        "ShowLevelUp_0x144d890b0": "sets IsLevelUpOnly (+0x328)=1; shows WB_LevelUpOk",
        "ResolveRetryButtonText_0x144e65ec0": "hide(+0x340)->empty; nonempty override(+0x330)->"
            "override; else default FText arg",
        "NotifyGrowthFinished_0x144e65e80": "guard +0x390; clear OnGrowthFinished +0x350; "
            "invoke dynamic entries +0x380/+0x388; clear array",
        "ApplyGameOverGrowth_0x144e05ce0": "copy/reset 0x100 bytes at +3d8+0x280; sets +0x41c=1; "
            "returns status +0x2c=0x80, +0x30=-1",
        "GetGrowthScreen_delegates": "OnFinishUpdate/OnLevelUp on WB_GameOver_Gauge; "
            "OnSkipRequested SkipButton -> WB_LevelUpOk (HelpNavKind=Level)",
    },
    "game_over_choice": {
        "widget": "WB_Choise created by WB_GameOver with UseMoney=false",
        "title_text": "SYS_05BTN_END_000",
        "retry_text": "ResolveRetryButtonText(SYS_05BTN_TTL_000)",
        "callbacks": {"OnPressedLeftFast": "Title", "OnPressedRightFast": "Retry"},
        "add_battle_xp": "WB_GameOver calls AddBattleXP(GetRunAlcoholConsumed()) @710",
        "is_level_up_only": "When IsLevelUpOnly is true NotifyGrowthFinished is skipped",
        "coin_gating": "WB_Choise only checks GetCoin()<UseMoneyCount to disable; no deduction",
    },
    "ui_assets": {
        "WB_GameOver": {"parent": "BCS_GrowthScreenWidget", "widgets": 7, "animations": 2,
                        "level_up_ok_class": "WB_LevelUpOk_C",
                        "skip_button": "OnSkipRequested"},
        "WB_GameOver_Gauge": {"widgets": 19, "texts": 7, "table": "DT_PlayerLevelStatus",
                              "delegates": ["OnFinishUpdate", "OnLevelUp"], "anim": "LevelUp_INST"},
        "WB_GameOver_StatusUp": {"widgets": 9, "category_default": "最大酔い度",
                                 "placeholders": ["XXXXXXXXX", "18", "24"]},
        "WB_LevelUpOk": {"parent": "BCS_TutorialDialogWidget", "widgets": 3,
                         "HelpNavKind": "Level"},
        "WB_OverkillBonus": {"widget_tree": "empty by design (native OnPaint builds 4 children)",
                             "cdo": {"BandPosition": [36, 290], "BandSize": [430, 34],
                                     "font_size": 20, "text_key": "SYS_05BTN_ING_070"}},
        "WB_MainGame_DrinkDeckBonus": {"widgets": 23, "text_key": "SYS_05BTN_ING_010",
                                       "coin_bonus_cdo": "+28 (overwritten by MakeSignedNumberText)"},
    },
    "gauge_audio_bytecode_order": [
        "ExpGauge_Loop SE @378",
        "StopManagedSEOfOwner @968",
        "ExpGauge_Stop @1044",
        "level-up animation @1523",
        "LevelUp SE @1608",
        "LevelCountUp SE @1714",
        "skip path @3478: LevelCountUp then LevelUp",
    ],
    "widgets": {
        "WB_Coin": {
            "step": "max(1, (abs(Goal-Current)+24)/25) integer division",
            "tick": "clamp(Goal, Current-Step, Current+Step)",
            "timer_seconds": 0.02,
            "end_animation": "(0,1,1) PingPong 2.0",
            "gain_label": "Format '+{value}' FName 0BB4363546FB9AD37A0EE494BCE17DB3",
            "se": ["GainCoins", "LoseCoins"],
        },
        "WB_MainGame_Board_Score": {
            "count_up_play_rate": "CountUpLength * EndTime / Duration (fallback 1.0)",
            "blocker": "B_BOARD_DURATION",
        },
        "WB_MainGame_DrinkDeckBonus": {
            "labels": ["SYS_05BTN_ING_010", "SYS_05BTN_ING_011", "SYS_05BTN_ING_012", "SYS_05BTN_ING_013"],
            "base_score": "TextBlock_Basic = OutSumAlcohol",
            "house_special": "OutSpecialDrinkCount * 5",
            "type_bonus": "OutSameAlcoholCount 0/1 -> '0', 2 -> 'x 1.5', 3 -> 'x 2'",
            "coin_bonus": "MakeSignedNumberText(OutBonusResult) overwrites CDO placeholder '+28'",
            "challenge_bonus_se": "only when OutSameAlcoholCount == 3",
            "open_info_panel_se": "always",
        },
        "BCS_StatusCheckButton": {
            "HandleClicked": "0x144e88f00: phase byte +0x338 == 3 -> OpenHandCheck 0x144e8d6a0 else OpenStatusCheck 0x144e8e1b0",
            "IsHandCheckAvailable": "0x144e8d380",
            "Phase_HandCheck": 3,
        },
    },
}

# Data-source file hashes recorded for provenance (sha256)
DATA_SOURCE_SHA256 = {
    "analysis/gameplay/extracted/data/tables/DT_PlayerLevelStatus.json":
        "f8f6cfe566181998aec867b567b68f6215801937254f43831a9ef7ce2b0a2ccf",
    "analysis/gameplay/extracted/data/main_game_rule.json":
        "caa7ec3e0222765ec5c56dcf00e5b4e8469c6908a6a65a7bf1e22ebc19c655c7",
    "analysis/gameplay/extracted/data/game_levels.json":
        "d832d43a6ab688ceb538ecfe373c031c0de91a09dcf0be8ca9e6f120937bb705",
    "analysis/gameplay/extracted/data/skill_items.json":
        "c5107e1aa0ab4209206c42e9517da2bd078b87597988dbb89df54f6c33e1f215",
    "analysis/gameplay/extracted/data/key_items.json":
        "21b4458288c3a0c121668b9f67ad187f0d654e011d92ae7d6fba69e8d8cbc39e",
}

SHIPPING_EXE_SHA256 = "9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082"
SHIPPING_EXE_SIZE = 151393064
