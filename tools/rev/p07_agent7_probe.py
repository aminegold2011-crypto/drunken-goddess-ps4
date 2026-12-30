#!/usr/bin/env python3
"""p07 helper (agent-7) deterministic verification probe.

Scope: progression-persistence slice of scoring/difficulty/rank recovery for
BCS_PlayerProgressSubsystem (waves 5 real port).  This is disjoint from the
owner's scoring-recovery deliverables and from agent-14's rank/coin-reward
slice.

Three independent parts, all stdlib-only:
  1. Raw-byte verification against the original UE 5.8 shipping exe
     (manual PE32+ VA mapping; no Ghidra/IDA/pefile/network needed):
     exe size/sha256, function entry bytes, verified instruction windows,
     RIP/REL xrefs, constants, 17 reflection property records and the
     BCS_PlayerProgressSubsystem class record.
  2. Audit of the shipped cooked data already extracted into
     analysis/gameplay/extracted/data (main_game_rule.json and
     tables/DT_PlayerLevelStatus.json).
  3. Pure-Python reference models transcribed literally from the disassembly
     and run on deterministic vectors (shipped data + synthetic edge cases).

Unresolved items (ResetProgressForNewGame deep normal branch, opaque callbacks,
etc.) are listed in the verify JSON and the helper report; they are never
claimed as recovered behavior.

The original exe is only read, never copied into git.  When it is absent,
--require-exe makes the probe fail; without it the exe section is marked
"SKIPPED_EXE_MISSING" and the data audit + vectors still run.

Usage (from repo root):
  python tools/rev/p07_agent7_probe.py --require-exe
  python tools/rev/p07_agent7_probe.py --exe <path-to-shipping-exe>
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import struct
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_EXE = Path(
    r"C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64"
    r"\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe"
)
DEFAULT_DATA_ROOT = REPO_ROOT / "analysis" / "gameplay" / "extracted" / "data"
DEFAULT_VERIFY_OUT = REPO_ROOT / "analysis" / "rev" / "p07_agent7_verify.json"
DEFAULT_VECTORS_OUT = REPO_ROOT / "analysis" / "rev" / "p07_agent7_vectors.json"

EXE_SHA256 = "9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082"
EXE_SIZE = 151393064
IMAGE_BASE = 0x140000000
INT_MAX = 2147483647
INT_MIN = -2147483648

FUNCTIONS = [
    ("ModeFlagStub", 0x144480680, "32c0c3cccccccccccccccccc"),
    ("GetDifficulty", 0x144e0aad0, "40534883ec20488bd9e8a25b"),
    ("IsInChallengeMode", 0x144e0c540, "40534883ec20488bd9e83241"),
    ("GetEffectiveTotalXP", 0x144e0ad70, "40534883ec20488bd9e80259"),
    ("GetEffectiveTotalXPByDifficulty", 0x144e07f00, "48895c240848897424105748"),
    ("GetDefaultDifficultyModifiers", 0x144de61c0, "4883ec288b0d26d1d8036548"),
    ("CalcLevelForXP", 0x144e07fb0, "8954241053415541574883ec"),
    ("GetCumulativeXPTable", 0x144e0a7b0, "48895c241848896c24205657"),
    ("GetMaxPlayerLevel", 0x144e0b670, "48895c241048897424185748"),
    ("GetLevelRow", 0x144e0b130, "40574883ec40488bb9d80200"),
    ("ApplyLevelRow", 0x144e05e50, "48895c241048897424185748"),
    ("GetAlcoholMax", 0x144e07e80, "48895c2408574883ec204863"),
    ("AddBattleXP", 0x144e05570, "4c8bdc5556574883ec608b81"),
    ("AddRunAlcoholConsumed", 0x144e05ae0, "4883ec2885d27e494c638958"),
    ("SetCoinCore", 0x144e12820, "48895c2420565741564883ec"),
    ("SetCoinWrapper", 0x144e12810, "41b001e908000000cccccccc"),
    ("AddCoinWrapper", 0x144d1b310, "48895c241048897424185748"),
    ("SetCoinThunk", 0x144d28010, "48895c240848897424185748"),
    ("SetLP", 0x144e12ae0, "40534883ec208b8148020000"),
    ("AddLPThunk", 0x144e05ad0, "039144020000e905d00000cc"),
    ("ResetLPThunk", 0x144e106e0, "8b9148020000e9f5230000cc"),
    ("DecreaseLPThunk", 0x144e09510, "8b9144020000ffcac6819901"),
    ("ClearRunInit", 0x144e08ae0, "48895c241048896c24184889"),
    ("SetupChallenge", 0x144e0e970, "48895c240848897c24185548"),
    ("ResetProgressForNewGame", 0x144e106f0, "40555657488d6c24d04881ec"),
    ("StartNewGameWithDifficulty", 0x144e13350, "48895c2418564883ec2080b9"),
    ("IsChallengeUnlocked", 0x144e0c3a0, "40534883ec20488bd9e8d242"),
    ("IsChallengeNew", 0x144e0c320, "40534883ec20488b99e00300"),
    ("MainGameRuleCtor", 0x144de7ff0, "488bc4488958104889701848"),
    ("DifficultyModifiersReg", 0x144ce6ad0, "4883ec28b910000000e8320d"),
]

WINDOWS = [
    ("modeflag_stub_false", 0x144480680, 3, "32c0c3"),
    ("get_difficulty_whole", 0x144e0aad0, 81, "40534883ec20488bd9e8a25b67ff84c0740832c04883c4205bc3e8915b67ff84c07521488b83d00200004885c074158b882001000083f9017e0ab001398b9c01000074070fb683540200004883c4205bc3"),
    ("is_in_challenge_mode_whole", 0x144e0c540, 65, "40534883ec20488bd9e8324167ff84c07527488b83d00200004885c0741b8b882001000083f9017e10398b9c0100007508b0014883c4205bc332c04883c4205bc3"),
    ("get_effective_total_xp_whole", 0x144e0ad70, 95, "40534883ec20488bd9e8025967ff84c0740f32d2488bcb4883c4205be96fd1ffffe8ea5867ff84c07521488b83d00200004885c074158b882001000083f9017e0ab201398b9c01000074070fb69354020000488bcb4883c4205be931d1ffff"),
    ("effective_xp_block_selection", 0x144e07f00, 68, "48895c24084889742410574883ec300f29742420488bf90fb6dae8618767ff33f68bd384c00f45d680fa017512488b87d00200004885c074064883c040eb05e87ce2fdff"),
    ("effective_xp_multiplier_finite", 0x144e07f44, 45, "8b9f5002000085dbf30f1070440f5ac60f48deff15b3a9ae0185c074080f57c00f2ff07308f30f1035c7e3b101"),
    ("effective_xp_product_floor_clamp", 0x144e07f71, 59, "488b7424480f57d2f20f2ad3488b5c24400f5ac60f28742420f20f59d00f57c0660f3a09da01f20f5d1df121b501f20f5fd8f20f2cc34883c4305f"),
    ("calc_level_table_guard", 0x144e07fb0, 45, "8954241053415541574883ec604883b9d8020000004c8bf9410fb6d8750fb8010000004883c460415f415d5bc3"),
    ("calc_level_maxlevel_and_stub", 0x144e07fdd, 72, "4889ac2490000000488974245848897c24504c896424484c89742440e872360000448bf0e87a8667ff33c941bd0100000084c0448be38bf1418bfd440f45e1453bf50f8cc3000000"),
    ("calc_level_row_lookup_loop", 0x144e08030, 132, "498bafd80200004885ed0f84a800000048894c24308bd7488d4c243048c744243800000000e826a135fc837c243800488d15baa9b101488d8c2480000000480f45542430e8a7c64ffc33c9488b18e88d1ff0ff4c8d0dfe4bb302c6442420004c8bc3488bd0488bcde833259dfd488b4c2430488bd84885c97405e881c33bfc4885db7434"),
    ("calc_level_hard_accumulate", 0x144e080b4, 55, "453ae575078b430c85c079038b430803f039b424880000007c0effc7413bfe7f1333c9e954ffffff8d47ff413bc5410f4cc5eb03418bc6"),
    ("cum_table_null_guard", 0x144e0a7b0, 50, "48895c241848896c2420565741564883ec2033ff410fb6f048893a488bda48897a08488be94839b9d80200000f8496000000"),
    ("cum_table_loop_setup", 0x144e0a7e2, 51, "4c897c2448e8945e67ff84c0448bfe488bcdbe01000000440f45ffe86e0e00003bc67c578bd6488bcde8200900004885c07448"),
    ("cum_table_hard_select_append", 0x144e0a815, 72, "4180ff0175078b480c85c979038b48088b430803f93b430c7511b9040400004c8d430c488bd3e8204b33fc8d4801ffc6894b084863c8488b03893c88488bcde8170e00003bf07ea9"),
    ("cum_table_return", 0x144e0a85d, 33, "4c8b7c2448488bc3488b5c2450488b6c24584883c420415e5f5ec3488bc3ebe8cc"),
    ("max_player_level_count", 0x144e0b670, 63, "48895c24104889742418574883ec3033c0488bf9488b89d8020000be01000000894424404885c97411488d542420e8fd4d9dfd8b58088bc6eb05bb14000000"),
    ("max_player_level_cleanup_guard", 0x144e0b6af, 20, "4084c6740f488b4c24204885c97405e86d8d3bfc"),
    ("max_player_level_override", 0x144e0b6c3, 48, "488b87d00200003bde0f4cde4885c0741f8b80800100003bc67c153bd80f4cc3488b5c2448488b7424504883c4305fc3"),
    ("max_player_level_return", 0x144e0b6f3, 17, "488b7424508bc3488b5c24484883c4305f"),
    ("get_level_row_whole", 0x144e0b130, 141, "40574883ec40488bb9d802000033c04885ff7473488d4c243048895c245848894424304889442438e8237035fc837c243800488d15b778b101488d4c2450480f45542430e8a7954ffc33c9488b18e88deeefff4c8d0dfe1ab302c6442420004c8bc3488bd0488bcfe833f49cfd488b4c2430488bd84885c97405e881923bfc488bc3488b5c24584883c4405fc3"),
    ("apply_row_base_alcohol_dirty", 0x144e05e50, 114, "48895c24104889742418574883ec20488bd9488bfa488b89d00200004885c974088b89f8000000eb05b9ffffff7f394a100f4c4a1033f685c98bc60f4fc139833c020000742c89833c0200004038b31a040000751d488d8bb0000000c6831a04000001488d542430c644243001e8eecf4ffd"),
    ("apply_row_suppressed_alcohol_max", 0x144e05ec2, 58, "4038b3ec0100007531488bcbe8ad1f00008b8be80100003bc8741f894c2430488d542430488d8ba00000008983e801000089442434e8b4cf4ffd"),
    ("apply_row_lp_trick", 0x144e05efc, 81, "8b471cb9050000008983480200008b471c8983440200008bc6394f140f4c4f1485c90f4fc18983780200004038b31a040000751d488d8bb0000000c6831a04000001488d542430c644243001e863cf4ffd"),
    ("apply_row_hand_soul", 0x144e05f4d, 48, "8b471885c00f48c6488b7424408983340200008b47208983640200008b4724898368020000488b5c24384883c4205fc3"),
    ("get_alcohol_max_whole", 0x144e07e80, 120, "48895c2408574883ec2048639940020000488bf94863813c0200004803d8e8cd3900004885c07414486390b0020000486380480200004803d84803da488b87d00200004885c074088b90f8000000eb05baffffff7f33c04863ca85d2480f48c8483bd9480f4ccb488b5c24304885c90f4fc14883c4205fc3"),
    ("add_battle_xp_head_zero_runalc", 0x144e05570, 59, "4c8bdc5556574883ec608b815802000033ed4585c089a958020000488bf2488bf9440f48c54585c00f8e290200004839a9d80200000f841c020000"),
    ("add_battle_xp_rawxp_clamp", 0x144e055ab, 51, "4863915002000049895b104963c04803d04d8963e0b8ffffff7f4d896bd8483bd04d897bc80f4cc2898150020000e892570000"),
    ("add_battle_xp_effective_broadcast", 0x144e055de, 51, "488d8f5801000089842490000000488d9424900000008bd8e8b5d84ffd488bcfe8cd540000440fb6c08bd3488bcfe89f290000"),
    ("add_battle_xp_level_compare", 0x144e05611, 82, "8b974c0200008bd8448bfd448be5448bed3bc20f8e3b010000488bcf4c89742448e8f95a0000488be88bd38b874c020000488bcf89842480000000899f4c020000e8d95a00004c8bf04885c00f84ce000000"),
    ("add_battle_xp_lp_preserve", 0x144e05663, 114, "8b8744020000498bd68b9f48020000488bcf89842490000000e8cf0700008b97480200008bc2448b8424900000002bc3410f48c54103c03bc20f4cd0418bc585d20f4fc2898744020000443bc07423488d8fc00000004489842498000000488d9424980000008984249c000000e8dbd74ffd"),
    ("add_battle_xp_diff_array", 0x144e056d5, 92, "4885ed74574d8bc6488d4c2420488bd5e806e5ffff488bd8488d442430483bc3741d33d233c9e8d080f0ff4c8b3b33c0488903448b6308448b6b0c488943088b542428488b4c2420e8ae80f0ff488b4c24204885c97405e8ffec3bfc"),
    ("add_battle_xp_broadcast_dirty_return", 0x144e05731, 150, "8b842480000000488d8f4801000089842480000000488d9424800000008b874c02000089842484000000e850d74ffd4c8b74244880bf1a04000000488b9c24880000007523488d8fb0000000c6871a04000001488d942490000000c684249000000001e817d74ffd4c893e33d233c94489660844896e0ce82380f0ff4c8b7c2440488bc64c8b6c24504c8b6424584883c4605f5e5dc3"),
    ("add_battle_xp_earlyout", 0x144e057c7, 66, "85c0742c4038a91a0400007523c6811a04000001488d9424900000004881c1b0000000c684249000000001e8b9d64ffd48892e488bc648896e084883c4605f5e5dc3"),
    ("add_run_alcohol_consumed", 0x144e05ae0, 86, "4883ec2885d27e494c638958020000b8ffffff7f4863d24903d1483bd00f4cc2443bc8742c80b91a04000000898158020000751dc6811a04000001488d5424384881c1b0000000c644243801e87fd34ffd4883c428c3"),
    ("setcoin_core_clamp", 0x144e12820, 71, "48895c2420565741564883ec20488b81d0020000450fb6f0488bd94885c074088b80e4000000eb05b8ffffff7f8bb1380200003bd00f4cc233ff85c00f4ff83bf70f84c5000000"),
    ("setcoin_core_notify", 0x144e12867, 159, "89b938020000488d5424404883c14089742440897c2444e82d064ffd488bcbe8252f0ffe4885c07476488bcb48896c2450e8132f0ffe488bc8e81b76fdff488be84885c0745485f67e2685ff7522488d151ca3b202488d4c2440e85a1e4ffc41b801000000488bcd488b10e80975fcff4584f674253bfe7e21488d1509a3b202488d4c2440e82f1e4ffc2bfe488bcd448bc7488b10e8df74fcff488b6c2450"),
    ("setcoin_core_dirty", 0x144e12906, 49, "80bb1a04000000751d488d8bb0000000c6831a04000001488d542448c644244801e884054ffd488b5c24584883c420415e"),
    ("setcoin_wrapper", 0x144e12810, 8, "41b001e908000000"),
    ("addcoin_wrapper", 0x144d1b310, 111, "48895c24104889742418574883ec2033ff488bda897c2430488bf1e8d02978fc488bcb48397b207410488b53184c8d442430e809a27bfceb1c4c8b8388000000488d542430498b401848898388000000e81ba27bfc488b4320488bce4885c0400f95c74803f8486344243048897b20"),
    ("addcoin_wrapper_clamp_call", 0x144d1b37f, 56, "486396380200004803d0b8ffffff7f483bd0480f4cc248c7c200000080483bc20f4fd0e869740f00488b5c2438488b7424404883c4205fc3"),
    ("setcoin_thunk", 0x144d28010, 131, "48895c24084889742418574883ec2033ff488bda897c2438488bf1e8d05c77fc488bcb48397b207410488b53184c8d442438e809d57afceb1c4c8b8388000000488d542438498b401848898388000000e81bd57afc488b4320488bce8b5424384885c0400f95c74803f848897b20e88da70e00488b5c2430488b7424404883c4205fc3"),
    ("set_lp_whole", 0x144e12ae0, 111, "40534883ec208b8148020000488bd93bd00f4cc233c985c00f4fc88b83440200003bc17445898b44020000488d542430894c2434488d8bc000000089442430e88c034ffd80bb1a04000000751d488d8bb0000000c6831a04000001488d542438c644243801e866034ffd4883c4205b"),
    ("add_lp_thunk", 0x144e05ad0, 11, "039144020000e905d00000"),
    ("reset_lp_thunk", 0x144e106e0, 11, "8b9148020000e9f5230000"),
    ("decrease_lp_thunk", 0x144e09510, 15, "8b9144020000ffcac6819901000000"),
    ("clear_run_init_head", 0x144e08ae0, 160, "48895c241048896c2418488974242057415641574883ec304533ffc6811c040000004c89b9b00100004c8db11c0300004488b9b8010000488bd94c89b9c80100004c89b9c00100004488b9d4010000c781d0010000010000004489b91803000045393e7420ba080000004c897424284c8d891003000044897c24208bca4533c0e86b7533fc4c89bb20030000488bcb4c89bb30030000c78328030000ffffffff"),
    ("clear_run_init_rule_defaults", 0x144e08bf3, 122, "488b8bd00200004885c974188b81dc0000008983380200008b81f400000089833c020000ba010000004489bb40020000488bcb48c7834c020000010000004488bb540200004489bb58020000664489bb5c0200004489bb60020000c7833402000005000000e8d32400004885c0740b488bd0488bcbe8e3d1ffff"),
    ("clear_run_init_apply_row_tail", 0x144e08c6d, 66, "488dbb800200004c89bb70020000c7839c01000001000000c7836c020000010000004488bba001000048c783d8010000010000004488bbe00100004489bbe4010000"),
    ("setup_challenge_guards", 0x144e0e970, 70, "48895c240848897c241855488bec4883ec70488bd9e8f61c67ff84c00f85a201000080bbf0030000010f85950100003883190400000f8589010000488bcbe87d61ffff488bf8"),
    ("setup_challenge_save_setup", 0x144e0e9b6, 65, "4885c00f8475010000803dfa9fb003007408488bc8e8d0b860fc4889bbd8030000803de29fb003007408488bcfe8b8b860fc488bcb4889bbe8030000e8e9a0ffff"),
    ("setup_challenge_overrides", 0x144e0e9f7, 153, "488b83e00300004885c075143883f00300007518488b83d80300004885c0740c8b80b4010000898360020000488b8bd002000033d2c68354020000014885c974148b81e00000008983380200008b8120010000eb0cc783380200002c0100008bc2b9010000008955c43bc18955e1668955e50f57c00f4cc18855e789839c010000488b83d80300008955fa668955fe488955c88888b8010000"),
    ("setup_challenge_tail", 0x144e0ea90, 184, "488b8bd8030000488955d04881c180020000488955d88855e0488955e8488955f0668955f8488d55b0c745b000010000f30f7f45b4e8f660ffff488b4de84885c97405e858593bfc488b4dc84885c97405e84a593bfc488bcbe842b2ffff80bb1a04000000c683d401000001c6833202000000751b488d8bb0000000c6831a04000001488d5518c6451801e890434ffdb0014c8d5c2470498b5b10498b7b20498be35dc34c8d5c247032c0498b5b10498b7b20498be35dc3"),
    ("reset_progress_head", 0x144e106f0, 86, "40555657488d6c24d04881ec3001000033f6488bf9897558e873ff66ff84c0751b80bff0030000017512488bcf4881c4300100005f5e5de944e2ffff4038b7180400000f85f40d00004038b7190400000f85e70d0000"),
    ("reset_progress_active_run_branch", 0x144e10746, 58, "8b97b001000085d274306689b7b6010000488bcf4088b7b80100004889b7c801000089b7b0010000e81dd9ffffb0014881c4300100005f5e5dc3"),
    ("reset_progress_normal_fields", 0x144e10ca9, 84, "4889b7c80100004889b7c00100008b874c0200008944246c8b8750020000894424680fb687540200004c89a424280100004c8be6884424408b8738020000894424708b87600200004c89ac242001000089442474"),
    ("reset_progress_normal_recompute", 0x144e11132, 232, "488bcfe8060400000fb6442440488bcf8887540200008b44246885c00f48c6898750020000e814a5ffff448bf84839b7d80200007464e813f566ff84c074074088742440eb3ae803f566ff84c07526488b87d00200004885c0741a8b882001000083f9017e0f398f9c0100007507c644244001eb0b0fb6875402000088442440488bcfe8b69bffff440fb64424408bd0488bcfe8e66dffffeb048b44246c413bc7488bcf440f4cf8b8010000004183ff01410f4fc78bd089874c020000e83c9fffff4885c0740b488bd0488bcfe84c4cffff8b44247033c98987380200008b442474898760020000"),
    ("start_new_game_head", 0x144e13350, 118, "48895c2418564883ec2080b91804000000488bd90fb6f20f859b00000080b919040000000f858e00000080b9f0030000017509e878afffff84c0747c48896c243033ed48897c24380fb6bb5402000089abb00100004088abd4010000e8cfd266ff84c08bce0f45cd888b54020000488bcbe82ad3ffff"),
    ("start_new_game_tail", 0x144e133c6, 79, "488b6c243084c075174088bb54020000488b7c2438488b5c24404883c4205ec3488bcbe8c2230ffe488bc8e8caf0ffff488b7c2438b001488b5c24404883c4205ec3488b5c244032c04883c4205ec3"),
    ("challenge_unlock_whole", 0x144e0c3a0, 135, "40534883ec20488bd9e8d24267ff84c0756d488b93d00200004885d27461488b83e00300008b92480200004885c075143883f00300007547488b83d80300004885c0743b85d27437488b8858010000486380600100004c8d0481493bc8740e90391174174883c104493bc875f332c084c0740cb0014883c4205bc3b001ebf032c04883c4205bc3"),
    ("challenge_new_whole", 0x144e0c320, 76, "40534883ec20488b99e00300004885db75133899f00300007509488b99d8030000eb0233dbe85600000084c074164885db741180bbb0010000007508b0014883c4205bc332c04883c4205bc3"),
    ("rule_ctor_difficulty_modifiers", 0x144de8049, 156, "c74738e02e0000488d8fb000000033d2488d05202eb2024889074889772848897730488977404889774848897750488977584889776048897768c747700000803fc747740000803fc747780000803fc7477c0000803fc787800000000000803fc787840000000000803fc787880000000000803f4889b790000000488931488971084889b7980000004889b7a80000004889b7a0000000e82b0b39fc"),
    ("rule_ctor_double_neg40_and_ints", 0x144de80e5, 140, "48b800000000000044c04889b7c0000000488d8f48010000488987c8000000488987d000000041be0500000048893133d248897108c787d800000064000000c787dc00000064000000c787e00000002c010000c787e4000000e7030000c787e800000014000000c787ec0000000a0000004489b7f0000000c787f40000000a000000c787f800000063000000"),
    ("rule_ctor_ints_and_arrays", 0x144de8171, 126, "4889b7000100004889b708010000c78710010000030000004889b7180100004889b7200100004889b7280100004889b7300100004889b7400100004889b738010000e8580a39fc488d8f700100004889b75801000048893133d2488971084889b7680100004889b760010000e82e0a39fc4c8dbfa801000089b780010000"),
    ("rule_ctor_level_override_and_misc", 0x144de81e9, 150, "89b78001000049893749897708c787840100000a000000c7878801000032000000c7878c01000032000000c787900100003c0000004889b7980100004889b7a0010000c787b80100000000003fc787bc0100000000803f488d8fe80100004889b7c001000048893133d2488971084889b7c80100004889b7d00100004889b7e00100004889b7d8010000e8980939fc4489b700020000"),
    ("rule_ctor_mid_ints", 0x144de8278, 168, "4489b700020000488d8f700200004489b704020000bb010000004c8db710020000c787f8010000030000004189760c4d8d660c899ffc01000033d2c7870802000003000000c7870c0200009a99993e498936418976084889b7200200004889b728020000c787300200000000003f4889b7380200004889b740020000c787480200000a000000c7874c0200000000003fc78750020000cdcc4c3d48c7875402000005000000488931"),
    ("rule_ctor_tail_defaults", 0x144de8312, 149, "48c78754020000050000004889314889710889b75c0200004889b7680200004889b760020000e8d30839fc488d8fa002000089b78002000048893133d2488971084889b7880200004889b7980200004889b790020000e8a30839fcb905000000c787b002000003000000488d451c894d184889442430448bc1894c2428488d45108bcb48894424204533c9c787b402000003000000"),
    ("difficulty_modifiers_reg", 0x144ce6ad0, 53, "4883ec28b910000000e8320d05004885c0741d488d0d1e76bc02c7400850000000488908c7400c080000004883c428c34883c428c3"),
    ("default_difficulty_block", 0x14874f600, 76, "0000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000803f0000803f0000803f0000803f0000803f0000803f0000803f"),
    ("clear_run_init_tail_dirty_alcoholmax", 0x144e08ee3, 180, "4438bb1a040000751d488d542450c6831a04000001488d8bb0000000c644245001e8a79f4ffd488d8b78010000488d542450e8969f4ffd4c89bb780200004438bb1a040000741d488d5424504488bb1a040000488d8bb000000044887c2450e8699f4ffd488bcb4488bbec010000e82aefffff8b8be80100003bc8741f894c2450488d542450488d8ba00000008983e801000089442454e8319f4ffd488b5c2458488b6c2460488b7424684883c430415f415e5f"),
    ("get_default_difficulty_modifiers", 0x144de61c0, 51, "4883ec288b0d26d1d80365488b042558000000ba2c130000488b04c88b0402390533abd1037f0c488d05129496034883c428c3"),
    ("setup_challenge_refcounts_skip", 0x144e0e9bf, 17, "803dfa9fb003007408488bc8e8d0b860fc"),
]

XREFS = [
    ("effective_xp_finite_iat_call", 0x144e07f57, 6, 2, "rip", 0x1468f2910, True, "ff15b3a9ae01"),
    ("effective_xp_fallback_one", 0x144e07f69, 8, 4, "rip", 0x146926338, True, "f30f1035c7e3b101"),
    ("effective_xp_intmax_const", 0x144e07f97, 8, 4, "rip", 0x14695a190, True, "f20f5d1df121b501"),
    ("setcoin_broke_msg", 0x144e128b5, 7, 3, "rip", 0x14793cbd8, True, "488d151ca3b202"),
    ("setcoin_gain_msg", 0x144e128e0, 7, 3, "rip", 0x14793cbf0, True, "488d1509a3b202"),
    ("get_default_modifiers_static", 0x144de61e7, 7, 3, "rip", 0x14874f600, True, "488d0512949603"),
]

CONSTANTS = [
    ("intmax_as_double_2147483647", 0x14695a190, 8, "0000c0ffffffdf41", "double 2147483647.0 (upper clamp for effective XP)"),
    ("fallback_multiplier_1_0f", 0x146926338, 4, "0000803f", "float 1.0f (fallback XP multiplier)"),
    ("difficulty_modifiers_default_floats7", 0x14874f630, 28, "0000803f0000803f0000803f0000803f0000803f0000803f0000803f", "seven float32 1.0f defaults at +0x30..+0x4c of static modifiers block"),
    ("difficulty_modifiers_default_xp_multiplier", 0x14874f644, 4, "0000803f", "float32 1.0f at +0x44 of static modifiers block 0x14874f600"),
]

REFLECTION_PROPERTIES = [
    ("DifficultyModifiers.XPMultiplier", 0x1478a2be0, 56, "20488a4701000000000000000000000015000000000010000a00000000000000000000000000000000000000000000000100440000000000", 0x1478a4820, "XPMultiplier", 0xa, 0x440001),
    ("DifficultyModifiers.FamAlcoholMaxMultiplier", 0x1478a2c80, 56, "d0488a4701000000000000000000000015000000000010000a00000000000000000000000000000000000000000000000100480000000000", 0x1478a48d0, "FamAlcoholMaxMultiplier", 0xa, 0x480001),
    ("DifficultyModifiers.TrickUseCoinCostMultiplier", 0x1478a2ae0, 56, "a8478a4701000000000000000000000015000000000010000a000000000000000000000000000000000000000000000001003c0000000000", 0x1478a47a8, "TrickUseCoinCostMultiplier", 0xa, 0x3c0001),
    ("DifficultyModifiers.SoulCostMultiplier", 0x1478a2b70, 56, "f0478a4701000000000000000000000015000000000010000a00000000000000000000000000000000000000000000000100400000000000", 0x1478a47f0, "SoulCostMultiplier", 0xa, 0x400001),
    ("DifficultyModifiers.FamRuleChangeCostMultiplier", 0x1478a2a60, 56, "88478a4701000000000000000000000015000000000010000a00000000000000000000000000000000000000000000000100380000000000", 0x1478a4788, "FamRuleChangeCostMultiplier", 0xa, 0x380001),
    ("MainGameRule.HardModifiers", 0x1478e5f60, 56, "287a8e4701000000000000000000000015000000000010001900000000000000000000000000000000000000000000000100400000000000", 0x1478e7a28, "HardModifiers", 0x19, 0x400001),
    ("MainGameRule.InitialCoins", 0x1478e6108, 56, "787c8e4701000000000000000000000005000000000010000300000000000000000000000000000000000000000000000100dc0000000000", 0x1478e7c78, "InitialCoins", 0x3, 0xdc0001),
    ("MainGameRule.ChallengeInitialCoins", 0x1478e6150, 56, "307d8e4701000000000000000000000015000000000010000300000000000000000000000000000000000000000000000100e00000000000", 0x1478e7d30, "ChallengeInitialCoins", 0x3, 0xe00001),
    ("MainGameRule.MaxCoins", 0x1478e6188, 56, "a07d8e4701000000000000000000000005000000000010000300000000000000000000000000000000000000000000000100e40000000000", 0x1478e7da0, "MaxCoins", 0x3, 0xe40001),
    ("MainGameRule.HandDiscardCoinPerCard", 0x1478e61c0, 56, "107e8e4701000000000000000000000015000000000010000300000000000000000000000000000000000000000000000100e80000000000", 0x1478e7e10, "HandDiscardCoinPerCard", 0x3, 0xe80001),
    ("MainGameRule.OverkillAlcoholMargin", 0x1478e61f8, 56, "707e8e4701000000000000000000000015000000000010000300000000000000000000000000000000000000000000000100ec0000000000", 0x1478e7e70, "OverkillAlcoholMargin", 0x3, 0xec0001),
    ("MainGameRule.OverkillCoinPerAlcohol", 0x1478e6230, 56, "587f8e4701000000000000000000000015000000000010000300000000000000000000000000000000000000000000000100f00000000000", 0x1478e7f58, "OverkillCoinPerAlcohol", 0x3, 0xf00001),
    ("MainGameRule.InitialAlcoholMax", 0x1478e6268, 56, "e07f8e4701000000000000000000000005000000000010000300000000000000000000000000000000000000000000000100f40000000000", 0x1478e7fe0, "InitialAlcoholMax", 0x3, 0xf40001),
    ("MainGameRule.MaxAlcoholMax", 0x1478e62a0, 56, "18808e4701000000000000000000000005000000000010000300000000000000000000000000000000000000000000000100f80000000000", 0x1478e8018, "MaxAlcoholMax", 0x3, 0xf80001),
    ("MainGameRule.MaxPlayerLevelOverride", 0x1478e6608, 56, "b0818e4701000000000000000000000015000000000010000300000000000000000000000000000000000000000000000100800100000000", 0x1478e81b0, "MaxPlayerLevelOverride", 0x3, 0x1800001),
    ("MainGameRule.GameLevelDatas_element", 0x1478e6480, 56, "80808e4701000000000000000000000005000000000014001600000000000000000000000000000000000000000000000100180100000000", 0x1478e8080, "GameLevelDatas", 0x16, 0x1180001),
    ("MainGameRule.InitialUnlockedDrinks", 0x1478e6350, 56, "28808e4701000000000000000000000005000000000014001600000000000000000000000000000000000000000000000100000100000000", 0x1478e8028, "InitialUnlockedDrinks", 0x16, 0x1000001),
]

REFLECTION_NOTES = {
    'DifficultyModifiers.XPMultiplier': 'Inlined BCS_DifficultyModifiers field offset +0x44 (float32, q18=0xa); rule ctor writes 1.0f at rule+0x84 (0x144de80a9); GetEffectiveTotalXPByDifficulty reads [rule+0x40+0x44] at 0x144e07f4c.',
    'DifficultyModifiers.FamAlcoholMaxMultiplier': 'Inlined BCS_DifficultyModifiers field offset +0x48 (float32); rule ctor writes 1.0f at rule+0x88 (0x144de80b3); shipped DA_MainGameRule HardModifiers serializes 1.5.',
    'DifficultyModifiers.TrickUseCoinCostMultiplier': 'Inlined BCS_DifficultyModifiers field offset +0x3c (float32); rule ctor writes 1.0f at rule+0x7c (0x144de8098).',
    'DifficultyModifiers.SoulCostMultiplier': 'Inlined BCS_DifficultyModifiers field offset +0x40 (float32); rule ctor writes 1.0f at rule+0x80 (0x144de809f).',
    'DifficultyModifiers.FamRuleChangeCostMultiplier': 'Inlined BCS_DifficultyModifiers field offset +0x38 (float32); rule ctor writes 1.0f at rule+0x78 (0x144de8091).',
    'MainGameRule.HardModifiers': 'Inline BCS_DifficultyModifiers block at rule+0x40; EffectiveTotalXP adds 0x40 at 0x144e07f39 and reads field +0x44 at 0x144e07f4c; ctor zeroes block pointers at 0x144de806b and writes default floats at rule+0x70..+0x88.',
    'MainGameRule.InitialCoins': 'Rule field +0xdc (int32); ctor writes 100 at 0x144de8124; ClearRunInit reads [rule+0xdc] at 0x144e08bff.',
    'MainGameRule.ChallengeInitialCoins': 'Rule field +0xe0 (int32); ctor writes 300 at 0x144de812e; SetupChallenge reads [rule+0xe0] at 0x144e0ea38.',
    'MainGameRule.MaxCoins': 'Rule field +0xe4 (int32); ctor writes 999 at 0x144de8138; SetCoinCore reads [rule+0xe4] at 0x144e12840.',
    'MainGameRule.HandDiscardCoinPerCard': 'Rule field +0xe8 (int32); ctor writes 20 at 0x144de8142; consumer is outside this helper slice.',
    'MainGameRule.OverkillAlcoholMargin': "Rule field +0xec (int32); ctor writes 10 at 0x144de814c; consumer is agent-14's overkill slice.",
    'MainGameRule.OverkillCoinPerAlcohol': "Rule field +0xf0 (int32); ctor writes 5 at 0x144de8156; consumer is agent-14's overkill slice.",
    'MainGameRule.InitialAlcoholMax': 'Rule field +0xf4 (int32); ctor writes CDO 10 at 0x144de815d, shipped DA_MainGameRule serializes 14; ClearRunInit reads [rule+0xf4] at 0x144e08c0b.',
    'MainGameRule.MaxAlcoholMax': 'Rule field +0xf8 (int32); ctor writes 99 at 0x144de8167; ApplyLevelRow reads at 0x144e05e71 and GetAlcoholMax at 0x144e07ec8.',
    'MainGameRule.MaxPlayerLevelOverride': 'Rule field +0x180 (int32); ctor writes 0 at 0x144de81e9; GetMaxPlayerLevel reads at 0x144e0b6d4 and applies only when >=1.',
    'MainGameRule.GameLevelDatas_element': 'Rule TArray element at +0x118; low dword count/Num at +0x120 is read by GetDifficulty/IsInChallengeMode/GetEffectiveTotalXP and SetupChallenge (0x144e0ea44). Shipped DA_MainGameRule serializes 5 entries.',
    'MainGameRule.InitialUnlockedDrinks': 'Rule TArray element at +0x100; ctor zeroes at 0x144de8171; shipped DA_MainGameRule serializes 2 entries.',
}

CLASS_RECORDS = [
    ('BCS_PlayerProgressSubsystem', 0x1478fbeb0, '40bacf4401000000d0be8f470100000018e4af4801000000000000000000000055004200430053005f0050006c006100', 0x144cfba40, 0x148afe418, 'BCS_PlayerProgressSubsystem', 0x22),
]


EXPECTED_RULE_SHA256 = "caa7ec3e0222765ec5c56dcf00e5b4e8469c6908a6a65a7bf1e22ebc19c655c7"
EXPECTED_DT_SHA256 = "f8f6cfe566181998aec867b567b68f6215801937254f43831a9ef7ce2b0a2ccf"
ROW_FIELDS = (
    "XPToThisLevel",
    "XPToThisLevelHard",
    "AlcoholMax",
    "TrickCount",
    "HandLimit",
    "LP",
    "SoulCapacity",
    "SoulVariety",
)
EXPECTED_LEVEL_ROWS = {
    1: (0, 0, 15, 0, 2, 0, 3, 7),
    2: (30, 33, 16, 0, 3, 0, 3, 7),
    3: (33, 38, 17, 0, 3, 1, 3, 7),
    4: (37, 44, 18, 0, 3, 1, 3, 7),
    5: (41, 50, 19, 0, 3, 1, 4, 7),
    6: (45, 57, 20, 1, 4, 2, 4, 7),
    7: (50, 64, 21, 1, 4, 2, 4, 7),
    8: (54, 71, 22, 1, 4, 2, 4, 10),
    9: (59, 79, 23, 1, 4, 2, 4, 10),
    10: (64, 87, 24, 1, 4, 3, 5, 10),
    11: (69, 96, 25, 1, 5, 3, 5, 10),
    12: (75, 105, 26, 1, 5, 3, 5, 10),
    13: (80, 114, 27, 1, 5, 3, 5, 10),
    14: (86, 124, 28, 1, 5, 3, 5, 10),
    15: (92, 134, 29, 2, 5, 3, 6, 13),
    16: (98, 145, 30, 2, 6, 3, 6, 13),
    17: (105, 156, 31, 2, 6, 3, 6, 13),
    18: (111, 167, 32, 2, 6, 3, 6, 13),
    19: (118, 179, 33, 2, 6, 3, 6, 13),
    20: (125, 191, 34, 2, 7, 3, 7, 13),
}
EXPECTED_CUMULATIVE_NORMAL = [
    0, 30, 63, 100, 141, 186, 236, 290, 349, 413,
    482, 557, 637, 723, 815, 913, 1018, 1129, 1247, 1372,
]
EXPECTED_CUMULATIVE_HARD = [
    0, 33, 71, 115, 165, 222, 286, 357, 436, 523,
    619, 724, 838, 962, 1096, 1241, 1397, 1564, 1743, 1934,
]
ROLE_TEXT = {
    "InitialUnlockedDrinks": [
        {"asset": "/Game/Bacchus/Gameplay/MainGame/Drink/DA_Drink_0010"},
        {"asset": "/Game/Bacchus/Gameplay/MainGame/Drink/DA_Drink_0020"},
    ],
    "GameLevelDatas": [
        {"asset": "/Game/Bacchus/Gameplay/MainGame/Level/DA_GameLevel_0%d" % i}
        for i in range(1, 6)
    ],
    "HardModifiers": {
        "FamSkillsIgnoringFamAlcoholCondition": [
            {"asset": "/Game/Bacchus/Gameplay/MainGame/SkillItem/FamSkill/DA_FamSkillItem_0006"}
        ],
        "FamSkillComboWeightMultipliers": [
            {
                "SkillItem": {
                    "asset": "/Game/Bacchus/Gameplay/MainGame/SkillItem/FamSkill/DA_FamSkillItem_0006"
                },
                "Multiplier": 2.0,
            }
        ],
        "FamAlcoholMaxMultiplier": 1.5,
    },
}
ABSENT_RULE_PROPERTIES = (
    "InitialCoins",
    "ChallengeInitialCoins",
    "MaxCoins",
    "MaxAlcoholMax",
    "MaxPlayerLevelOverride",
)
# Effective DA_MainGameRule values = serialized property if present, otherwise
# the MainGameRule constructor CDO default verified in MainGameRuleCtor windows.
EXPECTED_EFFECTIVE_RULE = {
    "InitialCoins": 100,
    "ChallengeInitialCoins": 300,
    "MaxCoins": 999,
    "InitialAlcoholMax": 14,
    "MaxAlcoholMax": 99,
    "MaxPlayerLevelOverride": 0,
    "XPMultiplier": 1.0,
    "GameLevelCount": 5,
}


def _json_bytes(obj):
    return (json.dumps(obj, sort_keys=True, indent=2, ensure_ascii=False) + "\n").encode("utf-8")


def _write_json(path, obj):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    raw = _json_bytes(obj)
    path.write_bytes(raw)
    return hashlib.sha256(raw).hexdigest()


class PEImage:
    """Minimal read-only PE32+ VA mapper (RVA = VA - IMAGE_BASE)."""

    def __init__(self, data):
        self.data = data
        if data[:2] != b"MZ":
            raise ValueError("not an MZ image")
        pe_off = struct.unpack_from("<I", data, 0x3C)[0]
        if data[pe_off:pe_off + 4] != b"PE\0\0":
            raise ValueError("missing PE signature")
        self.pe_off = pe_off
        coff = pe_off + 4
        self.machine, self.num_sections, _ts, _sym, _nsym, opt_size, self.characteristics = \
            struct.unpack_from("<HHIIIHH", data, coff)
        opt = coff + 20
        self.opt_magic = struct.unpack_from("<H", data, opt)[0]
        if self.opt_magic != 0x20B:
            raise ValueError("expected PE32+ optional header, got 0x%x" % self.opt_magic)
        self.image_base = struct.unpack_from("<Q", data, opt + 24)[0]
        self.sections = []
        sec = opt + opt_size
        for i in range(self.num_sections):
            off = sec + i * 40
            name = data[off:off + 8].rstrip(b"\0").decode("latin1")
            v_size, v_addr, raw_size, raw_ptr = struct.unpack_from("<IIII", data, off + 8)
            self.sections.append({
                "name": name,
                "virtual_size": v_size,
                "virtual_address": v_addr,
                "raw_size": raw_size,
                "raw_ptr": raw_ptr,
            })
        self.imports = {}
        try:
            imp_rva, imp_size = struct.unpack_from("<II", data, opt + 112 + 8)
            if imp_rva and imp_size:
                off = self.rva_to_offset(imp_rva)
                while True:
                    ilt, _tds, _fc, name_rva, iat = struct.unpack_from("<IIIII", data, off)
                    if name_rva == 0:
                        break
                    dll = self.cstring_rva(name_rva)
                    tbl = ilt if ilt else iat
                    toff = self.rva_to_offset(tbl)
                    idx = 0
                    while True:
                        thunk = struct.unpack_from("<Q", data, toff + idx * 8)[0]
                        if thunk == 0:
                            break
                        if thunk & (1 << 63):
                            nm = "ord_%d" % (thunk & 0xFFFF)
                        else:
                            hoff = self.rva_to_offset(thunk & 0x7FFFFFFF) + 2
                            end = data.index(b"\0", hoff)
                            nm = data[hoff:end].decode("latin1")
                        self.imports[self.image_base + iat + idx * 8] = {
                            "dll": dll,
                            "name": nm,
                        }
                        idx += 1
                    off += 20
        except Exception:
            # Import table is optional evidence; keep mapping usable if malformed.
            pass

    def rva_to_offset(self, rva):
        for s in self.sections:
            span = max(s["virtual_size"], s["raw_size"])
            if s["virtual_address"] <= rva < s["virtual_address"] + span:
                delta = rva - s["virtual_address"]
                if delta < s["raw_size"]:
                    return s["raw_ptr"] + delta
        raise ValueError("RVA 0x%x not raw-mapped" % rva)

    def cstring_rva(self, rva):
        off = self.rva_to_offset(rva)
        end = self.data.index(b"\0", off)
        return self.data[off:end].decode("latin1")

    def read(self, va, n):
        rva = va - self.image_base
        for s in self.sections:
            span = max(s["virtual_size"], s["raw_size"])
            if s["virtual_address"] <= rva < s["virtual_address"] + span:
                delta = rva - s["virtual_address"]
                if delta + n > s["raw_size"]:
                    raise ValueError("read crosses raw section end at VA 0x%x" % va)
                start = s["raw_ptr"] + delta
                return self.data[start:start + n]
        raise ValueError("VA 0x%x not mapped in any PE section" % va)

    def cstring(self, va, maxlen=256):
        out = bytearray()
        for i in range(maxlen):
            c = self.read(va + i, 1)
            if c == b"\0":
                return bytes(out).decode("latin1")
            out += c
        raise ValueError("unterminated string at VA 0x%x" % va)


def _qword(pe, va):
    return struct.unpack("<Q", pe.read(va, 8))[0]


def verify_exe(exe_path):
    exe_path = Path(exe_path)
    data = exe_path.read_bytes()
    actual_sha = hashlib.sha256(data).hexdigest()
    result = {
        "schema": "p07_agent7_exe_verify/v1",
        "exe_name": exe_path.name,
        "expected_size_bytes": EXE_SIZE,
        "actual_size_bytes": len(data),
        "expected_sha256": EXE_SHA256,
        "actual_sha256": actual_sha,
        "expected_image_base": "0x%x" % IMAGE_BASE,
        "status": "PASS",
        "checks": [],
        "categories": {},
    }
    checks = result["checks"]

    def check(category, name, passed, **extra):
        entry = {"category": category, "name": name, "pass": bool(passed)}
        entry.update(extra)
        checks.append(entry)
        return bool(passed)

    check("hash", "exe_size_bytes", len(data) == EXE_SIZE,
          expected=EXE_SIZE, actual=len(data))
    check("hash", "exe_sha256", actual_sha == EXE_SHA256,
          expected=EXE_SHA256, actual=actual_sha)
    if actual_sha != EXE_SHA256 or len(data) != EXE_SIZE:
        result["status"] = "FAIL"
        result["categories"] = {"hash": {"passed": 0, "failed": len(checks)}}
        result["counts"] = {"total_checks": len(checks), "passed": 0, "failed": len(checks)}
        return result
    try:
        pe = PEImage(data)
    except Exception as exc:  # pragma: no cover - defensive path
        check("hash", "pe32plus_parse", False, error=str(exc))
        result["status"] = "FAIL"
        result["categories"] = {"hash": {"passed": 0, "failed": len(checks)}}
        result["counts"] = {"total_checks": len(checks), "passed": 0, "failed": len(checks)}
        return result
    check("hash", "pe_image_base", pe.image_base == IMAGE_BASE,
          expected="0x%x" % IMAGE_BASE, actual="0x%x" % pe.image_base)

    finite_slot = pe.imports.get(0x1468f2910)
    check("imports", "finite_iat_slot_0x1468f2910",
          finite_slot is not None
          and finite_slot["dll"].lower() == "api-ms-win-crt-math-l1-1-0.dll"
          and finite_slot["name"] == "_finite",
          iat_va="0x1468f2910",
          expected_dll="api-ms-win-crt-math-l1-1-0.dll",
          expected_name="_finite",
          actual_dll=finite_slot["dll"] if finite_slot else None,
          actual_name=finite_slot["name"] if finite_slot else None)

    for name, va, exp_hex in FUNCTIONS:
        actual = pe.read(va, len(bytes.fromhex(exp_hex))).hex()
        check("functions", name, actual == exp_hex, va="0x%x" % va,
              expected_hex=exp_hex, actual_hex=actual)

    for name, va, nbytes, exp_hex in WINDOWS:
        actual = pe.read(va, nbytes).hex()
        check("windows", name, actual == exp_hex, va="0x%x" % va,
              byte_length=nbytes, expected_hex=exp_hex, actual_hex=actual)

    for name, va, ilen, disp_off, kind, target_va, _resolved_flag, exp_hex in XREFS:
        raw = pe.read(va, ilen)
        raw_hex = raw.hex()
        disp = struct.unpack_from("<i", raw, disp_off)[0]
        resolved = (va + ilen + disp) & 0xFFFFFFFFFFFFFFFF
        ok = (raw_hex == exp_hex and resolved == target_va)
        check("xrefs", name, ok, va="0x%x" % va, kind=kind,
              instruction_len=ilen, disp_offset=disp_off,
              expected_target_va="0x%x" % target_va,
              resolved_target_va="0x%x" % resolved,
              expected_hex=exp_hex, actual_hex=raw_hex)

    for name, va, nbytes, exp_hex, note in CONSTANTS:
        actual = pe.read(va, nbytes).hex()
        check("constants", name, actual == exp_hex, va="0x%x" % va,
              byte_length=nbytes, expected_hex=exp_hex, actual_hex=actual,
              decoded=note)

    for (name, va, nbytes, exp_hex, name_ptr, expected_name, q18, q30) in REFLECTION_PROPERTIES:
        raw = pe.read(va, nbytes)
        actual_name_ptr = struct.unpack_from("<Q", raw, 0)[0]
        actual_q18 = struct.unpack_from("<Q", raw, 0x18)[0]
        actual_q30 = struct.unpack_from("<Q", raw, 0x30)[0]
        actual_name = pe.cstring(actual_name_ptr)
        ok = (raw.hex() == exp_hex and actual_name_ptr == name_ptr
              and actual_q18 == q18 and actual_q30 == q30
              and actual_name == expected_name)
        derived_offset = (actual_q30 >> 16) & 0xFFFF
        check("reflection_properties", name, ok, va="0x%x" % va,
              byte_length=nbytes, expected_hex=exp_hex, actual_hex=raw.hex(),
              expected_name=expected_name, actual_name=actual_name,
              expected_name_ptr="0x%x" % name_ptr,
              actual_name_ptr="0x%x" % actual_name_ptr,
              expected_q18="0x%x" % q18, actual_q18="0x%x" % actual_q18,
              expected_q30="0x%x" % q30, actual_q30="0x%x" % actual_q30,
              derived_field_offset=derived_offset,
              note=REFLECTION_NOTES.get(name, ""))

    for (name, va, exp_raw30, reg_va, slot_va, expected_name, name_off) in CLASS_RECORDS:
        raw30 = pe.read(va, 0x30).hex()
        q0 = _qword(pe, va)
        q10 = _qword(pe, va + 0x10)
        name_ok = None
        actual_name = None
        if name_off is not None:
            expected_utf16 = expected_name.encode("utf-16le")
            name_ok = pe.read(va + name_off, len(expected_utf16)) == expected_utf16
            actual_name = pe.read(va + name_off, len(expected_utf16)).decode("utf-16le", "replace")
        ok = raw30 == exp_raw30 and q0 == reg_va and q10 == slot_va and (name_ok is not False)
        check("class_records", name, ok, va="0x%x" % va,
              expected_raw30_hex=exp_raw30, actual_raw30_hex=raw30,
              expected_registration_va="0x%x" % reg_va,
              actual_registration_va="0x%x" % q0,
              expected_class_slot_va="0x%x" % slot_va,
              actual_class_slot_va="0x%x" % q10,
              expected_name=expected_name, actual_name=actual_name,
              name_off_in_record=name_off)

    cats = {}
    for c in checks:
        cat = cats.setdefault(c["category"], {"passed": 0, "failed": 0})
        cat["passed" if c["pass"] else "failed"] += 1
    result["categories"] = cats
    result["counts"] = {
        "functions": len(FUNCTIONS),
        "windows": len(WINDOWS),
        "xrefs": len(XREFS),
        "constants": len(CONSTANTS),
        "reflection_properties": len(REFLECTION_PROPERTIES),
        "class_records": len(CLASS_RECORDS),
        "total_checks": len(checks),
        "passed": sum(1 for c in checks if c["pass"]),
        "failed": sum(1 for c in checks if not c["pass"]),
    }
    if result["counts"]["failed"]:
        result["status"] = "FAIL"
    return result


def audit_data(data_root):
    data_root = Path(data_root)
    checks = []

    def check(name, passed, **extra):
        e = {"name": name, "pass": bool(passed)}
        e.update(extra)
        checks.append(e)

    rule_path = data_root / "main_game_rule.json"
    dt_path = data_root / "tables" / "DT_PlayerLevelStatus.json"
    rule_raw = rule_path.read_bytes()
    dt_raw = dt_path.read_bytes()
    rule_sha = hashlib.sha256(rule_raw).hexdigest()
    dt_sha = hashlib.sha256(dt_raw).hexdigest()
    rule = json.loads(rule_raw.decode("utf-8"))
    dt = json.loads(dt_raw.decode("utf-8"))

    check("main_game_rule_sha256", rule_sha == EXPECTED_RULE_SHA256,
          expected=EXPECTED_RULE_SHA256, actual=rule_sha)
    check("player_level_status_sha256", dt_sha == EXPECTED_DT_SHA256,
          expected=EXPECTED_DT_SHA256, actual=dt_sha)

    assets = rule.get("assets", []) if isinstance(rule, dict) else []
    asset0 = assets[0] if len(assets) == 1 and isinstance(assets[0], dict) else {}
    props = asset0.get("properties", {}) if isinstance(asset0.get("properties", {}), dict) else {}
    rule_top_meta = {
        "category": rule.get("category"),
        "assetCount": rule.get("assetCount"),
        "assets_len": len(assets),
    }
    check("main_game_rule_top_metadata",
          rule_top_meta == {"category": "main_game_rule", "assetCount": 1, "assets_len": 1},
          expected={"category": "main_game_rule", "assetCount": 1, "assets_len": 1},
          actual=rule_top_meta)
    asset_identity = {
        "asset": asset0.get("asset"),
        "className": asset0.get("className"),
        "name": asset0.get("name"),
        "exportIndex": asset0.get("exportIndex"),
    }
    expected_identity = {
        "asset": "/Game/Bacchus/Gameplay/MainGame/DA_MainGameRule",
        "className": "BCS_MainGameRuleDataAsset",
        "name": "DA_MainGameRule",
        "exportIndex": 0,
    }
    check("main_game_rule_asset_identity", asset_identity == expected_identity,
          expected=expected_identity, actual=asset_identity)
    check("main_game_rule_initial_alcohol_max_14",
          props.get("InitialAlcoholMax") == 14,
          expected=14, actual=props.get("InitialAlcoholMax"))
    check("main_game_rule_initial_unlocked_drinks",
          props.get("InitialUnlockedDrinks") == ROLE_TEXT["InitialUnlockedDrinks"],
          expected=ROLE_TEXT["InitialUnlockedDrinks"],
          actual=props.get("InitialUnlockedDrinks"))
    check("main_game_rule_game_level_datas_5",
          props.get("GameLevelDatas") == ROLE_TEXT["GameLevelDatas"],
          expected=ROLE_TEXT["GameLevelDatas"],
          actual=props.get("GameLevelDatas"))
    check("main_game_rule_player_level_data_table",
          props.get("PlayerLevelDataTable") == {
              "asset": "/Game/Bacchus/Gameplay/MainGame/DT_PlayerLevelStatus"
          },
          actual=props.get("PlayerLevelDataTable"))
    check("main_game_rule_max_search_available_count_4",
          props.get("MaxSearchAvailableCount") == 4,
          actual=props.get("MaxSearchAvailableCount"))
    check("main_game_rule_search_count_denominator_5",
          props.get("SearchAvailableCountDenominator") == 5,
          actual=props.get("SearchAvailableCountDenominator"))
    check("main_game_rule_self_destruct_use_count_3",
          props.get("SelfDestructUseCount") == 3,
          actual=props.get("SelfDestructUseCount"))
    hard = props.get("HardModifiers")
    check("main_game_rule_hard_modifiers_serialized_exact",
          hard == ROLE_TEXT["HardModifiers"],
          expected=ROLE_TEXT["HardModifiers"], actual=hard)
    hard_xp_present = isinstance(hard, dict) and "XPMultiplier" in hard
    check("main_game_rule_hard_modifiers_xp_multiplier_absent",
          not hard_xp_present,
          note="HardModifiers serializes no XPMultiplier; default 1.0f comes from rule ctor write at 0x144de80a9 (rule+0x84 = HardModifiers+0x44).")
    absent_keys = [k for k in ABSENT_RULE_PROPERTIES if k not in props]
    present_absent_keys = [k for k in ABSENT_RULE_PROPERTIES if k in props]
    check("main_game_rule_cdo_default_fields_absent",
          len(present_absent_keys) == 0,
          expected_absent=list(ABSENT_RULE_PROPERTIES),
          actually_present=present_absent_keys,
          absent_count=len(absent_keys))
    effective_rule = {
        "InitialCoins": props.get("InitialCoins", 100),
        "ChallengeInitialCoins": props.get("ChallengeInitialCoins", 300),
        "MaxCoins": props.get("MaxCoins", 999),
        "InitialAlcoholMax": props.get("InitialAlcoholMax", 10),
        "MaxAlcoholMax": props.get("MaxAlcoholMax", 99),
        "MaxPlayerLevelOverride": props.get("MaxPlayerLevelOverride", 0),
        "XPMultiplier": hard.get("XPMultiplier", 1.0) if isinstance(hard, dict) else 1.0,
        "GameLevelCount": len(props.get("GameLevelDatas", [])),
    }
    check("main_game_rule_effective_shipped_values",
          effective_rule == EXPECTED_EFFECTIVE_RULE,
          expected=EXPECTED_EFFECTIVE_RULE, actual=effective_rule)

    dt_meta = {
        "asset": dt.get("asset"),
        "className": dt.get("className"),
        "name": dt.get("name"),
        "exportIndex": dt.get("exportIndex"),
        "rowStruct": dt.get("rowStruct"),
        "rowCount": dt.get("rowCount"),
    }
    expected_dt_meta = {
        "asset": "/Game/Bacchus/Gameplay/MainGame/DT_PlayerLevelStatus",
        "className": "DataTable",
        "name": "DT_PlayerLevelStatus",
        "exportIndex": 0,
        "rowStruct": "BCS_PlayerLevelTableRow",
        "rowCount": 20,
    }
    check("player_level_status_metadata", dt_meta == expected_dt_meta,
          expected=expected_dt_meta, actual=dt_meta)
    dt_rows = dt.get("rows", {}) if isinstance(dt, dict) else {}
    key_list = sorted(dt_rows.keys(), key=lambda s: int(s) if str(s).isdigit() else 10 ** 9)
    expected_keys = [str(i) for i in range(1, 21)]
    check("player_level_status_rows_keys_1_to_20", key_list == expected_keys,
          expected=expected_keys, actual=key_list)
    actual_rows = {}
    rows_json = []
    for i in range(1, 21):
        rec = dt_rows.get(str(i))
        if isinstance(rec, dict):
            vals = tuple(rec.get(k) for k in ROW_FIELDS)
            actual_rows[i] = vals
            row_obj = {"Level": i}
            for k, v in zip(ROW_FIELDS, vals):
                row_obj[k] = v
            rows_json.append(row_obj)
        else:
            actual_rows[i] = None
    check("player_level_status_all_20_rows_exact",
          actual_rows == EXPECTED_LEVEL_ROWS,
          expected={str(k): list(v) for k, v in EXPECTED_LEVEL_ROWS.items()},
          actual={str(k): (list(v) if v is not None else None) for k, v in actual_rows.items()})
    check("player_level_status_row1_values",
          actual_rows.get(1) == EXPECTED_LEVEL_ROWS[1],
          expected=list(EXPECTED_LEVEL_ROWS[1]), actual=list(actual_rows[1]) if actual_rows.get(1) else None)
    check("player_level_status_row20_values",
          actual_rows.get(20) == EXPECTED_LEVEL_ROWS[20],
          expected=list(EXPECTED_LEVEL_ROWS[20]), actual=list(actual_rows[20]) if actual_rows.get(20) else None)
    cum_norm = []
    cum_hard = []
    acc_n = 0
    acc_h = 0
    for i in range(1, 21):
        vals = actual_rows.get(i)
        if vals is not None and all(isinstance(v, int) for v in vals[:2]):
            acc_n = (acc_n + vals[0]) & 0xFFFFFFFF
            acc_h = (acc_h + vals[1]) & 0xFFFFFFFF
            if acc_n >= 0x80000000:
                acc_n -= 0x100000000
            if acc_h >= 0x80000000:
                acc_h -= 0x100000000
            cum_norm.append(acc_n)
            cum_hard.append(acc_h)
    check("player_level_status_cumulative_xp_normal",
          cum_norm == EXPECTED_CUMULATIVE_NORMAL,
          expected=EXPECTED_CUMULATIVE_NORMAL, actual=cum_norm)
    check("player_level_status_cumulative_xp_hard",
          cum_hard == EXPECTED_CUMULATIVE_HARD,
          expected=EXPECTED_CUMULATIVE_HARD, actual=cum_hard)

    audit = {
        "schema": "p07_agent7_data_audit/v1",
        "data_root": "analysis/gameplay/extracted/data",
        "files": {
            "main_game_rule.json": {
                "sha256": rule_sha,
                "asset_count": len(assets),
                "asset_identity": asset_identity,
                "property_keys": sorted(props.keys()),
                "relevant_properties": {
                    "InitialAlcoholMax": props.get("InitialAlcoholMax"),
                    "InitialUnlockedDrinks": props.get("InitialUnlockedDrinks"),
                    "GameLevelDatas": props.get("GameLevelDatas"),
                    "HardModifiers": props.get("HardModifiers"),
                    "PlayerLevelDataTable": props.get("PlayerLevelDataTable"),
                    "MaxSearchAvailableCount": props.get("MaxSearchAvailableCount"),
                    "SearchAvailableCountDenominator": props.get("SearchAvailableCountDenominator"),
                    "SelfDestructUseCount": props.get("SelfDestructUseCount"),
                },
                "absent_cdo_default_properties": list(ABSENT_RULE_PROPERTIES),
                "effective_shipped_rule": effective_rule,
                "hard_modifiers_xp_multiplier_serialized": hard_xp_present,
            },
            "tables/DT_PlayerLevelStatus.json": {
                "sha256": dt_sha,
                "metadata": dt_meta,
                "rows": rows_json,
                "cumulative_xp_normal": cum_norm,
                "cumulative_xp_hard": cum_hard,
            },
        },
        "checks": checks,
        "counts": {
            "total": len(checks),
            "passed": sum(1 for c in checks if c["pass"]),
            "failed": sum(1 for c in checks if not c["pass"]),
        },
        "notes": [
            "DA_MainGameRule serializes InitialAlcoholMax=14 (constructor CDO default is 10), InitialUnlockedDrinks=2 and GameLevelDatas=5.",
            "DA_MainGameRule omits InitialCoins/ChallengeInitialCoins/MaxCoins/MaxAlcoholMax/MaxPlayerLevelOverride and HardModifiers omits XPMultiplier; effective values 100/300/999/99/0/1.0 come from MainGameRuleCtor immediate writes verified in WINDOWS.",
            "ClearRunInit writes rule.InitialAlcoholMax (14) then ApplyLevelRow(row1) overwrites base alcohol to DT row1 AlcoholMax=15 and clamps against MaxAlcoholMax=99; effective fresh-run base alcohol is therefore 15, not 14.",
            "DT_PlayerLevelStatus rows 1..20 are serialized out of key order; cumulative arrays are computed from XPToThisLevel / XPToThisLevelHard using signed int32 addition.",
        ],
    }
    return audit


# ---------------------------------------------------------------------------
# Reference models (transcribed from the disassembly verified above)
# ---------------------------------------------------------------------------
import copy  # noqa: E402  (kept next to the models that use it)

INT32_MASK = 0xFFFFFFFF

STATE_DEFAULTS = {
    "dirty": 0,
    "rule_present": 1,
    "initial_coins": 100,
    "challenge_initial_coins": 300,
    "max_coins": 999,
    "initial_alcohol_max": 14,
    "max_alcohol_max": 99,
    "max_level_override": 0,
    "game_level_count": 5,
    "xp_multiplier": 1.0,
    "table_present": 1,
    "current_game_level": 1,
    "difficulty_byte": 0,
    "player_level": 1,
    "raw_xp": 0,
    "run_alcohol_consumed": 0,
    "coins": 0,
    "base_alcohol": 0,
    "alcohol_bonus_240": 0,
    "cached_alcohol_max": 0,
    "suppress_alcohol_event": 0,
    "lp": 0,
    "max_lp": 0,
    "trick_count": 0,
    "hand_limit": 5,
    "soul_capacity": 0,
    "soul_variety": 0,
    "soul_present": 0,
    "soul_2b0": 0,
    "soul_248": 0,
    "active_run": 0,
    "byte_1b8": 0,
    "word_1b6": 0,
    "qword_1c8": 0,
    "qword_1c0": 0,
    "flag_1d4": 0,
    "dword_1d0": 1,
    "dword_260": 0,
    "byte_232": 0,
    "flag_1ec": 0,
    "word_25c": 0,
    "flag_1a0": 0,
    "dword_1d8": 1,
    "byte_1e0": 0,
    "dword_1e4": 0,
    "dword_26c": 1,
    "stub": 0,
}


def f32(x):
    """Round a numeric value to IEEE-754 binary32 (as an f32 memory field)."""
    x = float(x)
    try:
        return struct.unpack("<f", struct.pack("<f", x))[0]
    except OverflowError:
        return math.copysign(math.inf, x)


def s32(x):
    x = int(x) & INT32_MASK
    return x - 0x100000000 if x >= 0x80000000 else x


def s64(x):
    x = int(x)
    if x < 0:
        return -((-x) & 0xFFFFFFFFFFFFFFFF)
    return x & 0xFFFFFFFFFFFFFFFF


def _state(state):
    s = dict(STATE_DEFAULTS)
    if state:
        s.update(copy.deepcopy(state))
    for k in ("dirty", "rule_present", "table_present", "soul_present",
              "suppress_alcohol_event", "stub", "flag_1ec"):
        if k in s:
            s[k] = 1 if s[k] else 0
    # +0x1ec is the single byte read by ApplyLevelRow as its alcohol-event
    # suppression flag; vectors may spell it suppress_alcohol_event.
    if state and "suppress_alcohol_event" in state:
        s["flag_1ec"] = 1 if state["suppress_alcohol_event"] else 0
    return s


def _rows_map(rows):
    """JSON object keys -> int level.  A null entry models a missing row."""
    if rows is None:
        return {}
    out = {}
    if isinstance(rows, dict):
        items = rows.items()
    elif isinstance(rows, list):
        items = enumerate(rows, 1)
    else:
        return out
    for k, v in items:
        try:
            lvl = int(k)
        except (TypeError, ValueError):
            continue
        out[lvl] = v if isinstance(v, dict) else None
    return out


def _row(rows_map, level):
    r = rows_map.get(level)
    return r if isinstance(r, dict) else None


def _get_difficulty(stub, rule_present, game_level_count, current_game_level,
                    difficulty_byte):
    if stub:
        return 0
    if rule_present and s32(game_level_count) > 1 and \
            s32(current_game_level) == s32(game_level_count):
        return 1
    return int(difficulty_byte) & 0xFF


def model_get_difficulty(stub=False, rule_present=True, game_level_count=5,
                         current_game_level=1, difficulty_byte=0):
    return _get_difficulty(bool(stub), bool(rule_present), game_level_count,
                           current_game_level, difficulty_byte)


def model_is_in_challenge_mode(stub=False, rule_present=True,
                               game_level_count=5, current_game_level=1):
    if stub:
        return False
    return bool(rule_present and s32(game_level_count) > 1
                and s32(current_game_level) == s32(game_level_count))


def _effective_xp_by_difficulty(raw_xp, difficulty, stub=False,
                                rule_present=True, xp_multiplier=1.0):
    diff = 0 if stub else (int(difficulty) & 0xFF)
    if (not stub) and diff == 1 and rule_present:
        mult = f32(xp_multiplier)
    else:
        mult = 1.0
    if (not math.isfinite(mult)) or (not (mult >= 0.0)):
        mult = 1.0
    raw = s32(raw_xp)
    if raw < 0:
        raw = 0
    product = float(raw) * float(mult)
    floored = math.floor(product)
    if floored < 0:
        return 0
    if floored > INT_MAX:
        return INT_MAX
    return int(floored)


def model_effective_xp_by_difficulty(raw_xp, difficulty, stub=False,
                                     rule_present=True, xp_multiplier=1.0):
    return _effective_xp_by_difficulty(raw_xp, difficulty, bool(stub),
                                       bool(rule_present), xp_multiplier)


def model_effective_total_xp(raw_xp, difficulty_byte=0, stub=False,
                             rule_present=True, game_level_count=5,
                             current_game_level=1, xp_multiplier=1.0):
    diff = _get_difficulty(bool(stub), bool(rule_present), game_level_count,
                           current_game_level, difficulty_byte)
    return _effective_xp_by_difficulty(raw_xp, diff, bool(stub),
                                       bool(rule_present), xp_multiplier)


def _max_player_level(table_present, rows_count, override=0,
                      rule_present=True):
    base = int(rows_count) if table_present else 20
    if base < 1:
        base = 1
    if rule_present and s32(override) >= 1:
        return base if base < s32(override) else s32(override)
    return base


def model_max_player_level(table_present=True, row_count=20, override=0,
                           rule_present=True):
    return _max_player_level(bool(table_present), row_count, override,
                             bool(rule_present))


def _calc_level_for_xp(total_xp, difficulty, stub, table_present, rows_map,
                       override=0, rule_present=True):
    if not table_present:
        return 1
    max_lvl = _max_player_level(True, len(rows_map), override, rule_present)
    diff = 0 if stub else (int(difficulty) & 0xFF)
    if max_lvl < 1:
        return max_lvl
    acc = 0
    total = s32(total_xp)
    for level in range(1, max_lvl + 1):
        row = _row(rows_map, level)
        if row is None:
            return max_lvl
        if diff == 1 and s32(row["XPToThisLevelHard"]) >= 0:
            xp = s32(row["XPToThisLevelHard"])
        else:
            xp = s32(row["XPToThisLevel"])
        acc = s32(acc + xp)
        if total < acc:
            return max(level - 1, 1)
    return max_lvl


def model_calc_level_for_xp(total_xp, difficulty=0, stub=False,
                            table_present=True, rows=None, override=0,
                            rule_present=True):
    return _calc_level_for_xp(total_xp, difficulty, bool(stub),
                              bool(table_present), _rows_map(rows), override,
                              bool(rule_present))


def model_cumulative_xp_table(difficulty=0, stub=False, table_present=True,
                              rows=None, override=0, rule_present=True):
    if not table_present:
        return []
    rows_map = _rows_map(rows)
    diff = 0 if stub else (int(difficulty) & 0xFF)
    max_lvl = _max_player_level(True, len(rows_map), override,
                                bool(rule_present))
    if max_lvl < 1:
        return []
    out = []
    acc = 0
    level = 1
    while level <= max_lvl:
        row = _row(rows_map, level)
        if row is None:
            break
        if diff == 1 and s32(row["XPToThisLevelHard"]) >= 0:
            xp = s32(row["XPToThisLevelHard"])
        else:
            xp = s32(row["XPToThisLevel"])
        acc = s32(acc + xp)
        out.append(acc)
        level += 1
        # 0x144e0a854 re-invokes GetMaxPlayerLevel on every iteration; with a
        # static table/rule pointer this is invariant, so the loop bound is
        # unchanged in the reference model.
        max_lvl = _max_player_level(True, len(rows_map), override,
                                    bool(rule_present))
    return out


def _get_alcohol_max(s):
    total = s32(s["base_alcohol"]) + s32(s["alcohol_bonus_240"])
    if s["soul_present"]:
        total += s32(s["soul_2b0"]) + s32(s["soul_248"])
    cap = s32(s["max_alcohol_max"]) if s["rule_present"] else INT_MAX
    if cap < 0:
        cap = 0
    result = total if total < cap else cap
    if result > 0:
        return s32(result)
    return 0


def model_get_alcohol_max(base_alcohol=0, alcohol_bonus_240=0,
                          soul_present=False, soul_2b0=0, soul_248=0,
                          rule_present=True, max_alcohol_max=99):
    s = {
        "base_alcohol": base_alcohol,
        "alcohol_bonus_240": alcohol_bonus_240,
        "soul_present": 1 if soul_present else 0,
        "soul_2b0": soul_2b0,
        "soul_248": soul_248,
        "rule_present": 1 if rule_present else 0,
        "max_alcohol_max": max_alcohol_max,
    }
    return _get_alcohol_max(s)


def _apply_level_row_mut(s, row):
    events = []
    cap = s32(s["max_alcohol_max"]) if s["rule_present"] else INT_MAX
    row_alc = s32(row["AlcoholMax"])
    new_base = row_alc if row_alc < cap else cap
    if new_base < 0:
        new_base = 0
    old_base = s32(s["base_alcohol"])
    if new_base != old_base:
        s["base_alcohol"] = new_base
        if not s["dirty"]:
            s["dirty"] = 1
            events.append(["+0xb0", 1])
    if not s["flag_1ec"]:
        alc = _get_alcohol_max(s)
        old_cached = s32(s["cached_alcohol_max"])
        if old_cached != alc:
            events.append(["+0xa0", old_cached, alc])
            s["cached_alcohol_max"] = alc
    row_lp = s32(row["LP"])
    s["lp"] = row_lp
    s["max_lp"] = row_lp
    tc = s32(row["TrickCount"])
    tc = tc if tc < 5 else 5
    tc = tc if tc > 0 else 0
    s["trick_count"] = tc
    if not s["dirty"]:
        s["dirty"] = 1
        events.append(["+0xb0", 1])
    hl = s32(row["HandLimit"])
    s["hand_limit"] = hl if hl > 0 else 0
    s["soul_capacity"] = s32(row["SoulCapacity"])
    s["soul_variety"] = s32(row["SoulVariety"])
    return events


def model_apply_level_row(state=None, row=None):
    s = _state(state)
    events = _apply_level_row_mut(s, row)
    return {
        "base_alcohol": s["base_alcohol"],
        "cached_alcohol_max": s["cached_alcohol_max"],
        "dirty": s["dirty"],
        "events": events,
        "hand_limit": s["hand_limit"],
        "lp": s["lp"],
        "max_lp": s["max_lp"],
        "soul_capacity": s["soul_capacity"],
        "soul_variety": s["soul_variety"],
        "trick_count": s["trick_count"],
    }


def _add_battle_xp_result(s, events, effective, level_up, out_kind,
                          diff_call_made):
    return {
        "base_alcohol": s["base_alcohol"],
        "cached_alcohol_max": s["cached_alcohol_max"],
        "diff_call_made": bool(diff_call_made),
        "dirty": s["dirty"],
        "effective_xp": effective,
        "events": events,
        "hand_limit": s["hand_limit"],
        "level_up": bool(level_up),
        "lp": s["lp"],
        "max_lp": s["max_lp"],
        "out_tarray": out_kind,
        "player_level": s["player_level"],
        "raw_xp": s["raw_xp"],
        "run_alcohol_consumed": s["run_alcohol_consumed"],
        "soul_capacity": s["soul_capacity"],
        "soul_variety": s["soul_variety"],
        "trick_count": s["trick_count"],
    }


def model_add_battle_xp(state=None, delta=0, rows=None, table_present=True,
                        stub=False):
    s = _state(state)
    stub = bool(stub)
    table_present = bool(table_present)
    rows_map = _rows_map(rows)
    events = []
    old_run = s32(s["run_alcohol_consumed"])
    s["run_alcohol_consumed"] = 0
    d = s32(delta)
    if d < 0:
        d = 0
    if d <= 0 or not table_present:
        if old_run != 0 and not s["dirty"]:
            s["dirty"] = 1
            events.append(["+0xb0", 1])
        return _add_battle_xp_result(s, events, None, False, "empty", False)

    raw_sum = s64(s32(s["raw_xp"])) + s64(d)
    raw_new = INT_MAX if raw_sum > INT_MAX else s32(raw_sum)
    s["raw_xp"] = raw_new
    diff = _get_difficulty(stub, s["rule_present"], s["game_level_count"],
                           s["current_game_level"], s["difficulty_byte"])
    effective = _effective_xp_by_difficulty(raw_new, diff, stub,
                                            s["rule_present"],
                                            s["xp_multiplier"])
    events.append(["+0x158", effective])
    diff_for_level = _get_difficulty(stub, s["rule_present"],
                                     s["game_level_count"],
                                     s["current_game_level"],
                                     s["difficulty_byte"])
    new_level = _calc_level_for_xp(effective, diff_for_level, stub,
                                   table_present, rows_map,
                                   s["max_level_override"],
                                   bool(s["rule_present"]))
    old_level = s32(s["player_level"])
    level_up = new_level > old_level
    out_kind = "empty"
    diff_call_made = False
    if level_up:
        old_row = _row(rows_map, old_level) if table_present else None
        old_level_saved = old_level
        s["player_level"] = new_level
        new_row = _row(rows_map, new_level) if table_present else None
        if new_row is not None:
            old_lp = s32(s["lp"])
            old_max_lp = s32(s["max_lp"])
            events.extend(_apply_level_row_mut(s, new_row))
            delta_max = s32(s32(s["max_lp"]) - old_max_lp)
            if delta_max < 0:
                delta_max = 0
            candidate = s32(old_lp + delta_max)
            new_max_lp = s32(s["max_lp"])
            new_lp = candidate if candidate < new_max_lp else new_max_lp
            if new_lp <= 0:
                new_lp = 0
            s["lp"] = new_lp
            if old_lp != new_lp:
                events.append(["+0xc0", old_lp, new_lp])
            if old_row is not None:
                diff_call_made = True
                out_kind = "opaque_0x144e03bf0_result"
        events.append(["+0x148", old_level_saved, new_level])
    if not s["dirty"]:
        s["dirty"] = 1
        events.append(["+0xb0", 1])
    return _add_battle_xp_result(s, events, effective, level_up, out_kind,
                                 diff_call_made)


def model_add_run_alcohol_consumed(run_alcohol_consumed=0, delta=0, dirty=0):
    old = s32(run_alcohol_consumed)
    d = s32(delta)
    dirty = 1 if dirty else 0
    events = []
    if d <= 0:
        return {"changed": False, "dirty": dirty, "events": events,
                "run_alcohol_consumed": old}
    total = s64(old) + s64(d)
    new = INT_MAX if total >= INT_MAX else s32(total)
    if old == new:
        return {"changed": False, "dirty": dirty, "events": events,
                "run_alcohol_consumed": new}
    changed = True
    if not dirty:
        dirty = 1
        events.append(["+0xb0", 1])
    return {"changed": changed, "dirty": dirty, "events": events,
            "run_alcohol_consumed": new}


def _set_coin_core(coins, value, notify, max_coins, rule_present, dirty,
                   message_service_available):
    old = s32(coins)
    val = s32(value)
    dirty = 1 if dirty else 0
    max_c = s32(max_coins) if rule_present else INT_MAX
    capped = val if val < max_c else max_c
    new = capped if capped > 0 else 0
    events = []
    messages = []
    if old == new:
        return {"coins": new, "dirty": dirty, "events": events,
                "messages": messages}
    # new != old because old != new in the C++ path: store first, then emit.
    events.append(["+0x40", old, new])
    if message_service_available:
        if old > 0 and new == 0:
            messages.append(["broke", 1])
        if notify and new > old:
            messages.append(["gain", s32(new - old)])
    if not dirty:
        dirty = 1
        events.append(["+0xb0", 1])
    return {"coins": new, "dirty": dirty, "events": events,
            "messages": messages}


def model_set_coin_core(coins=0, value=0, notify=False, max_coins=999,
                        rule_present=True, dirty=0,
                        message_service_available=True):
    return _set_coin_core(coins, value, bool(notify), max_coins,
                          bool(rule_present), dirty,
                          bool(message_service_available))


def model_set_coin_wrapper(coins=0, value=0, max_coins=999,
                           rule_present=True, dirty=0,
                           message_service_available=True):
    return _set_coin_core(coins, value, True, max_coins,
                          bool(rule_present), dirty,
                          bool(message_service_available))


def model_set_coin_thunk(coins=0, value=0, max_coins=999,
                         rule_present=True, dirty=0,
                         message_service_available=True):
    return _set_coin_core(coins, value, True, max_coins,
                          bool(rule_present), dirty,
                          bool(message_service_available))


def model_add_coin_wrapper(coins=0, delta=0, max_coins=999,
                           rule_present=True, dirty=0,
                           message_service_available=True):
    old = s32(coins)
    d = s32(delta)
    total = s64(old) + s64(d)
    if total > INT_MAX:
        val = INT_MAX
    elif total < INT_MIN:
        val = INT_MIN
    else:
        val = int(total)
    res = _set_coin_core(old, val, True, max_coins, bool(rule_present),
                         dirty, bool(message_service_available))
    out = {"setcoin_input_value": val}
    out.update(res)
    return out


def _set_lp(lp, max_lp, value, dirty):
    old = s32(lp)
    mx = s32(max_lp)
    val = s32(value)
    dirty = 1 if dirty else 0
    capped = val if val < mx else mx
    new = capped if capped > 0 else 0
    events = []
    if old == new:
        return {"dirty": dirty, "events": events, "lp": new}
    events.append(["+0xc0", old, new])
    if not dirty:
        dirty = 1
        events.append(["+0xb0", 1])
    return {"dirty": dirty, "events": events, "lp": new}


def model_set_lp(lp=0, max_lp=0, value=0, dirty=0):
    return _set_lp(lp, max_lp, value, dirty)


def model_add_lp_thunk(lp=0, max_lp=0, delta=0, dirty=0):
    value = s32(s32(lp) + s32(delta))
    return _set_lp(lp, max_lp, value, dirty)


def model_reset_lp_thunk(lp=0, max_lp=0, dirty=0):
    return _set_lp(lp, max_lp, max_lp, dirty)


def model_decrease_lp_thunk(lp=0, max_lp=0, dirty=0):
    value = s32(s32(lp) - 1)
    res = _set_lp(lp, max_lp, value, dirty)
    res["flag_199"] = 0
    return res


def _clear_run_init_impl(state, rows, table_present):
    s = _state(state)
    table_present = bool(table_present)
    rows_map = _rows_map(rows)
    events = []
    s["active_run"] = 0
    s["byte_1b8"] = 0
    s["word_1b6"] = 0
    s["qword_1c8"] = 0
    s["qword_1c0"] = 0
    s["flag_1d4"] = 0
    s["dword_1d0"] = 1
    s["flag_1ec"] = 1
    if s["rule_present"]:
        s["coins"] = s32(s["initial_coins"])
        s["base_alcohol"] = s32(s["initial_alcohol_max"])
    s["alcohol_bonus_240"] = 0
    s["player_level"] = 1
    s["raw_xp"] = 0
    s["difficulty_byte"] = 0
    s["run_alcohol_consumed"] = 0
    s["word_25c"] = 0
    s["dword_260"] = 0
    s["hand_limit"] = 5
    row1 = _row(rows_map, 1) if table_present else None
    if row1 is not None:
        events.extend(_apply_level_row_mut(s, row1))
    s["current_game_level"] = 1
    s["dword_26c"] = 1
    s["flag_1a0"] = 0
    s["dword_1d8"] = 1
    s["byte_1e0"] = 0
    s["dword_1e4"] = 0
    if not s["dirty"]:
        s["dirty"] = 1
        events.append(["+0xb0", 1])
    events.append(["+0x178"])
    s["trick_count"] = 0
    if s["dirty"]:
        s["dirty"] = 0
        events.append(["+0xb0", 0])
    s["flag_1ec"] = 0
    alc = _get_alcohol_max(s)
    old_cached = s32(s["cached_alcohol_max"])
    if old_cached != alc:
        events.append(["+0xa0", old_cached, alc])
        s["cached_alcohol_max"] = alc
    out = {
        "active_run": s["active_run"],
        "base_alcohol": s["base_alcohol"],
        "byte_1b8": s["byte_1b8"],
        "cached_alcohol_max": s["cached_alcohol_max"],
        "coins": s["coins"],
        "current_game_level": s["current_game_level"],
        "difficulty_byte": s["difficulty_byte"],
        "dirty": s["dirty"],
        "dword_260": s["dword_260"],
        "events": events,
        "flag_1d4": s["flag_1d4"],
        "flag_1ec": s["flag_1ec"],
        "hand_limit": s["hand_limit"],
        "lp": s["lp"],
        "max_lp": s["max_lp"],
        "player_level": s["player_level"],
        "qword_1c0": s["qword_1c0"],
        "qword_1c8": s["qword_1c8"],
        "raw_xp": s["raw_xp"],
        "run_alcohol_consumed": s["run_alcohol_consumed"],
        "soul_capacity": s["soul_capacity"],
        "soul_variety": s["soul_variety"],
        "soul_cleanup_invoked": bool(s["soul_present"]),
        "trick_count": s["trick_count"],
        "virtual_cleanup_invoked": True,
        "word_1b6": s["word_1b6"],
        "word_25c": s["word_25c"],
    }
    return out, s


def model_clear_run_init(state=None, rows=None, table_present=True):
    out, _s = _clear_run_init_impl(state, rows, bool(table_present))
    return out


def model_setup_challenge(state=None, rows=None, table_present=True,
                          stub=False, mode_byte=0, flag_419=0,
                          save_found=False, challenge_save_present=False,
                          challenge_save_1b4=0, normal_save_present=False,
                          normal_save_1b4=0,
                          helper_0x144e09d30_sets_dirty=False):
    if stub or mode_byte != 1 or flag_419 != 0 or not save_found:
        return {"ret": 0, "clear_run_called": False}
    c_out, s = _clear_run_init_impl(state, rows, bool(table_present))
    if challenge_save_present:
        s["dword_260"] = s32(challenge_save_1b4)
    elif mode_byte == 0 and normal_save_present:
        s["dword_260"] = s32(normal_save_1b4)
    else:
        s["dword_260"] = 0
    s["difficulty_byte"] = 1
    if s["rule_present"]:
        s["coins"] = s32(s["challenge_initial_coins"])
        count = s32(s["game_level_count"])
    else:
        s["coins"] = 300
        count = 0
    s["current_game_level"] = count if count > 1 else 1
    # 0x144e0eae9 calls opaque 0x144e09d30 before +0x1d4/+0x232 and the
    # final dirty test.  Its side effects are unresolved; the parameter above
    # only expresses the one dependency (whether it sets +0x41a).
    if helper_0x144e09d30_sets_dirty:
        s["dirty"] = 1
    s["flag_1d4"] = 1
    s["byte_232"] = 0
    events = list(c_out["events"])
    if not s["dirty"]:
        s["dirty"] = 1
        events.append(["+0xb0", 1])
    return {
        "ret": 1,
        "clear_run_called": True,
        "clear_run_events": c_out["events"],
        "events": events,
        "dirty": s["dirty"],
        "coins": s["coins"],
        "current_game_level": s["current_game_level"],
        "difficulty_byte": s["difficulty_byte"],
        "dword_260": s["dword_260"],
        "flag_1d4": s["flag_1d4"],
        "byte_232": s["byte_232"],
        "save_flag_1b8": 1,
        "helper_calls": ["0x144e04bc0", "0x144e09d30"],
        "helper_0x144e09d30_dirty_modeled": bool(helper_0x144e09d30_sets_dirty),
    }


def model_is_challenge_unlocked(stub=False, rule_present=True, unlock_id=10,
                                mode_byte=0, save_3e0_ids=None,
                                save_3d8_ids=None):
    if stub or not rule_present:
        return False
    uid = s32(unlock_id)
    if uid == 0:
        return False
    if save_3e0_ids is not None:
        ids = save_3e0_ids
    elif mode_byte == 0 and save_3d8_ids is not None:
        ids = save_3d8_ids
    else:
        return False
    return any(s32(v) == uid for v in ids)


def model_is_challenge_new(stub=False, rule_present=True, unlock_id=10,
                           mode_byte=0, save_3e0_ids=None,
                           save_3d8_ids=None, save_3e0_flag_1b0=1,
                           save_3d8_flag_1b0=1):
    if save_3e0_ids is not None:
        selected = "3e0"
        flag = save_3e0_flag_1b0
    elif mode_byte == 0 and save_3d8_ids is not None:
        selected = "3d8"
        flag = save_3d8_flag_1b0
    else:
        return False
    unlocked = model_is_challenge_unlocked(
        stub=stub, rule_present=rule_present, unlock_id=unlock_id,
        mode_byte=mode_byte, save_3e0_ids=save_3e0_ids,
        save_3d8_ids=save_3d8_ids)
    if not unlocked:
        return False
    return flag == 0


def model_reset_progress_for_new_game_head(stub=False, mode_byte=0,
                                           flag_418=0, flag_419=0,
                                           active_run=0,
                                           setup_challenge_result=False):
    if (not stub) and mode_byte == 1:
        return {"kind": "delegate_setup_challenge",
                "ret": bool(setup_challenge_result)}
    if flag_418 != 0 or flag_419 != 0:
        return {"kind": "blocked_flags", "ret": 0}
    if active_run != 0:
        return {
            "kind": "active_run_cleared",
            "ret": 1,
            "active_run": 0,
            "byte_1b8": 0,
            "word_1b6": 0,
            "qword_1c8": 0,
            "run_clear_called": True,
        }
    return {"kind": "unresolved_normal_branch", "ret": None}


def model_start_new_game_with_difficulty(
        mode_byte=0, flag_418=0, flag_419=0, stub=False,
        requested_difficulty=0, mode1_prep_ok=True, reset_return=True,
        old_difficulty=0, current_active_run=0, current_flag_1d4=0):
    res = {
        "ret": 0,
        "mode1_prep_called": False,
        "reset_called": False,
        "post_success_called": False,
        "active_run": current_active_run,
        "flag_1d4": 1 if current_flag_1d4 else 0,
        "difficulty_byte": int(old_difficulty) & 0xFF,
        "difficulty_during_reset": None,
    }
    if flag_418 != 0 or flag_419 != 0:
        return res
    if mode_byte == 1:
        res["mode1_prep_called"] = True
        if not mode1_prep_ok:
            return res
    res["active_run"] = 0
    res["flag_1d4"] = 0
    during = 0 if stub else (int(requested_difficulty) & 0xFF)
    res["difficulty_during_reset"] = during
    res["reset_called"] = True
    if not reset_return:
        res["difficulty_byte"] = int(old_difficulty) & 0xFF
        return res
    res["difficulty_byte"] = during
    res["post_success_called"] = True
    res["ret"] = 1
    return res


MODELS = {
    "get_difficulty": model_get_difficulty,
    "is_in_challenge_mode": model_is_in_challenge_mode,
    "effective_xp_by_difficulty": model_effective_xp_by_difficulty,
    "effective_total_xp": model_effective_total_xp,
    "max_player_level": model_max_player_level,
    "calc_level_for_xp": model_calc_level_for_xp,
    "cumulative_xp_table": model_cumulative_xp_table,
    "get_alcohol_max": model_get_alcohol_max,
    "apply_level_row": model_apply_level_row,
    "add_battle_xp": model_add_battle_xp,
    "add_run_alcohol_consumed": model_add_run_alcohol_consumed,
    "set_coin_core": model_set_coin_core,
    "set_coin_wrapper": model_set_coin_wrapper,
    "set_coin_thunk": model_set_coin_thunk,
    "add_coin_wrapper": model_add_coin_wrapper,
    "set_lp": model_set_lp,
    "add_lp_thunk": model_add_lp_thunk,
    "reset_lp_thunk": model_reset_lp_thunk,
    "decrease_lp_thunk": model_decrease_lp_thunk,
    "clear_run_init": model_clear_run_init,
    "setup_challenge": model_setup_challenge,
    "is_challenge_unlocked": model_is_challenge_unlocked,
    "is_challenge_new": model_is_challenge_new,
    "reset_progress_for_new_game_head": model_reset_progress_for_new_game_head,
    "start_new_game_with_difficulty": model_start_new_game_with_difficulty,
}


# ---------------------------------------------------------------------------
# Deterministic vectors
# ---------------------------------------------------------------------------
def _vrow(xp=0, xph=0, alc=15, trick=0, hand=2, lp=0, sc=3, sv=7):
    return {
        "XPToThisLevel": xp,
        "XPToThisLevelHard": xph,
        "AlcoholMax": alc,
        "TrickCount": trick,
        "HandLimit": hand,
        "LP": lp,
        "SoulCapacity": sc,
        "SoulVariety": sv,
    }


SYN_ROWS = {
    "1": _vrow(0, 0, 15, 0, 2, 0, 3, 7),
    "2": _vrow(30, 33, 16, 1, 3, 2, 4, 8),
    "3": _vrow(50, 60, 17, 2, 4, 1, 5, 9),
    "4": _vrow(100, 120, 18, 3, 4, 1, 6, 11),
}


def _clear_expected(**over):
    base = {
        "active_run": 0,
        "base_alcohol": 15,
        "byte_1b8": 0,
        "cached_alcohol_max": 15,
        "coins": 100,
        "current_game_level": 1,
        "difficulty_byte": 0,
        "dirty": 0,
        "dword_260": 0,
        "events": [["+0xb0", 1], ["+0x178"], ["+0xb0", 0], ["+0xa0", 0, 15]],
        "flag_1d4": 0,
        "flag_1ec": 0,
        "hand_limit": 2,
        "lp": 0,
        "max_lp": 0,
        "player_level": 1,
        "qword_1c0": 0,
        "qword_1c8": 0,
        "raw_xp": 0,
        "run_alcohol_consumed": 0,
        "soul_capacity": 3,
        "soul_variety": 7,
        "soul_cleanup_invoked": False,
        "trick_count": 0,
        "virtual_cleanup_invoked": True,
        "word_1b6": 0,
        "word_25c": 0,
    }
    base.update(over)
    return base


def _battle_expected(base_alcohol=0, cached_alcohol_max=0,
                     diff_call_made=False, dirty=1, effective_xp=None,
                     events=None, hand_limit=5, level_up=False, lp=0,
                     max_lp=0, out_tarray="empty", player_level=1, raw_xp=0,
                     run_alcohol_consumed=0, soul_capacity=0, soul_variety=0,
                     trick_count=0):
    if events is None:
        events = []
    return {
        "base_alcohol": base_alcohol,
        "cached_alcohol_max": cached_alcohol_max,
        "diff_call_made": bool(diff_call_made),
        "dirty": dirty,
        "effective_xp": effective_xp,
        "events": events,
        "hand_limit": hand_limit,
        "level_up": bool(level_up),
        "lp": lp,
        "max_lp": max_lp,
        "out_tarray": out_tarray,
        "player_level": player_level,
        "raw_xp": raw_xp,
        "run_alcohol_consumed": run_alcohol_consumed,
        "soul_capacity": soul_capacity,
        "soul_variety": soul_variety,
        "trick_count": trick_count,
    }


def _coin_expected(coins, dirty, events, messages):
    return {
        "coins": coins,
        "dirty": dirty,
        "events": events,
        "messages": messages,
    }


def _addcoin_expected(value, coins, dirty, events, messages):
    return {
        "coins": coins,
        "dirty": dirty,
        "events": events,
        "messages": messages,
        "setcoin_input_value": value,
    }


def _lp_expected(lp, dirty, events, flag_199=None):
    out = {"dirty": dirty, "events": events, "lp": lp}
    if flag_199 is not None:
        out["flag_199"] = flag_199
    return out


def run_vectors(audit):
    vectors = []

    def add(vid, group, model, inp, expected, note=""):
        vectors.append({
            "id": vid,
            "group": group,
            "model": model,
            "input": copy.deepcopy(inp),
            "expected": copy.deepcopy(expected),
            "note": note,
        })

    dt_rows = audit["files"]["tables/DT_PlayerLevelStatus.json"]["rows"]
    shipped_rows = {}
    for r in dt_rows:
        shipped_rows[str(r["Level"])] = {
            k: r[k] for k in ROW_FIELDS
        }
    add("difficulty.normal_default", "difficulty",
        "get_difficulty",
        {"stub": False, "rule_present": True, "game_level_count": 5,
         "current_game_level": 1, "difficulty_byte": 0},
        0,
        "0x144e0aad0: rule present, count>1, current!=count -> [+0x254].")
    add("difficulty.normal_byte1", "difficulty",
        "get_difficulty",
        {"stub": False, "rule_present": True, "game_level_count": 5,
         "current_game_level": 3, "difficulty_byte": 1},
        1)
    add("difficulty.forced_hard_last_game_level", "difficulty",
        "get_difficulty",
        {"stub": False, "rule_present": True, "game_level_count": 5,
         "current_game_level": 5, "difficulty_byte": 0},
        1,
        "When currentGameLevel (+0x19c)==GameLevelDatas.Num() and count>1, returns 1 regardless of byte +0x254.")
    add("difficulty.count_must_exceed_one", "difficulty",
        "get_difficulty",
        {"stub": False, "rule_present": True, "game_level_count": 1,
         "current_game_level": 1, "difficulty_byte": 0},
        0)
    add("difficulty.rule_required_for_forced_hard", "difficulty",
        "get_difficulty",
        {"stub": False, "rule_present": False, "game_level_count": 5,
         "current_game_level": 5, "difficulty_byte": 0},
        0)
    add("difficulty.rule_absent_uses_byte", "difficulty",
        "get_difficulty",
        {"stub": False, "rule_present": False, "game_level_count": 5,
         "current_game_level": 5, "difficulty_byte": 1},
        1)
    add("difficulty.stub_true_returns_zero", "difficulty",
        "get_difficulty",
        {"stub": True, "rule_present": True, "game_level_count": 5,
         "current_game_level": 5, "difficulty_byte": 1},
        0,
        "Hypothetical guarded branch: shipping bytes at 0x144480680 are xor al,al; ret.")
    add("difficulty.byte_two_passthrough", "difficulty",
        "get_difficulty",
        {"stub": False, "rule_present": True, "game_level_count": 5,
         "current_game_level": 4, "difficulty_byte": 2},
        2,
        "Byte +0x254 is returned without normalization outside forced-hard.")
    add("difficulty.count_two_current_two", "difficulty",
        "get_difficulty",
        {"stub": False, "rule_present": True, "game_level_count": 2,
         "current_game_level": 2, "difficulty_byte": 0},
        1)

    add("challenge_mode.last_level_true", "challenge_mode",
        "is_in_challenge_mode",
        {"stub": False, "rule_present": True, "game_level_count": 5,
         "current_game_level": 5},
        True)
    add("challenge_mode.earlier_level_false", "challenge_mode",
        "is_in_challenge_mode",
        {"stub": False, "rule_present": True, "game_level_count": 5,
         "current_game_level": 4},
        False)
    add("challenge_mode.count_one_false", "challenge_mode",
        "is_in_challenge_mode",
        {"stub": False, "rule_present": True, "game_level_count": 1,
         "current_game_level": 1},
        False)
    add("challenge_mode.rule_absent_false", "challenge_mode",
        "is_in_challenge_mode",
        {"stub": False, "rule_present": False, "game_level_count": 5,
         "current_game_level": 5},
        False)
    add("challenge_mode.stub_true_false", "challenge_mode",
        "is_in_challenge_mode",
        {"stub": True, "rule_present": True, "game_level_count": 5,
         "current_game_level": 5},
        False,
        "Hypothetical guarded branch; stub is always false in shipping exe.")

    add("effective_xp.normal_ignores_rule_multiplier", "effective_xp",
        "effective_xp_by_difficulty",
        {"raw_xp": 100, "difficulty": 0, "rule_present": True,
         "xp_multiplier": 2.5},
        100)
    add("effective_xp.hard_multiplier_2_5", "effective_xp",
        "effective_xp_by_difficulty",
        {"raw_xp": 100, "difficulty": 1, "rule_present": True,
         "xp_multiplier": 2.5},
        250)
    add("effective_xp.hard_floor_fraction", "effective_xp",
        "effective_xp_by_difficulty",
        {"raw_xp": 101, "difficulty": 1, "rule_present": True,
         "xp_multiplier": 2.5},
        252,
        "101 * 2.5 = 252.5; roundpd imm 1 is floor toward -inf -> 252.")
    add("effective_xp.hard_half", "effective_xp",
        "effective_xp_by_difficulty",
        {"raw_xp": 100, "difficulty": 1, "rule_present": True,
         "xp_multiplier": 0.5},
        50)
    add("effective_xp.hard_zero_multiplier_allowed", "effective_xp",
        "effective_xp_by_difficulty",
        {"raw_xp": 100, "difficulty": 1, "rule_present": True,
         "xp_multiplier": 0.0},
        0)
    add("effective_xp.negative_multiplier_fallback", "effective_xp",
        "effective_xp_by_difficulty",
        {"raw_xp": 100, "difficulty": 1, "rule_present": True,
         "xp_multiplier": -0.5},
        100,
        "Negative multiplier fails comiss mult,0.0 jae and is replaced by 1.0f.")
    add("effective_xp.float32_overflow_fallback", "effective_xp",
        "effective_xp_by_difficulty",
        {"raw_xp": 100, "difficulty": 1, "rule_present": True,
         "xp_multiplier": 1e39},
        100,
        "1e39 overflows binary32 to +inf; _finite returns 0 -> 1.0f fallback.")
    add("effective_xp.tiny_multiplier_float32_zero", "effective_xp",
        "effective_xp_by_difficulty",
        {"raw_xp": 100, "difficulty": 1, "rule_present": True,
         "xp_multiplier": 1e-50},
        0,
        "Binary32 underflows to +0.0, which is finite and >=0, so product is 0.")
    add("effective_xp.negative_raw_clamped_zero", "effective_xp",
        "effective_xp_by_difficulty",
        {"raw_xp": -5, "difficulty": 1, "rule_present": True,
         "xp_multiplier": 2.0},
        0)
    add("effective_xp.product_clamped_intmax", "effective_xp",
        "effective_xp_by_difficulty",
        {"raw_xp": 2147483647, "difficulty": 1, "rule_present": True,
         "xp_multiplier": 2.0},
        2147483647)
    add("effective_xp.hard_requires_rule", "effective_xp",
        "effective_xp_by_difficulty",
        {"raw_xp": 100, "difficulty": 1, "rule_present": False,
         "xp_multiplier": 5.0},
        100,
        "Without rule, block is GetDefaultDifficultyModifiers static block whose +0x44 float is 1.0.")
    add("effective_xp.stub_forces_default_difficulty", "effective_xp",
        "effective_xp_by_difficulty",
        {"raw_xp": 100, "difficulty": 1, "stub": True, "rule_present": True,
         "xp_multiplier": 5.0},
        100,
        "Hypothetical guarded branch; stub true zeroes dl before block selection.")
    add("effective_xp.float32_rounding_exposed", "effective_xp",
        "effective_xp_by_difficulty",
        {"raw_xp": 1000000000, "difficulty": 1, "rule_present": True,
         "xp_multiplier": 1.00000005},
        1000000000,
        "1.00000005 rounds to binary32 1.0; a double-precision model would return 1000000050.")
    add("effective_xp.negative_zero_multiplier", "effective_xp",
        "effective_xp_by_difficulty",
        {"raw_xp": 100, "difficulty": 1, "rule_present": True,
         "xp_multiplier": -0.0},
        0)

    add("effective_total.normal", "effective_total",
        "effective_total_xp",
        {"raw_xp": 100, "difficulty_byte": 0, "rule_present": True,
         "game_level_count": 5, "current_game_level": 1,
         "xp_multiplier": 2.0},
        100)
    add("effective_total.hard_byte", "effective_total",
        "effective_total_xp",
        {"raw_xp": 101, "difficulty_byte": 1, "rule_present": True,
         "game_level_count": 5, "current_game_level": 3,
         "xp_multiplier": 2.5},
        252)
    add("effective_total.last_level_forces_hard", "effective_total",
        "effective_total_xp",
        {"raw_xp": 100, "difficulty_byte": 0, "rule_present": True,
         "game_level_count": 5, "current_game_level": 5,
         "xp_multiplier": 2.0},
        200)
    add("effective_total.challenge_forced_hard", "effective_total",
        "effective_total_xp",
        {"raw_xp": 100, "difficulty_byte": 0, "rule_present": True,
         "game_level_count": 5, "current_game_level": 5,
         "xp_multiplier": 1.5},
        150)
    add("effective_total.stub_true", "effective_total",
        "effective_total_xp",
        {"raw_xp": 100, "difficulty_byte": 1, "stub": True,
         "rule_present": True, "game_level_count": 5,
         "current_game_level": 5, "xp_multiplier": 2.0},
        100,
        "Hypothetical guarded branch; stub true returns difficulty 0.")
    add("effective_total.rule_absent_byte1_default_block", "effective_total",
        "effective_total_xp",
        {"raw_xp": 100, "difficulty_byte": 1, "rule_present": False,
         "game_level_count": 5, "current_game_level": 1,
         "xp_multiplier": 2.0},
        100)
    add("effective_total.count_one_uses_byte", "effective_total",
        "effective_total_xp",
        {"raw_xp": 100, "difficulty_byte": 1, "rule_present": True,
         "game_level_count": 1, "current_game_level": 1,
         "xp_multiplier": 2.0},
        200,
        "Count=1 disables forced hard, but byte +0x254=1 still selects rule.HardModifiers.XPMultiplier.")

    add("level.max_shipped_table", "level_table",
        "max_player_level",
        {"table_present": True, "row_count": 20, "override": 0,
         "rule_present": True},
        20)
    add("level.max_override_5", "level_table",
        "max_player_level",
        {"table_present": True, "row_count": 20, "override": 5,
         "rule_present": True},
        5)
    add("level.max_override_larger_than_table", "level_table",
        "max_player_level",
        {"table_present": True, "row_count": 20, "override": 100,
         "rule_present": True},
        20)
    add("level.max_override_zero_ignored", "level_table",
        "max_player_level",
        {"table_present": True, "row_count": 20, "override": 0,
         "rule_present": True},
        20)
    add("level.max_override_negative_ignored", "level_table",
        "max_player_level",
        {"table_present": True, "row_count": 20, "override": -3,
         "rule_present": True},
        20)
    add("level.max_override_requires_rule", "level_table",
        "max_player_level",
        {"table_present": True, "row_count": 20, "override": 5,
         "rule_present": False},
        20)
    add("level.max_absent_table_20", "level_table",
        "max_player_level",
        {"table_present": False, "override": 0, "rule_present": True},
        20)
    add("level.max_absent_table_override_5", "level_table",
        "max_player_level",
        {"table_present": False, "override": 5, "rule_present": True},
        5,
        "GetMaxPlayerLevel uses base=20 when table pointer is null, then applies rule override >=1.")
    add("level.max_zero_rows_clamped_one", "level_table",
        "max_player_level",
        {"table_present": True, "row_count": 0, "override": 0,
         "rule_present": True},
        1)
    add("level.max_override_one", "level_table",
        "max_player_level",
        {"table_present": True, "row_count": 20, "override": 1,
         "rule_present": True},
        1)

    add("level.calc_0_to_1", "level_calc", "calc_level_for_xp",
        {"total_xp": 0, "difficulty": 0, "rows": "shipped_20"}, 1)
    add("level.calc_29_still_1", "level_calc", "calc_level_for_xp",
        {"total_xp": 29, "difficulty": 0, "rows": "shipped_20"}, 1)
    add("level.calc_30_is_2", "level_calc", "calc_level_for_xp",
        {"total_xp": 30, "difficulty": 0, "rows": "shipped_20"}, 2)
    add("level.calc_62_still_2", "level_calc", "calc_level_for_xp",
        {"total_xp": 62, "difficulty": 0, "rows": "shipped_20"}, 2)
    add("level.calc_63_is_3", "level_calc", "calc_level_for_xp",
        {"total_xp": 63, "difficulty": 0, "rows": "shipped_20"}, 3)
    add("level.calc_100_is_4", "level_calc", "calc_level_for_xp",
        {"total_xp": 100, "difficulty": 0, "rows": "shipped_20"}, 4)
    add("level.calc_1371_is_19", "level_calc", "calc_level_for_xp",
        {"total_xp": 1371, "difficulty": 0, "rows": "shipped_20"}, 19)
    add("level.calc_1372_is_20", "level_calc", "calc_level_for_xp",
        {"total_xp": 1372, "difficulty": 0, "rows": "shipped_20"}, 20)
    add("level.calc_intmax_is_20", "level_calc", "calc_level_for_xp",
        {"total_xp": 2147483647, "difficulty": 0, "rows": "shipped_20"}, 20)
    add("level.calc_negative_is_1", "level_calc", "calc_level_for_xp",
        {"total_xp": -1, "difficulty": 0, "rows": "shipped_20"}, 1)
    add("level.calc_hard_32_is_1", "level_calc", "calc_level_for_xp",
        {"total_xp": 32, "difficulty": 1, "rows": "shipped_20"}, 1)
    add("level.calc_hard_33_is_2", "level_calc", "calc_level_for_xp",
        {"total_xp": 33, "difficulty": 1, "rows": "shipped_20"}, 2)
    add("level.calc_hard_70_is_2", "level_calc", "calc_level_for_xp",
        {"total_xp": 70, "difficulty": 1, "rows": "shipped_20"}, 2)
    add("level.calc_hard_71_is_3", "level_calc", "calc_level_for_xp",
        {"total_xp": 71, "difficulty": 1, "rows": "shipped_20"}, 3)
    add("level.calc_hard_1933_is_19", "level_calc", "calc_level_for_xp",
        {"total_xp": 1933, "difficulty": 1, "rows": "shipped_20"}, 19)
    add("level.calc_hard_1934_is_20", "level_calc", "calc_level_for_xp",
        {"total_xp": 1934, "difficulty": 1, "rows": "shipped_20"}, 20)
    add("level.calc_stub_true_uses_normal_table", "level_calc",
        "calc_level_for_xp",
        {"total_xp": 32, "difficulty": 1, "stub": True,
         "rows": "shipped_20"},
        2,
        "Hard threshold for level 2 is 33, normal is 30; stub forces difficulty 0 -> level 2.")
    add("level.calc_override_caps_5", "level_calc", "calc_level_for_xp",
        {"total_xp": 412, "difficulty": 0, "rows": "shipped_20",
         "override": 5},
        5)
    add("level.calc_no_override_412_is_9", "level_calc", "calc_level_for_xp",
        {"total_xp": 412, "difficulty": 0, "rows": "shipped_20"},
        9)
    add("level.calc_absent_table_returns_1", "level_calc",
        "calc_level_for_xp",
        {"total_xp": 1000, "difficulty": 0, "table_present": False,
         "rows": "shipped_20"},
        1)
    add("level.calc_negative_hard_field_uses_normal", "level_calc",
        "calc_level_for_xp",
        {"total_xp": 25, "difficulty": 1,
         "rows": {"1": _vrow(0, -1), "2": _vrow(20, -1, 16)}},
        2,
        "Row hard field <0 selects normal XPToThisLevel; row1=0,row2=20, total25 -> level2.")
    add("level.calc_missing_row_returns_maxlevel", "level_calc",
        "calc_level_for_xp",
        {"total_xp": 0, "difficulty": 0,
         "rows": {"1": _vrow(0, 0), "2": None, "3": _vrow(10, 10)}},
        3,
        "GetLevelRow null mid-loop returns max player level (row map count=3) per 0x144e080af/0x144e080e8.")
    add("level.calc_rule_absent_override_ignored", "level_calc",
        "calc_level_for_xp",
        {"total_xp": 1372, "difficulty": 0, "rows": "shipped_20",
         "override": 5, "rule_present": False},
        20)

    add("level.cum_normal_shipped", "level_cumulative",
        "cumulative_xp_table",
        {"difficulty": 0, "rows": "shipped_20"},
        EXPECTED_CUMULATIVE_NORMAL)
    add("level.cum_hard_shipped", "level_cumulative",
        "cumulative_xp_table",
        {"difficulty": 1, "rows": "shipped_20"},
        EXPECTED_CUMULATIVE_HARD)
    add("level.cum_stub_true_normal", "level_cumulative",
        "cumulative_xp_table",
        {"difficulty": 1, "stub": True, "rows": "shipped_20"},
        EXPECTED_CUMULATIVE_NORMAL)
    add("level.cum_override_5", "level_cumulative",
        "cumulative_xp_table",
        {"difficulty": 0, "rows": "shipped_20", "override": 5},
        EXPECTED_CUMULATIVE_NORMAL[:5])
    add("level.cum_override_1", "level_cumulative",
        "cumulative_xp_table",
        {"difficulty": 0, "rows": "shipped_20", "override": 1},
        [0])
    add("level.cum_absent_table_empty", "level_cumulative",
        "cumulative_xp_table",
        {"difficulty": 0, "table_present": False, "rows": "shipped_20"},
        [])
    add("level.cum_missing_row_stops", "level_cumulative",
        "cumulative_xp_table",
        {"difficulty": 0,
         "rows": {"1": _vrow(0, 0), "2": None, "3": _vrow(10, 10)}},
        [0])
    add("level.cum_negative_hard_uses_normal", "level_cumulative",
        "cumulative_xp_table",
        {"difficulty": 1,
         "rows": {"1": _vrow(0, -1), "2": _vrow(10, -1),
                  "3": _vrow(20, -1)}},
        [0, 10, 30],
        "Rows with negative hard XP fall back to XPToThisLevel individually.")


    add("alcohol_max.base_only", "alcohol_max", "get_alcohol_max",
        {"base_alcohol": 14}, 14)
    add("alcohol_max.bonus_and_rule_cap", "alcohol_max", "get_alcohol_max",
        {"base_alcohol": 14, "alcohol_bonus_240": 3,
         "max_alcohol_max": 10}, 10)
    add("alcohol_max.cap_zero", "alcohol_max", "get_alcohol_max",
        {"base_alcohol": 14, "alcohol_bonus_240": 3,
         "max_alcohol_max": 0}, 0)
    add("alcohol_max.rule_absent_no_cap", "alcohol_max", "get_alcohol_max",
        {"base_alcohol": 14, "alcohol_bonus_240": 3,
         "rule_present": False}, 17)
    add("alcohol_max.negative_cap_clamped_zero", "alcohol_max",
        "get_alcohol_max",
        {"base_alcohol": 14, "alcohol_bonus_240": 3,
         "max_alcohol_max": -5}, 0)
    add("alcohol_max.soul_bonuses_relative_to_soul_object", "alcohol_max",
        "get_alcohol_max",
        {"base_alcohol": 10, "alcohol_bonus_240": 2,
         "soul_present": True, "soul_2b0": 3, "soul_248": 4},
        19,
        "Soul accessor 0x144e0b870 returns an object; +0x2b0 and +0x248 are read from that object, not from this.")
    add("alcohol_max.soul_bonuses_capped", "alcohol_max", "get_alcohol_max",
        {"base_alcohol": 10, "alcohol_bonus_240": 2,
         "soul_present": True, "soul_2b0": 3, "soul_248": 4,
         "max_alcohol_max": 15}, 15)
    add("alcohol_max.soul_absent_ignores_fields", "alcohol_max",
        "get_alcohol_max",
        {"base_alcohol": 10, "alcohol_bonus_240": 2,
         "soul_present": False, "soul_2b0": 100, "soul_248": 50},
        12)
    add("alcohol_max.negative_total_returns_zero", "alcohol_max",
        "get_alcohol_max",
        {"base_alcohol": 5, "alcohol_bonus_240": 0,
         "soul_present": True, "soul_2b0": -2, "soul_248": -4},
        0)
    add("alcohol_max.large_sum_capped_intmax", "alcohol_max",
        "get_alcohol_max",
        {"base_alcohol": 2147483647, "alcohol_bonus_240": 1,
         "rule_present": False},
        2147483647)
    add("alcohol_max.zero_total", "alcohol_max", "get_alcohol_max",
        {}, 0)
    add("alcohol_max.negative_bonus", "alcohol_max", "get_alcohol_max",
        {"base_alcohol": 14, "alcohol_bonus_240": -20}, 0)

    add("apply_row.fresh_row1_events_and_dirty", "apply_row",
        "apply_level_row",
        {"state": {}, "row": _vrow(0, 0, 15, 0, 2, 0, 3, 7)},
        {"base_alcohol": 15, "cached_alcohol_max": 15, "dirty": 1,
         "events": [["+0xb0", 1], ["+0xa0", 0, 15]],
         "hand_limit": 2, "lp": 0, "max_lp": 0,
         "soul_capacity": 3, "soul_variety": 7, "trick_count": 0})
    add("apply_row.base_change_dirty_already_one", "apply_row",
        "apply_level_row",
        {"state": {"dirty": 1, "base_alcohol": 15,
                   "cached_alcohol_max": 15},
         "row": _vrow(30, 33, 16, 0, 3, 0, 3, 7)},
        {"base_alcohol": 16, "cached_alcohol_max": 16, "dirty": 1,
         "events": [["+0xa0", 15, 16]],
         "hand_limit": 3, "lp": 0, "max_lp": 0,
         "soul_capacity": 3, "soul_variety": 7, "trick_count": 0})
    add("apply_row.suppressed_alcohol_event_keeps_cache", "apply_row",
        "apply_level_row",
        {"state": {"dirty": 1, "base_alcohol": 14,
                   "cached_alcohol_max": 15,
                   "suppress_alcohol_event": 1},
         "row": _vrow(0, 0, 15, 0, 2, 0, 3, 7)},
        {"base_alcohol": 15, "cached_alcohol_max": 15, "dirty": 1,
         "events": [], "hand_limit": 2, "lp": 0, "max_lp": 0,
         "soul_capacity": 3, "soul_variety": 7, "trick_count": 0})
    add("apply_row.base_clamped_to_rule_max_alcohol", "apply_row",
        "apply_level_row",
        {"state": {"dirty": 1, "base_alcohol": 99,
                   "cached_alcohol_max": 99,
                   "suppress_alcohol_event": 1},
         "row": _vrow(0, 0, 150, 2, 3, 5, 4, 8)},
        {"base_alcohol": 99, "cached_alcohol_max": 99, "dirty": 1,
         "events": [], "hand_limit": 3, "lp": 5, "max_lp": 5,
         "soul_capacity": 4, "soul_variety": 8, "trick_count": 2})
    add("apply_row.negative_row_alcohol_clamped_zero", "apply_row",
        "apply_level_row",
        {"state": {"dirty": 1, "base_alcohol": 5,
                   "cached_alcohol_max": 0,
                   "suppress_alcohol_event": 1},
         "row": _vrow(0, 0, -3, 1, 1, 1, 1, 1)},
        {"base_alcohol": 0, "cached_alcohol_max": 0, "dirty": 1,
         "events": [], "hand_limit": 1, "lp": 1, "max_lp": 1,
         "soul_capacity": 1, "soul_variety": 1, "trick_count": 1})
    add("apply_row.lp_and_trick_dirty_trigger_when_base_same", "apply_row",
        "apply_level_row",
        {"state": {"dirty": 0, "base_alcohol": 15,
                   "cached_alcohol_max": 15,
                   "suppress_alcohol_event": 1},
         "row": _vrow(0, 0, 15, 0, 2, 0, 3, 7)},
        {"base_alcohol": 15, "cached_alcohol_max": 15, "dirty": 1,
         "events": [["+0xb0", 1]], "hand_limit": 2, "lp": 0,
         "max_lp": 0, "soul_capacity": 3, "soul_variety": 7,
         "trick_count": 0},
        "Second dirty test runs after +0x248/+0x244/+0x278 writes.")
    add("apply_row.trick_hand_clamps_and_lp_overwrite", "apply_row",
        "apply_level_row",
        {"state": {"dirty": 1, "base_alcohol": 15,
                   "cached_alcohol_max": 15,
                   "suppress_alcohol_event": 1,
                   "lp": 7, "max_lp": 10, "hand_limit": 9,
                   "trick_count": 4},
         "row": _vrow(0, 0, 15, 9, -4, 3, 2, 5)},
        {"base_alcohol": 15, "cached_alcohol_max": 15, "dirty": 1,
         "events": [], "hand_limit": 0, "lp": 3, "max_lp": 3,
         "soul_capacity": 2, "soul_variety": 5, "trick_count": 5})
    add("apply_row.rule_absent_no_alcohol_cap", "apply_row",
        "apply_level_row",
        {"state": {"dirty": 1, "base_alcohol": 99,
                   "cached_alcohol_max": 99,
                   "suppress_alcohol_event": 1,
                   "rule_present": 0},
         "row": _vrow(0, 0, 2000000000, -3, 0, 2, 0, 0)},
        {"base_alcohol": 2000000000, "cached_alcohol_max": 99,
         "dirty": 1, "events": [], "hand_limit": 0, "lp": 2,
         "max_lp": 2, "soul_capacity": 0, "soul_variety": 0,
         "trick_count": 0})

    add("run_alcohol.delta_zero_noop", "run_alcohol",
        "add_run_alcohol_consumed",
        {"run_alcohol_consumed": 0, "delta": 0, "dirty": 0},
        {"changed": False, "dirty": 0, "events": [],
         "run_alcohol_consumed": 0})
    add("run_alcohol.negative_delta_noop", "run_alcohol",
        "add_run_alcohol_consumed",
        {"run_alcohol_consumed": 5, "delta": -3, "dirty": 0},
        {"changed": False, "dirty": 0, "events": [],
         "run_alcohol_consumed": 5})
    add("run_alcohol.positive_delta_emits_dirty", "run_alcohol",
        "add_run_alcohol_consumed",
        {"run_alcohol_consumed": 5, "delta": 7, "dirty": 0},
        {"changed": True, "dirty": 1, "events": [["+0xb0", 1]],
         "run_alcohol_consumed": 12})
    add("run_alcohol.positive_delta_dirty_already_one", "run_alcohol",
        "add_run_alcohol_consumed",
        {"run_alcohol_consumed": 5, "delta": 7, "dirty": 1},
        {"changed": True, "dirty": 1, "events": [],
         "run_alcohol_consumed": 12})
    add("run_alcohol.saturates_intmax", "run_alcohol",
        "add_run_alcohol_consumed",
        {"run_alcohol_consumed": 2147483645, "delta": 5, "dirty": 0},
        {"changed": True, "dirty": 1, "events": [["+0xb0", 1]],
         "run_alcohol_consumed": 2147483647})
    add("run_alcohol.saturated_equal_noop", "run_alcohol",
        "add_run_alcohol_consumed",
        {"run_alcohol_consumed": 2147483647, "delta": 7, "dirty": 0},
        {"changed": False, "dirty": 0, "events": [],
         "run_alcohol_consumed": 2147483647})
    add("run_alcohol.signed_negative_old", "run_alcohol",
        "add_run_alcohol_consumed",
        {"run_alcohol_consumed": -10, "delta": 5, "dirty": 0},
        {"changed": True, "dirty": 1, "events": [["+0xb0", 1]],
         "run_alcohol_consumed": -5})
    add("run_alcohol.intmin_delta_noop", "run_alcohol",
        "add_run_alcohol_consumed",
        {"run_alcohol_consumed": 0, "delta": -2147483648, "dirty": 0},
        {"changed": False, "dirty": 0, "events": [],
         "run_alcohol_consumed": 0})

    def _fresh_state(**over):
        d = {
            "base_alcohol": 15,
            "cached_alcohol_max": 15,
            "dirty": 0,
            "lp": 0,
            "max_lp": 0,
            "player_level": 1,
            "raw_xp": 0,
            "run_alcohol_consumed": 0,
            "hand_limit": 2,
            "soul_capacity": 3,
            "soul_variety": 7,
            "trick_count": 0,
            "difficulty_byte": 0,
            "current_game_level": 1,
        }
        d.update(over)
        return d

    add("battle_xp.early_zero_delta_clears_run_emits_dirty", "battle_xp",
        "add_battle_xp",
        {"state": _fresh_state(player_level=2, raw_xp=50,
                               run_alcohol_consumed=7, lp=4, max_lp=10,
                               base_alcohol=16, cached_alcohol_max=16,
                               hand_limit=3, trick_count=1),
         "delta": 0, "rows": "shipped_20"},
        _battle_expected(base_alcohol=16, cached_alcohol_max=16,
                         diff_call_made=False, dirty=1, effective_xp=None,
                         events=[["+0xb0", 1]], hand_limit=3,
                         level_up=False, lp=4, max_lp=10,
                         out_tarray="empty", player_level=2, raw_xp=50,
                         run_alcohol_consumed=0, soul_capacity=3,
                         soul_variety=7, trick_count=1))
    add("battle_xp.negative_delta_clears_run_no_dirty_event", "battle_xp",
        "add_battle_xp",
        {"state": _fresh_state(player_level=2, raw_xp=50,
                               run_alcohol_consumed=7, lp=4, max_lp=10,
                               base_alcohol=16, cached_alcohol_max=16,
                               hand_limit=3, trick_count=1, dirty=1),
         "delta": -5, "rows": "shipped_20"},
        _battle_expected(base_alcohol=16, cached_alcohol_max=16,
                         diff_call_made=False, dirty=1, effective_xp=None,
                         events=[], hand_limit=3, level_up=False, lp=4,
                         max_lp=10, out_tarray="empty", player_level=2,
                         raw_xp=50, run_alcohol_consumed=0,
                         soul_capacity=3, soul_variety=7,
                         trick_count=1))
    add("battle_xp.table_absent_old_run_emits_dirty", "battle_xp",
        "add_battle_xp",
        {"state": _fresh_state(player_level=2, raw_xp=50,
                               run_alcohol_consumed=4, lp=4, max_lp=10,
                               base_alcohol=16, cached_alcohol_max=16,
                               hand_limit=3, trick_count=1),
         "delta": 10, "rows": "shipped_20", "table_present": False},
        _battle_expected(base_alcohol=16, cached_alcohol_max=16,
                         diff_call_made=False, dirty=1, effective_xp=None,
                         events=[["+0xb0", 1]], hand_limit=3,
                         level_up=False, lp=4, max_lp=10,
                         out_tarray="empty", player_level=2, raw_xp=50,
                         run_alcohol_consumed=0, soul_capacity=3,
                         soul_variety=7, trick_count=1))
    add("battle_xp.table_absent_old_run_zero_no_dirty", "battle_xp",
        "add_battle_xp",
        {"state": _fresh_state(player_level=2, raw_xp=50,
                               run_alcohol_consumed=0, dirty=0),
         "delta": 10, "rows": "shipped_20", "table_present": False},
        _battle_expected(base_alcohol=15, cached_alcohol_max=15,
                         diff_call_made=False, dirty=0, effective_xp=None,
                         events=[], hand_limit=2, level_up=False, lp=0,
                         max_lp=0, out_tarray="empty", player_level=2,
                         raw_xp=50, run_alcohol_consumed=0,
                         soul_capacity=3, soul_variety=7,
                         trick_count=0))
    add("battle_xp.levelup_1_to_2_fresh", "battle_xp",
        "add_battle_xp",
        {"state": _fresh_state(), "delta": 30, "rows": "shipped_20"},
        _battle_expected(base_alcohol=16, cached_alcohol_max=16,
                         diff_call_made=True, dirty=1, effective_xp=30,
                         events=[["+0x158", 30], ["+0xb0", 1],
                                 ["+0xa0", 15, 16], ["+0x148", 1, 2]],
                         hand_limit=3, level_up=True, lp=0, max_lp=0,
                         out_tarray="opaque_0x144e03bf0_result",
                         player_level=2, raw_xp=30,
                         run_alcohol_consumed=0, soul_capacity=3,
                         soul_variety=7, trick_count=0))
    add("battle_xp.no_levelup_dirty0_emits_b0", "battle_xp",
        "add_battle_xp",
        {"state": _fresh_state(run_alcohol_consumed=5), "delta": 1,
         "rows": "shipped_20"},
        _battle_expected(base_alcohol=15, cached_alcohol_max=15,
                         diff_call_made=False, dirty=1, effective_xp=1,
                         events=[["+0x158", 1], ["+0xb0", 1]],
                         hand_limit=2, level_up=False, lp=0, max_lp=0,
                         out_tarray="empty", player_level=1, raw_xp=1,
                         run_alcohol_consumed=0, soul_capacity=3,
                         soul_variety=7, trick_count=0))
    add("battle_xp.no_levelup_dirty1_no_b0", "battle_xp",
        "add_battle_xp",
        {"state": _fresh_state(dirty=1), "delta": 1,
         "rows": "shipped_20"},
        _battle_expected(base_alcohol=15, cached_alcohol_max=15,
                         diff_call_made=False, dirty=1, effective_xp=1,
                         events=[["+0x158", 1]], hand_limit=2,
                         level_up=False, lp=0, max_lp=0,
                         out_tarray="empty", player_level=1, raw_xp=1,
                         run_alcohol_consumed=0, soul_capacity=3,
                         soul_variety=7, trick_count=0))
    add("battle_xp.negative_raw_xp_effective_zero", "battle_xp",
        "add_battle_xp",
        {"state": _fresh_state(raw_xp=-10, dirty=1), "delta": 5,
         "rows": "shipped_20"},
        _battle_expected(base_alcohol=15, cached_alcohol_max=15,
                         diff_call_made=False, dirty=1, effective_xp=0,
                         events=[["+0x158", 0]], hand_limit=2,
                         level_up=False, lp=0, max_lp=0,
                         out_tarray="empty", player_level=1, raw_xp=-5,
                         run_alcohol_consumed=0, soul_capacity=3,
                         soul_variety=7, trick_count=0))
    add("battle_xp.raw_xp_saturates_intmax", "battle_xp",
        "add_battle_xp",
        {"state": _fresh_state(raw_xp=2147483600, player_level=20),
         "delta": 1000, "rows": "shipped_20"},
        _battle_expected(base_alcohol=15, cached_alcohol_max=15,
                         diff_call_made=False, dirty=1,
                         effective_xp=2147483647,
                         events=[["+0x158", 2147483647], ["+0xb0", 1]],
                         hand_limit=2, level_up=False, lp=0, max_lp=0,
                         out_tarray="empty", player_level=20,
                         raw_xp=2147483647, run_alcohol_consumed=0,
                         soul_capacity=3, soul_variety=7,
                         trick_count=0))
    add("battle_xp.multi_level_jump_1_to_6_lp_gain", "battle_xp",
        "add_battle_xp",
        {"state": _fresh_state(), "delta": 186,
         "rows": "shipped_20"},
        _battle_expected(base_alcohol=20, cached_alcohol_max=20,
                         diff_call_made=True, dirty=1, effective_xp=186,
                         events=[["+0x158", 186], ["+0xb0", 1],
                                 ["+0xa0", 15, 20], ["+0xc0", 0, 2],
                                 ["+0x148", 1, 6]],
                         hand_limit=4, level_up=True, lp=2, max_lp=2,
                         out_tarray="opaque_0x144e03bf0_result",
                         player_level=6, raw_xp=186,
                         run_alcohol_consumed=0, soul_capacity=4,
                         soul_variety=7, trick_count=1))
    add("battle_xp.levelup_6_to_10_preserves_lp_plus_delta", "battle_xp",
        "add_battle_xp",
        {"state": _fresh_state(player_level=6, raw_xp=186, lp=1,
                               max_lp=2, trick_count=1, hand_limit=4,
                               soul_capacity=4, base_alcohol=20,
                               cached_alcohol_max=20, dirty=0),
         "delta": 227, "rows": "shipped_20"},
        _battle_expected(base_alcohol=24, cached_alcohol_max=24,
                         diff_call_made=True, dirty=1, effective_xp=413,
                         events=[["+0x158", 413], ["+0xb0", 1],
                                 ["+0xa0", 20, 24], ["+0xc0", 1, 2],
                                 ["+0x148", 6, 10]],
                         hand_limit=4, level_up=True, lp=2, max_lp=3,
                         out_tarray="opaque_0x144e03bf0_result",
                         player_level=10, raw_xp=413,
                         run_alcohol_consumed=0, soul_capacity=5,
                         soul_variety=10, trick_count=1))
    add("battle_xp.lp_clamped_to_new_max", "battle_xp", "add_battle_xp",
        {"state": _fresh_state(lp=5, max_lp=5, dirty=0), "delta": 30,
         "rows": {"1": _vrow(0, 0, 15, 0, 2, 0, 3, 7),
                  "2": _vrow(30, 33, 15, 0, 3, 2, 3, 7)}},
        _battle_expected(base_alcohol=15, cached_alcohol_max=15,
                         diff_call_made=True, dirty=1, effective_xp=30,
                         events=[["+0x158", 30], ["+0xb0", 1],
                                 ["+0xc0", 5, 2], ["+0x148", 1, 2]],
                         hand_limit=3, level_up=True, lp=2, max_lp=2,
                         out_tarray="opaque_0x144e03bf0_result",
                         player_level=2, raw_xp=30,
                         run_alcohol_consumed=0, soul_capacity=3,
                         soul_variety=7, trick_count=0),
        "ApplyLevelRow first sets maxLP=LP=2; then deltaMax=max(2-5,0)=0, min(2,5+0)=2.")
    add("battle_xp.old_row_missing_no_diff_call", "battle_xp",
        "add_battle_xp",
        {"state": _fresh_state(lp=4, max_lp=4, dirty=0), "delta": 30,
         "rows": {"1": None,
                  "2": _vrow(30, 33, 15, 0, 3, 2, 3, 7)}},
        _battle_expected(base_alcohol=15, cached_alcohol_max=15,
                         diff_call_made=False, dirty=1, effective_xp=30,
                         events=[["+0x158", 30], ["+0xb0", 1],
                                 ["+0xc0", 4, 2], ["+0x148", 1, 2]],
                         hand_limit=3, level_up=True, lp=2, max_lp=2,
                         out_tarray="empty", player_level=2, raw_xp=30,
                         run_alcohol_consumed=0, soul_capacity=3,
                         soul_variety=7, trick_count=0),
        "CalcLevelForXP returns max level 2 on null row 1; old GetLevelRow(1) null skips 0x144e03bf0, out remains empty.")
    add("battle_xp.new_row_missing_emits_148_no_diff", "battle_xp",
        "add_battle_xp",
        {"state": _fresh_state(dirty=0), "delta": 30,
         "rows": {"1": _vrow(0, 0, 15, 0, 2, 0, 3, 7),
                  "2": _vrow(30, 33, 15, 0, 3, 0, 3, 7),
                  "3": None}},
        _battle_expected(base_alcohol=15, cached_alcohol_max=15,
                         diff_call_made=False, dirty=1, effective_xp=30,
                         events=[["+0x158", 30], ["+0x148", 1, 3],
                                 ["+0xb0", 1]],
                         hand_limit=2, level_up=True, lp=0, max_lp=0,
                         out_tarray="empty", player_level=3, raw_xp=30,
                         run_alcohol_consumed=0, soul_capacity=3,
                         soul_variety=7, trick_count=0),
        "New row null: skips ApplyLevelRow/LP/diff call but still emits +0x148{old,new} before final dirty event.")
    add("battle_xp.forced_hard_last_game_level_multiplier", "battle_xp",
        "add_battle_xp",
        {"state": _fresh_state(current_game_level=5, game_level_count=5,
                               difficulty_byte=0, xp_multiplier=2.0),
         "delta": 25, "rows": "shipped_20"},
        _battle_expected(base_alcohol=16, cached_alcohol_max=16,
                         diff_call_made=True, dirty=1, effective_xp=50,
                         events=[["+0x158", 50], ["+0xb0", 1],
                                 ["+0xa0", 15, 16], ["+0x148", 1, 2]],
                         hand_limit=3, level_up=True, lp=0, max_lp=0,
                         out_tarray="opaque_0x144e03bf0_result",
                         player_level=2, raw_xp=25,
                         run_alcohol_consumed=0, soul_capacity=3,
                         soul_variety=7, trick_count=0),
        "Game level 5/5 forces difficulty 1: effective 25*2=50, hard table level 2 at >=33.")
    add("battle_xp.stub_true_forces_difficulty0", "battle_xp",
        "add_battle_xp",
        {"state": _fresh_state(current_game_level=5, game_level_count=5,
                               difficulty_byte=0, xp_multiplier=2.0),
         "delta": 100, "rows": "shipped_20", "stub": True},
        _battle_expected(base_alcohol=18, cached_alcohol_max=18,
                         diff_call_made=True, dirty=1, effective_xp=100,
                         events=[["+0x158", 100], ["+0xb0", 1],
                                 ["+0xa0", 15, 18], ["+0xc0", 0, 1],
                                 ["+0x148", 1, 4]],
                         hand_limit=3, level_up=True, lp=1, max_lp=1,
                         out_tarray="opaque_0x144e03bf0_result",
                         player_level=4, raw_xp=100,
                         run_alcohol_consumed=0, soul_capacity=3,
                         soul_variety=7, trick_count=0),
        "Hypothetical guarded branch: stub true forces difficulty 0, so normal thresholds and 1.0 multiplier apply.")
    add("battle_xp.rule_absent_byte1_hard_table_default_mult", "battle_xp",
        "add_battle_xp",
        {"state": _fresh_state(rule_present=0, difficulty_byte=1,
                               current_game_level=2),
         "delta": 33, "rows": "shipped_20"},
        _battle_expected(base_alcohol=16, cached_alcohol_max=16,
                         diff_call_made=True, dirty=1, effective_xp=33,
                         events=[["+0x158", 33], ["+0xb0", 1],
                                 ["+0xa0", 15, 16], ["+0x148", 1, 2]],
                         hand_limit=3, level_up=True, lp=0, max_lp=0,
                         out_tarray="opaque_0x144e03bf0_result",
                         player_level=2, raw_xp=33,
                         run_alcohol_consumed=0, soul_capacity=3,
                         soul_variety=7, trick_count=0),
        "No rule: difficulty byte 1 still selects hard XP table in CalcLevelForXP, but multiplier uses default block 1.0 -> effective 33.")
    add("battle_xp.levelup_dirty_already_one_suppresses_b0", "battle_xp",
        "add_battle_xp",
        {"state": _fresh_state(dirty=1), "delta": 30,
         "rows": "shipped_20"},
        _battle_expected(base_alcohol=16, cached_alcohol_max=16,
                         diff_call_made=True, dirty=1, effective_xp=30,
                         events=[["+0x158", 30], ["+0xa0", 15, 16],
                                 ["+0x148", 1, 2]],
                         hand_limit=3, level_up=True, lp=0, max_lp=0,
                         out_tarray="opaque_0x144e03bf0_result",
                         player_level=2, raw_xp=30,
                         run_alcohol_consumed=0, soul_capacity=3,
                         soul_variety=7, trick_count=0))


    add("coin.core_set_normal", "coin", "set_coin_core",
        {"coins": 100, "value": 50, "notify": False, "max_coins": 999,
         "rule_present": True, "dirty": 0,
         "message_service_available": True},
        _coin_expected(50, 1, [["+0x40", 100, 50], ["+0xb0", 1]], []))
    add("coin.core_notify_gain", "coin", "set_coin_core",
        {"coins": 100, "value": 150, "notify": True, "max_coins": 999,
         "rule_present": True, "dirty": 0,
         "message_service_available": True},
        _coin_expected(150, 1, [["+0x40", 100, 150], ["+0xb0", 1]],
                       [["gain", 50]]))
    add("coin.core_notify_broke", "coin", "set_coin_core",
        {"coins": 100, "value": 0, "notify": True, "max_coins": 999,
         "rule_present": True, "dirty": 0,
         "message_service_available": True},
        _coin_expected(0, 1, [["+0x40", 100, 0], ["+0xb0", 1]],
                       [["broke", 1]]))
    add("coin.core_capped_gain", "coin", "set_coin_core",
        {"coins": 100, "value": 2000, "notify": True, "max_coins": 999,
         "rule_present": True, "dirty": 0,
         "message_service_available": True},
        _coin_expected(999, 1, [["+0x40", 100, 999], ["+0xb0", 1]],
                       [["gain", 899]]))
    add("coin.core_negative_max_clamps_zero", "coin", "set_coin_core",
        {"coins": 10, "value": 10, "notify": False, "max_coins": -5,
         "rule_present": True, "dirty": 0,
         "message_service_available": True},
        _coin_expected(0, 1, [["+0x40", 10, 0], ["+0xb0", 1]],
                       [["broke", 1]]),
        "cap=-5 -> min(10,-5)=-5 -> max(...,0)=0; broke check old>0 && new==0 is independent of notify.")
    add("coin.core_rule_absent_ignores_max_coins", "coin",
        "set_coin_core",
        {"coins": 0, "value": 5000, "notify": False, "max_coins": 5,
         "rule_present": False, "dirty": 0,
         "message_service_available": True},
        _coin_expected(5000, 1, [["+0x40", 0, 5000], ["+0xb0", 1]], []))
    add("coin.core_equal_noop", "coin", "set_coin_core",
        {"coins": 100, "value": 100, "notify": True, "max_coins": 999,
         "rule_present": True, "dirty": 0,
         "message_service_available": True},
        _coin_expected(100, 0, [], []))
    add("coin.core_service_unavailable_no_messages", "coin",
        "set_coin_core",
        {"coins": 100, "value": 150, "notify": True, "max_coins": 999,
         "rule_present": True, "dirty": 0,
         "message_service_available": False},
        _coin_expected(150, 1, [["+0x40", 100, 150], ["+0xb0", 1]], []))
    add("coin.core_dirty_already_one", "coin", "set_coin_core",
        {"coins": 100, "value": 150, "notify": True, "max_coins": 999,
         "rule_present": True, "dirty": 1,
         "message_service_available": True},
        _coin_expected(150, 1, [["+0x40", 100, 150]], [["gain", 50]]))
    add("coin.core_negative_value_broke", "coin", "set_coin_core",
        {"coins": 50, "value": -10, "notify": True, "max_coins": 999,
         "rule_present": True, "dirty": 0,
         "message_service_available": True},
        _coin_expected(0, 1, [["+0x40", 50, 0], ["+0xb0", 1]],
                       [["broke", 1]]))
    add("coin.core_negative_value_zero_equal_noop", "coin",
        "set_coin_core",
        {"coins": 0, "value": -10, "notify": True, "max_coins": 999,
         "rule_present": True, "dirty": 0,
         "message_service_available": True},
        _coin_expected(0, 0, [], []))
    add("coin.core_negative_old_no_broke", "coin", "set_coin_core",
        {"coins": -5, "value": -3, "notify": False, "max_coins": 999,
         "rule_present": True, "dirty": 0,
         "message_service_available": True},
        _coin_expected(0, 1, [["+0x40", -5, 0], ["+0xb0", 1]], []))
    add("coin.core_rule_absent_intmax_value", "coin", "set_coin_core",
        {"coins": 0, "value": 2147483647, "notify": False,
         "max_coins": 999, "rule_present": False, "dirty": 0,
         "message_service_available": True},
        _coin_expected(2147483647, 1,
                       [["+0x40", 0, 2147483647], ["+0xb0", 1]], []))
    add("coin.core_broke_when_dirty_already_one_notify_false", "coin",
        "set_coin_core",
        {"coins": 100, "value": 0, "notify": False, "max_coins": 999,
         "rule_present": True, "dirty": 1,
         "message_service_available": True},
        _coin_expected(0, 1, [["+0x40", 100, 0]], [["broke", 1]]))

    add("coin.wrapper_notify_true", "coin", "set_coin_wrapper",
        {"coins": 100, "value": 120, "max_coins": 999,
         "rule_present": True, "dirty": 0,
         "message_service_available": True},
        _coin_expected(120, 1, [["+0x40", 100, 120], ["+0xb0", 1]],
                       [["gain", 20]]),
        "0x144e12810 sets r8b=1 then jumps to SetCoinCore.")
    add("coin.wrapper_capped", "coin", "set_coin_wrapper",
        {"coins": 100, "value": 2000, "max_coins": 999,
         "rule_present": True, "dirty": 0,
         "message_service_available": True},
        _coin_expected(999, 1, [["+0x40", 100, 999], ["+0xb0", 1]],
                       [["gain", 899]]))
    add("coin.wrapper_decrease_dirty_one", "coin", "set_coin_wrapper",
        {"coins": 200, "value": 100, "max_coins": 999,
         "rule_present": True, "dirty": 1,
         "message_service_available": True},
        _coin_expected(100, 1, [["+0x40", 200, 100]], []))
    add("coin.thunk_equal_noop", "coin", "set_coin_thunk",
        {"coins": 50, "value": 50, "max_coins": 999,
         "rule_present": True, "dirty": 0,
         "message_service_available": True},
        _coin_expected(50, 0, [], []))
    add("coin.thunk_to_zero_broke", "coin", "set_coin_thunk",
        {"coins": 10, "value": 0, "max_coins": 999,
         "rule_present": True, "dirty": 0,
         "message_service_available": True},
        _coin_expected(0, 1, [["+0x40", 10, 0], ["+0xb0", 1]],
                       [["broke", 1]]))
    add("coin.thunk_service_unavailable", "coin", "set_coin_thunk",
        {"coins": 0, "value": 30, "max_coins": 999,
         "rule_present": True, "dirty": 0,
         "message_service_available": False},
        _coin_expected(30, 1, [["+0x40", 0, 30], ["+0xb0", 1]], []))

    add("coin.add_wrapper_gain", "coin", "add_coin_wrapper",
        {"coins": 100, "delta": 25, "max_coins": 999,
         "rule_present": True, "dirty": 0,
         "message_service_available": True},
        _addcoin_expected(125, 125, 1,
                          [["+0x40", 100, 125], ["+0xb0", 1]],
                          [["gain", 25]]))
    add("coin.add_wrapper_core_cap", "coin", "add_coin_wrapper",
        {"coins": 100, "delta": 900, "max_coins": 999,
         "rule_present": True, "dirty": 0,
         "message_service_available": True},
        _addcoin_expected(1000, 999, 1,
                          [["+0x40", 100, 999], ["+0xb0", 1]],
                          [["gain", 899]]),
        "Wrapper computes old+delta=1000 before core clamps to rule.MaxCoins=999; gain notification is 999-100=899.")
    add("coin.add_wrapper_negative_delta_to_zero", "coin",
        "add_coin_wrapper",
        {"coins": 100, "delta": -250, "max_coins": 999,
         "rule_present": True, "dirty": 0,
         "message_service_available": True},
        _addcoin_expected(-150, 0, 1,
                          [["+0x40", 100, 0], ["+0xb0", 1]],
                          [["broke", 1]]))
    add("coin.add_wrapper_intmax_saturation_capped_by_core", "coin",
        "add_coin_wrapper",
        {"coins": 2147483642, "delta": 100, "max_coins": 999,
         "rule_present": True, "dirty": 0,
         "message_service_available": True},
        _addcoin_expected(2147483647, 999, 1,
                          [["+0x40", 2147483642, 999],
                           ["+0xb0", 1]],
                          []),
        "Wrapper clamps sum to 0x7fffffff, but core then clamps min(value,MaxCoins=999) to 999; new 999 is not > old 2147483642 so no gain message.")
    add("coin.add_wrapper_intmin_saturation_gain_from_negative_old", "coin",
        "add_coin_wrapper",
        {"coins": -2147483643, "delta": -100, "max_coins": 999,
         "rule_present": True, "dirty": 0,
         "message_service_available": True},
        _addcoin_expected(-2147483648, 0, 1,
                          [["+0x40", -2147483643, 0], ["+0xb0", 1]],
                          [["gain", 2147483643]]),
        "Core gain test is new>old (0>-2147483643), so negative old still sends gain message with wrapped difference? new-old=2147483643.")
    add("coin.add_wrapper_delta_zero_noop", "coin", "add_coin_wrapper",
        {"coins": 100, "delta": 0, "max_coins": 999,
         "rule_present": True, "dirty": 0,
         "message_service_available": True},
        _addcoin_expected(100, 100, 0, [], []))
    add("coin.add_wrapper_to_zero_dirty_one_broke", "coin",
        "add_coin_wrapper",
        {"coins": 100, "delta": -100, "max_coins": 999,
         "rule_present": True, "dirty": 1,
         "message_service_available": True},
        _addcoin_expected(0, 0, 1, [["+0x40", 100, 0]],
                          [["broke", 1]]))
    add("coin.add_wrapper_rule_absent", "coin", "add_coin_wrapper",
        {"coins": 990, "delta": 20, "max_coins": 5,
         "rule_present": False, "dirty": 0,
         "message_service_available": True},
        _addcoin_expected(1010, 1010, 1,
                          [["+0x40", 990, 1010], ["+0xb0", 1]],
                          [["gain", 20]]))
    add("coin.add_wrapper_service_unavailable", "coin",
        "add_coin_wrapper",
        {"coins": 100, "delta": 25, "max_coins": 999,
         "rule_present": True, "dirty": 0,
         "message_service_available": False},
        _addcoin_expected(125, 125, 1,
                          [["+0x40", 100, 125], ["+0xb0", 1]], []))

    add("lp.set_normal", "lp", "set_lp",
        {"lp": 3, "max_lp": 10, "value": 5, "dirty": 0},
        _lp_expected(5, 1, [["+0xc0", 3, 5], ["+0xb0", 1]]))
    add("lp.set_capped_to_max", "lp", "set_lp",
        {"lp": 3, "max_lp": 10, "value": 15, "dirty": 0},
        _lp_expected(10, 1, [["+0xc0", 3, 10], ["+0xb0", 1]]))
    add("lp.set_negative_clamped_zero", "lp", "set_lp",
        {"lp": 3, "max_lp": 10, "value": -5, "dirty": 0},
        _lp_expected(0, 1, [["+0xc0", 3, 0], ["+0xb0", 1]]))
    add("lp.set_equal_noop", "lp", "set_lp",
        {"lp": 5, "max_lp": 10, "value": 5, "dirty": 0},
        _lp_expected(5, 0, []))
    add("lp.set_negative_max_clamps_zero", "lp", "set_lp",
        {"lp": 2, "max_lp": -2, "value": 5, "dirty": 0},
        _lp_expected(0, 1, [["+0xc0", 2, 0], ["+0xb0", 1]]))
    add("lp.set_zero_max_zero_noop", "lp", "set_lp",
        {"lp": 0, "max_lp": 0, "value": 5, "dirty": 0},
        _lp_expected(0, 0, []))
    add("lp.set_dirty_already_one", "lp", "set_lp",
        {"lp": 3, "max_lp": 10, "value": 5, "dirty": 1},
        _lp_expected(5, 1, [["+0xc0", 3, 5]]))
    add("lp.set_to_zero", "lp", "set_lp",
        {"lp": 7, "max_lp": 10, "value": 0, "dirty": 0},
        _lp_expected(0, 1, [["+0xc0", 7, 0], ["+0xb0", 1]]))
    add("lp.add_positive", "lp", "add_lp_thunk",
        {"lp": 5, "max_lp": 10, "delta": 2, "dirty": 0},
        _lp_expected(7, 1, [["+0xc0", 5, 7], ["+0xb0", 1]]))
    add("lp.add_negative", "lp", "add_lp_thunk",
        {"lp": 5, "max_lp": 10, "delta": -10, "dirty": 0},
        _lp_expected(0, 1, [["+0xc0", 5, 0], ["+0xb0", 1]]))
    add("lp.add_int32_wrap", "lp", "add_lp_thunk",
        {"lp": 2147483640, "max_lp": 2147483647, "delta": 100,
         "dirty": 0},
        _lp_expected(0, 1, [["+0xc0", 2147483640, 0], ["+0xb0", 1]]),
        "add edx,[+0x244] wraps 2147483740 to -2147483556; SetLP clamps negative to 0.")
    add("lp.add_zero_noop", "lp", "add_lp_thunk",
        {"lp": 5, "max_lp": 10, "delta": 0, "dirty": 0},
        _lp_expected(5, 0, []))
    add("lp.reset_to_max", "lp", "reset_lp_thunk",
        {"lp": 3, "max_lp": 10, "dirty": 0},
        _lp_expected(10, 1, [["+0xc0", 3, 10], ["+0xb0", 1]]))
    add("lp.reset_already_full_noop", "lp", "reset_lp_thunk",
        {"lp": 10, "max_lp": 10, "dirty": 0},
        _lp_expected(10, 0, []))
    add("lp.reset_dirty_one", "lp", "reset_lp_thunk",
        {"lp": 3, "max_lp": 10, "dirty": 1},
        _lp_expected(10, 1, [["+0xc0", 3, 10]]))
    add("lp.decrease_normal", "lp", "decrease_lp_thunk",
        {"lp": 5, "max_lp": 10, "dirty": 0},
        _lp_expected(4, 1, [["+0xc0", 5, 4], ["+0xb0", 1]], 0))
    add("lp.decrease_to_zero", "lp", "decrease_lp_thunk",
        {"lp": 1, "max_lp": 10, "dirty": 0},
        _lp_expected(0, 1, [["+0xc0", 1, 0], ["+0xb0", 1]], 0))
    add("lp.decrease_at_zero_noop_still_clears_flag", "lp",
        "decrease_lp_thunk",
        {"lp": 0, "max_lp": 10, "dirty": 0},
        _lp_expected(0, 0, [], 0))
    add("lp.decrease_int32_wrap", "lp", "decrease_lp_thunk",
        {"lp": -2147483648, "max_lp": 2147483647, "dirty": 0},
        _lp_expected(2147483647, 1,
                     [["+0xc0", -2147483648, 2147483647], ["+0xb0", 1]],
                     0))
    add("lp.decrease_dirty_one", "lp", "decrease_lp_thunk",
        {"lp": 5, "max_lp": 10, "dirty": 1},
        _lp_expected(4, 1, [["+0xc0", 5, 4]], 0))


    add("clear_run.default_fresh", "clear_run", "clear_run_init",
        {"state": {}, "rows": "shipped_20", "table_present": True},
        _clear_expected(),
        "Default state dirty=0 cached=0: head sets InitialAlcoholMax=14, ApplyLevelRow row1 overwrites base to 15 and emits +0xb0{1}; tail emits +0x178,+0xb0{0},+0xa0{0,15}.")
    add("clear_run.dirty_one_and_soul_cleanup_invoked", "clear_run",
        "clear_run_init",
        {"state": {"dirty": 1, "cached_alcohol_max": 15,
                   "base_alcohol": 15, "coins": 777, "player_level": 9,
                   "raw_xp": 500, "difficulty_byte": 1,
                   "run_alcohol_consumed": 12, "active_run": 1,
                   "flag_1d4": 1, "lp": 7, "max_lp": 10,
                   "trick_count": 4, "hand_limit": 9,
                   "soul_capacity": 1, "soul_variety": 2,
                   "soul_present": 1, "suppress_alcohol_event": 0,
                   "current_game_level": 3, "word_25c": 5,
                   "dword_260": 9, "flag_1ec": 0, "byte_1b8": 1,
                   "word_1b6": 2, "qword_1c0": 99, "qword_1c8": 88,
                   "soul_2b0": 0, "soul_248": 0},
         "rows": "shipped_20", "table_present": True},
        _clear_expected(events=[["+0x178"], ["+0xb0", 0]],
                        soul_cleanup_invoked=True),
        "Soul bonuses zeroed in input because 0x144e344b0 cleanup side effects are not modeled; only invocation is recorded.")
    add("clear_run.rule_absent_keeps_coins", "clear_run", "clear_run_init",
        {"state": {"rule_present": 0, "dirty": 1,
                   "cached_alcohol_max": 7, "base_alcohol": 4,
                   "coins": 55, "hand_limit": 9, "lp": 7, "max_lp": 10,
                   "trick_count": 4},
         "rows": "shipped_20", "table_present": True},
        _clear_expected(coins=55,
                        events=[["+0x178"], ["+0xb0", 0],
                                ["+0xa0", 7, 15]]))
    add("clear_run.table_absent_row_skipped", "clear_run",
        "clear_run_init",
        {"state": {"dirty": 0, "cached_alcohol_max": 0,
                   "base_alcohol": 0, "coins": 50, "hand_limit": 9,
                   "lp": 7, "max_lp": 10, "trick_count": 4,
                   "soul_capacity": 1, "soul_variety": 2},
         "rows": "shipped_20", "table_present": False},
        _clear_expected(base_alcohol=14, cached_alcohol_max=14,
                        hand_limit=5, lp=7, max_lp=10,
                        soul_capacity=1, soul_variety=2,
                        events=[["+0xb0", 1], ["+0x178"],
                                ["+0xb0", 0], ["+0xa0", 0, 14]]),
        "No row1: InitialAlcoholMax=14 remains base; tail dirty test emits +0xb0{1} itself; trick_count still zeroed at +0x278.")
    add("clear_run.base_reinitialized_14_then_row15", "clear_run",
        "clear_run_init",
        {"state": {"dirty": 0, "base_alcohol": 15,
                   "cached_alcohol_max": 15},
         "rows": "shipped_20", "table_present": True},
        _clear_expected(events=[["+0xb0", 1], ["+0x178"],
                                ["+0xb0", 0]]),
        "Even if base was 15, ClearRunInit writes rule.InitialAlcoholMax=14 before row1, so ApplyLevelRow changes 14->15 and emits +0xb0{1}; cache already 15 suppresses final +0xa0.")
    add("clear_run.no_rule_no_table_keeps_ruleless_state", "clear_run",
        "clear_run_init",
        {"state": {"rule_present": 0, "dirty": 0,
                   "cached_alcohol_max": 0, "base_alcohol": 4,
                   "coins": 55, "hand_limit": 9, "lp": 7, "max_lp": 10,
                   "trick_count": 4},
         "rows": "shipped_20", "table_present": False},
        _clear_expected(base_alcohol=4, cached_alcohol_max=4, coins=55,
                        hand_limit=5, lp=7, max_lp=10,
                        soul_capacity=0, soul_variety=0,
                        events=[["+0xb0", 1], ["+0x178"],
                                ["+0xb0", 0], ["+0xa0", 0, 4]]))
    add("clear_run.initial_alcohol_10_table_absent", "clear_run",
        "clear_run_init",
        {"state": {"dirty": 1, "cached_alcohol_max": 10,
                   "initial_alcohol_max": 10},
         "rows": "shipped_20", "table_present": False},
        _clear_expected(base_alcohol=10, cached_alcohol_max=10,
                        hand_limit=5, soul_capacity=0, soul_variety=0,
                        events=[["+0x178"], ["+0xb0", 0]]))

    add("setup_challenge.stub_true_guard", "setup_challenge",
        "setup_challenge",
        {"state": {}, "rows": "shipped_20", "stub": True,
         "mode_byte": 1, "flag_419": 0, "save_found": True,
         "challenge_save_present": True, "challenge_save_1b4": 77},
        {"ret": 0, "clear_run_called": False},
        "Hypothetical guarded branch; shipping stub is always false.")
    add("setup_challenge.mode_not_1_guard", "setup_challenge",
        "setup_challenge",
        {"state": {}, "rows": "shipped_20", "stub": False,
         "mode_byte": 0, "flag_419": 0, "save_found": True},
        {"ret": 0, "clear_run_called": False})
    add("setup_challenge.flag_419_guard", "setup_challenge",
        "setup_challenge",
        {"state": {}, "rows": "shipped_20", "stub": False,
         "mode_byte": 1, "flag_419": 1, "save_found": True},
        {"ret": 0, "clear_run_called": False})
    add("setup_challenge.save_lookup_null_guard", "setup_challenge",
        "setup_challenge",
        {"state": {}, "rows": "shipped_20", "stub": False,
         "mode_byte": 1, "flag_419": 0, "save_found": False},
        {"ret": 0, "clear_run_called": False})
    add("setup_challenge.success_prefers_challenge_save", "setup_challenge",
        "setup_challenge",
        {"state": {"dirty": 1, "cached_alcohol_max": 15},
         "rows": "shipped_20", "stub": False, "mode_byte": 1,
         "flag_419": 0, "save_found": True,
         "challenge_save_present": True, "challenge_save_1b4": 77,
         "normal_save_present": True, "normal_save_1b4": 11},
        {"ret": 1, "clear_run_called": True,
         "clear_run_events": [["+0x178"], ["+0xb0", 0]],
         "events": [["+0x178"], ["+0xb0", 0], ["+0xb0", 1]],
         "dirty": 1, "coins": 300, "current_game_level": 5,
         "difficulty_byte": 1, "dword_260": 77, "flag_1d4": 1,
         "byte_232": 0, "save_flag_1b8": 1,
         "helper_calls": ["0x144e04bc0", "0x144e09d30"],
         "helper_0x144e09d30_dirty_modeled": False},
        "Final +0xb0{1} is emitted from ClearRunInit's dirty=0 state assuming opaque 0x144e09d30 does not set dirty.")
    add("setup_challenge.success_helper_sets_dirty_hypothetical",
        "setup_challenge", "setup_challenge",
        {"state": {"dirty": 1, "cached_alcohol_max": 15},
         "rows": "shipped_20", "stub": False, "mode_byte": 1,
         "flag_419": 0, "save_found": True,
         "challenge_save_present": True, "challenge_save_1b4": 77,
         "helper_0x144e09d30_sets_dirty": True},
        {"ret": 1, "clear_run_called": True,
         "clear_run_events": [["+0x178"], ["+0xb0", 0]],
         "events": [["+0x178"], ["+0xb0", 0]],
         "dirty": 1, "coins": 300, "current_game_level": 5,
         "difficulty_byte": 1, "dword_260": 77, "flag_1d4": 1,
         "byte_232": 0, "save_flag_1b8": 1,
         "helper_calls": ["0x144e04bc0", "0x144e09d30"],
         "helper_0x144e09d30_dirty_modeled": True},
        "Sensitivity vector for unresolved helper 0x144e09d30: if it sets dirty, the trailing +0xb0{1} at 0x144e0eb1b is skipped.")
    add("setup_challenge.rule_absent_fallback_300_level1", "setup_challenge",
        "setup_challenge",
        {"state": {"rule_present": 0, "dirty": 1,
                   "cached_alcohol_max": 15, "dword_260": 9,
                   "coins": 77},
         "rows": "shipped_20", "stub": False, "mode_byte": 1,
         "flag_419": 0, "save_found": True,
         "challenge_save_present": False,
         "normal_save_present": True, "normal_save_1b4": 11},
        {"ret": 1, "clear_run_called": True,
         "clear_run_events": [["+0x178"], ["+0xb0", 0]],
         "events": [["+0x178"], ["+0xb0", 0], ["+0xb0", 1]],
         "dirty": 1, "coins": 300, "current_game_level": 1,
         "difficulty_byte": 1, "dword_260": 0, "flag_1d4": 1,
         "byte_232": 0, "save_flag_1b8": 1,
         "helper_calls": ["0x144e04bc0", "0x144e09d30"],
         "helper_0x144e09d30_dirty_modeled": False},
        "No rule: coins=300, count=0 -> currentGameLevel=max(0,1)=1. Mode is 1 so +0x3d8 normal-save fallback is not taken; +0x260 is 0.")
    add("setup_challenge.rule_count_zero_and_signed_save_1b4",
        "setup_challenge", "setup_challenge",
        {"state": {"dirty": 1, "cached_alcohol_max": 15,
                   "challenge_initial_coins": 123,
                   "game_level_count": 0},
         "rows": "shipped_20", "stub": False, "mode_byte": 1,
         "flag_419": 0, "save_found": True,
         "challenge_save_present": True, "challenge_save_1b4": -5},
        {"ret": 1, "clear_run_called": True,
         "clear_run_events": [["+0x178"], ["+0xb0", 0]],
         "events": [["+0x178"], ["+0xb0", 0], ["+0xb0", 1]],
         "dirty": 1, "coins": 123, "current_game_level": 1,
         "difficulty_byte": 1, "dword_260": -5, "flag_1d4": 1,
         "byte_232": 0, "save_flag_1b8": 1,
         "helper_calls": ["0x144e04bc0", "0x144e09d30"],
         "helper_0x144e09d30_dirty_modeled": False})

    add("challenge.unlock_stub_true_false", "challenge_unlock",
        "is_challenge_unlocked",
        {"stub": True, "unlock_id": 10, "mode_byte": 0,
         "save_3e0_ids": [10]},
        False,
        "Hypothetical guarded branch; stub always false in shipping exe.")
    add("challenge.unlock_rule_absent_false", "challenge_unlock",
        "is_challenge_unlocked",
        {"rule_present": False, "unlock_id": 10, "mode_byte": 0,
         "save_3e0_ids": [10]},
        False)
    add("challenge.unlock_id_zero_false", "challenge_unlock",
        "is_challenge_unlocked",
        {"unlock_id": 0, "mode_byte": 0, "save_3e0_ids": [0]},
        False,
        "Explicit test edx,edx; je before scanning save array +0x158.")
    add("challenge.unlock_mode1_ignores_3d8", "challenge_unlock",
        "is_challenge_unlocked",
        {"unlock_id": 10, "mode_byte": 1, "save_3e0_ids": None,
         "save_3d8_ids": [10]},
        False)
    add("challenge.unlock_mode0_uses_3d8_fallback", "challenge_unlock",
        "is_challenge_unlocked",
        {"unlock_id": 10, "mode_byte": 0, "save_3e0_ids": None,
         "save_3d8_ids": [10]},
        True)
    add("challenge.unlock_prefers_3e0_when_present", "challenge_unlock",
        "is_challenge_unlocked",
        {"unlock_id": 10, "mode_byte": 0, "save_3e0_ids": [20, 10],
         "save_3d8_ids": [1]},
        True)
    add("challenge.unlock_3e0_empty_blocks_3d8_fallback",
        "challenge_unlock", "is_challenge_unlocked",
        {"unlock_id": 10, "mode_byte": 0, "save_3e0_ids": [],
         "save_3d8_ids": [10]},
        False,
        "Non-null +0x3e0 selects that save even when its unlock list does not contain id.")
    add("challenge.unlock_id_absent_false", "challenge_unlock",
        "is_challenge_unlocked",
        {"unlock_id": 10, "mode_byte": 0,
         "save_3e0_ids": [1, 2, 3]},
        False)
    add("challenge.unlock_mode1_uses_3e0", "challenge_unlock",
        "is_challenge_unlocked",
        {"unlock_id": 10, "mode_byte": 1, "save_3e0_ids": [10]},
        True)
    add("challenge.new_stub_true_false", "challenge_new",
        "is_challenge_new",
        {"stub": True, "unlock_id": 10, "mode_byte": 0,
         "save_3e0_ids": [10], "save_3e0_flag_1b0": 0},
        False)
    add("challenge.new_unlocked_flag0_true", "challenge_new",
        "is_challenge_new",
        {"unlock_id": 10, "mode_byte": 0, "save_3e0_ids": [10],
         "save_3e0_flag_1b0": 0},
        True)
    add("challenge.new_unlocked_flag1_false", "challenge_new",
        "is_challenge_new",
        {"unlock_id": 10, "mode_byte": 0, "save_3e0_ids": [10],
         "save_3e0_flag_1b0": 1},
        False)
    add("challenge.new_not_unlocked_false", "challenge_new",
        "is_challenge_new",
        {"unlock_id": 10, "mode_byte": 0, "save_3e0_ids": [1],
         "save_3e0_flag_1b0": 0},
        False)
    add("challenge.new_mode1_ignores_3d8", "challenge_new",
        "is_challenge_new",
        {"unlock_id": 10, "mode_byte": 1, "save_3e0_ids": None,
         "save_3d8_ids": [10], "save_3d8_flag_1b0": 0},
        False)
    add("challenge.new_mode1_uses_3e0", "challenge_new",
        "is_challenge_new",
        {"unlock_id": 10, "mode_byte": 1, "save_3e0_ids": [10],
         "save_3e0_flag_1b0": 0},
        True)
    add("challenge.new_prefers_3e0_flag", "challenge_new",
        "is_challenge_new",
        {"unlock_id": 10, "mode_byte": 0, "save_3e0_ids": [10],
         "save_3d8_ids": [10], "save_3e0_flag_1b0": 1,
         "save_3d8_flag_1b0": 0},
        False)
    add("challenge.new_mode0_3d8", "challenge_new",
        "is_challenge_new",
        {"unlock_id": 10, "mode_byte": 0, "save_3e0_ids": None,
         "save_3d8_ids": [10], "save_3d8_flag_1b0": 0},
        True)
    add("challenge.new_rule_absent_false", "challenge_new",
        "is_challenge_new",
        {"rule_present": False, "unlock_id": 10, "mode_byte": 0,
         "save_3e0_ids": [10], "save_3e0_flag_1b0": 0},
        False)

    add("reset_progress.delegate_setup_false", "reset_progress",
        "reset_progress_for_new_game_head",
        {"stub": False, "mode_byte": 1, "flag_418": 0, "flag_419": 0,
         "active_run": 5, "setup_challenge_result": False},
        {"kind": "delegate_setup_challenge", "ret": False})
    add("reset_progress.delegate_setup_true", "reset_progress",
        "reset_progress_for_new_game_head",
        {"stub": False, "mode_byte": 1, "flag_418": 0, "flag_419": 0,
         "active_run": 5, "setup_challenge_result": True},
        {"kind": "delegate_setup_challenge", "ret": True})
    add("reset_progress.delegate_precedes_flags", "reset_progress",
        "reset_progress_for_new_game_head",
        {"stub": False, "mode_byte": 1, "flag_418": 1, "flag_419": 1,
         "active_run": 5, "setup_challenge_result": True},
        {"kind": "delegate_setup_challenge", "ret": True},
        "Mode==1 tail dispatch occurs before +0x418/+0x419 flag checks at 0x144e1072c.")
    add("reset_progress.blocked_flag_418", "reset_progress",
        "reset_progress_for_new_game_head",
        {"stub": False, "mode_byte": 0, "flag_418": 1, "flag_419": 0,
         "active_run": 0},
        {"kind": "blocked_flags", "ret": 0})
    add("reset_progress.blocked_flag_419", "reset_progress",
        "reset_progress_for_new_game_head",
        {"stub": False, "mode_byte": 0, "flag_418": 0, "flag_419": 1,
         "active_run": 0},
        {"kind": "blocked_flags", "ret": 0})
    add("reset_progress.active_run_cleared", "reset_progress",
        "reset_progress_for_new_game_head",
        {"stub": False, "mode_byte": 0, "flag_418": 0, "flag_419": 0,
         "active_run": 19088743},
        {"kind": "active_run_cleared", "ret": 1, "active_run": 0,
         "byte_1b8": 0, "word_1b6": 0, "qword_1c8": 0,
         "run_clear_called": True},
        "0x144e0e090 helper internals not modeled; only visible field clears and return true recorded.")
    add("reset_progress.normal_branch_unresolved", "reset_progress",
        "reset_progress_for_new_game_head",
        {"stub": False, "mode_byte": 0, "flag_418": 0, "flag_419": 0,
         "active_run": 0},
        {"kind": "unresolved_normal_branch", "ret": None},
        "Deep normal branch 0x144e10780..0x144e1152d is intentionally not modeled beyond classification.")
    add("reset_progress.stub_true_skips_delegate", "reset_progress",
        "reset_progress_for_new_game_head",
        {"stub": True, "mode_byte": 1, "flag_418": 0, "flag_419": 0,
         "active_run": 7, "setup_challenge_result": True},
        {"kind": "active_run_cleared", "ret": 1, "active_run": 0,
         "byte_1b8": 0, "word_1b6": 0, "qword_1c8": 0,
         "run_clear_called": True},
        "Hypothetical guarded branch: stub true bypasses mode==1 delegate and falls into active-run clear.")
    add("reset_progress.stub_true_normal_unresolved", "reset_progress",
        "reset_progress_for_new_game_head",
        {"stub": True, "mode_byte": 1, "flag_418": 0, "flag_419": 0,
         "active_run": 0, "setup_challenge_result": True},
        {"kind": "unresolved_normal_branch", "ret": None})

    def _start_expected(ret=0, prep=False, reset=False, post=False,
                        active_run=0, flag_1d4=0, difficulty_byte=0,
                        during=None):
        return {
            "ret": ret,
            "mode1_prep_called": bool(prep),
            "reset_called": bool(reset),
            "post_success_called": bool(post),
            "active_run": active_run,
            "flag_1d4": flag_1d4,
            "difficulty_byte": difficulty_byte,
            "difficulty_during_reset": during,
        }

    add("start_new_game.blocked_flag_418", "start_new_game",
        "start_new_game_with_difficulty",
        {"mode_byte": 1, "flag_418": 1, "flag_419": 0,
         "stub": False, "requested_difficulty": 0,
         "mode1_prep_ok": True, "reset_return": True,
         "old_difficulty": 1, "current_active_run": 7,
         "current_flag_1d4": 1},
        _start_expected(0, False, False, False, 7, 1, 1, None))
    add("start_new_game.blocked_flag_419", "start_new_game",
        "start_new_game_with_difficulty",
        {"mode_byte": 0, "flag_418": 0, "flag_419": 1,
         "stub": False, "requested_difficulty": 0,
         "mode1_prep_ok": True, "reset_return": True,
         "old_difficulty": 0, "current_active_run": 2,
         "current_flag_1d4": 0},
        _start_expected(0, False, False, False, 2, 0, 0, None))
    add("start_new_game.blocked_even_stub_true", "start_new_game",
        "start_new_game_with_difficulty",
        {"mode_byte": 1, "flag_418": 1, "flag_419": 0,
         "stub": True, "requested_difficulty": 1,
         "mode1_prep_ok": True, "reset_return": True,
         "old_difficulty": 0, "current_active_run": 3,
         "current_flag_1d4": 1},
        _start_expected(0, False, False, False, 3, 1, 0, None))
    add("start_new_game.mode1_prep_fails_no_side_writes", "start_new_game",
        "start_new_game_with_difficulty",
        {"mode_byte": 1, "flag_418": 0, "flag_419": 0,
         "stub": False, "requested_difficulty": 0,
         "mode1_prep_ok": False, "reset_return": True,
         "old_difficulty": 1, "current_active_run": 7,
         "current_flag_1d4": 1},
        _start_expected(0, True, False, False, 7, 1, 1, None))
    add("start_new_game.normal_success", "start_new_game",
        "start_new_game_with_difficulty",
        {"mode_byte": 0, "flag_418": 0, "flag_419": 0,
         "stub": False, "requested_difficulty": 1,
         "mode1_prep_ok": False, "reset_return": True,
         "old_difficulty": 0, "current_active_run": 9,
         "current_flag_1d4": 1},
        _start_expected(1, False, True, True, 0, 0, 1, 1))
    add("start_new_game.mode1_prep_then_success", "start_new_game",
        "start_new_game_with_difficulty",
        {"mode_byte": 1, "flag_418": 0, "flag_419": 0,
         "stub": False, "requested_difficulty": 1,
         "mode1_prep_ok": True, "reset_return": True,
         "old_difficulty": 0, "current_active_run": 5,
         "current_flag_1d4": 1},
        _start_expected(1, True, True, True, 0, 0, 1, 1))
    add("start_new_game.stub_true_zeroes_requested_difficulty",
        "start_new_game", "start_new_game_with_difficulty",
        {"mode_byte": 0, "flag_418": 0, "flag_419": 0,
         "stub": True, "requested_difficulty": 1,
         "mode1_prep_ok": False, "reset_return": True,
         "old_difficulty": 0, "current_active_run": 5,
         "current_flag_1d4": 1},
        _start_expected(1, False, True, True, 0, 0, 0, 0),
        "Hypothetical guarded branch: stub true sets cl=0 before storing +0x254.")
    add("start_new_game.reset_fails_restores_old_difficulty", "start_new_game",
        "start_new_game_with_difficulty",
        {"mode_byte": 0, "flag_418": 0, "flag_419": 0,
         "stub": False, "requested_difficulty": 0,
         "mode1_prep_ok": False, "reset_return": False,
         "old_difficulty": 1, "current_active_run": 9,
         "current_flag_1d4": 1},
        _start_expected(0, False, True, False, 0, 0, 1, 0),
        "Active run and +0x1d4 side writes are not reverted, but +0x254 is restored to old difficulty on reset failure.")
    add("start_new_game.mode1_prep_then_reset_fails", "start_new_game",
        "start_new_game_with_difficulty",
        {"mode_byte": 1, "flag_418": 0, "flag_419": 0,
         "stub": False, "requested_difficulty": 1,
         "mode1_prep_ok": True, "reset_return": False,
         "old_difficulty": 0, "current_active_run": 5,
         "current_flag_1d4": 1},
        _start_expected(0, True, True, False, 0, 0, 0, 1))
    add("start_new_game.requested_difficulty_byte_truncation",
        "start_new_game", "start_new_game_with_difficulty",
        {"mode_byte": 0, "flag_418": 0, "flag_419": 0,
         "stub": False, "requested_difficulty": 258,
         "mode1_prep_ok": False, "reset_return": True,
         "old_difficulty": 0, "current_active_run": 0,
         "current_flag_1d4": 0},
        _start_expected(1, False, True, True, 0, 0, 2, 2))
    add("start_new_game.success_overwrites_old_difficulty_with_zero",
        "start_new_game", "start_new_game_with_difficulty",
        {"mode_byte": 0, "flag_418": 0, "flag_419": 0,
         "stub": False, "requested_difficulty": 0,
         "mode1_prep_ok": False, "reset_return": True,
         "old_difficulty": 1, "current_active_run": 0,
         "current_flag_1d4": 1},
        _start_expected(1, False, True, True, 0, 0, 0, 0))


    # --- Execute every vector against its pure-Python reference model. -----
    passed = 0
    failed = 0
    groups = {}
    for v in vectors:
        fn = MODELS[v["model"]]
        inp = copy.deepcopy(v["input"])
        if inp.get("rows") == "shipped_20":
            inp["rows"] = shipped_rows
        try:
            actual = json.loads(json.dumps(fn(**inp), sort_keys=True))
            ok = actual == v["expected"]
        except Exception as exc:  # pragma: no cover - safeguard
            actual = {"error": "%s: %s" % (type(exc).__name__, exc)}
            ok = False
        v["actual"] = actual
        v["pass"] = bool(ok)
        gstat = groups.setdefault(v["group"], {"total": 0, "passed": 0, "failed": 0})
        gstat["total"] += 1
        if ok:
            passed += 1
            gstat["passed"] += 1
        else:
            failed += 1
            gstat["failed"] += 1
            print("VECTOR FAIL: %s expected=%r actual=%r" % (v["id"], v["expected"], actual), file=sys.stderr)

    return {
        "schema": "p07_agent7_vectors/v1",
        "probe": "tools/rev/p07_agent7_probe.py",
        "reference_models": sorted(MODELS.keys()),
        "summary": {
            "total": len(vectors),
            "passed": passed,
            "failed": failed,
            "by_group": groups,
        },
        "vectors": vectors,
    }


UNRESOLVED_NOTES = [
    "ResetProgressForNewGame deep normal branch 0x144e10780..0x144e1152d is NOT modeled beyond dispatch classification. Confirmed head: mode==1 (and stub false) tail-jumps SetupChallenge before flag checks; flags +0x418/+0x419 nonzero return false; activeRun qword +0x1b0 nonzero clears word+0x1b6, byte+0x1b8, qword+0x1c8, dword+0x1b0 and calls opaque 0x144e0e090 before returning true; otherwise the deep save-clone/state path runs. Next probe: full disassembly and dataflow of 0x144e10780..0x144e1152d and helper 0x144e0e090.",
    "StartNewGameWithDifficulty calls ResetProgressForNewGame; in normal mode with activeRun==0 the unresolved deep branch is entered, so only the confirmed pre-reset writes (+0x1b0=0, +0x1d4=0, +0x254=requested) and post-failure restore of +0x254 are modeled.",
    "PrepNormalContinuation 0x144e0e300 and its callees 0x144e0e13420 / 0x144e0de70 are only modeled at their call boundary in StartNewGameWithDifficulty (mode1_prep_ok input). Internals are unresolved.",
    "GetLevelUpParamDiff 0x144e03bf0: AddBattleXP calls it with scratch stack TArray (rdx=oldRow, r8=newRow) when oldRow!=null and steals the returned array into out. The contents/format of that TArray were not recovered; vectors only model diff_call_made and out_tarray='opaque_0x144e03bf0_result' vs 'empty'.",
    "AddBattleXP is modeled as: clear +0x258; delta<0->0; early return when delta<=0 or table null (emitting +0xb0{1} iff old runAlc!=0 and dirty==0); raw=min(s64(raw)+delta,INT_MAX); emit +0x158{eff}; CalcLevelForXP; when newLevel>oldLevel set +0x24c and apply new row (if present), recompute LP via max(oldLP+max(newMaxLP-oldMaxLP,0),0) capped to newMaxLP and emit +0xc0{old,new} on change, call 0x144e03bf0 when oldRow nonnull, always emit +0x148{old,new}; final +0xb0{1} iff dirty==0. Exact instruction bytes are pinned in WINDOWS.",
    "SetupChallenge 0x144e0e970 calls opaque helpers 0x144e04bc0(save+0x280, temp{0x100,zeros}) and 0x144e09d30(this) whose side effects are unresolved. The model exposes helper_0x144e09d30_sets_dirty as a sensitivity switch; base vectors assume it does not set +0x41a so the trailing +0xb0{1} at 0x144e0eb1b is emitted, and one hypothetical vector shows the suppressed-event alternative.",
    "ClearRunInit 0x144e08ae0 virtual call via [vtable+0x170] and opaque helper chain 0x144d49b10->0x144dee0d0, the soul cleanup accessor 0x144e0b870, and map/array resets at +0x280/+0x338/+0x388/+0x300 are modeled only as 'virtual_cleanup_invoked=true' and 'soul_cleanup_invoked=(soul present)'. No claim is made about their internal state effects beyond confirmed scalar fields.",
    "SetCoinCore 0x144e12820 broke/gain notifications call 0x144dd9de0 with non-ASCII message objects at 0x14793cbd8 and 0x14793cbf0; only the call condition (old>0 && new==0 for broke; notify && new>old for gain) and argument (1 / new-old) are modeled as messages ['broke',1] / ['gain',delta]. Message text/wire effects were not decoded or guessed.",
    "SetCoinCore service lookup is 0x142f057b0(this) then 0x144de9ec0(sub); both must be non-null for notifications. The model collapses this to message_service_available.",
    "0x144e0b870 returns an object whose fields +0x2b0 and +0x248 contribute to GetAlcoholMax; the object's type and the gameplay systems writing those fields were only observed at the call boundary, not mapped.",
    "ModeFlagStub 0x144480680 shipping bytes are 32 c0 c3 (xor al,al; ret), i.e. it always returns false. Features gated on it (GetDifficulty/IsInChallengeMode/GetEffectiveTotalXP/CalcLevelForXP/GetCumulativeXPTable/SetupChallenge/ResetProgress stub guards, StartNewGame stub zeroing) are verified as guarded branches only and vectors with stub=true are labeled hypothetical.",
    "GetDifficulty/GetEffectiveTotalXP/CalcLevelForXP force difficulty 1 when rule present, GameLevelDatas count>1 and currentGameLevel(+0x19c)==count; SetupChallenge sets +0x19c=max(count,1), so a fresh challenge run starts at currentGameLevel=5/5 and therefore already forces hard difficulty/table/multiplier even though +0x254 is also set to 1.",
    "GetDefaultDifficultyModifiers 0x144de61c0 static block 0x14874f600 has float32 +0x44=1.0f (verified constant window); fallback when rule absent therefore multiplies by 1.0. The branch after jg 0x144de61f3 was not disassembled beyond the 51-byte verified window.",
    "Rule fields read by this slice are materialized from DA_MainGameRule JSON when serialized, else MainGameRuleCtor writes: +0xdc InitialCoins=100, +0xe0 ChallengeInitialCoins=300, +0xe4 MaxCoins=999, +0xf8 MaxAlcoholMax=99, +0x248 challenge unlock id (not present in serialized JSON; gameplay meaning/name unresolved), HardModifiers+0x44 XPMultiplier=1.0f, GameLevelDatas count=5. The rule+0x248 unlock id's authored value is absent from main_game_rule.json; SetupChallenge/IsChallengeUnlocked vectors take it as an input.",
    "DA_MainGameRule InitialAlcoholMax=14 is overwritten during ClearRunInit by ApplyLevelRow(row1) AlcoholMax=15 (DT_PlayerLevelStatus row1); effective fresh-run base alcohol is 15 with rule present and table row1 present.",
    "DT_PlayerLevelStatus row lookup (0x144e0b130 GetLevelRow) is modeled as a level->row map lookup; hash/bucket internals of the engine DataTable are not simulated.",
    "SetCoinCore, SetLP, ApplyLevelRow, AddBattleXP, AddRunAlcoholConsumed and ClearRunInit emit dirty-set (+0xb0{1}) only when +0x41a==0; ClearRunInit additionally emits +0xb0{0} after its reset events. Event order in vectors mirrors the verified store/call sequence.",
    "AddCoinWrapper 0x144d1b310 computes s64(coins)+signext(delta), saturates to signed int32, then tail-calls SetCoinWrapper (notify=true), which calls SetCoinCore and applies rule.MaxCoins there; vectors separate setcoin_input_value from final clamped coins.",
]

INSTRUCTIONS = {
    "difficulty": {
        "GetDifficulty_va": "0x144e0aad0",
        "IsInChallengeMode_va": "0x144e0c540",
        "forced_hard_condition": "rule!=null && rule+0x120(GameLevelDatas.Num())>1 && currentGameLevel(+0x19c)==count",
        "else_field": "byte +0x254 returned verbatim",
        "ModeFlagStub_va": "0x144480680",
        "ModeFlagStub_shipping_bytes": "32c0c3 (xor al,al; ret)",
    },
    "effective_xp": {
        "GetEffectiveTotalXP_va": "0x144e0ad70",
        "GetEffectiveTotalXPByDifficulty_va": "0x144e07f00",
        "GetDefaultDifficultyModifiers_va": "0x144de61c0",
        "default_block_va": "0x14874f600",
        "multiplier_field": "float32 [block+0x44]",
        "normal_difficulty_block": "default block (1.0f), ignores rule.HardModifiers.XPMultiplier",
        "hard_difficulty_block": "rule+0x40 when rule!=null else default block",
        "validation": "mult=f32; if !_finite(double(mult)) || !(mult>=0.0f) -> 1.0f (accepts +0.0 and -0.0)",
        "formula": "raw=s32[+0x250]; if raw<0 raw=0; result=clamp(floor(double(raw)*double(mult)),0,INT_MAX) via roundpd imm=1 then minss/maxss and cvttsd2si",
        "shipped_xp_multiplier": 1.0,
    },
    "level_table": {
        "GetMaxPlayerLevel_va": "0x144e0b670",
        "CalcLevelForXP_va": "0x144e07fb0",
        "GetCumulativeXPTable_va": "0x144e0a7b0",
        "GetLevelRow_va": "0x144e0b130",
        "table": "/Game/Bacchus/Gameplay/MainGame/DT_PlayerLevelStatus (20 rows, BCS_PlayerLevelTableRow)",
        "max_level": "table null->20 else row count; clamp >=1; rule present && MaxPlayerLevelOverride>=1 -> min(base,override); shipped override=0 -> 20",
        "hard_row_field": "XPToThisLevelHard used iff difficulty==1 && value>=0 else XPToThisLevel",
        "cumulative_normal_shipped": EXPECTED_CUMULATIVE_NORMAL,
        "cumulative_hard_shipped": EXPECTED_CUMULATIVE_HARD,
    },
    "run_state": {
        "ClearRunInit_va": "0x144e08ae0",
        "ApplyLevelRow_va": "0x144e05e50",
        "AddBattleXP_va": "0x144e05570",
        "AddRunAlcoholConsumed_va": "0x144e05ae0",
        "GetAlcoholMax_va": "0x144e07e80",
        "SetCoinCore_va": "0x144e12820",
        "SetCoinWrapper_va": "0x144e12810",
        "AddCoinWrapper_va": "0x144d1b310",
        "SetCoinThunk_va": "0x144d28010",
        "SetLP_va": "0x144e12ae0",
        "AddLPThunk_va": "0x144e05ad0",
        "ResetLPThunk_va": "0x144e106e0",
        "DecreaseLPThunk_va": "0x144e09510",
        "dirty_flag": "byte +0x41a; event +0xb0 {byte}",
        "event_field_offsets": {
            "+0x40": "coin changed {old,new}",
            "+0xa0": "alcoholMax changed {old,new}",
            "+0xb0": "dirty changed {newDirty}",
            "+0xc0": "lp changed {old,new}",
            "+0x148": "player level changed {oldLevel,newLevel}",
            "+0x158": "effective total XP {effective}",
            "+0x178": "ClearRunInit completion event (no payload observed)",
        },
        "shipped_defaults": {
            "InitialCoins": 100,
            "ChallengeInitialCoins": 300,
            "MaxCoins": 999,
            "InitialAlcoholMax_serialized": 14,
            "row1_AlcoholMax_overwrites_base": 15,
            "MaxAlcoholMax": 99,
            "MaxPlayerLevelOverride": 0,
            "GameLevels": 5,
            "XPMultiplier": 1.0,
        },
    },
    "lifecycle": {
        "SetupChallenge_va": "0x144e0e970",
        "IsChallengeUnlocked_va": "0x144e0c3a0",
        "IsChallengeNew_va": "0x144e0c320",
        "ResetProgressForNewGame_va": "0x144e106f0",
        "StartNewGameWithDifficulty_va": "0x144e13350",
        "PrepNormalContinuation_va": "0x144e0e300",
        "challenge_unlock_id_field": "rule+0x248 int32 (nonzero required; absent from DA_MainGameRule JSON)",
        "save_unlock_list": "save+0x158 TArray<int32> data, save+0x160 num",
        "save_selection": "prefer +0x3e0; else if mode byte +0x3f0==0 use +0x3d8; else null",
    },
}


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--exe", default=str(DEFAULT_EXE),
                    help="path to original shipping exe")
    ap.add_argument("--require-exe", action="store_true",
                    help="fail if the original exe is unavailable")
    ap.add_argument("--data-root", default=str(DEFAULT_DATA_ROOT),
                    help="extracted cooked data directory")
    ap.add_argument("--verify-out", default=str(DEFAULT_VERIFY_OUT),
                    help="verify JSON output path")
    ap.add_argument("--vectors-out", default=str(DEFAULT_VECTORS_OUT),
                    help="vectors JSON output path")
    args = ap.parse_args(argv)

    data_audit = audit_data(args.data_root)
    vectors = run_vectors(data_audit)

    exe_path = Path(args.exe)
    if exe_path.is_file():
        exe_verify = verify_exe(exe_path)
    else:
        if args.require_exe:
            print("ERROR: original shipping exe not found: %s" % exe_path,
                  file=sys.stderr)
            return 2
        exe_verify = {
            "schema": "p07_agent7_exe_verify/v1",
            "exe_name": exe_path.name,
            "status": "SKIPPED_EXE_MISSING",
            "reason": "original shipping exe not present at --exe path",
            "checks": [],
            "counts": {"total_checks": 0, "passed": 0, "failed": 0},
            "categories": {},
        }

    exe_failed = exe_verify.get("counts", {}).get("failed", 0)
    data_failed = data_audit["counts"]["failed"]
    vec_failed = vectors["summary"]["failed"]
    overall_pass = (exe_failed == 0 and data_failed == 0 and vec_failed == 0
                    and exe_verify["status"] in ("PASS", "SKIPPED_EXE_MISSING"))

    verify_obj = {
        "schema": "p07_agent7_verify/v1",
        "probe": "tools/rev/p07_agent7_probe.py",
        "scope": ("p07 helper (agent-7): BCS_PlayerProgressSubsystem progression-persistence "
                  "slice - difficulty/challenge state, effective XP multiplier, LP/alcohol/coin "
                  "run state, ClearRunInit, SetupChallenge, ResetProgress/StartNewGame dispatch"),
        "exe": exe_verify,
        "evidence_counts": {
            "functions": len(FUNCTIONS),
            "instruction_windows": len(WINDOWS),
            "xrefs": len(XREFS),
            "constants": len(CONSTANTS),
            "reflection_properties": len(REFLECTION_PROPERTIES),
            "class_records": len(CLASS_RECORDS),
        },
        "data_audit": data_audit,
        "vectors_summary": vectors["summary"],
        "summary": {
            "status": "PASS" if overall_pass else "FAIL",
            "exe_status": exe_verify["status"],
            "exe_checks_failed": exe_failed,
            "data_checks_failed": data_failed,
            "vector_checks_failed": vec_failed,
        },
        "instructions": INSTRUCTIONS,
        "unresolved_or_notes": UNRESOLVED_NOTES,
    }

    verify_sha = _write_json(args.verify_out, verify_obj)
    vectors_sha = _write_json(args.vectors_out, vectors)

    print("EXE status=%s size=%d sha256=%s checks=%d failed=%d" % (
        exe_verify["status"], exe_verify.get("actual_size_bytes", 0),
        exe_verify.get("actual_sha256", "-"),
        exe_verify.get("counts", {}).get("total_checks", 0), exe_failed))
    print("DATA checks=%d passed=%d failed=%d" % (
        data_audit["counts"]["total"], data_audit["counts"]["passed"], data_failed))
    print("VECTORS total=%d passed=%d failed=%d groups=%d" % (
        vectors["summary"]["total"], vectors["summary"]["passed"], vec_failed,
        len(vectors["summary"]["by_group"])))
    for g in sorted(vectors["summary"]["by_group"]):
        s = vectors["summary"]["by_group"][g]
        print("  group %-28s total=%d passed=%d failed=%d" % (
            g, s["total"], s["passed"], s["failed"]))
    print("VERIFY_JSON %s sha256=%s" % (args.verify_out, verify_sha))
    print("VECTORS_JSON %s sha256=%s" % (args.vectors_out, vectors_sha))
    print("RESULT %s" % ("PASS" if overall_pass else "FAIL"))
    return 0 if overall_pass else 1


if __name__ == "__main__":
    raise SystemExit(main())
