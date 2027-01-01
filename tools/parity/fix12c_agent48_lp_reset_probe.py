#!/usr/bin/env python3
"""fix12c helper agent-48: original-exe LP/reset/new-game anchor probe.

Independently re-verifies, against the shipping original executable, the
recovered BCS_PlayerProgressSubsystem baseline used by fix12c (a48 ab00b798):

  * ctor 0x144d11460            LP (+0x244) = MaxLP (+0x248) = 0, level 1, XP 0,
                                difficulty 0, current_game_level (+0x19c) = 1
  * ApplyLevelRow 0x144e05e50   MaxLP = LP = DT_PlayerLevelStatus row.LP (raw)
  * ResetProgressForNewGame 0x144d273e0 -> ResetOrTransitionCore 0x144e106f0
    reset path 0x144e10cb7..0x144e111ff:
        saved = {xp +0x250, diff +0x254}; DeleteOldSave 0x144e11540;
        diff restored; xp = max(0, saved.xp);
        maxLevel = GetMaxPlayerLevel 0x144e0b670 (table rows, rule +0x180 cap);
        table null -> candidate = saved level; else
          eff diff = GetDifficulty rule (demo -> 0; rule +0x120 > 1 and
                     +0x19c == count -> 1; else +0x254 byte)
          threshold = GetEffectiveTotalXP (0x144e0ad70 -> 0x144e07f00;
                      hard multiplier [rule+0x84], floor, clamp [0, INT_MAX])
          candidate = CalcLevelForXP 0x144e07fb0 (hard column +0x0c when
                      eff diff == 1 and hard >= 0, else +0x08)
        level = clamp(candidate, 1, maxLevel); store +0x24c;
        GetLevelRow 0x144e0b130 -> ApplyLevelRow 0x144e05e50 (LP/MaxLP = row.LP)
  * StartNewGameWithDifficulty 0x144e13350 writes +0x254 BEFORE calling
    0x144e106f0 and does not write +0x19c (final-level Hard override persists)
  * AddBattleXP 0x144e05570 LP carry on level-up:
        lp = clamp(old_lp + max(0, new_max_lp - old_max_lp), 0, new_max_lp)

Output is deterministic JSON (no timestamps, repo-relative datatable path).
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path

try:
    import pefile
    import capstone
    from capstone import Cs, CS_ARCH_X86, CS_MODE_64
    from capstone.x86 import X86_OP_MEM, X86_OP_IMM
    from capstone import CS_AC_WRITE
except Exception as exc:  # pragma: no cover
    print(f"missing pefile/capstone: {exc}", file=sys.stderr)
    raise

REPO = Path(__file__).resolve().parents[2]
DEFAULT_EXE = Path(
    r"C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64"
    r"\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe"
)
DEFAULT_DT = (
    REPO / "analysis/gameplay/extracted/data/tables/DT_PlayerLevelStatus.json"
)
DEFAULT_OUT = REPO / "reports/evidence/fix12c/agent-48/lp_reset_exe_probe.json"

EXE_SIZE = 151393064
EXE_SHA256 = "9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082"
DT_SHA256 = "f8f6cfe566181998aec867b567b68f6215801937254f43831a9ef7ce2b0a2ccf"

# (va, exact bytes, label)
BYTE_ANCHORS = [
    # --- ctor 0x144d11460 ---
    (0x144D11472, "33ff", "ctor: xor edi,edi (rdi=0)"),
    (0x144D11474, "c7839c01000001000000", "ctor: dword [rbx+0x19c]=1 current_game_level=1"),
    (0x144D11683, "4889bb44020000", "ctor: qword [rbx+0x244]=rdi LP=MaxLP=0"),
    (0x144D1168A, "48c7834c02000001000000", "ctor: qword [rbx+0x24c]=1 level=1 XP=0"),
    (0x144D11695, "4088bb54020000", "ctor: byte [rbx+0x254]=dil difficulty=0"),
    # --- ApplyLevelRow 0x144e05e50 ---
    (0x144E05EFC, "8b471c", "ApplyLevelRow: mov eax,[rdi+0x1c] row.LP"),
    (0x144E05F04, "898348020000", "ApplyLevelRow: [rbx+0x248]=eax MaxLP=row.LP"),
    (0x144E05F0A, "8b471c", "ApplyLevelRow: mov eax,[rdi+0x1c] row.LP"),
    (0x144E05F0D, "898344020000", "ApplyLevelRow: [rbx+0x244]=eax LP=row.LP"),
    # --- ResetProgressForNewGame 0x144d273e0 ---
    (0x144D273E0, "4053", "ResetProgressForNewGame: push rbx"),
    (0x144D273E6, "488b4220", "ResetProgressForNewGame: mov rax,[rdx+0x20] refcount"),
    (0x144D273FE, "e8ed920e00", "ResetProgressForNewGame: call 0x144e106f0"),
    (0x144D27403, "8803", "ResetProgressForNewGame: mov [rbx],al"),
    # --- ResetOrTransitionCore 0x144e106f0 reset path ---
    (0x144E10CB0, "4889b7c0010000", "reset: clear pending ptr +0x1c0"),
    (0x144E10CB7, "8b874c020000", "reset: eax=saved level [rdi+0x24c] -> [rsp+0x6c]"),
    (0x144E10CBD, "8944246c", "reset: store saved level"),
    (0x144E10CC1, "8b8750020000", "reset: eax=saved XP [rdi+0x250] -> [rsp+0x68]"),
    (0x144E10CC7, "89442468", "reset: store saved XP"),
    (0x144E10CCB, "0fb68754020000", "reset: saved diff byte [rdi+0x254]"),
    (0x144E10CDD, "88442440", "reset: store saved diff to [rsp+0x40]"),
    (0x144E11135, "e806040000", "reset: call 0x144e11540 DeleteOldSave"),
    (0x144E1113A, "0fb6442440", "reset: reload saved diff"),
    (0x144E11142, "888754020000", "reset: [rdi+0x254]=saved diff (restore)"),
    (0x144E11148, "8b442468", "reset: eax=saved XP"),
    (0x144E1114C, "85c0", "reset: test eax,eax"),
    (0x144E1114E, "0f48c6", "reset: cmovs eax,esi -> max(0,xp)"),
    (0x144E11151, "898750020000", "reset: [rdi+0x250]=max(0,xp)"),
    (0x144E11157, "e814a5ffff", "reset: call 0x144e0b670 GetMaxPlayerLevel"),
    (0x144E1115C, "448bf8", "reset: r15d=maxLevel"),
    (0x144E1115F, "4839b7d8020000", "reset: cmp qword [rdi+0x2d8],rsi level table null?"),
    (0x144E11166, "7464", "reset: je 0x144e111cc (table-null -> saved level)"),
    (0x144E11193, "83f901", "reset: cmp GameLevelCount,1"),
    (0x144E11196, "7e0f", "reset: jle use stored diff byte"),
    (0x144E11198, "398f9c010000", "reset: cmp [rdi+0x19c],ecx current_game_level==count"),
    (0x144E1119E, "7507", "reset: jne use stored diff byte"),
    (0x144E111A0, "c644244001", "reset: effective diff=1 Hard override"),
    (0x144E111A7, "0fb68754020000", "reset: else effective diff=[rdi+0x254]"),
    (0x144E111B2, "488bcf", "reset: rcx=rdi"),
    (0x144E111B5, "e8b69bffff", "reset: call 0x144e0ad70 GetEffectiveTotalXP"),
    (0x144E111BA, "440fb6442440", "reset: r8d=effective diff"),
    (0x144E111C0, "8bd0", "reset: edx=threshold"),
    (0x144E111C2, "488bcf", "reset: rcx=rdi"),
    (0x144E111C5, "e8e66dffff", "reset: call 0x144e07fb0 CalcLevelForXP"),
    (0x144E111CA, "eb04", "reset: jmp clamp"),
    (0x144E111CC, "8b44246c", "reset: table-null fallback eax=saved level"),
    (0x144E111D0, "413bc7", "reset: cmp eax(maxLevel),r15d"),
    (0x144E111D3, "488bcf", "reset: rcx=rdi"),
    (0x144E111D6, "440f4cf8", "reset: cmovl r15d,eax min(candidate,maxLevel)"),
    (0x144E111DA, "b801000000", "reset: eax=1"),
    (0x144E111DF, "4183ff01", "reset: cmp r15d,1"),
    (0x144E111E3, "410f4fc7", "reset: cmovg eax,r15d max(1,..)"),
    (0x144E111E7, "8bd0", "reset: edx=level"),
    (0x144E111E9, "89874c020000", "reset: [rdi+0x24c]=level"),
    (0x144E111EF, "e83c9fffff", "reset: call 0x144e0b130 GetLevelRow"),
    (0x144E111F4, "4885c0", "reset: test rax,rax"),
    (0x144E111F7, "740b", "reset: je skip ApplyLevelRow"),
    (0x144E111F9, "488bd0", "reset: rdx=row"),
    (0x144E111FC, "488bcf", "reset: rcx=rdi"),
    (0x144E111FF, "e84c4cffff", "reset: call 0x144e05e50 ApplyLevelRow"),
    # --- StartNewGameWithDifficulty 0x144e13350 ---
    (0x144E13350, "48895c2418", "StartNewGame: prologue"),
    (0x144E1335A, "80b91804000000", "StartNewGame: cmp byte [rcx+0x418],0"),
    (0x144E1336D, "80b91904000000", "StartNewGame: cmp byte [rcx+0x419],0"),
    (0x144E1337A, "80b9f003000001", "StartNewGame: cmp byte [rcx+0x3f0],1"),
    (0x144E13398, "0fb6bb54020000", "StartNewGame: movzx edi, byte [rbx+0x254] saved diff"),
    (0x144E1339F, "89abb0010000", "StartNewGame: dword [rbx+0x1b0]=0"),
    (0x144E133A5, "4088abd4010000", "StartNewGame: byte [rbx+0x1d4]=0"),
    (0x144E133AC, "e8cfd266ff", "StartNewGame: call ShippingDemoFlag 0x144480680"),
    (0x144E133B8, "888b54020000", "StartNewGame: byte [rbx+0x254]=new difficulty (pre-reset)"),
    (0x144E133BE, "488bcb", "StartNewGame: rcx=rbx"),
    (0x144E133C1, "e82ad3ffff", "StartNewGame: call 0x144e106f0 ResetOrTransitionCore"),
    (0x144E133C6, "488b6c2430", "StartNewGame: restore rbp"),
    (0x144E133CF, "4088bb54020000", "StartNewGame: failure restores old diff byte"),
    (0x144E133E6, "488bcb", "StartNewGame: success rcx=rbx"),
    (0x144E133E9, "e8c2230ffe", "StartNewGame: call 0x142f057b0"),
    (0x144E133F1, "e8caf0ffff", "StartNewGame: call 0x144e124c0 NotifyHelper"),
    # --- GetMaxPlayerLevel 0x144e0b670 ---
    (0x144E0B670, "48895c2410", "GetMaxPlayerLevel: prologue"),
    (0x144E0B684, "488b89d8020000", "GetMaxPlayerLevel: rcx=[rcx+0x2d8] level table"),
    (0x144E0B6AA, "bb14000000", "GetMaxPlayerLevel: default count 20 if table null"),
    (0x144E0B6C3, "488b87d0020000", "GetMaxPlayerLevel: rax=[rdi+0x2d0] rule"),
    (0x144E0B6D4, "8b8080010000", "GetMaxPlayerLevel: eax=[rax+0x180] override"),
    (0x144E0B6DA, "3bc6", "GetMaxPlayerLevel: cmp eax,1"),
    (0x144E0B6DC, "7c15", "GetMaxPlayerLevel: jl keep count"),
    (0x144E0B6DE, "3bd8", "GetMaxPlayerLevel: cmp ebx,eax"),
    (0x144E0B6E0, "0f4cc3", "GetMaxPlayerLevel: cmovl eax,ebx min(count,override)"),
    # --- GetDifficulty 0x144e0aad0 ---
    (0x144E0AAD0, "4053", "GetDifficulty: prologue"),
    (0x144E0AAE2, "32c0", "GetDifficulty: demo -> al=0"),
    (0x144E0AAF3, "488b83d0020000", "GetDifficulty: rax=[rbx+0x2d0] rule"),
    (0x144E0AAFF, "8b8820010000", "GetDifficulty: ecx=[rax+0x120] GameLevelCount"),
    (0x144E0AB05, "83f901", "GetDifficulty: cmp ecx,1"),
    (0x144E0AB08, "7e0a", "GetDifficulty: jle stored byte"),
    (0x144E0AB0A, "b001", "GetDifficulty: al=1 (Hard)"),
    (0x144E0AB0C, "398b9c010000", "GetDifficulty: cmp [rbx+0x19c],ecx current_game_level"),
    (0x144E0AB12, "7407", "GetDifficulty: je return 1"),
    (0x144E0AB14, "0fb68354020000", "GetDifficulty: movzx eax, byte [rbx+0x254]"),
    # --- GetEffectiveTotalXP thunk 0x144e0ad70 ---
    (0x144E0AD70, "4053", "GetEffectiveTotalXP: prologue"),
    (0x144E0AD7E, "84c0", "GetEffectiveTotalXP: test demo flag"),
    (0x144E0AD82, "32d2", "GetEffectiveTotalXP: demo -> dl=0"),
    (0x144E0AD9A, "488b83d0020000", "GetEffectiveTotalXP: rule=[rbx+0x2d0]"),
    (0x144E0ADA6, "8b8820010000", "GetEffectiveTotalXP: GameLevelCount=[rax+0x120]"),
    (0x144E0ADB1, "b201", "GetEffectiveTotalXP: dl=1 Hard override"),
    (0x144E0ADBB, "0fb69354020000", "GetEffectiveTotalXP: dl=[rbx+0x254] byte"),
    (0x144E0ADC2, "488bcb", "GetEffectiveTotalXP: rcx=rbx"),
    (0x144E0ADCA, "e931d1ffff", "GetEffectiveTotalXP: jmp 0x144e07f00"),
    # --- GetEffectiveTotalXP impl 0x144e07f00 ---
    (0x144E07F00, "48895c2408", "EffectiveXP impl: prologue"),
    (0x144E07F28, "80fa01", "EffectiveXP: cmp dl,1 hard?"),
    (0x144E07F2D, "488b87d0020000", "EffectiveXP: rule=[rdi+0x2d0]"),
    (0x144E07F39, "4883c040", "EffectiveXP: rax=rule+0x40"),
    (0x144E07F44, "8b9f50020000", "EffectiveXP: ebx=[rdi+0x250] total XP"),
    (0x144E07F4C, "f30f107044", "EffectiveXP: xmm6=[rax+0x44] multiplier (rule+0x84)"),
    (0x144E07F54, "0f48de", "EffectiveXP: cmovs ebx,esi max(0,xp)"),
    (0x144E07F8A, "f20f59d0", "EffectiveXP: mulsd xmm2,xmm0"),
    (0x144E07F91, "660f3a09da01", "EffectiveXP: roundpd xmm3,xmm2,1 floor"),
    (0x144E07F97, "f20f5d1df121b501", "EffectiveXP: minsd 2147483647.0"),
    (0x144E07F9F, "f20f5fd8", "EffectiveXP: maxsd 0.0"),
    (0x144E07FA3, "f20f2cc3", "EffectiveXP: cvttsd2si eax,xmm3"),
    # --- CalcLevelForXP 0x144e07fb0 ---
    (0x144E07FB0, "89542410", "CalcLevelForXP: save edx threshold"),
    (0x144E07FBD, "4883b9d802000000", "CalcLevelForXP: cmp qword [rcx+0x2d8],0"),
    (0x144E07FCC, "750f", "CalcLevelForXP: jne table present"),
    (0x144E07FCE, "b801000000", "CalcLevelForXP: null table -> 1"),
    (0x144E07FF9, "e872360000", "CalcLevelForXP: call GetMaxPlayerLevel 0x144e0b670"),
    (0x144E080B4, "453ae5", "CalcLevelForXP: cmp r12b,r13b (hard==1)"),
    (0x144E080B7, "7507", "CalcLevelForXP: jne non-hard"),
    (0x144E080B9, "8b430c", "CalcLevelForXP: eax=[rbx+0x0c] XPToThisLevelHard"),
    (0x144E080BC, "85c0", "CalcLevelForXP: test eax,eax"),
    (0x144E080BE, "7903", "CalcLevelForXP: jns use hard"),
    (0x144E080C0, "8b4308", "CalcLevelForXP: eax=[rbx+0x08] XPToThisLevel"),
    (0x144E080C3, "03f0", "CalcLevelForXP: add esi,eax acc+=inc"),
    (0x144E080C5, "39b42488000000", "CalcLevelForXP: cmp [rsp+0x88],esi (xp < acc?)"),
    (0x144E080CC, "7c0e", "CalcLevelForXP: jl return max(1,i-1)"),
    (0x144E080CE, "ffc7", "CalcLevelForXP: inc edi (next level)"),
    (0x144E080DC, "8d47ff", "CalcLevelForXP: lea eax,[rdi-1]"),
    (0x144E080E2, "410f4cc5", "CalcLevelForXP: cmovl eax,r13d clamp>=1"),
    (0x144E080E8, "418bc6", "CalcLevelForXP: eax=r14d maxLevel"),
    # --- GetLevelRow 0x144e0b130 ---
    (0x144E0B130, "4057", "GetLevelRow: push rdi"),
    (0x144E0B136, "488bb9d8020000", "GetLevelRow: rdi=[rcx+0x2d8] level table"),
    # --- AddBattleXP 0x144e05570 ---
    (0x144E05570, "4c8bdc", "AddBattleXP: prologue"),
    (0x144E0557A, "8b8158020000", "AddBattleXP: eax=[rcx+0x258] run alcohol"),
    (0x144E05585, "89a958020000", "AddBattleXP: [rcx+0x258]=0 always"),
    (0x144E05591, "440f48c5", "AddBattleXP: cmovs r8d,ebp amount<0 -> 0"),
    (0x144E05598, "0f8e29020000", "AddBattleXP: jle early-out (amount<=0)"),
    (0x144E0559E, "4839a9d8020000", "AddBattleXP: cmp [rcx+0x2d8],rbp table null"),
    (0x144E055D0, "0f4cc2", "AddBattleXP: cmovl eax,edx min(INT_MAX,total+amount)"),
    (0x144E055D3, "898150020000", "AddBattleXP: [rcx+0x250]=total"),
    (0x144E055D9, "e892570000", "AddBattleXP: call GetEffectiveTotalXP 0x144e0ad70"),
    (0x144E055FE, "e8cd540000", "AddBattleXP: call GetDifficulty 0x144e0aad0"),
    (0x144E0560C, "e89f290000", "AddBattleXP: call CalcLevelForXP 0x144e07fb0"),
    (0x144E05611, "8b974c020000", "AddBattleXP: edx=[rdi+0x24c] old level"),
    (0x144E05622, "3bc2", "AddBattleXP: cmp new_level,old_level"),
    (0x144E05624, "0f8e3b010000", "AddBattleXP: jle skip level-up"),
    (0x144E05663, "8b8744020000", "AddBattleXP: old_lp=[rdi+0x244]"),
    (0x144E0566C, "8b9f48020000", "AddBattleXP: old_max_lp=[rdi+0x248]"),
    (0x144E0567C, "e8cf070000", "AddBattleXP: call ApplyLevelRow 0x144e05e50"),
    (0x144E05681, "8b9748020000", "AddBattleXP: new_max_lp=[rdi+0x248]"),
    (0x144E05691, "2bc3", "AddBattleXP: sub eax,ebx new_max-old_max"),
    (0x144E05693, "410f48c5", "AddBattleXP: cmovs eax,r13d (0) max(0,gain)"),
    (0x144E05697, "4103c0", "AddBattleXP: add eax,r8d old_lp+gain"),
    (0x144E0569C, "0f4cd0", "AddBattleXP: cmovl edx,eax min(new_max,..)"),
    (0x144E056A2, "85d2", "AddBattleXP: test edx,edx"),
    (0x144E056A4, "0f4fc2", "AddBattleXP: cmovg eax,edx (0) max(0,..)"),
    (0x144E056A7, "898744020000", "AddBattleXP: [rdi+0x244]=lp"),
    (0x144E0577D, "c6871a04000001", "AddBattleXP: byte [rdi+0x41a]=1 one-shot"),
    # --- ShippingDemoFlag 0x144480680 ---
    (0x144480680, "32c0", "ShippingDemoFlag: xor al,al"),
    (0x144480682, "c3", "ShippingDemoFlag: ret"),
]

# (site_va, expected_target_va, kind)
REL32_TARGETS = [
    (0x144D273FE, 0x144E106F0, "call ResetOrTransitionCore"),
    (0x144E10727, 0x144E0E970, "jmp Challenge reset path (when +0x3f0==1)"),
    (0x144E11135, 0x144E11540, "call DeleteOldSave"),
    (0x144E11157, 0x144E0B670, "call GetMaxPlayerLevel"),
    (0x144E11166, 0x144E111CC, "je table-null fallback"),
    (0x144E111B5, 0x144E0AD70, "call GetEffectiveTotalXP"),
    (0x144E111C5, 0x144E07FB0, "call CalcLevelForXP"),
    (0x144E111EF, 0x144E0B130, "call GetLevelRow"),
    (0x144E111FF, 0x144E05E50, "call ApplyLevelRow"),
    (0x144E133AC, 0x144480680, "call ShippingDemoFlag"),
    (0x144E133C1, 0x144E106F0, "call ResetOrTransitionCore"),
    (0x144E133E9, 0x142F057B0, "call post-reset helper"),
    (0x144E133F1, 0x144E124C0, "call NotifyHelper"),
    (0x144E0ADCA, 0x144E07F00, "jmp GetEffectiveTotalXP impl"),
    (0x144E07F2D, 0x144E0B670 - 0x0, "ANCHOR_NOT_BRANCH"),  # placeholder removed below
]
REL32_TARGETS = [r for r in REL32_TARGETS if r[2] != "ANCHOR_NOT_BRANCH"] + [
    (0x144E07FF9, 0x144E0B670, "call GetMaxPlayerLevel"),
    (0x144E055D9, 0x144E0AD70, "call GetEffectiveTotalXP"),
    (0x144E055FE, 0x144E0AAD0, "call GetDifficulty"),
    (0x144E0560C, 0x144E07FB0, "call CalcLevelForXP"),
    (0x144E05632, 0x144E0B130, "call GetLevelRow (old row)"),
    (0x144E05652, 0x144E0B130, "call GetLevelRow (new row)"),
    (0x144E0567C, 0x144E05E50, "call ApplyLevelRow"),
]

# Memory-write scan windows: name -> (start, end, offsets of interest)
WRITE_WINDOWS = {
    "ctor_144d11460": (0x144D11460, 0x144D11760, [0x19C, 0x244, 0x248, 0x24C, 0x250, 0x254, 0x2D0, 0x2D8]),
    "ResetProgressForNewGame_144d273e0_144d2740b": (
        0x144D273E0, 0x144D2740B, [0x19C, 0x244, 0x248, 0x24C, 0x250, 0x254]
    ),
    "ResetOrTransitionCore_reset_144e10ca9_144e11540": (
        0x144E10CA9, 0x144E11540, [0x19C, 0x244, 0x248, 0x24C, 0x250, 0x254]
    ),
    "StartNewGameWithDifficulty_144e13350_144e13415": (
        0x144E13350, 0x144E13415, [0x19C, 0x244, 0x248, 0x24C, 0x250, 0x254]
    ),
    "ApplyLevelRow_144e05e50_144e05f7d": (
        0x144E05E50, 0x144E05F7D, [0x244, 0x248]
    ),
    "GetDifficulty_144e0aad0_144e0ab21": (
        0x144E0AAD0, 0x144E0AB21, [0x19C, 0x254]
    ),
    "GetEffectiveTotalXP_impl_144e07f00_144e07fad": (
        0x144E07F00, 0x144E07FAD, [0x250]
    ),
    "AddBattleXP_lp_carry_144e05652_144e056b5": (
        0x144E05652, 0x144E056B5, [0x244, 0x248]
    ),
}

# Expected exact write sites in the windows above (VA set must match exactly).
EXPECTED_WRITES = {
    "ctor_144d11460": {
        "0x19c": ["0x144d11474"],
        "0x244": ["0x144d11683"],
        "0x248": ["0x144d11683"],
        "0x24c": ["0x144d1168a"],
        "0x250": ["0x144d1168a"],
        "0x254": ["0x144d11695"],
        "0x2d0": ["0x144d1172b"],
        "0x2d8": ["0x144d11732"],
    },
    "ResetProgressForNewGame_144d273e0_144d2740b": {
        "0x19c": [],
        "0x244": [],
        "0x248": [],
        "0x24c": [],
        "0x250": [],
        "0x254": [],
    },
    "ResetOrTransitionCore_reset_144e10ca9_144e11540": {
        "0x19c": [],
        "0x244": [],
        "0x248": [],
        "0x24c": ["0x144e111e9"],
        "0x250": ["0x144e11151"],
        "0x254": ["0x144e11142"],
    },
    "StartNewGameWithDifficulty_144e13350_144e13415": {
        "0x19c": [],
        "0x244": [],
        "0x248": [],
        "0x24c": [],
        "0x250": [],
        "0x254": ["0x144e133b8", "0x144e133cf"],
    },
    "ApplyLevelRow_144e05e50_144e05f7d": {
        "0x244": ["0x144e05f0d"],
        "0x248": ["0x144e05f04"],
    },
    "GetDifficulty_144e0aad0_144e0ab21": {"0x19c": [], "0x254": []},
    "GetEffectiveTotalXP_impl_144e07f00_144e07fad": {"0x250": []},
    "AddBattleXP_lp_carry_144e05652_144e056b5": {
        "0x244": ["0x144e056a7"],
        "0x248": [],
    },
}

XP_GRID = [
    -25, 0, 1, 29, 30, 32, 33, 62, 63, 70, 71, 99, 100, 140, 141, 185,
    186, 412, 413, 1371, 1372, 1933, 1934, 1999, 100000, 2147483647,
]


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def load_dt(path: Path):
    doc = json.loads(path.read_text(encoding="utf-8"))
    rows = doc["rows"]
    ordered = []
    for key in sorted(rows, key=lambda k: int(k)):
        r = rows[key]
        ordered.append(
            {
                "level": int(key),
                "xp_to_this_level": int(r["XPToThisLevel"]),
                "xp_to_this_level_hard": int(r["XPToThisLevelHard"]),
                "lp": int(r["LP"]),
            }
        )
    return doc, ordered


def calc_level_from_rows(rows, xp: int, difficulty: int) -> int:
    """Exact 0x144e07fb0 model: loop i=1..maxLevel, add row inc, xp<acc -> max(1,i-1)."""
    max_level = max(len(rows), 1)
    acc = 0
    for i in range(1, max_level + 1):
        if i > len(rows):
            break
        r = rows[i - 1]
        if difficulty == 1 and r["xp_to_this_level_hard"] >= 0:
            inc = r["xp_to_this_level_hard"]
        else:
            inc = r["xp_to_this_level"]
        acc += inc
        if xp < acc:
            return max(1, i - 1)
    return max_level


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--exe", default=str(DEFAULT_EXE))
    ap.add_argument("--datatable", default=str(DEFAULT_DT))
    ap.add_argument("--out", default=str(DEFAULT_OUT))
    args = ap.parse_args()

    exe_path = Path(args.exe)
    exe_bytes = exe_path.read_bytes()
    exe_sha = sha256_bytes(exe_bytes)
    if len(exe_bytes) != EXE_SIZE or exe_sha != EXE_SHA256:
        print(f"EXE PIN MISMATCH size={len(exe_bytes)} sha256={exe_sha}", file=sys.stderr)
        return 2

    pe = pefile.PE(str(exe_path), fast_load=True)
    image_base = int(pe.OPTIONAL_HEADER.ImageBase)
    assert image_base == 0x140000000
    text_start = None
    for sec in pe.sections:
        if sec.Name.rstrip(b"\x00") == b".text":
            text_start = image_base + int(sec.VirtualAddress)
            break
    assert text_start is not None

    def read_va(va: int, n: int) -> bytes:
        rva = va - image_base
        off = pe.get_offset_from_rva(rva)
        return exe_bytes[off:off + n]

    md = Cs(CS_ARCH_X86, CS_MODE_64)
    md.detail = True

    anchors = []
    ok_anchors = 0
    for va, hex_bytes, label in BYTE_ANCHORS:
        want = bytes.fromhex(hex_bytes)
        got = read_va(va, len(want))
        matched = got == want
        if matched:
            ok_anchors += 1
        anchors.append(
            {
                "va": f"0x{va:x}",
                "bytes": hex_bytes,
                "label": label,
                "matched": matched,
                "got": got.hex() if not matched else None,
            }
        )

    rel_rows = []
    ok_rel = 0
    for site, target, label in REL32_TARGETS:
        b = read_va(site, 5)
        opcode = b[0]
        if 0x70 <= opcode <= 0x7F:
            # short conditional jump: rel8
            rel = int.from_bytes(b[1:2], "little", signed=True)
            resolved = site + 2 + rel
            matched = resolved == target
            width = "rel8"
        else:
            rel = int.from_bytes(b[1:5], "little", signed=True)
            resolved = site + 5 + rel
            matched = opcode in (0xE8, 0xE9) and resolved == target
            width = "rel32"
        if matched:
            ok_rel += 1
        rel_rows.append(
            {
                "site": f"0x{site:x}",
                "opcode": f"0x{opcode:02x}",
                "width": width,
                "target": f"0x{target:x}",
                "resolved": f"0x{resolved:x}",
                "label": label,
                "matched": matched,
            }
        )

    windows_out = {}
    scans_ok = True
    for name, (start, end, offsets) in WRITE_WINDOWS.items():
        code = read_va(start, end - start)
        hits = {f"0x{o:x}": [] for o in offsets}
        for insn in md.disasm(code, start):
            for op in insn.operands:
                if op.type == X86_OP_MEM and (op.access & CS_AC_WRITE):
                    disp = op.mem.disp
                    size = op.size or 0
                    for o in offsets:
                        if disp <= o < disp + max(size, 1):
                            hits[f"0x{o:x}"].append(
                                {
                                    "va": f"0x{insn.address:x}",
                                    "insn": f"{insn.mnemonic} {insn.op_str}",
                                    "base": insn.reg_name(op.mem.base),
                                    "disp": f"0x{disp:x}",
                                    "size": size,
                                }
                            )
        expected = EXPECTED_WRITES.get(name, {})
        summary = {}
        for o in offsets:
            key = f"0x{o:x}"
            got_vas = sorted(h["va"] for h in hits[key])
            want_vas = sorted(expected.get(key, []))
            ok = got_vas == want_vas
            if not ok:
                scans_ok = False
            summary[key] = {
                "writes": hits[key],
                "expected_vas": want_vas,
                "matched": ok,
            }
        windows_out[name] = summary

    dt_path = Path(args.datatable)
    dt_bytes = dt_path.read_bytes()
    dt_sha = sha256_bytes(dt_bytes)
    dt_ok = dt_sha == DT_SHA256
    doc, rows = load_dt(dt_path)
    cum_normal = []
    cum_hard = []
    cn = ch = 0
    for r in rows:
        cn += r["xp_to_this_level"] if r["xp_to_this_level"] >= 0 else 0
        ch += r["xp_to_this_level_hard"] if r["xp_to_this_level_hard"] >= 0 else 0
        cum_normal.append(cn)
        cum_hard.append(ch)
    lp_by_level = [r["lp"] for r in rows]
    bands = {
        "1-2": sorted(set(lp_by_level[0:2])),
        "3-5": sorted(set(lp_by_level[2:5])),
        "6-9": sorted(set(lp_by_level[5:9])),
        "10-20": sorted(set(lp_by_level[9:20])),
    }
    bands_ok = bands == {"1-2": [0], "3-5": [1], "6-9": [2], "10-20": [3]}
    rows_ok = [r["level"] for r in rows] == list(range(1, 21)) and doc["rowCount"] == 20

    # Expected reset/new-game matrix from exe-derived semantics.
    matrix_rows = []
    for diff_name, diff in (("Normal", 0), ("Hard", 1)):
        for xp in XP_GRID:
            clamped = max(0, xp)
            level = calc_level_from_rows(rows, clamped, diff)
            level = max(1, min(max(len(rows), 1), level))
            row = rows[level - 1]
            matrix_rows.append(
                {
                    "difficulty": diff_name,
                    "xp": xp,
                    "clamped_xp": clamped,
                    "level": level,
                    "lp": row["lp"],
                    "max_lp": row["lp"],
                }
            )
    override_rows = []
    for cgl in (1, 4, 5):
        for stored in ("Normal", "Hard"):
            for new_diff in ("Normal", "Hard"):
                for xp in (63, 71):
                    byte = 1 if stored == "Hard" else 0
                    # GetDifficulty 0x144e0aad0: rule +0x120 = 5 (>1), +0x19c == 5 -> 1
                    eff = 1 if (5 > 1 and cgl == 5) else byte
                    start_eff = 1 if (5 > 1 and cgl == 5) else (1 if new_diff == "Hard" else 0)
                    lvl_reset = max(1, min(20, calc_level_from_rows(rows, xp, eff)))
                    lvl_start = max(1, min(20, calc_level_from_rows(rows, xp, start_eff)))
                    override_rows.append(
                        {
                            "current_game_level": cgl,
                            "stored_difficulty": stored,
                            "xp": xp,
                            "reset_effective_difficulty": eff,
                            "reset_level": lvl_reset,
                            "reset_lp": rows[lvl_reset - 1]["lp"],
                            "start_new_game_difficulty": new_diff,
                            "start_new_game_effective_difficulty": start_eff,
                            "start_new_game_level": lvl_start,
                            "start_new_game_lp": rows[lvl_start - 1]["lp"],
                        }
                    )

    matrix_sha = sha256_bytes(
        json.dumps(matrix_rows, sort_keys=True, separators=(",", ":")).encode()
    )
    override_sha = sha256_bytes(
        json.dumps(override_rows, sort_keys=True, separators=(",", ":")).encode()
    )

    doc_out = {
        "schema": "fix12c_agent48_lp_reset_probe_v1",
        "exe": {
            "size": len(exe_bytes),
            "sha256": exe_sha,
            "image_base": f"0x{image_base:x}",
            "size_ok": len(exe_bytes) == EXE_SIZE,
            "sha256_ok": exe_sha == EXE_SHA256,
        },
        "tools": {
            "pefile": pefile.__version__,
            "capstone": capstone.__version__,
            "python": sys.version.split()[0],
        },
        "byte_anchors": {
            "checked": len(anchors),
            "matched": ok_anchors,
            "mismatches": [a for a in anchors if not a["matched"]],
        },
        "rel32_targets": {
            "checked": len(rel_rows),
            "matched": ok_rel,
            "rows": rel_rows,
        },
        "memory_write_scan": {
            "all_matched": scans_ok,
            "windows": windows_out,
        },
        "datatable": {
            "path": "analysis/gameplay/extracted/data/tables/DT_PlayerLevelStatus.json",
            "asset": doc["asset"],
            "sha256": dt_sha,
            "sha256_ok": dt_ok,
            "row_count": doc["rowCount"],
            "layout_ok": rows_ok,
            "rows": rows,
            "cumulative_normal": cum_normal,
            "cumulative_hard": cum_hard,
            "lp_by_level": lp_by_level,
            "lp_bands": bands,
            "lp_bands_ok": bands_ok,
        },
        "semantics": {
            "ctor_lp": 0,
            "ctor_max_lp": 0,
            "ctor_level": 1,
            "ctor_xp": 0,
            "ctor_difficulty": 0,
            "ctor_current_game_level": 1,
            "apply_level_row": "MaxLP(+0x248)=LP(+0x244)=row.LP(raw at row+0x1c)",
            "reset_path": "xp=max(0,saved xp); diff restored; table null -> saved level; else GetDifficulty(rule +0x120>1 && +0x19c==count -> Hard) -> GetEffectiveTotalXP(floor clamp i32) -> CalcLevelForXP(hard col +0x0c if >=0 else +0x08) -> clamp[1,GetMaxPlayerLevel]; GetLevelRow->ApplyLevelRow",
            "table_null_fallback": "candidate=saved level [rdi+0x24c]; ApplyLevelRow skipped (LP/MaxLP unchanged)",
            "start_new_game": "writes +0x254=new difficulty before ResetOrTransitionCore; restores old byte only if core returns false; does not write +0x19c",
            "add_battle_xp_lp_carry": "lp=clamp(old_lp+max(0,new_max_lp-old_max_lp),0,new_max_lp)",
        },
        "matrix": {
            "xp_grid": XP_GRID,
            "row_count": len(matrix_rows),
            "rows": matrix_rows,
            "rows_sha256": matrix_sha,
        },
        "final_level_override": {
            "rule_game_level_count": 5,
            "row_count": len(override_rows),
            "rows": override_rows,
            "rows_sha256": override_sha,
        },
        "verdict": (
            "PASS"
            if ok_anchors == len(anchors)
            and ok_rel == len(rel_rows)
            and scans_ok
            and dt_ok
            and rows_ok
            and bands_ok
            else "FAIL"
        ),
    }

    out_path = Path(args.out)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    text = json.dumps(doc_out, indent=2, sort_keys=True) + "\n"
    payload = text.encode("utf-8")
    # Write LF bytes verbatim so the on-disk sha256 is identical on every host.
    out_path.write_bytes(payload)
    print(
        f"exe: {exe_path} size={len(exe_bytes)} sha256={exe_sha} image_base=0x{image_base:x}"
    )
    print(
        f"byte_anchors={ok_anchors}/{len(anchors)} rel32_targets={ok_rel}/{len(rel_rows)} "
        f"memory_write_scan={'PASS' if scans_ok else 'FAIL'}"
    )
    print(
        f"datatable sha256={dt_sha} sha256_ok={dt_ok} rows={len(rows)} "
        f"lp_bands={bands} bands_ok={bands_ok}"
    )
    print(
        f"matrix rows={len(matrix_rows)} sha256={matrix_sha} "
        f"override rows={len(override_rows)} sha256={override_sha}"
    )
    print(
        f"wrote {out_path} bytes={len(payload)} sha256={sha256_bytes(payload)}"
    )
    print(f"VERDICT: {doc_out['verdict']}")
    return 0 if doc_out["verdict"] == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
