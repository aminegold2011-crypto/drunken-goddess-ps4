#!/usr/bin/env python3
"""p07 helper (agent-14) deterministic verification probe.

Scope: U08 BCS_GameLevelDataAsset.VictoryCoinMultiplier CDO (+0x54) and U19
BCS_SkillItemDataAsset rank functions (BuildRankThresholds, IsPctOrOffsetMode,
IsFamSkillItemAsset, GetEffectiveTrickRank, GetEffectiveTrickRequiredAlcohol,
RankAdjustmentHelper, GetSkillRank/GetSkillRankByAsset) plus the scoring
functions that consume these values (CalcVictoryCoinReward,
ApplyCoinGainedMultiplier, IsFamOverkill, GetFamOverkillExcess,
CalcDrinkDeckBonus).

The probe has three independent parts:
  1. Raw-byte verification against the original UE 5.8 shipping exe
     (PE mapped read-only; no Ghidra/IDA/network required): exe size/sha256,
     function entry bytes, verified instruction windows, RIP/REL xrefs,
     float/double/xmm constants, reflection property blocks, native class /
     enum records and enum entry values.
  2. Audit of the shipped cooked data already extracted into
     analysis/gameplay/extracted/data (game_levels.json, skill_items.json,
     main_game_rule.json).
  3. Pure-Python reference models transcribed literally from the disassembly
     and run on deterministic vectors (including synthetic edge cases and all
     shipped skill items).

The shipped exe is only read, never copied into git.  When the original exe is
not present on a machine, --require-exe makes the probe fail; without it the
exe section is marked "SKIPPED_EXE_MISSING" and the data audit + vectors still
run.

Usage (from repo root):
  python tools/rev/p07_agent14_probe.py --require-exe
  python tools/rev/p07_agent14_probe.py --exe <path-to-shipping-exe>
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
DEFAULT_VERIFY_OUT = REPO_ROOT / "analysis" / "rev" / "p07_agent14_verify.json"
DEFAULT_VECTORS_OUT = REPO_ROOT / "analysis" / "rev" / "p07_agent14_vectors.json"

EXE_SHA256 = "9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082"
EXE_SIZE = 151393064
IMAGE_BASE = 0x140000000
INT_MAX = 2147483647

FUNCTIONS = [
    ('GameLevelDataAsset_ctor', 0x144de6870, '48895c241048896c2418488974242057'),
    ('GameLevelDataAsset_thunk', 0x144d0e230, '488b094885c90f8534860d00c3cccccc'),
    ('GameLevelDataAsset_reg', 0x144d0c0f0, '4c8bdc4883ec7884c90f85a700000048'),
    ('SkillItemDataAsset_ctor', 0x144d11e70, '48895c2408574883ec20488bd9e86e92'),
    ('SkillItemDataAsset_thunk', 0x144d10240, '488b014885c0740b488bd1488bc8e91d'),
    ('SkillItemDataAsset_reg', 0x144cff420, '4c8bdc4883ec7884c90f85a700000048'),
    ('CalcVictoryCoinReward', 0x144ded2b0, '48895c240848896c2410488974241848'),
    ('ApplyCoinGainedMultiplier', 0x144deb5f0, '48895c2408574883ec508bda488bf985'),
    ('IsFamOverkill', 0x144df26b0, '48895c24084889742410574883ec2048'),
    ('GetFamOverkillExcess', 0x144daa4d0, '8b912401000033c02b912c01000085d2'),
    ('CalcDrinkDeckBonus', 0x144decde0, '4c8bdc55498d6b884881ec7001000048'),
    ('BuildRankThresholds', 0x144dcfc10, '48895c24088b8198000000458bd04c8b'),
    ('IsPctOrOffsetMode', 0x144dd0190, '83b9980000000075080fb68188000000'),
    ('IsFamSkillItemAsset', 0x144dce5b0, '40534883ec20488bd933c9e810ddf2ff'),
    ('GetEffectiveTrickRank', 0x144dce5f0, '4c8bdc5641564883ec78488b05ff07a2'),
    ('GetEffectiveTrickRequiredAlcohol', 0x144dce860, '4056574883ec58488b059205a2034833'),
    ('RankAdjustmentHelper', 0x144dce9d0, '48895c2418488974242055574156488d'),
    ('GetSkillRank', 0x144e0b7f0, '8b81400300004c8bc93b816c03000074'),
    ('GetSkillRankByAsset', 0x144e0b860, '4885d274088b5234e983ffffff33c0c3'),
    ('GetSkillRankData', 0x144dcff20, '48895c2418574883ec40498bd8e84efc'),
    ('GetSkillRankData_thunk', 0x144dcec40, 'e9db120000cccccccccccccccccccccc'),
    ('GetSkillRankLookup', 0x144dcfb80, 'b8030000004c8bc93bd00f4cc24533db'),
    ('RankAlcoholFromThreshold', 0x144df1890, 'f30f1015984bb301f30f58c9660f6ec1'),
    ('RankReqAtRank_UI_A', 0x144e63b80, '40565741564883ec60488b0570b29803'),
    ('RankReqAtRank_UI_B', 0x144e80080, '405341574883ec68488b0571ed960348'),
    ('MainGameSubsystem_ctor', 0x144d10d50, '40534883ec20488bd9e812031efe33c9'),
    ('MainGameSubsystem_thunk', 0x144d0f260, '488b014885c0740b488bd1488bc8e9dd'),
    ('MainGameSubsystem_reg', 0x144d01be0, '4c8bdc4883ec7884c90f85a700000048'),
    ('SoulSubsystem_ctor', 0x144d12190, '40534883ec20488bd9e8d2ed1dfe488d'),
    ('SoulRankData_snapshot_144d209a0', 0x144d209a0, '40555357488d6c24b94881ecb0000000'),
    ('SoulSubsystem_thunk', 0x144d10420, '488b014885c0740b488bd1488bc8e95d'),
    ('MainGameRule_ctor', 0x144de7ff0, '488bc448895810488970184889782055'),
    ('GameLevelAsset_lookup_144e0a880', 0x144e0a880, '8b919c010000e935060000cccccccccc'),
    ('GetCurrentLevelHolder_144df17e0', 0x144df17e0, '48895c2408574883ec20488bd9e89e5e'),
]
WINDOWS = [
    ('gamelevel_ctor_prologue_writes', 0x144de6870, 98, '48895c241048896c2418488974242057415641574883ec40488bd9e870ba70fc488bd0488bcbe855489afd33edc7432801000000488d7360c743500a000000488d8bd8000000c7435402000000c7435803000000488d0525ceb1024889034c8d760c'),
    ('gamelevel_ctor_rerollcost_10', 0x144de68a8, 7, 'c743500a000000'),
    ('gamelevel_ctor_victorycoin_2', 0x144de68b6, 7, 'c7435402000000'),
    ('gamelevel_ctor_souldrop_3', 0x144de68bd, 7, 'c7435803000000'),
    ('gamelevel_ctor_unique_soul_draw_80', 0x144de693a, 7, 'c7435c50000000'),
    ('gamelevel_ctor_random_pair_cost_70', 0x144de69bc, 10, 'c7834c01000046000000'),
    ('gamelevel_thunk_body', 0x144d0e230, 16, '488b094885c90f8534860d00c3cccccc'),
    ('skillitem_ctor_prologue_writes', 0x144d11e70, 127, '48895c2408574883ec20488bd9e86e92a7fd488d051ff2be0266c743300100488903488d4b38488d05abf4be0233ff48894328897b34e8953a4dfc488d4b6848897b4848893933d24889790848897b5048897b6048897b58e8436d46fc48c743780000803f488d8b1001000048c783800000000000803f33d24088bb880000'),
    ('skillitem_ctor_defaults_block', 0x144d11ecd, 160, '48c743780000803f488d8b1001000048c783800000000000803f33d24088bb880000004889bb900000004889bb98000000c783a000000000010000c783a4000000ffffffff4889bba80000004889bbb00000004889bbc800000089bbd0000000c783d400000080000000c783d8000000ffffffff89bbdc0000004889bbe800000089bbf0000000488939488979084889bbf80000004889bb080100004889bb00'),
    ('victorycoin_function_body_a', 0x144ded2b0, 67, '48895c240848896c2410488974241848897c242041564883ec20488b81b80000004533f6488bd94885c07414488b80400300004885c074088bb024010000eb03418bf6'),
    ('victorycoin_level_multiplier', 0x144ded2f3, 90, '488b81b00000004885c07414488b88400300004885c974088bb924010000eb03418bfe488bcbe8c24400004885c07412488bc8e855d501004885c074058b4054eb05b80200000085c0410f48c64863e88d04374863c8480fafe9'),
    ('victorycoin_overkill_add', 0x144ded34d, 92, '488bcbe85b53000084c07448488b8bb8000000488b8940030000e864d1fbff488b8bd00200004885c9740e8b89f000000085c9410f48ceeb05b9050000004863c90f57c04898480fafc84803cdf2480f2ac1eb080f57c0f2480f2ac5'),
    ('victorycoin_floor_clamp_tail', 0x144ded3a9, 60, '660f3a09d001f20f5d15d9cdb6010f57c0488bcbf20f5fd0f20f2cd2488b5c2430488b6c2438488b742440488b7c24484883c420415ee90ce2ffffcc'),
    ('applycoin_entry', 0x144deb5f0, 65, '48895c2408574883ec508bda488bf985d27f0d8bc2488b5c24604883c4505fc30f297424400f297c2430f30f10b9980300000f5ac7440f294c2420ff15df72b001'),
    ('applycoin_validity', 0x144deb631, 75, '450f57c985c07406410f2ff97308f30f103df1acb301f30f10b7a00300000f5ac6ff15b872b00185c07406410f2ff17308f30f1035ceacb301440f284c24200f57c0f20f2ac3488b5c2460'),
    ('applycoin_multiply_floor', 0x144deb67c, 55, '0f5ad70f287c24300f5ace0f28742440f20f59d00f57c0f20f59d1660f3a09ca01f20f5d0debeab601f20f5fc8f20f2cc14883c4505fc3'),
    ('overkill_entry', 0x144df26b0, 81, '48895c24084889742410574883ec20488b99b800000033f6488bf94885db742e403835e962b203488b9b40030000740d4885db741c488bcbe8b37b62fc4885db740f488bcbe8d67dfbff8bf0eb03488bde'),
    ('overkill_threshold_guard', 0x144df2701, 74, '488b87d00200004885c074128b80ec000000b9010000003bc10f4cc1eb05b80a000000488b8fb00000004885c97419488b91400300004885d2740d80ba20010000007404b201eb0232d2'),
    ('overkill_predicate', 0x144df274b, 64, '4885db74294885c974244883b94003000000741a3bf07c1684d27512b001488b5c2430488b7424384883c4205fc3488b5c243032c0488b7424384883c4205fc3'),
    ('overkill_excess_body', 0x144daa4d0, 20, '8b912401000033c02b912c01000085d20f4fc2c3'),
    ('deck_init_loop', 0x144dece49, 90, '458bc34c8bb0c8000000458bd3486380d00000004c894c2458458bcb48897424604c895da04d8d24c6894da844895dac48895dc044895dc8c745cc80000000c745d0ffffffff8955d44c895de044895de84d3bf40f8402010000'),
    ('deck_sum_special', 0x144decea3, 28, '498b364885f60f84d70000008b464c41014500807e4800740341ff07'),
    ('deck_maxscan_init', 0x144decf86, 58, '4983c6084d3bf40f8510ffffff448b55c8488b5dc0488b7c2458488b7424604533f6c744243c010000004c8974244c418bce894c2438488d45b0'),
    ('deck_base_bonus', 0x144ded0df, 88, '418b45000106418b0f8b064c8bbc24380100004c8bac24480100004c8ba424500100008d148803d189168b0783f8027516660f6ec2f30fe6c0f20f5905b0ebc001f20f2cd0eb0783f803750203d285d2418bde0f4fda891e'),
    ('deck_valid_gain', 0x144ded137, 77, '85db0f8eaf000000488b7c24680f29b424200100000f29bc2410010000440f298c2400010000f30f10bf980300000f5ac7ff15a257b001450f57c985c07406410f2ff97308f30f103db491b301'),
    ('deck_apply_multipliers', 0x144ded184, 106, 'f30f10b7a00300000f5ac6ff157b57b00185c07406410f2ff17308f30f10359191b301440f288c24000100000f57d2f20f2ad30f5ac70f28bc24100100000f5ace0f28b42420010000f20f59d00f57c0f20f59d1660f3a09ca01f20f5d0daacfb601f20f5fc8f20f2cd9'),
    ('deck_store', 0x144ded1ee, 16, '488b4de0488bbc2458010000891e488b'),
    ('buildrank_entry', 0x144dcfc10, 47, '48895c24088b8198000000458bd04c8bda488bd985c0757a448b898400000038818800000074534585c07e4bf30f10'),
    ('buildrank_pct_branch', 0x144dcfc37, 79, '4585c07e4bf30f100dec67b501488bc266410f6ec166410f6ed00f5bd20f5bc0f30f5915f116cb01f30f59d0f30f5ccaf3440f2dc941d1f941f7d944890a44894a0444894a0844894a0c488b5c2408'),
    ('buildrank_array_first', 0x144dcfca2, 66, 'ffc84533c985c0410f4fc180bba0000000014863c8488b83900000008b148875164585d27e0e428d040285c08bd0410f48d1eb03418bd185d2b901000000410f48d1'),
    ('buildrank_array_rest', 0x144dcfce4, 252, '4189138b8398000000ffc83bc10f4fc180bba0000000014863c8488b8390000000448b048875174585d27e0f438d041085c0448bc0450f48c1eb03458bc14585c0b902000000450f48c1413bd0410f4cd0418953048b8398000000ffc83bc10f4fc180bba0000000014863c8488b8390000000448b048875174585d27e0f438d041085c0448bc0450f48c1eb03458bc14585c0b903000000450f48c1413bd0410f4cd0418953088b8398000000ffc83bc10f4fc180bba0000000014863c8488b8390000000448b048875174585d27e0f438d041085c0448bc0450f48c1eb03458bc1488b5c24084585c0498bc3450f48c1413bd0410f4cd04189530c'),
    ('ispctormode_body', 0x144dd0190, 28, '83b9980000000075080fb68188000000c380b9a0000000010f94c0c3'),
    ('isfamskill_body', 0x144dce5b0, 62, '40534883ec20488bd933c9e810ddf2ff488b53104c8d4030486340383b42387f15488bc8488b42304c3904c87508b0014883c4205bc332c04883c4205bc3'),
    ('rank_prologue_nulls', 0x144dce5f0, 49, '4c8bdc5641564883ec78488b05ff07a2034833c448894424304c8bf2488bf14885d20f843e0200004885c90f8435020000'),
    ('rank_owner_progress', 0x144dce634, 145, 'ff90700100004533ed488bf84885c00f8491000000488b80280200004885c00f848100000033c9488da800010000e8d9d3f2ff44382d52a3b403488bd8740f4885c0743f488bc8e820bc64fceb054885db743033c9e8b2d3f2ff4885c07424488d5030486340383b43387f11488bc8488b4330483914c87504b001eb0232c084c07503498bdd488bd3488bcde81b8c13fe'),
    ('rank_getskillrank_call', 0x144dce6c5, 19, '4885c07410418b5634488bc8e81ad103008bd8'),
    ('rank_famskill_check', 0x144dce6dd, 55, '33c94c897c2450e8e7dbf2ff498b56104c8d4030486340383b42387f11488bc8488b42304c3904c80f84470100004885ff0f843e010000'),
    ('rank_main_player_status', 0x144dce714, 59, '488bcfe8f4b3f7ff488be84885c00f842a010000488b80b00000004885c00f841a0100004c8bb8400300004d85ff0f840a010000458bbf24010000'),
    ('rank_scale_base_adj', 0x144dce74f, 72, '498bd64c89642460488bce448ba5880400000f29742440f30f10b57c040000e85d020000488b95b0000000498bce8bf84c8b8240030000488d542420458b802c010000e879140000'),
    ('rank_loop', 0x144dce797, 123, 'b903000000418bd53bd94c8bc00f4ccb85c90f4fd185d27e62f30f101d787cb5010f1f840000000000b903000000418bc53bd10f28c6f30f58c60f28cb0f42ca85c90f45c1418bcc66410f6e14800f5bd2f30f59d0f30f5ccaf30f2dc1d1f82bc885ff740b8d043985c08bc8410f48cd443bf97d09ffca85d27fae'),
    ('rank_return_tail', 0x144dce812, 70, '418bd50f287424408bc24c8b6424604c8b7c2450488b6c2470488b9c24a0000000488b7c24684c8b6c2458488b4c24304833cce806bc9f014883c478415e5ec38bc3ebcb33c0'),
    ('reqalcohol_prologue', 0x144dce860, 40, '4056574883ec58488b059205a2034833c44889442430488bfa488bf14885d2750733c0e92e010000'),
    ('reqalcohol_rank_mainlookup', 0x144dce888, 77, '48899c24800000004889ac24880000004c897424500f29742440e849fdffff4533f68be84885f67460488b0e488b9170010000488bceffd24885c0744c488bc8e843b2f7ff488bd84885c0743f'),
    ('reqalcohol_status_or_fallback', 0x144dce8d5, 111, '488b80b00000004885c074334c8b80400300004d85c07427458b802c010000488d542420488bcfe80f130000f30f10b37c0400008b9b88040000eb33498bde4533c0488d542420488bcfe8ec1200004885db7410f30f10b37c0400008b9b88040000eb0bf30f1035f779b501418bde'),
    ('reqalcohol_formula', 0x144dce944, 106, '488bd7488bcee881000000f30f100dd97ab501f30f58f6ba03000000448bc03bea418bce0f4cd5488bac248800000085d20f4fca660f6e448c200f5bc0f30f59c60f28742440f30f5cc8f30f2dc1d1f82bd84585c0740c428d0c0385c98bd9410f48de4c8b7424508bc3'),
    ('adjhelper_entry_mode', 0x144dce9d0, 82, '48895c2418488974242055574156488d6c24b94881ecc0000000488b050f04a2034833c4488945374533f6488bda448975b7488bf9418bf64885c90f84bf0100004885d20f84b6010000488bcae86e170000'),
    ('adjhelper_checks_soul', 0x144dcea22, 68, '84c00f85a6010000488bcbe87efbffff84c00f8596010000488b07488bcfff90700100004885c00f84ea000000488bb8280200004885ff0f84da00000033c9e87a0cf3ff'),
    ('adjhelper_soul_read', 0x144dceacd, 111, '8b88b0020000488d90c8020000f30f1080c0020000894dc78b88b4020000894dcb8b88b8020000894dcf8b88bc020000f30f1145d7660f6f0586c0b501894dd3488d4ddf4c8975df4c8975e74c8975ff660f7f45074c89751f44897527e8d1a73bfc8b5dd3be01000000eb03418bde'),
    ('getskillrank_body', 0x144e0b7f0, 112, '8b81400300004c8bc93b816c03000074474c8b8178030000488d81700300008b89800300004d85c04c0f44c0ffc98bc24823c8418b048883f8ff741c498b8938030000489848c1e0044803c13910740b8b400883f8ff75eb33c0c333d2488d48044885c0480f44ca4885c974eb8b01c3'),
    ('getskillrankbyasset_body', 0x144e0b860, 16, '4885d274088b5234e983ffffff33c0c3'),
    ('getskillrankdata_entry_copy', 0x144dcff20, 122, '48895c2418574883ec40498bd8e84efcffff488bf84885c00f84a30000004889742458483bd874528b7708488d430c448b0848896c2450488b2f89730885f675094585c975048930eb2b4889442430ba080000008bca89742428448bc648895c2420e899d538fc488b0b448bc6488bd5e8fb5ad2ff488b6c2450'),
    ('getskillrankdata_ptr_copy', 0x144dcff9a, 60, '488b4f10488b7310483bf1742248894b104885c97406488b01ff50084885f6740e488b06488d542468488bceff50108b4718488b742458894318b001'),
    ('getskillranklookup_clamp', 0x144dcfb80, 48, 'b8030000004c8bc93bd00f4cc24533db85c0458bc3440f4fc04585c07867448b5130442b515c4585d27454498b416849'),
    ('getskillranklookup_walk', 0x144dcfbce, 57, '498b51284863c8488d0c4948c1e1044803ca443901740a8b412883f8ff75e5eb104885c9488d4108490f44c34885c075084183e80179a133c0'),
    ('rankreq_helper_body', 0x144df1890, 57, 'f30f1015984bb301f30f58c9660f6ec10f5bc0f30f59c8f30f5cd1f30f2dc2d1f8442bc04585c97504418bc0c3438d040833c985c00f48c1c3'),
    ('ui_a_thresholds', 0x144e63bba, 42, '4533ff0f297424404d85c0740a498bc8e8b165faffeb03418bc7448bc0488d542420488bcee82cc0f6ff'),
    ('ui_a_mainresolve', 0x144e63c6b, 48, '488bd3488bcde86a360afe488b6c24584885c07410f30f10b07c0400008b9888040000eb0bf30f1035a026ac01418bdf'),
    ('ui_a_formula', 0x144e63c9b, 108, '488bd6488bcfe82aadf6fff30f100d8227ac01f30f58f6ba03000000448bc0443bf2418bcf410f4cd685d20f4fca660f6e448c200f5bc0f30f59c60f28742440f30f5cc8f30f2dc1d1f82bd84585c0740c428d0c0385c98bd9410f48df4c8b7c24508bc3488b9c2498000000'),
    ('ui_b_thresholds', 0x144e800ba, 39, '4d85c0740a498bc8e8b9a0f8ffeb03418bc7448bc04889742460488d542420488bcde82ffbf4ff'),
    ('ui_b_mainresolve', 0x144e80158, 47, '488d8ee8090000488bd3e8797108fe4885c07410f30f10b07c0400008b9888040000eb0bf30f1035b461aa01418bdf'),
    ('ui_b_formula', 0x144e80187, 110, '488bd5488bcfe83ee8f4fff30f100d9662aa01f30f58f6488b7c2458ba03000000488b742460443bf2488bac2498000000418bcf410f4cd64c8b74245085d20f4fca660f6e448c200f5bc0f30f59c60f28742440f30f5cc8f30f2dc9d1f92bd985c075048bc3eb0603c3410f48c7'),
    ('maingamesubsystem_ctor_398_3a0', 0x144d110ba, 28, 'c783980300000000803fc7839c0300000000803fc783a00300000000'),
    ('maingamesubsystem_ctor_47c_488', 0x144d11131, 30, '888b78040000c7837c0400000000803f888b8004000048898b84040000c7'),
    ('soul_ctor_2b0_2c0', 0x144d123ae, 46, '488983b0020000488983b8020000488983c8020000488983d0020000488983e8020000c783c00200000000803f89'),
    ('maingamerule_overkill_setup', 0x144de810b, 82, '41be0500000048893133d248897108c787d800000064000000c787dc00000064000000c787e00000002c010000c787e4000000e7030000c787e800000014000000c787ec0000000a0000004489b7f0000000'),
    ('maingamerule_ec_f0', 0x144de814c, 20, 'c787ec0000000a0000004489b7f0000000c787f4'),
    ('soul_snapshot_struct_reads', 0x144d209e6, 73, '488d91c80200008b81b0020000f30f1081c00200008945c78b81b40200008945cb8b81b80200008945cf8b81bc020000488d4ddff30f1145d7660f6f0569a1c0018945d3660f7f4507'),
]
XREFS = [
    ('BuildRankThresholds_-0.5f', 0x144dcfc3c, 8, 4, 'rip', 0x146926430, True, 'f30f100dec67b501'),
    ('BuildRankThresholds_0.02f', 0x144dcfc57, 8, 4, 'rip', 0x146a81350, True, 'f30f5915f116cb01'),
    ('RankAlcoholFromThreshold_-0.5f', 0x144df1890, 8, 4, 'rip', 0x146926430, True, 'f30f1015984bb301'),
    ('GetEffectiveTrickRank_-0.5f', 0x144dce7b0, 8, 4, 'rip', 0x146926430, True, 'f30f101d787cb501'),
    ('ApplyCoinGainedMultiplier_1.0f_a', 0x144deb63f, 8, 4, 'rip', 0x146926338, True, 'f30f103df1acb301'),
    ('ApplyCoinGainedMultiplier_1.0f_b', 0x144deb662, 8, 4, 'rip', 0x146926338, True, 'f30f1035ceacb301'),
    ('ApplyCoinGainedMultiplier_intmax', 0x144deb69d, 8, 4, 'rip', 0x14695a190, True, 'f20f5d0debeab601'),
    ('CalcVictoryCoinReward_intmax', 0x144ded3af, 8, 4, 'rip', 0x14695a190, True, 'f20f5d15d9cdb601'),
    ('CalcDrinkDeckBonus_1.5', 0x144ded118, 8, 4, 'rip', 0x1469fbcd0, True, 'f20f5905b0ebc001'),
    ('CalcDrinkDeckBonus_intmax', 0x144ded1de, 8, 4, 'rip', 0x14695a190, True, 'f20f5d0daacfb601'),
    ('GetEffectiveTrickRequiredAlcohol_1.0f', 0x144dce939, 8, 4, 'rip', 0x146926338, True, 'f30f1035f779b501'),
    ('GetEffectiveTrickRequiredAlcohol_-0.5f', 0x144dce94f, 8, 4, 'rip', 0x146926430, True, 'f30f100dd97ab501'),
    ('UI_A_1.0f', 0x144e63c90, 8, 4, 'rip', 0x146926338, True, 'f30f1035a026ac01'),
    ('UI_A_-0.5f', 0x144e63ca6, 8, 4, 'rip', 0x146926430, True, 'f30f100d8227ac01'),
    ('UI_B_1.0f', 0x144e8017c, 8, 4, 'rip', 0x146926338, True, 'f30f1035b461aa01'),
    ('UI_B_-0.5f', 0x144e80192, 8, 4, 'rip', 0x146926430, True, 'f30f100d9662aa01'),
    ('RankAdjustmentHelper_xmmconst', 0x144dceb02, 8, 4, 'rip', 0x14692ab90, True, '660f6f0586c0b501'),
    ('CalcVictoryCoinReward_tail_jmp_ApplyCoin', 0x144ded3df, 5, 1, 'rel', 0x144deb5f0, True, 'e90ce2ffff'),
    ('GameLevel_reg_lea_thunk', 0x144d0c15f, 7, 3, 'rel', 0x144d0e230, True, '488d05ca200000'),
    ('GameLevel_thunk_jne_ctor', 0x144d0e236, 6, 2, 'rel', 0x144de6870, True, '0f8534860d00'),
    ('SkillItem_thunk_jmp_ctor', 0x144d1024e, 5, 1, 'rel', 0x144d11e70, True, 'e91d1c0000'),
    ('SkillItem_reg_lea_thunk', 0x144cff48f, 7, 3, 'rel', 0x144d10240, True, '488d05aa0d0100'),
    ('MainGameSubsystem_thunk_jmp_ctor', 0x144d0f26e, 5, 1, 'rel', 0x144d10d50, True, 'e9dd1a0000'),
    ('GetEffectiveTrickRank_call_progressclass', 0x144dce689, 5, 1, 'rel', 0x144cfba40, True, 'e8b2d3f2ff'),
    ('GetEffectiveTrickRank_call_famclass', 0x144dce6e4, 5, 1, 'rel', 0x144cfc2d0, True, 'e8e7dbf2ff'),
    ('GetEffectiveTrickRank_call_maplookup', 0x144dce6c0, 5, 1, 'rel', 0x142f072e0, True, 'e81b8c13fe'),
    ('GetEffectiveTrickRank_call_getskillrank', 0x144dce6d1, 5, 1, 'rel', 0x144e0b7f0, True, 'e81ad10300'),
    ('GetEffectiveTrickRank_call_mainlookup', 0x144dce717, 5, 1, 'rel', 0x144d49b10, True, 'e8f4b3f7ff'),
    ('GetEffectiveTrickRank_call_adjhelper', 0x144dce76e, 5, 1, 'rel', 0x144dce9d0, True, 'e85d020000'),
    ('GetEffectiveTrickRank_call_buildthresholds', 0x144dce792, 5, 1, 'rel', 0x144dcfc10, True, 'e879140000'),
    ('GetEffectiveTrickRequiredAlcohol_call_rank', 0x144dce8a2, 5, 1, 'rel', 0x144dce5f0, True, 'e849fdffff'),
    ('GetEffectiveTrickRequiredAlcohol_call_mainlookup', 0x144dce8c8, 5, 1, 'rel', 0x144d49b10, True, 'e843b2f7ff'),
    ('GetEffectiveTrickRequiredAlcohol_call_thresholds_a', 0x144dce8fc, 5, 1, 'rel', 0x144dcfc10, True, 'e80f130000'),
    ('GetEffectiveTrickRequiredAlcohol_call_thresholds_b', 0x144dce91f, 5, 1, 'rel', 0x144dcfc10, True, 'e8ec120000'),
    ('GetEffectiveTrickRequiredAlcohol_call_adjhelper', 0x144dce94a, 5, 1, 'rel', 0x144dce9d0, True, 'e881000000'),
    ('RankAdjustmentHelper_call_ispctormode', 0x144dcea1d, 5, 1, 'rel', 0x144dd0190, True, 'e86e170000'),
    ('RankAdjustmentHelper_call_isfamskill', 0x144dcea2d, 5, 1, 'rel', 0x144dce5b0, True, 'e87efbffff'),
    ('RankAdjustmentHelper_call_soulclass', 0x144dcea61, 5, 1, 'rel', 0x144cff6e0, True, 'e87a0cf3ff'),
    ('RankAdjustmentHelper_call_maplookup', 0x144dceac3, 5, 1, 'rel', 0x142f072e0, True, 'e8188813fe'),
    ('IsFamSkillItemAsset_call_famclass', 0x144dce5bb, 5, 1, 'rel', 0x144cfc2d0, True, 'e810ddf2ff'),
    ('UI_A_call_maxalcohol', 0x144e63bca, 5, 1, 'rel', 0x144e0a180, True, 'e8b165faff'),
    ('UI_A_call_thresholds', 0x144e63bdf, 5, 1, 'rel', 0x144dcfc10, True, 'e82cc0f6ff'),
    ('UI_A_call_adjhelper', 0x144e63ca1, 5, 1, 'rel', 0x144dce9d0, True, 'e82aadf6ff'),
    ('UI_B_call_maxalcohol', 0x144e800c2, 5, 1, 'rel', 0x144e0a180, True, 'e8b9a0f8ff'),
    ('UI_B_call_thresholds', 0x144e800dc, 5, 1, 'rel', 0x144dcfc10, True, 'e82ffbf4ff'),
    ('UI_B_call_adjhelper', 0x144e8018d, 5, 1, 'rel', 0x144dce9d0, True, 'e83ee8f4ff'),
    ('CalcVictoryCoinReward_call_levelholder', 0x144ded319, 5, 1, 'rel', 0x144df17e0, True, 'e8c2440000'),
    ('CalcVictoryCoinReward_call_levelgetter', 0x144ded326, 5, 1, 'rel', 0x144e0a880, True, 'e855d50100'),
    ('CalcVictoryCoinReward_call_isfamoverkill', 0x144ded350, 5, 1, 'rel', 0x144df26b0, True, 'e85b530000'),
    ('CalcVictoryCoinReward_call_excess', 0x144ded367, 5, 1, 'rel', 0x144daa4d0, True, 'e864d1fbff'),
    ('IsFamOverkill_call_excess', 0x144df26f5, 5, 1, 'rel', 0x144daa4d0, True, 'e8d67dfbff'),
    ('GetSkillRankByAsset_jmp_getskillrank', 0x144e0b868, 5, 1, 'rel', 0x144e0b7f0, True, 'e983ffffff'),
    ('GetSkillRankData_thunk_jmp', 0x144dcec40, 5, 1, 'rel', 0x144dcff20, True, 'e9db120000'),
    ('ApplyCoinGainedMultiplier_finite_slot_a', 0x144deb62b, 6, 2, 'rip', 0x1468f2910, True, 'ff15df72b001'),
    ('ApplyCoinGainedMultiplier_finite_slot_b', 0x144deb652, 6, 2, 'rip', 0x1468f2910, True, 'ff15b872b001'),
    ('CalcDrinkDeckBonus_finite_slot_a', 0x144ded168, 6, 2, 'rip', 0x1468f2910, True, 'ff15a257b001'),
    ('CalcDrinkDeckBonus_finite_slot_b', 0x144ded18f, 6, 2, 'rip', 0x1468f2910, True, 'ff157b57b001'),
]

CONSTANTS = [
    ('1.0f', 0x146926338, 4, '0000803f', 'float32 1.0 fallback multiplier'),
    ('-0.5f', 0x146926430, 4, '000000bf', 'float32 -0.5 used in cvtss2si rounding'),
    ('0.02f', 0x146a81350, 4, '0ad7a33c', 'float32 0.02 percentage scale'),
    ('1.5_double', 0x1469fbcd0, 8, '000000000000f83f', 'float64 1.5 deck duplicate bonus'),
    ('intmax_double', 0x14695a190, 8, '0000c0ffffffdf41', 'float64 2147483647.0 clamp bound'),
    ('rank_adj_xmm16', 0x14692ab90, 16, '0000000080000000ffffffff00000000',
     '16-byte XMM constant loaded by RankAdjustmentHelper before calling hashed-map lookup'),
]

REFLECTION_PROPERTIES = [
    ('GameLevelDataAsset.VictoryCoinMultiplier', 0x1478efdc0, 56, 'd80b8f4701000000000000000000000005000000000010000300000000000000000000000000000000000000000000000100540000000000', 0x1478f0bd8, 'VictoryCoinMultiplier', 0x3, 0x540001),
    ('SkillItemDataAsset.HandCountDrawDecay', 0x1478edf90, 56, '28f28e4701000000000000000000000015000000000010000a00000000000000000000000000000000000000000000000100800000000000', 0x1478ef228, 'HandCountDrawDecay', 0xa, 0x800001),
    ('SkillItemDataAsset.RequiredAlcohol', 0x1478edfc8, 56, '50f28e4701000000000000000000000005000000000010000300000000000000000000000000000000000000000000000100840000000000', 0x1478ef250, 'RequiredAlcohol', 0x3, 0x840001),
    ('SkillItemDataAsset.bRequiredAlcoholIsPercentage', 0x1478ee000, 64, '60f28e4701000000000000000000000005000000000010004c00000000000000000000000000000000000000000000000100010038010000c06ace4401000000', 0x1478ef260, 'bRequiredAlcoholIsPercentage', 0x4c, 0x13800010001),
    ('SkillItemDataAsset.RankRequiredAlcohol_outer', 0x1478ee040, 56, 'c0f28e4701000000000000000000000000000000000000000300000000000000000000000000000000000000000000000100000000000000', 0x1478ef2c0, 'RankRequiredAlcohol', 0x3, 0x1),
    ('SkillItemDataAsset.RankRequiredAlcohol_element', 0x1478ee078, 56, 'c0f28e4701000000000000000000000015000000000010001600000000000000000000000000000000000000000000000100900000000000', 0x1478ef2c0, 'RankRequiredAlcohol', 0x16, 0x900001),
    ('SkillItemDataAsset.RankRequiredAlcoholMode', 0x1478ee150, 56, '88f38e4701000000000000000000000015000000000010001e00000000000000000000000000000000000000000000000100a00000000000', 0x1478ef388, 'RankRequiredAlcoholMode', 0x1e, 0xa00001),
    ('SkillItemDataAsset.SkillItemID', 0x1478edd30, 56, '60aa864701000000000000000000000005000000000110000300000000000000000000000000000000000000000000000100340000000000', 0x14786aa60, 'SkillItemID', 0x3, 0x340001),
]

REFLECTION_NOTES = {
    'GameLevelDataAsset.VictoryCoinMultiplier': 'q30>>16 & 0xffff = 0x54; ctor write at 0x144de68b6 and CalcVictoryCoinReward read at 0x144ded330 confirm runtime offset +0x54.',
    'SkillItemDataAsset.HandCountDrawDecay': 'q30>>16 & 0xffff = 0x80; ctor qword write at 0x144d11ecd sets f32 +0x80=1.0f and int32 +0x84=0.',
    'SkillItemDataAsset.RequiredAlcohol': 'q30>>16 & 0xffff = 0x84; ctor qword write at 0x144d11ecd sets +0x84 int32 default 0; BuildRankThresholds reads [param+0x84].',
    'SkillItemDataAsset.bRequiredAlcoholIsPercentage': 'ANOMALY: packed q30=0x0000013800010001 is not a plain offset<<16|type word; +0x38 holds function pointer 0x144ce6ac0. Runtime byte offset +0x88 is separately confirmed by ctor write 40 88 bb 88 00 00 00 at 0x144d11ee9 and reads at 0x144dcfc2f / 0x144dd0199.',
    'SkillItemDataAsset.RankRequiredAlcohol_outer': 'Outer TArray wrapper property: q30=0x1 and derived offset=0 are not the runtime array offset; inner element property at 0x1478ee078 carries offset +0x90 (TArray data) / +0x98 (count) via ctor zeroing and +0x98 count read at 0x144dcfc17.',
    'SkillItemDataAsset.RankRequiredAlcohol_element': 'Inner element property for TArray<int32> RankRequiredAlcohol: q30>>16 & 0xffff = 0x90; count stored at +0x98 (confirmed BuildRankThresholds read [rcx+0x98] at 0x144dcfc17).',
    'SkillItemDataAsset.RankRequiredAlcoholMode': 'q30>>16 & 0xffff = 0xa0; ctor stores dword 0x00000100 at +0xa0 (mode byte 0=Fixed, +0xa1=1); BuildRankThresholds/IsPctOrOffsetMode compare byte [param+0xa0] == 1.',
    'SkillItemDataAsset.SkillItemID': 'q30>>16 & 0xffff = 0x34; GetSkillRankByAsset loads key dword [rdx+0x34] at 0x144e0b865.',
}

CLASS_RECORDS = [
    ('BCS_GameLevelDataAsset', 0x1478f2b48, 'f0c0d04401000000b82b8f470100000080e2af4801000000000000000000000000000000000000003844ca4601000000', 0x144d0c0f0, 0x148afe280, 'BCS_GameLevelDataAsset', 0x72),
    ('BCS_SkillItemDataAsset', 0x1478f0520, '20f4cf4401000000f0058f4701000000d8e1af4801000000000000000000000028148f47010000000000000000000000', 0x144cff420, 0x148afe1d8, 'BCS_SkillItemDataAsset', 0xd2),
    ('BCS_FamSkillItemDataAsset', 0x1478db4c0, 'd0c2cf440100000040b58d470100000038dcaf48010000000000000000000000a8329746010000000000000000000000', 0x144cfc2d0, 0x148afdc38, 'BCS_FamSkillItemDataAsset', 0x82),
    ('BCS_PlayerProgressSubsystem', 0x1478fbeb0, '40bacf4401000000d0be8f470100000018e4af4801000000000000000000000055004200430053005f0050006c006100', 0x144cfba40, 0x148afe418, 'BCS_PlayerProgressSubsystem', 0x22),
    ('BCS_SoulSubsystem', 0x1478fbce0, 'e0f6cf4401000000c0bd8f470100000048e4af4801000000000000000000000030add0440100000080bd8f4701000000', 0x144cff6e0, 0x148afe448, 'BCS_SoulSubsystem', 0xe2),
    ('BCS_MainGameSubsystem', 0x1478eae10, 'e01bd0440100000040ae8e470100000080dfaf48010000000000000000000000537472656e6774685363616c65000000', 0x144d01be0, 0x148afdf80, 'BCS_MainGameSubsystem', 0x32),
    ('EBCS_RankRequiredAlcoholMode', 0x1478f02a0, '0059d04401000000e89d8e470100000068dfaf4801000000000000000000000070118f47010000000000000000000000', 0x144d05900, 0x148afdf68, 'EBCS_RankRequiredAlcoholMode', None),
]

ENUM_STRINGS = [
    (0x1478e9cc0, 'EBCS_RankRequiredAlcoholMode::Fixed', 'enum_entry_full_fixed'),
    (0x1478e9ce8, 'EBCS_RankRequiredAlcoholMode::OffsetFromAlcoholMax', 'enum_entry_full_offset'),
    (0x1478e9d80, 'EBCS_RankRequiredAlcoholMode', 'enum_short_name'),
]

ENUM_ENTRIES = [
    ('EBCS_RankRequiredAlcoholMode::Fixed', 0x1478e9c88, 0x1478e9c90, 0),
    ('EBCS_RankRequiredAlcoholMode::OffsetFromAlcoholMax', 0x1478e9c98, 0x1478e9ca0, 1),
]


def _json_bytes(obj):
    return (json.dumps(obj, sort_keys=True, indent=2, ensure_ascii=False) + "\n").encode("utf-8")


def _write_json(path, obj):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    raw = _json_bytes(obj)
    with open(path, "wb") as f:
        f.write(raw)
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
        "schema": "p07_agent14_exe_verify/v1",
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
        return result
    try:
        pe = PEImage(data)
    except Exception as exc:  # pragma: no cover - defensive path
        check("hash", "pe32plus_parse", False, error=str(exc))
        result["status"] = "FAIL"
        result["categories"] = {"hash": {"passed": 0, "failed": len(checks)}}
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
              derived_field_offset_va=derived_offset,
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

    for va, expected_text, role in ENUM_STRINGS:
        actual_text = pe.cstring(va)
        check("enum_strings", role, actual_text == expected_text,
              va="0x%x" % va, expected=expected_text, actual=actual_text)

    for entry_name, name_ptr_va, value_va, expected_value in ENUM_ENTRIES:
        actual_ptr = _qword(pe, name_ptr_va)
        actual_text = pe.cstring(actual_ptr)
        actual_value = _qword(pe, value_va)
        ok = actual_text == entry_name and actual_value == expected_value
        check("enum_entries", "%s_value_%d" % (entry_name, expected_value), ok,
              name_ptr_va="0x%x" % name_ptr_va,
              resolved_name_va="0x%x" % actual_ptr,
              expected_name=entry_name, actual_name=actual_text,
              value_va="0x%x" % value_va,
              expected_value=expected_value, actual_value=actual_value)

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
        "enum_strings": len(ENUM_STRINGS),
        "enum_entries": len(ENUM_ENTRIES),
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

    gl_path = data_root / "game_levels.json"
    sk_path = data_root / "skill_items.json"
    rule_path = data_root / "main_game_rule.json"
    gl_raw = gl_path.read_bytes()
    sk_raw = sk_path.read_bytes()
    rule_raw = rule_path.read_bytes()
    gl = json.loads(gl_raw.decode("utf-8"))
    sk = json.loads(sk_raw.decode("utf-8"))
    rule = json.loads(rule_raw.decode("utf-8"))

    gl_assets = []
    for a in gl["assets"]:
        p = a.get("properties", {})
        gl_assets.append({
            "name": a["name"],
            "level_index": p.get("LevelIndex"),
            "reroll_cost_base": p.get("RerollCostBase"),
            "has_victory_coin_multiplier_key": "VictoryCoinMultiplier" in p,
            "serialized_property_keys": sorted(p.keys()),
        })
    gl_names_expected = ["DA_GameLevel_0%d" % i for i in range(1, 6)]
    gl_expected_index = {
        "DA_GameLevel_01": None,
        "DA_GameLevel_02": 2,
        "DA_GameLevel_03": 3,
        "DA_GameLevel_04": 4,
        "DA_GameLevel_05": 5,
    }
    gl_expected_reroll = {
        "DA_GameLevel_01": None,
        "DA_GameLevel_02": 20,
        "DA_GameLevel_03": 30,
        "DA_GameLevel_04": 40,
        "DA_GameLevel_05": 50,
    }
    actual_level_index = {a["name"]: a["level_index"] for a in gl_assets}
    actual_reroll = {a["name"]: a["reroll_cost_base"] for a in gl_assets}
    check("game_levels_asset_count_5", len(gl_assets) == 5)
    check("game_levels_names", [a["name"] for a in gl_assets] == gl_names_expected)
    check("game_levels_no_serialized_victory_coin_multiplier",
          sum(1 for a in gl_assets if a["has_victory_coin_multiplier_key"]) == 0)
    check("game_levels_level_index_values", actual_level_index == gl_expected_index,
          expected=gl_expected_index, actual=actual_level_index)
    check("game_levels_reroll_cost_values", actual_reroll == gl_expected_reroll,
          expected=gl_expected_reroll, actual=actual_reroll)
    lvl1 = next(a for a in gl_assets if a["name"] == "DA_GameLevel_01")
    check("game_level_01_uses_cdo_defaults",
          lvl1["level_index"] is None and lvl1["reroll_cost_base"] is None)

    sk_assets = []
    for a in sk["assets"]:
        p = a.get("properties", {})
        mode_serialized = p.get("RankRequiredAlcoholMode")
        mode_byte = 1 if mode_serialized == "EBCS_RankRequiredAlcoholMode::OffsetFromAlcoholMax" else 0
        sk_assets.append({
            "name": a["name"],
            "skill_item_id": p.get("SkillItemID"),
            "required_alcohol_present": "RequiredAlcohol" in p,
            "required_alcohol_serialized": p.get("RequiredAlcohol"),
            "required_alcohol_effective_cdo_default": p.get("RequiredAlcohol", 0),
            "b_required_alcohol_is_percentage_present": "bRequiredAlcoholIsPercentage" in p,
            "rank_required_alcohol_present": "RankRequiredAlcohol" in p,
            "rank_required_alcohol": list(p.get("RankRequiredAlcohol", [])),
            "rank_required_alcohol_mode_serialized": mode_serialized,
            "rank_required_alcohol_mode_effective": "OffsetFromAlcoholMax" if mode_byte else "Fixed",
            "mode_byte": mode_byte,
        })
    sk_names = [a["name"] for a in sk_assets]
    check("skill_items_asset_count_21", len(sk_assets) == 21)
    check("skill_items_names", sk_names == SHIPPED_SKILL_NAMES)
    arrays = {a["name"]: a["rank_required_alcohol"] for a in sk_assets
              if a["rank_required_alcohol_present"]}
    check("skill_items_rank_array_count_10", len(arrays) == 10)
    check("skill_items_rank_array_values", arrays == EXPECTED_RANK_ARRAYS,
          expected=EXPECTED_RANK_ARRAYS, actual=arrays)
    check("skill_items_percentage_serialized_count_0",
          sum(1 for a in sk_assets if a["b_required_alcohol_is_percentage_present"]) == 0)
    scalar_present = {a["name"]: a["required_alcohol_serialized"]
                      for a in sk_assets if a["required_alcohol_present"]}
    check("skill_items_required_alcohol_serialized_values",
          scalar_present == EXPECTED_REQUIRED_ALCOHOL_SERIALIZED,
          expected=EXPECTED_REQUIRED_ALCOHOL_SERIALIZED, actual=scalar_present)
    offset_assets = [a["name"] for a in sk_assets if a["mode_byte"] == 1]
    check("skill_items_only_v2_0009_offset_mode", offset_assets == ["DA_SkillItemV2_0009"])
    v9 = next(a for a in sk_assets if a["name"] == "DA_SkillItemV2_0009")
    check("skill_item_v2_0009_scalar_and_pct_are_cdo_defaults",
          not v9["required_alcohol_present"]
          and not v9["b_required_alcohol_is_percentage_present"]
          and v9["required_alcohol_effective_cdo_default"] == 0
          and v9["mode_byte"] == 1)

    rule_assets = {a["name"]: a.get("properties", {}) for a in rule.get("assets", [])}
    rule_props = rule_assets.get("DA_MainGameRule", {})
    check("main_game_rule_has_asset_and_initial_alcohol_14",
          len(rule_assets) == 1 and rule_props.get("InitialAlcoholMax") == 14,
          assets=list(rule_assets.keys()),
          initial_alcohol_max=rule_props.get("InitialAlcoholMax"))

    audit = {
        "schema": "p07_agent14_data_audit/v1",
        "data_root": "analysis/gameplay/extracted/data",
        "files": {
            "game_levels.json": {
                "sha256": hashlib.sha256(gl_raw).hexdigest(),
                "asset_count": len(gl_assets),
                "victory_coin_multiplier_serialized_count": 0,
                "assets": gl_assets,
            },
            "skill_items.json": {
                "sha256": hashlib.sha256(sk_raw).hexdigest(),
                "asset_count": len(sk_assets),
                "rank_required_alcohol_asset_count": len(arrays),
                "b_required_alcohol_is_percentage_serialized_count": 0,
                "required_alcohol_serialized_count": len(scalar_present),
                "assets": sk_assets,
            },
            "main_game_rule.json": {
                "sha256": hashlib.sha256(rule_raw).hexdigest(),
                "asset_count": len(rule_assets),
                "initial_alcohol_max": rule_props.get("InitialAlcoholMax"),
            },
        },
        "checks": checks,
        "counts": {
            "total": len(checks),
            "passed": sum(1 for c in checks if c["pass"]),
            "failed": sum(1 for c in checks if not c["pass"]),
        },
        "notes": [
            "No DA_GameLevel asset serializes VictoryCoinMultiplier; all five use the "
            "GameLevelDataAsset constructor default 2 at field offset +0x54 (VA 0x144de68b6).",
            "No DA_SkillItem asset serializes bRequiredAlcoholIsPercentage; the bool defaults "
            "to 0 at byte +0x88 (ctor write VA 0x144d11ee9).",
            "DA_SkillItemV2_0009 omits RequiredAlcohol: its scalar at +0x84 defaults to 0, but "
            "RankRequiredAlcoholMode=OffsetFromAlcoholMax (byte +0xa0=1) selects the array branch.",
        ],
    }
    return audit


# ---------------------------------------------------------------------------
# Pure-Python reference models (literal transcription of the disassembly)
# ---------------------------------------------------------------------------

def f32(x):
    return struct.unpack("<f", struct.pack("<f", x))[0]


def s32(x):
    x &= 0xFFFFFFFF
    return x - 0x100000000 if x & 0x80000000 else x


def s64(x):
    x &= 0xFFFFFFFFFFFFFFFF
    return x - 0x10000000000000000 if x & 0x8000000000000000 else x


def _num(v):
    if isinstance(v, str):
        k = v.lower()
        if k == "nan":
            return float("nan")
        if k in ("inf", "+inf"):
            return float("inf")
        if k == "-inf":
            return float("-inf")
        raise ValueError("bad float marker: %r" % (v,))
    return float(v)


def valid_multiplier(v):
    """valid(f32) && >=0 else 1.0f, matching _finite check + comiss/jae."""
    x = f32(_num(v))
    if math.isnan(x) or math.isinf(x) or x < 0.0:
        return 1.0
    return float(x)


def apply_coin_gained_multiplier(amount, gain_mult, fam_mult):
    """0x144deb5f0 ApplyCoinGainedMultiplier(this, edx=amount)."""
    amount = s32(amount)
    if amount <= 0:
        return amount
    x = valid_multiplier(gain_mult)
    y = valid_multiplier(fam_mult)
    val = math.floor((float(amount) * x) * y)
    if val < 0.0:
        val = 0.0
    if val > float(INT_MAX):
        val = float(INT_MAX)
    return int(val)


def rank_req_value(thr, scale, base, adj):
    """Shared threshold-to-required-alcohol formula.

    Used in GetEffectiveTrickRank (0x144dce7df..0x144dce80a),
    GetEffectiveTrickRequiredAlcohol (0x144dce978..0x144dce9a7) and
    RankAlcoholFromThreshold (0x144df1890):
      xmm0 = f32(scale+scale)
      xmm2 = f32(f32(thr) * xmm0)
      xmm1 = f32(-0.5f - xmm2)
      eax  = cvtss2si(xmm1)      ; MXCSR round-to-nearest-even
      eax  = sar(eax, 1)
      ecx  = base - eax
      if adj != 0: ecx = max(0, ecx + adj)
    """
    scale = f32(scale)
    xmm0 = f32(scale + scale)
    xmm2 = f32(f32(float(s32(thr))) * xmm0)
    xmm1 = f32(f32(-0.5) - xmm2)
    eax = round(xmm1) >> 1
    ecx = s32(s32(base) - eax)
    adj = s32(adj)
    if adj != 0:
        eax = s32(ecx + adj)
        return 0 if eax < 0 else eax
    return ecx


def build_rank_thresholds(param, max_alcohol):
    """0x144dcfc10 BuildRankThresholds(param rcx, out int32[4] rdx, maxAlcohol r8d)."""
    arr = list(param.get("rank_required_alcohol") or [])
    count = len(arr)
    max_alcohol = s32(max_alcohol)
    if count == 0:
        base = s32(param.get("required_alcohol", 0))
        if not bool(param.get("is_percentage", False)):
            return [base, base, base, base]
        if max_alcohol <= 0:
            return [0, 0, 0, 0]
        x = f32(f32(f32(float(max_alcohol)) * f32(0.02)) * f32(float(base)))
        y = f32(f32(-0.5) - x)
        v = -(round(y) >> 1)
        return [v, v, v, v]
    offset_mode = (int(param.get("mode", 0)) & 0xFF) == 1

    def raw_val(idx):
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


def is_pct_or_offset_mode(param):
    """0x144dd0190 IsPctOrOffsetMode(param): count==0 ? byte[+0x88] : byte[+0xa0]==1."""
    arr = param.get("rank_required_alcohol") or []
    if len(arr) == 0:
        return 1 if bool(param.get("is_percentage", False)) else 0
    return 1 if (int(param.get("mode", 0)) & 0xFF) == 1 else 0


def get_skill_rank(progress_map, key):
    """0x144e0b7f0 GetSkillRank(progress rcx, key edx): TMap lookup, miss -> 0."""
    if not progress_map:
        return 0
    return s32(progress_map.get(s32(key), 0))


def get_skill_rank_by_asset(param, progress_map):
    """0x144e0b860 GetSkillRankByAsset(progress, param): null param -> 0 else key=[param+0x34]."""
    if param is None:
        return 0
    return get_skill_rank(progress_map, param.get("skill_item_id", 0))


def rank_adjustment_helper(this_present, param, owner_present, owner_228_present,
                           soul_subsystem_present, soul_field_2bc, is_fam_skill):
    """0x144dce9d0 RankAdjustmentHelper(this rcx, param rdx).

    Guarded soul-subsystem value: returns int32 [soul+0x2bc] unchanged when
    this/param nonnull, IsPctOrOffsetMode==0, IsFamSkillItemAsset==0,
    owner=[vtable+0x170] nonnull, [owner+0x228] nonnull, and the
    BCS_SoulSubsystem lookup succeeds; otherwise 0.
    """
    if not this_present or param is None:
        return 0
    if is_pct_or_offset_mode(param) != 0:
        return 0
    if is_fam_skill:
        return 0
    if not owner_present or not owner_228_present:
        return 0
    if not soul_subsystem_present:
        return 0
    return s32(soul_field_2bc)


def get_effective_trick_rank(this_present, param, stored_rank, progress_present,
                             owner_present, owner_228_present, main_present,
                             player_present, status_present, current_alcohol,
                             max_alcohol, scale, base, soul_subsystem_present=False,
                             soul_field_2bc=0, is_fam_skill=False):
    """0x144dce5f0 GetEffectiveTrickRank(this rcx, param rdx)."""
    if not this_present or param is None:
        return 0
    stored = s32(stored_rank) if (owner_present and owner_228_present and progress_present) else 0
    if is_fam_skill:
        return stored
    if not owner_present:
        return stored
    if not main_present or not player_present or not status_present:
        return stored
    adj = rank_adjustment_helper(
        this_present, param, owner_present, owner_228_present,
        soul_subsystem_present, soul_field_2bc, is_fam_skill)
    thr = build_rank_thresholds(param, max_alcohol)
    r = min(3, stored)
    if r < 0:
        r = 0
    if r <= 0:
        return 0
    current = s32(current_alcohol)
    while r > 0:
        idx = min(3, r)
        req = rank_req_value(thr[idx], scale, base, adj)
        if current >= req:
            return r
        r -= 1
    return 0


def get_effective_trick_required_alcohol(this_present, param, stored_rank, progress_present,
                                         owner_present, owner_228_present, main_present,
                                         player_present, status_present, current_alcohol,
                                         max_alcohol, scale, base,
                                         soul_subsystem_present=False, soul_field_2bc=0,
                                         is_fam_skill=False):
    """0x144dce860 GetEffectiveTrickRequiredAlcohol(this rcx, param rdx)."""
    if param is None:
        return 0
    rank = get_effective_trick_rank(
        this_present, param, stored_rank, progress_present, owner_present,
        owner_228_present, main_present, player_present, status_present,
        current_alcohol, max_alcohol, scale, base, soul_subsystem_present,
        soul_field_2bc, is_fam_skill)
    main_resolved = this_present and owner_present and main_present
    live = main_resolved and player_present and status_present
    if live:
        thr = build_rank_thresholds(param, max_alcohol)
        sc, b = scale, base
    elif main_resolved:
        thr = build_rank_thresholds(param, 0)
        sc, b = scale, base
    else:
        thr = build_rank_thresholds(param, 0)
        sc, b = 1.0, 0
    adj = rank_adjustment_helper(
        this_present, param, owner_present, owner_228_present,
        soul_subsystem_present, soul_field_2bc, is_fam_skill)
    idx = min(3, s32(rank))
    if idx < 0:
        idx = 0
    return rank_req_value(thr[idx], sc, b, adj)


def get_fam_overkill_excess(current_alcohol, max_alcohol):
    """0x144daa4d0: max(0, current - max) signed 32-bit."""
    d = s32(s32(current_alcohol) - s32(max_alcohol))
    return d if d > 0 else 0


def is_fam_overkill(fam_status_present, fam_alcohol, fam_max, rule_present, margin,
                    player_present, player_status_present, guard_byte):
    """0x144df26b0 IsFamOverkill(this)."""
    excess = get_fam_overkill_excess(fam_alcohol, fam_max) if fam_status_present else 0
    threshold = max(1, s32(margin)) if rule_present else 10
    return bool(fam_status_present and player_present and player_status_present
                and excess >= threshold and not guard_byte)


def calc_victory_coin_reward(level_mult, fam_alcohol, player_alcohol, overkill, excess,
                             per_alcohol, gain_mult=1.0, fam_gain_mult=1.0):
    """0x144ded2b0 CalcVictoryCoinReward(this) -> 0x144deb5f0 tail."""
    lm = 2 if level_mult is None else s32(level_mult)
    if lm < 0:
        lm = 0
    alc_sum = s32(s32(fam_alcohol) + s32(player_alcohol))
    total = s64(lm) * s64(alc_sum)
    if overkill:
        pa = 5 if per_alcohol is None else max(0, s32(per_alcohol))
        total = s64(total + s64(pa) * s64(s32(excess)))
    val = math.floor(float(total))
    if val < 0:
        val = 0
    if val > INT_MAX:
        val = INT_MAX
    return apply_coin_gained_multiplier(int(val), gain_mult, fam_gain_mult)


def calc_drink_deck_bonus(items, gain_mult=1.0, fam_mult=1.0):
    """0x144decde0 CalcDrinkDeckBonus -> (outBonus, outSum, outSpecial, outMaxDup)."""
    total = 0
    special = 0
    counts = {}
    for it in items:
        if it is None:
            continue
        alcohol = s32(it[0])
        is_special = bool(it[1])
        total = s32(total + alcohol)
        if is_special:
            special += 1
        counts[alcohol] = counts.get(alcohol, 0) + 1
    max_dup = max(counts.values()) if counts else 0
    base = s32(total + 5 * special)
    if max_dup == 2:
        base = math.trunc(float(base) * 1.5)
    elif max_dup == 3:
        base = s32(base * 2)
    if base <= 0:
        return [0, total, special, max_dup]
    val = math.floor((float(base) * valid_multiplier(gain_mult)) * valid_multiplier(fam_mult))
    if val < 0:
        val = 0
    if val > INT_MAX:
        val = INT_MAX
    return [int(val), total, special, max_dup]


MODELS = {
    "apply_coin_gained_multiplier": apply_coin_gained_multiplier,
    "build_rank_thresholds": build_rank_thresholds,
    "is_pct_or_offset_mode": is_pct_or_offset_mode,
    "get_skill_rank": get_skill_rank,
    "get_skill_rank_by_asset": get_skill_rank_by_asset,
    "rank_adjustment_helper": rank_adjustment_helper,
    "get_effective_trick_rank": get_effective_trick_rank,
    "get_effective_trick_required_alcohol": get_effective_trick_required_alcohol,
    "get_fam_overkill_excess": get_fam_overkill_excess,
    "is_fam_overkill": is_fam_overkill,
    "calc_victory_coin_reward": calc_victory_coin_reward,
    "calc_drink_deck_bonus": calc_drink_deck_bonus,
}

SHIPPED_SKILL_NAMES = [
    "DA_SkillItemV2_0001", "DA_SkillItemV2_0002", "DA_SkillItemV2_0003",
    "DA_SkillItemV2_0004", "DA_SkillItemV2_0005", "DA_SkillItemV2_0006",
    "DA_SkillItemV2_0007", "DA_SkillItemV2_0008", "DA_SkillItemV2_0009",
    "DA_SkillItemV2_0010", "DA_SkillItemV2_0101", "DA_SkillItemV2_0102",
    "DA_SkillItemV2_0103", "DA_SkillItemV2_0104", "DA_SkillItemV2_0201",
    "DA_SkillItemV2_0202", "DA_SkillItemV2_0203", "DA_SkillItemV2_0204",
    "DA_SkillItem_0006", "DA_SkillItem_0007", "DA_SkillItem_0008",
]

EXPECTED_RANK_ARRAYS = {
    "DA_SkillItemV2_0001": [1, 13, 25, 37],
    "DA_SkillItemV2_0002": [2, 14, 26, 38],
    "DA_SkillItemV2_0003": [2, 14, 26, 38],
    "DA_SkillItemV2_0004": [10, 22, 34, 46],
    "DA_SkillItemV2_0005": [10, 22, 34, 46],
    "DA_SkillItemV2_0006": [2, 14, 26, 38],
    "DA_SkillItemV2_0007": [1, 13, 25, 37],
    "DA_SkillItemV2_0008": [2, 14, 26, 38],
    "DA_SkillItemV2_0009": [-4, -3, -2, -1],
    "DA_SkillItemV2_0010": [2, 14, 26, 38],
}

EXPECTED_REQUIRED_ALCOHOL_SERIALIZED = {
    "DA_SkillItemV2_0001": 1,
    "DA_SkillItemV2_0002": 2,
    "DA_SkillItemV2_0003": 2,
    "DA_SkillItemV2_0004": 10,
    "DA_SkillItemV2_0005": 10,
    "DA_SkillItemV2_0006": 2,
    "DA_SkillItemV2_0007": 1,
    "DA_SkillItemV2_0008": 2,
    "DA_SkillItemV2_0010": 2,
}

SHIPPED_THRESHOLDS = {
    "DA_SkillItemV2_0001": ([1, 13, 25, 37], [1, 13, 25, 37], 0),
    "DA_SkillItemV2_0002": ([2, 14, 26, 38], [2, 14, 26, 38], 0),
    "DA_SkillItemV2_0003": ([2, 14, 26, 38], [2, 14, 26, 38], 0),
    "DA_SkillItemV2_0004": ([10, 22, 34, 46], [10, 22, 34, 46], 0),
    "DA_SkillItemV2_0005": ([10, 22, 34, 46], [10, 22, 34, 46], 0),
    "DA_SkillItemV2_0006": ([2, 14, 26, 38], [2, 14, 26, 38], 0),
    "DA_SkillItemV2_0007": ([1, 13, 25, 37], [1, 13, 25, 37], 0),
    "DA_SkillItemV2_0008": ([2, 14, 26, 38], [2, 14, 26, 38], 0),
    "DA_SkillItemV2_0009": ([12, 13, 14, 15], [0, 0, 0, 0], 1),
    "DA_SkillItemV2_0010": ([2, 14, 26, 38], [2, 14, 26, 38], 0),
    "DA_SkillItemV2_0101": ([0, 0, 0, 0], [0, 0, 0, 0], 0),
    "DA_SkillItemV2_0102": ([0, 0, 0, 0], [0, 0, 0, 0], 0),
    "DA_SkillItemV2_0103": ([0, 0, 0, 0], [0, 0, 0, 0], 0),
    "DA_SkillItemV2_0104": ([0, 0, 0, 0], [0, 0, 0, 0], 0),
    "DA_SkillItemV2_0201": ([0, 0, 0, 0], [0, 0, 0, 0], 0),
    "DA_SkillItemV2_0202": ([0, 0, 0, 0], [0, 0, 0, 0], 0),
    "DA_SkillItemV2_0203": ([0, 0, 0, 0], [0, 0, 0, 0], 0),
    "DA_SkillItemV2_0204": ([0, 0, 0, 0], [0, 0, 0, 0], 0),
    "DA_SkillItem_0006": ([0, 0, 0, 0], [0, 0, 0, 0], 0),
    "DA_SkillItem_0007": ([0, 0, 0, 0], [0, 0, 0, 0], 0),
    "DA_SkillItem_0008": ([0, 0, 0, 0], [0, 0, 0, 0], 0),
}


def _norm(v):
    if isinstance(v, tuple):
        return [_norm(x) for x in v]
    if isinstance(v, list):
        return [_norm(x) for x in v]
    return v


def _shipped_param(entry):
    return {
        "skill_item_id": entry["skill_item_id"],
        "required_alcohol": entry["required_alcohol_effective_cdo_default"],
        "is_percentage": False,
        "rank_required_alcohol": list(entry["rank_required_alcohol"]),
        "mode": entry["mode_byte"],
    }


def _scalar_param(required, is_pct=False, skill_id=50):
    return {
        "skill_item_id": skill_id,
        "required_alcohol": required,
        "is_percentage": bool(is_pct),
        "rank_required_alcohol": [],
        "mode": 0,
    }


def _array_param(arr, mode=0, required=0, is_pct=False, skill_id=60):
    return {
        "skill_item_id": skill_id,
        "required_alcohol": required,
        "is_percentage": bool(is_pct),
        "rank_required_alcohol": list(arr),
        "mode": mode,
    }


def _rank_input(param=None, **over):
    d = {
        "this_present": True,
        "param": param,
        "stored_rank": 2,
        "progress_present": True,
        "owner_present": True,
        "owner_228_present": True,
        "main_present": True,
        "player_present": True,
        "status_present": True,
        "current_alcohol": 0,
        "max_alcohol": 16,
        "scale": 1.0,
        "base": 0,
        "soul_subsystem_present": False,
        "soul_field_2bc": 0,
        "is_fam_skill": False,
    }
    d.update(over)
    return d


def _adj_input(param, **over):
    d = {
        "this_present": True,
        "param": param,
        "owner_present": True,
        "owner_228_present": True,
        "soul_subsystem_present": True,
        "soul_field_2bc": 7,
        "is_fam_skill": False,
    }
    d.update(over)
    return d


def run_vectors(audit):
    skill_by_name = {a["name"]: a for a in audit["files"]["skill_items.json"]["assets"]}
    skill_params = {n: _shipped_param(a) for n, a in skill_by_name.items()}
    vectors = []

    def add(group, name, model, inp, expected, note=""):
        vectors.append({
            "id": "%s.%s" % (group, name),
            "group": group,
            "model": model,
            "input": inp,
            "expected": _norm(expected),
            "note": note,
        })

    # --- U08 consuming scoring function: CalcVictoryCoinReward -----------------
    g = "scoring"
    coin_cases = [
        ("fallback_multiplier_null_level", dict(level_mult=None, fam_alcohol=3, player_alcohol=5, overkill=False, excess=0, per_alcohol=None), 16, "levelData null -> multiplier 2"),
        ("level_cdo_multiplier_2", dict(level_mult=2, fam_alcohol=4, player_alcohol=6, overkill=False, excess=0, per_alcohol=None), 20, ""),
        ("level_override_3", dict(level_mult=3, fam_alcohol=4, player_alcohol=6, overkill=False, excess=0, per_alcohol=None), 30, ""),
        ("level_zero_plus_overkill", dict(level_mult=0, fam_alcohol=2, player_alcohol=3, overkill=True, excess=4, per_alcohol=5), 20, "overkill added after multiplier"),
        ("negative_level_multiplier_clamped_0", dict(level_mult=-5, fam_alcohol=4, player_alcohol=5, overkill=False, excess=0, per_alcohol=None), 0, ""),
        ("no_overkill_ignores_excess", dict(level_mult=2, fam_alcohol=3, player_alcohol=4, overkill=False, excess=10, per_alcohol=7), 14, ""),
        ("overkill_rule_null_fallback_5", dict(level_mult=2, fam_alcohol=2, player_alcohol=3, overkill=True, excess=3, per_alcohol=None), 25, "default 5/fam alcohol"),
        ("overkill_rule_per_negative_clamped_0", dict(level_mult=2, fam_alcohol=2, player_alcohol=3, overkill=True, excess=3, per_alcohol=-9), 10, ""),
        ("overkill_rule_per_7", dict(level_mult=2, fam_alcohol=2, player_alcohol=3, overkill=True, excess=3, per_alcohol=7), 31, ""),
        ("negative_alcohol_sum_clamped_0", dict(level_mult=2, fam_alcohol=-5, player_alcohol=2, overkill=False, excess=0, per_alcohol=None), 0, ""),
        ("negative_alcohol_plus_overkill_positive", dict(level_mult=2, fam_alcohol=-5, player_alcohol=2, overkill=True, excess=5, per_alcohol=5), 19, ""),
        ("gain_and_fam_multipliers_floor", dict(level_mult=2, fam_alcohol=3, player_alcohol=4, overkill=False, excess=0, per_alcohol=None, gain_mult=1.5, fam_gain_mult=1.5), 31, "floor(14*1.5*1.5=31.5)"),
        ("gain_nan_fallback_1_fam_2", dict(level_mult=2, fam_alcohol=3, player_alcohol=4, overkill=False, excess=0, per_alcohol=None, gain_mult="nan", fam_gain_mult=2.0), 28, ""),
        ("gain_negative_inf_fallback_1", dict(level_mult=2, fam_alcohol=3, player_alcohol=4, overkill=False, excess=0, per_alcohol=None, gain_mult=-1, fam_gain_mult="inf"), 14, ""),
        ("saturates_intmax", dict(level_mult=1000000, fam_alcohol=2, player_alcohol=3, overkill=False, excess=0, per_alcohol=None, gain_mult=1000000, fam_gain_mult=1.0), 2147483647, ""),
        ("floor_of_half", dict(level_mult=1, fam_alcohol=5, player_alcohol=0, overkill=False, excess=0, per_alcohol=None, gain_mult=0.5, fam_gain_mult=1.0), 2, "floor(2.5)"),
        ("zero_gain_multiplier", dict(level_mult=1, fam_alcohol=5, player_alcohol=0, overkill=False, excess=0, per_alcohol=None, gain_mult=0.0, fam_gain_mult=1.0), 0, ""),
        ("both_multipliers_floor", dict(level_mult=1, fam_alcohol=7, player_alcohol=0, overkill=False, excess=0, per_alcohol=None, gain_mult=1.25, fam_gain_mult=2.0), 17, "floor(17.5)"),
    ]
    for name, inp, exp, note in coin_cases:
        add(g, "calc_coin_" + name, "calc_victory_coin_reward", inp, exp, note)

    apply_cases = [
        ("zero_amount", (0, 2, 2), 0, "amount<=0 early return"),
        ("negative_amount_early_return", (-5, 2, 2), -5, "no multipliers on negative amount"),
        ("unit", (1, 1, 1), 1, ""),
        ("integer_product", (7, 1.5, 2.0), 21, ""),
        ("floor_half", (5, 0.5, 1.0), 2, "floor(2.5)"),
        ("floor_2p25", (5, 1.5, 1.5), 11, "floor(11.25)"),
        ("quarter", (1000, 0.5, 0.5), 250, ""),
        ("nan_inf_fallbacks", (100, "nan", "inf"), 100, ""),
        ("negative_fallbacks", (100, -3, -4), 100, ""),
        ("zero_gain", (100, 0.0, 2.0), 0, ""),
        ("saturates_intmax", (100, 1000000000.0, 1000000000.0), 2147483647, ""),
        ("floor_below_one_is_zero", (3, 0.5, 0.5), 0, "floor(0.75)"),
        ("negative_one_early_return", (-1, 3, 3), -1, ""),
    ]
    for name, args, exp, note in apply_cases:
        add(g, "apply_coin_" + name, "apply_coin_gained_multiplier",
            {"amount": args[0], "gain_mult": args[1], "fam_mult": args[2]}, exp, note)

    excess_cases = [
        ("negative_excess_clamps_0", 10, 12, 0),
        ("positive_excess_3", 15, 12, 3),
        ("equal_excess_0", 12, 12, 0),
        ("negative_max_alcohol", 20, -5, 25),
        ("both_negative_signed_sub", -5, -10, 5),
    ]
    for name, cur, mx, exp in excess_cases:
        add(g, "overkill_excess_" + name, "get_fam_overkill_excess",
            {"current_alcohol": cur, "max_alcohol": mx}, exp)

    overkill_cases = [
        ("no_fam_status", dict(fam_status_present=False, fam_alcohol=20, fam_max=0, rule_present=True, margin=5, player_present=True, player_status_present=True, guard_byte=False), False),
        ("no_rule_default_10_below", dict(fam_status_present=True, fam_alcohol=14, fam_max=10, rule_present=False, margin=0, player_present=True, player_status_present=True, guard_byte=False), False),
        ("no_rule_default_10_below_9", dict(fam_status_present=True, fam_alcohol=19, fam_max=10, rule_present=False, margin=0, player_present=True, player_status_present=True, guard_byte=False), False),
        ("no_rule_default_10_equal", dict(fam_status_present=True, fam_alcohol=20, fam_max=10, rule_present=False, margin=0, player_present=True, player_status_present=True, guard_byte=False), True),
        ("rule_margin_5_equal", dict(fam_status_present=True, fam_alcohol=15, fam_max=10, rule_present=True, margin=5, player_present=True, player_status_present=True, guard_byte=False), True),
        ("rule_margin_0_clamped_1_equal", dict(fam_status_present=True, fam_alcohol=11, fam_max=10, rule_present=True, margin=0, player_present=True, player_status_present=True, guard_byte=False), True),
        ("rule_margin_0_clamped_1_below", dict(fam_status_present=True, fam_alcohol=10, fam_max=10, rule_present=True, margin=0, player_present=True, player_status_present=True, guard_byte=False), False),
        ("rule_margin_negative_clamped_1", dict(fam_status_present=True, fam_alcohol=11, fam_max=10, rule_present=True, margin=-7, player_present=True, player_status_present=True, guard_byte=False), True),
        ("guard_byte_blocks", dict(fam_status_present=True, fam_alcohol=20, fam_max=10, rule_present=False, margin=0, player_present=True, player_status_present=True, guard_byte=True), False),
        ("no_player", dict(fam_status_present=True, fam_alcohol=20, fam_max=10, rule_present=False, margin=0, player_present=False, player_status_present=True, guard_byte=False), False),
        ("no_player_status", dict(fam_status_present=True, fam_alcohol=20, fam_max=10, rule_present=False, margin=0, player_present=True, player_status_present=False, guard_byte=False), False),
        ("all_present_overkill", dict(fam_status_present=True, fam_alcohol=20, fam_max=10, rule_present=False, margin=0, player_present=True, player_status_present=True, guard_byte=False), True),
    ]
    for name, inp, exp in overkill_cases:
        add(g, "is_fam_overkill_" + name, "is_fam_overkill", inp, exp)

    deck_cases = [
        ("empty", [], 1, 1, [0, 0, 0, 0]),
        ("single", [[5, False]], 1, 1, [5, 5, 0, 1]),
        ("special_mix", [[3, True], [4, False]], 1, 1, [12, 7, 1, 1]),
        ("null_element_skipped", [[5, False], None, [3, False]], 1, 1, [8, 8, 0, 1]),
        ("all_null", [None, None], 1, 1, [0, 0, 0, 0]),
        ("duplicate_pair_x1p5", [[5, False], [5, False]], 1, 1, [15, 10, 0, 2]),
        ("duplicate_pair_odd_trunc", [[2, False], [2, False], [1, False]], 1, 1, [7, 5, 0, 2]),
        ("duplicate_triple_x2", [[5, False], [5, False], [5, False]], 1, 1, [30, 15, 0, 3]),
        ("duplicate_quad_no_bonus", [[5, False], [5, False], [5, False], [5, False]], 1, 1, [20, 20, 0, 4]),
        ("two_pairs_maxdup2", [[2, False], [2, False], [3, False], [3, False]], 1, 1, [15, 10, 0, 2]),
        ("pair_both_special", [[5, True], [5, True]], 1, 1, [30, 10, 2, 2]),
        ("triple_special", [[4, True], [4, True], [4, True]], 1, 1, [54, 12, 3, 3]),
        ("negative_base_clamped", [[-10, False]], 1, 1, [0, -10, 0, 1]),
        ("negative_mix_clamped", [[-5, False], [-6, False]], 1, 1, [0, -11, 0, 1]),
        ("gain_half_floor", [[2, False], [2, False], [1, False]], 0.5, 1.0, [3, 5, 0, 2]),
        ("gain_1p5_both", [[4, False], [4, False]], 1.5, 1.5, [27, 8, 0, 2]),
        ("negative_nan_fallbacks", [[3, False], [4, False]], -2, "nan", [7, 7, 0, 1]),
        ("zero_gain", [[3, False], [4, False]], 0.0, 1.0, [0, 7, 0, 1]),
        ("saturates_intmax", [[100, False], [100, False]], 1000000000.0, 1.0, [2147483647, 200, 0, 2]),
        ("special_duplicate_pair", [[3, True], [3, True], [2, True]], 1, 1, [34, 8, 3, 2]),
    ]
    for name, items, gm, fm, exp in deck_cases:
        add(g, "calc_deck_" + name, "calc_drink_deck_bonus",
            {"items": items, "gain_mult": gm, "fam_mult": fm}, exp)

    # --- U19 BuildRankThresholds / mode helpers --------------------------------
    g = "rank_thresholds"
    for name in SHIPPED_SKILL_NAMES:
        p = skill_params[name]
        thr16, thr0, mode = SHIPPED_THRESHOLDS[name]
        add(g, "shipped_%s_max16" % name, "build_rank_thresholds",
            {"param": p, "max_alcohol": 16}, thr16, "shipped skill data, maxAlcohol 16")
        add(g, "shipped_%s_max0" % name, "build_rank_thresholds",
            {"param": p, "max_alcohol": 0}, thr0, "shipped skill data, maxAlcohol 0")
        add("rank_mode", "shipped_%s" % name, "is_pct_or_offset_mode",
            {"param": p}, mode, "shipped skill data")

    scalar_cases = [
        ("fixed_7_max16", 7, False, 16, [7, 7, 7, 7]),
        ("fixed_7_max0", 7, False, 0, [7, 7, 7, 7]),
        ("fixed_negative_noclamp", -5, False, 16, [-5, -5, -5, -5]),
        ("pct_2_max0", 2, True, 0, [0, 0, 0, 0]),
        ("pct_2_maxneg", 2, True, -10, [0, 0, 0, 0]),
        ("pct_2_max16", 2, True, 16, [1, 1, 1, 1]),
        ("pct_2_max100", 2, True, 100, [2, 2, 2, 2]),
        ("pct_50_max100", 50, True, 100, [50, 50, 50, 50]),
        ("pct_1_max100_tie", 1, True, 100, [1, 1, 1, 1], "literal -0.5-X / neven / sar / neg"),
        ("pct_10_max16", 10, True, 16, [2, 2, 2, 2]),
        ("pct_50_max16", 50, True, 16, [8, 8, 8, 8]),
        ("pct_50_max10", 50, True, 10, [5, 5, 5, 5]),
        ("pct_negative_base", -3, True, 50, [-1, -1, -1, -1], "percentage branch does not clamp negative result"),
    ]
    for item in scalar_cases:
        name, required, is_pct, mx, exp = item[:5]
        note = item[5] if len(item) > 5 else ""
        add(g, "scalar_%s" % name, "build_rank_thresholds",
            {"param": _scalar_param(required, is_pct, 50), "max_alcohol": mx}, exp, note)

    array_cases = [
        ("count1_fixed", [6], 0, 16, False, [6, 6, 6, 6]),
        ("count2_fixed", [7, 9], 0, 16, False, [7, 9, 9, 9]),
        ("count5_uses_first4_cumulative", [1, 2, 3, 4, 5], 0, 16, False, [1, 2, 3, 4]),
        ("cumulative_max_mixed", [-5, 4, -1, 8], 0, 16, False, [0, 4, 4, 8]),
        ("cumulative_positive", [5, 2, 3, 1], 0, 16, False, [5, 5, 5, 5]),
        ("negative_fixed_clamped", [-5, -2, -3, -4], 0, 16, False, [0, 0, 0, 0]),
        ("offset_mixed_max10", [-5, -3, 2, 4], 1, 10, False, [5, 7, 12, 14]),
        ("offset_shipped_shape_max16", [-4, -3, -2, -1], 1, 16, False, [12, 13, 14, 15]),
        ("offset_max0_all_zero", [-4, -3, -2, -1], 1, 0, False, [0, 0, 0, 0]),
        ("offset_maxneg_all_zero", [-4, -3, -2, -1], 1, -5, False, [0, 0, 0, 0]),
        ("offset_clamp_then_cumulative", [-10, 5, -20, 8], 1, 7, False, [0, 12, 12, 15]),
        ("offset_single_negative_clamped", [-4], 1, 2, False, [0, 0, 0, 0]),
        ("mode_2_is_fixed", [5, 6, 7, 8], 2, 16, False, [5, 6, 7, 8], "byte +0xa0 compares only ==1"),
        ("array_ignores_scalar_pct", [1, 13, 25, 37], 0, 16, True, [1, 13, 25, 37], "count!=0 takes array path"),
    ]
    for item in array_cases:
        name, arr, mode, mx, is_pct, exp = item[:6]
        note = item[6] if len(item) > 6 else ""
        add(g, "array_%s" % name, "build_rank_thresholds",
            {"param": _array_param(arr, mode, 0, is_pct, 61), "max_alcohol": mx}, exp, note)

    mode_cases = [
        ("scalar_fixed", _scalar_param(5, False, 70), 0),
        ("scalar_pct", _scalar_param(5, True, 71), 1),
        ("array_mode0", _array_param([1, 2, 3, 4], 0, 0, False, 72), 0),
        ("array_mode1", _array_param([1, 2, 3, 4], 1, 0, False, 73), 1),
        ("array_mode2_not_1", _array_param([5, 6, 7, 8], 2, 0, False, 74), 0),
        ("array_mode0_with_scalar_pct_true", _array_param([1, 2, 3, 4], 0, 0, True, 75), 0),
    ]
    for name, param, exp in mode_cases:
        add("rank_mode", name, "is_pct_or_offset_mode", {"param": param}, exp)

    # --- GetSkillRank / GetSkillRankByAsset ------------------------------------
    g = "skill_rank_map"
    add(g, "empty_map", "get_skill_rank", {"progress_map": {}, "key": 1}, 0)
    add(g, "present_key_1", "get_skill_rank", {"progress_map": {1: 2, 5: 3}, "key": 1}, 2)
    add(g, "present_key_5", "get_skill_rank", {"progress_map": {1: 2, 5: 3}, "key": 5}, 3)
    add(g, "missing_key", "get_skill_rank", {"progress_map": {1: 2, 5: 3}, "key": 7}, 0)
    add(g, "signed_negative_value", "get_skill_rank", {"progress_map": {9: -1}, "key": 9}, -1)
    add(g, "stored_zero_value", "get_skill_rank", {"progress_map": {1: 0}, "key": 1}, 0)
    add(g, "by_asset_null_param", "get_skill_rank_by_asset", {"param": None, "progress_map": {1: 2}}, 0)
    add(g, "by_asset_key_5", "get_skill_rank_by_asset", {"param": skill_params["DA_SkillItemV2_0005"], "progress_map": {5: 3}}, 3)
    add(g, "by_asset_missing_key", "get_skill_rank_by_asset", {"param": skill_params["DA_SkillItemV2_0007"], "progress_map": {5: 3}}, 0)
    add(g, "by_asset_key_9_offset", "get_skill_rank_by_asset", {"param": skill_params["DA_SkillItemV2_0009"], "progress_map": {9: 3}}, 3)

    # --- RankAdjustmentHelper --------------------------------------------------
    g = "rank_adjustment_helper"
    p_adj_scalar = _scalar_param(5, False, 80)
    p_adj_pct = _scalar_param(5, True, 81)
    p_adj_offset = _array_param([-4, -3, -2, -1], 1, 0, False, 82)
    p_adj_arr = _array_param([1, 13, 25, 37], 0, 1, False, 1)
    add(g, "this_null", "rank_adjustment_helper", _adj_input(p_adj_scalar, this_present=False), 0)
    add(g, "param_null", "rank_adjustment_helper", _adj_input(None), 0)
    add(g, "scalar_pct_mode_blocks", "rank_adjustment_helper", _adj_input(p_adj_pct), 0)
    add(g, "offset_mode_blocks", "rank_adjustment_helper", _adj_input(p_adj_offset), 0)
    add(g, "fam_skill_blocks", "rank_adjustment_helper", _adj_input(p_adj_scalar, is_fam_skill=True), 0)
    add(g, "owner_missing", "rank_adjustment_helper", _adj_input(p_adj_scalar, owner_present=False), 0)
    add(g, "owner_228_missing", "rank_adjustment_helper", _adj_input(p_adj_scalar, owner_228_present=False), 0)
    add(g, "soul_subsystem_missing", "rank_adjustment_helper", _adj_input(p_adj_scalar, soul_subsystem_present=False), 0)
    add(g, "all_guards_pass_7", "rank_adjustment_helper", _adj_input(p_adj_scalar, soul_field_2bc=7), 7)
    add(g, "all_guards_pass_negative", "rank_adjustment_helper", _adj_input(p_adj_scalar, soul_field_2bc=-3), -3)
    add(g, "fixed_array_mode_allowed", "rank_adjustment_helper", _adj_input(p_adj_arr, soul_field_2bc=4), 4)
    add(g, "fixed_scalar_soul_zero", "rank_adjustment_helper", _adj_input(p_adj_scalar, soul_field_2bc=0), 0)

    # --- GetEffectiveTrickRank -------------------------------------------------
    g = "effective_rank"
    p1 = skill_params["DA_SkillItemV2_0001"]
    p4 = skill_params["DA_SkillItemV2_0004"]
    p9 = skill_params["DA_SkillItemV2_0009"]
    p_empty = skill_params["DA_SkillItemV2_0101"]
    p_scalar7 = _scalar_param(7, False, 50)
    p_pct2 = _scalar_param(2, True, 51)
    p_neg5 = _scalar_param(-5, False, 52)
    p_pctneg3 = _scalar_param(-3, True, 53)
    p_arr10 = _array_param([10, 20, 30, 40], 0, 0, False, 60)
    p_fixedneg = _array_param([-5, -4, -3, -2], 0, 0, False, 61)
    p_offset = _array_param([-5, -3, 2, 4], 1, 0, False, 62)

    rank_cases = [
        ("param_null", dict(param=None), 0),
        ("this_null", dict(this_present=False, param=p1), 0),
        ("owner_null", dict(owner_present=False, param=p1, stored_rank=2), 0),
        ("owner_no_228_no_main", dict(owner_228_present=False, main_present=False, param=p1, stored_rank=0), 0),
        ("progress_missing_no_main", dict(progress_present=False, main_present=False, param=p1, stored_rank=2), 0),
        ("fam_skill_stored_2_early_return", dict(is_fam_skill=True, main_present=False, param=p1, stored_rank=2), 2),
        ("fam_skill_stored_neg1_early_return", dict(is_fam_skill=True, main_present=False, param=p1, stored_rank=-1), -1),
        ("fam_skill_stored_5_early_return", dict(is_fam_skill=True, main_present=False, param=p1, stored_rank=5), 5),
        ("no_main_returns_stored_2", dict(main_present=False, param=p1, stored_rank=2), 2),
        ("no_main_returns_stored_5", dict(main_present=False, param=p1, stored_rank=5), 5),
        ("no_main_returns_stored_neg1", dict(main_present=False, param=p1, stored_rank=-1), -1),
        ("no_player_returns_stored_2", dict(player_present=False, param=p1, stored_rank=2), 2),
        ("no_status_returns_stored_2", dict(status_present=False, param=p1, stored_rank=2), 2),
        ("live_stored_0", dict(param=p1, stored_rank=0, current_alcohol=100), 0),
        ("live_stored_neg1", dict(param=p1, stored_rank=-1, current_alcohol=100), 0),
        ("fixed1_s1_c0", dict(param=p1, stored_rank=1, current_alcohol=0), 0),
        ("fixed1_s1_c1", dict(param=p1, stored_rank=1, current_alcohol=1), 0, "rank1 checks thr[1]=13"),
        ("fixed1_s1_c12", dict(param=p1, stored_rank=1, current_alcohol=12), 0),
        ("fixed1_s2_c12", dict(param=p1, stored_rank=2, current_alcohol=12), 0),
        ("fixed1_s2_c13", dict(param=p1, stored_rank=2, current_alcohol=13), 1),
        ("fixed1_s3_c25", dict(param=p1, stored_rank=3, current_alcohol=25), 2),
        ("fixed1_s5_c24", dict(param=p1, stored_rank=5, current_alcohol=24), 1),
        ("fixed1_s5_c25", dict(param=p1, stored_rank=5, current_alcohol=25), 2),
        ("fixed1_s5_c100", dict(param=p1, stored_rank=5, current_alcohol=100), 3),
        ("fixed4_s3_c33", dict(param=p4, stored_rank=3, current_alcohol=33), 1),
        ("fixed4_s3_c34", dict(param=p4, stored_rank=3, current_alcohol=34), 2),
        ("offset9_s3_max16_c11", dict(param=p9, stored_rank=3, current_alcohol=11, max_alcohol=16), 0),
        ("offset9_s3_max16_c12", dict(param=p9, stored_rank=3, current_alcohol=12, max_alcohol=16), 0),
        ("offset9_s3_max16_c15", dict(param=p9, stored_rank=3, current_alcohol=15, max_alcohol=16), 3),
        ("offset9_s3_max0_c0", dict(param=p9, stored_rank=3, current_alcohol=0, max_alcohol=0), 3, "zero thresholds satisfy req=0"),
        ("fixed1_s3_max0_c0", dict(param=p1, stored_rank=3, current_alcohol=0, max_alcohol=0), 0),
        ("scalar7_s3_c7", dict(param=p_scalar7, stored_rank=3, current_alcohol=7), 3),
        ("scalar7_s3_c6", dict(param=p_scalar7, stored_rank=3, current_alcohol=6), 0),
        ("scalar7_s2_c7", dict(param=p_scalar7, stored_rank=2, current_alcohol=7), 2),
        ("pct2_s3_c1", dict(param=p_pct2, stored_rank=3, current_alcohol=1), 3),
        ("pct2_s3_c0", dict(param=p_pct2, stored_rank=3, current_alcohol=0), 0),
        ("arr10_scale05_base100_c104", dict(param=p_arr10, stored_rank=3, current_alcohol=104, scale=0.5, base=100), 0),
        ("arr10_scale05_base100_c105", dict(param=p_arr10, stored_rank=3, current_alcohol=105, scale=0.5, base=100), 0),
        ("arr10_scale05_base100_c109", dict(param=p_arr10, stored_rank=3, current_alcohol=109, scale=0.5, base=100), 0),
        ("arr10_scale05_base100_c110", dict(param=p_arr10, stored_rank=3, current_alcohol=110, scale=0.5, base=100), 1),
        ("arr10_scale05_base100_c119", dict(param=p_arr10, stored_rank=3, current_alcohol=119, scale=0.5, base=100), 2),
        ("arr10_scale05_base100_c120", dict(param=p_arr10, stored_rank=3, current_alcohol=120, scale=0.5, base=100), 3),
        ("arr10_scale05_base100_adj3_c107", dict(param=p_arr10, stored_rank=3, current_alcohol=107, scale=0.5, base=100, soul_subsystem_present=True, soul_field_2bc=3), 0),
        ("arr10_scale05_base100_adj3_c108", dict(param=p_arr10, stored_rank=3, current_alcohol=108, scale=0.5, base=100, soul_subsystem_present=True, soul_field_2bc=3), 0),
        ("arr10_scale05_base100_adj3_c112", dict(param=p_arr10, stored_rank=3, current_alcohol=112, scale=0.5, base=100, soul_subsystem_present=True, soul_field_2bc=3), 0),
        ("arr10_scale05_base100_adj3_c113", dict(param=p_arr10, stored_rank=3, current_alcohol=113, scale=0.5, base=100, soul_subsystem_present=True, soul_field_2bc=3), 1),
        ("arr10_scale05_base100_adj3_c122", dict(param=p_arr10, stored_rank=3, current_alcohol=122, scale=0.5, base=100, soul_subsystem_present=True, soul_field_2bc=3), 2),
        ("arr10_scale05_base100_adj3_c123", dict(param=p_arr10, stored_rank=3, current_alcohol=123, scale=0.5, base=100, soul_subsystem_present=True, soul_field_2bc=3), 3),
        ("arr10_scale05_base100_adjneg_clamps_0_c0", dict(param=p_arr10, stored_rank=3, current_alcohol=0, scale=0.5, base=100, soul_subsystem_present=True, soul_field_2bc=-1000), 3),
        ("scalar_neg5_s1_c0", dict(param=p_neg5, stored_rank=1, current_alcohol=0), 1),
        ("scalar_neg5_s1_cm10", dict(param=p_neg5, stored_rank=1, current_alcohol=-10), 0),
        ("pctneg3_s3_cm1", dict(param=p_pctneg3, stored_rank=3, current_alcohol=-1, max_alcohol=50), 3),
        ("pctneg3_s3_cm2", dict(param=p_pctneg3, stored_rank=3, current_alcohol=-2, max_alcohol=50), 0),
        ("offset_s3_max5_c1", dict(param=p_offset, stored_rank=3, current_alcohol=1, max_alcohol=5), 0),
        ("offset_s3_max5_c4", dict(param=p_offset, stored_rank=3, current_alcohol=4, max_alcohol=5), 1),
        ("offset_s3_max5_c9", dict(param=p_offset, stored_rank=3, current_alcohol=9, max_alcohol=5), 3),
        ("offset_s3_max5_c10", dict(param=p_offset, stored_rank=3, current_alcohol=10, max_alcohol=5), 3),
        ("fixedneg_s3_c0", dict(param=p_fixedneg, stored_rank=3, current_alcohol=0), 3),
        ("empty_array_s2_c0", dict(param=p_empty, stored_rank=2, current_alcohol=0), 2),
    ]
    for item in rank_cases:
        name, over, exp = item[:3]
        note = item[3] if len(item) > 3 else ""
        add(g, name, "get_effective_trick_rank", _rank_input(**over), exp, note)

    # --- GetEffectiveTrickRequiredAlcohol --------------------------------------
    g = "effective_required_alcohol"
    req_cases = [
        ("param_null", dict(param=None), 0),
        ("this_null_fallback_rank0", dict(this_present=False, param=p1, stored_rank=2), 1),
        ("owner_null_fallback_rank0", dict(owner_present=False, param=p1, stored_rank=2), 1),
        ("owner_no_228_soul_ignored", dict(owner_228_present=False, param=p1, stored_rank=2, soul_subsystem_present=True, soul_field_2bc=4), 1),
        ("main_missing_returns_stored_rank_then_thr2", dict(main_present=False, param=p1, stored_rank=2), 25),
        ("main_missing_also_player_false", dict(main_present=False, player_present=False, status_present=False, param=p1, stored_rank=2), 25),
        ("owner_null_main_flag_true_not_resolved", dict(owner_present=False, main_present=True, param=p1, stored_rank=2, scale=0.5, base=100), 1),
        ("player_false_main_fallback_max0_uses_main_fields", dict(player_present=False, status_present=False, param=p1, stored_rank=2, scale=0.5, base=100), 113),
        ("status_false_main_fallback_max0_uses_main_fields", dict(status_present=False, param=p1, stored_rank=2, scale=0.5, base=100), 113),
        ("fixed1_s1_c1", dict(param=p1, stored_rank=1, current_alcohol=1), 1),
        ("fixed1_s2_c13", dict(param=p1, stored_rank=2, current_alcohol=13), 13),
        ("fixed1_s3_c25", dict(param=p1, stored_rank=3, current_alcohol=25), 25),
        ("fixed1_s5_c100", dict(param=p1, stored_rank=5, current_alcohol=100), 37),
        ("fixed1_s3_c0", dict(param=p1, stored_rank=3, current_alcohol=0), 1),
        ("offset9_s3_c11", dict(param=p9, stored_rank=3, current_alcohol=11), 12),
        ("offset9_s3_c12", dict(param=p9, stored_rank=3, current_alcohol=12), 12),
        ("offset9_s3_c15", dict(param=p9, stored_rank=3, current_alcohol=15), 15),
        ("offset9_s3_c0", dict(param=p9, stored_rank=3, current_alcohol=0), 12),
        ("offset9_s3_max0_c0", dict(param=p9, stored_rank=3, current_alcohol=0, max_alcohol=0), 0),
        ("pct2_s3_max16_c1", dict(param=p_pct2, stored_rank=3, current_alcohol=1, max_alcohol=16), 1),
        ("pct2_s3_max16_c0", dict(param=p_pct2, stored_rank=3, current_alcohol=0, max_alcohol=16), 1),
        ("pct2_s3_max0_c0", dict(param=p_pct2, stored_rank=3, current_alcohol=0, max_alcohol=0), 0),
        ("scalar_neg5_s2_c0", dict(param=p_neg5, stored_rank=2, current_alcohol=0), -5, "adj==0 raw negative allowed"),
        ("scalar_neg5_s0_c0", dict(param=p_neg5, stored_rank=0, current_alcohol=0), -5),
        ("scalar_neg5_s2_cm10", dict(param=p_neg5, stored_rank=2, current_alcohol=-10), -5),
        ("arr10_scale05_base100_s1_c105", dict(param=p_arr10, stored_rank=1, current_alcohol=105, scale=0.5, base=100), 105),
        ("arr10_scale05_base100_s3_c120", dict(param=p_arr10, stored_rank=3, current_alcohol=120, scale=0.5, base=100), 120),
        ("arr10_scale05_base100_adj3_s1_c108", dict(param=p_arr10, stored_rank=1, current_alcohol=108, scale=0.5, base=100, soul_subsystem_present=True, soul_field_2bc=3), 108),
        ("arr10_scale05_base100_adj3_s3_c123", dict(param=p_arr10, stored_rank=3, current_alcohol=123, scale=0.5, base=100, soul_subsystem_present=True, soul_field_2bc=3), 123),
        ("arr10_scale05_base100_adjneg_s3_c0", dict(param=p_arr10, stored_rank=3, current_alcohol=0, scale=0.5, base=100, soul_subsystem_present=True, soul_field_2bc=-1000), 0),
        ("fam_skill_fixed1_s2_c13", dict(param=p1, stored_rank=2, current_alcohol=13, is_fam_skill=True), 25),
        ("fam_skill_fixed1_s2_c1", dict(param=p1, stored_rank=2, current_alcohol=1, is_fam_skill=True), 25),
        ("scalar7_s3_c6", dict(param=p_scalar7, stored_rank=3, current_alcohol=6), 7),
        ("scalar7_s3_c7", dict(param=p_scalar7, stored_rank=3, current_alcohol=7), 7),
        ("scalar7_s2_c7", dict(param=p_scalar7, stored_rank=2, current_alcohol=7), 7),
        ("fixedneg_s3_c0", dict(param=p_fixedneg, stored_rank=3, current_alcohol=0), 0),
        ("empty_array_s2_c0", dict(param=p_empty, stored_rank=2, current_alcohol=0), 0),
        ("arr10_scale025_base10_s3_c11", dict(param=p_arr10, stored_rank=3, current_alcohol=11, scale=0.25, base=10), 13),
    ]
    for item in req_cases:
        name, over, exp = item[:3]
        note = item[3] if len(item) > 3 else ""
        add(g, name, "get_effective_trick_required_alcohol", _rank_input(**over), exp, note)

    # Run everything.
    passed = 0
    failed = 0
    groups = {}
    for v in vectors:
        fn = MODELS[v["model"]]
        try:
            actual = _norm(fn(**v["input"]))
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

    out = {
        "schema": "p07_agent14_vectors/v1",
        "probe": "tools/rev/p07_agent14_probe.py",
        "reference_models": sorted(MODELS.keys()),
        "summary": {
            "total": len(vectors),
            "passed": passed,
            "failed": failed,
            "by_group": groups,
        },
        "vectors": vectors,
    }
    return out


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--exe", default=str(DEFAULT_EXE), help="path to original shipping exe")
    ap.add_argument("--require-exe", action="store_true", help="fail if the original exe is unavailable")
    ap.add_argument("--data-root", default=str(DEFAULT_DATA_ROOT), help="extracted cooked data directory")
    ap.add_argument("--verify-out", default=str(DEFAULT_VERIFY_OUT), help="verify JSON output path")
    ap.add_argument("--vectors-out", default=str(DEFAULT_VECTORS_OUT), help="vectors JSON output path")
    args = ap.parse_args(argv)

    data_audit = audit_data(args.data_root)
    vectors = run_vectors(data_audit)

    exe_path = Path(args.exe)
    if exe_path.is_file():
        exe_verify = verify_exe(exe_path)
    else:
        if args.require_exe:
            print("ERROR: original shipping exe not found: %s" % exe_path, file=sys.stderr)
            return 2
        exe_verify = {
            "schema": "p07_agent14_exe_verify/v1",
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
        "schema": "p07_agent14_verify/v1",
        "probe": "tools/rev/p07_agent14_probe.py",
        "scope": "U08 GameLevelDataAsset.VictoryCoinMultiplier CDO + U19 rank functions + consuming scoring functions",
        "exe": exe_verify,
        "evidence_counts": {
            "functions": len(FUNCTIONS),
            "instruction_windows": len(WINDOWS),
            "xrefs": len(XREFS),
            "constants": len(CONSTANTS),
            "reflection_properties": len(REFLECTION_PROPERTIES),
            "class_records": len(CLASS_RECORDS),
            "enum_strings": len(ENUM_STRINGS),
            "enum_entries": len(ENUM_ENTRIES),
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
        "instructions": {
            "victory_coin_multiplier": {
                "field": "BCS_GameLevelDataAsset.VictoryCoinMultiplier",
                "field_offset_va": "0x54",
                "type_reflection_q18": "0x3 (int32)",
                "reflection_block_va": "0x1478efdc0",
                "name_va": "0x1478f0bd8",
                "ctor_write_va": "0x144de68b6",
                "ctor_write_bytes": "c7435402000000",
                "ctor_write_asm": "mov dword ptr [rbx+0x54], 2",
                "consumer_va": "0x144ded2b0",
                "consumer_read_va": "0x144ded330",
                "fallback_va": "0x144ded335",
                "negative_clamp_va": "0x144ded33c",
                "fallback_when_level_or_asset_null": 2,
            },
            "rank": {
                "BuildRankThresholds_va": "0x144dcfc10",
                "IsPctOrOffsetMode_va": "0x144dd0190",
                "IsFamSkillItemAsset_va": "0x144dce5b0",
                "GetSkillRank_va": "0x144e0b7f0",
                "GetSkillRankByAsset_va": "0x144e0b860",
                "GetEffectiveTrickRank_va": "0x144dce5f0",
                "GetEffectiveTrickRequiredAlcohol_va": "0x144dce860",
                "RankAdjustmentHelper_va": "0x144dce9d0",
                "RankAlcoholFromThreshold_va": "0x144df1890",
                "UI_callers_va": ["0x144e63b80", "0x144e80080"],
                "param_offsets": {
                    "SkillItemID": "+0x34",
                    "RequiredAlcohol_scalar_int32": "+0x84",
                    "bRequiredAlcoholIsPercentage_bool_byte": "+0x88",
                    "RankRequiredAlcohol_TArray_data": "+0x90",
                    "RankRequiredAlcohol_TArray_num": "+0x98",
                    "RankRequiredAlcoholMode_byte": "+0xa0 (0=Fixed, 1=OffsetFromAlcoholMax)",
                },
                "rank_adjustment_return_field": "BCS_SoulSubsystem+0x2bc (returned unchanged)",
                "rank_formula": "req = max_or_raw(base - sar(cvtss2si(-0.5f - f32(thr) * f32(scale+scale)),1), adj)",
                "notes": [
                    "GetEffectiveTrickRank clamps loop rank to [0,3] only on the live player-status path; fam-skill assets and missing owner/main/player/status return storedRank directly (including >3 or negative values).",
                    "GetEffectiveTrickRank indexes thr[rank] for rank>=1 and GetEffectiveTrickRequiredAlcohol indexes thr[max(0,min(3,rank))]; rank1 therefore uses thr[1], rank0 uses thr[0].",
                    "RankAdjustmentHelper returns 0 for percentage scalar / offset-mode params and for FamSkillItemDataAsset assets; otherwise it returns int32 [soul_subsystem+0x2bc] unchanged after the lookup guard.",
                    "When adj==0 the required-alcohol formula is not clamped and can return a negative int32 (e.g. scalar RequiredAlcohol=-5); when adj!=0 the sum is clamped to >=0.",
                ],
            },
        },
        "unresolved_or_notes": [
            "RankAdjustmentHelper field BCS_SoulSubsystem+0x2bc: SoulSubsystem ctor zeroes the qword at +0x2b8 (covering +0x2bc) at VA 0x144d123b5, so the CDO default is 0; RankAdjustmentHelper reads +0x2bc at 0x144dceaf7 and returns the saved value unchanged at 0x144dceb2f. One other function in the Bacchus module range, 0x144d209a0, snapshots the same struct (+0x2b0/+0x2b4/+0x2b8/+0x2bc int32, +0x2c0 f32, +0x2c8 ptr) before calling 0x141189300 and 0x144d14460, but no direct call xref to 0x144d209a0 was found and no writer of +0x2bc on SoulSubsystem was located in 0x144c00000..0x144e80000; which gameplay path sets +0x2bc (or whether it is memcpy/replication-populated) and its semantic field name remain unresolved. Next probe: trace 0x144d209a0 through vtable/function-pointer references and identify the struct type at SoulSubsystem+0x2b0 and the 16-byte constant 0x14692ab90 passed to 0x141189300.",
            "bRequiredAlcoholIsPercentage reflection block at 0x1478ee000 has packed q30=0x0000013800010001 (not a simple offset<<16|type encoding); runtime byte offset +0x88 is confirmed independently by ctor write at 0x144d11ee9 and BuildRankThresholds/IsPctOrOffsetMode reads at 0x144dcfc2f / 0x144dd019b.",
            "GetSkillRank's TMap inline layout (+0x338 element array stride 0x10, hash table pointers +0x370/+0x378, mask +0x380) is verified by instruction windows; the vector model collapses it to a Python dict lookup so hash-bucket collision order is not simulated bit-for-bit.",
            "GetSkillRankData lookup internals (0x144dcfb80/0x144dcff20) were not part of the rank-formula slice; p42 reports entry stride 0x30 while our quick read of 0x144dcff48 used +8/+0x10 fields. Left to owner/agent-46 rather than guessed.",
            "CalcDrinkDeckBonus maxDup==2 uses cvttsd2si (truncation) of double(base)*1.5, not floor; for positive base this is identical to floor, and negative base is clamped to 0 before return.",
            "All float32 rounding follows MXCSR default round-to-nearest-even (cvtss2si); the probe does not mutate MXCSR in any verified function.",
        ],
    }

    verify_sha = _write_json(args.verify_out, verify_obj)
    vectors_sha = _write_json(args.vectors_out, vectors)

    print("EXE status=%s size=%d sha256=%s checks=%d failed=%d" % (
        exe_verify["status"], exe_verify.get("actual_size_bytes", 0),
        exe_verify.get("actual_sha256", "-"), exe_verify.get("counts", {}).get("total_checks", 0), exe_failed))
    print("DATA checks=%d passed=%d failed=%d" % (
        data_audit["counts"]["total"], data_audit["counts"]["passed"], data_failed))
    print("VECTORS total=%d passed=%d failed=%d groups=%d" % (
        vectors["summary"]["total"], vectors["summary"]["passed"], vec_failed,
        len(vectors["summary"]["by_group"])))
    for g in sorted(vectors["summary"]["by_group"]):
        s = vectors["summary"]["by_group"][g]
        print("  group %-28s total=%d passed=%d failed=%d" % (g, s["total"], s["passed"], s["failed"]))
    print("VERIFY_JSON %s sha256=%s" % (args.verify_out, verify_sha))
    print("VECTORS_JSON %s sha256=%s" % (args.vectors_out, vectors_sha))
    print("RESULT %s" % ("PASS" if overall_pass else "FAIL"))
    return 0 if overall_pass else 1


if __name__ == "__main__":
    raise SystemExit(main())
