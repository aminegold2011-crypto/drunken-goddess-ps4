#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Deterministic probe/verifier for the p15 agent-25 U19 residual slice.

Two layers:
  * offline checks (always run): hand-derived helper vectors against
    p15_agent25_u19_model.py, the existing 26 U19 vectors against
    bar_rule_model.py, agreement between can_use_trick and
    bar_rule_model.trick_gate_reason, Blueprint CDO restriction values,
    fam item -> GA references, and evidence structural checks.
  * --exe <path> checks (optional, original shipping exe only): sha256/size,
    PE image base, every instruction byte range, constant pool bytes, wide
    class strings, UFunction table entries, property records and LEA targets.

Usage (run from the repository root):
  python tools/gameplay/p15_agent25_u19_probe.py --check
  python tools/gameplay/p15_agent25_u19_probe.py --check --exe <shipping-exe>
  python tools/gameplay/p15_agent25_u19_probe.py --write-evidence --exe <shipping-exe>

--write-evidence needs capstone (generation only); all verification paths are
pure standard library.  Exit 0 pass, 1 fail.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import struct
import sys
from pathlib import Path

TOOLS = Path(__file__).resolve().parent
ROOT = TOOLS.parents[1]
if str(TOOLS) not in sys.path:
    sys.path.insert(0, str(TOOLS))

import p15_agent25_u19_model as model  # noqa: E402
try:
    import bar_rule_model as owner_model  # noqa: E402
except Exception as exc:  # pragma: no cover - owner file must exist in repo
    owner_model = None
    OWNER_IMPORT_ERROR = repr(exc)
else:
    OWNER_IMPORT_ERROR = None

EVIDENCE_PATH = ROOT / "analysis" / "gameplay" / "p15_agent25_u19_evidence.json"
HELPER_VECTORS_PATH = TOOLS / "p15_agent25_u19_vectors.json"
BAR_VECTORS_PATH = ROOT / "analysis" / "gameplay" / "bar_rule_vectors.json"
BLUEPRINTS_PATH = ROOT / "analysis" / "gameplay" / "bar_rules_blueprints.json"
SKILL_ITEMS_PATH = ROOT / "analysis" / "gameplay" / "skill_items.json"

SCHEMA = "p15-agent25-u19-evidence-v1"
EXPECTED_STATIC_CLASS = "0x140000000"


# ---------------------------------------------------------------------------
# Embedded exe spec (all VAs are absolute virtual addresses, image base 0x140000000)
# ---------------------------------------------------------------------------
CLASS_STRINGS = [
    ("BCS_Glass", 0x1479077F0),
    ("BCS_FamSkillItemDataAsset", 0x147901658),
    ("BCS_SoulSubsystem", 0x1479214F0),
    ("BCS_PlayerProgressSubsystem", 0x147919BD0),
    ("BCS_MainGameStateAbility", 0x1478D41DA),
    ("/Script/Bacchus", 0x1478458C0),
]

# (group, va, n_insns, note, expected_lea_target_or_None)
INSTRUCTION_SPECS = [
    # --- CanUseTrick 0x144ded680 (reason 8 + rank gate + rest of order) ---
    ("can_use_trick", 0x144DED6D9, 1, "cmp byte [skill+0xa2],0 (reason 8 gate byte)", None),
    ("can_use_trick", 0x144DED6E2, 1, "call 0x142f07690 (GetWorld(MS))", None),
    ("can_use_trick", 0x144DED6EA, 1, "call 0x144deed80 (opened-glass helper)", None),
    ("can_use_trick", 0x144DED6EF, 1, "test eax,eax (packed low32 total)", None),
    ("can_use_trick", 0x144DED6F1, 1, "jle skip reason 8 (low32 must be >0)", None),
    ("can_use_trick", 0x144DED6F3, 1, "shr rax,0x20 (high32 unopened count)", None),
    ("can_use_trick", 0x144DED6F7, 2, "test eax,eax; jne skip (reason 8 only if high32==0)", None),
    ("can_use_trick", 0x144DED6FB, 1, "mov byte [r14],8 (deny reason 8 NoTargetGlass)", None),
    ("can_use_trick", 0x144DED704, 1, "mov rax,[MS+0xb0] (player status source)", None),
    ("can_use_trick", 0x144DED710, 2, "test rax,rax; je skip rank gate", None),
    ("can_use_trick", 0x144DED715, 2, "mov r8,[rax+0x340]; test r8,r8", None),
    ("can_use_trick", 0x144DED71F, 1, "je skip rank gate", None),
    ("can_use_trick", 0x144DED72B, 1, "mov edi,[r8+0x124] (player current alcohol)", None),
    ("can_use_trick", 0x144DED735, 1, "mov r8d,[r8+0x12c] (player max alcohol)", None),
    ("can_use_trick", 0x144DED73C, 1, "call 0x144dcfc10 (FillRankRequiredAlcohol(skill,out,alcoholMax))", None),
    ("can_use_trick", 0x144DED747, 1, "mov ebx,[rax] (T = fill[0])", None),
    ("can_use_trick", 0x144DED749, 1, "call 0x144dce9d0 (rank offset(MS,skill))", None),
    ("can_use_trick", 0x144DED74E, 2, "mov r8d,[MS+0x488]; mov r9d,eax (base / offset args)", None),
    ("can_use_trick", 0x144DED758, 1, "movss xmm1,[MS+0x47c] (weight)", None),
    ("can_use_trick", 0x144DED760, 1, "mov ecx,ebx (T arg)", None),
    ("can_use_trick", 0x144DED762, 1, "call 0x144df1890 (rank_need)", None),
    ("can_use_trick", 0x144DED767, 1, "cmp edi,eax (player current vs need)", None),
    ("can_use_trick", 0x144DED769, 1, "mov rdi,[rsp+0x40] (restore rdi)", None),
    ("can_use_trick", 0x144DED76E, 1, "jge skip reason 3", None),
    ("can_use_trick", 0x144DED770, 1, "mov byte [r14],3 (deny reason 3 RequiredAlcohol)", None),
    ("can_use_trick", 0x144DED77B, 2, "cmp byte [MS+0x478],0; je skip reason 4", None),
    ("can_use_trick", 0x144DED784, 2, "mov rax,[MS+0xb0]; test rax,rax", None),
    ("can_use_trick", 0x144DED790, 3, "mov rcx,[rax+0x340]; test rcx,rcx; je skip", None),
    ("can_use_trick", 0x144DED79C, 2, "mov rax,[MS+0xb8]; test rax,rax", None),
    ("can_use_trick", 0x144DED7A8, 2, "mov rax,[rax+0x340]; test rax,rax", None),
    ("can_use_trick", 0x144DED7B4, 1, "mov eax,[rax+0x124] (fam current alcohol)", None),
    ("can_use_trick", 0x144DED7BA, 1, "cmp [rcx+0x124],eax", None),
    ("can_use_trick", 0x144DED7C0, 1, "jge skip reason 4", None),
    ("can_use_trick", 0x144DED7C2, 1, "mov byte [r14],4 (deny reason 4 FamRestriction)", None),
    ("can_use_trick", 0x144DED7CA, 2, "cmp byte [MS+0x480],0; je skip reason 5", None),
    ("can_use_trick", 0x144DED7D3, 2, "mov eax,[MS+0x48c]; cmp eax,-1", None),
    ("can_use_trick", 0x144DED7DC, 1, "je skip reason 5", None),
    ("can_use_trick", 0x144DED7DE, 1, "cmp [skill+0x34],eax", None),
    ("can_use_trick", 0x144DED7E1, 1, "je skip reason 5", None),
    ("can_use_trick", 0x144DED7E3, 1, "mov byte [r14],5 (deny reason 5 TrickTypeLocked)", None),
    ("can_use_trick", 0x144DED7EB, 2, "cmp dword [MS+0x484],0; jle skip reason 6", None),
    ("can_use_trick", 0x144DED7F4, 2, "mov rcx,MS; call 0x144df17e0 (FindPlayerProgress)", None),
    ("can_use_trick", 0x144DED7FC, 2, "test rax,rax; je skip reason 6", None),
    ("can_use_trick", 0x144DED801, 1, "mov ebx,[rax+0x238] (progress coins)", None),
    ("can_use_trick", 0x144DED80A, 2, "sub ebx,[MS+0x568]; call 0x144df1b70 (GetTrickUseCoinCost)", None),
    ("can_use_trick", 0x144DED815, 1, "cmp ebx,eax (balance vs cost)", None),
    ("can_use_trick", 0x144DED817, 1, "jge skip reason 6", None),
    ("can_use_trick", 0x144DED819, 1, "mov byte [r14],6 (deny reason 6 CoinShortage)", None),
    ("can_use_trick", 0x144DED821, 2, "mov byte [r14],0; mov al,1 (allowed)", None),

    # --- Opened-glass helper 0x144deed80 ---
    ("opened_glass", 0x144DEED93, 2, "xor r15d,r15d; xor r14d,r14d", None),
    ("opened_glass", 0x144DEED99, 1, "mov qword [rbp+0x6f],r15 (zero packed counters)", None),
    ("opened_glass", 0x144DEEDA0, 2, "test rcx,rcx; je 0x144def0bf (null world -> 0)", None),
    ("opened_glass", 0x144DEEDB3, 1, "call 0x144d08730 (BCS_Glass::StaticClass)", None),
    ("opened_glass", 0x144DEEDDA, 1, "mov [rbp+0x67],rbx (class ptr for iterator)", None),
    ("opened_glass", 0x144DEEDEF, 1, "lea r8,[rbp+0x67] (iterator class arg)", None),
    ("opened_glass", 0x144DEEDF3, 1, "mov [rbp+0x77],rdi (iterator world arg)", None),
    ("opened_glass", 0x144DEEDFB, 1, "mov dword [rbp-0x49],5 (iterator flags)", None),
    ("opened_glass", 0x144DEEE0A, 1, "call 0x1425e8ad0 (iterator init)", None),
    ("opened_glass", 0x144DEEE13, 1, "call 0x144dea7a0 (first element / filter step)", None),
    ("opened_glass", 0x144DEEE40, 2, "test rsi,rsi; je 0x144deee9a (skip null element)", None),
    ("opened_glass", 0x144DEEE74, 2, "sar rax,0x20; test eax,0x10200000 (UObject flags filter)", None),
    ("opened_glass", 0x144DEEE7D, 1, "jne 0x144deee9a ((flags & 0x10200000) != 0)", None),
    ("opened_glass", 0x144DEEE83, 1, "inc r15d (total matched)", None),
    ("opened_glass", 0x144DEEE86, 1, "mov [rbp+0x6f],r15d (low32 total)", None),
    ("opened_glass", 0x144DEEE8A, 1, "cmp byte [rax+0x2ed],0 (BCS_Glass::bIsOpenedToPlayer)", None),
    ("opened_glass", 0x144DEEE91, 1, "jne 0x144deee9a (opened -> do not count unopened)", None),
    ("opened_glass", 0x144DEEE93, 1, "inc r14d (bIsOpenedToPlayer==0 count)", None),
    ("opened_glass", 0x144DEEE96, 1, "mov [rbp+0x73],r14d (high32 unopened)", None),
    ("opened_glass", 0x144DEEEF8, 2, "test rsi,rsi; je 0x144def052 (null candidate skip)", None),
    ("opened_glass", 0x144DEEF01, 2, "mov rcx,rsi; call 0x1423fed90 (Level::StaticClass 0x1429463d0 + GetTypedOuter 0x1414f4400)", None),
    ("opened_glass", 0x144DEEFEA, 2, "test r14b,r14b; je 0x144def044 (level probe gate 1)", None),
    ("opened_glass", 0x144DEEFEF, 2, "test al,al; je 0x144def044 (level probe gate 2)", None),
    ("opened_glass", 0x144DEEFF3, 2, "mov rcx,rbx; call 0x141ef2100 (getter: mov rax,[rcx+0xc8]; ret)", None),
    ("opened_glass", 0x144DEEFFB, 2, "cmp rax,r13; jne 0x144def044 (must equal iterator-world state [rbp-0x41])", None),
    ("opened_glass", 0x144DEF000, 2, "mov rax,[r13+0x30]; test rax,rax", None),
    ("opened_glass", 0x144DEF009, 3, "cmp rax,rbx; sete al; test al,al (level equals [world+0x30]?)", None),
    ("opened_glass", 0x144DEF011, 1, "jne 0x144def0d1 (equal -> yield element)", None),
    ("opened_glass", 0x144DEF017, 2, "xor ecx,ecx; call 0x14301d7e0 (WorldSettings::StaticClass)", None),
    ("opened_glass", 0x144DEF01E, 4, "mov rdx,[rsi+0x10]; lea r8,[rax+0x30]; movsxd rax,[rax+0x38]; cmp eax,[rdx+0x38]", None),
    ("opened_glass", 0x144DEF02D, 1, "jg 0x144def0d1 (class-depth branch -> yield)", None),
    ("opened_glass", 0x144DEF033, 3, "mov rcx,rax; mov rax,[rdx+0x30]; cmp [rax+rcx*8],r8", None),
    ("opened_glass", 0x144DEF03E, 1, "jne 0x144def0d1 (not a WorldSettings child -> yield)", None),
    ("opened_glass", 0x144DEF044, 1, "mov edx,[rbp-9] (skip path -> next candidate)", None),
    ("opened_glass", 0x144DEF052, 5, "inc r12d; lea eax,[rdx+rcx]; inc r15; cmp r12d,eax; jl 0x144deeed7", None),
    ("opened_glass", 0x144DEF064, 3, "mov qword [rbp-0x19],0; mov byte [rbp-0x25],1; mov r12,[rsp+0x90] (scan done)", None),
    ("opened_glass", 0x144DEF0BF, 2, "mov rax,[rbp+0x6f]; add rsp,0xa8 (return packed)", None),
    ("opened_glass", 0x144DEF0D1, 4, "cmp byte [rbp-0x25],0; mov [rbp-0x19],rsi; mov [rbp-0x29],r12d; jne 0x144def070", None),
    ("opened_glass", 0x144DEF0DF, 3, "mov r14d,[rbp+0x73]; mov r15d,[rbp+0x6f]; jmp 0x144deee40 (count yielded element)", None),

    # --- FillRankRequiredAlcohol 0x144dcfc10 ---
    ("rank_fill", 0x144DCFC15, 1, "mov eax,[skill+0x98] (rank_count)", None),
    ("rank_fill", 0x144DCFC24, 3, "test eax,eax; jne 0x144dcfca2; mov r9d,[skill+0x84] (required)", None),
    ("rank_fill", 0x144DCFC2F, 2, "cmp byte [skill+0x88],al; je 0x144dcfc8a (isPercent)", None),
    ("rank_fill", 0x144DCFC37, 3, "test r8d,r8d; jle 0x144dcfc87; movss xmm1,[-0.5f]", None),
    ("rank_fill", 0x144DCFC57, 1, "mulss xmm2,[0.02f]", None),
    ("rank_fill", 0x144DCFC63, 2, "subss xmm1,xmm2; cvtss2si r9d,xmm1", None),
    ("rank_fill", 0x144DCFC6C, 3, "sar r9d,1; neg r9d; mov [rdx],r9d", None),
    ("rank_fill", 0x144DCFC75, 3, "mov [rdx+4],r9d; mov [rdx+8],r9d; mov [rdx+0xc],r9d", None),
    ("rank_fill", 0x144DCFC87, 2, "xor r9d,r9d; mov [rdx],r9d (percent with max<=0 -> 0)", None),
    ("rank_fill", 0x144DCFCA2, 4, "dec eax; xor r9d,r9d; test eax,eax; cmovg eax,r9d (slot0 idx)", None),
    ("rank_fill", 0x144DCFCAD, 2, "cmp byte [skill+0xa0],1; movsxd rcx,eax (offset_mode)", None),
    ("rank_fill", 0x144DCFCB7, 2, "mov rax,[skill+0x90]; mov edx,[rax+rcx*4]", None),
    ("rank_fill", 0x144DCFCC1, 3, "jne 0x144dcfcd9; test r10d,r10d; jle 0x144dcfcd6", None),
    ("rank_fill", 0x144DCFCC8, 1, "lea eax,[rdx+r8] (s32 v + alcohol_max, wraps)", None),
    ("rank_fill", 0x144DCFCCC, 3, "test eax,eax; mov edx,eax; cmovs edx,r9d (negative incl. wrapped sum -> 0)", None),
    ("rank_fill", 0x144DCFCD9, 3, "test edx,edx; mov ecx,1; cmovs edx,r9d (negative->0)", None),
    ("rank_fill", 0x144DCFCE4, 2, "mov [r11],edx; mov eax,[skill+0x98]", None),
    ("rank_fill", 0x144DCFCED, 3, "dec eax; cmp eax,ecx; cmovg eax,ecx (slot1 min(n-1,1))", None),
    ("rank_fill", 0x144DCFD2E, 2, "cmp edx,r8d; cmovl edx,r8d (running max)", None),
    ("rank_fill", 0x144DCFD35, 1, "mov [r11+4],edx", None),
    ("rank_fill", 0x144DCFD39, 4, "mov eax,[skill+0x98]; dec eax; cmp eax,ecx; cmovg eax,ecx (slot2)", None),
    ("rank_fill", 0x144DCFD87, 1, "mov [r11+8],edx", None),
    ("rank_fill", 0x144DCFD8B, 4, "mov eax,[skill+0x98]; dec eax; cmp eax,ecx; cmovg eax,ecx (slot3)", None),
    ("rank_fill", 0x144DCFDD8, 2, "cmovl edx,r8d; mov [r11+0xc],edx", None),

    # --- rank need 0x144df1890 ---
    ("rank_need", 0x144DF1890, 3, "movss xmm2,[-0.5f]; addss xmm1,xmm1; movd xmm0,ecx", None),
    ("rank_need", 0x144DF18A0, 3, "cvtdq2ps xmm0,xmm0; mulss xmm1,xmm0; subss xmm2,xmm1", None),
    ("rank_need", 0x144DF18AB, 2, "cvtss2si eax,xmm2; sar eax,1", None),
    ("rank_need", 0x144DF18B1, 2, "sub r8d,eax; test r9d,r9d", None),
    ("rank_need", 0x144DF18B7, 2, "jne 0x144df18bd; mov eax,r8d", None),
    ("rank_need", 0x144DF18BD, 3, "lea eax,[r8+r9]; xor ecx,ecx; test eax,eax", None),
    ("rank_need", 0x144DF18C3, 3, "test eax,eax; cmovs eax,ecx; ret (clamp negative to 0)", None),

    # --- rank offset helper 0x144dce9d0 + gates 0x144dd0190 / 0x144dce5b0 ---
    ("rank_offset", 0x144DCEA08, 3, "test rcx,rcx; je 0x144dcebd0; test rdx,rdx", None),
    ("rank_offset", 0x144DCEA14, 1, "je 0x144dcebd0 (MS or skill null -> 0)", None),
    ("rank_offset", 0x144DCEA1D, 2, "call 0x144dd0190; test al,al", None),
    ("rank_offset", 0x144DCEA24, 1, "jne 0x144dcebd0 (gate -> 0)", None),
    ("rank_offset", 0x144DCEA2D, 2, "call 0x144dce5b0; test al,al", None),
    ("rank_offset", 0x144DCEA34, 1, "jne 0x144dcebd0 (FamSkillItemDataAsset -> 0)", None),
    ("rank_offset", 0x144DCEA3A, 3, "mov rax,[MS vtable]; mov rcx,MS; call [rax+0x170] (world)", None),
    ("rank_offset", 0x144DCEA46, 2, "test rax,rax; je 0x144dceb39", None),
    ("rank_offset", 0x144DCEA4F, 3, "mov rdi,[rax+0x228]; test rdi,rdi; je 0x144dceb39", None),
    ("rank_offset", 0x144DCEA5F, 2, "xor ecx,ecx; call 0x144cff6e0 (BCS_SoulSubsystem::StaticClass)", None),
    ("rank_offset", 0x144DCEAC0, 3, "mov rdx,rbx; call 0x142f072e0 (map lookup); test rax,rax", None),
    ("rank_offset", 0x144DCEACB, 1, "je 0x144dceb39 (entry absent -> 0)", None),
    ("rank_offset", 0x144DCEAF7, 1, "mov ecx,[entry+0x2bc] (offset value)", None),
    ("rank_offset", 0x144DCEB2F, 2, "mov ebx,[rbp-0x2d] (saved entry+0x2bc); mov esi,1", None),
    ("rank_offset", 0x144DCEBCC, 2, "mov eax,ebx; jmp 0x144dcebd2 (return entry+0x2bc)", None),
    ("rank_offset", 0x144DCEBD0, 1, "xor eax,eax (null/missing -> 0)", None),
    ("rank_offset", 0x144DD0190, 3, "cmp dword [rcx+0x98],0; jne 0x144dd01a1; movzx eax,[rcx+0x88]", None),
    ("rank_offset", 0x144DD01A1, 2, "cmp byte [rcx+0xa0],1; sete al", None),
    ("rank_offset", 0x144DCE5B0, 5, "push rbx; sub rsp,0x20; mov rbx,rcx; xor ecx,ecx; call 0x144cfc2d0 (FamSkillItemDataAsset::StaticClass)", None),
    ("rank_offset", 0x144DCE5C0, 4, "mov rdx,[rbx+0x10] (skill UClass); lea r8,[rax+0x30]; movsxd rax,[rax+0x38]; cmp eax,[rdx+0x38]", None),
    ("rank_offset", 0x144DCE5D1, 4, "mov rcx,rax; mov rax,[rdx+0x30]; cmp [rax+rcx*8],r8; jne not-child", None),

    # --- GetTrickUseCoinCost 0x144df1b70 ---
    ("coin_cost", 0x144DF1B79, 2, "call 0x144df17e0 (FindPlayerProgress); test rax,rax", None),
    ("coin_cost", 0x144DF1B86, 3, "call 0x144e0ab30 (level row); movss xmm2,[rax+0x3c]; jmp 0x144df1b9a", None),
    ("coin_cost", 0x144DF1B92, 1, "movss xmm2,[[0x146926338]=1.0f] (no progress fallback)", None),
    ("coin_cost", 0x144DF1B9A, 3, "mov eax,[MS+0x484] (coin count); test eax,eax; jle 0x144df1bbe", None),
    ("coin_cost", 0x144DF1BA4, 2, "movss xmm1,[MS+0x39c] (mult); movd xmm0,eax", None),
    ("coin_cost", 0x144DF1BB0, 1, "cvtdq2pd xmm0,xmm0 (double(count))", None),
    ("coin_cost", 0x144DF1BB9, 1, "jmp 0x144decd20 (RoundScaledCost)", None),
    ("coin_cost", 0x144DF1BBE, 1, "xor eax,eax (count<=0 -> 0)", None),
    ("coin_cost", 0x144DECD47, 2, "cvtss2sd xmm0,xmm7; call [__finite] (validate weight via CRT double check)", None),
    ("coin_cost", 0x144DECD55, 3, "test eax,eax; je 0x144decd5f; comiss xmm7,xmm9 (finite and >= 0)", None),
    ("coin_cost", 0x144DECD5F, 1, "movss xmm7,[0x146926338=1.0f] (invalid weight fallback)", None),
    ("coin_cost", 0x144DECDA4, 2, "mulsd xmm2,xmm10 (double(workA)*double(count)); reload xmm10", None),
    ("coin_cost", 0x144DECDAF, 1, "mulsd xmm2,xmm0 (multiply by double(workB))", None),
    ("coin_cost", 0x144DECDB6, 1, "roundpd xmm3,xmm2,1 (round to nearest, ties to even)", None),
    ("coin_cost", 0x144DECDC4, 3, "maxsd xmm3,xmm0(0.0); cvttsd2si eax,xmm3; add rsp,0x68 (clamp >=0, truncate to int32)", None),

    # --- SetTrickUseRestriction thunk 0x144d29b90 + impl 0x144df76a0 ---
    ("restriction_set", 0x144D29BE9, 4, "default BCS_TrickUseRestriction {0,1.0f,0,0,0} at [rsp+0x20..0x33]", None),
    ("restriction_set", 0x144D29C00, 2, "mov [rbx+0x38],rdi; mov [rbx+0x40],rdi (clear FFrame override ptrs)", None),
    ("restriction_set", 0x144D29C3A, 4, "mov rax,[rbx+0x38]; lea r8,[rsp+0x20]; mov rdx,[rsp+0x58]; test rax,rax", None),
    ("restriction_set", 0x144D29C4E, 1, "cmovne r8,rax (FFrame+0x38 override struct ptr if non-null)", None),
    ("restriction_set", 0x144D29C64, 1, "call 0x144df76a0 (impl(MS, object, &struct20))", None),
    ("restriction_set", 0x144DF76A6, 2, "movups xmm0,[r8]; mov rbx,rcx", None),
    ("restriction_set", 0x144DF76B2, 2, "movups [rcx+0x478],xmm0 (16 bytes); mov eax,[r8+0x10]", None),
    ("restriction_set", 0x144DF76BD, 1, "mov [rcx+0x488],eax (dword struct+0x10)", None),
    ("restriction_set", 0x144DF76C3, 3, "cmp byte [0x1480c89c0],0; je 0x144df76d9; test rdx,rdx", None),
    ("restriction_set", 0x144DF76E5, 1, "call 0x141502df0 (weak object ptr assign at MS+0x490)", None),
    ("restriction_set", 0x144DF76F6, 1, "call 0x142302eb0 (broadcast MS+0x468)", None),

    # --- ClearTrickUseRestriction impl 0x144dee0f0 (thunk 0x144d1d610) ---
    ("restriction_clear", 0x144DEE105, 2, "add rcx,0x490; call 0x141505fd0 (weak object ptr valid?)", None),
    ("restriction_clear", 0x144DEE111, 2, "test al,al; je 0x144dee126 (invalid -> clear path)", None),
    ("restriction_clear", 0x144DEE115, 2, "lea rcx,[rdi+0x490]; call 0x141504aa0 (weak ptr get)", None),
    ("restriction_clear", 0x144DEE121, 2, "cmp rax,rsi; jne 0x144dee16b (different owner -> return)", None),
    ("restriction_clear", 0x144DEE126, 3, "xor eax,eax; lea rcx,[rdi+0x468]; xorps xmm0,xmm0", None),
    ("restriction_clear", 0x144DEE132, 2, "lea rdx,[rsp+0x50]; movups [rsp+0x20],xmm0", None),
    ("restriction_clear", 0x144DEE13C, 4, "zero +0x2c qword; byte+0x28=0; dword+0x24=1.0f; reload xmm0 from [rsp+0x20]", None),
    ("restriction_clear", 0x144DEE152, 2, "movups [rdi+0x478],xmm0; mov [rdi+0x488],eax", None),
    ("restriction_clear", 0x144DEE15F, 1, "mov qword [rdi+0x490],rax (weak object = 0)", None),
    ("restriction_clear", 0x144DEE166, 1, "call 0x142302eb0 (broadcast MS+0x468)", None),

    # --- TryUseTrick lock 0x144df2bb0 + AddTrickUse 0x144deab60 ---
    ("try_use_lock", 0x144DF2C46, 2, "mov ebp,[MS+0x48c]; mov [rsp+0x68],rsi", None),
    ("try_use_lock", 0x144DF2C51, 2, "cmp ebp,-1; jne 0x144df2c70 (already locked -> skip)", None),
    ("try_use_lock", 0x144DF2C56, 3, "mov eax,[skill+0x34]; lea rcx,[MS+0x468]; lea rdx,[rsp+0x70]", None),
    ("try_use_lock", 0x144DF2C65, 2, "mov [MS+0x48c],eax; call 0x142302eb0 (broadcast)", None),
    ("try_use_lock", 0x144DEAB66, 2, "mov eax,[MS+0x48c]; mov rbx,rcx", None),
    ("try_use_lock", 0x144DEAB6F, 2, "add dword [MS+0x37c],edx; mov dword [MS+0x48c],-1", None),
    ("try_use_lock", 0x144DEAB7F, 2, "cmp eax,-1; je 0x144deab95 (broadcast only if lock changed)", None),
    ("try_use_lock", 0x144DEAB95, 4, "mov eax,[MS+0x37c]; lea rcx,[MS+0x380]; lea rdx,[rsp+0x38]; mov [rsp+0x38],eax", None),
    ("try_use_lock", 0x144DEABAB, 1, "call 0x142302eb0 (broadcast new +0x37c on MS+0x380)", None),

    # --- class registration name/module LEA targets ---
    ("class_registration", 0x144D0877E, 1, "lea rdx,[rip+...] -> BCS_Glass", 0x1479077F0),
    ("class_registration", 0x144D0878D, 1, "lea rcx,[rip+...] -> /Script/Bacchus", 0x1478458C0),
    ("class_registration", 0x144CFC31E, 1, "lea rdx,[rip+...] -> BCS_FamSkillItemDataAsset", 0x147901658),
    ("class_registration", 0x144CFC32D, 1, "lea rcx,[rip+...] -> /Script/Bacchus", 0x1478458C0),
    ("class_registration", 0x144CFF72E, 1, "lea rdx,[rip+...] -> BCS_SoulSubsystem", 0x1479214F0),
    ("class_registration", 0x144CFF73D, 1, "lea rcx,[rip+...] -> /Script/Bacchus", 0x1478458C0),
    ("class_registration", 0x144CFBA8E, 1, "lea rdx,[rip+...] -> BCS_PlayerProgressSubsystem", 0x147919BD0),
    ("class_registration", 0x144CFBA9D, 1, "lea rcx,[rip+...] -> /Script/Bacchus", 0x1478458C0),

    # --- property setter thunks ---
    ("property", 0x144D0C560, 1, "BCS_Glass bSelectableByScript setter: mov byte [rcx+0x2b0],1", None),
    ("property", 0x144D0C570, 1, "BCS_Glass bIsFocusing setter: mov byte [rcx+0x2ec],1", None),
    ("property", 0x144D0C580, 1, "BCS_Glass bIsOpenedToPlayer setter: mov byte [rcx+0x2ed],1", None),
    ("property", 0x144D0C5C0, 1, "BCS_Glass bIsKnownToPlayer setter: mov byte [rcx+0x2ee],1", None),
    ("property", 0x144479EA0, 1, "BCS_TrickUseRestriction bRequirePlayerAlcoholAtLeastBartender setter: mov byte [rcx],1", None),
    ("property", 0x144478E90, 1, "BCS_TrickUseRestriction bLockToFirstUsedSkillItemID setter: mov byte [rcx+8],1", None),
]

# (va, expected float32 bits/name, note)
CONSTANT_SPECS = [
    (0x146926430, 0xBF000000, "-0.5f (FillRankRequiredAlcohol and rank_need bias)"),
    (0x146A81350, 0x3CA3D70A, "0.02f (FillRankRequiredAlcohol percent scale)"),
    (0x146926338, 0x3F800000, "1.0f (GetTrickUseCoinCost level-row fallback)"),
]

# (table_va, name, exec_thunk_va, note)
UFUNCTION_SPECS = [
    (0x1479158B0, "CanUseTrick", 0x144D1CEB0, "BCS_MainGameStateAbility UFunction thunk -> 0x144ded680"),
    (0x147915940, "ClearTrickUseRestriction", 0x144D1D610, "BCS_MainGameStateAbility UFunction thunk -> 0x144dee0f0"),
    (0x147915AB0, "GetTrickUseCoinCost", 0x144D21C80, "BCS_MainGameStateAbility UFunction thunk -> 0x144df1b70"),
    (0x147915DD0, "SetTrickUseRestriction", 0x144D29B90, "BCS_MainGameStateAbility UFunction thunk -> 0x144df76a0"),
]

# (struct, field, offset, name_va, record_va, setter_thunk_va_or_None, note)
PROPERTY_RECORD_SPECS = [
    ("BCS_Glass", "bSelectableByScript", "0x2b0", 0x1478FE610, 0x1478FDA60, 0x144D0C560,
     "thunk mov byte [rcx+0x2b0],1 matches record qword7"),
    ("BCS_Glass", "bIsFocusing", "0x2ec", 0x1478FE848, 0x1478FDDE0, 0x144D0C570,
     "thunk mov byte [rcx+0x2ec],1 matches record qword7"),
    ("BCS_Glass", "bIsOpenedToPlayer", "0x2ed", 0x1478FE858, 0x1478FDE90, 0x144D0C580,
     "thunk mov byte [rcx+0x2ed],1 matches record qword7; read by 0x144deed80"),
    ("BCS_Glass", "bIsKnownToPlayer", "0x2ee", 0x1478FE870, 0x1478FDE90 + 0x40, 0x144D0C5C0,
     "thunk mov byte [rcx+0x2ee],1 matches record qword7"),
    ("BCS_TrickUseRestriction", "bRequirePlayerAlcoholAtLeastBartender", "0x0", 0x147922948, 0x147922690, 0x144479EA0,
     "thunk mov byte [rcx],1 matches record qword7"),
    ("BCS_TrickUseRestriction", "RequiredAlcoholMultiplier", "0x4", 0x147922970, 0x1479226D0, None,
     "float field; record qword6=0x40001; default 1.0f (thunk default at 0x144d29bee)"),
    ("BCS_TrickUseRestriction", "bLockToFirstUsedSkillItemID", "0x8", 0x147922990, 0x147922710, 0x144478E90,
     "thunk mov byte [rcx+8],1 matches record qword7"),
    ("BCS_TrickUseRestriction", "TrickUseCoinCost", "0xc", 0x1479229B0, 0x147922750, None,
     "int32 field; record qword6=0xc0001"),
    ("BCS_TrickUseRestriction", "RequiredAlcoholAddition", "0x10", 0x1479229C8, 0x1479227B8, None,
     "int32 field; record qword6=0x100001"),
]

EXPECTED_CDO_RESTRICTIONS = {
    "GA_FamSkillEffect_BrainFog": {"RequiredAlcoholAddition": 20},
    "GA_FamSkillEffect_DevilEdict": {"bRequirePlayerAlcoholAtLeastBartender": True},
    "GA_FamSkillEffect_Restriction": {"bLockToFirstUsedSkillItemID": True},
    "GA_FamSkillEffect_TrickTax": {"TrickUseCoinCost": 100},
}

EXPECTED_FAM_ITEMS = {
    "BrainFog": {"asset": "DA_FamSkillItem_0009", "blueprint": "GA_FamSkillEffect_BrainFog_C"},
    "TrickTax": {"asset": "DA_FamSkillItem_0019", "blueprint": "GA_FamSkillEffect_TrickTax_C"},
}


# ---------------------------------------------------------------------------
# Minimal PE helpers (pure stdlib)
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
        opt_off = pe_off + 24
        magic = struct.unpack_from("<H", self.data, opt_off)[0]
        if magic != 0x20B:
            raise ValueError("expected PE32+ optional header, got 0x%x" % magic)
        self.image_base = struct.unpack_from("<Q", self.data, opt_off + 24)[0]
        self.size_of_image = struct.unpack_from("<I", self.data, opt_off + 56)[0]
        sec_off = opt_off + opt_size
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
            span = max(s["vsize"], s["rsize"])
            if s["vaddr"] <= rva < s["vaddr"] + span:
                off = s["rptr"] + (rva - s["vaddr"])
                if off >= len(self.data):
                    break
                return off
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


def _lea_target(va: int, raw: bytes) -> int:
    if len(raw) < 7 or raw[0] not in (0x48, 0x4C) or raw[1] != 0x8D:
        raise ValueError("not a REX.W lea at 0x%x: %s" % (va, raw.hex()))
    if (raw[2] & 0xC7) != 0x05:
        raise ValueError("lea at 0x%x is not RIP-relative: %s" % (va, raw.hex()))
    disp = struct.unpack_from("<i", raw, 3)[0]
    return va + 7 + disp


# ---------------------------------------------------------------------------
# Offline data checks shared by build/check
# ---------------------------------------------------------------------------
def compute_cdo_restrictions():
    try:
        bp = json.loads(BLUEPRINTS_PATH.read_text(encoding="utf-8"))
    except UnicodeDecodeError:
        bp = json.loads(BLUEPRINTS_PATH.read_text(encoding="utf-8-sig"))
    blueprints = bp["blueprints"]
    out = {}
    for name, expected in EXPECTED_CDO_RESTRICTIONS.items():
        entry = blueprints.get(name)
        if entry is None:
            raise AssertionError("missing blueprint entry %s" % name)
        props = entry.get("cdo_properties", {})
        got = props.get("Restriction")
        if got != expected:
            raise AssertionError("%s Restriction %r != expected %r" % (name, got, expected))
        funcs = entry.get("functions", [])
        if funcs != []:
            raise AssertionError("%s functions expected [], got %r" % (name, funcs))
        out[name] = {
            "asset_path": entry.get("asset_path"),
            "Restriction": got,
            "functions": funcs,
        }
    return out


def compute_fam_mapping():
    d = json.loads(SKILL_ITEMS_PATH.read_text(encoding="utf-8"))
    items = d["fam_skill_items"]
    out = {"items": {}, "unreferenced_effect_classes": []}
    for label, spec in EXPECTED_FAM_ITEMS.items():
        matches = [it for it in items if spec["blueprint"] in (it.get("blueprint_names") or [])]
        if len(matches) != 1:
            raise AssertionError("%s: expected exactly one fam item referencing %s, got %r"
                                 % (label, spec["blueprint"], [m.get("asset") for m in matches]))
        it = matches[0]
        if it.get("asset") != spec["asset"]:
            raise AssertionError("%s: asset %r != %r" % (label, it.get("asset"), spec["asset"]))
        texts = it.get("localized_texts") or {}
        text_en = None
        for _k, v in texts.items():
            if isinstance(v, dict) and isinstance(v.get("en"), str):
                text_en = v["en"]
        out["items"][label] = {
            "asset": it.get("asset"),
            "blueprint_names": list(it.get("blueprint_names") or []),
            "localized_text_en": text_en,
        }
    # DevilEdict / FamSkillEffect_Restriction must not be referenced by any fam item
    for needle in ("DevilEdict", "GA_FamSkillEffect_Restriction", "FamSkillEffect_Restriction"):
        for it in items:
            blob = json.dumps(it, ensure_ascii=False)
            if needle in blob:
                raise AssertionError("fam item %s unexpectedly references %s" % (it.get("asset"), needle))
    catalog = {e.get("asset") for e in d.get("effect_class_catalog", []) if isinstance(e, dict)}
    for name in ("GA_FamSkillEffect_DevilEdict", "GA_FamSkillEffect_Restriction"):
        if name not in catalog:
            raise AssertionError("%s missing from effect_class_catalog" % name)
        out["unreferenced_effect_classes"].append(name)
    return out


# ---------------------------------------------------------------------------
# Evidence build / verify
# ---------------------------------------------------------------------------
def build_evidence(exe_path: Path):
    try:
        import capstone  # type: ignore
    except Exception as exc:  # pragma: no cover
        raise SystemExit("--write-evidence requires capstone: %r" % (exc,))
    pe = PEImage(exe_path)
    if pe.sha256 != model.EXE_SHA256 or pe.size != model.EXE_SIZE:
        raise AssertionError("exe sha256/size mismatch: %s %d" % (pe.sha256, pe.size))
    if pe.image_base != 0x140000000:
        raise AssertionError("unexpected image base 0x%x" % pe.image_base)
    md = capstone.Cs(capstone.CS_ARCH_X86, capstone.CS_MODE_64)

    instructions = []
    for group, va, n_insns, note, target_va in INSTRUCTION_SPECS:
        off = pe.va_to_off(va)
        insns = []
        for ins in md.disasm(pe.data[off:off + 96], va):
            insns.append(ins)
            if len(insns) == n_insns:
                break
        if len(insns) != n_insns:
            raise AssertionError("0x%x: expected %d insns, decoded %d" % (va, n_insns, len(insns)))
        raw = b"".join(i.bytes for i in insns)
        entry = {
            "group": group,
            "va": hex(va),
            "n_insns": n_insns,
            "bytes": raw.hex(),
            "insn": "; ".join(("%s %s" % (i.mnemonic, i.op_str)).strip() for i in insns),
            "note": note,
        }
        if target_va is not None:
            got = _lea_target(va, raw)
            if got != target_va:
                raise AssertionError("0x%x: lea target 0x%x != 0x%x" % (va, got, target_va))
            entry["target_va"] = hex(target_va)
        instructions.append(entry)

    constants = []
    for va, bits, note in CONSTANT_SPECS:
        raw = pe.read(va, 4)
        val = struct.unpack("<f", raw)[0]
        if struct.unpack("<I", raw)[0] != bits:
            raise AssertionError("constant at 0x%x: bits %#x != %#x" % (va, struct.unpack("<I", raw)[0], bits))
        constants.append({"va": hex(va), "bytes": raw.hex(), "bits": hex(bits),
                          "float": val, "note": note})

    strings = []
    class_hex = {}
    for name, va in CLASS_STRINGS:
        got = pe.read_wstr(va)
        if got != name:
            raise AssertionError("string at 0x%x: %r != %r" % (va, got, name))
        raw = (name + "\x00").encode("utf-16le")
        class_hex[name] = raw.hex()
        strings.append({"name": name, "va": hex(va), "utf16_hex": raw.hex()})

    ufunctions = []
    for table_va, name, thunk_va, note in UFUNCTION_SPECS:
        name_va, got_thunk = struct.unpack("<QQ", pe.read(table_va, 16))
        if got_thunk != thunk_va:
            raise AssertionError("UFunction %s thunk 0x%x != 0x%x" % (name, got_thunk, thunk_va))
        got_name = pe.read_cstr(name_va)
        if got_name != name:
            raise AssertionError("UFunction table 0x%x name %r != %r" % (table_va, got_name, name))
        ufunctions.append({
            "owner_class": "BCS_MainGameStateAbility",
            "name": name, "table_va": hex(table_va), "name_va": hex(name_va),
            "exec_thunk_va": hex(got_thunk), "note": note,
        })

    prop_records = []
    for struct_name, field, offset, name_va, record_va, thunk_va, note in PROPERTY_RECORD_SPECS:
        got_name = pe.read_cstr(name_va)
        if got_name != field:
            raise AssertionError("property name 0x%x %r != %r" % (name_va, got_name, field))
        raw = pe.read(record_va, 64)
        qwords = ["%#x" % q for q in struct.unpack("<8Q", raw)]
        q = struct.unpack("<8Q", raw)
        if q[0] != name_va:
            raise AssertionError("%s.%s record qword0 %#x != name_va %#x" % (struct_name, field, q[0], name_va))
        if thunk_va is not None and q[7] != thunk_va:
            raise AssertionError("%s.%s record qword7 %#x != thunk %#x" % (struct_name, field, q[7], thunk_va))
        prop_records.append({
            "struct": struct_name, "field": field, "offset": offset,
            "name_va": hex(name_va), "record_va": hex(record_va),
            "record_qwords": qwords, "setter_thunk_va": hex(thunk_va) if thunk_va is not None else None,
            "note": note,
        })

    cdo = compute_cdo_restrictions()
    fam = compute_fam_mapping()

    evidence = {
        "schema": SCHEMA,
        "task": "p15",
        "agent": 25,
        "slice": "p04 U19 residual: reason 8 predicate, rank threshold pipeline inputs, SetTrickUseRestriction lifecycle",
        "exe": {
            "relative_path": "Binaries/Win64/PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe",
            "sha256": pe.sha256,
            "size": pe.size,
            "image_base": hex(pe.image_base),
            "pe_sections": [{"name": s["name"], "vaddr": hex(s["vaddr"]), "vsize": s["vsize"],
                             "rptr": hex(s["rptr"]), "rsize": s["rsize"]} for s in pe.sections],
        },
        "confidence_legend": {
            "confirmed": "instruction bytes decoded from the shipping exe and verified by --exe",
            "inferred": "semantic/role conclusion from data flow or asset evidence, not line-by-line decoded",
        },
        "classes": [
            {"name": name, "name_va": hex(va), "utf16_hex": class_hex[name],
             "note": "UTF-16LE wide string referenced by the static-class registration LEA checked in instructions"}
            for name, va in CLASS_STRINGS
        ],
        "constants": constants,
        "ufunction_table": {
            "owner_class": "BCS_MainGameStateAbility",
            "entries": ufunctions,
            "note": "Sorted (name_va, exec_thunk_va) qword pairs in .rdata; name_va points to ASCII UFunction name.",
        },
        "property_records": prop_records,
        "cdo_restrictions": cdo,
        "fam_item_reference": fam,
        "instructions": instructions,
        "semantics": {
            "opened_glass_helper_0x144deed80": {
                "signature": "uint64 f(UWorld* world) = (unopened_count << 32) | total_count",
                "confirmed": (
                    "world==0 -> 0 (0x144deeda0). Else class=BCS_Glass::StaticClass() (call 0x144d08730; two guarded "
                    "0x14141a2a0 calls), iterator state at [rbp-0x41]: init 0x1425e8ad0(&state, &world([rbp+0x77]), "
                    "&class([rbp+0x67])) with flags dword [rbp-0x49]=5, then 0x144dea7a0(&flags) for the first "
                    "element; if byte[rbp-0x25]!=0 after it, return packed 0. Otherwise the body at 0x144deee40 "
                    "processes the current element rsi: if rsi==0 skip; look up UObject flags from [elem+0xc] (global "
                    "table -> qword >> 32); if (flags & 0x10200000)!=0 skip; else load rax=[rbp-0x19] (same element), "
                    "inc r15d, store [rbp+0x6f]=r15d (total), cmp byte[elem+0x2ed],0; if zero inc r14d and store "
                    "[rbp+0x73]=r14d. Then the inlined next-element scan walks two arrays ([rbp-0x39], [rbp-0x11]) "
                    "from index r12d / count edx+ecx: per candidate, null -> skip; rbx=GetTypedOuter-style helper "
                    "0x1423fed90 (calls Level::StaticClass 0x1429463d0 then 0x1414f4400) -> null skip; flags bit0 "
                    "test (elem flags & 0x10200000) -> skip; flags bit2 path computes r14b from level bytes "
                    "[rbx+0x248]&0x20, [rbx+0x24a]&0x10, [rbx+0x249]&0x40 / sign, and al from [rbx+0xc8]/"
                    "[rbx+0x2f0] via 0x142fad9c0; both r14b and al must be nonzero; then 0x141ef2100(rbx) is the "
                    "getter mov rax,[rcx+0xc8] and must equal the iterator world r13 ([rbp-0x41]); then yield if "
                    "rbx == [r13+0x30] (0x144def009..011) OR the element's class [rsi+0x10] does NOT match the "
                    "WorldSettings::StaticClass (0x14301d7e0) superclass-chain comparison at 0x144def01e..03e "
                    "(jne 0x144def0d1 yields); a matching WorldSettings child falls through to skip. A yielded "
                    "element stores [rbp-0x19]=rsi, [rbp-0x29]=r12d and (byte[rbp-0x25]==0) restores r14d/r15d and "
                    "jumps back to 0x144deee40 to count it. When both arrays are exhausted: [rbp-0x19]=0, "
                    "[rbp-0x25]=1, cleanup, and return qword [rbp+0x6f] = (r14d << 32) | r15d."
                ),
                "inferred": (
                    "Class restriction to BCS_Glass is carried by the class pointer argument passed as r8 to iterator "
                    "init 0x1425e8ad0 (value BCS_Glass::StaticClass()); the inlined scan does not itself re-check "
                    "BCS_Glass, so class filtering happens inside 0x1425e8ad0/0x144dea7a0 (not decoded line-by-line). "
                    "[rsi+0x10] is the element UClass and the 0x144def01e..03e comparison is the same inlined "
                    "superclass-chain check as 0x144dce5b0; it yields when the element class is NOT WorldSettings or "
                    "a subclass, while rbx==[r13+0x30] yields regardless."
                ),
                "reason8_predicate": (
                    "CanUseTrick: if byte[skill+0xa2] != 0: world=GetWorld(MS) (0x142f07690); packed=0x144deed80(world); "
                    "deny reason 8 iff (int32)(packed & 0xffffffff) > 0 and (int32)(packed >> 32) == 0. "
                    "With the packed counters: skill.a2 set AND >=1 matched BCS_Glass actor AND every matched actor "
                    "has bIsOpenedToPlayer (byte +0x2ed) != 0."
                ),
            },
            "coin_cost_0x144df1b70_and_scale_round_0x144decd20": {
                "signature": "int32 GetTrickUseCoinCost(MS); int32 RoundScaledCost(double count, float a, float b)",
                "confirmed": (
                    "0x144df1b70: progress=0x144df17e0(MS); if progress!=0 row=0x144e0ab30(progress), xmm2=[row+0x3c] "
                    "(no null check), else xmm2=1.0f from [0x146926338]. count=[MS+0x484]; if count<=0 -> 0; else "
                    "xmm1=[MS+0x39c], xmm0=cvtdq2pd((double)count), tail-jmp 0x144decd20. 0x144decd20: validates each "
                    "float weight with cvtss2sd + CRT finite check and comiss >=0, replacing invalid/negative/NaN "
                    "with 1.0f ([0x146926338]); multiplies mulsd ((double)a * double(count)) * (double)b; "
                    "roundpd imm=1 (nearest, ties to even); minsd 2147483647.0 ([0x14695a190]) / maxsd 0.0; "
                    "cvttsd2si to int32."
                ),
                "note": "Helper model scale_round reproduces the owner bar_rule_model.scale_round semantics; all 26 existing U19 vectors pass unchanged.",
            },
            "rank_offset_0x144dce9d0": {
                "signature": "int32 f(MS, skill)",
                "confirmed": (
                    "MS==0 or skill==0 -> 0. If 0x144dd0190(skill)!=0 -> 0; 0x144dd0190 = "
                    "(rank_count(+0x98)==0 ? byte[+0x88] : byte[+0xa0]==1). If 0x144dce5b0(skill)!=0 -> 0; "
                    "0x144dce5b0 tests whether skill's UClass superclass chain is BCS_FamSkillItemDataAsset "
                    "(StaticClass 0x144cfc2d0). Else world=[MS vtable+0x170], registry=[world+0x228], map lookup "
                    "0x142f072e0(&[registry+0x100], BCS_SoulSubsystem::StaticClass 0x144cff6e0); no entry -> 0; "
                    "else return int32 [entry+0x2bc] (copied through stack locals + 0x141189300 helper before "
                    "return; value untouched)."
                ),
                "unresolved": (
                    "Writer and gameplay meaning of SoulSubsystem registry entry field +0x2bc are not decoded. "
                    "All CanUseTrick rank-offset reads go through this function."
                ),
            },
            "rank_fill_0x144dcfc10": {
                "signature": "int32[4] f(skill, out, alcohol_max)",
                "confirmed": (
                    "n=[skill+0x98]. n==0: v=[skill+0x84]; if byte[+0x88]==0 -> [v]*4; else if alcohol_max<=0 -> "
                    "[0]*4; else x=f32(f32(f32(0.02f)*float(alcohol_max))*float(v)), e=cvtss2si(f32(-0.5f - x))>>1, "
                    "-> [-e]*4. n>0: idx = min(n-1,slot) (slot0 min(n-1,0)=0); v=rank_arr[+0x90][idx]; if "
                    "byte[+0xa0]==1: v = alcohol_max<=0 ? 0 : s32(v+alcohol_max), negative->0; then v<0->0; "
                    "out[0]=v0, out[k]=max(out[k-1], vk). byte[+0x88] is not read when n>0."
                ),
            },
            "rank_need_0x144df1890": {
                "signature": "int32 f(ecx=T, xmm1=weight, r8d=base, r9d=offset)",
                "confirmed": (
                    "x=f32(f32(weight+weight)*float(T)); e=cvtss2si(f32(-0.5f - x)) (nearest-even) >> 1 (arithmetic); "
                    "r=_s32(base - e); offset==0 -> r; else v=_s32(r+offset), v<0 ? 0 : v."
                ),
            },
            "can_use_trick_rank_gate": {
                "confirmed": (
                    "Only when [MS+0xb0]!=0 and [status+0x340]!=0 (status=[MS+0xb0]): fill4=0x144dcfc10(skill,out,"
                    "[status+0x12c]); T=fill4[0]; offset=0x144dce9d0(MS,skill); need=0x144df1890(T, [MS+0x47c], "
                    "[MS+0x488], offset); if [status+0x124] < need -> reason 3. [MS+0x47c]/[MS+0x488] are the "
                    "BCS_TrickUseRestriction RequiredAlcoholMultiplier/RequiredAlcoholAddition fields copied by "
                    "SetTrickUseRestriction."
                ),
            },
            "restriction_struct": {
                "confirmed": (
                    "BCS_TrickUseRestriction is 20 bytes (registration 0x144d2b290, record 0x7921d68): +0x0 byte "
                    "bRequirePlayerAlcoholAtLeastBartender, +0x4 float RequiredAlcoholMultiplier (default 1.0f), "
                    "+0x8 byte bLockToFirstUsedSkillItemID, +0xc int32 TrickUseCoinCost, +0x10 int32 "
                    "RequiredAlcoholAddition. SetTrickUseRestriction copies bytes 0..15 to MS+0x478 and dword "
                    "+0x10 to MS+0x488, so in MS: +0x478 fam-compare byte, +0x47c weight float, +0x480 lock byte, "
                    "+0x484 coin count int, +0x488 base/addition int; weak owner object at MS+0x490."
                ),
            },
            "set_trick_use_restriction": {
                "signature": "UFunction BCS_MainGameStateAbility::SetTrickUseRestriction(BCS_TrickUseRestriction, UObject*)",
                "confirmed": (
                    "Thunk 0x144d29b90 builds default struct {0,1.0f,0,0,0}, clears FFrame+0x38/+0x40, reads struct "
                    "and object params from FFrame (r8 = FFrame+0x38 override if non-null else stack default), calls "
                    "impl 0x144df76a0(MS, object, &struct). Impl copies 16 bytes -> MS+0x478, dword +0x10 -> "
                    "MS+0x488, weak-assigns object via 0x141502df0 at MS+0x490, broadcasts MS+0x468 via "
                    "0x142302eb0. Conditional call 0x14141a2a0(object) when byte[0x1480c89c0]!=0 (purpose not "
                    "decoded; no MS state change). Impl does not touch MS+0x48c."
                ),
            },
            "clear_trick_use_restriction": {
                "signature": "UFunction BCS_MainGameStateAbility::ClearTrickUseRestriction(UObject*)",
                "confirmed": (
                    "Thunk 0x144d1d610 calls impl 0x144dee0f0(MS, object). Impl: if weak ptr MS+0x490 is valid "
                    "(0x141505fd0) and resolved object (0x141504aa0) != object -> return. Else write default 20-byte "
                    "struct {0,1.0f,0,0,0} to MS+0x478..+0x48b, zero qword MS+0x490, broadcast MS+0x468 (0x142302eb0). "
                    "MS+0x48c lock id untouched."
                ),
            },
            "try_use_and_lock": {
                "signature": "TryUse impl 0x144df2bb0; AddTrickUse 0x144deab60",
                "confirmed": (
                    "0x144df2bb0 calls CanUseTrick 0x144ded680; on deny broadcasts deny reason via 0x141415bd0 and "
                    "returns false. On allow, if MS+0x48c == -1 it stores [skill+0x34] into MS+0x48c and broadcasts "
                    "MS+0x468. So the bLockToFirstUsedSkillItemID gate (reason 5, only active when MS+0x480!=0) is "
                    "satisfied by lock-on-first-successful-use. 0x144deab60(MS, delta): MS+0x37c += delta; MS+0x48c "
                    "= -1; if old lock != -1 broadcasts MS+0x468; always broadcasts new MS+0x37c on MS+0x380."
                ),
                "unresolved": (
                    "UFunction/name and caller chain of 0x144deab60 were not located in this slice; only the "
                    "function body is decoded."
                ),
            },
            "blueprint_restriction_wiring": {
                "confirmed": (
                    "Four GA_FamSkillEffect_* Blueprint CDOs carry non-default Restriction struct values "
                    "(verified against analysis/gameplay/bar_rules_blueprints.json): BrainFog -> "
                    "RequiredAlcoholAddition=20 (DA_FamSkillItem_0009; localized text: requirement +20), TrickTax -> "
                    "TrickUseCoinCost=100 (DA_FamSkillItem_0019; localized text: requires coins), DevilEdict -> "
                    "bRequirePlayerAlcoholAtLeastBartender=true, Restriction -> bLockToFirstUsedSkillItemID=true. "
                    "All four assets have functions=[] (no Kismet functions). DevilEdict and Restriction are not "
                    "referenced by any of the 19 DA_FamSkillItem assets (they appear only in effect_class_catalog)."
                ),
                "unresolved": (
                    "Which Blueprint/native graph node invokes the SetTrickUseRestriction UFunction with these CDO "
                    "values is not identified; the wrapper has no direct native callers because invocation is "
                    "reflection-based, and the four GA assets contain no functions."
                ),
            },
        },
        "unresolved": [
            "Writer/meaning of BCS_SoulSubsystem registry entry +0x2bc returned by 0x144dce9d0.",
            "Caller/UFunction of AddTrickUse 0x144deab60 (body decoded, caller not located in this slice).",
            "Blueprint/native graph that calls SetTrickUseRestriction UFunction with the GA_FamSkillEffect CDO restriction values.",
            "Line-by-line internal class/world matching inside iterator init 0x1425e8ad0 and first-element helper 0x144dea7a0; the class pointer argument (BCS_Glass::StaticClass()) and the 0x144deed80 counting/filter predicates are confirmed.",
            "Reachability of GA_FamSkillEffect_DevilEdict and GA_FamSkillEffect_Restriction from any of the 19 DA_FamSkillItem assets (not referenced by them).",
        ],
    }
    text = json.dumps(evidence, ensure_ascii=False, indent=1) + "\n"
    EVIDENCE_PATH.parent.mkdir(parents=True, exist_ok=True)
    EVIDENCE_PATH.write_text(text, encoding="utf-8", newline="\n")
    return evidence


def verify_evidence_structure(ev):
    if ev.get("schema") != SCHEMA:
        raise AssertionError("evidence schema %r != %r" % (ev.get("schema"), SCHEMA))
    exe = ev["exe"]
    if exe["sha256"] != model.EXE_SHA256 or exe["size"] != model.EXE_SIZE:
        raise AssertionError("evidence exe sha/size mismatch")
    for key in ("classes", "constants", "ufunction_table", "property_records",
                "cdo_restrictions", "fam_item_reference", "instructions", "semantics", "unresolved"):
        if key not in ev:
            raise AssertionError("evidence missing key %r" % key)
    # CDO live cross-check
    cdo_now = compute_cdo_restrictions()
    if cdo_now != ev["cdo_restrictions"]:
        raise AssertionError("evidence cdo_restrictions does not match bar_rules_blueprints.json")
    # fam item live cross-check
    fam_now = compute_fam_mapping()
    if fam_now != ev["fam_item_reference"]:
        raise AssertionError("evidence fam_item_reference does not match skill_items.json")
    # instruction internal checks
    seen = set()
    for e in ev["instructions"]:
        va = int(e["va"], 16)
        if va in seen:
            raise AssertionError("duplicate instruction va %s" % e["va"])
        seen.add(va)
        raw = bytes.fromhex(e["bytes"])
        if len(raw) == 0:
            raise AssertionError("empty instruction bytes at %s" % e["va"])
        if "target_va" in e:
            got = _lea_target(va, raw)
            if got != int(e["target_va"], 16):
                raise AssertionError("recorded lea target mismatch at %s" % e["va"])
    for c in ev["constants"]:
        raw = bytes.fromhex(c["bytes"])
        if len(raw) != 4:
            raise AssertionError("bad constant length at %s" % c["va"])
        if struct.unpack("<I", raw)[0] != int(c["bits"], 16):
            raise AssertionError("constant bits mismatch at %s" % c["va"])
    for s in ev["classes"]:
        raw = bytes.fromhex(s["utf16_hex"])
        if raw != (s["name"] + "\x00").encode("utf-16le"):
            raise AssertionError("wide string hex mismatch for %s" % s["name"])
    for u in ev["ufunction_table"]["entries"]:
        if int(u["exec_thunk_va"], 16) == 0:
            raise AssertionError("zero thunk for %s" % u["name"])


def verify_evidence_exe(ev, pe: PEImage):
    if pe.sha256 != ev["exe"]["sha256"] or pe.size != ev["exe"]["size"]:
        raise AssertionError("shipping exe sha256/size does not match evidence")
    if hex(pe.image_base) != ev["exe"]["image_base"]:
        raise AssertionError("PE image base %#x mismatch" % pe.image_base)
    counts = {"instructions": 0, "lea_targets": 0, "constants": 0, "strings": 0,
              "ufunctions": 0, "property_records": 0}
    for e in ev["instructions"]:
        va = int(e["va"], 16)
        raw = bytes.fromhex(e["bytes"])
        got = pe.read(va, len(raw))
        if got != raw:
            raise AssertionError("exe bytes differ at %s: exe=%s evidence=%s"
                                 % (e["va"], got.hex(), e["bytes"]))
        if "target_va" in e:
            calc = _lea_target(va, got)
            if calc != int(e["target_va"], 16):
                raise AssertionError("exe lea target at %s is 0x%x, evidence says %s"
                                     % (e["va"], calc, e["target_va"]))
            counts["lea_targets"] += 1
        counts["instructions"] += 1
    for c in ev["constants"]:
        got = pe.read(int(c["va"], 16), 4)
        if got.hex() != c["bytes"]:
            raise AssertionError("constant bytes differ at %s" % c["va"])
        if struct.unpack("<f", got)[0] != c["float"]:
            raise AssertionError("constant float differs at %s" % c["va"])
        counts["constants"] += 1
    for s in ev["classes"]:
        got = pe.read_wstr(int(s["name_va"], 16))
        if got != s["name"]:
            raise AssertionError("wide string at %s is %r, evidence says %r" % (s["name_va"], got, s["name"]))
        if bytes.fromhex(s["utf16_hex"]) != (s["name"] + "\x00").encode("utf-16le"):
            raise AssertionError("wide string hex mismatch for %s" % s["name"])
        counts["strings"] += 1
    for u in ev["ufunction_table"]["entries"]:
        name_va, thunk_va = struct.unpack("<QQ", pe.read(int(u["table_va"], 16), 16))
        if name_va != int(u["name_va"], 16) or thunk_va != int(u["exec_thunk_va"], 16):
            raise AssertionError("UFunction entry mismatch at %s" % u["table_va"])
        if pe.read_cstr(name_va) != u["name"]:
            raise AssertionError("UFunction name mismatch for %s" % u["name"])
        counts["ufunctions"] += 1
    for p in ev["property_records"]:
        name = pe.read_cstr(int(p["name_va"], 16))
        if name != p["field"]:
            raise AssertionError("property name mismatch for %s.%s" % (p["struct"], p["field"]))
        raw = pe.read(int(p["record_va"], 16), 64)
        q = struct.unpack("<8Q", raw)
        if ["%#x" % x for x in q] != p["record_qwords"]:
            raise AssertionError("property record qwords differ for %s.%s" % (p["struct"], p["field"]))
        if q[0] != int(p["name_va"], 16):
            raise AssertionError("record qword0 != name_va for %s.%s" % (p["struct"], p["field"]))
        if p["setter_thunk_va"] is not None and q[7] != int(p["setter_thunk_va"], 16):
            raise AssertionError("record qword7 != setter thunk for %s.%s" % (p["struct"], p["field"]))
        counts["property_records"] += 1
    return counts


# ---------------------------------------------------------------------------
# Vector checks
# ---------------------------------------------------------------------------
VECTOR_FNS = {
    "fill_rank_required_alcohol": model.fill_rank_required_alcohol,
    "rank_need": model.rank_need,
    "rank_offset": model.rank_offset,
    "opened_glass_packed": model.opened_glass_packed,
    "reason8_fires": model.reason8_fires,
    "get_trick_use_coin_cost": model.get_trick_use_coin_cost,
    "restriction_scenario": model.restriction_scenario,
    "can_use_trick": model.can_use_trick,
}


def values_equal(got, expect):
    if isinstance(expect, bool) or isinstance(got, bool):
        return isinstance(expect, bool) and isinstance(got, bool) and got == expect
    if isinstance(expect, float) or isinstance(got, float):
        if not isinstance(got, (int, float)) or not isinstance(expect, (int, float)):
            return False
        return math.isclose(float(got), float(expect), rel_tol=1e-9, abs_tol=1e-9)
    if isinstance(expect, list):
        return isinstance(got, list) and len(got) == len(expect) and all(
            values_equal(g, e) for g, e in zip(got, expect))
    if isinstance(expect, dict):
        return (isinstance(got, dict) and set(got.keys()) == set(expect.keys())
                and all(values_equal(got[k], expect[k]) for k in expect))
    return got == expect


def run_vector_checks():
    data = json.loads(HELPER_VECTORS_PATH.read_text(encoding="utf-8"))
    cases = data["cases"]
    failures = []
    for c in cases:
        fn = VECTOR_FNS.get(c["fn"])
        if fn is None:
            failures.append("%s: unknown fn %r" % (c["id"], c["fn"]))
            continue
        try:
            got = fn(**c["args"])
        except Exception as exc:
            failures.append("%s: %s raised %r" % (c["id"], c["fn"], exc))
            continue
        if not values_equal(got, c["expect"]):
            failures.append("%s %s: got %r expected %r" % (c["id"], c["fn"], got, c["expect"]))
    return len(cases), failures


def run_owner_u19_vectors():
    if owner_model is None:
        return 0, ["bar_rule_model import failed: %s" % OWNER_IMPORT_ERROR]
    data = json.loads(BAR_VECTORS_PATH.read_text(encoding="utf-8"))
    cases = [c for c in data["cases"] if c.get("unit") == "U19"]
    failures = []
    for c in cases:
        fn = getattr(owner_model, c["fn"], None)
        if fn is None:
            failures.append("%s: owner model has no fn %r" % (c["id"], c["fn"]))
            continue
        try:
            got = fn(*c["args"])
        except Exception as exc:
            failures.append("%s: %s raised %r" % (c["id"], c["fn"], exc))
            continue
        if not values_equal(got, c["expect"]):
            failures.append("%s %s: got %r expected %r" % (c["id"], c["fn"], got, c["expect"]))
    return len(cases), failures


def run_cross_model_check():
    if owner_model is None:
        return 0, ["bar_rule_model import failed: %s" % OWNER_IMPORT_ERROR]
    data = json.loads(HELPER_VECTORS_PATH.read_text(encoding="utf-8"))
    cases = [c for c in data["cases"] if c["fn"] == "can_use_trick"]
    failures = []
    for c in cases:
        raw = model.can_use_trick(**c["args"])
        abstract = model.to_abstract_gate_inputs(c["args"]["ms"], c["args"]["skill"])
        other = owner_model.trick_gate_reason(abstract)
        if not values_equal(raw, other):
            failures.append("%s: exact=%r owner=%r abstract=%r" % (c["id"], raw, other, abstract))
    return len(cases), failures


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
        print("wrote %s (%d instructions)" % (EVIDENCE_PATH, len(ev["instructions"])))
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
    report("helper vectors (p15_agent25_u19_model)", count, failures)

    count, failures = run_owner_u19_vectors()
    report("existing U19 vectors (bar_rule_model)", count, failures)

    count, failures = run_cross_model_check()
    report("can_use_trick vs bar_rule_model.trick_gate_reason", count, failures)

    if not EVIDENCE_PATH.exists():
        print("[FAIL] evidence missing: %s" % EVIDENCE_PATH)
        return 1
    ev = json.loads(EVIDENCE_PATH.read_text(encoding="utf-8"))
    try:
        verify_evidence_structure(ev)
        print("[ok] evidence structure + Blueprint CDO + fam item cross-checks")
    except Exception as exc:
        ok = False
        print("[FAIL] evidence structure: %s" % exc)

    if args.exe:
        try:
            pe = PEImage(Path(args.exe))
            if pe.sha256 != model.EXE_SHA256 or pe.size != model.EXE_SIZE:
                raise AssertionError("shipping exe sha256/size mismatch: %s %d" % (pe.sha256, pe.size))
            counts = verify_evidence_exe(ev, pe)
            print("[ok] exe sha256/size/image-base: %s %d %s"
                  % (pe.sha256[:16] + "...", pe.size, hex(pe.image_base)))
            print("[ok] exe byte checks: %(instructions)d instructions, %(lea_targets)d lea targets, "
                  "%(constants)d constants, %(strings)d wide strings, %(ufunctions)d ufunction entries, "
                  "%(property_records)d property records" % counts)
        except Exception as exc:
            ok = False
            print("[FAIL] exe verification: %s" % exc)

    print("PASS" if ok else "FAIL")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
