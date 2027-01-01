#!/usr/bin/env python3
"""p06 owner raw-PE probe for recovered search/collection rules (U01-U21).

Reads the original shipping executable directly from C:\\dgps4-cache (never committed),
validates its size/SHA-256, and verifies byte anchors, instruction windows, constant
tables, descriptors, rel32 branch targets and full/chained function SHA-256 digests
used by docs/gameplay/search_rules_recovered.md and the deterministic oracle.

Python 3 stdlib only. Optional --disasm uses capstone when installed to render the
byte anchors; passing --disasm also requires capstone. Exit 0 pass, 1 fail, 2 missing.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import struct
import sys
from pathlib import Path

SCHEMA = "dgps4.p06.search_rules_probe.v1"
GENERATOR = "tools/rev/p06_search_rules_probe.py"
DEFAULT_EXE = Path(
    r"C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64"
    r"\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe"
)
EXE_SIZE = 151393064
EXE_SHA256 = "9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082"
IMAGE_BASE = 0x140000000

# (id, va, expected_hex, note) -- expected bytes are copied from the recovered
# disassembly/evidence, never computed from the file under test.
BYTE_CHECKS = [
    # U01 resume/search state
    ("u01_can_resume_impl", 0x144E181A0, "4883ec28e8f72000004885c07422488b", "CanResumeFromSave 0x144e181a0 entry"),
    ("u01_resume_from_save", 0x144E1E040, "405557488d6c24b14881eca800000048", "ResumeFromSave 0x144e1e040 entry"),
    ("u01_force_end_search", 0x144E1A020, "40534883ec208b4178488bd985c07e49", "ForceEndSearch 0x144e1a020 entry (tests sm+0x78)"),
    ("u01_search_start", 0x144E200F0, "4053565741574883ec3880b9f1010000", "Start 0x144e200f0 tests sm+0x1f1"),
    ("u01_skip_next_cost", 0x144E200E0, "c6815901000001c3", "SkipNextSearchCostReduction sets sm+0x159=1"),
    # U02 RNG / U03 AppearOn
    ("u02_build_assignments", 0x144E2A3F0, "488bc45741544883ec78488958104c8b", "BuildSearchAssignments 0x144e2a3f0 entry"),
    ("u02_soul_build_helper", 0x144E2C080, "4055535657415441564157488dac2470", "soul build helper 0x144e2c080 entry"),
    ("u02_lcg_step", 0x144E2C9A8, "695f043584b30b81c36b6319", "imul ebx,[rdi+4],0x0bb38435; add ebx,0x3619636b"),
    ("u02_lcg_or_float", 0x144E2C9BD, "0d0000803f", "or eax,0x3f800000 then convert to float in [1,2)"),
    ("u03_soul_eligibility", 0x144E2F600, "48895c240848896c2418565741544156", "eligibility 0x144e2f600 entry"),
    ("u03_soul_filters", 0x144E2C302, "4180bd40010000000f84180200004183bd500100", "cmp byte [r13+0x140],0; cmp dword [r13+0x150],0"),
    # U04 required souls / special drink
    ("u04_can_acquire_soul", 0x144E2A6D0, "48895c240848896c2410488974241857", "CanAcquireSoul 0x144e2a6d0 entry"),
    ("u04_effective_required_coin", 0x144E2ED20, "412bc933c8442bc18bc1442bc2c1e80d", "GetEffectiveRequiredCoin 0x144e2ed20 entry"),
    ("u04_special_drink_multiplier", 0x144E2E120, "8b81d0020000448bca488bd13b81fc02", "GetSpecialDrinkRateMultiplier 0x144e2e120 tests TMap +0x2c8"),
    # U06 argumentless room commands
    ("u06_fam_in_room_getter", 0x144E0C520, "0fb6815c020000c3", "FamInRoom gets byte [rcx+0x25c]"),
    ("u06_fam_in_room_setter", 0x144E12AA0, "4883ec2838915c020000742c80b91a04", "SetFamInRoom writes [rcx+0x25c] + touch flag"),
    ("u06_player_in_fam_room_setter", 0x144E200D0, "889110020000c3cc", "SetPlayerInFamRoom writes byte [rcx+0x210]=dl"),
    # U08 targeting pipeline
    ("u08_front_helper", 0x144DC94A0, "488bc4574881eca000000080b9e00200", "InteractSide front helper 0x144dc94a0"),
    ("u08_interact_side", 0x144DCD460, "48897c241841564883ec40498d88b800", "InteractSide evaluator 0x144dcd460"),
    ("u08_occluded", 0x144DCD600, "4055535657415441564157488dac24d0", "Occluded 0x144dcd600"),
    ("u08_actor_class", 0x144C7D870, "48895c2408574883ec20488bd9498d88", "ActorClass filter 0x144c7d870"),
    ("u08_sort_by_distance", 0x144C77BE0, "405356574881ec80000000488bd9488b", "SortByDistance exec 0x144c77be0"),
    ("u08_trace_slot85", 0x144C77B30, "48895c24084889742410574883ec2048", "Trace slot 85 0x144c77b30"),
    ("u08_hit_to_result", 0x144C7C910, "40534883ec60833a00498bd80f84ee01", "hit->result 0x144c7c910"),
    ("u08_complex_trace", 0x144C78390, "405556574156488dac2428ffffff4881", "complex trace 0x144c78390"),
    ("u08_legacy_trace", 0x144C79480, "405553564154488dac2408ffffff4881", "legacy trace 0x144c79480"),
    ("u08_get_score", 0x144C7A990, "48895c2408574881ec800000000f2974", "GetScore 0x144c7a990"),
    ("u08_div_guard", 0x14297A570, "0f57d2660f2eca7405f20f5ec1c30f57", "safe divide helper 0x14297a570"),
    # U09 search count
    ("u09_is_can_search", 0x144D23670, "488b42204533c94885c0410f95c14c03", "IsCanSearch slot 0x144d23670"),
    ("u09_reduce_search_count", 0x144E1B8D0, "40534883ec2080b95901000000488bd9", "ReduceSearchCount tests sm+0x159"),
    ("u09_on_update_alcohol", 0x144E20DA0, "40534883ec2080b9f201000000488bd9", "OnUpdateAlcohol body 0x144e20da0"),
    # U10/U15 challenge/advance
    ("u10_can_advance_challenge", 0x144E08170, "48895c24084889742410574883ec2048", "CanAdvanceChallenge 0x144e08170"),
    ("u10_advance_challenge_rounds", 0x144E13590, "48895c240848896c2410488974241857", "AdvanceChallengeRounds 0x144e13590"),
    ("u10_lookup_skip_cost", 0x144E0A690, "40534883ec208bda8b919c010000e81d", "LookupChallengeSkipCost 0x144e0a690"),
    ("u10_challenge_mode", 0x144E0C540, "40534883ec20488bd9e8324167ff84c0", "ChallengeMode check 0x144e0c540"),
    ("u10_cmd_advance_ctor", 0x144D72540, "40534883ec20488bd9e8e23dfeff488d", "cmd_AdvanceChallengeRounds ctor 0x144d72540"),
    ("u10_cmd_advance_exec", 0x144D72570, "40574883ec20488bf9e8c241feff4885", "cmd_AdvanceChallengeRounds Execute 0x144d72570"),
    ("u10_cond_can_advance_5", 0x144D90BE0, "4883ec28e8975bfcff4885c0", "cond_ChallengeCanAdvance5 0x144d90be0"),
    ("u10_cond_can_advance_10", 0x144D90B70, "4883ec28e8075cfcff4885c0", "cond_ChallengeCanAdvance10 0x144d90b70"),
    ("u10_skip_cost_record_5_400", 0x144DE69D7, "c744246005000000c744246490010000", "GLA ctor pushes (5,400)"),
    ("u10_skip_cost_record_10_800", 0x144DE6A10, "c74424600a000000c744246420030000", "GLA ctor pushes (10,800)"),
    ("u10_skip_descriptor_meta", 0x1478EFD80, "0100400000000000", "ChallengeSkipOptions descriptor qword -> +0x40"),
    ("u11_enum_registration", 0x144D2EAB0, "4883ec2880f9017533488b051015dd03", "EBCS_SoulSearchResult enum registration 0x144d2eab0"),
    ("u11_escape_entry", 0x144D91A70, "48895c240848896c2410488974241848897c2420", "HasEscapeSpecialSoul 0x144d91a70 entry (pdata range 0x144d91a70-0x144d91c61, 497 bytes)"),
    ("u11_escape_empty_returns_false", 0x144D91B34, "83b840020000000f8403010000", "cmp dword [rax+0x240],0; je 0x144d91c44 (empty array returns false)"),
    ("u11_escape_loop1_key_nonzero", 0x144D91BC5, "48837f34007478", "loop 1 requires qword[entry_obj+0x34] != 0; je 0x144d91c44"),
    ("u11_escape_success_mov_al1", 0x144D91C40, "b001eb02", "loop 2 all acquired -> mov al,1; jmp epilogue"),
    ("u11_escape_fail_xor_al", 0x144D91C44, "32c0", "any loop failure -> xor al,al"),
    # U13 player search data/consumer
    ("u13_character_ctor", 0x144DC1F70, "48895c24104889742418574883ec4048", "BCS_SearchModeCharacter ctor 0x144dc1f70"),
    ("u13_begin_play", 0x144DC2150, "48895c24104889742418574883ec5048", "slot 111 BeginPlay 0x144dc2150"),
    ("u13_recalc", 0x144DC20C0, "40534883ec20488bd9e8b251ffff4885", "Recalc 0x144dc20c0"),
    ("u13_end_play", 0x144DC23A0, "48895c2408574883ec204883b9a00600", "slot 112 EndPlay 0x144dc23a0"),
    ("u13_settings_callback", 0x144DC2400, "40574883ec20488bf9e8724effff4885", "OnSettingsChanged 0x144dc2400"),
    ("u13_dataasset_ctor", 0x144DC2450, "48895c2410488974241855574156488d", "BCS_SearchModeCharacterDataAsset ctor 0x144dc2450"),
    ("u13_get_game_user_settings", 0x144DB7280, "40534883ec20488b0dbba0be034885c9", "GetGameUserSettings 0x144db7280"),
    ("u13_quantize_percent", 0x144DB7D20, "48895c2408574883ec20488bf933c9e8", "QuantizeSearchMoveSpeedPercent 0x144db7d20"),
    ("u13_set_percent", 0x144DB8D30, "48895c2408574883ec20488bf98991e4", "SetSearchMoveSpeedPercent 0x144db8d30"),
    ("u13_game_user_settings_ctor", 0x144D0E3F0, "40534883ec20488b194885db0f84c800", "BCS_GameUserSettings ctor 0x144d0e3f0"),
    # U14 DemoBuild / missing event
    ("u14_demobuild_stub", 0x144480680, "32c0c3cc", "xor al,al; ret; int3 -> bool false"),
    ("u14_cond_demobuild_thunk", 0x144D90F80, "e9fbf66eff", "jmp rel32 -> 0x144480680"),
    ("u14_approve_cmd_flag_setter", 0x144E29B80, "c6811a03000001c3", "byte [rcx+0x31a]=1; ret"),
    # U17 propertyless condition defaults
    ("u17_gamelevel_ctor", 0x144D91930, "40534883ec20488bd9e8c20976fc488bd0488bcbe8a705f5ff488d056877b002c6433800488903488bc3c7433c010000004883c4205bc3cc", "GameLevel ctor writes Op byte 0 / Value dword 1"),
    ("u17_remainlife_ctor", 0x144D92740, "40534883ec20488bd9e8b2fb75fc488bd0488bcbe897f7f4ff488d050090b002c6433800488903488bc3c7433c010000004883c4205bc3cc", "RemainLife ctor writes Op byte 0 / Value dword 1"),
    ("u17_resultindex_ctor", 0x14448F6F0, "40534883ec20488bd9e8022c06fd488bd0488bcbe867f2feff488d05786a0d03c6433800488903488bc3c7433c010000004883c4205bc3", "ResultIndex ctor 0x14448f6f0 writes Op byte[+0x38]=0 (c6433800) / Value dword[+0x3c]=1 (c7433c01000000); 0x144479600 is UClass registration thunk"),
    ("u17_compare_dispatch", 0x14448D300, "80f90577414c8d0df42cb7fb0fb6c141", "compare op dispatch 0..5"),
    # U19/U20 native chain
    ("u19_wrapper", 0x144D24BA0, "48895c240848896c2418488974242057", "GrantOnFamDefeatedBy wrapper 0x144d24ba0"),
    ("u19_impl", 0x144E2F190, "488bc45541554156488d68a14881ec90", "NotifyFamDefeatedBySkillItem impl 0x144e2f190"),
    ("u19_soft_resolver", 0x144DF29E0, "48895c2408574883ec20488bf9e8bebb", "soft class resolver 0x144df29e0"),
    ("u19_grant_key_item", 0x144E2E240, "40535541564883ec20488bda488be9e8", "GrantKeyItem 0x144e2e240"),
    ("u19_refresh_source_map", 0x144E29DA0, "488bc448895810488970184889782055", "RefreshSourceMap 0x144e29da0"),
    ("u19_find_key_item", 0x144E2CFD0, "4883ec2880b9c00300000048895c2430", "FindKeyItemDef 0x144e2cfd0"),
    ("u20_try_advance_level", 0x144E35B20, "48894c24085356574883ec6080b91903", "TryAdvanceGameLevelOnRoundStart 0x144e35b20"),
    ("u20_return_key_on_win", 0x144E35A30, "48895c24084889742420488954241057", "ReturnKeyItemOnCurrentWin 0x144e35a30"),
    ("u20_cond_key_return", 0x144D921A0, "40574883ec20488b01ff907001000048", "cond_KeyItemsReturnOnWin 0x144d921a0"),
]

# (name, va, size, sha256) -- contiguous functions (pdata extent / helper-slice digest).
FUNCTION_HASHES = [
    ("BCS_SearchModeCharacter::ctor", 0x144DC1F70, 0x14A, "f251374c4f058b35bbd1c28af4972bfe61fa872bb38341c614edfb0f643df361"),
    ("BCS_SearchModeCharacter::BeginPlay(slot111)", 0x144DC2150, 0x250, "ff7d4c12d77d0f1ac143925811082f197dd0fa3e90df2d58d01f4421f0a8da8b"),
    ("BCS_SearchModeCharacter::Recalc", 0x144DC20C0, 0x83, "e80e9323bd5ab57ffe9ac6208791f474b3695d041aad23bcf794ca9256d4accb"),
    ("BCS_SearchModeCharacter::EndPlay(slot112)", 0x144DC23A0, 0x55, "027ed9776c8845d172f5e95457d9cb86c5c7b1d08edaf77d9bdc4080ac05d74d"),
    ("BCS_SearchModeCharacter::OnSettingsChanged", 0x144DC2400, 0x42, "cc375d93818d82ca163c27f6b8a706bf1449c7291e1310cc2baee4f604d0d371"),
    ("BCS_SearchModeCharacterDataAsset::ctor", 0x144DC2450, 0x259, "e5675c4de43bde7b67a8081cb916cfe21d7c7a4137c84e61fe4fc21f86fc9704"),
    ("GetGameUserSettings", 0x144DB7280, 0x4F, "29a7f07ce458c16a5a621592837af88d538ed95743897f0474ed75c6013d81ba"),
    ("QuantizeSearchMoveSpeedPercent", 0x144DB7D20, 0xD5, "eab98d9cc4c3de8978b0c0162e350bf86a088c1d330d6a25c27b071d1487902a"),
    ("SetSearchMoveSpeedPercent", 0x144DB8D30, 0xE6, "e57117d54a51bc01f11c7a53cfd62a467786c768b24f137e4ef008e7fdc7d124"),
    ("BCS_GameUserSettings::ctor", 0x144D0E3F0, 0xE0, "92520563543be2460bb56edf1ee625fda2d34446751262f9ac6294df16fc63de"),
    ("U10_LookupChallengeSkipCost", 0x144E0A690, 81, "752527d3622a7c97a3161dd06079a107fe7cc7b47d29aede7704934a8d40f7d6"),
    ("U10_CanAdvanceChallenge", 0x144E08170, 227, "7e27c371fa68f12c32bf0cdfc698d6e5707825ce4b60c18559e3810aa6e81886"),
    ("U10_AdvanceChallengeRounds", 0x144E13590, 302, "c9047578c32ed44fa4c6c9055d61f95ccf6f68604f2be501a769864fe33cb2ed"),
    ("U10_cond_ChallengeCanAdvance5", 0x144D90BE0, 58, "a92ab999f8fed9c97e9726073b9574368dc85dfbcb34ed3ff78a9839e9d2fca9"),
    ("U10_cond_ChallengeCanAdvance10", 0x144D90B70, 58, "5c5fe4ef5b78bd542647ac572494dc6744fb963cbc5c29eb62757a73ad951a5e"),
    ("U10_cmd_AdvanceChallengeRounds_ctor", 0x144D72540, 43, "cd9a897040bd2729e334125434fe1af6da11cecbd0a5871c0897aefc197c7ef6"),
    ("U10_ChallengeMode_check", 0x144E0C540, 65, "a29ab6a132dcae78f806671d0afb2bc2c6cd12f4c8ad261577cbfcc7b0a2c37b"),
    ("U15_check_advance_condition", 0x144E2E820, 395, "35606ba8d4efb3625336dca391ebaf8d1c87716b1a273d29b679c2f374a737a8"),
    ("U15_advance_condition_add_impl", 0x144E35E40, 79, "a5dc1f4b3054938a6469010ff12a09f09271961fe024813bab8976b84926ad46"),
    ("U15_resolveKeyItemEntry", 0x144E34710, 170, "d2ed60dc806009d740532f2b61c65b3e41f221ba720d5f541fbbd81f1705b9c0"),
    ("U15_SetLevelWinCount", 0x144E12A30, 110, "bfdb1a99da91a7e6d963890b7e7fe9f3177dbc5271909d22f5870e742bb4edc8"),
    ("U15_TouchProgress", 0x144E0D290, 47, "4cc9ca57dd6bf1766a89ace80364faba2b08323033fd129c068a984d91c33bc1"),
    ("GLA_native_ctor", 0x144DE6870, 576, "656a7c44aa4f66874383a7be18c6f2937c863d18f9c7331d0f5ec60b4e18ddce"),
    ("DemoBuild_stub", 0x144480680, 4, "149b18cb33e877e776f05c98821e649edc2e0933a9af7c6a2a528d7bd3c760f2"),
    ("DemoBuild_tail_jmp_caller", 0x144D90F80, 5, "cdea7921c8cb5a3a0d4aab478acadb3dfde220e795aea1790fb93ecfb9f64154"),
    ("U11_HasEscapeSpecialSoul", 0x144D91A70, 0x1F1, "a5225931f96ebbd10459cd77a9a995b2d64f5975ecff9cf669e0c479d8eb26ca"),
]

# Chained-aware function digests: tuple of (chunk_va, chunk_size) in VA order; the
# file bytes are concatenated in that order and hashed (agent-23 method).
CHAINED_FUNCTION_HASHES = [
    ("U10_ResolveCurrentLevelRecord", 0x144E0AEC0, [(0x144E0AEC0, 46), (0x144E0AEEE, 134), (0x144E0AF74, 7)], "3231489b3237979f0d98a74e2f5f387bc7a57a21a79be8d7178f28e9ddbed384"),
    ("U10_cmd_AdvanceChallengeRounds_Execute", 0x144D72570, [(0x144D72570, 22), (0x144D72586, 62), (0x144D725C4, 6)], "3e81edaf3c1286100fcccfeaa0bd47d0783e724ee7b4104ff342d65061bcbc94"),
    ("U15_cmd_ApproveLevelAdvance_Execute", 0x144D72660, [(0x144D72660, 38), (0x144D72686, 117), (0x144D726FB, 16)], "23dd88ff497f5d83fc0ba88d27f481f6105a9dbb768931bbed1a8484bf06d663"),
    ("U15_AdvanceConditionMetOnWin_cond", 0x144D90820, [(0x144D90820, 42), (0x144D9084A, 117), (0x144D908BF, 21)], "de45fac2a31d1dd7dcd55f832d8b18902d4ecaf8fac392ea1a20339371d855fc"),
    ("U15_TryAdvanceGameLevelOnRoundStart", 0x144E35B20, [(0x144E35B20, 169), (0x144E35BC9, 307), (0x144E35CFC, 33)], "fd989dd18cc163122f586d2e5377b3a8b844004cbf105f9695719b11a53df904"),
    ("U15_SetGameLevel", 0x144E12940, [(0x144E12940, 122), (0x144E129BA, 62), (0x144E129F8, 49)], "efcf07c24a8d697622b222a93ee33aab25a80ab5b342c75a72b20573f1e8ee6f"),
    ("U15_GetPlayerProgress", 0x144E2DC40, [(0x144E2DC40, 21), (0x144E2DC55, 117), (0x144E2DCCA, 6)], "a84d4fa5ebeb8aecab8fde66b39b036bcab4176c5a9e1b80005be554479a9005"),
]

# Constant-table/data checks: (id, va, expected_hex, note)
CONSTANT_CHECKS = [
    ("u04_multiplier_default_1f", 0x146926338, "0000803f", "1.0f default special-drink multiplier"),
    ("u13_move_speed_default_150f", 0x146A1F590, "00001643", "150.0f BCS_SearchModeCharacterDataAsset native default"),
    ("u13_one_float", 0x146926338, "0000803f", "1.0f native default / actor+0x69c"),
    ("u13_percent_scale_001f", 0x1469262C8, "0ad7233c", "0.01f percent scale"),
    ("u13_speed_epsilon", 0x14693DE04, "77cc2b32", "1e-8f MaxWalkSpeed write guard"),
    ("u13_quantizer_half_f64", 0x146926380, "000000000000e03f", "0.5 double bias for quantizer rounding"),
    ("u14_string_event060", 0x0, "", "sentinel: CS_EVENT_060_00 absent from exe (ASCII and UTF-16)"),
    ("u14_string_nogradient", 0x0, "", "sentinel: T_SRS_G_NoGradient absent from exe"),
]

# Rel32 branch checks: (id, site_va, opcode_hex, expected_target_va, note)
REL32_CHECKS = [
    ("u14_cond_demobuild_jmp_target", 0x144D90F80, "e9", 0x144480680, "cond_DemoBuild thunk jumps to false stub"),
    ("u19_impl_refresh_call", 0x144E2F1EC, "e8", 0x144E29DA0, "after DemoBuild call, refresh source map"),
    ("u19_impl_demobuild_call", 0x144E2F1E0, "e8", 0x144480680, "staleness path calls DemoBuild stub"),
    ("u19_impl_resolver_call", 0x144E2F38A, "e8", 0x144DF29E0, "scan resolves soft skill item pointer"),
    ("u19_impl_grant_call", 0x144E2F416, "e8", 0x144E2E240, "collect loop calls GrantKeyItem"),
    ("u15_approve_cmd_set_flag", 0x144D726FE, "e8", 0x144E29B80, "cmd_ApproveLevelAdvance calls approval setter"),
    ("u15_approve_cmd_xor_al", 0x144D72703, "32", 0, "xor al,al right after setter (always returns false)"),
    ("u11_escape_empty_je_target", 0x144D91B3B, "0f84", 0x144D91C44, "count+0x240==0 jumps to false"),
    ("u11_escape_loop1_resolve_call", 0x144D91B63, "e8", 0x1414AE5B0, "loop 1 resolves each +0x238 entry"),
    ("u11_escape_loop1_class_call", 0x144D91B9E, "e8", 0x144D063E0, "loop 1 class descriptor 0x144d063e0"),
    ("u11_escape_loop2_acquired_call", 0x144D91C2E, "e8", 0x144E2EA20, "loop 2 IsSoulAcquired for qword[entry_obj+0x34] (loaded at 0x144d91c27)"),
]

# Descriptor metadata qword checks: (id, va, expected_qword_hex, decoded_offset, note)
DESCRIPTOR_CHECKS = [
    ("u10_challenge_skip_options", 0x1478EFD80, "0100400000000000", 0x40, "BCS_GameLevelDataAsset.ChallengeSkipOptions"),
    ("u10_reroll_cost_base", 0x1478EFDB8, "0100500000000000", 0x50, "following descriptor offset +0x50"),
    ("u10_current_game_level", 0x1478F35E0, "01009c0100000000", 0x19C, "BCS_PlayerProgressSubsystem.CurrentGameLevel"),
    ("u10_current_coins", 0x1478F37D0, "0100380200000000", 0x238, "BCS_PlayerProgressSubsystem.CurrentCoins"),
    ("u10_current_round", 0x1478F3B20, "01006c0200000000", 0x26C, "BCS_PlayerProgressSubsystem.CurrentRound"),
    ("u10_cleared_round", 0x1478F3B58, "0100700200000000", 0x270, "BCS_PlayerProgressSubsystem.ClearedRound"),
    ("u10_level_win_count", 0x1478F3BA8, "0100740200000000", 0x274, "BCS_PlayerProgressSubsystem.CurrentLevelWinCount"),
    ("u10_main_game_rule", 0x1478F3E10, "0100d00200000000", 0x2D0, "BCS_PlayerProgressSubsystem.MainGameRule"),
    ("u19_on_key_items_changed", 0x1478F6CE0, "0100580000000000", 0x58, "BCS_SoulSubsystem.OnKeyItemsChanged"),
    ("u19_owned_key_item_ids", 0x1478F6F28, "0100c80000000000", 0xC8, "BCS_SoulSubsystem.OwnedKeyItemIDs"),
    ("u02_soul_appear_on", 0x1478CF3C0, "0100000100000000", 0x100, "BCS_SoulDataAsset AppearOn"),
    ("u02_soul_appear_condition", 0x1478CF440, "0100080100000000", 0x108, "BCS_SoulDataAsset AppearCondition"),
]


class PEImage:
    def __init__(self, raw: bytes):
        self.raw = raw
        if raw[:2] != b"MZ":
            raise ValueError("not a PE (missing MZ)")
        pe_off = struct.unpack_from("<I", raw, 0x3C)[0]
        if raw[pe_off : pe_off + 4] != b"PE\0\0":
            raise ValueError("bad PE signature")
        coff = pe_off + 4
        nsec = struct.unpack_from("<H", raw, coff + 2)[0]
        opt_size = struct.unpack_from("<H", raw, coff + 16)[0]
        opt = coff + 20
        magic = struct.unpack_from("<H", raw, opt)[0]
        if magic != 0x20B:
            raise ValueError("not PE32+")
        self.image_base = struct.unpack_from("<Q", raw, opt + 24)[0]
        self.entry_rva = struct.unpack_from("<I", raw, opt + 16)[0]
        sec_off = opt + opt_size
        self.sections = []
        for i in range(nsec):
            off = sec_off + i * 40
            name = raw[off : off + 8].rstrip(b"\0").decode("latin1")
            vsize, vaddr, rawsize, rawptr = struct.unpack_from("<IIII", raw, off + 8)
            self.sections.append(
                {
                    "name": name,
                    "vaddr": vaddr,
                    "vsize": vsize,
                    "rawsize": rawsize,
                    "rawptr": rawptr,
                }
            )

    def va_to_off(self, va: int) -> int | None:
        rva = va - self.image_base
        for s in self.sections:
            if s["vaddr"] <= rva < s["vaddr"] + max(s["vsize"], s["rawsize"]):
                delta = rva - s["vaddr"]
                if delta >= s["rawsize"]:
                    return None
                return s["rawptr"] + delta
        return None

    def read_va(self, va: int, length: int) -> bytes | None:
        off = self.va_to_off(va)
        if off is None:
            return None
        blob = self.raw[off : off + length]
        return blob if len(blob) == length else None


def build_report(pe: PEImage, exe_size: int, exe_sha: str, disasm: bool = False) -> dict:
    checks: list[dict] = []

    def add(cid: str, kind: str, ok: bool, **details) -> None:
        row = {"id": cid, "kind": kind, "ok": bool(ok)}
        row.update(details)
        checks.append(row)

    # Byte anchors
    for cid, va, expected_hex, note in BYTE_CHECKS:
        expected = bytes.fromhex(expected_hex)
        actual = pe.read_va(va, len(expected))
        actual_hex = actual.hex() if actual is not None else None
        add(cid, "bytes", actual_hex == expected_hex, va=hex(va), expected_hex=expected_hex, actual_hex=actual_hex, note=note)

    # Constant/table data anchors
    for cid, va, expected_hex, note in CONSTANT_CHECKS:
        if cid == "u14_string_event060":
            ascii_hits = pe.raw.count(b"CS_EVENT_060_00")
            utf16 = "CS_EVENT_060_00".encode("utf-16le")
            utf16_hits = pe.raw.count(utf16)
            add(cid, "string_absent", ascii_hits == 0 and utf16_hits == 0,
                ascii_hits=ascii_hits, utf16le_hits=utf16_hits, note=note)
            continue
        if cid == "u14_string_nogradient":
            ascii_hits = pe.raw.count(b"T_SRS_G_NoGradient")
            utf16 = "T_SRS_G_NoGradient".encode("utf-16le")
            utf16_hits = pe.raw.count(utf16)
            add(cid, "string_absent", ascii_hits == 0 and utf16_hits == 0,
                ascii_hits=ascii_hits, utf16le_hits=utf16_hits, note=note)
            continue
        expected = bytes.fromhex(expected_hex)
        actual = pe.read_va(va, len(expected))
        actual_hex = actual.hex() if actual is not None else None
        add(cid, "constant", actual_hex == expected_hex, va=hex(va), expected_hex=expected_hex,
            actual_hex=actual_hex, note=note)

    # Rel32 targets
    for cid, site, opcode_hex, expected_target, note in REL32_CHECKS:
        opcode = bytes.fromhex(opcode_hex)
        if opcode_hex == "0f84":
            read_len = 6
        elif opcode_hex in ("e8", "e9"):
            read_len = 5
        else:
            read_len = 5 if len(opcode) == 1 else len(opcode)
        actual = pe.read_va(site, read_len)
        if opcode_hex in ("e8", "e9", "0f84"):
            ok = False
            actual_target = None
            insn_len = 6 if opcode_hex == "0f84" else 5
            if actual is not None and actual[:len(opcode)] == opcode and len(actual) == insn_len:
                rel = struct.unpack_from("<i", actual, insn_len - 4)[0]
                actual_target = site + insn_len + rel
                ok = actual_target == expected_target
            add(cid, "rel32", ok, site=hex(site), opcode=opcode_hex,
                expected_target=hex(expected_target),
                actual_target=hex(actual_target) if actual_target is not None else None, note=note)
        else:
            expected = bytes.fromhex("32c0")
            ok = actual is not None and actual[:2] == expected
            add(cid, "bytes", ok, site=hex(site), expected_hex="32c0",
                actual_hex=actual.hex() if actual is not None else None, note=note)

    # Descriptor qwords and decoded offsets
    for cid, va, expected_hex, offset, note in DESCRIPTOR_CHECKS:
        actual = pe.read_va(va, 8)
        actual_hex = actual.hex() if actual is not None else None
        ok = False
        decoded = None
        if actual is not None:
            q = struct.unpack("<Q", actual)[0]
            decoded = (q >> 16) & 0xFFFF
            ok = actual_hex == expected_hex and decoded == offset
        add(cid, "descriptor", ok, va=hex(va), expected_qword_hex=expected_hex,
            actual_qword_hex=actual_hex, expected_offset=hex(offset),
            decoded_offset=hex(decoded) if decoded is not None else None, note=note)

    # Function digests (contiguous)
    for name, va, size, expected_sha in FUNCTION_HASHES:
        blob = pe.read_va(va, size)
        actual_sha = hashlib.sha256(blob).hexdigest() if blob is not None else None
        add("fn:" + name, "function_sha256", actual_sha == expected_sha, va=hex(va), size=size,
            expected_sha256=expected_sha, actual_sha256=actual_sha)

    # Chained function digests
    for name, va, chunks, expected_sha in CHAINED_FUNCTION_HASHES:
        h = hashlib.sha256()
        total = 0
        ok_chunks = True
        chunk_meta = []
        for cva, csize in chunks:
            blob = pe.read_va(cva, csize)
            chunk_meta.append({"va": hex(cva), "size": csize, "ok": blob is not None})
            if blob is None:
                ok_chunks = False
                continue
            h.update(blob)
            total += len(blob)
        actual_sha = h.hexdigest() if ok_chunks else None
        add("fn:" + name, "function_sha256_chained",
            ok_chunks and actual_sha == expected_sha, va=hex(va), chunks=chunk_meta,
            total_size=total, expected_sha256=expected_sha, actual_sha256=actual_sha)

    # Optional capstone rendering (verification only; does not affect pass/fail beyond import)
    if disasm:
        import capstone  # type: ignore

        md = capstone.Cs(capstone.CS_ARCH_X86, capstone.CS_MODE_64)
        for cid, va, expected_hex, _ in BYTE_CHECKS:
            blob = bytes.fromhex(expected_hex)
            rendered = []
            for ins in md.disasm(blob, va):
                rendered.append({"va": hex(ins.address), "mnemonic": ins.mnemonic, "op_str": ins.op_str})
            checks.append({"id": "disasm:" + cid, "kind": "disassembly_info", "ok": True,
                           "va": hex(va), "instructions": rendered})

    failed = [c["id"] for c in checks if not c["ok"]]
    return {
        "schema": SCHEMA,
        "generator": GENERATOR,
        "exe": {
            "label": "original/PUKEY_GODDESS_SHOT_TRICK/Binaries/Win64/PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe",
            "size": exe_size,
            "sha256": exe_sha,
            "expected_size": EXE_SIZE,
            "expected_sha256": EXE_SHA256,
            "size_ok": exe_size == EXE_SIZE,
            "sha256_ok": exe_sha == EXE_SHA256,
            "image_base": hex(pe.image_base),
            "image_base_ok": pe.image_base == IMAGE_BASE,
            "section_count": len(pe.sections),
            "sections": [s["name"] for s in pe.sections],
        },
        "result": {
            "checks_total": len(checks),
            "checks_passed": len(checks) - len(failed),
            "checks_failed": len(failed),
            "failed": failed,
            "pass": not failed and exe_size == EXE_SIZE and exe_sha == EXE_SHA256 and pe.image_base == IMAGE_BASE,
        },
        "checks": checks,
    }


def dumps(doc: dict) -> str:
    return json.dumps(doc, ensure_ascii=False, indent=1, sort_keys=True) + "\n"


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--exe", default=str(DEFAULT_EXE))
    ap.add_argument("--emit", metavar="PATH", help="write deterministic probe JSON")
    ap.add_argument("--check", action="store_true", help="return nonzero if any check fails")
    ap.add_argument("--expect-json", metavar="PATH", help="compare generated JSON with saved file")
    ap.add_argument("--disasm", action="store_true", help="include optional capstone disassembly info")
    ap.add_argument("--json", action="store_true", help="print full JSON")
    args = ap.parse_args(argv)

    path = Path(args.exe)
    if not path.is_file():
        print(f"[MISSING] original exe not found: {path}", file=sys.stderr)
        return 2
    raw = path.read_bytes()
    pe = PEImage(raw)
    doc = build_report(pe, len(raw), hashlib.sha256(raw).hexdigest(), disasm=args.disasm)
    text = dumps(doc)
    if args.emit:
        Path(args.emit).parent.mkdir(parents=True, exist_ok=True)
        Path(args.emit).write_text(text, encoding="utf-8", newline="\n")
    if args.expect_json:
        saved = Path(args.expect_json).read_text(encoding="utf-8")
        if saved != text:
            print(f"[FAIL] generated probe JSON differs from {args.expect_json}", file=sys.stderr)
            return 1
        print(f"[PASS] generated probe JSON matches {args.expect_json}")
    if args.json:
        print(text, end="")
    else:
        r = doc["result"]
        print(f"exe size={doc['exe']['size']} sha256={doc['exe']['sha256']} image_base={doc['exe']['image_base']}")
        print(f"checks {r['checks_passed']}/{r['checks_total']} passed; failed={len(r['failed'])}")
        for cid in r["failed"][:20]:
            print(f"  FAIL {cid}")
    if args.check and not doc["result"]["pass"]:
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
