#!/usr/bin/env python3
"""p06 agent-46 raw-PE probe for BCS_SoulSubsystem effect aggregation/query rules.

Reads the original shipping executable from C:\\dgps4-cache (never committed),
verifies its size/SHA-256/ImageBase, raw byte anchors, full function SHA-256
digests, reflection name-table pairs, rel32 call targets, and pinned cooked
soul/drink/skill-item data. Emits deterministic JSON containing the recovered
layout, rules, and arithmetic vectors.

Python 3 stdlib only. Optional --disasm uses capstone when installed to render
the byte anchors; passing --disasm also requires capstone. Exit 0 pass, 1 fail,
2 missing executable.
"""

from __future__ import annotations

import argparse
import copy
import hashlib
import json
import struct
import sys
from pathlib import Path

SCHEMA = "dgps4.p06.agent46.soul_effects.v1"
GENERATOR = "tools/rev/p06_agent46_soul_effects_probe.py"
REPO_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_EXE = Path(
    r"C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64"
    r"\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe"
)
EXE_LABEL = (
    "original/PUKEY_GODDESS_SHOT_TRICK/Binaries/Win64/"
    "PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe"
)
EXE_SIZE = 151393064
EXE_SHA256 = "9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082"
IMAGE_BASE = 0x140000000

COOKED_SOULS_PATH = "analysis/gameplay/extracted/data/souls.json"
COOKED_DRINKS_PATH = "analysis/gameplay/extracted/data/drinks.json"
COOKED_SKILLS_PATH = "analysis/gameplay/extracted/data/skill_items.json"
COOKED_PINS = {
    COOKED_SOULS_PATH: "2def7b5edf0fa03bafd4a7f20f8527a10cc2db496df7e483d0405d596d79ab25",
    COOKED_DRINKS_PATH: "78c42ba460970092e323acad9ccd6416222fe85465aa26d0d3f6b61d26562c4e",
    COOKED_SKILLS_PATH: "c5107e1aa0ab4209206c42e9517da2bd078b87597988dbb89df54f6c33e1f215",
}

# (id, va, expected_hex, note) -- expected bytes are hardcoded from the
# recovered disassembly/evidence, never computed from the file under test.
BYTE_ANCHORS = [
    ("gfc_entry", 0x144D1F830, "40534883ec20488b4220", 'GetFreeChangeCount wrapper entry (frame bump)'),
    ("gfc_impl", 0x144E2DA80, "8b81b402000003814c020000c3", 'impl: eax=[rcx+0x2b4]; add eax,[rcx+0x24c]; ret'),
    ("handlimit_body", 0x144D1FAA0, "488b42204533c94885c0410f95c14c03c84c894a208b8150020000418900c3", 'GetHandLimitBonus inline body reads [rcx+0x250]'),
    ("passive_alc_body", 0x144D20130, "488b42204533c94885c0410f95c14c03c84c894a208b8148020000418900c3", 'GetPassiveAlcoholMaxBonus inline body reads [rcx+0x248]'),
    ("pending_alc_entry", 0x144D20480, "40534883ec20488b4220", 'GetPendingNextRoundAlcoholMaxBonus wrapper entry'),
    ("round_alc_body", 0x144D20960, "488b42204533c94885c0410f95c14c03c84c894a208b81b0020000418900c3", 'GetRoundAlcoholMaxBonus inline body reads [rcx+0x2b0]'),
    ("round_coin_body", 0x144D20980, "488b42204533c94885c0410f95c14c03c84c894a208b81c0020000418900c3", 'GetRoundCoinGainedMultiplier inline body reads [rcx+0x2c0]'),
    ("round_active_body", 0x144D23D30, "488b42204533c94885c0410f95c14c03c84c894a200fb68118030000418800c3", 'IsRoundEffectsActive inline body reads byte [rcx+0x318]'),
    ("passive_totals_map_lea", 0x144D20386, "488d9160020000", 'GetPassiveTotals: lea TMap source at +0x260'),
    ("passive_totals_p0", 0x144D2038D, "8b8148020000", 'GetPassiveTotals loads AlcoholMaxBonus +0x248'),
    ("passive_totals_coin", 0x144D20393, "f30f108158020000", 'GetPassiveTotals loads float CoinGainedMultiplier +0x258'),
    ("passive_totals_p1", 0x144D2039E, "8b814c020000", 'GetPassiveTotals loads FreeChangeCountBonus +0x24c'),
    ("passive_totals_p2", 0x144D203A7, "8b8150020000", 'GetPassiveTotals loads HandLimitBonus +0x250'),
    ("passive_totals_p3", 0x144D203B0, "8b8154020000", 'GetPassiveTotals loads RequiredAlcoholOffset +0x254'),
    ("round_totals_map_lea", 0x144D209E6, "488d91c8020000", 'GetRoundTotals: lea TMap source at +0x2c8'),
    ("round_totals_alc", 0x144D209ED, "8b81b0020000", 'GetRoundTotals loads AlcoholMaxBonus +0x2b0'),
    ("round_totals_coin", 0x144D209F3, "f30f1081c0020000", 'GetRoundTotals loads float CoinGainedMultiplier +0x2c0'),
    ("round_totals_free", 0x144D209FE, "8b81b4020000", 'GetRoundTotals loads FreeChangeCountBonus +0x2b4'),
    ("round_totals_hand", 0x144D20A07, "8b81b8020000", 'GetRoundTotals loads HandLimitBonus +0x2b8'),
    ("round_totals_offset", 0x144D20A10, "8b81bc020000", 'GetRoundTotals loads RequiredAlcoholOffset +0x2bc'),
    ("pending_impl_entry", 0x144E2DB80, "48896c24205741564157", 'GetPendingNextRoundAlcoholMaxBonus impl entry'),
    ("pending_impl_array108", 0x144E2DB8E, "488bb908010000", 'impl reads PendingNextRoundSoulIDs +0x108'),
    ("pending_impl_map320", 0x144E2DBE8, "488d8d20030000", 'impl lea SoulCache +0x320'),
    ("pending_impl_add1e0", 0x144E2DC01, "4403b1e0010000", 'impl adds NextRoundEffect.AlcoholMaxBonus [soul+0x1e0]'),
    ("apply_entry", 0x144E29B90, "488bc45641574883ec5848896818", 'ApplyPendingNextRoundEffects (inferred) entry'),
    ("apply_call_reset_round", 0x144E29BC9, "e8e2c90000", 'call rel32 to DefaultTotals 0x144e365b0'),
    ("apply_lea_pending", 0x144E29BCE, "4c8d8e08010000", 'lea PendingNextRoundSoulIDs +0x108'),
    ("apply_lea_effect1d8", 0x144E29C49, "488db8d8010000", 'lea NextRoundEffect +0x1d8'),
    ("apply_cmp_drawcount", 0x144E29C5B, "837f1000", 'cmp DrawSkillItemCount [rdi+0x10],0 (>0 gate)'),
    ("apply_lea_delegate68", 0x144E29D7B, "488d4e68", 'lea OnSoulModifiersChanged +0x68'),
    ("apply_set_active", 0x144E29D7F, "c6861803000001", 'mov byte [rsi+0x318],1 (unconditional)'),
    ("clear_round_entry", 0x144E2CD30, "40534883ec20488bd94881c1b0020000", 'ClearRoundEffects (inferred) entry'),
    ("clear_round_add2b0", 0x144E2CD39, "4881c1b0020000", 'lea ActiveRoundTotals +0x2b0'),
    ("clear_round_lea68", 0x144E2CD45, "488d4b68", 'lea OnSoulModifiersChanged +0x68'),
    ("clear_round_active0", 0x144E2CD49, "c6831803000000", 'mov byte [rbx+0x318],0'),
    ("acc_round_entry", 0x144E36190, "40535541564883ec508b4208", 'AccumulateNextRoundEffect (inferred) entry'),
    ("acc_round_alc", 0x144E36199, "8b4208", 'mov eax,[rdx+8] NextRoundEffect.AlcoholMaxBonus'),
    ("acc_round_add_alc", 0x144E3619F, "0101", 'add [rcx],eax'),
    ("acc_round_offset", 0x144E361A1, "8b420c", 'mov eax,[rdx+0xc] RequiredAlcoholOffset'),
    ("acc_round_free", 0x144E361A7, "8b4204", 'mov eax,[rdx+4] FreeChangeCountBonus'),
    ("acc_round_coin_mul", 0x144E361AD, "f30f1002f30f594110", 'movss xmm0,[rdx]; mulss xmm0,[rcx+0x10]'),
    ("acc_round_boosts_ptr", 0x144E361BB, "488b5a28", 'mov rbx,[rdx+0x28] SpecialDrinkRateBoosts ptr'),
    ("acc_round_boosts_count", 0x144E361BF, "48634230", 'movsxd rax,[rdx+0x30] boost count'),
    ("acc_round_boosts_stride", 0x144E361C3, "488d2c4048c1e504", 'lea rbp,[rax+rax*2]; shl rbp,4 (stride 0x30)'),
    ("acc_round_drink_key", 0x144E36262, "448b5734", 'mov r10d,[rdi+0x34] DrinkID'),
    ("acc_round_mult_load", 0x144E36312, "f30f104320", 'movss xmm0,[rbx+0x20]; rbx=elem+8 so RateMultiplier=elem+0x28'),
    ("acc_round_mult_apply", 0x144E36317, "f30f594004", 'mulss xmm0,[rax+4] and store entry value [rax+4]'),
    ("acc_passive_3ints", 0x144E36350, "8b0201018b42040141048b4208014108c3", 'adds eff +0/+4/+8 into acc; ret'),
    ("eq_entry", 0x144E36140, "4883ec288b02", 'ModifierTotals equality entry'),
    ("eq_first_cmp", 0x144E36144, "8b023901", 'compares first dword'),
    ("eq_coin_load", 0x144E36162, "f30f104210", 'movss xmm0,[rdx+0x10]'),
    ("eq_map_call", 0x144E36175, "e836020000", 'call rel32 TMap equality 0x144e363b0'),
    ("recalc_entry", 0x144E32490, "48895c2410488974241848897c242055", 'RecalcPassiveTotals (inferred) entry'),
    ("recalc_map78", 0x144E324F3, "498d5f78", 'lea AcquiredSoulCounts +0x78'),
    ("recalc_supersedes_ptr", 0x144E326F3, "488b9858010000", 'mov rbx,[rax+0x158] SupersedesSoulIDs ptr'),
    ("recalc_supersedes_count", 0x144E326FA, "48638060010000", 'movsxd rax,[rax+0x160] SupersedesSoulIDs count'),
    ("recalc_self_cmp", 0x144E32714, "483903", 'cmp [rbx],rax skips self-supersede'),
    ("recalc_local_coin1", 0x144E3275A, "c745000000803f", 'mov dword [rbp],0x3f800000 local coin=1.0f'),
    ("recalc_entry_stride", 0x144E32888, "488d3480", 'lea rsi,[rax+rax*4] map entry stride 0x14'),
    ("recalc_count_gt0", 0x144E3288C, "41837cb60800", 'cmp dword [r14+rsi*4+8],0 count gate'),
    ("recalc_hash_const", 0x144E328B2, "4181c1b979379e", 'add r9d,0x9e3779b9 TSet hash mix constant'),
    ("recalc_map320", 0x144E3292B, "498d8f20030000", 'lea SoulCache +0x320'),
    ("recalc_passive_1c8", 0x144E32950, "488d97c8010000", 'lea PassiveEffect +0x1c8'),
    ("recalc_stack_loop", 0x144E32962, "413b5cb608", 'cmp ebx,[r14+rsi*4+8]; jl stack loop'),
    ("recalc_notify68", 0x144E329D7, "498d4f68", 'lea OnSoulModifiersChanged +0x68'),
    ("recalc_notify_call", 0x144E329E0, "e8cb044dfd", 'call rel32 broadcast 0x142302eb0'),
    ("reset_entry", 0x144E344B0, "48895c241048896c2418488974242057", 'ResetRunState (inferred) entry'),
    ("reset_clear78", 0x144E344D3, "4883c178", 'clear AcquiredSoulCounts map +0x78'),
    ("reset_c8", 0x144E34561, "4c8d8bc8000000", 'clear OwnedKeyItemIDs +0xc8'),
    ("reset_d8", 0x144E3458F, "4c8d8bd8000000", 'clear EverAcquiredKeyItemIDs +0xd8'),
    ("reset_flag31a", 0x144E34596, "4088ab1a030000", 'mov byte [rbx+0x31a],0'),
    ("reset_108", 0x144E345C4, "4c8d8b08010000", 'clear PendingNextRoundSoulIDs +0x108'),
    ("reset_118", 0x144E345F2, "4c8d8b18010000", 'clear RecentAcquiredSoulIDs +0x118'),
    ("reset_e8", 0x144E34654, "4c8d8be8000000", 'clear KeyItemsReturnedThisWin +0xe8'),
    ("reset_f8", 0x144E34686, "4c8d8bf8000000", 'clear KeyItemsSpitThisWin +0xf8'),
    ("reset_call_assign", 0x144E346BB, "e80063ffff", 'call SearchAssignments reset 0x144e2a9c0'),
    ("reset_call_round", 0x144E346C7, "e8e41e0000", 'call DefaultTotals 0x144e365b0'),
    ("reset_active0", 0x144E346CE, "4088ab18030000", 'mov byte [rbx+0x318],0'),
    ("reset_call_recalc", 0x144E346D8, "e8b3ddffff", 'call RecalcPassiveTotals 0x144e32490'),
    ("reset_delegate58", 0x144E346DD, "488d4b58", 'lea OnKeyItemsChanged +0x58'),
    ("reset_delegate68", 0x144E346EB, "488d4b68", 'lea OnSoulModifiersChanged +0x68'),
    ("restore_entry", 0x144E31EC0, "48895c24184889542410555657", 'RestoreFromSave soul-state routine (inferred) entry'),
    ("restore_cmp_c0", 0x144E31EE1, "83b9c000000001", 'cmp dword [rcx+0xc0],1 registry guard before map clear'),
    ("restore_save1f0", 0x144E320F7, "4c8d98f0010000", 'lea SaveGame AcquiredSoulCounts +0x1f0'),
    ("restore_save240", 0x144E322BF, "498b9f40020000", 'load SaveGame OwnedKeyItemIDs +0x240'),
    ("restore_save250", 0x144E322F8, "498b9f50020000", 'load SaveGame EverAcquiredKeyItemIDs +0x250'),
    ("restore_save260", 0x144E32332, "498b9f60020000", 'load SaveGame PendingNextRoundSoulIDs +0x260'),
    ("restore_save270", 0x144E32392, "498b9f70020000", 'load SaveGame RecentAcquiredSoulIDs +0x270'),
    ("restore_trim5", 0x144E323E4, "83c6fb", 'add esi,-5; keeps last 5 recent soul IDs'),
    ("restore_call_assign", 0x144E3242A, "e89185ffff", 'call SearchAssignments reset 0x144e2a9c0'),
    ("restore_call_round", 0x144E32436, "e875410000", 'call DefaultTotals 0x144e365b0'),
    ("restore_active0", 0x144E3243D, "41c6851803000000", 'mov byte [r13+0x318],0'),
    ("restore_call_recalc", 0x144E32448, "e843000000", 'call RecalcPassiveTotals 0x144e32490 (notify=0)'),
    ("restore_delegate58", 0x144E3244D, "498d4d58", 'lea OnKeyItemsChanged +0x58'),
    ("restore_delegate68", 0x144E3245A, "498d4d68", 'lea OnSoulModifiersChanged +0x68'),
    ("write_entry", 0x144E35E90, "4885d20f849b020000488bc448895010", 'WriteToSave soul-state routine (inferred) entry; null SaveGame returns'),
    ("write_save1f0", 0x144E35EB2, "488d9af0010000", 'lea SaveGame AcquiredSoulCounts +0x1f0'),
    ("write_src78", 0x144E35EB9, "488d7978", 'lea subsystem AcquiredSoulCounts +0x78'),
    ("write_save240", 0x144E35F48, "488d9d40020000", 'lea SaveGame OwnedKeyItemIDs +0x240'),
    ("write_src_c8", 0x144E35F5A, "498d95c8000000", 'lea subsystem OwnedKeyItemIDs +0xc8'),
    ("write_src_d8", 0x144E3607F, "498d85d8000000", 'lea subsystem EverAcquiredKeyItemIDs +0xd8'),
    ("write_save250", 0x144E36086, "488dbd50020000", 'lea SaveGame EverAcquiredKeyItemIDs +0x250'),
    ("write_src108", 0x144E360F5, "498d9508010000", 'lea subsystem PendingNextRoundSoulIDs +0x108'),
    ("write_save260", 0x144E360FC, "488d8d60020000", 'lea SaveGame PendingNextRoundSoulIDs +0x260'),
    ("write_src118", 0x144E36108, "498d9518010000", 'lea subsystem RecentAcquiredSoulIDs +0x118'),
    ("write_save270", 0x144E3610F, "488d8d70020000", 'lea SaveGame RecentAcquiredSoulIDs +0x270'),
    ("registry_entry", 0x144E29DA0, "488bc4488958104889701848897820", 'RebuildAssetMaps (inferred) entry'),
    ("registry_set_c0", 0x144E29DCA, "c681c003000001", 'mov byte [rcx+0x3c0],1'),
    ("registry_map320", 0x144E29DD6, "488dbe20030000", 'lea SoulCache +0x320'),
    ("registry_set_c1", 0x144E29DDD, "8886c1030000", 'store DemoBuild() result to +0x3c1'),
    ("registry_add370", 0x144E29E68, "4881c670030000", 'lea KeyItemCache +0x370'),
    ("drink_mult_entry", 0x144E2E120, "8b81d0020000448bca488bd13b81fc020000", 'GetSpecialDrinkRateMultiplier (inferred) entry'),
    ("drink_mult_map2c8", 0x144E2E15D, "488b92c8020000", 'mov rdx,[rdx+0x2c8] ActiveRoundTotals.SpecialDrinkRates'),
    ("drink_mult_default", 0x144E2E187, "f30f1005a981af01", 'movss xmm0,[rip+...] default 1.0f constant'),
    ("demo_gate", 0x144480680, "32c0c3cc", 'DemoBuild returns false: xor al,al; ret'),
    ("float_one", 0x146926338, "0000803f", '1.0f constant 0x3f800000'),
    ("float_epsilon_1e8", 0x14693DE04, "77cc2b32", "1e-8f epsilon constant used by NextRoundEffect default predicate"),
]

# (key, label, label_kind, va, size, sha256)
# label_kind: "public_reflection_name" only for names recovered from the
# executable's FName/reflection tables; all other labels are descriptive.
FUNCTION_HASHES = [
    ("GetFreeChangeCount", 'GetFreeChangeCount', "public_reflection_name", 0x144D1F830, 43, "b22251b0b464dd527c06d01aa3d4be7ccd44da41869e03e5168adcfabf2255f9"),
    ("GetHandLimitBonus", 'GetHandLimitBonus', "public_reflection_name", 0x144D1FAA0, 31, "561944fed37004731ea8e81aacb8041039d25cfa7b542d052417c2fceaab6f49"),
    ("GetPassiveAlcoholMaxBonus", 'GetPassiveAlcoholMaxBonus', "public_reflection_name", 0x144D20130, 31, "3ace5483c8ce4cb4358a81e555279b07e380a771c7f4aa8456302a96742834dd"),
    ("GetPassiveTotals", 'GetPassiveTotals', "public_reflection_name", 0x144D20340, 314, "00f703784a40c884184f22ec6cbd0c020429fb8e8029d6dd838acd40eadd9a7b"),
    ("GetPendingNextRoundAlcoholMaxBonus", 'GetPendingNextRoundAlcoholMaxBonus', "public_reflection_name", 0x144D20480, 43, "c08f8524f5affe7d4c0814b36b9aa33ff28da6ed5acc3d0639e6c146cc6deccd"),
    ("GetRoundAlcoholMaxBonus", 'GetRoundAlcoholMaxBonus', "public_reflection_name", 0x144D20960, 31, "cad75260611bc5ef33d898c5c6102808c65db97bc473abc4570f1d506c21fa91"),
    ("GetRoundCoinGainedMultiplier", 'GetRoundCoinGainedMultiplier', "public_reflection_name", 0x144D20980, 31, "6f9049d9488643e09cd8fe51103cb7234c907664ab0b06f4c615b6201e43202e"),
    ("GetRoundTotals", 'GetRoundTotals', "public_reflection_name", 0x144D209A0, 314, "eb4198b4958fed599f1a484cd4355c518109ff442afee634e0b74106859a747d"),
    ("IsRoundEffectsActive", 'IsRoundEffectsActive', "public_reflection_name", 0x144D23D30, 32, "c2ee15760a835704b975425c3240270d7e9af76659e05feff72dae748a8e7ad6"),
    ("impl_GetFreeChangeCount", 'GetFreeChangeCount implementation (0x144e2da80)', "inferred_descriptive_name", 0x144E2DA80, 13, "f394c29ad132d825ea17edbbc14857616d0d61b9680faf814bced369615bc973"),
    ("impl_GetPendingNextRoundAlcoholMaxBonus", 'GetPendingNextRoundAlcoholMaxBonus implementation (0x144e2db80)', "inferred_descriptive_name", 0x144E2DB80, 178, "eb13a2c7d1b7b70df41c6f0f6308b217c5912fd4df010346f8d4b0ec1158c0a4"),
    ("impl_ApplyPendingNextRoundEffects", 'ApplyPendingNextRoundEffects (inferred descriptive name; 0x144e29b90)', "inferred_descriptive_name", 0x144E29B90, 523, "99f3ad1fff665e6ec0955cd51cfc29c15011f85e5f2c857db7dfdd94b1a65b8e"),
    ("impl_ClearRoundEffects", 'ClearRoundEffects (inferred descriptive name; 0x144e2cd30)', "inferred_descriptive_name", 0x144E2CD30, 164, "7d76d7fbd69042d157537a7ac1f899ebf11d230afdd4d209207b8808fc72f1e1"),
    ("impl_RecalcPassiveTotals", 'RecalcPassiveTotals (inferred descriptive name; 0x144e32490)', "inferred_descriptive_name", 0x144E32490, 1469, "fae5ebe4df1563f689abddeecda6a4af5b7c99a7327581c4e1c409a61d3615c8"),
    ("impl_RestoreFromSave", 'RestoreFromSave soul-state routine (inferred descriptive name; 0x144e31ec0)', "inferred_descriptive_name", 0x144E31EC0, 1474, "45ea3415ed2384303102c119879eeb713cfac2edf089953bcec39bbdad2c79a1"),
    ("impl_ResetRunState", 'ResetRunState soul-state routine (inferred descriptive name; 0x144e344b0)', "inferred_descriptive_name", 0x144E344B0, 606, "519e71586e0525975a56463166a6bb666b1249418938ac8180360c9b0352ec5a"),
    ("impl_WriteToSave", 'WriteToSave soul-state routine (inferred descriptive name; 0x144e35e90)', "inferred_descriptive_name", 0x144E35E90, 677, "af411227caee5b5f321d84054fc00853c6046020beb4be7573a67824e9c0b406"),
    ("impl_RoundTotalsEqual", 'SoulModifierTotals equality routine (inferred descriptive name; 0x144e36140)', "inferred_descriptive_name", 0x144E36140, 76, "e8609f0480cc8d60408bafc40e8337a910c370173338c4669bc19635aa2cf021"),
    ("impl_AccumulateRoundEffect", 'AccumulateNextRoundEffect (inferred descriptive name; 0x144e36190)', "inferred_descriptive_name", 0x144E36190, 445, "4f36c55f590b049a1a409a5390718ee26ff65a6205597c032f7c1fcd6ba9f1c7"),
    ("impl_AccumulatePassiveEffect", 'AccumulatePassiveEffect (inferred descriptive name; 0x144e36350)', "inferred_descriptive_name", 0x144E36350, 17, "4e2078bb74638ba9f16def0811a38ba619033056ad8cbd4e8a2a9e56cf968e76"),
    ("impl_DefaultTotals", 'DefaultSoulModifierTotals (inferred descriptive name; 0x144e365b0)', "inferred_descriptive_name", 0x144E365B0, 473, "c148c90c3584a59ef3dfd6edaafe0445f3612474aceb0a7a4671fa40397eda73"),
    ("impl_RebuildAssetMaps", 'RebuildSoulAndKeyItemAssetMaps (inferred descriptive name; 0x144e29da0)', "inferred_descriptive_name", 0x144E29DA0, 1611, "ef3eabfcdf537b7eef8d5d9e81513b7bb139593244f2620d90e9c0652132a974"),
    ("impl_GetSpecialDrinkRateMultiplier", 'GetSpecialDrinkRateMultiplier (inferred descriptive name; 0x144e2e120)', "inferred_descriptive_name", 0x144E2E120, 135, "8fbf2df8cfb8a9c5c3e48ee8cf5b4cf09ee8434570aa0f5ad07510aa0097c459"),
]

# (method, pair_va, name_va, func_va) -- ASCII name + code pointer pairs in the
# native reflection tables. All nine method names were observed in the exe.
NAME_TABLE_PAIRS = [
    ("GetFreeChangeCount", 0x147921310, 0x1478DD638, 0x144D1F830),
    ("GetHandLimitBonus", 0x147921320, 0x1478DDBE8, 0x144D1FAA0),
    ("GetPassiveAlcoholMaxBonus", 0x147921340, 0x1478DE958, 0x144D20130),
    ("GetPassiveTotals", 0x147921350, 0x1478DF928, 0x144D20340),
    ("GetPendingNextRoundAlcoholMaxBonus", 0x147921360, 0x1478E1E00, 0x144D20480),
    ("GetRoundAlcoholMaxBonus", 0x147921380, 0x1478E3830, 0x144D20960),
    ("GetRoundCoinGainedMultiplier", 0x147921390, 0x1478E4AD8, 0x144D20980),
    ("GetRoundTotals", 0x1479213A0, 0x1478E53D0, 0x144D209A0),
    ("IsRoundEffectsActive", 0x147921440, 0x1478EAEE0, 0x144D23D30),
]

# (id, site_va, target_va, note) -- direct rel32 E8 call targets.
REL32_CHECKS = [
    ("gfc_wrapper_calls_impl", 0x144D1F84E, 0x144E2DA80, "GetFreeChangeCount wrapper calls sum impl"),
    ("pending_wrapper_calls_impl", 0x144D2049E, 0x144E2DB80, "GetPendingNextRoundAlcoholMaxBonus wrapper calls impl"),
    ("passive_totals_copy_map", 0x144D203D2, 0x141189300, "GetPassiveTotals deep-copies +0x260 TMap"),
    ("passive_totals_assign_out", 0x144D203DE, 0x144D14460, "GetPassiveTotals assigns staged totals to out"),
    ("round_totals_copy_map", 0x144D20A32, 0x141189300, "GetRoundTotals deep-copies +0x2c8 TMap"),
    ("round_totals_assign_out", 0x144D20A3E, 0x144D14460, "GetRoundTotals assigns staged totals to out"),
    ("pending_refresh_maps", 0x144E2DBE0, 0x144E29DA0, "stale registry gate calls RebuildAssetMaps"),
    ("pending_lookup_soul", 0x144E2DBEF, 0x144C67FE0, "pending query looks up SoulCache +0x320"),
    ("apply_reset_round_totals", 0x144E29BC9, 0x144E365B0, "ApplyPending resets ActiveRoundTotals"),
    ("apply_refresh_maps", 0x144E29C20, 0x144E29DA0, "ApplyPending stale gate calls RebuildAssetMaps"),
    ("apply_lookup_soul", 0x144E29C2F, 0x144C67FE0, "ApplyPending looks up SoulCache +0x320"),
    ("apply_accumulate_round", 0x144E29C56, 0x144E36190, "ApplyPending accumulates NextRoundEffect"),
    ("apply_init_output_elem", 0x144E29C9C, 0x144E27570, "ApplyPending initializes 0x18-byte output element"),
    ("apply_copy_candidates", 0x144E29CB9, 0x144CEE780, "ApplyPending copies draw candidates TArray"),
    ("apply_broadcast_modifiers", 0x144E29D8B, 0x142302EB0, "ApplyPending broadcasts OnSoulModifiersChanged +0x68"),
    ("clear_reset_round_totals", 0x144E2CD40, 0x144E365B0, "ClearRoundEffects resets ActiveRoundTotals"),
    ("clear_broadcast_modifiers", 0x144E2CD55, 0x142302EB0, "ClearRoundEffects broadcasts OnSoulModifiersChanged"),
    ("round_resolve_soft_object", 0x144E361FD, 0x1414AE5B0, "AccumulateRoundEffect resolves boost soft object"),
    ("round_load_soft_object", 0x144E3621B, 0x1414D5A90, "AccumulateRoundEffect loads unresolved soft object"),
    ("round_re_resolve_soft", 0x144E36224, 0x1414AE5B0, "AccumulateRoundEffect re-resolves soft object"),
    ("round_drink_class", 0x144E36237, 0x144CECEA0, "AccumulateRoundEffect checks BCS_DrinkDataAsset class"),
    ("round_map_find_or_add", 0x144E36300, 0x141D97970, "AccumulateRoundEffect TMap find-or-add default 1.0f"),
    ("round_totals_map_equality", 0x144E36175, 0x144E363B0, "RoundTotalsEqual compares embedded TMap"),
    ("recalc_refresh_maps", 0x144E324E5, 0x144E29DA0, "RecalcPassiveTotals stale gate calls RebuildAssetMaps"),
    ("recalc_pass1_lookup", 0x144E326E1, 0x144C67FE0, "RecalcPassiveTotals pass 1 soul lookup"),
    ("recalc_pass1_tset_add", 0x144E32727, 0x1411DC8A0, "RecalcPassiveTotals pass 1 inserts superseded FName"),
    ("recalc_pass2_lookup", 0x144E32935, 0x144C67FE0, "RecalcPassiveTotals pass 2 soul lookup"),
    ("recalc_accumulate_passive", 0x144E3295B, 0x144E36350, "RecalcPassiveTotals pass 2 accumulates PassiveEffect"),
    ("recalc_compare_cached", 0x144E32995, 0x144E36140, "RecalcPassiveTotals compares computed vs cached totals"),
    ("recalc_copy_map_cached", 0x144E329CB, 0x141189300, "RecalcPassiveTotals copies computed TMap into cache"),
    ("recalc_broadcast_modifiers", 0x144E329E0, 0x142302EB0, "RecalcPassiveTotals broadcasts OnSoulModifiersChanged when changed+notify"),
    ("reset_clear_search_assignments", 0x144E346BB, 0x144E2A9C0, "ResetRunStateImpl resets SearchAssignments +0x140"),
    ("reset_reset_round_totals", 0x144E346C7, 0x144E365B0, "ResetRunStateImpl resets ActiveRoundTotals"),
    ("reset_recalc_passive", 0x144E346D8, 0x144E32490, "ResetRunStateImpl recalcs passive totals with notify=0"),
    ("restore_trim_last5_memmove", 0x144E323FB, 0x1467D653B, "RestoreFromSave keeps last 5 RecentAcquiredSoulIDs"),
    ("restore_clear_search_assignments", 0x144E3242A, 0x144E2A9C0, "RestoreFromSave resets SearchAssignments +0x140"),
    ("restore_reset_round_totals", 0x144E32436, 0x144E365B0, "RestoreFromSave resets ActiveRoundTotals"),
    ("restore_recalc_passive", 0x144E32448, 0x144E32490, "RestoreFromSave recalcs passive totals with notify=0"),
    ("restore_broadcast_key_items", 0x144E32455, 0x142302EB0, "RestoreFromSave broadcasts OnKeyItemsChanged +0x58"),
    ("restore_broadcast_modifiers", 0x144E32462, 0x142302EB0, "RestoreFromSave broadcasts OnSoulModifiersChanged +0x68"),
    ("registry_soul_class", 0x144E2A014, 0x144D063E0, "RebuildAssetMaps filters SoulCache entries by BCS_SoulDataAsset"),
    ("registry_keyitem_class", 0x144E2A192, 0x144D053B0, "RebuildAssetMaps filters KeyItemCache entries by BCS_KeyItemDataAsset"),
    ("external_apply_caller", 0x144DEBBCB, 0x144E29B90, "sole direct rel32 caller of ApplyPendingNextRoundEffects found in .text; enclosing phase not decoded"),
]

PUBLIC_API_META = [
    {
        "name": "GetFreeChangeCount",
        "wrapper_key": "GetFreeChangeCount",
        "impl_key": "impl_GetFreeChangeCount",
        "return_kind": "int32",
        "expression": "i32[this+0x2b4] + i32[this+0x24c] (ActiveRoundTotals.FreeChangeCountBonus + CachedPassiveTotals.FreeChangeCountBonus)",
        "summary": "Wrapper calls 0x144e2da80; returns the sum of active-round and cached-passive free-change bonuses.",
    },
    {
        "name": "GetHandLimitBonus",
        "wrapper_key": "GetHandLimitBonus",
        "impl_key": None,
        "return_kind": "int32",
        "expression": "i32[this+0x250] (CachedPassiveTotals.HandLimitBonus)",
        "summary": "Inline wrapper; reads cached passive hand-limit bonus directly (no recompute or registry refresh).",
    },
    {
        "name": "GetPassiveAlcoholMaxBonus",
        "wrapper_key": "GetPassiveAlcoholMaxBonus",
        "impl_key": None,
        "return_kind": "int32",
        "expression": "i32[this+0x248] (CachedPassiveTotals.AlcoholMaxBonus)",
        "summary": "Inline wrapper; reads cached passive alcohol-max bonus directly.",
    },
    {
        "name": "GetPassiveTotals",
        "wrapper_key": "GetPassiveTotals",
        "impl_key": None,
        "return_kind": "BCS_SoulModifierTotals",
        "expression": "snapshot(copy) of CachedPassiveTotals at this+0x248 (size 0x68)",
        "summary": "Stages fields +0x248..+0x258 and deep-copies TMap +0x260, then assigns the struct to the output return slot.",
    },
    {
        "name": "GetPendingNextRoundAlcoholMaxBonus",
        "wrapper_key": "GetPendingNextRoundAlcoholMaxBonus",
        "impl_key": "impl_GetPendingNextRoundAlcoholMaxBonus",
        "return_kind": "int32",
        "expression": "sum over PendingNextRoundSoulIDs[this+0x108] of resolved soul.NextRoundEffect.AlcoholMaxBonus ([soul+0x1e0])",
        "summary": "Wrapper calls 0x144e2db80; refreshes SoulCache if the registry gate is stale, resolves each pending FName, skips missing/null entries, and sums NextRoundEffect.AlcoholMaxBonus per list entry (duplicates counted).",
    },
    {
        "name": "GetRoundAlcoholMaxBonus",
        "wrapper_key": "GetRoundAlcoholMaxBonus",
        "impl_key": None,
        "return_kind": "int32",
        "expression": "i32[this+0x2b0] (ActiveRoundTotals.AlcoholMaxBonus)",
        "summary": "Inline wrapper; reads active-round alcohol-max bonus directly.",
    },
    {
        "name": "GetRoundCoinGainedMultiplier",
        "wrapper_key": "GetRoundCoinGainedMultiplier",
        "impl_key": None,
        "return_kind": "float32",
        "expression": "f32[this+0x2c0] (ActiveRoundTotals.CoinGainedMultiplier)",
        "summary": "Inline wrapper; reads active-round coin multiplier directly.",
    },
    {
        "name": "GetRoundTotals",
        "wrapper_key": "GetRoundTotals",
        "impl_key": None,
        "return_kind": "BCS_SoulModifierTotals",
        "expression": "snapshot(copy) of ActiveRoundTotals at this+0x2b0 (size 0x68)",
        "summary": "Stages fields +0x2b0..+0x2c0 and deep-copies TMap +0x2c8, then assigns the struct to the output return slot.",
    },
    {
        "name": "IsRoundEffectsActive",
        "wrapper_key": "IsRoundEffectsActive",
        "impl_key": None,
        "return_kind": "bool",
        "expression": "byte[this+0x318] != 0",
        "summary": "Inline wrapper; returns native active-round-effects flag at +0x318.",
    },
]

LAYOUT = {
    "BCS_SoulModifierTotals": {
        "size": "0x68",
        "fields": [
            {"offset": "0x00", "type": "int32", "name": "AlcoholMaxBonus"},
            {"offset": "0x04", "type": "int32", "name": "FreeChangeCountBonus"},
            {"offset": "0x08", "type": "int32", "name": "HandLimitBonus"},
            {"offset": "0x0c", "type": "int32", "name": "RequiredAlcoholOffset"},
            {"offset": "0x10", "type": "float32", "name": "CoinGainedMultiplier", "default": 1.0},
            {"offset": "0x18", "type": "TMap<int32,float32>", "name": "SpecialDrinkRates", "default_entry": 1.0},
        ],
        "map_entry_stride": 16,
        "map_entry_fields": {"key_int32": "0x00", "value_float32": "0x04"},
    },
    "BCS_SoulPassiveEffect": {
        "observed_fields_used": [
            {"offset": "0x00", "type": "int32", "name": "AlcoholMaxBonus"},
            {"offset": "0x04", "type": "int32", "name": "FreeChangeCountBonus"},
            {"offset": "0x08", "type": "int32", "name": "HandLimitBonus"},
        ],
        "note": "Accumulator 0x144e36350 reads only the three int32 fields at +0/+4/+8.",
    },
    "BCS_SoulNextRoundEffect": {
        "size": "0x38",
        "fields": [
            {"offset": "0x00", "type": "float32", "name": "CoinGainedMultiplier", "default": 1.0,
             "evidence": "0x144e361ad-0x144e361b6 multiplies acc+0x10; 0x144e36370 compares effect+0 to 1.0f (0x146926338) with 1e-8f epsilon (0x14693de04)"},
            {"offset": "0x04", "type": "int32", "name": "FreeChangeCountBonus"},
            {"offset": "0x08", "type": "int32", "name": "AlcoholMaxBonus"},
            {"offset": "0x0c", "type": "int32", "name": "RequiredAlcoholOffset"},
            {"offset": "0x10", "type": "int32", "name": "DrawSkillItemCount"},
            {"offset": "0x18", "type": "TArray<BCS_SoulSkillItemCandidate>", "name": "DrawSkillItemCandidates", "element_stride": "0x30"},
            {"offset": "0x28", "type": "TArray<BCS_SoulDrinkRateBoost>", "name": "SpecialDrinkRateBoosts", "element_stride": "0x30"},
        ],
        "boost_element_fields": [
            {"offset": "0x00", "type": "FSoftObjectPtr/weak+load", "name": "Drink", "note": "resolved via 0x1414ae5b0; if null and +0x08 nonzero loaded via 0x1414d5a90 then resolved again"},
            {"offset": "0x28", "type": "float32", "name": "RateMultiplier"},
        ],
    },
    "BCS_SoulDataAsset": {
        "fields": [
            {"offset": "0x30", "type": "bool/byte", "name": "bIsEnabled", "evidence": "RebuildAssetMaps checks byte [asset+0x30] != 0"},
            {"offset": "0x34", "type": "FName(8 bytes)", "name": "SoulID", "evidence": "SoulCache key; skipped if packed FName==0"},
            {"offset": "0x158", "type": "TArray<FName> ptr", "name": "SupersedesSoulIDs"},
            {"offset": "0x160", "type": "int32 count", "name": "SupersedesSoulIDs.Num"},
            {"offset": "0x1c8", "type": "BCS_SoulPassiveEffect", "name": "PassiveEffect"},
            {"offset": "0x1d8", "type": "BCS_SoulNextRoundEffect", "name": "NextRoundEffect"},
        ],
    },
    "BCS_SoulSubsystem": {
        "fields": [
            {"offset": "0x58", "type": "multicast delegate", "name": "OnKeyItemsChanged", "evidence": "reflection property order + broadcast sites"},
            {"offset": "0x68", "type": "multicast delegate", "name": "OnSoulModifiersChanged", "evidence": "reflection property order + broadcast sites"},
            {"offset": "0x78", "type": "TMap<FName,int32>", "name": "AcquiredSoulCounts", "entry_stride": "0x14", "key_offset": "0x00", "count_offset": "0x08"},
            {"offset": "0xc8", "type": "TArray<FName>", "name": "OwnedKeyItemIDs"},
            {"offset": "0xd8", "type": "TArray<FName>", "name": "EverAcquiredKeyItemIDs"},
            {"offset": "0xe8", "type": "TArray<FName>", "name": "KeyItemsReturnedThisWin"},
            {"offset": "0xf8", "type": "TArray<FName>", "name": "KeyItemsSpitThisWin"},
            {"offset": "0x108", "type": "TArray<FName>", "name": "PendingNextRoundSoulIDs"},
            {"offset": "0x118", "type": "TArray<FName>", "name": "RecentAcquiredSoulIDs"},
            {"offset": "0x128/0x130", "type": "int32+ptr", "name": "LastAcquireTrickChanges"},
            {"offset": "0x140", "type": "TMap<enum,FName>", "name": "SearchAssignments"},
            {"offset": "0x248", "type": "BCS_SoulModifierTotals", "name": "CachedPassiveTotals"},
            {"offset": "0x2b0", "type": "BCS_SoulModifierTotals", "name": "ActiveRoundTotals"},
            {"offset": "0x318", "type": "bool/byte", "name": "active_round_effects_flag (native, unnamed in reflection list)", "evidence": "written by ApplyPending/ClearRound/Restore/Reset, read by IsRoundEffectsActive"},
            {"offset": "0x31a", "type": "bool/byte", "name": "advance_approval_flag (native)", "evidence": "cleared by Restore/Reset; set by 0x144e29b80 per owner U15"},
            {"offset": "0x320", "type": "TMap<FName,UObject*>", "name": "SoulCache"},
            {"offset": "0x370", "type": "TMap<FName,UObject*>", "name": "KeyItemCache"},
            {"offset": "0x3c0", "type": "bool/byte", "name": "asset_maps_built_flag", "evidence": "set to 1 by RebuildAssetMaps"},
            {"offset": "0x3c1", "type": "bool/byte", "name": "cached_demobuild_result", "evidence": "set to 0x144480680() (false) by RebuildAssetMaps"},
        ],
    },
    "ApplyPendingNextRoundEffects_output_element": {
        "size": "0x18",
        "fields": [
            {"offset": "0x00", "type": "int32", "name": "DrawSkillItemCount", "gate": "emitted only when effect.DrawSkillItemCount > 0"},
            {"offset": "0x08", "type": "TArray<BCS_SoulSkillItemCandidate (stride 0x30)>", "name": "DrawSkillItemCandidates", "note": "copied from NextRoundEffect+0x18 via helpers 0x144e27570 / 0x144cee780"},
        ],
    },
    "BCS_SaveGame_effect_subset": {
        "fields": [
            {"offset": "0x1f0", "type": "TMap<FName,int32>", "name": "AcquiredSoulCounts"},
            {"offset": "0x240", "type": "TArray<FName>", "name": "OwnedKeyItemIDs (WriteToSave compacts out KeyItemsReturnedThisWin)"},
            {"offset": "0x250", "type": "TArray<FName>", "name": "EverAcquiredKeyItemIDs"},
            {"offset": "0x260", "type": "TArray<FName>", "name": "PendingNextRoundSoulIDs"},
            {"offset": "0x270", "type": "TArray<FName>", "name": "RecentAcquiredSoulIDs"},
        ],
        "not_persisted_by_WriteToSave": ["CachedPassiveTotals", "ActiveRoundTotals", "active_round_effects_flag +0x318"],
    },
}

RULES = {
    "wrapper_abi": {
        "public_ufunctions": "rcx=this, rdx=blueprint frame, r8=out. The wrapper bumps qword [rdx+0x20] by (old!=0)+old, then either reads a direct field into [r8] or calls the internal implementation and stores eax/al to [r8].",
        "internal_helpers": "Internal implementations receive rcx=this; ApplyPendingNextRoundEffects(this, out_array) returns out_array in rax; RecalcPassiveTotals(this, notify_byte) returns changed bool in al; Restore/Write take rcx=this, rdx=SaveGame.",
    },
    "defaults": {
        "all_ints": 0,
        "coin_gained_multiplier": 1.0,
        "special_drink_rates": {},
        "evidence": "DefaultTotals 0x144e365b0 zeroes +0x0/+0x8 qwords, writes 1.0f at +0x10, and resets TMap +0x18.",
    },
    "field_equality": {
        "routine": "0x144e36140",
        "rule": "Compares dword +0x00,+0x04,+0x08,+0x0c, float +0x10 (ucomiss), then TMap equality 0x144e363b0 over (key int32, value float32) entries.",
    },
    "active_flag": {
        "offset": "0x318",
        "rule": "IsRoundEffectsActive reads byte != 0. ApplyPendingNextRoundEffects sets it to 1 unconditionally; ClearRoundEffects, RestoreFromSave and ResetRunStateImpl set it to 0.",
    },
    "getters": {
        "GetFreeChangeCount": "i32(CachedPassiveTotals.FreeChangeCountBonus + ActiveRoundTotals.FreeChangeCountBonus), via 0x144e2da80",
        "GetHandLimitBonus": "i32[this+0x250]",
        "GetPassiveAlcoholMaxBonus": "i32[this+0x248]",
        "GetPassiveTotals": "deep snapshot copy of CachedPassiveTotals (fields +0x248..+0x258, TMap +0x260)",
        "GetPendingNextRoundAlcoholMaxBonus": "For each FName in PendingNextRoundSoulIDs (+0x108): refresh SoulCache via 0x144e29da0 if (byte[+0x3c0]==0 || cached +0x3c1 != DemoBuild()), lookup key in SoulCache (+0x320) via 0x144c67fe0, skip if missing/null, add i32[slot_value+0x1e0] (NextRoundEffect.AlcoholMaxBonus). Duplicate names are summed per list entry. The query does not require round effects active and reads no round totals.",
        "GetRoundAlcoholMaxBonus": "i32[this+0x2b0]",
        "GetRoundCoinGainedMultiplier": "f32[this+0x2c0]",
        "GetRoundTotals": "deep snapshot copy of ActiveRoundTotals (fields +0x2b0..+0x2c0, TMap +0x2c8)",
        "IsRoundEffectsActive": "bool(byte[this+0x318])",
    },
    "registry_gate": {
        "DemoBuild": "0x144480680 returns false (32 c0 c3 cc).",
        "rule": "Stale when byte[this+0x3c0]==0 OR byte[this+0x3c1] != DemoBuild(). RebuildAssetMaps 0x144e29da0 sets +0x3c0=1 and +0x3c1=DemoBuild() (0), clears/rebuilds SoulCache +0x320 from BCS_SoulDataAsset assets (class 0x144d063e0, requires byte[asset+0x30]!=0 and nonzero SoulID FName at asset+0x34) and KeyItemCache +0x370 from BCS_KeyItemDataAsset assets.",
        "gate_sites": ["0x144e2dbc0 (pending query loop)", "0x144e29c00 (ApplyPending loop)", "0x144e326af (Recalc pass 1)", "0x144e32904 (Recalc pass 2)"],
    },
    "passive_accumulator_0x144e36350": {
        "rule": "acc+0 += eff+0; acc+4 += eff+4; acc+8 += eff+8 (32-bit adds). Ignores RequiredAlcoholOffset, CoinGainedMultiplier and SpecialDrinkRates; accumulator initialized with zeros and coin=1.0f and empty map.",
    },
    "recalc_passive_0x144e32490": {
        "gate": "At entry, refresh asset maps when stale (same gate).",
        "pass1": "Iterate AcquiredSoulCounts map (+0x78, stride 0x14). For each entry with count [entry+0x08] > 0, resolve SoulID via SoulCache. For each FName in soul.SupersedesSoulIDs (soul+0x158 ptr, +0x160 count), if target != own key insert it into a temporary TSet<FName>.",
        "pass2": "Iterate AcquiredSoulCounts entries with count > 0. Skip entries whose key is in the superseded TSet. Resolve soul; if missing/null skip. Loop exactly count times, calling passive accumulator with soul+0x1c8.",
        "publish": "Compare computed totals (ints zero, coin 1.0f, map default/empty) against CachedPassiveTotals +0x248 via 0x144e36140. If equal: return false with no mutation and no broadcast. If different: copy four ints, float +0x10 and deep-copy TMap into +0x248; broadcast OnSoulModifiersChanged +0x68 only if notify byte (dl) != 0; return true.",
        "notes": "A zero-count or negative-count entry is ignored in both passes, so it cannot supersede other souls. Acquired count multiplies passive contribution (applied count times). Suppression happens even if the suppressing soul has a zero passive effect.",
    },
    "round_accumulator_0x144e36190": {
        "rule": "acc+0 (AlcoholMaxBonus) += effect+8; acc+0xc (RequiredAlcoholOffset) += effect+0xc; acc+4 (FreeChangeCountBonus) += effect+4; acc+0x10 (CoinGainedMultiplier) = f32(acc+0x10 * effect+0). acc+8 HandLimitBonus is not touched.",
        "special_drink_boosts": "Iterate effect.SpecialDrinkRateBoosts (effect+0x28 ptr, +0x30 count, stride 0x30). Skip element when [elem+0x08]==0. Resolve soft object at elem+0 via 0x1414ae5b0; if null and [elem+0x08]!=0, load via 0x1414d5a90 and resolve again; skip if still null. Require object IsA BCS_DrinkDataAsset (class 0x144cecea0 via obj+0x10). Key = i32[obj+0x34] (DrinkID); skip if key == 0. Find-or-add acc.SpecialDrinkRates (TMap at acc+0x18) with default 1.0f, then multiply entry's float value at entry+0x04 by f32[elem+0x28] (RateMultiplier). Duplicate DrinkIDs multiply sequentially; map starts empty (missing lookup default 1.0f).",
    },
    "special_drink_lookup_0x144e2e120": {
        "rule": "Reads TMap at subsystem+0x2c8 (ActiveRoundTotals.SpecialDrinkRates), key edx int32; returns stored float if found, otherwise 1.0f constant 0x146926338.",
    },
    "apply_pending_0x144e29b90": {
        "steps": [
            "Zero caller-provided output TArray (ptr/count/capacity).",
            "Reset ActiveRoundTotals at this+0x2b0 via 0x144e365b0 (zeros, coin=1.0f, empty map).",
            "For each FName in PendingNextRoundSoulIDs +0x108 in order: refresh asset maps if stale; lookup soul in SoulCache; skip missing/null; effect=&soul+0x1d8; accumulate into ActiveRoundTotals via 0x144e36190.",
            "If effect.DrawSkillItemCount (+0x10) > 0: append a 0x18-byte output element {+0x00 int32 DrawSkillItemCount; +0x08 TArray<0x30-byte candidate> copied from effect+0x18}. If DrawSkillItemCount <= 0, no output element is appended even when candidates exist.",
            "Clear PendingNextRoundSoulIDs (count=0 and free backing when capacity != 0).",
            "Set byte this+0x318 = 1 unconditionally (even for an empty pending list).",
            "Broadcast OnSoulModifiersChanged at this+0x68 via 0x142302eb0.",
            "Return output TArray pointer in rax.",
        ],
        "notes": "Iteration is per pending list entry, so duplicates accumulate and emit duplicate draw records. Draw counts/candidates are not merged into ActiveRoundTotals.",
    },
    "clear_round_0x144e2cd30": {
        "steps": [
            "Reset ActiveRoundTotals +0x2b0 via 0x144e365b0.",
            "Set byte this+0x318 = 0.",
            "Broadcast OnSoulModifiersChanged at this+0x68 via 0x142302eb0.",
        ],
        "notes": "PendingNextRoundSoulIDs and CachedPassiveTotals are untouched.",
    },
    "save_restore_effect_lifecycle": {
        "write_0x144e35e90": "Return immediately if SaveGame==null. Copy AcquiredSoulCounts +0x78 -> save+0x1f0; OwnedKeyItemIDs +0xc8 -> save+0x240 then compact out keys present in KeyItemsReturnedThisWin +0xe8; EverAcquiredKeyItemIDs +0xd8 -> save+0x250; PendingNextRoundSoulIDs +0x108 -> save+0x260; RecentAcquiredSoulIDs +0x118 -> save+0x270. CachedPassiveTotals, ActiveRoundTotals and +0x318 are not written.",
        "restore_0x144e31ec0": "Reset AcquiredSoulCounts, key-item arrays, pending/recent arrays, LastAcquireTrickChanges, approval byte +0x31a=0. If SaveGame!=null load save+0x1f0 -> +0x78, append non-null save+0x240 -> +0xc8, save+0x250 -> +0xd8, save+0x260 -> +0x108, save+0x270 -> +0x118 while trimming Recent to its last 5 entries after each append. Then reset SearchAssignments via 0x144e2a9c0, reset ActiveRoundTotals, set +0x318=0, call RecalcPassiveTotals(this, notify=0), and broadcast OnKeyItemsChanged +0x58 then OnSoulModifiersChanged +0x68. A null SaveGame joins the same tail reset/recalc/broadcast path.",
        "reset_0x144e344b0": "Clears the same state (map, key arrays, pending/recent, +0x31a=0, LastAcquireTrickChanges), resets SearchAssignments +0x140 via 0x144e2a9c0, resets ActiveRoundTotals, sets +0x318=0, recalcs passive totals with notify=0, and broadcasts +0x58 then +0x68.",
    },
}

CAVEATS = [
    {
        "id": "C05",
        "status": "outside_this_slice_but_aggregation_recovered",
        "note": "Owner caveat C05 is the U11 SelfDestructTrick/EscapeSpecialSouls battle/drink combination math. This slice recovers the SoulSubsystem passive/round aggregation and query arithmetic that such consumers would read, but does not decode those battle/drink consumer bodies; C05 consumption math remains open for its owner.",
    },
    {
        "id": "C06",
        "status": "outside_this_slice",
        "note": "Owner caveat C06 is the U17 ResultIndex constructor 0x144479600 (default Value=1 inferred from propertyless serialization). This slice is limited to BCS_SoulSubsystem effect totals/queries and does not address ResultIndex.",
    },
    {
        "id": "C07",
        "status": "outside_this_slice",
        "note": "Owner caveat C07 is U18 native reward-effect bodies and the reward-reject chain. This slice recovers SoulSubsystem passive/round aggregation and its save/restore lifecycle, not reward-effect slot execution; agent-35/54 helper deliverables cover that area separately.",
    },
    {
        "id": "H01",
        "status": "hypothesis_cooked_default",
        "note": "Cooked souls.json omits bIsEnabled for all 54 assets; RebuildAssetMaps requires byte[asset+0x30]!=0. The assumption that omission decodes the native default true is a hypothesis (UE default-value omission); this slice verifies the runtime filter byte, not the CDO default.",
    },
    {
        "id": "H02",
        "status": "static_recovery_no_unicorn",
        "note": "Recovery is from raw exe byte anchors, 23 full function SHA-256 digests, rel32 call targets, name-table pairs, disassembly, and deterministic model vectors. No Unicorn emulation or live game process trace was run in this slice; console/host runtime integration remains pending.",
    },
    {
        "id": "H03",
        "status": "consumer_xref_undecoded",
        "note": "The sole direct rel32 call site to ApplyPendingNextRoundEffects found by scanning .text is 0x144debbcb (verified by rel32 check; outside the helper bodies hashed here); the enclosing caller's phase/naming was not decoded in this slice. Active flag and round totals are the native contract for that caller.",
    },
]


def sha256_hex(blob: bytes) -> str:
    return hashlib.sha256(blob).hexdigest()


class PEImage:
    """Minimal PE32+ VA reader for the shipping executable."""

    def __init__(self, raw: bytes) -> None:
        self.raw = raw
        if len(raw) < 0x100 or raw[:2] != b"MZ":
            raise ValueError("not a PE image")
        pe_off = struct.unpack_from("<I", raw, 0x3C)[0]
        if raw[pe_off : pe_off + 4] != b"PE\0\0":
            raise ValueError("missing PE signature")
        nsec = struct.unpack_from("<H", raw, pe_off + 6)[0]
        opt_size = struct.unpack_from("<H", raw, pe_off + 20)[0]
        opt = pe_off + 24
        magic = struct.unpack_from("<H", raw, opt)[0]
        if magic != 0x20B:
            raise ValueError(f"unexpected PE optional header magic {magic:#x}")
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

    def read_cstr(self, va: int, max_len: int = 128) -> str | None:
        blob = self.read_va(va, max_len)
        if blob is None:
            return None
        out = blob.split(b"\0", 1)[0]
        try:
            return out.decode("ascii")
        except UnicodeDecodeError:
            return None


# ---------------------------------------------------------------------------
# Deterministic arithmetic model of the recovered rules (used to evaluate the
# committed vectors; tests independently reimplement the same rules).
# ---------------------------------------------------------------------------


def i32(value: int) -> int:
    value &= 0xFFFFFFFF
    return value - 0x100000000 if value >= 0x80000000 else value


def f32(value: float | int) -> float:
    return struct.unpack("<f", struct.pack("<f", float(value)))[0]


def f32_bits(value: float | int) -> int:
    return struct.unpack("<I", struct.pack("<f", float(value)))[0]


def default_totals() -> dict:
    return {
        "alcohol_max_bonus": 0,
        "free_change_count_bonus": 0,
        "hand_limit_bonus": 0,
        "required_alcohol_offset": 0,
        "coin_gained_multiplier": f32(1.0),
        "special_drink_rates": {},
    }


def parse_rates(rates: object) -> dict[int, float]:
    out: dict[int, float] = {}
    if not rates:
        return out
    if isinstance(rates, dict):
        items = rates.items()
    else:
        items = []  # type: ignore[assignment]
    for key, value in items:
        k = int(key)
        if k != 0:
            out[k] = f32(float(value))
    return out


def parse_totals(obj: dict | None) -> dict:
    base = default_totals()
    if not obj:
        return base
    for key in ("alcohol_max_bonus", "free_change_count_bonus", "hand_limit_bonus", "required_alcohol_offset"):
        base[key] = i32(int(obj.get(key, 0)))
    base["coin_gained_multiplier"] = f32(float(obj.get("coin_gained_multiplier", 1.0)))
    base["special_drink_rates"] = parse_rates(obj.get("special_drink_rates"))
    return base


def serialize_totals(totals: dict) -> dict:
    return {
        "alcohol_max_bonus": i32(int(totals["alcohol_max_bonus"])),
        "free_change_count_bonus": i32(int(totals["free_change_count_bonus"])),
        "hand_limit_bonus": i32(int(totals["hand_limit_bonus"])),
        "required_alcohol_offset": i32(int(totals["required_alcohol_offset"])),
        "coin_gained_multiplier": f32(totals["coin_gained_multiplier"]),
        "special_drink_rates": {
            str(key): f32(value) for key, value in sorted(totals.get("special_drink_rates", {}).items())
        },
    }


def parse_passive_effect(eff: dict | None) -> dict:
    eff = eff or {}
    return {
        "alcohol_max_bonus": i32(int(eff.get("alcohol_max_bonus", 0))),
        "free_change_count_bonus": i32(int(eff.get("free_change_count_bonus", 0))),
        "hand_limit_bonus": i32(int(eff.get("hand_limit_bonus", 0))),
    }


def parse_next_effect(eff: dict | None) -> dict:
    eff = eff or {}
    boosts = []
    for raw in eff.get("special_drink_rate_boosts") or []:
        boosts.append(
            {
                "resolved": bool(raw.get("resolved", True)),
                "drink_id": raw.get("drink_id"),
                "rate_multiplier": f32(float(raw.get("rate_multiplier", 1.0))),
            }
        )
    return {
        "coin_gained_multiplier": f32(float(eff.get("coin_gained_multiplier", 1.0))),
        "free_change_count_bonus": i32(int(eff.get("free_change_count_bonus", 0))),
        "alcohol_max_bonus": i32(int(eff.get("alcohol_max_bonus", 0))),
        "required_alcohol_offset": i32(int(eff.get("required_alcohol_offset", 0))),
        "draw_skill_item_count": i32(int(eff.get("draw_skill_item_count", 0))),
        "draw_skill_item_candidates": copy.deepcopy(eff.get("draw_skill_item_candidates") or []),
        "special_drink_rate_boosts": boosts,
    }


def parse_catalog(raw_catalog: dict) -> dict:
    catalog = {}
    for name, entry in raw_catalog.items():
        catalog[name] = {
            "passive": parse_passive_effect(entry.get("passive")),
            "next_round": parse_next_effect(entry.get("next_round")),
            "supersedes": list(entry.get("supersedes") or []),
        }
    return catalog


def accumulate_passive(acc: dict, eff: dict) -> None:
    acc["alcohol_max_bonus"] = i32(acc["alcohol_max_bonus"] + eff["alcohol_max_bonus"])
    acc["free_change_count_bonus"] = i32(acc["free_change_count_bonus"] + eff["free_change_count_bonus"])
    acc["hand_limit_bonus"] = i32(acc["hand_limit_bonus"] + eff["hand_limit_bonus"])


def accumulate_round(acc: dict, eff: dict) -> None:
    acc["alcohol_max_bonus"] = i32(acc["alcohol_max_bonus"] + eff["alcohol_max_bonus"])
    acc["required_alcohol_offset"] = i32(acc["required_alcohol_offset"] + eff["required_alcohol_offset"])
    acc["free_change_count_bonus"] = i32(acc["free_change_count_bonus"] + eff["free_change_count_bonus"])
    acc["coin_gained_multiplier"] = f32(acc["coin_gained_multiplier"] * eff["coin_gained_multiplier"])
    for boost in eff["special_drink_rate_boosts"]:
        if not boost["resolved"]:
            continue
        did = boost["drink_id"]
        if did is None:
            continue
        did = int(did)
        if did == 0:
            continue
        cur = acc["special_drink_rates"].get(did, f32(1.0))
        acc["special_drink_rates"][did] = f32(cur * boost["rate_multiplier"])


def get_direct(passive: dict, active_round: dict, active_flag: bool) -> dict:
    return {
        "get_passive_alcohol_max_bonus": i32(passive["alcohol_max_bonus"]),
        "get_hand_limit_bonus": i32(passive["hand_limit_bonus"]),
        "get_round_alcohol_max_bonus": i32(active_round["alcohol_max_bonus"]),
        "get_round_coin_gained_multiplier": f32(active_round["coin_gained_multiplier"]),
        "is_round_effects_active": bool(active_flag),
        "get_free_change_count": i32(
            active_round["free_change_count_bonus"] + passive["free_change_count_bonus"]
        ),
        "get_passive_totals": serialize_totals(passive),
        "get_round_totals": serialize_totals(active_round),
    }


def recalc_passive(acquired: dict, catalog: dict, cached: dict, notify: int) -> dict:
    suppressed: set[str] = set()
    for name, count in acquired.items():
        if int(count) <= 0:
            continue
        soul = catalog.get(name)
        if soul is None:
            continue
        for target in soul["supersedes"]:
            if target != name:
                suppressed.add(target)
    local = default_totals()
    for name, count in acquired.items():
        if int(count) <= 0 or name in suppressed:
            continue
        soul = catalog.get(name)
        if soul is None:
            continue
        for _ in range(int(count)):
            accumulate_passive(local, soul["passive"])
    changed = serialize_totals(local) != serialize_totals(cached)
    if changed:
        new_cached = copy.deepcopy(local)
        broadcast = notify != 0
    else:
        new_cached = copy.deepcopy(cached)
        broadcast = False
    return {
        "totals": serialize_totals(new_cached),
        "changed": changed,
        "broadcast": bool(broadcast),
    }


def pending_alcohol_query(pending: list[str], catalog: dict) -> int:
    total = 0
    for name in pending:
        soul = catalog.get(name)
        if soul is None:
            continue
        total = i32(total + soul["next_round"]["alcohol_max_bonus"])
    return total


def apply_pending(pending: list[str], catalog: dict) -> dict:
    active_round = default_totals()
    output: list[dict] = []
    for name in pending:
        soul = catalog.get(name)
        if soul is None:
            continue
        eff = soul["next_round"]
        accumulate_round(active_round, eff)
        if eff["draw_skill_item_count"] > 0:
            output.append(
                {
                    "draw_skill_item_count": eff["draw_skill_item_count"],
                    "candidates": copy.deepcopy(eff["draw_skill_item_candidates"]),
                }
            )
    return {
        "round": serialize_totals(active_round),
        "output": output,
        "pending": [],
        "active": True,
        "broadcast": True,
    }


def clear_round(initial_active_round: dict, pending_before: list[str]) -> dict:
    return {
        "round": serialize_totals(default_totals()),
        "active": False,
        "broadcast": True,
        "pending": list(pending_before),
        "initial_round_was_nondefault": serialize_totals(parse_totals(initial_active_round)) != serialize_totals(default_totals()),
    }


def write_to_save_effect_fields(state: dict) -> dict:
    returned = set(state.get("key_items_returned_this_win", []))
    return {
        "save_acquired_soul_counts": {str(k): int(v) for k, v in sorted(state.get("acquired_soul_counts", {}).items())},
        "save_owned_key_item_ids": [k for k in state.get("owned_key_item_ids", []) if k not in returned],
        "save_ever_acquired_key_item_ids": list(state.get("ever_acquired_key_item_ids", [])),
        "save_pending_next_round_soul_ids": list(state.get("pending_next_round_soul_ids", [])),
        "save_recent_acquired_soul_ids": list(state.get("recent_acquired_soul_ids", [])),
        "persists_cached_passive_totals": False,
        "persists_active_round_totals": False,
        "persists_active_flag": False,
    }


def restore_from_save_effect_lifecycle(saved: dict | None, catalog: dict, previous_cached: dict) -> dict:
    saved = saved or {}
    recent: list[str] = []
    for item in saved.get("recent_acquired_soul_ids", []):
        if item is None:
            continue
        recent.append(item)
        while len(recent) - 5 > 0:
            del recent[0]
    acquired = {str(k): int(v) for k, v in (saved.get("acquired_soul_counts") or {}).items()}
    recalc = recalc_passive(acquired, catalog, parse_totals(previous_cached), 0)
    return {
        "cached_passive": recalc["totals"],
        "recalc_changed": recalc["changed"],
        "recalc_broadcast": recalc["broadcast"],
        "round": serialize_totals(default_totals()),
        "active": False,
        "pending": list(saved.get("pending_next_round_soul_ids", [])),
        "recent": recent,
        "search_assignments_cleared": True,
        "broadcasts": ["OnKeyItemsChanged", "OnSoulModifiersChanged"],
    }


def registry_gate(cases: list[dict]) -> list[bool]:
    out = []
    for case in cases:
        flag = bool(case.get("maps_built_flag", False))
        cached = int(case.get("cached_demobuild", 0))
        current_demobuild = int(case.get("current_demobuild", 0))
        out.append((not flag) or (cached != current_demobuild))
    return out


def eval_vector(kind: str, payload: dict) -> object:
    if kind == "defaults":
        return serialize_totals(default_totals())
    if kind == "getters":
        return get_direct(
            parse_totals(payload.get("cached_passive")),
            parse_totals(payload.get("active_round")),
            bool(payload.get("active_flag", False)),
        )
    if kind == "passive_accumulate":
        acc = parse_totals(payload.get("initial"))
        eff = parse_passive_effect(payload.get("effect"))
        for _ in range(int(payload.get("repeat", 1))):
            accumulate_passive(acc, eff)
        return serialize_totals(acc)
    if kind == "passive_recalc":
        return recalc_passive(
            payload.get("acquired_soul_counts", {}),
            parse_catalog(payload.get("catalog", {})),
            parse_totals(payload.get("cached_passive")),
            int(payload.get("notify", 0)),
        )
    if kind == "round_accumulate":
        acc = parse_totals(payload.get("initial"))
        catalog = parse_catalog(payload.get("catalog", {}))
        for effect_ref in payload.get("effects", []):
            if isinstance(effect_ref, str):
                eff = catalog[effect_ref]["next_round"]
            else:
                eff = parse_next_effect(effect_ref)
            accumulate_round(acc, eff)
        return serialize_totals(acc)
    if kind == "special_lookup":
        rates = parse_rates(payload.get("special_drink_rates"))
        return {
            str(key): f32(rates.get(int(key), f32(1.0))) for key in payload.get("lookup_keys", [])
        }
    if kind == "pending_alcohol_query":
        return pending_alcohol_query(
            payload.get("pending_next_round_soul_ids", []),
            parse_catalog(payload.get("catalog", {})),
        )
    if kind == "apply_pending":
        return apply_pending(
            payload.get("pending_next_round_soul_ids", []),
            parse_catalog(payload.get("catalog", {})),
        )
    if kind == "clear_round":
        return clear_round(
            payload.get("initial_active_round", {}),
            payload.get("pending_next_round_soul_ids", []),
        )
    if kind == "write_to_save":
        return write_to_save_effect_fields(payload)
    if kind == "restore_from_save":
        return restore_from_save_effect_lifecycle(
            payload.get("saved"),
            parse_catalog(payload.get("catalog", {})),
            payload.get("previous_cached_passive", {}),
        )
    if kind == "registry_gate":
        return registry_gate(payload.get("cases", []))
    raise ValueError(f"unknown vector kind: {kind}")


VECTORS = [
    {'id': 'defaults_zero_and_coin_one',
     'kind': 'defaults',
     'note': 'DefaultTotals 0x144e365b0 zeroes ints, sets coin=1.0f at +0x10, empty SpecialDrinkRates TMap.',
     'input': {},
     'expected': {'alcohol_max_bonus': 0,
                  'free_change_count_bonus': 0,
                  'hand_limit_bonus': 0,
                  'required_alcohol_offset': 0,
                  'coin_gained_multiplier': 1.0,
                  'special_drink_rates': {}}},
    {'id': 'direct_getters_and_free_change_sum',
     'kind': 'getters',
     'note': 'GetFreeChangeCount sums ActiveRoundTotals.FreeChangeCount (+0x2b4) and CachedPassiveTotals.FreeChangeCount '
             '(+0x24c); inline getters read their direct fields; totals getters deep-snapshot.',
     'input': {'cached_passive': {'alcohol_max_bonus': 5,
                                  'free_change_count_bonus': 2,
                                  'hand_limit_bonus': 1,
                                  'required_alcohol_offset': -3,
                                  'coin_gained_multiplier': 1.0,
                                  'special_drink_rates': {'50': 1.5}},
               'active_round': {'alcohol_max_bonus': 6,
                                'free_change_count_bonus': 1,
                                'hand_limit_bonus': 0,
                                'required_alcohol_offset': -3,
                                'coin_gained_multiplier': 2.0,
                                'special_drink_rates': {'100': 2.0}},
               'active_flag': True},
     'expected': {'get_passive_alcohol_max_bonus': 5,
                  'get_hand_limit_bonus': 1,
                  'get_round_alcohol_max_bonus': 6,
                  'get_round_coin_gained_multiplier': 2.0,
                  'is_round_effects_active': True,
                  'get_free_change_count': 3,
                  'get_passive_totals': {'alcohol_max_bonus': 5,
                                         'free_change_count_bonus': 2,
                                         'hand_limit_bonus': 1,
                                         'required_alcohol_offset': -3,
                                         'coin_gained_multiplier': 1.0,
                                         'special_drink_rates': {'50': 1.5}},
                  'get_round_totals': {'alcohol_max_bonus': 6,
                                       'free_change_count_bonus': 1,
                                       'hand_limit_bonus': 0,
                                       'required_alcohol_offset': -3,
                                       'coin_gained_multiplier': 2.0,
                                       'special_drink_rates': {'100': 2.0}}}},
    {'id': 'get_free_change_count_int32_wrap',
     'kind': 'getters',
     'note': 'GetFreeChangeCount impl uses 32-bit add eax,[rcx+0x24c]; 0x7fffffff + 1 wraps to 0x80000000 (-2147483648) in '
             'int32 output.',
     'input': {'cached_passive': {'free_change_count_bonus': 2147483647},
               'active_round': {'free_change_count_bonus': 1},
               'active_flag': False},
     'expected': {'get_passive_alcohol_max_bonus': 0,
                  'get_hand_limit_bonus': 0,
                  'get_round_alcohol_max_bonus': 0,
                  'get_round_coin_gained_multiplier': 1.0,
                  'is_round_effects_active': False,
                  'get_free_change_count': -2147483648,
                  'get_passive_totals': {'alcohol_max_bonus': 0,
                                         'free_change_count_bonus': 2147483647,
                                         'hand_limit_bonus': 0,
                                         'required_alcohol_offset': 0,
                                         'coin_gained_multiplier': 1.0,
                                         'special_drink_rates': {}},
                  'get_round_totals': {'alcohol_max_bonus': 0,
                                       'free_change_count_bonus': 1,
                                       'hand_limit_bonus': 0,
                                       'required_alcohol_offset': 0,
                                       'coin_gained_multiplier': 1.0,
                                       'special_drink_rates': {}}}},
    {'id': 'passive_accumulate_three_ints_ignores_extra',
     'kind': 'passive_accumulate',
     'note': 'AccumulatePassiveEffect 0x144e36350 adds only +0/+4/+8; RequiredAlcoholOffset, coin multiplier and '
             'drink-rate map are untouched. Applied twice (repeat).',
     'input': {'repeat': 2,
               'initial': {'alcohol_max_bonus': 5,
                           'free_change_count_bonus': 2,
                           'hand_limit_bonus': 1,
                           'required_alcohol_offset': -3,
                           'coin_gained_multiplier': 2.0,
                           'special_drink_rates': {'50': 2.0}},
               'effect': {'alcohol_max_bonus': 5,
                          'free_change_count_bonus': 1,
                          'hand_limit_bonus': 0,
                          'required_alcohol_offset': 99,
                          'coin_gained_multiplier': 2.0,
                          'special_drink_rates': {'100': 9.0}}},
     'expected': {'alcohol_max_bonus': 15,
                  'free_change_count_bonus': 4,
                  'hand_limit_bonus': 1,
                  'required_alcohol_offset': -3,
                  'coin_gained_multiplier': 2.0,
                  'special_drink_rates': {'50': 2.0}}},
    {'id': 'passive_recalc_counts_multiply',
     'kind': 'passive_recalc',
     'note': 'RecalcPassiveTotals 0x144e32490 applies PassiveEffect once per AcquiredSoulCounts count (3x here), publishes '
             'differing totals and broadcasts only when notify!=0.',
     'input': {'acquired_soul_counts': {'A': 3},
               'catalog': {'A': {'passive': {'alcohol_max_bonus': 5, 'free_change_count_bonus': 1, 'hand_limit_bonus': 0}}},
               'cached_passive': {},
               'notify': 1},
     'expected': {'totals': {'alcohol_max_bonus': 15,
                             'free_change_count_bonus': 3,
                             'hand_limit_bonus': 0,
                             'required_alcohol_offset': 0,
                             'coin_gained_multiplier': 1.0,
                             'special_drink_rates': {}},
                  'changed': True,
                  'broadcast': True}},
    {'id': 'passive_recalc_supersedes_suppression',
     'kind': 'passive_recalc',
     'note': 'Pass 1 collects SupersedesSoulIDs of count>0 acquired souls into a TSet; pass 2 skips suppressed keys, so B '
             'is excluded and only A contributes.',
     'input': {'acquired_soul_counts': {'A': 1, 'B': 2},
               'catalog': {'A': {'passive': {'alcohol_max_bonus': 5}, 'supersedes': ['B']},
                           'B': {'passive': {'alcohol_max_bonus': 8}}},
               'cached_passive': {},
               'notify': 0},
     'expected': {'totals': {'alcohol_max_bonus': 5,
                             'free_change_count_bonus': 0,
                             'hand_limit_bonus': 0,
                             'required_alcohol_offset': 0,
                             'coin_gained_multiplier': 1.0,
                             'special_drink_rates': {}},
                  'changed': True,
                  'broadcast': False}},
    {'id': 'passive_recalc_supersedes_zero_passive',
     'kind': 'passive_recalc',
     'note': 'A soul with count>0 suppresses listed IDs even when its PassiveEffect is all zero; re-scanning A twice '
             'contributes nothing and default-equal totals are not rewritten.',
     'input': {'acquired_soul_counts': {'A': 2, 'B': 1},
               'catalog': {'A': {'passive': {}, 'supersedes': ['B']},
                           'B': {'passive': {'alcohol_max_bonus': 4, 'hand_limit_bonus': 1}}},
               'cached_passive': {},
               'notify': 1},
     'expected': {'totals': {'alcohol_max_bonus': 0,
                             'free_change_count_bonus': 0,
                             'hand_limit_bonus': 0,
                             'required_alcohol_offset': 0,
                             'coin_gained_multiplier': 1.0,
                             'special_drink_rates': {}},
                  'changed': False,
                  'broadcast': False}},
    {'id': 'passive_recalc_self_supersede_ignored',
     'kind': 'passive_recalc',
     'note': "Pass 1 compares each SupersedesSoulIDs FName against the soul's own map key (cmp [rbx],rax) and skips self; "
             'B is still suppressed.',
     'input': {'acquired_soul_counts': {'A': 1, 'B': 1},
               'catalog': {'A': {'passive': {'alcohol_max_bonus': 2}, 'supersedes': ['A', 'B']},
                           'B': {'passive': {'alcohol_max_bonus': 5}}},
               'cached_passive': {},
               'notify': 1},
     'expected': {'totals': {'alcohol_max_bonus': 2,
                             'free_change_count_bonus': 0,
                             'hand_limit_bonus': 0,
                             'required_alcohol_offset': 0,
                             'coin_gained_multiplier': 1.0,
                             'special_drink_rates': {}},
                  'changed': True,
                  'broadcast': True}},
    {'id': 'passive_recalc_zero_or_negative_count_ignored',
     'kind': 'passive_recalc',
     'note': 'Both passes require AcquiredSoulCounts entry count > 0 (jle skip); count 0 A does not suppress B, negative B '
             'is ignored, C contributes count 3.',
     'input': {'acquired_soul_counts': {'A': 0, 'B': -2, 'C': 3},
               'catalog': {'A': {'passive': {'alcohol_max_bonus': 5}, 'supersedes': ['B']},
                           'B': {'passive': {'hand_limit_bonus': 2}},
                           'C': {'passive': {'free_change_count_bonus': 1}}},
               'cached_passive': {},
               'notify': 1},
     'expected': {'totals': {'alcohol_max_bonus': 0,
                             'free_change_count_bonus': 3,
                             'hand_limit_bonus': 0,
                             'required_alcohol_offset': 0,
                             'coin_gained_multiplier': 1.0,
                             'special_drink_rates': {}},
                  'changed': True,
                  'broadcast': True}},
    {'id': 'passive_recalc_noop_unchanged_no_broadcast',
     'kind': 'passive_recalc',
     'note': 'When computed totals equal CachedPassiveTotals (0x144e36140), RecalcPassiveTotals returns false without '
             'mutating cache or broadcasting even with notify=1.',
     'input': {'acquired_soul_counts': {'A': 1},
               'catalog': {'A': {'passive': {'alcohol_max_bonus': 5}}},
               'cached_passive': {'alcohol_max_bonus': 5, 'coin_gained_multiplier': 1.0},
               'notify': 1},
     'expected': {'totals': {'alcohol_max_bonus': 5,
                             'free_change_count_bonus': 0,
                             'hand_limit_bonus': 0,
                             'required_alcohol_offset': 0,
                             'coin_gained_multiplier': 1.0,
                             'special_drink_rates': {}},
                  'changed': False,
                  'broadcast': False}},
    {'id': 'passive_recalc_changed_notify_zero_no_broadcast',
     'kind': 'passive_recalc',
     'note': 'Restore/Reset call RecalcPassiveTotals with notify=0 (dl=0): changed totals publish to +0x248 but '
             'OnSoulModifiersChanged is not broadcast by this routine.',
     'input': {'acquired_soul_counts': {'A': 2},
               'catalog': {'A': {'passive': {'alcohol_max_bonus': 5}}},
               'cached_passive': {},
               'notify': 0},
     'expected': {'totals': {'alcohol_max_bonus': 10,
                             'free_change_count_bonus': 0,
                             'hand_limit_bonus': 0,
                             'required_alcohol_offset': 0,
                             'coin_gained_multiplier': 1.0,
                             'special_drink_rates': {}},
                  'changed': True,
                  'broadcast': False}},
    {'id': 'round_accumulate_coin_f32_rounding',
     'kind': 'round_accumulate',
     'note': 'CoinGainedMultiplier is float32 (movss/mulss at 0x144e361ad): (1.1f)^3 rounds each step to 0x3faa5e36 = '
             '1.3310000896453857, not double 1.331.',
     'input': {'initial': {},
               'effects': [{'coin_gained_multiplier': 1.1},
                           {'coin_gained_multiplier': 1.1},
                           {'coin_gained_multiplier': 1.1}]},
     'expected': {'alcohol_max_bonus': 0,
                  'free_change_count_bonus': 0,
                  'hand_limit_bonus': 0,
                  'required_alcohol_offset': 0,
                  'coin_gained_multiplier': 1.3310000896453857,
                  'special_drink_rates': {}}},
    {'id': 'round_accumulate_ints_coin_and_ignores_hand_limit',
     'kind': 'round_accumulate',
     'note': 'AccumulateNextRoundEffect adds AlcoholMaxBonus(+8), RequiredAlcoholOffset(+0xc), FreeChangeCountBonus(+4), '
             'multiplies float +0, and leaves HandLimitBonus (+8 of totals) untouched.',
     'input': {'initial': {},
               'effects': [{'coin_gained_multiplier': 1.5,
                            'free_change_count_bonus': 1,
                            'alcohol_max_bonus': 6,
                            'required_alcohol_offset': -3,
                            'hand_limit_bonus': 99},
                           {'coin_gained_multiplier': 2.0,
                            'free_change_count_bonus': 1,
                            'alcohol_max_bonus': 5,
                            'required_alcohol_offset': 2}]},
     'expected': {'alcohol_max_bonus': 11,
                  'free_change_count_bonus': 2,
                  'hand_limit_bonus': 0,
                  'required_alcohol_offset': -1,
                  'coin_gained_multiplier': 3.0,
                  'special_drink_rates': {}}},
    {'id': 'round_accumulate_boosts_multiplicative',
     'kind': 'round_accumulate',
     'note': 'Each resolved boost DrinkID!=0 multiplies into TMap<DrinkID,float> starting from default 1.0: Drink 100 gets '
             '2.0 then 1.5 => 3.0; Drink 50 gets 1.5. Unresolved, DrinkID 0 and null-ID boosts are skipped.',
     'input': {'initial': {},
               'effects': [{'special_drink_rate_boosts': [{'drink_id': 100, 'rate_multiplier': 2.0},
                                                          {'drink_id': 50, 'rate_multiplier': 1.5}]},
                           {'special_drink_rate_boosts': [{'drink_id': 100, 'rate_multiplier': 1.5},
                                                          {'resolved': False, 'drink_id': 100, 'rate_multiplier': 2.0},
                                                          {'drink_id': 0, 'rate_multiplier': 9.0},
                                                          {'drink_id': None, 'rate_multiplier': 9.0}]}]},
     'expected': {'alcohol_max_bonus': 0,
                  'free_change_count_bonus': 0,
                  'hand_limit_bonus': 0,
                  'required_alcohol_offset': 0,
                  'coin_gained_multiplier': 1.0,
                  'special_drink_rates': {'50': 1.5, '100': 3.0}}},
    {'id': 'special_drink_lookup_defaults',
     'kind': 'special_lookup',
     'note': 'GetSpecialDrinkRateMultiplier 0x144e2e120 reads TMap +0x2c8 and returns stored float or 1.0f default '
             '(0x146926338) for absent keys including 0.',
     'input': {'special_drink_rates': {'50': 1.5, '100': 3.0}, 'lookup_keys': [50, 100, 10, 0]},
     'expected': {'50': 1.5, '100': 3.0, '10': 1.0, '0': 1.0}},
    {'id': 'pending_alcohol_query_duplicates_and_missing',
     'kind': 'pending_alcohol_query',
     'note': 'GetPendingNextRoundAlcoholMaxBonus impl iterates PendingNextRoundSoulIDs entries: each resolved soul adds '
             '[soul+0x1e0], duplicates add again, unknown IDs skipped.',
     'input': {'pending_next_round_soul_ids': ['Drunkard01', 'Missing', 'Drunkard01', 'Envy05'],
               'catalog': {'Drunkard01': {'next_round': {'alcohol_max_bonus': 6}},
                           'Envy05': {'next_round': {'alcohol_max_bonus': 0,
                                                     'free_change_count_bonus': 1,
                                                     'required_alcohol_offset': -3}}}},
     'expected': 12},
    {'id': 'apply_pending_populates_totals_output_and_clears',
     'kind': 'apply_pending',
     'note': 'ApplyPendingNextRoundEffects resets ActiveRoundTotals, accumulates each pending soul, emits one 0x18-byte '
             'draw record when DrawSkillItemCount>0, clears pending, sets +0x318=1, broadcasts +0x68.',
     'input': {'pending_next_round_soul_ids': ['Drunkard01', 'Blessed01', 'Envy05', 'Miser01'],
               'catalog': {'Drunkard01': {'next_round': {'alcohol_max_bonus': 6}},
                           'Blessed01': {'next_round': {'required_alcohol_offset': -3,
                                                        'draw_skill_item_count': 1,
                                                        'draw_skill_item_candidates': [{'skill_item_id': 1, 'weight': 1},
                                                                                       {'skill_item_id': 2, 'weight': 1},
                                                                                       {'skill_item_id': 3, 'weight': 1}]}},
                           'Envy05': {'next_round': {'free_change_count_bonus': 1,
                                                     'special_drink_rate_boosts': [{'drink_id': 100,
                                                                                    'rate_multiplier': 2.0}]}},
                           'Miser01': {'next_round': {'coin_gained_multiplier': 2.0}}}},
     'expected': {'round': {'alcohol_max_bonus': 6,
                            'free_change_count_bonus': 1,
                            'hand_limit_bonus': 0,
                            'required_alcohol_offset': -3,
                            'coin_gained_multiplier': 2.0,
                            'special_drink_rates': {'100': 2.0}},
                  'output': [{'draw_skill_item_count': 1,
                              'candidates': [{'skill_item_id': 1, 'weight': 1},
                                             {'skill_item_id': 2, 'weight': 1},
                                             {'skill_item_id': 3, 'weight': 1}]}],
                  'pending': [],
                  'active': True,
                  'broadcast': True}},
    {'id': 'apply_pending_empty_list_sets_active',
     'kind': 'apply_pending',
     'note': 'Even with an empty pending list, ApplyPending resets round totals, sets +0x318=1 unconditionally and '
             'broadcasts OnSoulModifiersChanged; output TArray is empty.',
     'input': {'pending_next_round_soul_ids': [], 'catalog': {}},
     'expected': {'round': {'alcohol_max_bonus': 0,
                            'free_change_count_bonus': 0,
                            'hand_limit_bonus': 0,
                            'required_alcohol_offset': 0,
                            'coin_gained_multiplier': 1.0,
                            'special_drink_rates': {}},
                  'output': [],
                  'pending': [],
                  'active': True,
                  'broadcast': True}},
    {'id': 'applied_pending_duplicate_entry_accumulates_twice',
     'kind': 'apply_pending',
     'note': 'Pending list is iterated per FName entry: duplicate souls accumulate totals and draw records once per '
             'occurrence (two Drunkard01 and two Blessed01 entries).',
     'input': {'pending_next_round_soul_ids': ['Drunkard01', 'Drunkard01', 'Blessed01', 'Blessed01'],
               'catalog': {'Drunkard01': {'next_round': {'alcohol_max_bonus': 6, 'free_change_count_bonus': 1}},
                           'Blessed01': {'next_round': {'required_alcohol_offset': -3,
                                                        'draw_skill_item_count': 1,
                                                        'draw_skill_item_candidates': [{'skill_item_id': 1,
                                                                                        'weight': 1}]}}}},
     'expected': {'round': {'alcohol_max_bonus': 12,
                            'free_change_count_bonus': 2,
                            'hand_limit_bonus': 0,
                            'required_alcohol_offset': -6,
                            'coin_gained_multiplier': 1.0,
                            'special_drink_rates': {}},
                  'output': [{'draw_skill_item_count': 1, 'candidates': [{'skill_item_id': 1, 'weight': 1}]},
                             {'draw_skill_item_count': 1, 'candidates': [{'skill_item_id': 1, 'weight': 1}]}],
                  'pending': [],
                  'active': True,
                  'broadcast': True}},
    {'id': 'apply_pending_draw_gate_positive_only',
     'kind': 'apply_pending',
     'note': 'Draw output is gated by DrawSkillItemCount>0 (cmp [rdi+0x10],0; jle skip): count 0 and negative emit nothing '
             'even with candidates; count 2 emits a record even with empty candidates.',
     'input': {'pending_next_round_soul_ids': ['NoDrawCount', 'NegativeDraw', 'PositiveDraw'],
               'catalog': {'NoDrawCount': {'next_round': {'draw_skill_item_candidates': [{'skill_item_id': 1,
                                                                                          'weight': 1}]}},
                           'NegativeDraw': {'next_round': {'draw_skill_item_count': -1,
                                                           'draw_skill_item_candidates': [{'skill_item_id': 2,
                                                                                           'weight': 1}]}},
                           'PositiveDraw': {'next_round': {'draw_skill_item_count': 2, 'draw_skill_item_candidates': []}}}},
     'expected': {'round': {'alcohol_max_bonus': 0,
                            'free_change_count_bonus': 0,
                            'hand_limit_bonus': 0,
                            'required_alcohol_offset': 0,
                            'coin_gained_multiplier': 1.0,
                            'special_drink_rates': {}},
                  'output': [{'draw_skill_item_count': 2, 'candidates': []}],
                  'pending': [],
                  'active': True,
                  'broadcast': True}},
    {'id': 'clear_round_resets_and_keeps_pending',
     'kind': 'clear_round',
     'note': 'ClearRoundEffects resets ActiveRoundTotals, sets +0x318=0 and broadcasts +0x68, leaving '
             'PendingNextRoundSoulIDs untouched.',
     'input': {'initial_active_round': {'alcohol_max_bonus': 6,
                                        'free_change_count_bonus': 1,
                                        'hand_limit_bonus': 0,
                                        'required_alcohol_offset': 0,
                                        'coin_gained_multiplier': 2.0,
                                        'special_drink_rates': {'100': 2.0}},
               'pending_next_round_soul_ids': ['Drunkard01', 'Envy05']},
     'expected': {'round': {'alcohol_max_bonus': 0,
                            'free_change_count_bonus': 0,
                            'hand_limit_bonus': 0,
                            'required_alcohol_offset': 0,
                            'coin_gained_multiplier': 1.0,
                            'special_drink_rates': {}},
                  'active': False,
                  'broadcast': True,
                  'pending': ['Drunkard01', 'Envy05'],
                  'initial_round_was_nondefault': True}},
    {'id': 'write_to_save_effect_fields',
     'kind': 'write_to_save',
     'note': 'WriteToSave copies acquired counts, compacts OwnedKeyItemIDs against KeyItemsReturnedThisWin, copies '
             'ever-acquired/pending/recent arrays, and does not persist cached/active totals or +0x318.',
     'input': {'acquired_soul_counts': {'Envy05': 1, 'Drunkard01': 2},
               'owned_key_item_ids': ['KeyA', 'KeyB', 'KeyC'],
               'key_items_returned_this_win': ['KeyB'],
               'ever_acquired_key_item_ids': ['KeyA', 'KeyB'],
               'pending_next_round_soul_ids': ['Blessed01', 'Drunkard01'],
               'recent_acquired_soul_ids': ['S1', 'S2', 'S3', 'S4', 'S5', 'S6']},
     'expected': {'save_acquired_soul_counts': {'Drunkard01': 2, 'Envy05': 1},
                  'save_owned_key_item_ids': ['KeyA', 'KeyC'],
                  'save_ever_acquired_key_item_ids': ['KeyA', 'KeyB'],
                  'save_pending_next_round_soul_ids': ['Blessed01', 'Drunkard01'],
                  'save_recent_acquired_soul_ids': ['S1', 'S2', 'S3', 'S4', 'S5', 'S6'],
                  'persists_cached_passive_totals': False,
                  'persists_active_round_totals': False,
                  'persists_active_flag': False}},
    {'id': 'restore_from_save_effect_lifecycle',
     'kind': 'restore_from_save',
     'note': 'RestoreFromSave clears then loads saved arrays, trims RecentAcquiredSoulIDs to its last 5 entries, resets '
             'SearchAssignments + ActiveRoundTotals + flag, recalcs passives with notify=0, then broadcasts +0x58 then '
             '+0x68.',
     'input': {'saved': {'acquired_soul_counts': {'B': 1, 'A': 2},
                         'pending_next_round_soul_ids': ['Drunkard01', 'Envy05'],
                         'recent_acquired_soul_ids': ['R1', 'R2', 'R3', 'R4', 'R5', 'R6', 'R7']},
               'catalog': {'A': {'passive': {'alcohol_max_bonus': 5}}, 'B': {'passive': {'free_change_count_bonus': 1}}},
               'previous_cached_passive': {}},
     'expected': {'cached_passive': {'alcohol_max_bonus': 10,
                                     'free_change_count_bonus': 1,
                                     'hand_limit_bonus': 0,
                                     'required_alcohol_offset': 0,
                                     'coin_gained_multiplier': 1.0,
                                     'special_drink_rates': {}},
                  'recalc_changed': True,
                  'recalc_broadcast': False,
                  'round': {'alcohol_max_bonus': 0,
                            'free_change_count_bonus': 0,
                            'hand_limit_bonus': 0,
                            'required_alcohol_offset': 0,
                            'coin_gained_multiplier': 1.0,
                            'special_drink_rates': {}},
                  'active': False,
                  'pending': ['Drunkard01', 'Envy05'],
                  'recent': ['R3', 'R4', 'R5', 'R6', 'R7'],
                  'search_assignments_cleared': True,
                  'broadcasts': ['OnKeyItemsChanged', 'OnSoulModifiersChanged']}},
    {'id': 'restore_null_save_clears_state',
     'kind': 'restore_from_save',
     'note': 'A null SaveGame still runs the reset tail: state arrays cleared, SearchAssignments reset, ActiveRoundTotals '
             'default, +0x318=0, passive recalc with notify=0, then both broadcasts.',
     'input': {'saved': None,
               'catalog': {'A': {'passive': {'alcohol_max_bonus': 5}}},
               'previous_cached_passive': {'alcohol_max_bonus': 5, 'coin_gained_multiplier': 1.0}},
     'expected': {'cached_passive': {'alcohol_max_bonus': 0,
                                     'free_change_count_bonus': 0,
                                     'hand_limit_bonus': 0,
                                     'required_alcohol_offset': 0,
                                     'coin_gained_multiplier': 1.0,
                                     'special_drink_rates': {}},
                  'recalc_changed': True,
                  'recalc_broadcast': False,
                  'round': {'alcohol_max_bonus': 0,
                            'free_change_count_bonus': 0,
                            'hand_limit_bonus': 0,
                            'required_alcohol_offset': 0,
                            'coin_gained_multiplier': 1.0,
                            'special_drink_rates': {}},
                  'active': False,
                  'pending': [],
                  'recent': [],
                  'search_assignments_cleared': True,
                  'broadcasts': ['OnKeyItemsChanged', 'OnSoulModifiersChanged']}},
    {'id': 'registry_gate_cases',
     'kind': 'registry_gate',
     'note': 'Asset maps refresh when byte[+0x3c0]==0 OR byte[+0x3c1] != DemoBuild() (DemoBuild 0x144480680 returns '
             'false).',
     'input': {'cases': [{'maps_built_flag': False, 'cached_demobuild': 0, 'current_demobuild': 0},
                         {'maps_built_flag': True, 'cached_demobuild': 0, 'current_demobuild': 0},
                         {'maps_built_flag': True, 'cached_demobuild': 1, 'current_demobuild': 0},
                         {'maps_built_flag': True, 'cached_demobuild': 0, 'current_demobuild': 1},
                         {'maps_built_flag': False, 'cached_demobuild': 1, 'current_demobuild': 0}]},
     'expected': [True, False, True, True, True]},
]


def build_cooked_data() -> tuple[dict, list[dict]]:
    """Read pinned cooked JSON and compute the effect summary + checks."""
    checks: list[dict] = []
    files: dict[str, dict] = {}
    loaded: dict[str, dict] = {}
    for rel, pin in COOKED_PINS.items():
        path = REPO_ROOT / rel
        if not path.is_file():
            files[rel] = {"present": False, "expected_sha256": pin, "sha256": None, "sha256_ok": False}
            checks.append({"id": "cooked:" + Path(rel).name, "kind": "cooked_pin", "ok": False,
                           "source": rel, "expected_sha256": pin, "actual_sha256": None})
            continue
        blob = path.read_bytes()
        digest = sha256_hex(blob)
        meta = {"present": True, "expected_sha256": pin, "sha256": digest, "sha256_ok": digest == pin, "bytes": len(blob)}
        files[rel] = meta
        checks.append({"id": "cooked:" + Path(rel).name, "kind": "cooked_pin", "ok": digest == pin,
                       "source": rel, "expected_sha256": pin, "actual_sha256": digest, "bytes": len(blob)})
        try:
            loaded[rel] = json.loads(blob.decode("utf-8"))
        except Exception as exc:  # deterministic failure info
            checks.append({"id": "cooked_json:" + Path(rel).name, "kind": "cooked_parse", "ok": False,
                           "source": rel, "error": type(exc).__name__})

    souls_doc = loaded.get(COOKED_SOULS_PATH, {})
    drinks_doc = loaded.get(COOKED_DRINKS_PATH, {})
    skills_doc = loaded.get(COOKED_SKILLS_PATH, {})
    soul_assets = souls_doc.get("assets", [])
    drink_assets = drinks_doc.get("assets", [])
    skill_assets = skills_doc.get("assets", [])

    drinks_by_asset = {
        "/Game/Bacchus/Gameplay/MainGame/Drink/" + a.get("name", ""): a for a in drink_assets
    }
    skills_by_asset = {
        "/Game/Bacchus/Gameplay/MainGame/SkillItem/" + a.get("name", ""): a for a in skill_assets
    }

    passive_assets: list[dict] = []
    next_round_assets: list[dict] = []
    boost_links: list[dict] = []
    candidate_links: list[dict] = []
    supersedes_assets: list[dict] = []
    b_enabled_present = 0
    for asset in soul_assets:
        name = asset.get("name")
        props = asset.get("properties") or {}
        soul_id = props.get("SoulID")
        if "bIsEnabled" in props:
            b_enabled_present += 1
        passive = props.get("PassiveEffect") or None
        if passive:
            passive_assets.append(
                {
                    "asset": name,
                    "soul_id": soul_id,
                    "normalized": {
                        "alcohol_max_bonus": int(passive.get("AlcoholMaxBonus", 0)),
                        "free_change_count_bonus": int(passive.get("FreeChangeCountBonus", 0)),
                        "hand_limit_bonus": int(passive.get("HandLimitBonus", 0)),
                    },
                    "raw_keys": sorted(passive.keys()),
                }
            )
        next_eff = props.get("NextRoundEffect") or None
        if next_eff:
            norm = {
                "coin_gained_multiplier": f32(next_eff.get("CoinGainedMultiplier", 1.0)),
                "coin_gained_multiplier_defaulted": "CoinGainedMultiplier" not in next_eff,
                "free_change_count_bonus": int(next_eff.get("FreeChangeCountBonus", 0)),
                "alcohol_max_bonus": int(next_eff.get("AlcoholMaxBonus", 0)),
                "required_alcohol_offset": int(next_eff.get("RequiredAlcoholOffset", 0)),
                "draw_skill_item_count": int(next_eff.get("DrawSkillItemCount", 0)),
                "draw_candidate_count": len(next_eff.get("DrawSkillItemCandidates") or []),
                "special_drink_boost_count": len(next_eff.get("SpecialDrinkRateBoosts") or []),
            }
            next_round_assets.append({"asset": name, "soul_id": soul_id, "normalized": norm, "raw_keys": sorted(next_eff.keys())})
            for boost in next_eff.get("SpecialDrinkRateBoosts") or []:
                ref = ((boost.get("Drink") or {}).get("asset")) or ""
                drink = drinks_by_asset.get(ref, {})
                dprops = drink.get("properties") or {}
                boost_links.append(
                    {
                        "soul_asset": name,
                        "soul_id": soul_id,
                        "drink_asset_ref": ref,
                        "drink_asset": drink.get("name"),
                        "drink_class": drink.get("className"),
                        "drink_id": dprops.get("DrinkID"),
                        "rate_multiplier": f32(boost.get("RateMultiplier", 1.0)),
                    }
                )
            for cand in next_eff.get("DrawSkillItemCandidates") or []:
                ref = ((cand.get("SkillItem") or {}).get("asset")) or ""
                skill = skills_by_asset.get(ref, {})
                sprops = skill.get("properties") or {}
                candidate_links.append(
                    {
                        "soul_asset": name,
                        "skill_item_asset_ref": ref,
                        "skill_item_asset": skill.get("name"),
                        "skill_item_class": skill.get("className"),
                        "skill_item_id": sprops.get("SkillItemID"),
                        "weight": cand.get("Weight"),
                    }
                )
        sup = props.get("SupersedesSoulIDs") or None
        if sup:
            supersedes_assets.append({"asset": name, "soul_id": soul_id, "supersedes": sup})

    passive_assets.sort(key=lambda r: r["asset"] or "")
    next_round_assets.sort(key=lambda r: r["asset"] or "")
    boost_links.sort(key=lambda r: (r["soul_asset"] or "", r["drink_id"] if r["drink_id"] is not None else -1))
    candidate_links.sort(key=lambda r: (r["soul_asset"] or "", r["skill_item_id"] if r["skill_item_id"] is not None else -1))
    supersedes_assets.sort(key=lambda r: r["asset"] or "")

    summary = {
        "soul_asset_count": len(soul_assets),
        "drink_asset_count": len(drink_assets),
        "skill_item_asset_count": len(skill_assets),
        "souls_with_passive_effect": len(passive_assets),
        "souls_with_next_round_effect": len(next_round_assets),
        "souls_with_supersedes_soul_ids": len(supersedes_assets),
        "special_drink_boost_links": len(boost_links),
        "draw_skill_item_candidate_links": len(candidate_links),
        "souls_properties_with_bIsEnabled_present": b_enabled_present,
    }
    expected_summary = {
        "soul_asset_count": 54,
        "drink_asset_count": 12,
        "skill_item_asset_count": 21,
        "souls_with_passive_effect": 12,
        "souls_with_next_round_effect": 11,
        "souls_with_supersedes_soul_ids": 0,
        "special_drink_boost_links": 7,
        "draw_skill_item_candidate_links": 3,
        "souls_properties_with_bIsEnabled_present": 0,
    }
    checks.append(
        {
            "id": "cooked:effect_summary_counts",
            "kind": "cooked_summary",
            "ok": summary == expected_summary,
            "expected": expected_summary,
            "actual": summary,
        }
    )
    expected_boost_map = {
        ("DA_Soul_Common_Envy05", 100),
        ("DA_Soul_Common_Gluttony05", 110),
        ("DA_Soul_Common_Greed05", 90),
        ("DA_Soul_Common_Lust05", 70),
        ("DA_Soul_Common_Pride05", 50),
        ("DA_Soul_Common_Sloth05", 60),
        ("DA_Soul_Common_Wrath05", 80),
    }
    actual_boost_map = {(b["soul_asset"], b["drink_id"]) for b in boost_links}
    boost_ok = (
        actual_boost_map == expected_boost_map
        and all(b["drink_class"] == "BCS_DrinkDataAsset" and b["rate_multiplier"] == f32(2.0) for b in boost_links)
    )
    checks.append(
        {
            "id": "cooked:boost_link_resolution",
            "kind": "cooked_links",
            "ok": boost_ok,
            "expected": sorted([f"{s}:{d}" for s, d in expected_boost_map]),
            "actual": sorted([f"{b['soul_asset']}:{b['drink_id']}:{b['rate_multiplier']}" for b in boost_links]),
        }
    )
    expected_candidates = {
        ("DA_Soul_Common_Blessed01", 1),
        ("DA_Soul_Common_Blessed01", 2),
        ("DA_Soul_Common_Blessed01", 3),
    }
    actual_candidates = {(c["soul_asset"], c["skill_item_id"]) for c in candidate_links}
    candidate_ok = (
        actual_candidates == expected_candidates
        and all(c["skill_item_class"] == "BCS_SkillItemDataAsset" and c["weight"] == 1 for c in candidate_links)
    )
    checks.append(
        {
            "id": "cooked:draw_candidate_resolution",
            "kind": "cooked_links",
            "ok": candidate_ok,
            "expected": sorted([f"{s}:{i}" for s, i in expected_candidates]),
            "actual": sorted([f"{c['soul_asset']}:{c['skill_item_id']}:{c['weight']}" for c in candidate_links]),
        }
    )

    cooked = {
        "sources": files,
        "summary": summary,
        "passive_assets": passive_assets,
        "next_round_assets": next_round_assets,
        "boost_links": boost_links,
        "draw_candidate_links": candidate_links,
        "supersedes_assets": supersedes_assets,
        "default_note": "NextRoundEffect.CoinGainedMultiplier defaults to 1.0f when omitted from cooked JSON; native predicate 0x144e36370 compares +0x00 against 1.0f (0x146926338) with epsilon 1e-8f (0x14693de04).",
    }
    return cooked, checks


def build_report(pe: PEImage, exe_size: int, exe_sha: str, disasm: bool = False) -> dict:
    """Build the deterministic report for the supplied PE image and pinned data."""
    checks: list[dict] = []
    remaining_checks = checks

    def add(cid: str, kind: str, ok: bool, **details) -> None:
        row = {"id": cid, "kind": kind, "ok": bool(ok)}
        row.update(details)
        remaining_checks.append(row)

    add("meta:exe_size", "exe_meta", exe_size == EXE_SIZE, expected=EXE_SIZE, actual=exe_size)
    add("meta:exe_sha256", "exe_meta", exe_sha == EXE_SHA256, expected=EXE_SHA256, actual=exe_sha)
    add("meta:image_base", "exe_meta", pe.image_base == IMAGE_BASE, expected=hex(IMAGE_BASE), actual=hex(pe.image_base))

    anchor_index: dict[str, dict] = {}
    for cid, va, expected_hex, note in BYTE_ANCHORS:
        expected = bytes.fromhex(expected_hex)
        actual = pe.read_va(va, len(expected))
        actual_hex = actual.hex() if actual is not None else None
        ok = actual_hex == expected_hex
        add(cid, "bytes", ok, va=hex(va), length=len(expected), expected_hex=expected_hex, actual_hex=actual_hex, note=note)
        anchor_index[cid] = {"va": hex(va), "length": len(expected), "sha256": sha256_hex(expected)}

    func_index: dict[str, dict] = {}
    for key, label, label_kind, va, size, expected_sha in FUNCTION_HASHES:
        blob = pe.read_va(va, size)
        actual_sha = sha256_hex(blob) if blob is not None else None
        ok = actual_sha == expected_sha
        add("fn:" + key, "function_sha256", ok, label=label, label_kind=label_kind, va=hex(va), size=size,
            expected_sha256=expected_sha, actual_sha256=actual_sha)
        func_index[key] = {"label": label, "label_kind": label_kind, "va": hex(va), "size": size,
                           "sha256": expected_sha, "ok": ok}

    pair_index: dict[str, dict] = {}
    hash_by_va = {row[3]: row for row in FUNCTION_HASHES}
    for method, pair_va, name_va, func_va in NAME_TABLE_PAIRS:
        expected_pair = struct.pack("<QQ", name_va, func_va).hex()
        actual = pe.read_va(pair_va, 16)
        actual_hex = actual.hex() if actual is not None else None
        actual_name = pe.read_cstr(name_va)
        actual_func = struct.unpack("<Q", actual[8:16])[0] if actual is not None and len(actual) == 16 else None
        fn_row = hash_by_va.get(func_va)
        # Pair must point at the registered public wrapper with a matching full digest.
        pair_ok = (
            actual_hex == expected_pair
            and actual_name == method
            and actual_func == func_va
            and fn_row is not None
            and func_index.get(fn_row[0], {}).get("ok", False)
        )
        add("name_pair:" + method, "name_table_pair", pair_ok, pair_va=hex(pair_va),
            expected_pair_hex=expected_pair, actual_pair_hex=actual_hex,
            name_va=hex(name_va), expected_name=method, actual_name=actual_name,
            func_va=hex(func_va), actual_func_va=hex(actual_func) if actual_func is not None else None,
            wrapper_hash_key=fn_row[0] if fn_row else None, wrapper_hash_ok=fn_row is not None and func_index.get(fn_row[0], {}).get("ok", False))
        pair_index[method] = {"pair_va": hex(pair_va), "name_va": hex(name_va), "func_va": hex(func_va),
                              "name": actual_name, "ok": pair_ok}

    rel32_index: dict[str, dict] = {}
    for cid, site, target, note in REL32_CHECKS:
        blob = pe.read_va(site, 5)
        actual_target = None
        opcode = None
        if blob is not None:
            opcode = blob[0]
            if opcode in (0xE8, 0xE9):
                actual_target = site + 5 + struct.unpack_from("<i", blob, 1)[0]
        ok = blob is not None and opcode in (0xE8, 0xE9) and actual_target == target
        add(cid, "rel32", ok, site=hex(site), expected_opcode="e8", actual_opcode=hex(opcode) if opcode is not None else None,
            expected_target=hex(target), actual_target=hex(actual_target) if actual_target is not None else None, note=note)
        rel32_index[cid] = {"site": hex(site), "target": hex(target), "ok": ok}

    vector_results: list[dict] = []
    for spec in VECTORS:
        actual = eval_vector(spec["kind"], spec["input"])
        ok = actual == spec["expected"]
        row = {
            "id": spec["id"],
            "kind": spec["kind"],
            "note": spec["note"],
            "input": spec["input"],
            "expected": spec["expected"],
            "actual": actual,
            "ok": ok,
        }
        vector_results.append(row)
        add("vec:" + spec["id"], "vector", ok, vector_kind=spec["kind"])

    cooked, cooked_checks = build_cooked_data()
    checks.extend(cooked_checks)

    public_api = []
    for meta in PUBLIC_API_META:
        wrapper = func_index[meta["wrapper_key"]]
        impl = func_index.get(meta["impl_key"]) if meta["impl_key"] else None
        public_api.append(
            {
                "name": meta["name"],
                "return_kind": meta["return_kind"],
                "expression": meta["expression"],
                "summary": meta["summary"],
                "name_table": pair_index.get(meta["name"]),
                "wrapper": {"label": wrapper["label"], "va": wrapper["va"], "size": wrapper["size"], "sha256": wrapper["sha256"]},
                "implementation": (
                    {"label": impl["label"], "va": impl["va"], "size": impl["size"], "sha256": impl["sha256"]}
                    if impl else None
                ),
            }
        )

    functions = [
        {
            "key": key,
            "label": label,
            "label_kind": label_kind,
            "va": hex(va),
            "size": size,
            "sha256": expected_sha,
            "verified": func_index[key]["ok"],
        }
        for key, label, label_kind, va, size, expected_sha in FUNCTION_HASHES
    ]

    divergences = [
        {
            "id": "D01",
            "clean_room": "src/gameplay/search_collection.cpp:1471-1480 sum_passive_bonuses",
            "native": "RecalcPassiveTotals 0x144e32490 applies PassiveEffect once per AcquiredSoulCounts count (count multiplier), and suppresses souls named in SupersedesSoulIDs of any acquired count>0 soul.",
            "difference": "Clean-room uses a boolean owns_soul check (always one contribution) and has no SupersedesSoulIDs suppression. It also has no cached totals compare/no-op/delegate semantics.",
            "evidence_vectors": ["passive_recalc_counts_multiply", "passive_recalc_supersedes_suppression", "passive_recalc_supersedes_zero_passive", "passive_recalc_self_supersede_ignored"],
        },
        {
            "id": "D02",
            "clean_room": "src/gameplay/search_collection.cpp:1482-1502 sum_next_round_effects",
            "native": "ApplyPendingNextRoundEffects 0x144e29b90 iterates PendingNextRoundSoulIDs (+0x108) in list order, resets ActiveRoundTotals, accumulates each entry into active totals, clears pending, sets active flag +0x318=1, broadcasts OnSoulModifiersChanged, and returns per-entry draw output.",
            "difference": "Clean-room iterates currently owned souls directly with no pending queue, no activation/reset lifecycle, no active flag/cached state, and no broadcast; duplicates and pending order are not represented.",
            "evidence_vectors": ["apply_pending_populates_totals_output_and_clears", "apply_pending_empty_list_sets_active", "applied_pending_duplicate_entry_accumulates_twice"],
        },
        {
            "id": "D03",
            "clean_room": "src/gameplay/search_collection.h:132-142 SoulNextRoundEffectDef / 846-854 NextRoundTotals",
            "native": "DrawSkillItemCount (+0x10) gates a 0x18-byte output record per pending soul: {DrawSkillItemCount, TArray candidates}; count<=0 emits no record. ActiveRoundTotals has no draw-count/candidate fields.",
            "difference": "Clean-room has a scalar draw_skill_item_count plus one flattened candidate vector, and does not preserve per-soul draw request grouping or the >0 gate.",
            "evidence_vectors": ["apply_pending_populates_totals_output_and_clears", "applied_pending_duplicate_entry_accumulates_twice"],
        },
        {
            "id": "D04",
            "clean_room": "src/gameplay/search_collection.cpp:1497-1499 special_drink_rate_boosts append",
            "native": "AccumulateRoundEffect 0x144e36190 resolves each boost's Drink soft object, requires BCS_DrinkDataAsset and DrinkID!=0, and multiplies into TMap<DrinkID,float> default 1.0f; lookup 0x144e2e120 returns stored float or 1.0f.",
            "difference": "Clean-room appends raw SpecialDrinkRateBoost entries instead of collapsing to effective per-DrinkID products, and does not skip unresolved/wrong-class/zero-ID boosts.",
            "evidence_vectors": ["round_accumulate_boosts_multiplicative", "special_drink_lookup_defaults"],
        },
        {
            "id": "D05",
            "clean_room": "src/gameplay/search_collection.cpp:1482-1502 (double coin_gained_multiplier in search_collection.h:137,849)",
            "native": "CoinGainedMultiplier is float32 at totals+0x10 and effect+0x00, multiplied with SSE mulss (f32 rounding each step).",
            "difference": "Clean-room computes in double precision; exact f32 rounding differs on chained multipliers (vector round_accumulate_coin_f32_rounding pins 1.1f^3).",
            "evidence_vectors": ["round_accumulate_coin_f32_rounding"],
        },
        {
            "id": "D06",
            "clean_room": "src/gameplay/search_collection.cpp (no GetFreeChangeCount query helper located)",
            "native": "GetFreeChangeCount wrapper 0x144d1f830 -> 0x144e2da80 returns i32[this+0x2b4] + i32[this+0x24c] (active round free-change + cached passive free-change).",
            "difference": "Clean-room keeps passive/next-round totals separate without this combined query; any consumer must add round and passive free-change itself.",
            "evidence_vectors": ["direct_getters_and_free_change_sum"],
        },
        {
            "id": "D07",
            "clean_room": "src/gameplay/search_collection.cpp / search_collection.h (no save/restore effect lifecycle in these functions)",
            "native": "WriteToSave 0x144e35e90 persists acquired counts + pending/recent arrays but not cached/active totals or active flag; RestoreFromSave 0x144e31ec0 resets round totals+active flag, trims Recent to last 5, recalcs passives silently, then broadcasts +0x58 and +0x68.",
            "difference": "Clean-room sum functions are stateless views with no save/restore recalculation, rounding of recent list, or delegate sequence.",
            "evidence_vectors": ["write_to_save_effect_fields", "restore_from_save_effect_lifecycle", "restore_null_save_clears_state"],
        },
    ]

    # Optional capstone rendering (verification only; does not change pass/fail).
    if disasm:
        import capstone  # type: ignore

        md = capstone.Cs(capstone.CS_ARCH_X86, capstone.CS_MODE_64)
        for cid, va, expected_hex, _ in BYTE_ANCHORS:
            rendered = []
            for ins in md.disasm(bytes.fromhex(expected_hex), va):
                rendered.append({"va": hex(ins.address), "mnemonic": ins.mnemonic, "op_str": ins.op_str})
            add("disasm:" + cid, "disassembly_info", True, va=hex(va), instructions=rendered)

    failed = [c["id"] for c in checks if not c["ok"]]
    result = {
        "checks_total": len(checks),
        "checks_passed": len(checks) - len(failed),
        "checks_failed": len(failed),
        "failed": failed,
        "anchor_checks": len(BYTE_ANCHORS),
        "function_hash_checks": len(FUNCTION_HASHES),
        "name_pair_checks": len(NAME_TABLE_PAIRS),
        "rel32_checks": len(REL32_CHECKS),
        "vector_checks": len(vector_results),
        "cooked_checks": len(cooked_checks),
        "pass": not failed,
    }

    return {
        "schema": SCHEMA,
        "generator": GENERATOR,
        "scope": "BCS_SoulSubsystem passive/next-round effect aggregation, queries and effect-cache lifecycle (p06 helper agent-46)",
        "exe": {
            "label": EXE_LABEL,
            "size": exe_size,
            "expected_size": EXE_SIZE,
            "size_ok": exe_size == EXE_SIZE,
            "sha256": exe_sha,
            "expected_sha256": EXE_SHA256,
            "sha256_ok": exe_sha == EXE_SHA256,
            "image_base": hex(pe.image_base),
            "expected_image_base": hex(IMAGE_BASE),
            "image_base_ok": pe.image_base == IMAGE_BASE,
            "section_count": len(pe.sections),
            "sections": [s["name"] for s in pe.sections],
        },
        "result": result,
        "checks": checks,
        "public_api": public_api,
        "functions": functions,
        "anchors": [
            {
                "id": cid,
                "va": hex(va),
                "length": len(bytes.fromhex(expected_hex)),
                "expected_sha256": sha256_hex(bytes.fromhex(expected_hex)),
                "note": note,
            }
            for cid, va, expected_hex, note in BYTE_ANCHORS
        ],
        "name_table_pairs": [
            {"method": method, "pair_va": hex(pair_va), "name_va": hex(name_va), "func_va": hex(func_va)}
            for method, pair_va, name_va, func_va in NAME_TABLE_PAIRS
        ],
        "rel32_checks": [
            {"id": cid, "site_va": hex(site), "target_va": hex(target), "note": note}
            for cid, site, target, note in REL32_CHECKS
        ],
        "layout": LAYOUT,
        "rules": RULES,
        "vectors": vector_results,
        "cooked_data": cooked,
        "divergences": divergences,
        "caveats": CAVEATS,
        "reproduce": [
            "python tools/rev/p06_agent46_soul_effects_probe.py --check",
            "python tools/rev/p06_agent46_soul_effects_probe.py --emit analysis/rev/p06_agent46_soul_effects.json",
            "python tools/rev/p06_agent46_soul_effects_probe.py --check --expect-json analysis/rev/p06_agent46_soul_effects.json",
            "python -m unittest tests.rev.test_p06_agent46_soul_effects -v",
        ],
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
    try:
        pe = PEImage(raw)
    except ValueError as exc:
        print(f"[FAIL] cannot parse PE: {exc}", file=sys.stderr)
        return 1
    doc = build_report(pe, len(raw), sha256_hex(raw), disasm=args.disasm)
    text = dumps(doc)
    if args.emit:
        out_path = Path(args.emit)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(text, encoding="utf-8", newline="\n")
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
        print(
            "checks {}/{} passed; failed={} (anchors={} funcs={} name_pairs={} rel32={} vectors={} cooked={})".format(
                r["checks_passed"], r["checks_total"], r["checks_failed"], r["anchor_checks"],
                r["function_hash_checks"], r["name_pair_checks"], r["rel32_checks"],
                r["vector_checks"], r["cooked_checks"],
            )
        )
        for cid in r["failed"][:20]:
            print(f"  FAIL {cid}")
    if args.check and not doc["result"]["pass"]:
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
