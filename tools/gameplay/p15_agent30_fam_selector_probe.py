#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Deterministic probe/verifier for the p15 agent-30 U09 Fam-skill selector slice.

Two layers:
  * offline checks (always run): the 221 helper vectors against
    p15_agent30_fam_selector_model.py via the committed test adapter, owner
    primitive parity against bar_rule_model.py, structural verification of
    analysis/gameplay/p15_agent30_fam_selector_evidence.json against the
    embedded instruction/function/constant/string/static-object/import/enum
    specs, enum metadata cross-checks against scoring.json + classes.json, and
    tamper-rejection checks on the evidence JSON.
  * --exe <path> checks (optional, original shipping exe only): sha256/size,
    PE image base and sections, every function byte range, every anchored
    instruction byte range, RIP-relative target, constant pool bytes, ASCII
    and wide strings, static objects (round default record, default modifier
    context, bool-false stub, enum registration record), IAT import slots and
    hint/name entries, and enum reflection metadata.

Usage (run from the repository root):
  python tools/gameplay/p15_agent30_fam_selector_probe.py --check
  python tools/gameplay/p15_agent30_fam_selector_probe.py --check --exe <shipping-exe>
  python tools/gameplay/p15_agent30_fam_selector_probe.py --write-evidence --exe <shipping-exe>

--write-evidence needs capstone (generation only); all verification paths are
pure standard library.  Exit 0 pass, 1 fail.
"""
from __future__ import annotations

import argparse
import copy
import hashlib
import importlib.util
import json
import struct
import sys
from pathlib import Path

TOOLS = Path(__file__).resolve().parent
ROOT = TOOLS.parents[1]
if str(TOOLS) not in sys.path:
    sys.path.insert(0, str(TOOLS))

import p15_agent30_fam_selector_model as model  # noqa: E402

EVIDENCE_PATH = ROOT / "analysis" / "gameplay" / "p15_agent30_fam_selector_evidence.json"
HELPER_VECTORS_PATH = TOOLS / "p15_agent30_fam_selector_vectors.json"
TEST_PATH = ROOT / "tests" / "gameplay" / "test_p15_agent30_fam_selector.py"
SCORING_PATH = ROOT / "analysis" / "gameplay" / "scoring.json"
CLASSES_PATH = ROOT / "analysis" / "gameplay" / "classes.json"

SCHEMA = "p15-agent30-fam-selector-evidence-v1"
EXPECTED_SHA256 = model.EXE_SHA256
EXPECTED_SIZE = model.EXE_SIZE
EXPECTED_IMAGE_BASE = 0x140000000
EXPECTED_SECTIONS = [
    (".text", 0x1000, 0x68EFBAC, 0x68EFC00, 0x600),
    (".rdata", 0x68F1000, 0x1D3ADEC, 0x1D3AE00, 0x68F0200),
    (".data", 0x862C000, 0x5478E8, 0x1CB600, 0x862B000),
    (".pdata", 0x8B74000, 0x53FA0C, 0x53FC00, 0x87F6600),
    (".msvcjmc", 0x90B4000, 0x8, 0x200, 0x8D36200),
    ("_RDATA", 0x90B5000, 0x5D410, 0x5D600, 0x8D36400),
    (".rsrc", 0x9113000, 0x8C6EC, 0x8C800, 0x8D93A00),
    (".reloc", 0x91A0000, 0x23D218, 0x23D400, 0x8E20200),
]

# ---------------------------------------------------------------------------
# Embedded exe spec (all VAs are absolute, image base 0x140000000).
# All values below were generated from the shipping exe and independently
# re-checked at build time; verification is pure stdlib.
# ---------------------------------------------------------------------------

# (name, va, end, n_insns, last_insn, last_mnemonic, fill_len, first16, sha256, note)
FUNCTIONS = [
    ('EnumRegistration', 0x144D052D0, 0x144D05337, 23, 0x144D05336, 'ret', 0, '4883ec2880f9017533488b05d88cdf03', 'b08f538a22d1068dd1db9f1f762d1841eec2584c7d09014784e0eeb5cb316feb', 'EBCS_FamSkillWeightScaling reflection registration 0x144d052d0 (cl==1 class path stores enum record at 0x148afdfb0/+8; other path allocates class slot through 0x1414ede00)'),
    ('FamAlcoholGate', 0x144DCDA50, 0x144DCDAC0, 34, 0x144DCDABA, 'ret', 5, '48895c24084889742410574883ec2049', '7fbc8ee6c334ca17e8ca3f37b831f5b18300f4624281798258f2003d091de5b6', 'RequirementsMet && (waiver || required_fam_alcohol_percent<=0 || max>0 && cur*100 >= percent*max)'),
    ('RequirementsMet', 0x144DCE0F0, 0x144DCE340, 160, 0x144DCE33E, 'ret', 1, '48895c241855565741564157488d6c24', '5d4687263df291d6860a2407ad54c5760c84c05fcaeee6f4b51a1b7df2517863', 'item eligibility: distinct special-drink count from owned entries (+0x30!=0,+0x48!=0,+0x49==0) and required DrinkDataAsset ids present in owned list'),
    ('PairModifierEntryLookup', 0x144DE5F80, 0x144DE6070, 63, 0x144DE6062, 'ret', 13, '48895c2410564883ec50488bf2488bd9', '9dd6659be6bc6675e9cf0341e4b93f8ff146657042a9582012f74dd750d586e2', 'ctx pair-modifier lookup for one item; default 1.0f; invalid weight -> 1.0f'),
    ('ModifierEntryResolveHelper', 0x144DE6070, 0x144DE61C0, 97, 0x144DE61BF, 'ret', 0, '40574883ec204889742440488bf1e81d', 'f80698e1bb61a0717914da66c5b179aad83fad395c7ae47bf7c677a9ba39c690', 'delayed entry soft-ref resolver + BCS_FamSkillItemDataAsset class check (shared by ItemModifier/PairEntryLookup/HasWaiver)'),
    ('DefaultFamModifierContext', 0x144DE61C0, 0x144DE6230, 20, 0x144DE6220, 'jmp', 14, '4883ec288b0d26d1d80365488b042558', '7782b00a1bd336d83d19ab38ab88fda97554e86d6e705ca2bf7eac6190861d37', 'TLS-guarded static default context getter; normal path returns 0x14874f600 (all table/count qwords zero in image)'),
    ('PairModifier', 0x144DE6230, 0x144DE6270, 17, 0x144DE626E, 'ret', 1, '40534883ec3048894c2440498bd8488d', '89a875bfa5bda58fcb1e277d8e7c9b032969080c63dcba6f8794a3b3c4673bbd', 'PairModifierEntryLookup(ctx,a) * PairModifierEntryLookup(ctx,b) in binary32'),
    ('ItemModifier', 0x144DE6270, 0x144DE6360, 62, 0x144DE6352, 'ret', 13, '4889742410574883ec50488bf2488bf9', 'a3cdf02782202adc9d502b33d1658b0139ea06814a130b929173a9360796688d', 'ctx item-modifier table lookup; default/missing/negative-or-nonfinite weight -> 1.0f'),
    ('HasWaiver', 0x144DE6360, 0x144DE6440, 61, 0x144DE6432, 'ret', 13, '4889742410574883ec40488bfa488bf1', '90f7663b63fece622f582d7407e422949abb0b73f8929540676f2b2f588924fe', 'waiver list membership for item: fast key compare then resolved-object identity'),
    ('ClampedRoundEntry', 0x144DE6B00, 0x144DE6B40, 18, 0x144DE6B36, 'ret', 9, '448b41384c8bc94585c07508488d056d', '25a1becbd5155ea9dd84b3046f32a49a1c1b9b02331384756ee7a9b892e2347d', 'round record lookup with signed clamp; empty round array returns static record 0x14793b880 {0,0,10,0}'),
    ('FamWeightScale', 0x144DED240, 0x144DED2B0, 33, 0x144DED2AA, 'ret', 5, '440fb6c984c9745a4183e90174224183', 'b1a8bf65dbbe0be9659575dd46b859ab66dad128ae432c2b43636899d0e5e64f', 'mode 0/unknown->1.0f; mode1 max>0 -> clamp01(f32(cur)/f32(max)) else 0; mode2 max>0 && 2*cur>=max ->2.0f else 1.0f'),
    ('AbilityTagsDisjoint', 0x144DED3F0, 0x144DED680, 172, 0x144DED678, 'ret', 7, '4c8bdc5553498d6bc84881ec28010000', '9afdb60ffeb48f232e2c5d63fa9578c0f58651c9758c407be24456638d5d444b', 'non-null, distinct pointer, disjoint ability-tag sets (0x144dcdc30 builds the serialized sets)'),
    ('ChangeCostForItem', 0x144DF0840, 0x144DF0940, 71, 0x144DF093A, 'ret', 5, '4c8bdc49895b1049897318574883ec40', 'b149865c29695fe67d0270dd3d5c8cb448110d34e00ff75abf615e8b829acb24', 'selector entry ChangeCost (+0x30) by key compare or resolved-object identity; default -1'),
    ('FindPlayerProgress', 0x144DF17E0, 0x144DF1890, 53, 0x144DF188D, 'ret', 2, '48895c2408574883ec20488bd9e89e5e', '12f2edbe28393b56a4813b7717628a37e376a5b985130362f9fa40931d593e36', 'GetWorld -> GameInstance -> PlayerProgressSubsystem lookup (actor.progress abstraction)'),
    ('ResolveFamSkillItemSoftRef', 0x144DF2960, 0x144DF29E0, 39, 0x144DF29DA, 'ret', 5, '48895c2408574883ec20488bf9e83ebc', 'ba18c6feb04fe0417876b748310016577aaf3600a6032f033058cf12874550ea', 'soft-ref resolve/lazy-load + exact class check BCS_FamSkillItemDataAsset (0x144cfc2d0)'),
    ('WeightedPicker', 0x144DF35A0, 0x144DF3C80, 433, 0x144DF3C77, 'jmp', 4, '4c89442418488954241048894c240855', 'e1ec40c0122746242025838f3156aa25967439e3f20e9b66a1056cd26ede976c', 'combo-group selection: per-group eligibility/weight, weighted or scale fallback sum, random_pair uniform pair loop (<=32) + disjoint/cost; returns success/primary/secondary/outInt'),
    ('UniformPicker', 0x144DF3E30, 0x144DF40B0, 159, 0x144DF409E, 'call', 13, '4c8bdc49895b1857415641574881ec90', 'a9e1f1961cde94e6d5289b1564bed3e2677ad59cfc7c975b003eda8b485574e1', 'uniform pick over candidates: itemModifier*weight sums f32, target from xorshift-state or rand()*0x38000100f, accumulate until target<=accum'),
    ('SelectRandomFamSkillItem', 0x144DF6270, 0x144DF6850, 359, 0x144DF6846, 'ret', 9, '488bc44c8948204c8940184889501048', 'bb58651fd43745005cbd14d031991eb404356e16280360f001345725fc1e287e', 'entry actor rcx, outItem rdx, outBool r8, outInt r9, stack arg5 flag; selects weighted/uniform/fallback and returns primary item'),
    ('GetFamModifierContext', 0x144E0AB30, 0x144E0ABB0, 34, 0x144E0AB9F, 'jmp', 12, '40534883ec20488bd9e8425b67ff84c0', 'a214e4fd2bbde61226701efde309de80203a63090ed1179fda4b041464545783', 'returns rule+0x40 modifier context iff (game_levels count>1 and current_level_idx==count) or byte+0x254==1, else tail-jmps DefaultFamModifierContext; 0x144480680 stub returns false so early dead branches omitted'),
    ('SelectEffectiveLevelIndex', 0x144E0ADD0, 0x144E0AEC0, 61, 0x144E0AEB5, 'ret', 10, '40534883ec20488bd9e8a25867ff84c0', '397a6da96839ec92f9a1f2cdb989d1f4d86af3b7c954a6ddc9a7e16ecc53c67b', '1-based selector index: normal current_level_index; at last level table applies round override (4 or clamped round entry FamTableLevel>0)'),
    ('ResolveGameLevelDataAsset', 0x144E0AEC0, 0x144E0AF80, 51, 0x144E0AF7A, 'ret', 5, '4883ec284c8b81d00200004d85c00f84', '62407a8d6f60a280f9c0b2962e5b0f57c89bd9cc4dc290a3d67b129b7ba83235', 'GetGameSelector: 1-based index into rule+0x118 game-level soft refs (stride 0x28), class-checked BCS_GameLevelDataAsset'),
]

# (group, va, bytes_hex, insn_text, target_va_or_None, note)
# n_insns is 1 for every anchored instruction; bytes/insn are exact.
INSTRUCTION_SPECS = [
    ('change_cost', 0x144DF0856, '4885c9', 'test rcx, rcx', None, 'ChangeCostForItem: selector null test'),
    ('change_cost', 0x144DF085F, '4885d2', 'test rdx, rdx', None, 'item null test'),
    ('change_cost', 0x144DF0895, '486be838', 'imul rbp, rax, 0x38', None, 'imul rbp,rax,0x38 (item entry stride 0x38)'),
    ('change_cost', 0x144DF08AA, 'e821496dfc', 'call 0x1414c51d0', None, 'call 0x1414c51d0 (key compare entry+8 vs item key)'),
    ('change_cost', 0x144DF08B6, 'e8f5dc6bfc', 'call 0x1414ae5b0', None, 'call 0x1414ae5b0 soft ref resolve'),
    ('change_cost', 0x144DF08C5, 'e806baf0ff', 'call 0x144cfc2d0', None, 'call 0x144cfc2d0 BCS_FamSkillItemDataAsset::StaticClass'),
    ('change_cost', 0x144DF08E2, '4c3904c8', 'cmp qword ptr [rax + rcx*8], r8', None, 'class chain compare contains FamSkillItem class'),
    ('change_cost', 0x144DF0920, 'c3', 'ret', None, 'ret -1 (default)'),
    ('change_cost', 0x144DF093A, 'c3', 'ret', None, 'ret'),
    ('default_context', 0x144DE61C0, '4883ec28', 'sub rsp, 0x28', None, 'DefaultFamModifierContext prologue'),
    ('default_context', 0x144DE61C4, '8b0d26d1d803', 'mov ecx, dword ptr [rip + 0x3d8d126]', 0x148B732F0, 'TLS index load'),
    ('default_context', 0x144DE61DF, '390533abd103', 'cmp dword ptr [rip + 0x3d1ab33], eax', 0x148B00D18, 'TLS init guard compare'),
    ('default_context', 0x144DE61E5, '7f0c', 'jg 0x144de61f3', None, 'jg 0x144de61f3 TLS init path'),
    ('default_context', 0x144DE61E7, '488d0512949603', 'lea rax, [rip + 0x3969412]', 0x14874F600, 'lea rax,[rip+...] -> static default context 0x14874f600'),
    ('default_context', 0x144DE61EE, '4883c428', 'add rsp, 0x28', None, 'epilogue of static-default return'),
    ('default_context', 0x144DE61F2, 'c3', 'ret', None, 'ret static default context'),
    ('default_context', 0x144DE61F3, '488d0d1eabd103', 'lea rcx, [rip + 0x3d1ab1e]', 0x148B00D18, 'TLS init helper path (only if guard greater)'),
    ('default_context', 0x144DE61FA, 'e869489e01', 'call 0x1467caa68', None, ''),
    ('default_context', 0x144DE6206, '75df', 'jne 0x144de61e7', None, ''),
    ('default_context', 0x144DE6208, '488d0da1a2af01', 'lea rcx, [rip + 0x1afa2a1]', 0x1468E04B0, ''),
    ('default_context', 0x144DE621B, 'e8dc479e01', 'call 0x1467ca9fc', None, ''),
    ('default_context', 0x144DE6220, 'ebc5', 'jmp 0x144de61e7', None, 'jmp back to return static default context'),
    ('disjoint_items', 0x144DED411, '4885c9', 'test rcx, rcx', None, 'AbilityTagsDisjoint: a null test'),
    ('disjoint_items', 0x144DED41A, '4885d2', 'test rdx, rdx', None, 'b null test'),
    ('disjoint_items', 0x144DED423, '483bca', 'cmp rcx, rdx', None, 'a == b pointer test'),
    ('disjoint_items', 0x144DED438, 'e8f307feff', 'call 0x144dcdc30', None, 'call 0x144dcdc30 (ability tag set build) for a'),
    ('disjoint_items', 0x144DED445, 'e8e607feff', 'call 0x144dcdc30', None, 'call 0x144dcdc30 for b'),
    ('disjoint_items', 0x144DED5E7, 'e894c935fc', 'call 0x141149f80', None, 'call 0x141149f80 (set disjoint test)'),
    ('disjoint_items', 0x144DED661, '32c0', 'xor al, al', None, 'return false (xor al,al)'),
    ('effective_selector_index', 0x144E0ADD9, 'e8a25867ff', 'call 0x144480680', None, 'call 0x144480680 stub (always false)'),
    ('effective_selector_index', 0x144E0ADDE, '84c0', 'test al, al', None, ''),
    ('effective_selector_index', 0x144E0ADE0, '0f85c4000000', 'jne 0x144e0aeaa', None, ''),
    ('effective_selector_index', 0x144E0ADE6, '488b83d0020000', 'mov rax, qword ptr [rbx + 0x2d0]', None, 'progress+0x2d0 rule_data'),
    ('effective_selector_index', 0x144E0ADED, '4885c0', 'test rax, rax', None, ''),
    ('effective_selector_index', 0x144E0ADF0, '0f84b4000000', 'je 0x144e0aeaa', None, ''),
    ('effective_selector_index', 0x144E0ADF6, '8b8820010000', 'mov ecx, dword ptr [rax + 0x120]', None, 'rule+0x120 game_levels count'),
    ('effective_selector_index', 0x144E0ADFC, '83f901', 'cmp ecx, 1', None, ''),
    ('effective_selector_index', 0x144E0ADFF, '0f8ea5000000', 'jle 0x144e0aeaa', None, ''),
    ('effective_selector_index', 0x144E0AE05, '398b9c010000', 'cmp dword ptr [rbx + 0x19c], ecx', None, 'progress+0x19c current_level_index == count?'),
    ('effective_selector_index', 0x144E0AE0B, '0f8599000000', 'jne 0x144e0aeaa', None, ''),
    ('effective_selector_index', 0x144E0AE31, '83f901', 'cmp ecx, 1', None, ''),
    ('effective_selector_index', 0x144E0AE36, '8b939c010000', 'mov edx, dword ptr [rbx + 0x19c]', None, ''),
    ('effective_selector_index', 0x144E0AE3E, '752c', 'jne 0x144e0ae6c', None, ''),
    ('effective_selector_index', 0x144E0AE40, '488dbb74020000', 'lea rdi, [rbx + 0x274]', None, 'progress+0x274 round index pointer'),
    ('effective_selector_index', 0x144E0AE49, 'ffc0', 'inc eax', None, 'inc eax (round index+1)'),
    ('effective_selector_index', 0x144E0AE4B, '3983dc010000', 'cmp dword ptr [rbx + 0x1dc], eax', None, 'progress+0x1dc override round index compare'),
    ('effective_selector_index', 0x144E0AE53, '80bbe001000000', 'cmp byte ptr [rbx + 0x1e0], 0', None, 'progress+0x1e0 flag byte'),
    ('effective_selector_index', 0x144E0AE5C, 'b804000000', 'mov eax, 4', None, 'return 4 override level index'),
    ('effective_selector_index', 0x144E0AE79, '488bcb', 'mov rcx, rbx', None, ''),
    ('effective_selector_index', 0x144E0AE7C, 'e83f000000', 'call 0x144e0aec0', None, 'call 0x144e0aec0 ResolveGameLevelDataAsset'),
    ('effective_selector_index', 0x144E0AE86, '8b17', 'mov edx, dword ptr [rdi]', None, ''),
    ('effective_selector_index', 0x144E0AE88, '488bc8', 'mov rcx, rax', None, ''),
    ('effective_selector_index', 0x144E0AE8B, 'ffc2', 'inc edx', None, ''),
    ('effective_selector_index', 0x144E0AE8D, 'e86ebcfdff', 'call 0x144de6b00', None, 'call 0x144de6b00 ClampedRoundEntry'),
    ('effective_selector_index', 0x144E0AE92, '8b4004', 'mov eax, dword ptr [rax + 4]', None, 'load round entry +4 fam_table_level'),
    ('effective_selector_index', 0x144E0AE95, '85c0', 'test eax, eax', None, ''),
    ('effective_selector_index', 0x144E0AE97, '7fc8', 'jg 0x144e0ae61', None, 'jg return override level when >0'),
    ('effective_selector_index', 0x144E0AE99, '8b839c010000', 'mov eax, dword ptr [rbx + 0x19c]', None, ''),
    ('effective_selector_index', 0x144E0AEA9, 'c3', 'ret', None, ''),
    ('effective_selector_index', 0x144E0AEB5, 'c3', 'ret', None, 'return current_level_index'),
    ('enum_registration', 0x144D052D0, '4883ec28', 'sub rsp, 0x28', None, 'EnumRegistration prologue'),
    ('enum_registration', 0x144D052D4, '80f901', 'cmp cl, 1', None, 'cl == 1 (UClass static-class path vs enum display-name path)'),
    ('enum_registration', 0x144D052D7, '7533', 'jne 0x144d0530c', None, ''),
    ('enum_registration', 0x144D052D9, '488b05d88cdf03', 'mov rax, qword ptr [rip + 0x3df8cd8]', 0x148AFDFB8, ''),
    ('enum_registration', 0x144D052E0, '4885c0', 'test rax, rax', None, ''),
    ('enum_registration', 0x144D052E3, '754d', 'jne 0x144d05332', None, ''),
    ('enum_registration', 0x144D052E5, 'e8b6d2fbff', 'call 0x144cc25a0', None, 'call 0x144cc25a0 (enum helper; also pointer at default ctx+0x108)'),
    ('enum_registration', 0x144D052EA, '488bd0', 'mov rdx, rax', None, ''),
    ('enum_registration', 0x144D052ED, '4c8d05a451be02', 'lea r8, [rip + 0x2be51a4]', 0x1478EA498, 'lea r8,[rip+...] -> wide enum name 0x1478ea498'),
    ('enum_registration', 0x144D052F4, '488d0dd5ffffff', 'lea rcx, [rip - 0x2b]', 0x144D052D0, 'lea rcx,[rip-0x2b] -> own function 0x144d052d0'),
    ('enum_registration', 0x144D052FB, 'e8d06a7cfc', 'call 0x1414cbdd0', None, 'call 0x1414cbdd0 register/allocate enum reflection object'),
    ('enum_registration', 0x144D05300, '488905b18cdf03', 'mov qword ptr [rip + 0x3df8cb1], rax', 0x148AFDFB8, 'store result in enum class slot +8 (0x148afdfb8)'),
    ('enum_registration', 0x144D05307, '4883c428', 'add rsp, 0x28', None, ''),
    ('enum_registration', 0x144D0530B, 'c3', 'ret', None, ''),
    ('enum_registration', 0x144D0530C, '488b059d8cdf03', 'mov rax, qword ptr [rip + 0x3df8c9d]', 0x148AFDFB0, ''),
    ('enum_registration', 0x144D05313, '4885c0', 'test rax, rax', None, ''),
    ('enum_registration', 0x144D05316, '751a', 'jne 0x144d05332', None, ''),
    ('enum_registration', 0x144D05318, '488d1549fca303', 'lea rdx, [rip + 0x3a3fc49]', 0x148744F68, 'lea rdx,[rip+...] -> 0x148744f68 (registration record name pool?)'),
    ('enum_registration', 0x144D0531F, '488d0d8a8cdf03', 'lea rcx, [rip + 0x3df8c8a]', 0x148AFDFB0, 'lea rcx,[rip+...] -> enum class slot 0x148afdfb0'),
    ('enum_registration', 0x144D05326, 'e8d58a7efc', 'call 0x1414ede00', None, 'call 0x1414ede00 init static class slot 0x148afdfb0'),
    ('enum_registration', 0x144D0532B, '488b057e8cdf03', 'mov rax, qword ptr [rip + 0x3df8c7e]', 0x148AFDFB0, 'load class slot 0x148afdfb0'),
    ('enum_registration', 0x144D05332, '4883c428', 'add rsp, 0x28', None, ''),
    ('enum_registration', 0x144D05336, 'c3', 'ret', None, 'ret'),
    ('fam_alcohol_gate', 0x144DCDA68, 'e883060000', 'call 0x144dce0f0', None, 'call 0x144dce0f0 RequirementsMet(item,owned)'),
    ('fam_alcohol_gate', 0x144DCDA71, '807c245000', 'cmp byte ptr [rsp + 0x50], 0', None, 'check stack waiver byte arg5'),
    ('fam_alcohol_gate', 0x144DCDA78, '48638750010000', 'movsxd rax, dword ptr [rdi + 0x150]', None, 'item+0x150 required fam-alcohol percent (s32)'),
    ('fam_alcohol_gate', 0x144DCDA87, '486bce64', 'imul rcx, rsi, 0x64', None, 'rcx = cur * 100 (s64)'),
    ('fam_alcohol_gate', 0x144DCDA8E, '480fafd3', 'imul rdx, rbx', None, 'rdx = required_percent * max (s64)'),
    ('fam_alcohol_gate', 0x144DCDA92, '483bca', 'cmp rcx, rdx', None, 'cmp cur*100 vs req*max (gate iff >=)'),
    ('fam_weight_scale', 0x144DED240, '440fb6c9', 'movzx r9d, cl', None, 'FamWeightScale: mode = cl (u8)'),
    ('fam_weight_scale', 0x144DED244, '84c9', 'test cl, cl', None, 'test mode==0 -> return 1.0f'),
    ('fam_weight_scale', 0x144DED248, '4183e901', 'sub r9d, 1', None, 'mode-1'),
    ('fam_weight_scale', 0x144DED24E, '4183f901', 'cmp r9d, 1', None, 'mode==2 path'),
    ('fam_weight_scale', 0x144DED254, '4585c0', 'test r8d, r8d', None, 'mode 2: test max>0 else 1.0f'),
    ('fam_weight_scale', 0x144DED259, '4863ca', 'movsxd rcx, edx', None, 'mode 2: movsxd cur'),
    ('fam_weight_scale', 0x144DED25C, '4803c9', 'add rcx, rcx', None, '2*cur'),
    ('fam_weight_scale', 0x144DED262, '483bc8', 'cmp rcx, rax', None, 'signed 64-bit compare 2*cur vs max'),
    ('fam_weight_scale', 0x144DED267, 'f30f1005895bb601', 'movss xmm0, dword ptr [rip + 0x1b65b89]', 0x146952DF8, 'mode 2: return 2.0f ([0x146952df8])'),
    ('fam_weight_scale', 0x144DED270, '4585c0', 'test r8d, r8d', None, 'mode 1: test max>0 else 0.0f'),
    ('fam_weight_scale', 0x144DED284, 'f30f5ec8', 'divss xmm1, xmm0', None, 'mode 1: divss f32(cur)/f32(max)'),
    ('fam_weight_scale', 0x144DED28B, 'f30f5d0da590b301', 'minss xmm1, dword ptr [rip + 0x1b390a5]', 0x146926338, 'mode 1: minss ratio,1.0f'),
    ('fam_weight_scale', 0x144DED293, 'f30f5fc8', 'maxss xmm1, xmm0', None, 'mode 1: maxss ratio,0.0f'),
    ('fam_weight_scale', 0x144DED2A2, 'f30f10058e90b301', 'movss xmm0, dword ptr [rip + 0x1b3908e]', 0x146926338, 'default/out-of-range mode -> 1.0f ([0x146926338])'),
    ('find_player_progress', 0x144DF17E0, '48895c2408', 'mov qword ptr [rsp + 8], rbx', None, 'FindPlayerProgress prologue'),
    ('find_player_progress', 0x144DF17ED, 'e89e5e11fe', 'call 0x142f07690', None, 'call 0x142f07690 GetWorld(MS)'),
    ('find_player_progress', 0x144DF1803, '488bb828020000', 'mov rdi, qword ptr [rax + 0x228]', None, 'world+0x228 GameInstance pointer'),
    ('find_player_progress', 0x144DF1842, '488d5030', 'lea rdx, [rax + 0x30]', None, 'lea rdx,[rax+0x30] (class chain of subsystem class)'),
    ('find_player_progress', 0x144DF1846, '48634038', 'movsxd rax, dword ptr [rax + 0x38]', None, 'class depth'),
    ('find_player_progress', 0x144DF184A, '3b4338', 'cmp eax, dword ptr [rbx + 0x38]', None, 'compare depth'),
    ('find_player_progress', 0x144DF1856, '483914c8', 'cmp qword ptr [rax + rcx*8], rdx', None, 'compare class ptr in chain'),
    ('get_game_selector', 0x144E0AEC0, '4883ec28', 'sub rsp, 0x28', None, 'ResolveGameLevelDataAsset prologue'),
    ('get_game_selector', 0x144E0AEC4, '4c8b81d0020000', 'mov r8, qword ptr [rcx + 0x2d0]', None, 'progress+0x2d0 rule_data'),
    ('get_game_selector', 0x144E0AECB, '4d85c0', 'test r8, r8', None, ''),
    ('get_game_selector', 0x144E0AECE, '0f84a0000000', 'je 0x144e0af74', None, ''),
    ('get_game_selector', 0x144E0AED4, '8d42ff', 'lea eax, [rdx - 1]', None, 'eax = edx - 1 (one-based -> zero-based)'),
    ('get_game_selector', 0x144E0AEDF, '413b8020010000', 'cmp eax, dword ptr [r8 + 0x120]', None, 'bounds check index vs rule+0x120 count'),
    ('get_game_selector', 0x144E0AEE6, '0f8d88000000', 'jge 0x144e0af74', None, ''),
    ('get_game_selector', 0x144E0AEF3, '48897c2420', 'mov qword ptr [rsp + 0x20], rdi', None, ''),
    ('get_game_selector', 0x144E0AEF8, '488d0c80', 'lea rcx, [rax + rax*4]', None, 'entry index*5*8 = 0x28 stride (soft ref 0x28 bytes)'),
    ('get_game_selector', 0x144E0AEFC, '498b8018010000', 'mov rax, qword ptr [r8 + 0x118]', None, 'rule+0x118 game_levels soft refs array'),
    ('get_game_selector', 0x144E0AF03, '488d3cc8', 'lea rdi, [rax + rcx*8]', None, ''),
    ('get_game_selector', 0x144E0AF0A, 'e8a1366afc', 'call 0x1414ae5b0', None, 'call 0x1414ae5b0 (soft ref resolve)'),
    ('get_game_selector', 0x144E0AF12, '4885c0', 'test rax, rax', None, ''),
    ('get_game_selector', 0x144E0AF17, '48394708', 'cmp qword ptr [rdi + 8], rax', None, ''),
    ('get_game_selector', 0x144E0AF1F, '743f', 'je 0x144e0af60', None, ''),
    ('get_game_selector', 0x144E0AF36, '4885db', 'test rbx, rbx', None, ''),
    ('get_game_selector', 0x144E0AF39, '7425', 'je 0x144e0af60', None, ''),
    ('get_game_selector', 0x144E0AF3D, 'e8ae11f0ff', 'call 0x144d0c0f0', None, 'call 0x144d0c0f0 BCS_GameLevelDataAsset::StaticClass'),
    ('get_game_selector', 0x144E0AF42, '488b5310', 'mov rdx, qword ptr [rbx + 0x10]', None, ''),
    ('get_game_selector', 0x144E0AF4A, '48634038', 'movsxd rax, dword ptr [rax + 0x38]', None, 'class chain depth'),
    ('get_game_selector', 0x144E0AF4E, '3b4238', 'cmp eax, dword ptr [rdx + 0x38]', None, ''),
    ('get_game_selector', 0x144E0AF51, '7f0d', 'jg 0x144e0af60', None, ''),
    ('get_game_selector', 0x144E0AF5A, '4c3904c8', 'cmp qword ptr [rax + rcx*8], r8', None, 'class chain contains BCS_GameLevelDataAsset'),
    ('get_game_selector', 0x144E0AF5E, '7402', 'je 0x144e0af62', None, ''),
    ('get_game_selector', 0x144E0AF60, '33db', 'xor ebx, ebx', None, ''),
    ('get_game_selector', 0x144E0AF74, '33c0', 'xor eax, eax', None, 'return null (xor eax,eax)'),
    ('get_game_selector', 0x144E0AF7A, 'c3', 'ret', None, ''),
    ('has_waiver', 0x144DE6370, '4885d2', 'test rdx, rdx', None, 'HasWaiver: item null test'),
    ('has_waiver', 0x144DE63A2, 'e869d56efc', 'call 0x1414d3910', None, 'call 0x1414d3910 (find waiver entry in ctx+0x10/+0x18)'),
    ('has_waiver', 0x144DE63C9, 'e802ee6dfc', 'call 0x1414c51d0', None, 'call 0x1414c51d0 (key compare)'),
    ('has_waiver', 0x144DE63CE, '84c0', 'test al, al', None, 'test al,al (match result)'),
    ('has_waiver', 0x144DE63D5, 'e896fcffff', 'call 0x144de6070', None, 'call 0x144de6070 ModifierEntryResolveHelper'),
    ('has_waiver', 0x144DE640B, 'c3', 'ret', None, 'ret'),
    ('item_modifier', 0x144DE6270, '4889742410', 'mov qword ptr [rsp + 0x10], rsi', None, 'ItemModifier prologue'),
    ('item_modifier', 0x144DE6280, '4885d2', 'test rdx, rdx', None, 'item null test -> default 1.0f'),
    ('item_modifier', 0x144DE6285, 'f30f1005ab00b401', 'movss xmm0, dword ptr [rip + 0x1b400ab]', 0x146926338, 'movss default 1.0f ([0x146926338])'),
    ('item_modifier', 0x144DE62BD, 'e84ed66efc', 'call 0x1414d3910', None, 'call 0x1414d3910 (TSet/TSortedMap find ctx+0x20 item entries)'),
    ('item_modifier', 0x144DE62CD, '48c1e704', 'shl rdi, 4', None, 'shl rdi,4 (entry stride 0x10)'),
    ('item_modifier', 0x144DE62E9, 'e8e2ee6dfc', 'call 0x1414c51d0', None, 'call 0x1414c51d0 (key compare entry+8 vs item key)'),
    ('item_modifier', 0x144DE62F5, 'e876fdffff', 'call 0x144de6070', None, 'call 0x144de6070 ModifierEntryResolveHelper'),
    ('item_modifier', 0x144DE6312, 'ff15f8c5b001', 'call qword ptr [rip + 0x1b0c5f8]', 0x1468F2910, 'call [IAT _finite] (vcruntime/api-ms hero _finite)'),
    ('item_modifier', 0x144DE631F, '0f2ff0', 'comiss xmm6, xmm0', None, 'comiss weight,0.0f (keep iff finite and >=0)'),
    ('item_modifier', 0x144DE6352, 'c3', 'ret', None, 'ret'),
    ('modifier_entry_helper', 0x144DE607E, 'e81dea71fc', 'call 0x141504aa0', None, 'call 0x141504aa0 (weak object ptr get on soft ref)'),
    ('modifier_entry_helper', 0x144DE608F, '48394608', 'cmp qword ptr [rsi + 8], rax', None, 'cmp qword [rsi+8],rax (present/equal check)'),
    ('modifier_entry_helper', 0x144DE60CA, '4885db', 'test rbx, rbx', None, 'test rbx,rbx (resolved object null)'),
    ('modifier_entry_helper', 0x144DE6102, 'a900004008', 'test eax, 0x8400000', None, 'test eax,0x8400000 (UObject flags filter)'),
    ('modifier_entry_helper', 0x144DE6109, '803db028b30300', 'cmp byte ptr [rip + 0x3b328b0], 0', 0x1489189C0, 'cmp byte [rip+...],0 (static guard)'),
    ('modifier_entry_helper', 0x144DE618F, 'e83c61f1ff', 'call 0x144cfc2d0', None, 'call 0x144cfc2d0 BCS_FamSkillItemDataAsset::StaticClass'),
    ('modifier_entry_helper', 0x144DE61B7, 'c3', 'ret', None, 'ret (helper alternative exit)'),
    ('modifier_entry_helper', 0x144DE61BF, 'c3', 'ret', None, 'ret (helper exit)'),
    ('pair_entry_lookup', 0x144DE5F90, '4885d2', 'test rdx, rdx', None, 'PairModifierEntryLookup: item null test'),
    ('pair_entry_lookup', 0x144DE5FCD, 'e83ed96efc', 'call 0x1414d3910', None, 'call 0x1414d3910 (find pair entries ctx+0x20/+0x28)'),
    ('pair_entry_lookup', 0x144DE5FE1, '48c1e704', 'shl rdi, 4', None, 'shl rdi,4 entry stride'),
    ('pair_entry_lookup', 0x144DE5FF9, 'e8d2f16dfc', 'call 0x1414c51d0', None, 'call 0x1414c51d0 (key compare)'),
    ('pair_entry_lookup', 0x144DE6005, 'e866000000', 'call 0x144de6070', None, 'call 0x144de6070 ModifierEntryResolveHelper'),
    ('pair_entry_lookup', 0x144DE6022, 'ff15e8c8b001', 'call qword ptr [rip + 0x1b0c8e8]', 0x1468F2910, 'call [IAT _finite]'),
    ('pair_entry_lookup', 0x144DE602F, '0f2ff0', 'comiss xmm6, xmm0', None, 'comiss weight,0.0f'),
    ('pair_entry_lookup', 0x144DE6062, 'c3', 'ret', None, 'ret'),
    ('pair_modifier', 0x144DE6248, 'e833fdffff', 'call 0x144de5f80', None, 'call 0x144de5f80 PairModifierEntryLookup(ctx,a)'),
    ('pair_modifier', 0x144DE6258, 'e823fdffff', 'call 0x144de5f80', None, 'call 0x144de5f80 PairModifierEntryLookup(ctx,b)'),
    ('pair_modifier', 0x144DE625D, 'f30f59f0', 'mulss xmm6, xmm0', None, 'mulss result = lookup(a) * lookup(b)'),
    ('pair_modifier', 0x144DE626E, 'c3', 'ret', None, 'ret'),
    ('requirements_met', 0x144DCE116, '8b8138010000', 'mov eax, dword ptr [rcx + 0x138]', None, 'RequirementsMet: item+0x138 required special drink count'),
    ('requirements_met', 0x144DCE122, '85c0', 'test eax, eax', None, 'test required special drink count'),
    ('requirements_met', 0x144DCE124, '7f15', 'jg 0x144dce13b', None, 'jg 0x144dce13b (required special drinks > 0 -> owned scan)'),
    ('requirements_met', 0x144DCE126, '83b94801000000', 'cmp dword ptr [rcx + 0x148], 0', None, 'item+0x148 required unlocked drink ref count'),
    ('requirements_met', 0x144DCE13B, '498b1f', 'mov rbx, qword ptr [r15]', None, 'owned array begin ptr (TSet/array data)'),
    ('requirements_met', 0x144DCE13E, '49634708', 'movsxd rax, dword ptr [r15 + 8]', None, 'owned count at +8 (s32)'),
    ('requirements_met', 0x144DCE188, '4c8b03', 'mov r8, qword ptr [rbx]', None, 'owned entry pointer (owned array element qword)'),
    ('requirements_met', 0x144DCE18B, '4d85c0', 'test r8, r8', None, 'skip null owned entry'),
    ('requirements_met', 0x144DCE190, '41387830', 'cmp byte ptr [r8 + 0x30], dil', None, 'owned+0x30 flag byte must be nonzero'),
    ('requirements_met', 0x144DCE196, '41387848', 'cmp byte ptr [r8 + 0x48], dil', None, 'owned+0x48 flag byte must be nonzero'),
    ('requirements_met', 0x144DCE19C, '41387849', 'cmp byte ptr [r8 + 0x49], dil', None, 'owned+0x49 flag byte must be zero'),
    ('requirements_met', 0x144DCE1A2, '4983c034', 'add r8, 0x34', None, 'owned drink id field at +0x34'),
    ('requirements_met', 0x144DCE1B1, 'e8ca7549fc', 'call 0x141265780', None, 'call 0x141265780 (TSet/array add distinct drink id)'),
    ('requirements_met', 0x144DCE255, '413bbe38010000', 'cmp edi, dword ptr [r14 + 0x138]', None, 'compare distinct count (edi) vs required special drink count'),
    ('requirements_met', 0x144DCE25C, '0f8ca7000000', 'jl 0x144dce309', None, 'jl 0x144dce309 -> false when distinct owned < required'),
    ('requirements_met', 0x144DCE262, '498bbe40010000', 'mov rdi, qword ptr [r14 + 0x140]', None, 'item+0x140 required drink soft refs array'),
    ('requirements_met', 0x144DCE269, '49638648010000', 'movsxd rax, dword ptr [r14 + 0x148]', None, 'item+0x148 required drink count (s32)'),
    ('requirements_met', 0x144DCE27B, '0f8499000000', 'je 0x144dce31a', None, 'je 0x144dce31a -> true when required drinks array empty'),
    ('requirements_met', 0x144DCE284, 'e827036efc', 'call 0x1414ae5b0', None, 'call 0x1414ae5b0 (soft ref resolve get)'),
    ('requirements_met', 0x144DCE28C, '4885c0', 'test rax, rax', None, 'test resolved drink != 0'),
    ('requirements_met', 0x144DCE2B7, 'e8e4ebf1ff', 'call 0x144cecea0', None, 'call 0x144cecea0 BCS_DrinkDataAsset::StaticClass'),
    ('requirements_met', 0x144DCE2D4, '4c3904c8', 'cmp qword ptr [rax + rcx*8], r8', None, 'class chain contains BCS_DrinkDataAsset'),
    ('requirements_met', 0x144DCE2D8, '752f', 'jne 0x144dce309', None, 'jne 0x144dce309 -> false on class mismatch'),
    ('requirements_met', 0x144DCE2F0, '488b10', 'mov rdx, qword ptr [rax]', None, 'owned entry pointer in membership scan'),
    ('requirements_met', 0x144DCE2F3, '4885d2', 'test rdx, rdx', None, 'skip null owned entry'),
    ('requirements_met', 0x144DCE2F8, '8b4b34', 'mov ecx, dword ptr [rbx + 0x34]', None, 'resolved drink+0x34 drink id'),
    ('requirements_met', 0x144DCE2FB, '394a34', 'cmp dword ptr [rdx + 0x34], ecx', None, 'owned+0x34 drink id == resolved drink id'),
    ('requirements_met', 0x144DCE2FE, '740d', 'je 0x144dce30d', None, 'je 0x144dce30d -> drink satisfied, next required'),
    ('requirements_met', 0x144DCE309, '32c0', 'xor al, al', None, 'return false (xor al,al)'),
    ('requirements_met', 0x144DCE30D, '4883c728', 'add rdi, 0x28', None, 'required drink array stride 0x28'),
    ('requirements_met', 0x144DCE314, '0f8567ffffff', 'jne 0x144dce281', None, 'jne 0x144dce281 next required drink'),
    ('requirements_met', 0x144DCE31A, 'b001', 'mov al, 1', None, 'return true (mov al,1)'),
    ('requirements_met', 0x144DCE33E, 'c3', 'ret', None, 'RequirementsMet ret'),
    ('resolve_item', 0x144DF296D, 'e83ebc6bfc', 'call 0x1414ae5b0', None, 'call 0x1414ae5b0 soft ref resolve'),
    ('resolve_item', 0x144DF297A, '48394708', 'cmp qword ptr [rdi + 8], rax', None, 'cmp soft ref +8 path qword vs 0 (null check)'),
    ('resolve_item', 0x144DF2989, 'e802316efc', 'call 0x1414d5a90', None, 'call 0x1414d5a90 lazy resolve helper'),
    ('resolve_item', 0x144DF29DA, 'c3', 'ret', None, ''),
    ('round_entry', 0x144DE6B00, '448b4138', 'mov r8d, dword ptr [rcx + 0x38]', None, 'ClampedRoundEntry: count = selector+0x38'),
    ('round_entry', 0x144DE6B04, '4c8bc9', 'mov r9, rcx', None, ''),
    ('round_entry', 0x144DE6B07, '4585c0', 'test r8d, r8d', None, ''),
    ('round_entry', 0x144DE6B0A, '7508', 'jne 0x144de6b14', None, ''),
    ('round_entry', 0x144DE6B0C, '488d056d4db502', 'lea rax, [rip + 0x2b54d6d]', 0x14793B880, 'lea rax,[rip+...] -> static default round record 0x14793b880'),
    ('round_entry', 0x144DE6B13, 'c3', 'ret', None, ''),
    ('round_entry', 0x144DE6B14, '418d48ff', 'lea ecx, [r8 - 1]', None, ''),
    ('round_entry', 0x144DE6B18, '8d42ff', 'lea eax, [rdx - 1]', None, ''),
    ('round_entry', 0x144DE6B1B, '3bc1', 'cmp eax, ecx', None, ''),
    ('round_entry', 0x144DE6B1D, '440f4cc2', 'cmovl r8d, edx', None, ''),
    ('round_entry', 0x144DE6B21, '33c0', 'xor eax, eax', None, 'xor eax,eax'),
    ('round_entry', 0x144DE6B23, '418d48ff', 'lea ecx, [r8 - 1]', None, ''),
    ('round_entry', 0x144DE6B27, '85c9', 'test ecx, ecx', None, ''),
    ('round_entry', 0x144DE6B29, '0f4fc1', 'cmovg eax, ecx', None, ''),
    ('round_entry', 0x144DE6B2C, '4898', 'cdqe', None, ''),
    ('round_entry', 0x144DE6B2E, '48c1e004', 'shl rax, 4', None, 'idx << 4 (round entry stride 0x10)'),
    ('round_entry', 0x144DE6B32, '49034130', 'add rax, qword ptr [r9 + 0x30]', None, 'base = selector+0x30 round array'),
    ('round_entry', 0x144DE6B36, 'c3', 'ret', None, ''),
    ('select_random', 0x144DF6298, '4c893a', 'mov qword ptr [rdx], r15', None, 'zero outItem (*arg2 = 0)'),
    ('select_random', 0x144DF62A2, '458838', 'mov byte ptr [r8], r15b', None, 'zero outBool (*arg3 = 0)'),
    ('select_random', 0x144DF62A5, '41c701ffffffff', 'mov dword ptr [r9], 0xffffffff', None, 'initialize outInt (*arg4 = -1)'),
    ('select_random', 0x144DF62B0, '4c897d88', 'mov qword ptr [rbp - 0x78], r15', None, 'zero local primary/fallback qword [rbp-0x78]'),
    ('select_random', 0x144DF62B4, '4c897d90', 'mov qword ptr [rbp - 0x70], r15', None, 'zero local secondary qword [rbp-0x70]'),
    ('select_random', 0x144DF6367, '488b8fb8000000', 'mov rcx, qword ptr [rdi + 0xb8]', None, 'actor+0xb8 status holder pointer'),
    ('select_random', 0x144DF637B, '4c8ba140030000', 'mov r12, qword ptr [rcx + 0x340]', None, 'status+0x340 fam alcohol holder'),
    ('select_random', 0x144DF638E, '458ba42424010000', 'mov r12d, dword ptr [r12 + 0x124]', None, 'fam holder +0x124 current fam alcohol'),
    ('select_random', 0x144DF6396, '8bb92c010000', 'mov edi, dword ptr [rcx + 0x12c]', None, 'fam holder +0x12c max fam alcohol'),
    ('select_random', 0x144DF6406, 'e8c5490100', 'call 0x144e0add0', None, 'call 0x144e0add0 SelectEffectiveLevelIndex'),
    ('select_random', 0x144DF6410, 'e8ab4a0100', 'call 0x144e0aec0', None, 'call 0x144e0aec0 ResolveGameLevelDataAsset (GetGameSelector)'),
    ('select_random', 0x144DF6421, '488b9838010000', 'mov rbx, qword ptr [rax + 0x138]', None, 'selector+0x138 items pointer'),
    ('select_random', 0x144DF642B, '48638040010000', 'movsxd rax, dword ptr [rax + 0x140]', None, 'selector+0x140 item count (s32)'),
    ('select_random', 0x144DF6435, '486bf038', 'imul rsi, rax, 0x38', None, 'item entry stride 0x38 (56 bytes)'),
    ('select_random', 0x144DF6460, 'f30f104328', 'movss xmm0, dword ptr [rbx + 0x28]', None, 'item entry +0x28 raw weight float'),
    ('select_random', 0x144DF6483, 'e8d8c4ffff', 'call 0x144df2960', None, 'call 0x144df2960 ResolveFamSkillItemSoftRef'),
    ('select_random', 0x144DF6494, '80783000', 'cmp byte ptr [rax + 0x30], 0', None, 'item+0x30 enabled byte check'),
    ('select_random', 0x144DF64A4, 'e8b7fefeff', 'call 0x144de6360', None, 'call 0x144de6360 HasWaiver(ctx,item)'),
    ('select_random', 0x144DF64BA, 'e89175fdff', 'call 0x144dcda50', None, 'call 0x144dcda50 FamAlcoholGate(item,owned,cur,max,waiver)'),
    ('select_random', 0x144DF64C3, '0fb64b2c', 'movzx ecx, byte ptr [rbx + 0x2c]', None, 'entry+0x2c scaling mode byte (EBCS_FamSkillWeightScaling)'),
    ('select_random', 0x144DF64CD, 'e86e6dffff', 'call 0x144ded240', None, 'call 0x144ded240 FamWeightScale(mode,cur,max)'),
    ('select_random', 0x144DF64D8, 'f30f597328', 'mulss xmm6, dword ptr [rbx + 0x28]', None, 'mulss effective weight = scale * raw weight'),
    ('select_random', 0x144DF654C, '0fb65d50', 'movzx ebx, byte ptr [rbp + 0x50]', None, 'byte arg5 flag (bypass chance check when nonzero)'),
    ('select_random', 0x144DF6550, '84db', 'test bl, bl', None, 'test arg5 flag'),
    ('select_random', 0x144DF6552, '0f85a0000000', 'jne 0x144df65f8', None, 'jne 0x144df65f8 -> weighted path bypassing rand threshold'),
    ('select_random', 0x144DF6558, '4183be5801000000', 'cmp dword ptr [r14 + 0x158], 0', None, 'selector+0x158 combo group count; skip chance if zero'),
    ('select_random', 0x144DF656F, 'f3450f108648010000', 'movss xmm8, dword ptr [r14 + 0x148]', None, 'selector+0x148 combo base chance float'),
    ('select_random', 0x144DF6586, 'f3440f5d05a9fdb201', 'minss xmm8, dword ptr [rip + 0x1b2fda9]', 0x146926338, 'minss base chance with 1.0f ([0x146926338])'),
    ('select_random', 0x144DF658F, 'f3440f5fc7', 'maxss xmm8, xmm7', None, 'maxss clamped chance with 0.0f'),
    ('select_random', 0x144DF65A2, '66410f6ef4', 'movd xmm6, r12d', None, 'float(cur fam alcohol)'),
    ('select_random', 0x144DF65B1, 'f30f5ef0', 'divss xmm6, xmm0', None, 'divss cur / max'),
    ('select_random', 0x144DF65B5, 'f30f5d357bfdb201', 'minss xmm6, dword ptr [rip + 0x1b2fd7b]', 0x146926338, 'minss ratio with 1.0f ([0x146926338])'),
    ('select_random', 0x144DF65BD, 'f30f5ff7', 'maxss xmm6, xmm7', None, 'maxss ratio with 0.0f'),
    ('select_random', 0x144DF65C6, 'f3410f59f0', 'mulss xmm6, xmm8', None, 'mulss chance = ratio * clamped base chance'),
    ('select_random', 0x144DF65D9, 'ff1549c8af01', 'call qword ptr [rip + 0x1afc849]', 0x1468F2E28, 'call [IAT rand] (api-ms-win-crt-utility rand)'),
    ('select_random', 0x144DF65DF, '25ff7f0000', 'and eax, 0x7fff', None, 'rand15 = rand() & 0x7fff'),
    ('select_random', 0x144DF65EB, 'f30f5905c1c6b501', 'mulss xmm0, dword ptr [rip + 0x1b5c6c1]', 0x146952CB4, 'mulss rand15 * 0x38000100f ([0x146952cb4])'),
    ('select_random', 0x144DF65F3, '0f2ff0', 'comiss xmm6, xmm0', None, 'comiss chance, threshold (weighted iff chance > threshold)'),
    ('select_random', 0x144DF6600, '4c897c2450', 'mov qword ptr [rsp + 0x50], r15', None, 'weighted_picker rngState local = 0 (NULL -> rand path)'),
    ('select_random', 0x144DF663C, 'e85fcfffff', 'call 0x144df35a0', None, 'call 0x144df35a0 WeightedPicker(sel,cands,owned,cur,max,ctx,flag,..,rngState=NULL)'),
    ('select_random', 0x144DF664D, 'c60001', 'mov byte ptr [rax], 1', None, 'outBool=1 on weighted success'),
    ('select_random', 0x144DF6657, '837c247000', 'cmp dword ptr [rsp + 0x70], 0', None, 'candidate count == 0 -> skip uniform, go to fallback'),
    ('select_random', 0x144DF6669, 'e8c2d7ffff', 'call 0x144df3e30', None, 'call 0x144df3e30 UniformPicker(candidates,ctx,rngState=NULL)'),
    ('select_random', 0x144DF668E, '488b87d0020000', 'mov rax, qword ptr [rdi + 0x2d0]', None, 'rule_data = actor+0x2d0'),
    ('select_random', 0x144DF669E, '83b8c801000000', 'cmp dword ptr [rax + 0x1c8], 0', None, 'rule+0x1c8 fallback item count'),
    ('select_random', 0x144DF66BB, '488bb8c0010000', 'mov rdi, qword ptr [rax + 0x1c0]', None, 'rule+0x1c0 fallback item soft refs array'),
    ('select_random', 0x144DF66C9, '488d0c80', 'lea rcx, [rax + rax*4]', None, 'fallback array stride 0x28 (40 bytes)'),
    ('select_random', 0x144DF673B, '4c3904c8', 'cmp qword ptr [rax + rcx*8], r8', None, 'fallback soft ref +8 path qword vs zero (present test)'),
    ('select_random', 0x144DF6741, '807b3000', 'cmp byte ptr [rbx + 0x30], 0', None, 'fallback item+0x30 enabled byte'),
    ('select_random', 0x144DF674D, 'e80efcfeff', 'call 0x144de6360', None, 'call 0x144de6360 HasWaiver'),
    ('select_random', 0x144DF6765, 'e8e672fdff', 'call 0x144dcda50', None, 'call 0x144dcda50 FamAlcoholGate'),
    ('select_random', 0x144DF6775, 'c745a00000803f', 'mov dword ptr [rbp - 0x60], 0x3f800000', None, 'fallback Candidate.weight = 1.0f (0x3f800000)'),
    ('select_random', 0x144DF67D1, 'e85ad6ffff', 'call 0x144df3e30', None, 'call 0x144df3e30 UniformPicker on fallback candidates'),
    ('selector_context', 0x144E0AB39, 'e8425b67ff', 'call 0x144480680', None, 'call 0x144480680 stub (returns false; dead branch)'),
    ('selector_context', 0x144E0AB3E, '84c0', 'test al, al', None, ''),
    ('selector_context', 0x144E0AB40, '7558', 'jne 0x144e0ab9a', None, ''),
    ('selector_context', 0x144E0AB42, 'e8395b67ff', 'call 0x144480680', None, ''),
    ('selector_context', 0x144E0AB4B, '488b83d0020000', 'mov rax, qword ptr [rbx + 0x2d0]', None, 'progress+0x2d0 rule_data'),
    ('selector_context', 0x144E0AB52, '4885c0', 'test rax, rax', None, ''),
    ('selector_context', 0x144E0AB57, '8b8020010000', 'mov eax, dword ptr [rax + 0x120]', None, 'rule+0x120 game_levels count'),
    ('selector_context', 0x144E0AB5D, '83f801', 'cmp eax, 1', None, 'count > 1?'),
    ('selector_context', 0x144E0AB62, '39839c010000', 'cmp dword ptr [rbx + 0x19c], eax', None, 'progress+0x19c current_level_index == count?'),
    ('selector_context', 0x144E0AB68, '7511', 'jne 0x144e0ab7b', None, ''),
    ('selector_context', 0x144E0AB71, '4883c040', 'add rax, 0x40', None, 'return rule+0x40 modifier context'),
    ('selector_context', 0x144E0AB7B, '80bb5402000001', 'cmp byte ptr [rbx + 0x254], 1', None, 'progress+0x254 byte == 1?'),
    ('selector_context', 0x144E0AB82, '7516', 'jne 0x144e0ab9a', None, ''),
    ('selector_context', 0x144E0AB90, '4883c040', 'add rax, 0x40', None, ''),
    ('selector_context', 0x144E0AB94, '4883c420', 'add rsp, 0x20', None, ''),
    ('selector_context', 0x144E0AB9E, '5b', 'pop rbx', None, ''),
    ('selector_context', 0x144E0AB9F, 'e91cb6fdff', 'jmp 0x144de61c0', None, 'tail jmp 0x144de61c0 DefaultFamModifierContext'),
    ('uniform_picker', 0x144DF3EE0, 'f30f107608', 'movss xmm6, dword ptr [rsi + 8]', None, 'candidate raw weight float [rsi+8]'),
    ('uniform_picker', 0x144DF3EE8, '488b16', 'mov rdx, qword ptr [rsi]', None, 'candidate item pointer [rsi]'),
    ('uniform_picker', 0x144DF3EEB, 'f3440f58c6', 'addss xmm8, xmm6', None, 'addss rawSum += rawWeight'),
    ('uniform_picker', 0x144DF3EF0, 'e87b23ffff', 'call 0x144de6270', None, 'call 0x144de6270 ItemModifier(ctx,item)'),
    ('uniform_picker', 0x144DF3EFC, 'f30f59fe', 'mulss xmm7, xmm6', None, 'mulss adjusted weight = itemModifier * rawWeight'),
    ('uniform_picker', 0x144DF3F25, 'f3440f58cf', 'addss xmm9, xmm7', None, 'addss modSum += adjustedWeight'),
    ('uniform_picker', 0x144DF3F3C, '450f2fca', 'comiss xmm9, xmm10', None, 'comiss modSum, 0.0f'),
    ('uniform_picker', 0x144DF3FA2, '4d85ff', 'test r15, r15', None, ''),
    ('uniform_picker', 0x144DF3FA7, '416947043584b30b', 'imul eax, dword ptr [r15 + 4], 0xbb38435', None, 'xorshift state*0x0bb38435'),
    ('uniform_picker', 0x144DF3FAF, '056b631936', 'add eax, 0x3619636b', None, 'add 0x3619636b'),
    ('uniform_picker', 0x144DF3FB8, 'c1e809', 'shr eax, 9', None, 'shr eax,9'),
    ('uniform_picker', 0x144DF3FBB, '0d0000803f', 'or eax, 0x3f800000', None, 'or eax,0x3f800000'),
    ('uniform_picker', 0x144DF3FC4, 'f30f5c056c23b301', 'subss xmm0, dword ptr [rip + 0x1b3236c]', 0x146926338, 'subss by 1.0f ([0x146926338]) -> unit float'),
    ('uniform_picker', 0x144DF3FDD, 'ff1545eeaf01', 'call qword ptr [rip + 0x1afee45]', 0x1468F2E28, 'call [IAT rand] on rngState==NULL path'),
    ('uniform_picker', 0x144DF3FE3, '25ff7f0000', 'and eax, 0x7fff', None, 'rand() & 0x7fff'),
    ('uniform_picker', 0x144DF3FEF, 'f30f5905bdecb501', 'mulss xmm0, dword ptr [rip + 0x1b5ecbd]', 0x146952CB4, 'mulss rand15 * 0x38000100f'),
    ('uniform_picker', 0x144DF3FF7, 'f3410f59c0', 'mulss xmm0, xmm8', None, 'mulss target = unit * total sum'),
    ('uniform_picker', 0x144DF4024, '410f2fc2', 'comiss xmm0, xmm10', None, 'comiss target, accum'),
    ('uniform_picker', 0x144DF402D, 'f30f58c8', 'addss xmm1, xmm0', None, 'addss accum += weight'),
    ('uniform_picker', 0x144DF4035, '0f2fd1', 'comiss xmm2, xmm1', None, 'comiss target, accum (choose when target <= accum)'),
    ('weighted_picker', 0x144DF35D0, '488910', 'mov qword ptr [rax], rdx', None, ''),
    ('weighted_picker', 0x144DF364C, '4889542438', 'mov qword ptr [rsp + 0x38], rdx', None, ''),
    ('weighted_picker', 0x144DF3651, '399158010000', 'cmp dword ptr [rcx + 0x158], edx', None, 'combos count == 0 -> immediate fail'),
    ('weighted_picker', 0x144DF3690, '488bb150010000', 'mov rsi, qword ptr [rcx + 0x150]', None, 'combo group array base selector+0x150 (group stride 0x68)'),
    ('weighted_picker', 0x144DF36B2, '4803c9', 'add rcx, rcx', None, 'mode 2 check: rcx = 2*cur (signed 64), compare vs max'),
    ('weighted_picker', 0x144DF36D5, 'f30f5ef8', 'divss xmm7, xmm0', None, 'divss cur/max for scaling mode 1'),
    ('weighted_picker', 0x144DF36D9, 'f3410f5dfc', 'minss xmm7, xmm12', None, 'minss clamp ratio with 1.0f'),
    ('weighted_picker', 0x144DF36DE, 'f3410f5ffa', 'maxss xmm7, xmm10', None, 'maxss clamp ratio with 0.0f'),
    ('weighted_picker', 0x144DF36EF, 'f30f597c3758', 'mulss xmm7, dword ptr [rdi + rsi + 0x58]', None, 'mulss g = mode_scale * group+0x58 weight float'),
    ('weighted_picker', 0x144DF379B, 'e8c0f1ffff', 'call 0x144df2960', None, ''),
    ('weighted_picker', 0x144DF37D2, 'e879a2fdff', 'call 0x144dcda50', None, ''),
    ('weighted_picker', 0x144DF3803, 'e858f1ffff', 'call 0x144df2960', None, ''),
    ('weighted_picker', 0x144DF3836, 'e8252bffff', 'call 0x144de6360', None, ''),
    ('weighted_picker', 0x144DF384C, 'e8ffa1fdff', 'call 0x144dcda50', None, ''),
    ('weighted_picker', 0x144DF3866, 'e8052affff', 'call 0x144de6270', None, 'call 0x144de6270 ItemModifier(ctx,item)'),
    ('weighted_picker', 0x144DF387C, 'e8ef29ffff', 'call 0x144de6270', None, ''),
    ('weighted_picker', 0x144DF388E, 'e89d29ffff', 'call 0x144de6230', None, 'call 0x144de6230 PairModifier(ctx,a,b)'),
    ('weighted_picker', 0x144DF3990, 'f30f5841fc', 'addss xmm0, dword ptr [rcx - 4]', None, ''),
    ('weighted_picker', 0x144DF3995, 'f30f5831', 'addss xmm6, dword ptr [rcx]', None, ''),
    ('weighted_picker', 0x144DF39D1, 'ff1539efaf01', 'call qword ptr [rip + 0x1afef39]', 0x1468F2910, ''),
    ('weighted_picker', 0x144DF39E4, '416947043584b30b', 'imul eax, dword ptr [r15 + 4], 0xbb38435', None, 'imul state*0x0bb38435 (xorshift-style PRNG)'),
    ('weighted_picker', 0x144DF39EC, '056b631936', 'add eax, 0x3619636b', None, 'add 0x3619636b'),
    ('weighted_picker', 0x144DF39F5, 'c1e809', 'shr eax, 9', None, 'shr eax,9'),
    ('weighted_picker', 0x144DF39F8, '0d0000803f', 'or eax, 0x3f800000', None, 'or eax,0x3f800000 -> float in [1,2)'),
    ('weighted_picker', 0x144DF3A0F, 'ff1513f4af01', 'call qword ptr [rip + 0x1aff413]', 0x1468F2E28, 'call [IAT rand] on rngState==NULL path'),
    ('weighted_picker', 0x144DF3A15, '25ff7f0000', 'and eax, 0x7fff', None, 'rand() & 0x7fff'),
    ('weighted_picker', 0x144DF3A21, 'f3410f59c0', 'mulss xmm0, xmm8', None, 'mulss rand15 * 0x38000100f'),
    ('weighted_picker', 0x144DF3A26, 'f30f59c6', 'mulss xmm0, xmm6', None, 'mulss threshold * total weight'),
    ('weighted_picker', 0x144DF3A7E, '0f2fd1', 'comiss xmm2, xmm1', None, ''),
    ('weighted_picker', 0x144DF3ADA, 'e851030000', 'call 0x144df3e30', None, 'call 0x144df3e30 UniformPicker for random_pair first pick'),
    ('weighted_picker', 0x144DF3AEC, 'e83f030000', 'call 0x144df3e30', None, 'call 0x144df3e30 UniformPicker for random_pair second pick'),
    ('weighted_picker', 0x144DF3AFA, 'e8f198ffff', 'call 0x144ded3f0', None, 'call 0x144ded3f0 AbilityTagsDisjoint(pick1,pick2)'),
    ('weighted_picker', 0x144DF3B09, '83fb20', 'cmp ebx, 0x20', None, 'max 32 pair attempts (cmp ebx,0x20)'),
    ('weighted_picker', 0x144DF3B0E, '44386d5f', 'cmp byte ptr [rbp + 0x5f], r13b', None, ''),
    ('weighted_picker', 0x144DF3BF4, '418bbf4c010000', 'mov edi, dword ptr [r15 + 0x14c]', None, 'selector+0x14c combo_cost_percent (s32), loaded before cost calls'),
    ('weighted_picker', 0x144DF3BFB, 'e840ccffff', 'call 0x144df0840', None, 'call 0x144df0840 ChangeCostForItem(sel,pick2)'),
    ('weighted_picker', 0x144DF3C08, 'e833ccffff', 'call 0x144df0840', None, 'call 0x144df0840 ChangeCostForItem(sel,pick1)'),
    ('weighted_picker', 0x144DF3C1E, '85ff', 'test edi, edi', None, 'test factor sign'),
    ('weighted_picker', 0x144DF3C20, '660f6ecb', 'movd xmm1, ebx', None, 'movd xmm1, ebx (change cost c1)'),
    ('weighted_picker', 0x144DF3C24, '410f48fd', 'cmovs edi, r13d', None, 'cmovs edi, r13d -> negative factor clamped to 0'),
    ('weighted_picker', 0x144DF3C28, 'f30fe6c9', 'cvtdq2pd xmm1, xmm1', None, 'cvtdq2pd xmm1 -> double(c1)'),
    ('weighted_picker', 0x144DF3C2C, '660f6ec0', 'movd xmm0, eax', None, 'movd xmm0, eax (change cost c2)'),
    ('weighted_picker', 0x144DF3C30, 'f30fe6c0', 'cvtdq2pd xmm0, xmm0', None, 'cvtdq2pd xmm0 -> double(c2)'),
    ('weighted_picker', 0x144DF3C34, 'f20f58c8', 'addsd xmm1, xmm0', None, 'addsd xmm1, xmm0 -> double(c1)+double(c2)'),
    ('weighted_picker', 0x144DF3C38, '660f6ec7', 'movd xmm0, edi', None, 'movd xmm0, edi (factor)'),
    ('weighted_picker', 0x144DF3C3C, 'f30fe6c0', 'cvtdq2pd xmm0, xmm0', None, 'cvtdq2pd xmm0 -> double(factor)'),
    ('weighted_picker', 0x144DF3C40, 'f20f59c8', 'mulsd xmm1, xmm0', None, 'mulsd sum * factor'),
    ('weighted_picker', 0x144DF3C44, 'f20f590d2cf1b501', 'mulsd xmm1, qword ptr [rip + 0x1b5f12c]', 0x146952D78, 'mulsd * [0x146952d78] = 0.01'),
    ('weighted_picker', 0x144DF3C4C, 'f20f5d0d3c65b601', 'minsd xmm1, qword ptr [rip + 0x1b6653c]', 0x14695A190, 'minsd with [0x14695a190] = 2147483647.0'),
    ('weighted_picker', 0x144DF3C54, 'f20f2cc9', 'cvttsd2si ecx, xmm1', None, 'cvttsd2si ecx, xmm1 -> truncate toward zero'),
    ('weighted_picker', 0x144DF3C58, '4885f6', 'test rsi, rsi', None, 'test rsi, rsi (primary pick1 non-null)'),
    ('weighted_picker', 0x144DF3C61, '488b4567', 'mov rax, qword ptr [rbp + 0x67]', None, 'outPrimary pointer [rbp+0x67]'),
    ('weighted_picker', 0x144DF3C65, 'b301', 'mov bl, 1', None, 'mov bl, 1 (outBool success)'),
    ('weighted_picker', 0x144DF3C67, '488930', 'mov qword ptr [rax], rsi', None, 'store outPrimary = pick1'),
    ('weighted_picker', 0x144DF3C6A, '488b456f', 'mov rax, qword ptr [rbp + 0x6f]', None, 'outSecondary pointer [rbp+0x6f]'),
    ('weighted_picker', 0x144DF3C6E, '4c8930', 'mov qword ptr [rax], r14', None, 'store outSecondary = pick2'),
    ('weighted_picker', 0x144DF3C71, '488b4577', 'mov rax, qword ptr [rbp + 0x77]', None, 'outInt pointer [rbp+0x77]'),
    ('weighted_picker', 0x144DF3C75, '8908', 'mov dword ptr [rax], ecx', None, 'store outInt = change cost'),
    ('weighted_picker', 0x144DF3C77, 'e908ffffff', 'jmp 0x144df3b84', None, 'jmp epilogue'),
]

# (va, kind, bytes_hex, note)
CONSTANT_SPECS = [
    (0x146926338, "f32", "0000803f",
     "1.0f: clamp upper bound (minss) and item/pair modifier default"),
    (0x146952DF8, "f32", "00000040",
     "2.0f: FamAlcoholHalfDouble (mode 2) effective weight scale"),
    (0x146952CB4, "f32", "00010038",
     "0x38000100 ~= 1/32768: scale for rand()&0x7fff thresholds/targets"),
    (0x146952D78, "f64", "7b14ae47e17a843f",
     "0.01 double: combo change-cost percent factor"),
    (0x14695A190, "f64", "0000c0ffffffdf41",
     "2147483647.0 double: int32-max cap for combo change cost"),
]

# (kind, va, text, note)
STRING_SPECS = [
    ("ascii", 0x1478EA368, "EBCS_FamSkillWeightScaling::None",
     "enum display-name string (value 0) in the shipping string pool"),
    ("ascii", 0x1478EA390, "EBCS_FamSkillWeightScaling::FamAlcoholRatio",
     "enum display-name string (value 1) in the shipping string pool"),
    ("ascii", 0x1478EA3C0, "EBCS_FamSkillWeightScaling::FamAlcoholHalfDouble",
     "enum display-name string (value 2) in the shipping string pool"),
    ("ascii", 0x1478EA460, "EBCS_FamSkillWeightScaling",
     "ASCII enum type name in the shipping string pool"),
    ("wide", 0x1478EA498, "EBCS_FamSkillWeightScaling",
     "UTF-16LE enum name referenced by EnumRegistration 0x144d052ed (r8 arg)"),
    ("wide", 0x1478DB542, "BCS_FamSkillItemDataAsset",
     "UTF-16LE class-name pool string (class registration metadata in classes.json)"),
    ("wide", 0x147901658, "BCS_FamSkillItemDataAsset",
     "UTF-16LE class-name pool string (second occurrence)"),
    ("wide", 0x1478F2BBA, "BCS_GameLevelDataAsset",
     "UTF-16LE class-name pool string (class registration metadata in classes.json)"),
    ("wide", 0x1479039B0, "BCS_GameLevelDataAsset",
     "UTF-16LE class-name pool string (second occurrence)"),
    ("wide", 0x1478B2E3A, "BCS_DrinkDataAsset",
     "UTF-16LE class-name pool string (class registration metadata in classes.json)"),
    ("wide", 0x1478BEB70, "BCS_DrinkDataAsset",
     "UTF-16LE class-name pool string (second occurrence)"),
    ("wide", 0x1478FBED2, "BCS_PlayerProgressSubsystem",
     "UTF-16LE class-name pool string (class registration metadata in classes.json)"),
    ("wide", 0x147919BD0, "BCS_PlayerProgressSubsystem",
     "UTF-16LE class-name pool string (second occurrence)"),
]

STATIC_OBJECT_SPECS = [
    {
        "name": "round_default_record",
        "va": 0x14793B880,
        "size": 16,
        "sha256": "4ab5e45571b9db4e2d397a37fe9ef3b436ccd6f764544c306518f679774e5f37",
        "fields": {"word_0": 0, "fam_table_level": 0, "word_8": 10, "word_12": 0},
        "note": ("static RoundEntry returned by ClampedRoundEntry 0x144de6b00 when the selector round count is 0; "
                 "FamTableLevel (+4) is 0 and word_8 (+8) is 10"),
    },
    {
        "name": "default_fam_modifier_ctx",
        "va": 0x14874F600,
        "size": 0x120,
        "sha256": "a1ef2f41d03213400a607f979a8526496aef901ce6bb67d0eea357449bfe7c41",
        "fields": {
            "floats_0x30_to_0x48": [1.0, 1.0, 1.0, 1.0, 1.0, 1.0, 1.0],
            "dword_0x58": 14,
            "dword_0x8c": 128,
            "dword_0x90": 4294967295,
            "dword_0xdc": 128,
            "dword_0xe0": -1,
            "qword_0x100": "0x143d5b340",
            "qword_0x108": "0x144cc25a0",
            "qword_0x110": "0x144e8ee20",
        },
        "note": ("static default FamContext returned by DefaultFamModifierContext 0x144de61c0 (lea at 0x144de61e7); "
                 "all modifier table/waiver pointer+count qwords at +0x00..+0x2f are zero; pointer-like qwords at "
                 "+0x100/+0x108/+0x110 are recorded as raw observed values (0x144cc25a0 is also called by "
                 "EnumRegistration path1 at 0x144d052e5)"),
    },
    {
        "name": "bool_false_stub",
        "va": 0x144480680,
        "size": 16,
        "sha256": "9aa0858555b2f0dcfb2e62c18e238df28fbaf81f25346fcc428385196cd18139",
        "fields": {"code_hex": "32c0c3", "code_disasm": "xor al, al; ret", "int3_fill": 13},
        "note": ("always-false helper (xor al,al; ret) called by GetFamModifierContext 0x144e0ab39/0x144e0ab42 and "
                 "SelectEffectiveLevelIndex 0x144e0add9; makes their al-tested early branches dead"),
    },
    {
        "name": "enum_registration_record",
        "va": 0x1478F29D8,
        "size": 40,
        "file_offset": 0x78F1BD8,
        "sha256": "883b989869914a38519cdb95a4df70c616807cb97cdf8ed26c6e0cdd109376a1",
        "fields": {"qwords": ["0x144d052d0", "0x1478ea498", "0x148afdfb0", "0x0", "0x0"]},
        "note": ("5-qword reflection record for EBCS_FamSkillWeightScaling: [0]=registration func 0x144d052d0, "
                 "[1]=wide enum name 0x1478ea498, [2]=class slot 0x148afdfb0, [3]/[4]=0; class slots "
                 "0x148afdfb0/+8 are uninitialized .data and are verified only as RIP-relative targets, never raw-read"),
    },
]

IMPORT_SPECS = [
    {
        "slot_va": 0x1468F2E28,
        "iat_qword_rva": 0x862B122,
        "hint": 27,
        "name": "rand",
        "name_va": 0x14862B122,
        "dll": "api-ms-win-crt-utility-l1-1-0.dll",
        "note": "CRT rand() import called by SelectRandom/WeightedPicker/UniformPicker (rngState==NULL path)",
    },
    {
        "slot_va": 0x1468F2910,
        "iat_qword_rva": 0x862B314,
        "hint": 41,
        "name": "_finite",
        "name_va": 0x14862B314,
        "dll": "api-ms-win-crt-math-l1-1-0.dll",
        "note": "CRT _finite import called by ItemModifier/PairModifierEntryLookup weight validation",
    },
]

ENUM_SPEC = {
    "name": "EBCS_FamSkillWeightScaling",
    "values": {"0": "None", "1": "FamAlcoholRatio", "2": "FamAlcoholHalfDouble", "3": "EBCS_MAX"},
    "reflection": {
        "registration_func_va": "0x144d052d0",
        "function_size_bytes": 103,
        "record_file_offset": "0x78f1bd8",
        "class_slot_va": "0x148afdfb0",
        "static_class_thunk_records": [],
    },
    "record_va": 0x1478F29D8,
    "wide_name_va": 0x1478EA498,
    "ascii_name_vas": [0x1478EA368, 0x1478EA390, 0x1478EA3C0, 0x1478EA460],
    "class_slot_plus8_va": 0x148AFDFB8,
}

SEMANTICS = {
    "enum_ebcs_famskillweightscaling": {
        "confidence": "confirmed",
        "confirmed": (
            "EBCS_FamSkillWeightScaling values come from the cooked reflection metadata: 0=None, "
            "1=FamAlcoholRatio, 2=FamAlcoholHalfDouble, 3=EBCS_MAX (analysis/gameplay/scoring.json). "
            "EnumRegistration 0x144d052d0 (103 bytes, record at 0x1478f29d8 / file offset 0x78f1bd8) "
            "references wide name 0x1478ea498 and class slot 0x148afdfb0; with cl==1 it ensures the "
            "slot+8 object exists via 0x144cc25a0 + 0x1414cbdd0(self,name) and stores it, and with "
            "cl!=1 it ensures the class slot via 0x1414ede00(&slot,0x148744f68). SelectRandom reads the "
            "mode as an unsigned byte from selector item entry +0x2c (movzx ecx, byte ptr [rbx+0x2c] at "
            "0x144df64c3) and passes cl to FamWeightScale 0x144ded240."
        ),
        "inferred": (
            "The ASCII strings EBCS_FamSkillWeightScaling::{None,FamAlcoholRatio,FamAlcoholHalfDouble} "
            "and EBCS_FamSkillWeightScaling at 0x1478ea368/0x1478ea390/0x1478ea3c0/0x1478ea460 are the "
            "enum's display-name pool entries; no direct xref from our anchored instructions is claimed."
        ),
    },
    "fam_weight_scale_0x144ded240": {
        "confidence": "confirmed",
        "confirmed": (
            "float f(uint8 mode=cl, int32 cur=edx, int32 max=r8d). mode==0 or mode>2 -> 1.0f (0x146926338). "
            "mode==1: if max<=0 -> 0.0f; else ratio = divss(f32(cur), f32(max)), then minss(ratio,1.0f) "
            "and maxss(x,0.0f) -> clamp01. mode==2: if max>0 && (s64)(2*cur) >= (s64)max -> 2.0f "
            "(0x146952df8), else 1.0f. 2*cur compare is signed 64-bit after movsxd."
        ),
    },
    "weighted_picker_0x144df35a0": {
        "confidence": "confirmed",
        "confirmed": (
            "WeightedPicker(selector, candidates, owned, cur, max, ctx, flag, ..., rngState). "
            "selector==NULL or combos count (+0x158)==0 -> fail. Group array at selector+0x150, stride 0x68: "
            "g = f32(FamWeightScale(group mode, cur, max) * f32(group weight)); skip unless finite and >0. "
            "random_pair group: needs candidates>=2; record scale=g, weight=g, change_cost=-1. Otherwise "
            "primary soft ref must resolve (0x144df2960 class check) and be enabled (+0x30) and pass "
            "FamAlcoholGate with HasWaiver; partner present iff qword[group+0x38]!=0; if flag!=0 and no "
            "partner -> skip; if partner present it must resolve, be enabled, differ from primary, and pass "
            "gate; weight = f32(f32(PairModifier * ItemModifier(partner)) * f32(g * ItemModifier(primary))); "
            "change_cost=s32(group+0x30). Record selection: sequential f32 sums of weights and scales; use "
            "weights if sumW>0 else scales if sumS>0 else fail; total must be finite. target = RNG block "
            "(below); scan positive values accumulating f32 and remembering last positive; hit when "
            "target<=accum or unordered; fall back to last positive. Non-random record returns success "
            "(primary,secondary,change_cost). Random-pair record tries up to 32 times: two UniformPicker "
            "draws from candidates over the same stream, accepted iff disjoint_items(pick1,pick2); if no "
            "pair after 32 and flag==0 -> fail, else delete record and retry. Accepted pair: c1=ChangeCost"
            "(sel,pick2), c2=ChangeCost(sel,pick1), negatives->0 (cmovs at 0x144df3c14/0x144df3c1a); "
            "factor=max(s32(selector+0x14c combo_cost_percent),0) (mov edi,[r15+0x14c] at 0x144df3bf4, "
            "cmovs edi,0 at 0x144df3c24); raw=((double(c1)+double(c2))*double(factor))*0.01 "
            "(cvtdq2pd/addsd at 0x144df3c28..0x144df3c34, mulsd at 0x144df3c40, mulsd [0x146952d78] "
            "at 0x144df3c44); capped=min(raw,2147483647.0) (minsd [0x14695a190] at 0x144df3c4c); outInt = "
            "cvttsd2si(capped) (0x144df3c54, truncate toward zero); return success primary=pick1,secondary=pick2,"
            "outInt (stores at 0x144df3c67/0x144df3c6e/0x144df3c75, bl=1 at 0x144df3c65)."
        ),
        "inferred": (
            "The selector+0x14c field offset and its use as the combo cost percent are confirmed by instruction "
            "anchors; its cooked-schema field name and asset registration site were not independently checked."
        ),
    },
    "uniform_picker_0x144df3e30": {
        "confidence": "confirmed",
        "confirmed": (
            "UniformPicker(candidates, ctx, rngState). Empty -> None. For each candidate: temp = f32("
            "ItemModifier(ctx,item) * f32(rawWeight)), accumulating rawSum and modSum sequentially in f32. "
            "Use modified weights iff modSum>0 (strict), else raw weights iff rawSum>0, else None. target = "
            "RNG block (below). Scan weights, skipping values <=0/NaN; accum = f32(accum+weight); chosen=item; "
            "break when target<=accum or unordered; return last chosen (None if none)."
        ),
    },
    "rng_block_weighted_and_uniform": {
        "confidence": "confirmed",
        "confirmed": (
            "Both pickers share the same target block. rngState!=NULL: state = (state*0x0bb38435 + 0x3619636b) "
            "in 32 bits, unit = f32(bits_to_f32((state>>9)|0x3f800000) - 1.0f), target = f32(double(unit)*"
            "double(total)). rngState==NULL: r=CRT rand()&0x7fff (IAT slot 0x1468f2e28 -> 'rand'), target = "
            "f32(f32(f32(r)*0x38000100f)*f32(total)). SelectRandom always passes rngState=NULL (stack local "
            "[rsp+0x50]/[rbp-0x60] set to zero at 0x144df6600 and 0x144df6775), so its picker calls use the "
            "rand() path; vectors optionally exercise both paths."
        ),
    },
    "requirements_met_0x144dce0f0": {
        "confidence": "confirmed",
        "confirmed": (
            "RequirementsMet(item, ownedList). item==NULL -> false. spec=s32(item+0x138 required special "
            "drink count); requiredRefs=item+0x140 array, count=item+0x148 (stride 0x28). If spec<=0 and "
            "count==0 -> true. If spec>0: iterate owned array (pair at ownedList arg: ptr,count at +8); skip "
            "null entries; include entry iff byte[+0x30]!=0, byte[+0x48]!=0, byte[+0x49]==0; add its drink id "
            "at +0x34 to a distinct set via 0x141265780; false if distinct count < spec. Then for each "
            "required ref: resolve soft ref (0x1414ae5b0 or lazy 0x1414d5a90 when path qword +8!=0), require "
            "resolved object class chain contains BCS_DrinkDataAsset (StaticClass 0x144cecea0); scan owned "
            "array for a non-null entry with +0x34 == drink+0x34; any miss -> false; all satisfied -> true."
        ),
        "inferred": (
            "0x141265780 is identified from usage as a set/array insert of the owned distinct drink id; the "
            "helper body itself was not decoded line-by-line. The membership scan compares the +0x34 drink id."
        ),
    },
    "fam_alcohol_gate_0x144dcda50": {
        "confidence": "confirmed",
        "confirmed": (
            "FamAlcoholGate(item, ownedList, cur=r8d, max=r9d, waiverByte stack arg). Calls RequirementsMet "
            "0x144dce0f0; false -> false. waiverByte!=0 -> true. req=s32(item+0x150 required fam-alcohol "
            "percent); req<=0 -> true. max<=0 -> false. Else true iff (s64)(cur*100) >= (s64)(req*max)."
        ),
    },
    "modifiers_0x144de6270_0x144de5f80_0x144de6230_0x144de6360": {
        "confidence": "confirmed",
        "confirmed": (
            "ItemModifier 0x144de6270(ctx,item): item==NULL -> 1.0f; find entry in ctx item table (0x1414d3910); "
            "match fast key compare 0x1414c51d0(entry+8, itemKey) or ModifierEntryResolveHelper 0x144de6070 "
            "(resolved soft ref + BCS_FamSkillItemDataAsset class check == item). First match weight rounded "
            "f32; if [_finite] (import 0x1468f2910) and weight>=0 -> weight else 1.0f; no match -> 1.0f. "
            "PairModifierEntryLookup 0x144de5f80 is the same lookup over ctx pair entries; PairModifier "
            "0x144de6230 = f32(lookup(a)*lookup(b)). HasWaiver 0x144de6360 checks ctx waiver array membership "
            "with the same key/helper match; NULL item -> false."
        ),
    },
    "selector_helpers_0x144e0ab30_0x144e0add0_0x144e0aec0_0x144de6b00": {
        "confidence": "confirmed",
        "confirmed": (
            "GetFamModifierContext(progress): progress+0x2d0 rule_data; if rule!=NULL and rules+0x120 "
            "game_levels count>1 and progress+0x19c current_level_index==count -> rule+0x40 modifier ctx; "
            "else if rule!=NULL and byte[progress+0x254]==1 -> rule+0x40; else tail-jmp DefaultFamModifier"
            "Context 0x144de61c0 -> static default 0x14874f600. Calls to 0x144480680 return false (xor al,al), "
            "so the al-tested early blocks are dead. SelectEffectiveLevelIndex(progress): normally s32"
            "(progress+0x19c); only when rule!=NULL, game_levels count>1 and idx==count: roundOneBased= "
            "s32(round_index_at_progress+0x274 + 1); if progress+0x1dc==roundOneBased and byte[progress+0x1e0]"
            "!=0 -> 4; else selector=ResolveGameLevelDataAsset(progress, idx) and if selector!=NULL: "
            "entry=ClampedRoundEntry(selector, roundOneBased); fam_table_level=s32(entry+4); if >0 return it. "
            "Otherwise return idx. ResolveGameLevelDataAsset 0x144e0aec0: rule NULL -> NULL; idx=edx-1; "
            "require idx>=0 and idx<rule+0x120; game-level soft refs array at rule+0x118 stride 0x28; resolve "
            "and class-check BCS_GameLevelDataAsset (StaticClass 0x144d0c0f0) -> object or NULL. "
            "ClampedRoundEntry 0x144de6b00: count=selector+0x38; zero -> static record 0x14793b880 "
            "{word_0=0,fam_table_level=0,word_8=10,word_12=0}; else 32-bit signed steps: eax=index-1, if "
            "eax < count-1 r8d=index else r8d=count; ecx=r8d-1; idx=ecx>0?ecx:0; return (selector+0x30)+idx*0x10."
        ),
    },
    "select_random_fam_skill_item_0x144df6270": {
        "confidence": "confirmed",
        "confirmed": (
            "ABI: primary=return rax; outItem=*rdx, outBool=*r8, outInt=*r9, stack arg5 flag. Initializes "
            "outItem=0, outBool=0, outInt=-1. Actor fam alcohol comes from holder chain actor+0xb8 -> "
            "+0x340 -> {+0x124 cur,+0x12c max}. Progress/rule/ctx/owned established from actor; selector = "
            "ResolveGameLevelDataAsset(progress, SelectEffectiveLevelIndex(progress)). Candidate build over "
            "selector items (+0x138 ptr, +0x140 count, stride 0x38): skip raw weight (+0x28) non-finite or "
            "<=0; resolve item ref (0x144df2960), require enabled (+0x30), pass FamAlcoholGate with HasWaiver; "
            "effective = f32(FamWeightScale(entry+0x2c,cur,max) * rawWeight); if non-finite or <0 -> 0.0f; "
            "non-finite sanitized weights are kept as 0.0f candidates. If selector!=NULL: weighted attempt "
            "iff flag!=0, or (combo count+0x158!=0 and chance>0 and chance>f32(rand()&0x7fff * 0x38000100f)), "
            "where chance = f32(clamp01(f32(selector+0x148 combo_base_chance)) * (max>0 ? clamp01(f32(cur)/"
            "f32(max)) : 0)). WeightedPicker called with rngState=NULL; on success returns its primary, writes "
            "outItem=secondary (0 if paired with none), outBool=1, outInt=combo/change cost. If weighted "
            "was not tried or failed: if candidates non-empty -> UniformPicker(candidates,ctx,rngState=NULL), "
            "returns primary, outItem=0, outBool=0, outInt=-1; else fallback. Fallback: rule+0x2d0; if "
            "rule!=NULL and fallback count rule+0x1c8!=0: iterate soft refs at rule+0x1c0 stride 0x28; "
            "include resolved enabled items passing FamAlcoholGate(w/ waiver) with Candidate.weight=1.0f; "
            "if non-empty UniformPicker; returns primary, outItem=0,outBool=0,outInt=-1 (or NULL if none)."
        ),
    },
    "change_cost_and_disjoint_0x144df0840_0x144ded3f0": {
        "confidence": "confirmed",
        "confirmed": (
            "ChangeCostForItem 0x144df0840(selector,item): selector==NULL or item==NULL -> -1. Iterate "
            "selector items (+0x138,count+0x140,stride 0x38): fast path key compare entry soft path (+8) vs "
            "item key 0x1414c51d0 -> return s32(entry+0x30 ChangeCost); else resolve entry ref, require "
            "BCS_FamSkillItemDataAsset (0x144cfc2d0) and identity with item -> return ChangeCost. Default -1. "
            "AbilityTagsDisjoint 0x144ded3f0(a,b): NULL either or a==b -> false; build ability tag sets via "
            "0x144dcdc30 and test disjoint via 0x141149f80."
        ),
    },
    "float_and_wait_notes": {
        "confidence": "confirmed",
        "confirmed": (
            "All float arithmetic in these functions is SSE scalar binary32 (movss/addss/mulss/divss/minss/"
            "maxss/comiss) unless a double path is explicit (combo cost calculation uses cvtdq2pd/addsd/mulsd/"
            "minsd/cvttsd2si at 0x144df3c1e..0x144df3c54; constants [0x146952d78]=0.01 and "
            "[0x14695a190]=2147483647.0 are double). minss(x,1.0f)+maxss(y,0.0f) clamp "
            "pairs give NaN/unordered behavior per SSE operand order; model emulates clamp01_finite for "
            "finite inputs. Negative-zero effective weights are canonicalized to +0.0. Weight sanitization "
            "uses non-finite or <0 -> 0.0 for candidates and non-finite or <0 -> 1.0f default for modifiers."
        ),
        "note": (
            "Helper model rounds every binary32 intermediate through struct.pack('<f'); vector comparison "
            "uses rel_tol=1e-6, abs_tol=1e-6 and no NaN/Infinity expected values are stored in JSON."
        ),
    },
}

ABSTRACTIONS = [
    "Model operates on Python dataclasses (Actor/Progress/RuleDataAsset/GameLevelAsset/FamSkillItem/DrinkAsset/OwnedItem/FamContext) rather than raw UObject memory; struct offsets and strides are recorded in the evidence instruction anchors and semantics.",
    "Soft references carry a pre-resolved object in SoftRef.obj and a path string in SoftRef.path; there is no async UE asset loader. Lazy-load branches are modelled via the path qword present test and unresolved references resolve to None, matching 0x1414ae5b0/0x1414d5a90 usage.",
    "Fast-path key comparison 0x1414c51d0 is modelled as string equality between entry key/path and item key (with empty keys treated as non-matches); resolved-object fallback compares object identity after the exact BCS_FamSkillItemDataAsset class check 0x144de6070.",
    "Ability tag sets built by 0x144dcdc30 are represented by FamSkillItem.tags; disjoint_items reproduces non-null, distinct-pointer, disjoint-set semantics (an empty tag set is disjoint from everything).",
    "The actor+0xb8 -> +0x340 -> {+0x124,+0x12c} alcohol holder chain is collapsed into Actor.cur_fam_alcohol/max_fam_alcohol; absent holder corresponds to cur=0,max=0.",
    "CRT rand() is deterministic via caller-supplied rand_source (int/list/callable/RandStream); each draw is masked &0x7fff exactly like the exe. The xorshift-style state path is exposed via RngState for picker vectors while SelectRandom always uses rngState=NULL (rand path).",
    "RequirementsMet's distinct-drink count helper 0x141265780 and the tag-set builder 0x144dcdc30 are modelled by set semantics rather than decoding their internal UE container bodies line-by-line.",
    "Asset fixtures in the 221 vectors are synthetic worlds/labels; only numeric mechanics, offsets, formulas, class checks, and constants are recovered from the exe, not cooked asset payloads.",
]

UNRESOLVED = [
    "Semantic role/writer of the always-false stub 0x144480680: only its 3 code bytes (xor al,al; ret) and callers in GetFamModifierContext/SelectEffectiveLevelIndex are confirmed; the al-guarded blocks it disables are dead in the shipping image.",
    "Exact internal semantics of the enum registration helpers 0x144cc25a0, 0x1414cbdd0, and 0x1414ede00 (arguments/return usage and slot addresses are decoded; helper bodies are not line-by-line decoded).",
    "Exact internal semantics of the distinct-drink set add 0x141265780 used by RequirementsMet (inferred to be a set/array insert keyed by drink id at +0x34 from surrounding usage).",
    "Cooked-schema field name and asset registration of selector+0x14c (used as combo_cost_percent by WeightedPicker's random-pair cost formula): the read at 0x144df3bf4, clamping and double arithmetic (0x144df3c14..0x144df3c54) are anchored, but the cooked property name/registration was not independently checked.",
    "Pointer-like qwords in the static default context at +0x100 (0x143d5b340), +0x108 (0x144cc25a0), +0x110 (0x144e8ee20) are observed raw values; their roles are not decoded (only +0x108 coincidentally equals a helper called by EnumRegistration).",
    "Class-name wide strings for BCS_FamSkillItemDataAsset/BCS_GameLevelDataAsset/BCS_DrinkDataAsset/BCS_PlayerProgressSubsystem are verified bytes in the string pool and cross-checked against classes.json metadata, but the static-class registration functions that reference them are outside the decoded function table.",
    "Full-game integration into owner bar_rule_model.py/bar_rules_recovered.json and the C++ runtime is proposed in docs/gameplay/p15_agent30_u09.md and reports/helpers/p15-agent-30.md; helper scope does not edit owner files.",
]


# ---------------------------------------------------------------------------
# Minimal PE helpers (pure stdlib; file-backed ranges only, using rsize)
# ---------------------------------------------------------------------------
class PEImage:
    def __init__(self, path: Path):
        self.path = Path(path)
        self.data = self.path.read_bytes()
        self.size = len(self.data)
        self.sha256 = hashlib.sha256(self.data).hexdigest()
        if self.data[:2] != b"MZ":
            raise ValueError("not a PE file (MZ missing)")
        pe_off = struct.unpack_from("<I", self.data, 0x3C)[0]
        if self.data[pe_off:pe_off + 4] != b"PE\x00\x00":
            raise ValueError("PE signature missing")
        num_sections = struct.unpack_from("<H", self.data, pe_off + 6)[0]
        opt_size = struct.unpack_from("<H", self.data, pe_off + 20)[0]
        self.opt_off = pe_off + 24
        self.opt_size = opt_size
        magic = struct.unpack_from("<H", self.data, self.opt_off)[0]
        if magic != 0x20B:
            raise ValueError("expected PE32+ optional header, got 0x%x" % magic)
        self.image_base = struct.unpack_from("<Q", self.data, self.opt_off + 24)[0]
        self.size_of_image = struct.unpack_from("<I", self.data, self.opt_off + 56)[0]
        sec_off = self.opt_off + opt_size
        self.sections = []
        for i in range(num_sections):
            o = sec_off + i * 40
            name = self.data[o:o + 8].rstrip(b"\x00").decode("ascii", "replace")
            vsize, vaddr, rsize, rptr = struct.unpack_from("<IIII", self.data, o + 8)
            self.sections.append({
                "name": name, "vsize": vsize, "vaddr": vaddr,
                "rsize": rsize, "rptr": rptr,
            })

    def va_to_off(self, va: int) -> int:
        rva = va - self.image_base
        for s in self.sections:
            # File-backed mapping only (rsize, not max(vsize, rsize)): uninitialized
            # .data slots beyond rsize must never be raw-read.
            if s["vaddr"] <= rva < s["vaddr"] + s["rsize"]:
                return s["rptr"] + (rva - s["vaddr"])
        raise ValueError("VA 0x%x not mapped to file data" % va)

    def read(self, va: int, n: int) -> bytes:
        off = self.va_to_off(va)
        if off + n > len(self.data):
            raise ValueError("read past EOF at VA 0x%x" % va)
        return self.data[off:off + n]

    def read_cstr(self, va: int) -> str:
        off = self.va_to_off(va)
        end = self.data.find(b"\x00", off)
        if end < 0:
            raise ValueError("unterminated string at VA 0x%x" % va)
        return self.data[off:end].decode("ascii")

    def read_wstr(self, va: int) -> str:
        off = self.va_to_off(va)
        raw = bytearray()
        while True:
            ch = self.data[off + len(raw):off + len(raw) + 2]
            if len(ch) < 2:
                raise ValueError("unterminated wide string at VA 0x%x" % va)
            if ch == b"\x00\x00":
                break
            raw += ch
            if len(raw) > 512:
                raise ValueError("wide string too long at VA 0x%x" % va)
        return raw.decode("utf-16le")

    def read_import_hint_name(self, name_va: int, name: str):
        raw = struct.pack("<H", 0)  # placeholder shape check only
        data = self.read(name_va, 2 + len(name.encode("ascii")) + 1)
        hint = struct.unpack_from("<H", data, 0)[0]
        text = data[2:2 + len(name)].decode("ascii")
        if data[-1] != 0 or text != name:
            raise ValueError("import hint/name mismatch at VA 0x%x: %r" % (name_va, data))
        return hint, data

    def import_dll_for_slot(self, slot_va: int) -> str:
        imp_rva, imp_size = struct.unpack_from("<II", self.data, self.opt_off + 112 + 8)
        if imp_rva == 0:
            raise ValueError("no import directory")
        desc_off = self.va_to_off(self.image_base + imp_rva)
        slot_rva = slot_va - self.image_base
        for i in range(2048):
            o = desc_off + i * 20
            oft, ts, fc, name_rva, ft = struct.unpack_from("<IIIII", self.data, o)
            if oft == 0 and name_rva == 0 and ft == 0:
                break
            dll = self.read_cstr(self.image_base + name_rva)
            j = 0
            while True:
                qoff = self.va_to_off(self.image_base + ft + j * 8)
                thunk = struct.unpack_from("<Q", self.data, qoff)[0]
                if thunk == 0:
                    break
                if ft + j * 8 == slot_rva:
                    return dll
                j += 1
                if j > 65536:
                    raise ValueError("unterminated import thunk table")
        raise ValueError("import slot 0x%x not found in descriptors" % slot_va)


def _rip_target(va: int, raw: bytes) -> int:
    """Pure-stdlib RIP-relative operand target for the anchored instruction forms."""
    b = bytes(raw)
    n = len(b)
    if n >= 6 and b[0] == 0xFF and b[1] == 0x15:  # call qword [rip+disp32]
        return va + 6 + struct.unpack_from("<i", b, 2)[0]
    if n >= 7 and b[0] in (0x48, 0x4C) and b[1] in (0x8D, 0x8B, 0x89) and (b[2] & 0xC7) == 0x05:
        return va + 7 + struct.unpack_from("<i", b, 3)[0]
    if n >= 6 and b[0] in (0x8B, 0x39) and (b[1] & 0xC7) == 0x05:
        return va + 6 + struct.unpack_from("<i", b, 2)[0]
    if n >= 7 and b[0] == 0x80 and (b[1] & 0xC7) == 0x05:
        return va + 7 + struct.unpack_from("<i", b, 2)[0]
    if n >= 7 and b[0] in (0xF2, 0xF3):
        p = 1
        if p < n and 0x40 <= b[p] <= 0x4F:
            p += 1
        if p + 6 <= n and b[p] == 0x0F and (b[p + 2] & 0xC7) == 0x05:
            return va + (p + 7) + struct.unpack_from("<i", b, p + 3)[0]
    raise ValueError("unsupported RIP-relative form at 0x%x: %s" % (va, b.hex()))


def _sha256_hex(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


def _write_ascii_hex(text: str) -> str:
    return (text + "\x00").encode("ascii").hex()


def _write_utf16_hex(text: str) -> str:
    return (text + "\x00").encode("utf-16le").hex()


def _load_json(path: Path):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except UnicodeDecodeError:
        return json.loads(path.read_text(encoding="utf-8-sig"))


# ---------------------------------------------------------------------------
# Offline data cross-checks (scoring.json + classes.json)
# ---------------------------------------------------------------------------
def compute_enum_reflection():
    scoring = _load_json(SCORING_PATH)
    classes = _load_json(CLASSES_PATH)
    values = scoring["confirmed"]["enums"][ENUM_SPEC["name"]]
    if values != ENUM_SPEC["values"]:
        raise AssertionError("scoring.json enum values mismatch: %r != %r" % (values, ENUM_SPEC["values"]))
    types = classes["native_structs_and_enums"]["types"]
    matches = [t for t in types if isinstance(t, dict) and t.get("name") == ENUM_SPEC["name"]]
    if len(matches) != 1:
        raise AssertionError("expected exactly one EBCS_FamSkillWeightScaling type, got %d" % len(matches))
    reflection = matches[0].get("reflection")
    if reflection != ENUM_SPEC["reflection"]:
        raise AssertionError("classes.json enum reflection mismatch: %r" % (reflection,))
    return {"name": ENUM_SPEC["name"], "values": values, "reflection": reflection}


def compute_class_metadata():
    classes = _load_json(CLASSES_PATH)["native_classes"]["classes"]
    expected = {
        "BCS_DrinkDataAsset": {
            "registration_func_va": "0x144cecea0", "function_size_bytes": 225,
            "record_file_offset": "0x78b1fe0", "class_slot_va": "0x148afce60",
            "static_class_thunk_records": ["UObject", "UDataAsset"],
        },
        "BCS_FamSkillItemDataAsset": {
            "registration_func_va": "0x144cfc2d0", "function_size_bytes": 225,
            "record_file_offset": "0x78da6c0", "class_slot_va": "0x148afdc38",
            "static_class_thunk_records": ["UObject", "UBCS_SkillItemDataAsset"],
        },
        "BCS_GameLevelDataAsset": {
            "registration_func_va": "0x144d0c0f0", "function_size_bytes": 225,
            "record_file_offset": "0x78f1d48", "class_slot_va": "0x148afe280",
            "static_class_thunk_records": ["UObject", "UDataAsset"],
        },
        "BCS_PlayerProgressSubsystem": {
            "registration_func_va": "0x144cfba40", "function_size_bytes": 225,
            "record_file_offset": "0x78fb0b0", "class_slot_va": "0x148afe418",
            "static_class_thunk_records": ["UGameInstance", "UGameInstanceSubsystem"],
        },
    }
    by_name = {c.get("name"): c for c in classes if isinstance(c, dict)}
    out = {}
    for name, exp in expected.items():
        entry = by_name.get(name)
        if entry is None:
            raise AssertionError("class %s missing from classes.json" % name)
        refl = entry.get("reflection")
        if refl != exp:
            raise AssertionError("class %s reflection mismatch in classes.json: %r != %r" % (name, refl, exp))
        out[name] = refl
    return out


# ---------------------------------------------------------------------------
# Spec-derived expected evidence entries
# ---------------------------------------------------------------------------
def _expected_function_entries():
    out = []
    for (name, va, end, n_insns, last_insn, last_mnemonic, fill_len,
         first16, sha, note) in FUNCTIONS:
        out.append({
            "name": name, "va": hex(va), "end": hex(end), "size": end - va,
            "n_insns": n_insns, "last_insn": hex(last_insn),
            "last_mnemonic": last_mnemonic, "fill_len": fill_len,
            "first16": first16, "sha256": sha, "note": note,
        })
    return out


def _expected_instruction_entries():
    out = []
    for group, va, bytes_hex, insn, target, note in INSTRUCTION_SPECS:
        e = {
            "group": group, "va": hex(va), "n_insns": 1,
            "bytes": bytes_hex, "insn": insn, "note": note,
        }
        if target is not None:
            e["target_va"] = hex(target)
        out.append(e)
    return out


def _constant_value(kind: str, raw: bytes):
    if kind == "f32":
        if len(raw) != 4:
            raise AssertionError("f32 constant must be 4 bytes")
        return struct.unpack("<I", raw)[0], struct.unpack("<f", raw)[0]
    if kind == "f64":
        if len(raw) != 8:
            raise AssertionError("f64 constant must be 8 bytes")
        return struct.unpack("<Q", raw)[0], struct.unpack("<d", raw)[0]
    raise AssertionError("unknown constant kind %r" % kind)


def _expected_constant_entries():
    out = []
    for va, kind, bytes_hex, note in CONSTANT_SPECS:
        raw = bytes.fromhex(bytes_hex)
        bits, value = _constant_value(kind, raw)
        out.append({
            "va": hex(va), "kind": kind, "bytes": bytes_hex,
            "bits": hex(bits), "value": value, "note": note,
        })
    return out


def _expected_string_entries():
    out = []
    for kind, va, text, note in STRING_SPECS:
        if kind == "ascii":
            out.append({
                "kind": "ascii", "va": hex(va), "text": text,
                "bytes_hex": _write_ascii_hex(text), "note": note,
            })
        elif kind == "wide":
            out.append({
                "kind": "wide", "va": hex(va), "text": text,
                "utf16_hex": _write_utf16_hex(text), "note": note,
            })
        else:
            raise AssertionError("bad string kind %r" % kind)
    return out


def _expected_import_entries():
    out = []
    for spec in IMPORT_SPECS:
        hint_name = struct.pack("<H", spec["hint"]) + spec["name"].encode("ascii") + b"\x00"
        out.append({
            "slot_va": hex(spec["slot_va"]),
            "iat_qword_rva": hex(spec["iat_qword_rva"]),
            "hint": spec["hint"],
            "name": spec["name"],
            "name_va": hex(spec["name_va"]),
            "dll": spec["dll"],
            "hint_name_hex": hint_name.hex(),
            "note": spec["note"],
        })
    return out


def _decode_static_fields(name: str, raw: bytes):
    if name == "round_default_record":
        a, b, c, d = struct.unpack("<4I", raw)
        return {"word_0": a, "fam_table_level": b, "word_8": c, "word_12": d}
    if name == "default_fam_modifier_ctx":
        floats = [struct.unpack_from("<f", raw, 0x30 + 4 * i)[0] for i in range(7)]
        return {
            "floats_0x30_to_0x48": floats,
            "dword_0x58": struct.unpack_from("<I", raw, 0x58)[0],
            "dword_0x8c": struct.unpack_from("<I", raw, 0x8C)[0],
            "dword_0x90": struct.unpack_from("<I", raw, 0x90)[0],
            "dword_0xdc": struct.unpack_from("<I", raw, 0xDC)[0],
            "dword_0xe0": struct.unpack_from("<i", raw, 0xE0)[0],
            "qword_0x100": hex(struct.unpack_from("<Q", raw, 0x100)[0]),
            "qword_0x108": hex(struct.unpack_from("<Q", raw, 0x108)[0]),
            "qword_0x110": hex(struct.unpack_from("<Q", raw, 0x110)[0]),
        }
    if name == "bool_false_stub":
        if raw[:3] != b"\x32\xc0\xc3":
            return {"code_hex": raw[:3].hex(), "code_disasm": "unexpected", "int3_fill": -1}
        fill = 0
        i = 3
        while i < len(raw) and raw[i] == 0xCC:
            fill += 1
            i += 1
        return {"code_hex": "32c0c3", "code_disasm": "xor al, al; ret", "int3_fill": fill}
    if name == "enum_registration_record":
        qs = struct.unpack("<5Q", raw)
        return {"qwords": [hex(q) for q in qs]}
    raise AssertionError("unknown static object %r" % name)


def _expected_enum_entry():
    refl = compute_enum_reflection()
    ascii_by_va = {va: text for kind, va, text, _note in STRING_SPECS if kind == "ascii"}
    enum_record = next(s for s in STATIC_OBJECT_SPECS if s["name"] == "enum_registration_record")
    return {
        "name": ENUM_SPEC["name"],
        "underlying_read": (
            "selector item entry +0x2c read as unsigned byte (movzx ecx, byte ptr [rbx+0x2c] "
            "at 0x144df64c3) and passed in cl to FamWeightScale 0x144ded240"
        ),
        "values": refl["values"],
        "reflection": refl["reflection"],
        "registration_func_va": refl["reflection"]["registration_func_va"],
        "record_va": hex(ENUM_SPEC["record_va"]),
        "record_file_offset": refl["reflection"]["record_file_offset"],
        "record_qwords": _decode_static_fields("enum_registration_record", bytes(
            struct.pack("<5Q", *[int(q, 16) for q in enum_record["fields"]["qwords"]]))),
        "wide_name_va": hex(ENUM_SPEC["wide_name_va"]),
        "ascii_names": [
            {"va": hex(va), "text": ascii_by_va[va]} for va in ENUM_SPEC["ascii_name_vas"]
        ],
        "class_slot_va": refl["reflection"]["class_slot_va"],
        "class_slot_plus8_va": hex(ENUM_SPEC["class_slot_plus8_va"]),
        "note": (
            "class slots 0x148afdfb0 and 0x148afdfb8 are uninitialized .data (beyond raw file-backed "
            "range of .data); they are verified only as RIP-relative targets of EnumRegistration "
            "instructions, never raw-read. Record bytes and strings are verified against the exe."
        ),
    }


def _counts_from_specs():
    return {
        "functions": len(FUNCTIONS),
        "instructions": len(INSTRUCTION_SPECS),
        "instructions_with_rip_target": sum(1 for s in INSTRUCTION_SPECS if s[4] is not None),
        "constants": len(CONSTANT_SPECS),
        "strings": len(STRING_SPECS),
        "static_objects": len(STATIC_OBJECT_SPECS),
        "imports": len(IMPORT_SPECS),
        "enum_values": len(ENUM_SPEC["values"]),
    }


# ---------------------------------------------------------------------------
# Evidence build / verify
# ---------------------------------------------------------------------------
def build_evidence(exe_path: Path):
    try:
        import capstone  # type: ignore
    except Exception as exc:  # pragma: no cover
        raise SystemExit("--write-evidence requires capstone: %r" % (exc,))
    pe = PEImage(exe_path)
    if pe.sha256 != EXPECTED_SHA256 or pe.size != EXPECTED_SIZE:
        raise AssertionError("exe sha256/size mismatch: %s %d" % (pe.sha256, pe.size))
    if pe.image_base != EXPECTED_IMAGE_BASE:
        raise AssertionError("unexpected image base 0x%x" % pe.image_base)
    md = capstone.Cs(capstone.CS_ARCH_X86, capstone.CS_MODE_64)

    # functions
    functions = []
    for (name, va, end, n_insns, last_insn, last_mnemonic, fill_len,
         first16, sha, note) in FUNCTIONS:
        raw = pe.read(va, end - va)
        if _sha256_hex(raw) != sha:
            raise AssertionError("%s sha256 mismatch: %s != %s" % (name, _sha256_hex(raw), sha))
        if raw[:16].hex() != first16:
            raise AssertionError("%s first16 mismatch" % name)
        ins = list(md.disasm(raw, va))
        pos = va
        for i in ins:
            if i.address != pos:
                raise AssertionError("%s linear decode gap at 0x%x" % (name, i.address))
            pos += i.size
        if pos != end:
            raise AssertionError("%s decode end 0x%x != 0x%x" % (name, pos, end))
        k = len(ins)
        while k > 0 and ins[k - 1].mnemonic == "int3":
            k -= 1
        code = ins[:k]
        if not code:
            raise AssertionError("%s decoded no code" % name)
        last = code[-1]
        fill = end - (last.address + last.size)
        if raw[last.address + last.size - va:] != b"\xcc" * fill:
            raise AssertionError("%s trailing fill is not 0xcc" % name)
        if (len(code), last.address, last.mnemonic, fill) != (n_insns, last_insn, last_mnemonic, fill_len):
            raise AssertionError("%s metrics mismatch: decoded %r expected %r" % (
                name, (len(code), last.address, last.mnemonic, fill),
                (n_insns, last_insn, last_mnemonic, fill_len)))
        functions.append({
            "name": name, "va": hex(va), "end": hex(end), "size": end - va,
            "n_insns": n_insns, "last_insn": hex(last_insn),
            "last_mnemonic": last_mnemonic, "fill_len": fill_len,
            "first16": first16, "sha256": sha, "note": note,
        })
    if functions != _expected_function_entries():
        raise AssertionError("built functions differ from embedded expected entries")

    # instructions
    instructions = []
    seen_va = set()
    for group, va, bytes_hex, insn_text, target, note in INSTRUCTION_SPECS:
        if va in seen_va:
            raise AssertionError("duplicate instruction va 0x%x" % va)
        seen_va.add(va)
        raw = bytes.fromhex(bytes_hex)
        got = pe.read(va, len(raw))
        if got != raw:
            raise AssertionError("instruction bytes differ at 0x%x: %s != %s" % (va, got.hex(), bytes_hex))
        decoded = next(md.disasm(raw, va), None)
        if decoded is None:
            raise AssertionError("instruction at 0x%x failed to decode" % va)
        text = (decoded.mnemonic + " " + decoded.op_str).strip()
        if decoded.size != len(raw) or text != insn_text:
            raise AssertionError("instruction decode at 0x%x: %r (%d bytes) != %r" % (
                va, text, decoded.size, insn_text))
        entry = {
            "group": group, "va": hex(va), "n_insns": 1,
            "bytes": bytes_hex, "insn": insn_text, "note": note,
        }
        if target is not None:
            calc = _rip_target(va, got)
            if calc != target:
                raise AssertionError("RIP target at 0x%x: 0x%x != 0x%x" % (va, calc, target))
            entry["target_va"] = hex(target)
        instructions.append(entry)
    if instructions != _expected_instruction_entries():
        raise AssertionError("built instructions differ from embedded expected entries")

    # constants
    constants = []
    for va, kind, bytes_hex, note in CONSTANT_SPECS:
        raw = pe.read(va, len(bytes_hex) // 2)
        if raw.hex() != bytes_hex:
            raise AssertionError("constant bytes differ at 0x%x: %s != %s" % (va, raw.hex(), bytes_hex))
        bits, value = _constant_value(kind, raw)
        constants.append({
            "va": hex(va), "kind": kind, "bytes": bytes_hex,
            "bits": hex(bits), "value": value, "note": note,
        })
    if constants != _expected_constant_entries():
        raise AssertionError("built constants differ from embedded expected entries")

    # strings
    strings = []
    for kind, va, text, note in STRING_SPECS:
        if kind == "ascii":
            raw = pe.read(va, len(text) + 1)
            if raw != (text + "\x00").encode("ascii"):
                raise AssertionError("ASCII string differs at 0x%x: %r vs %r" % (va, raw, text))
            strings.append({
                "kind": "ascii", "va": hex(va), "text": text,
                "bytes_hex": raw.hex(), "note": note,
            })
        elif kind == "wide":
            raw = pe.read(va, 2 * (len(text) + 1))
            if raw != (text + "\x00").encode("utf-16le"):
                raise AssertionError("wide string differs at 0x%x: %r vs %r" % (va, raw, text))
            strings.append({
                "kind": "wide", "va": hex(va), "text": text,
                "utf16_hex": raw.hex(), "note": note,
            })
        else:
            raise AssertionError("bad string kind %r" % kind)
    if strings != _expected_string_entries():
        raise AssertionError("built strings differ from embedded expected entries")

    # static objects
    static_objects = []
    for spec in STATIC_OBJECT_SPECS:
        raw = pe.read(spec["va"], spec["size"])
        if _sha256_hex(raw) != spec["sha256"]:
            raise AssertionError("static object %s sha mismatch: %s != %s" % (
                spec["name"], _sha256_hex(raw), spec["sha256"]))
        fields = _decode_static_fields(spec["name"], raw)
        if fields != spec["fields"]:
            raise AssertionError("static object %s fields mismatch: %r != %r" % (
                spec["name"], fields, spec["fields"]))
        entry = {
            "name": spec["name"], "va": hex(spec["va"]), "size": spec["size"],
            "bytes_hex": raw.hex(), "sha256": spec["sha256"],
            "fields": fields, "note": spec["note"],
        }
        if "file_offset" in spec:
            got_off = pe.va_to_off(spec["va"])
            if got_off != spec["file_offset"]:
                raise AssertionError("static object %s file offset 0x%x != 0x%x" % (
                    spec["name"], got_off, spec["file_offset"]))
            entry["file_offset"] = hex(spec["file_offset"])
        static_objects.append(entry)

    # imports
    imports = []
    for spec in IMPORT_SPECS:
        q = struct.unpack("<Q", pe.read(spec["slot_va"], 8))[0]
        if q != spec["iat_qword_rva"]:
            raise AssertionError("import slot 0x%x qword 0x%x != 0x%x" % (
                spec["slot_va"], q, spec["iat_qword_rva"]))
        if pe.image_base + q != spec["name_va"]:
            raise AssertionError("import name VA mismatch at 0x%x" % spec["slot_va"])
        hint, raw_name = pe.read_import_hint_name(spec["name_va"], spec["name"])
        if hint != spec["hint"]:
            raise AssertionError("import hint at 0x%x is %d != %d" % (spec["name_va"], hint, spec["hint"]))
        dll = pe.import_dll_for_slot(spec["slot_va"])
        if dll != spec["dll"]:
            raise AssertionError("import dll for 0x%x is %r != %r" % (spec["slot_va"], dll, spec["dll"]))
        hint_name = struct.pack("<H", hint) + spec["name"].encode("ascii") + b"\x00"
        imports.append({
            "slot_va": hex(spec["slot_va"]),
            "iat_qword_rva": hex(q),
            "hint": hint,
            "name": spec["name"],
            "name_va": hex(pe.image_base + q),
            "dll": dll,
            "hint_name_hex": hint_name.hex(),
            "note": spec["note"],
        })
    if imports != _expected_import_entries():
        raise AssertionError("built imports differ from embedded expected entries")

    # enum + class metadata cross-checks
    enum_entry = _expected_enum_entry()
    compute_class_metadata()

    evidence = {
        "schema": SCHEMA,
        "task": "p15",
        "agent": 30,
        "slice": "p04 U09 residual: Fam-skill item selection chain (SelectRandomFamSkillItem, WeightedPicker, UniformPicker, FamWeightScale, gate/requirements, modifiers, selector helpers, EBCS_FamSkillWeightScaling)",
        "exe": {
            "relative_path": "Binaries/Win64/PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe",
            "sha256": pe.sha256,
            "size": pe.size,
            "image_base": hex(pe.image_base),
            "pe_sections": [
                {"name": s["name"], "vaddr": hex(s["vaddr"]), "vsize": s["vsize"],
                 "rptr": hex(s["rptr"]), "rsize": s["rsize"]}
                for s in pe.sections
            ],
        },
        "confidence_legend": {
            "confirmed": "instruction bytes decoded from the shipping exe and verified by --exe",
            "inferred": "semantic/role conclusion from data flow or surrounding usage, not line-by-line decoded",
            "model_abstraction": "host representation choice for the exact exe mechanics (listed in abstractions)",
        },
        "counts": _counts_from_specs(),
        "functions": functions,
        "instructions": instructions,
        "constants": constants,
        "strings": strings,
        "static_objects": static_objects,
        "imports": imports,
        "enum": enum_entry,
        "semantics": SEMANTICS,
        "abstractions": ABSTRACTIONS,
        "unresolved": UNRESOLVED,
    }
    text = json.dumps(evidence, ensure_ascii=False, indent=1) + "\n"
    EVIDENCE_PATH.parent.mkdir(parents=True, exist_ok=True)
    EVIDENCE_PATH.write_text(text, encoding="utf-8", newline="\n")
    return evidence


def _require(cond, msg):
    if not cond:
        raise AssertionError(msg)


def verify_evidence_structure(ev):
    _require(ev.get("schema") == SCHEMA, "schema %r != %r" % (ev.get("schema"), SCHEMA))
    _require(ev.get("task") == "p15", "task mismatch")
    _require(ev.get("agent") == 30, "agent mismatch")
    _require(isinstance(ev.get("slice"), str) and "U09" in ev["slice"], "slice text missing")
    for key in ("exe", "confidence_legend", "counts", "functions", "instructions",
                "constants", "strings", "static_objects", "imports", "enum",
                "semantics", "abstractions", "unresolved"):
        _require(key in ev, "evidence missing key %r" % key)

    exe = ev["exe"]
    _require(exe["sha256"] == EXPECTED_SHA256, "evidence exe sha256 mismatch")
    _require(exe["size"] == EXPECTED_SIZE, "evidence exe size mismatch")
    _require(exe["image_base"] == hex(EXPECTED_IMAGE_BASE), "evidence exe image base mismatch")
    expected_sections = [
        {"name": name, "vaddr": hex(vaddr), "vsize": vsize, "rptr": hex(rptr), "rsize": rsize}
        for name, vaddr, vsize, rsize, rptr in EXPECTED_SECTIONS
    ]
    _require(exe["pe_sections"] == expected_sections, "evidence pe_sections mismatch")

    counts = _counts_from_specs()
    _require(ev["counts"] == counts, "evidence counts mismatch: %r != %r" % (ev["counts"], counts))
    _require(counts["functions"] == 21, "expected 21 functions")
    _require(counts["instructions"] == 377, "expected 377 instruction anchors")
    _require(counts["constants"] == 5, "expected 5 constants")
    _require(counts["strings"] == 13, "expected 13 strings")
    _require(counts["static_objects"] == 4, "expected 4 static objects")
    _require(counts["imports"] == 2, "expected 2 imports")
    _require(counts["instructions_with_rip_target"] == 32, "expected 32 RIP-target anchors")

    # function entries must match embedded specs exactly, and be ordered by VA
    expected_fns = _expected_function_entries()
    _require(ev["functions"] == expected_fns, "evidence functions differ from embedded spec")
    vas = [int(f["va"], 16) for f in ev["functions"]]
    _require(vas == sorted(vas) and len(set(vas)) == len(vas), "function VAs not sorted/unique")
    for f in ev["functions"]:
        _require(int(f["va"], 16) + f["size"] == int(f["end"], 16), "function size mismatch %s" % f["name"])
        _require(len(bytes.fromhex(f["first16"])) == 16, "function first16 length %s" % f["name"])
        _require(len(bytes.fromhex(f["sha256"])) == 32, "function sha256 length %s" % f["name"])

    # instruction entries must match embedded specs exactly; targets consistent with
    # pure-stdlib RIP-relative decoder
    expected_insns = _expected_instruction_entries()
    _require(ev["instructions"] == expected_insns, "evidence instructions differ from embedded spec")
    seen = set()
    for e in ev["instructions"]:
        va = int(e["va"], 16)
        _require(va not in seen, "duplicate instruction va %s" % e["va"])
        seen.add(va)
        raw = bytes.fromhex(e["bytes"])
        _require(len(raw) > 0, "empty instruction bytes at %s" % e["va"])
        if "target_va" in e:
            _require(_rip_target(va, raw) == int(e["target_va"], 16),
                     "recorded RIP target mismatch at %s" % e["va"])

    # constants
    expected_consts = _expected_constant_entries()
    _require(ev["constants"] == expected_consts, "evidence constants differ from embedded spec")

    # strings
    expected_strings = _expected_string_entries()
    _require(ev["strings"] == expected_strings, "evidence strings differ from embedded spec")

    # static objects: verify hashes/fields/notes against embedded spec and internal sha
    specs_by_name = {s["name"]: s for s in STATIC_OBJECT_SPECS}
    _require(len(ev["static_objects"]) == len(STATIC_OBJECT_SPECS), "static object count mismatch")
    _require([o["name"] for o in ev["static_objects"]] == [s["name"] for s in STATIC_OBJECT_SPECS],
             "static object order/name mismatch")
    for obj in ev["static_objects"]:
        spec = specs_by_name[obj["name"]]
        raw = bytes.fromhex(obj["bytes_hex"])
        _require(len(raw) == spec["size"], "static object size mismatch %s" % obj["name"])
        _require(_sha256_hex(raw) == spec["sha256"], "static object sha mismatch %s" % obj["name"])
        _require(obj["sha256"] == spec["sha256"], "static object recorded sha mismatch %s" % obj["name"])
        _require(obj["va"] == hex(spec["va"]), "static object VA mismatch %s" % obj["name"])
        _require(obj["size"] == spec["size"], "static object spec size mismatch %s" % obj["name"])
        _require(obj["fields"] == spec["fields"], "static object fields mismatch %s" % obj["name"])
        _require(_decode_static_fields(obj["name"], raw) == spec["fields"],
                 "static object bytes/fields inconsistent %s" % obj["name"])
        _require(obj["note"] == spec["note"], "static object note mismatch %s" % obj["name"])
        if "file_offset" in spec:
            _require(obj.get("file_offset") == hex(spec["file_offset"]),
                     "static object file_offset mismatch %s" % obj["name"])
        else:
            _require("file_offset" not in obj, "unexpected file_offset %s" % obj["name"])

    # imports
    expected_imports = _expected_import_entries()
    _require(ev["imports"] == expected_imports, "evidence imports differ from embedded spec")

    # enum + live JSON cross-checks
    expected_enum = _expected_enum_entry()
    _require(ev["enum"] == expected_enum, "evidence enum entry differs from expected")
    compute_class_metadata()

    # semantics / abstractions / unresolved
    _require(set(ev["semantics"].keys()) == set(SEMANTICS.keys()), "semantics keys mismatch")
    _require(ev["semantics"] == SEMANTICS, "semantics content differs from embedded spec")
    _require(ev["abstractions"] == ABSTRACTIONS, "abstractions content differs from embedded spec")
    _require(ev["unresolved"] == UNRESOLVED, "unresolved content differs from embedded spec")
    _require(ev["confidence_legend"] == {
        "confirmed": "instruction bytes decoded from the shipping exe and verified by --exe",
        "inferred": "semantic/role conclusion from data flow or surrounding usage, not line-by-line decoded",
        "model_abstraction": "host representation choice for the exact exe mechanics (listed in abstractions)",
    }, "confidence legend mismatch")


def verify_evidence_exe(ev, pe: PEImage):
    if pe.sha256 != ev["exe"]["sha256"] or pe.size != ev["exe"]["size"]:
        raise AssertionError("shipping exe sha256/size does not match evidence")
    if hex(pe.image_base) != ev["exe"]["image_base"]:
        raise AssertionError("PE image base %#x mismatch" % pe.image_base)
    got_sections = [
        {"name": s["name"], "vaddr": hex(s["vaddr"]), "vsize": s["vsize"],
         "rptr": hex(s["rptr"]), "rsize": s["rsize"]}
        for s in pe.sections
    ]
    if got_sections != ev["exe"]["pe_sections"]:
        raise AssertionError("PE sections differ from evidence")

    counts = {
        "functions": 0, "function_bytes": 0, "instructions": 0,
        "rip_targets": 0, "constants": 0, "strings": 0,
        "static_objects": 0, "imports": 0,
    }

    for f in ev["functions"]:
        raw = pe.read(int(f["va"], 16), int(f["end"], 16) - int(f["va"], 16))
        if raw[:16].hex() != f["first16"]:
            raise AssertionError("function %s first16 differs" % f["name"])
        if _sha256_hex(raw) != f["sha256"]:
            raise AssertionError("function %s sha256 differs from evidence" % f["name"])
        if len(raw) != int(f["end"], 16) - int(f["va"], 16):
            raise AssertionError("function %s read length mismatch" % f["name"])
        counts["functions"] += 1
        counts["function_bytes"] += len(raw)

    for e in ev["instructions"]:
        va = int(e["va"], 16)
        raw = bytes.fromhex(e["bytes"])
        got = pe.read(va, len(raw))
        if got != raw:
            raise AssertionError("exe bytes differ at %s: exe=%s evidence=%s" % (e["va"], got.hex(), e["bytes"]))
        if "target_va" in e:
            calc = _rip_target(va, got)
            if calc != int(e["target_va"], 16):
                raise AssertionError("exe RIP target at %s is 0x%x, evidence says %s" % (e["va"], calc, e["target_va"]))
            counts["rip_targets"] += 1
        counts["instructions"] += 1

    for c in ev["constants"]:
        raw = pe.read(int(c["va"], 16), len(bytes.fromhex(c["bytes"])))
        if raw.hex() != c["bytes"]:
            raise AssertionError("constant bytes differ at %s" % c["va"])
        bits, value = _constant_value(c["kind"], raw)
        if hex(bits) != c["bits"] or value != c["value"]:
            raise AssertionError("constant bits/value differ at %s" % c["va"])
        counts["constants"] += 1

    for s in ev["strings"]:
        va = int(s["va"], 16)
        if s["kind"] == "ascii":
            raw = pe.read(va, len(s["text"]) + 1)
            if raw.hex() != s["bytes_hex"] or raw != (s["text"] + "\x00").encode("ascii"):
                raise AssertionError("ASCII string differs at %s" % s["va"])
        else:
            raw = pe.read(va, 2 * (len(s["text"]) + 1))
            if raw.hex() != s["utf16_hex"] or raw != (s["text"] + "\x00").encode("utf-16le"):
                raise AssertionError("wide string differs at %s" % s["va"])
        counts["strings"] += 1

    for obj in ev["static_objects"]:
        raw = pe.read(int(obj["va"], 16), obj["size"])
        if raw.hex() != obj["bytes_hex"]:
            raise AssertionError("static object %s bytes differ from evidence" % obj["name"])
        if _sha256_hex(raw) != obj["sha256"]:
            raise AssertionError("static object %s sha differs from evidence" % obj["name"])
        fields = _decode_static_fields(obj["name"], raw)
        if fields != obj["fields"]:
            raise AssertionError("static object %s fields differ from evidence" % obj["name"])
        if "file_offset" in obj:
            if pe.va_to_off(int(obj["va"], 16)) != int(obj["file_offset"], 16):
                raise AssertionError("static object %s file offset differs" % obj["name"])
        counts["static_objects"] += 1

    for imp in ev["imports"]:
        slot_va = int(imp["slot_va"], 16)
        q = struct.unpack("<Q", pe.read(slot_va, 8))[0]
        if hex(q) != imp["iat_qword_rva"]:
            raise AssertionError("import slot %s qword 0x%x != %s" % (imp["slot_va"], q, imp["iat_qword_rva"]))
        if pe.image_base + q != int(imp["name_va"], 16):
            raise AssertionError("import name VA mismatch at %s" % imp["slot_va"])
        hint, raw_name = pe.read_import_hint_name(int(imp["name_va"], 16), imp["name"])
        if hint != imp["hint"]:
            raise AssertionError("import hint mismatch at %s" % imp["slot_va"])
        expected_hint_name = struct.pack("<H", imp["hint"]) + imp["name"].encode("ascii") + b"\x00"
        if raw_name.hex() != imp["hint_name_hex"] or expected_hint_name.hex() != imp["hint_name_hex"]:
            raise AssertionError("import hint/name bytes mismatch at %s" % imp["slot_va"])
        dll = pe.import_dll_for_slot(slot_va)
        if dll != imp["dll"]:
            raise AssertionError("import dll mismatch at %s: %r != %r" % (imp["slot_va"], dll, imp["dll"]))
        counts["imports"] += 1

    # enum reflection record and strings are already covered above; verify record
    # file offset/VA linkage again from evidence enum.
    enum = ev["enum"]
    rec_va = int(enum["record_va"], 16)
    rec_raw = pe.read(rec_va, 40)
    rec_qwords = ["0x%x" % q for q in struct.unpack("<5Q", rec_raw)]
    if rec_qwords != enum["record_qwords"]["qwords"]:
        raise AssertionError("enum registration record qwords differ")
    if pe.va_to_off(rec_va) != int(enum["record_file_offset"], 16):
        raise AssertionError("enum record file offset differs")
    if compute_enum_reflection() != {"name": enum["name"], "values": enum["values"],
                                     "reflection": enum["reflection"]}:
        raise AssertionError("enum metadata mismatch")

    return counts


# ---------------------------------------------------------------------------
# Tamper-rejection checks
# ---------------------------------------------------------------------------
def run_tamper_checks(ev):
    """Mutate copies of the evidence; every mutation must be rejected."""
    mutations = []

    def add(name, fn):
        m = copy.deepcopy(ev)
        fn(m)
        mutations.append((name, m))

    def flip_hex(s):
        return s[:-2] + ("00" if s[-2:] != "00" else "01")

    add("instruction_bytes", lambda m: m["instructions"][0].update(
        bytes=flip_hex(m["instructions"][0]["bytes"])))
    add("instruction_insn", lambda m: m["instructions"][0].update(
        insn=m["instructions"][0]["insn"] + " "))
    def _mut_target(m):
        e = next(x for x in m["instructions"] if "target_va" in x)
        e["target_va"] = hex(int(e["target_va"], 16) + 4)
    add("instruction_target_va", _mut_target)
    add("function_sha256", lambda m: m["functions"][0].update(sha256=flip_hex(m["functions"][0]["sha256"])))
    add("function_n_insns", lambda m: m["functions"][0].update(n_insns=m["functions"][0]["n_insns"] + 1))
    add("function_first16", lambda m: m["functions"][0].update(first16=flip_hex(m["functions"][0]["first16"])))
    add("constant_bits", lambda m: m["constants"][0].update(bits="0x0"))
    add("constant_value", lambda m: m["constants"][0].update(value=m["constants"][0]["value"] + 1.0))
    add("ascii_string_text", lambda m: m["strings"][0].update(text=m["strings"][0]["text"] + "X"))
    add("wide_string_hex", lambda m: m["strings"][4].update(utf16_hex=flip_hex(m["strings"][4]["utf16_hex"])))
    add("static_object_bytes", lambda m: m["static_objects"][0].update(
        bytes_hex=flip_hex(m["static_objects"][0]["bytes_hex"])))
    add("static_object_sha", lambda m: m["static_objects"][1].update(sha256="0" * 64))
    add("static_object_fields", lambda m: m["static_objects"][1]["fields"].update(dword_0x58=15))
    add("import_name", lambda m: m["imports"][0].update(name="srand"))
    add("import_hint", lambda m: m["imports"][0].update(hint=28))
    add("enum_value", lambda m: m["enum"]["values"].update({"2": "Wrong"}))
    add("enum_reflection", lambda m: m["enum"]["reflection"].update(function_size_bytes=104))
    add("counts", lambda m: m["counts"].update(instructions=m["counts"]["instructions"] + 1))
    add("exe_sha256", lambda m: m["exe"].update(sha256="0" * 64))
    add("missing_key", lambda m: m.pop("semantics"))
    add("semantics_content", lambda m: m["semantics"]["fam_weight_scale_0x144ded240"].update(confirmed="tampered"))

    failures = []
    for name, m in mutations:
        try:
            verify_evidence_structure(m)
        except Exception:
            continue
        failures.append("mutation %s was not rejected" % name)
    return len(mutations), failures


# ---------------------------------------------------------------------------
# Vector / parity checks
# ---------------------------------------------------------------------------
_TEST_MODULE = None


def _load_test_module():
    global _TEST_MODULE
    if _TEST_MODULE is None:
        spec = importlib.util.spec_from_file_location("p15_agent30_test_adapter", TEST_PATH)
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        _TEST_MODULE = mod
    return _TEST_MODULE


def run_vector_checks():
    tm = _load_test_module()
    data = json.loads(HELPER_VECTORS_PATH.read_text(encoding="utf-8"))
    cases = data["cases"]
    failures = []
    if data.get("schema") != "p15-agent30-fam-selector-vectors-v1":
        failures.append("vector schema mismatch: %r" % data.get("schema"))
    if data.get("task") != "p15" or data.get("agent") != 30:
        failures.append("vector task/agent mismatch")
    if data.get("exe_sha256") != EXPECTED_SHA256:
        failures.append("vector exe_sha256 mismatch")
    if data.get("count") != len(cases) or len(cases) != 221:
        failures.append("vector count mismatch: %r vs %d cases" % (data.get("count"), len(cases)))
    if len(data.get("worlds", {})) != 13:
        failures.append("expected 13 vector worlds, got %d" % len(data.get("worlds", {})))
    ids = [c["id"] for c in cases]
    if ids != ["H%03d" % i for i in range(1, 222)]:
        failures.append("vector ids not H001..H221")
    fn_counts = {}
    for case in cases:
        fn_counts[case["fn"]] = fn_counts.get(case["fn"], 0) + 1
        if not case.get("note"):
            failures.append("%s: empty note" % case["id"])
        if "world" in case and case["world"] not in data.get("worlds", {}):
            failures.append("%s: unknown world %r" % (case["id"], case["world"]))
        try:
            got = tm.evaluate_case(case)
        except Exception as exc:
            failures.append("%s: %s raised %r" % (case["id"], case["fn"], exc))
            continue
        if not tm.values_equal(got, case["expect"]):
            failures.append("%s %s: got %r expected %r" % (case["id"], case["fn"], got, case["expect"]))
    if fn_counts != tm.EXPECTED_FN_COUNTS:
        failures.append("fn counts mismatch: %r != %r" % (fn_counts, tm.EXPECTED_FN_COUNTS))
    return len(cases), failures


def run_owner_parity_checks():
    tm = _load_test_module()
    owner = getattr(tm, "owner_model", None)
    if owner is None:
        return 0, ["bar_rule_model import failed in test adapter"]
    cases = tm.VECTORS["cases"]
    failures = []
    overflow = []
    tested = 0
    for case in cases:
        fn = case["fn"]
        a = case["args"]
        if fn == "fam_weight_scale":
            tested += 1
            got = model.fam_weight_scale(a["mode"], a["cur"], a["maxv"])
            other = owner.fam_weight_scale(int(a["mode"]) & 0xFF, a["cur"], a["maxv"])
        elif fn == "effective_weight":
            tested += 1
            got = model.effective_weight(a["mode"], a["cur"], a["maxv"], a["weight"])
            try:
                other = owner.effective_weight(a["mode"], a["cur"], a["maxv"], a["weight"])
            except OverflowError:
                overflow.append(case["id"])
                continue
        elif fn == "selector_chance":
            tested += 1
            got = model.selector_chance(a["gate"], a["chance_raw"], a["cur"], a["maxv"])
            other = owner.selector_chance(a["gate"], a["chance_raw"], a["cur"], a["maxv"])
        elif fn == "selector_uses_weighted":
            tested += 1
            got = model.selector_uses_weighted(
                a["gate"], a["chance_raw"], a["cur"], a["maxv"], a["rand15"])
            other = owner.selector_uses_weighted(
                a["gate"], a["chance_raw"], a["cur"], a["maxv"], a["rand15"])
        else:
            continue
        if not tm.values_equal(got, other):
            failures.append("%s %s owner parity mismatch: agent30=%r owner=%r" % (
                case["id"], fn, got, other))
    if overflow != ["H024"]:
        failures.append("expected only H024 to hit owner f32 OverflowError, got %r" % overflow)
    case = next(c for c in cases if c["id"] == "H024")
    a = case["args"]
    if model.effective_weight(a["mode"], a["cur"], a["maxv"], a["weight"]) != 0.0:
        failures.append("H024 agent30 effective_weight expected 0.0")
    try:
        owner.effective_weight(a["mode"], a["cur"], a["maxv"], a["weight"])
        failures.append("H024 owner effective_weight unexpectedly did not raise OverflowError")
    except OverflowError:
        pass
    return tested, failures


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------
def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--check", action="store_true", help="run offline checks (default)")
    ap.add_argument("--exe", help="shipping exe path; verify all exe-derived evidence bytes")
    ap.add_argument("--write-evidence", action="store_true",
                    help="regenerate the evidence JSON using --exe (requires capstone)")
    args = ap.parse_args(argv)

    if args.write_evidence:
        if not args.exe:
            raise SystemExit("--write-evidence requires --exe")
        ev = build_evidence(Path(args.exe))
        print("wrote %s (%d functions, %d instructions, %d constants, %d strings, %d static objects, %d imports)" % (
            EVIDENCE_PATH, len(ev["functions"]), len(ev["instructions"]), len(ev["constants"]),
            len(ev["strings"]), len(ev["static_objects"]), len(ev["imports"])))
        return 0

    ok = True

    def report(name, count, failures):
        nonlocal ok
        if failures:
            ok = False
            print("[FAIL] %s: %d/%d failed" % (name, len(failures), count))
            for f in failures[:20]:
                print("       - %s" % f)
        else:
            print("[ok] %s: %d/%d passed" % (name, count, count))

    count, failures = run_vector_checks()
    report("helper vectors (p15_agent30_fam_selector_model via test adapter)", count, failures)

    count, failures = run_owner_parity_checks()
    report("owner primitive parity (bar_rule_model; H024 overflow documented)", count, failures)

    if not EVIDENCE_PATH.exists():
        print("[FAIL] evidence missing: %s" % EVIDENCE_PATH)
        return 1
    ev = json.loads(EVIDENCE_PATH.read_text(encoding="utf-8"))
    try:
        verify_evidence_structure(ev)
        print("[ok] evidence structure matches embedded specs (enum reflection + class metadata cross-checked)")
    except Exception as exc:
        ok = False
        print("[FAIL] evidence structure: %s" % exc)

    if ok:
        total, failures = run_tamper_checks(ev)
        report("evidence tamper rejection", total, failures)

    if args.exe:
        try:
            pe = PEImage(Path(args.exe))
            if pe.sha256 != EXPECTED_SHA256 or pe.size != EXPECTED_SIZE:
                raise AssertionError("shipping exe sha256/size mismatch: %s %d" % (pe.sha256, pe.size))
            counts = verify_evidence_exe(ev, pe)
            print("[ok] exe sha256/size/image-base: %s %d %s"
                  % (pe.sha256[:16] + "...", pe.size, hex(pe.image_base)))
            print("[ok] exe byte checks: %(functions)d functions (%(function_bytes)d bytes), "
                  "%(instructions)d instructions, %(rip_targets)d RIP targets, %(constants)d constants, "
                  "%(strings)d strings, %(static_objects)d static objects, %(imports)d IAT imports" % counts)
        except Exception as exc:
            ok = False
            print("[FAIL] exe verification: %s" % exc)

    print("PASS" if ok else "FAIL")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
