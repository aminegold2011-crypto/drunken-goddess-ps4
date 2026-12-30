#!/usr/bin/env python3
"""Deterministic static probe for p06 profile-persistence evidence (agent-58).

Reads only the original shipping executable at
``C:/dgps4-cache/original/PUKEY_GODDESS_SHOT_TRICK/Binaries/Win64/PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe``
(or ``--exe`` / ``DGPS4_ORIGINAL_EXE``), verifies the PE/descriptor/enum data
and pinned instruction bytes for the search/collection persistence slice, and
writes a small machine-readable evidence JSON. No original binary content is
copied into the output; only addresses, decoded descriptor metadata, hashes,
and pinned expected bytes are recorded.

Usage (from the repository root):
    python tools/rev/p06_agent58_probe.py
    python tools/rev/p06_agent58_probe.py --exe <path> --out <json>
"""

from __future__ import annotations

import argparse
import bisect
import hashlib
import json
import os
import struct
import sys
from pathlib import Path
from typing import Dict, Iterable, List, Optional, Sequence, Tuple

try:
    import pefile
except ImportError as exc:  # pragma: no cover - environment check
    raise SystemExit("pefile is required: pip install pefile==2024.8.26") from exc

EXPECTED_SIZE = 151393064
EXPECTED_SHA256 = "9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082"
DEFAULT_EXE = (
    r"C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64"
    r"\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe"
)
SCHEMA = "dgps4.p06_agent58.persistence_probe/1"

SEARCH_STATE_ARRAY_VA = 0x1478DD960
SEARCH_STATE_ENTRY_COUNT = 14
SAVE_GAME_ARRAY_VA = 0x1478E05B0
SAVE_GAME_ENTRY_COUNT = 66
ENUM_NAME_VA = 0x1478D7E38
ENUM_GETTER_VA = 0x144D10460
ENUM_LOOKUP_VA = 0x141415BD0
RESUME_LABEL_VA = 0x14793CFE0
EMPTY_NAME_LITERAL_VA = 0x146922A20
LEGACY_GLOBAL_MEMO_FNAME_VA = 0x148B00408

# Descriptor names for BCS_SearchSaveState in array order. Entries 6 and 10 are
# the inner/struct metadata entries paired with the array entries 7 and 11.
SEARCH_STATE_DESCRIPTOR_NAMES = [
    "bInProgress",
    "bWin",
    "PlayerAlcohol",
    "FamAlcohol",
    "RemainingSearchCount",
    "MaxSearchCount",
    "SoulAssignments",
    "SoulAssignments",
    "RabbitSpotName",
    "bRabbitFound",
    "RabbitAssignments",
    "RabbitAssignments",
    "bFamRoomDocumentsRead",
    "bBarDrinkUsed",
]

# (index, field offset, offset source, expected descriptor +0x32 value)
SEARCH_STATE_FIELDS = [
    (0, 0x00, "disassembly: mov byte ptr [rdx], 1 @0x144e20f01", 0x1),
    (1, 0x01, "descriptor offset + disassembly mov [rdx+1] @0x144e20f08", 0x1),
    (2, 0x04, "descriptor offset 0x04", 0x4),
    (3, 0x08, "descriptor offset 0x08", 0x8),
    (4, 0x0C, "descriptor offset 0x0c", 0xC),
    (5, 0x10, "descriptor offset 0x10", 0x10),
    (7, 0x18, "descriptor offset for ArrayProperty entry 7", 0x18),
    (8, 0x28, "descriptor offset 0x28", 0x28),
    (9, 0x30, "disassembly mov byte ptr [r14+0x30] @0x144e20fb4", 0x1),
    (11, 0x38, "descriptor offset for ArrayProperty entry 11", 0x38),
    (12, 0x48, "disassembly mov byte ptr [r14+0x48] @0x144e210f2", 0x1),
    (13, 0x49, "disassembly mov byte ptr [r14+0x49] @0x144e210fd", 0x1),
]

# SaveGame relevant descriptor entries (index, name, field offset, expected +0x32).
SAVE_GAME_KEY_FIELDS = [
    (0, "SaveDataVersion", 0x28),
    (53, "LastSavedTime", 0x1E8),
    (56, "AcquiredSoulCounts", 0x1F0),
    (58, "OwnedKeyItemIDs", 0x240),
    (60, "EverAcquiredKeyItemIDs", 0x250),
    (62, "PendingNextRoundSoulIDs", 0x260),
    (64, "RecentAcquiredSoulIDs", 0x270),
    (65, "SearchState", 0x280),
]

# Pinned function ranges. "merged" extends contiguous .pdata entries to cover
# the complete function; "chunk" uses the exact .pdata entry at the function VA
# where a contiguous neighbor precedes the function (Convert/Apply).
FUNCTION_RANGES = [
    ("SnapshotStateToSave", 0x144E20EC0, 0x144E21238, "merged"),
    ("WriteToSaveData", 0x144E35E90, 0x144E36135, "merged"),
    ("ReadFromSaveData", 0x144E31EC0, 0x144E32482, "merged"),
    ("GetSearchAssignments", 0x144E2DE00, 0x144E2E06D, "merged"),
    ("ConvertSearchAssignments", 0x144E2CC20, 0x144E2CD2D, "chunk"),
    ("SaveProfile", 0x144E06510, 0x144E06A1E, "merged"),
    ("CanResumeFromSave", 0x144E181A0, 0x144E181D7, "merged"),
    ("ResumeFromSave", 0x144E1E040, 0x144E1E48F, "merged"),
    ("FilterSavedAssignments", 0x144E2B930, 0x144E2BB6F, "merged"),
    ("ApplySavedAssignments", 0x144E357C0, 0x144E35A24, "chunk"),
    ("RestoreSearchOwner", 0x144E175B0, 0x144E17734, "merged"),
    ("RestoreRabbitAssignments", 0x144E16AE0, 0x144E175A6, "merged"),
    ("EnumTableGetter", 0x144D10460, 0x144D10499, "merged"),
    ("EnumLookupName", 0x141415BD0, 0x141415C1A, "merged"),
    ("SoulFindByID", 0x144E2D440, 0x144E2D4AB, "merged"),
]

# Pinned instruction bytes: (function, va, expected_bytes_hex, note).
INSTRUCTION_CHECKS = [
    # SnapshotStateToSave (0x144e20ec0)
    ("SnapshotStateToSave", 0x144E20EE4, "4438b9f1010000", "cmp byte ptr [rcx+0x1f1], r15b (early-return flag)"),
    ("SnapshotStateToSave", 0x144E20EEB, "0f853c030000", "jne 0x144e2122d (early return)"),
    ("SnapshotStateToSave", 0x144E20F01, "c60201", "mov byte ptr [rdx], 1 (bInProgress)"),
    ("SnapshotStateToSave", 0x144E20F04, "0fb64170", "movzx eax, byte ptr [rcx+0x70] (bWin)"),
    ("SnapshotStateToSave", 0x144E20F08, "884201", "mov byte ptr [rdx+1], al"),
    ("SnapshotStateToSave", 0x144E20F0B, "8b4178", "mov eax, dword ptr [rcx+0x78] (RemainingSearchCount)"),
    ("SnapshotStateToSave", 0x144E20F0E, "89420c", "mov dword ptr [rdx+0xc], eax"),
    ("SnapshotStateToSave", 0x144E20F11, "8b4174", "mov eax, dword ptr [rcx+0x74] (MaxSearchCount)"),
    ("SnapshotStateToSave", 0x144E20F14, "894210", "mov dword ptr [rdx+0x10], eax"),
    ("SnapshotStateToSave", 0x144E20F17, "e844f5eeff", "call 0x144d10460 (enum getter)"),
    ("SnapshotStateToSave", 0x144E20F1C, "0fb68ff3010000", "movzx ecx, byte ptr [rdi+0x1f3] (rabbit spot slot)"),
    ("SnapshotStateToSave", 0x144E20F60, "488d15b91ab001", "lea rdx, [rip+...] -> 0x146922a20 empty-string fallback (zero FName)"),
    ("SnapshotStateToSave", 0x144E20F8E, "49894628", "mov qword ptr [r14+0x28], rax (RabbitSpotName)"),
    ("SnapshotStateToSave", 0x144E20FA9, "0fb687fc010000", "movzx eax, byte ptr [rdi+0x1fc] (bRabbitFound)"),
    ("SnapshotStateToSave", 0x144E20FB4, "41884630", "mov byte ptr [r14+0x30], al"),
    ("SnapshotStateToSave", 0x144E20FF5, "49c1e505", "shl r13, 5 (runtime rabbit stride 0x20)"),
    ("SnapshotStateToSave", 0x144E2105E, "e86d4b5ffc", "call 0x141415bd0 (rabbit spot enum lookup)"),
    ("SnapshotStateToSave", 0x144E210C0, "488b4604", "mov rax, qword ptr [rsi+4] (runtime MemoID)"),
    ("SnapshotStateToSave", 0x144E210C4, "49894708", "mov qword ptr [r15+8], rax"),
    ("SnapshotStateToSave", 0x144E210C8, "0fb6461c", "movzx eax, byte ptr [rsi+0x1c] (runtime bFound)"),
    ("SnapshotStateToSave", 0x144E210CC, "4883c620", "add rsi, 0x20"),
    ("SnapshotStateToSave", 0x144E210D0, "41884710", "mov byte ptr [r15+0x10], al"),
    ("SnapshotStateToSave", 0x144E210E8, "0fb68711020000", "movzx eax, byte ptr [rdi+0x211] (bFamRoomDocumentsRead)"),
    ("SnapshotStateToSave", 0x144E210F2, "41884648", "mov byte ptr [r14+0x48], al (save bFamRoomDocumentsRead)"),
    ("SnapshotStateToSave", 0x144E210F6, "0fb68712020000", "movzx eax, byte ptr [rdi+0x212] (bBarDrinkUsed)"),
    ("SnapshotStateToSave", 0x144E210FD, "41884649", "mov byte ptr [r14+0x49], al (save bBarDrinkUsed)"),
    ("SnapshotStateToSave", 0x144E2113A, "80bf1302000000", "cmp byte ptr [rdi+0x213], 0 (alcohol override)"),
    ("SnapshotStateToSave", 0x144E21143, "8b8718020000", "mov eax, dword ptr [rdi+0x218]"),
    ("SnapshotStateToSave", 0x144E21149, "41894604", "mov dword ptr [r14+4], eax"),
    ("SnapshotStateToSave", 0x144E2114D, "8b871c020000", "mov eax, dword ptr [rdi+0x21c]"),
    ("SnapshotStateToSave", 0x144E21153, "41894608", "mov dword ptr [r14+8], eax"),
    ("SnapshotStateToSave", 0x144E21176, "8b8024010000", "mov eax, dword ptr [rax+0x124] (player alcohol)"),
    ("SnapshotStateToSave", 0x144E2117C, "41894604", "mov dword ptr [r14+4], eax"),
    ("SnapshotStateToSave", 0x144E211A6, "8b8024010000", "mov eax, dword ptr [rax+0x124] (fam alcohol)"),
    ("SnapshotStateToSave", 0x144E211AC, "41894608", "mov dword ptr [r14+8], eax"),
    ("SnapshotStateToSave", 0x144E211B3, "e80892ffff", "call 0x144e1a3c0 (get soul subsystem)"),
    ("SnapshotStateToSave", 0x144E211C5, "e836cc0000", "call 0x144e2de00 (GetSearchAssignments)"),
    ("SnapshotStateToSave", 0x144E211D2, "e849ba0000", "call 0x144e2cc20 (ConvertSearchAssignments)"),

    # WriteToSaveData (0x144e35e90)
    ("WriteToSaveData", 0x144E35E90, "4885d2", "test rdx, rdx (save)"),
    ("WriteToSaveData", 0x144E35E93, "0f849b020000", "je 0x144e36134 (null save return)"),
    ("WriteToSaveData", 0x144E35EB2, "488d9af0010000", "lea rbx, [rdx+0x1f0] (AcquiredSoulCounts)"),
    ("WriteToSaveData", 0x144E35EB9, "488d7978", "lea rdi, [rcx+0x78] (soul map)"),
    ("WriteToSaveData", 0x144E35ED9, "e8f29334fc", "call 0x14117f2d0 (deep map copy)"),
    ("WriteToSaveData", 0x144E35F48, "488d9d40020000", "lea rbx, [rbp+0x240] (OwnedKeyItemIDs)"),
    ("WriteToSaveData", 0x144E35F5A, "498d95c8000000", "lea rdx, [r13+0xc8] (soul OwnedKeyItemIDs)"),
    ("WriteToSaveData", 0x144E35F61, "e87a433ffc", "call 0x14122a2e0 (TArray copy)"),
    ("WriteToSaveData", 0x144E35F73, "498b8de8000000", "mov rcx, qword ptr [r13+0xe8] (KeyItemsReturnedThisWin)"),
    ("WriteToSaveData", 0x144E35F7C, "496385f0000000", "movsxd rax, dword ptr [r13+0xf0]"),
    ("WriteToSaveData", 0x144E35FA5, "483901", "cmp qword ptr [rcx], rax (FName equality)"),
    ("WriteToSaveData", 0x144E36047, "e8ef049a01", "call 0x1467d653b (memmove run compaction)"),
    ("WriteToSaveData", 0x144E36076, "44897808", "mov dword ptr [rax+8], r15d (new owned count)"),
    ("WriteToSaveData", 0x144E36086, "488dbd50020000", "lea rdi, [rbp+0x250] (EverAcquiredKeyItemIDs)"),
    ("WriteToSaveData", 0x144E3608D, "483bf8", "cmp rdi, rax (self-copy guard)"),
    ("WriteToSaveData", 0x144E360DA, "e8417432fc", "call 0x14115d520 (array allocate)"),
    ("WriteToSaveData", 0x144E360F5, "498d9508010000", "lea rdx, [r13+0x108] (PendingNextRoundSoulIDs)"),
    ("WriteToSaveData", 0x144E36103, "e8d8413ffc", "call 0x14122a2e0 (TArray copy)"),
    ("WriteToSaveData", 0x144E36108, "498d9518010000", "lea rdx, [r13+0x118] (RecentAcquiredSoulIDs)"),
    ("WriteToSaveData", 0x144E36116, "e8c5413ffc", "call 0x14122a2e0 (TArray copy)"),

    # ReadFromSaveData (0x144e31ec0)
    ("ReadFromSaveData", 0x144E320F7, "4c8d98f0010000", "lea r11, [rax+0x1f0] (save acquired map)"),
    ("ReadFromSaveData", 0x144E32282, "48833c8800", "cmp qword ptr [rax+rcx*4], 0 (key zero skip)"),
    ("ReadFromSaveData", 0x144E3228D, "837a0800", "cmp dword ptr [rdx+8], 0 (value <=0 skip)"),
    ("ReadFromSaveData", 0x144E32295, "7e09", "jle 0x144e322a0 (skip non-positive)"),
    ("ReadFromSaveData", 0x144E3229B, "e8107c9cfc", "call 0x1417f9eb0 (insert acquired soul count)"),
    ("ReadFromSaveData", 0x144E322BF, "498b9f40020000", "mov rbx, qword ptr [r15+0x240] (OwnedKeyItemIDs)"),
    ("ReadFromSaveData", 0x144E322F8, "498b9f50020000", "mov rbx, qword ptr [r15+0x250] (EverAcquired)"),
    ("ReadFromSaveData", 0x144E32332, "498b9f60020000", "mov rbx, qword ptr [r15+0x260] (PendingNextRound)"),
    ("ReadFromSaveData", 0x144E32392, "498b9f70020000", "mov rbx, qword ptr [r15+0x270] (RecentAcquired)"),
    ("ReadFromSaveData", 0x144E323B0, "488b33", "mov rsi, qword ptr [rbx] (recent entry)"),
    ("ReadFromSaveData", 0x144E323B3, "4885f6", "test rsi, rsi (zero FName skip)"),
    ("ReadFromSaveData", 0x144E323E4, "83c6fb", "add esi, -5 (cap at 5)"),
    ("ReadFromSaveData", 0x144E323FB, "e83b419a01", "call 0x1467d653b (memmove trailing 5)"),
    ("ReadFromSaveData", 0x144E32400, "297708", "sub dword ptr [rdi+8], esi (trim recent count by dropped esi)"),
    ("ReadFromSaveData", 0x144E32427, "498bcd", "mov rcx, r13 (soul)"),
    ("ReadFromSaveData", 0x144E3242A, "e89185ffff", "call 0x144e2a9c0 (reset search assignment container)"),

    # GetSearchAssignments (0x144e2de00)
    ("GetSearchAssignments", 0x144E2DE28, "448b8148010000", "mov r8d, dword ptr [rcx+0x148] (count)"),
    ("GetSearchAssignments", 0x144E2DE2F, "442b8174010000", "sub r8d, dword ptr [rcx+0x174]"),
    ("GetSearchAssignments", 0x144E2DE36, "0f8828020000", "js 0x144e2e064 (sanity guard)"),
    ("GetSearchAssignments", 0x144E2DE67, "4c8da640010000", "lea r12, [rsi+0x140] (search assignment container)"),
    ("GetSearchAssignments", 0x144E2E017, "0fb606", "movzx eax, byte ptr [rsi] (slot)"),
    ("GetSearchAssignments", 0x144E2E020, "488b4604", "mov rax, qword ptr [rsi+4] (SoulID)"),
    ("GetSearchAssignments", 0x144E2E024, "48894304", "mov qword ptr [rbx+4], rax (output stride 0x0c)"),

    # ConvertSearchAssignments (0x144e2cc20)
    ("ConvertSearchAssignments", 0x144E2CC47, "e81438eeff", "call 0x144d10460 (enum getter)"),
    ("ConvertSearchAssignments", 0x144E2CC4C, "488b1f", "mov rbx, qword ptr [rdi] (input data)"),
    ("ConvertSearchAssignments", 0x144E2CC56, "488d1449", "lea rdx, [rcx+rcx*2] (stride 3 dwords = 0xc)"),
    ("ConvertSearchAssignments", 0x144E2CC5A, "4c8d3c93", "lea r15, [rbx+rdx*4] (input end)"),
    ("ConvertSearchAssignments", 0x144E2CC6A, "0f8494000000", "je 0x144e2cd04 (null enum skip)"),
    ("ConvertSearchAssignments", 0x144E2CC70, "803b00", "cmp byte ptr [rbx], 0 (slot zero skip)"),
    ("ConvertSearchAssignments", 0x144E2CC73, "0f848b000000", "je 0x144e2cd04"),
    ("ConvertSearchAssignments", 0x144E2CC79, "48837b0400", "cmp qword ptr [rbx+4], 0 (SoulID zero skip)"),
    ("ConvertSearchAssignments", 0x144E2CC7E, "0f8480000000", "je 0x144e2cd04"),
    ("ConvertSearchAssignments", 0x144E2CCBA, "440fb603", "movzx r8d, byte ptr [rbx] (slot byte)"),
    ("ConvertSearchAssignments", 0x144E2CCCB, "83780800", "cmp dword ptr [rax+8], 0 (empty lookup string)"),
    ("ConvertSearchAssignments", 0x144E2CCD1, "488b10", "mov rdx, qword ptr [rax] (enum string)"),
    ("ConvertSearchAssignments", 0x144E2CCD6, "488d15435daf01", "lea rdx, [rip+...] -> NAME_None string"),
    ("ConvertSearchAssignments", 0x144E2CCFC, "488b4304", "mov rax, qword ptr [rbx+4] (SoulID)"),
    ("ConvertSearchAssignments", 0x144E2CD00, "48894708", "mov qword ptr [rdi+8], rax (out stride 0x10)"),

    # SaveProfile (0x144e06510)
    ("SaveProfile", 0x144E06799, "c7402813000000", "mov dword ptr [rax+0x28], 0x13 (SaveDataVersion=19)"),
    ("SaveProfile", 0x144E067A0, "e8cb500000", "call 0x144e0b870 (get soul subsystem)"),
    ("SaveProfile", 0x144E067B4, "e8d7f60200", "call 0x144e35e90 (WriteToSaveData)"),
    ("SaveProfile", 0x144E067BF, "ff9070010000", "call qword ptr [rax+0x170]"),
    ("SaveProfile", 0x144E067CD, "e82e32fbff", "call 0x144db9a00 (resolve SearchModeSubsystem)"),
    ("SaveProfile", 0x144E067E7, "ffd2", "call rdx (virtual +0x2e8)"),
    ("SaveProfile", 0x144E067E9, "84c0", "test al, al"),
    ("SaveProfile", 0x144E067EB, "7428", "je 0x144e06815 (skip snapshot)"),
    ("SaveProfile", 0x144E067ED, "4038afc8000000", "cmp byte ptr [rdi+0xc8], bpl"),
    ("SaveProfile", 0x144E067F4, "751f", "jne 0x144e06815"),
    ("SaveProfile", 0x144E067F6, "4038ab1c040000", "cmp byte ptr [rbx+0x41c], bpl"),
    ("SaveProfile", 0x144E067FD, "7516", "jne 0x144e06815"),
    ("SaveProfile", 0x144E06809, "4881c280020000", "add rdx, 0x280 (SearchState)"),
    ("SaveProfile", 0x144E06810, "e8aba60100", "call 0x144e20ec0 (SnapshotStateToSave)"),

    # CanResumeFromSave (0x144e181a0)
    ("CanResumeFromSave", 0x144E181A4, "e8f7200000", "call 0x144e1a2a0 (get save owner)"),
    ("CanResumeFromSave", 0x144E181AE, "488b80d8030000", "mov rax, qword ptr [rax+0x3d8] (save)"),
    ("CanResumeFromSave", 0x144E181BA, "83782807", "cmp dword ptr [rax+0x28], 7 (min save version)"),
    ("CanResumeFromSave", 0x144E181BE, "7c10", "jl 0x144e181d0 (false)"),
    ("CanResumeFromSave", 0x144E181C0, "80b88002000000", "cmp byte ptr [rax+0x280], 0 (bInProgress)"),
    ("CanResumeFromSave", 0x144E181C7, "7407", "je 0x144e181d0 (false)"),
    ("CanResumeFromSave", 0x144E181C9, "b001", "mov al, 1"),

    # ResumeFromSave (0x144e1e040)
    ("ResumeFromSave", 0x144E1E070, "83782807", "cmp dword ptr [rax+0x28], 7"),
    ("ResumeFromSave", 0x144E1E07A, "80b88002000000", "cmp byte ptr [rax+0x280], 0 (bInProgress)"),
    ("ResumeFromSave", 0x144E1E08D, "ff90e8020000", "call qword ptr [rax+0x2e8] (pre-gate must be 0)"),
    ("ResumeFromSave", 0x144E1E095, "0f85e8030000", "jne 0x144e1e483 (return false)"),
    ("ResumeFromSave", 0x144E1E213, "e8f8b8f2ff", "call 0x144d49b10 (get alcohol subsystem)"),
    ("ResumeFromSave", 0x144E1E22B, "66c787f00100000101", "mov word ptr [rdi+0x1f0], 0x101"),
    ("ResumeFromSave", 0x144E1E246, "c687f201000001", "mov byte ptr [rdi+0x1f2], 1"),
    ("ResumeFromSave", 0x144E1E302, "e8e91d0000", "call 0x144e200f0 (Start)"),
    ("ResumeFromSave", 0x144E1E30D, "4088b7f1010000", "mov byte ptr [rdi+0x1f1], 0"),
    ("ResumeFromSave", 0x144E1E314, "ff90e8020000", "call qword ptr [rax+0x2e8] (post-Start must be non-zero)"),
    ("ResumeFromSave", 0x144E1E31C, "7568", "jne 0x144e1e386 (success path)"),
    ("ResumeFromSave", 0x144E1E31E, "44896774", "mov dword ptr [rdi+0x74], r12d (rollback max)"),
    ("ResumeFromSave", 0x144E1E322, "895f78", "mov dword ptr [rdi+0x78], ebx (rollback remaining)"),
    ("ResumeFromSave", 0x144E1E32C, "4088b7f0010000", "mov byte ptr [rdi+0x1f0], 0"),
    ("ResumeFromSave", 0x144E1E386, "0fb6452f", "movzx eax, byte ptr [rbp+0x2f] (saved bFamRoomDocumentsRead)"),
    ("ResumeFromSave", 0x144E1E38A, "888711020000", "mov byte ptr [rdi+0x211], al (restore bFamRoomDocumentsRead)"),
    ("ResumeFromSave", 0x144E1E390, "0fb64530", "movzx eax, byte ptr [rbp+0x30] (saved bBarDrinkUsed)"),
    ("ResumeFromSave", 0x144E1E394, "888712020000", "mov byte ptr [rdi+0x212], al (restore bBarDrinkUsed)"),
    ("ResumeFromSave", 0x144E1E465, "c687f201000000", "mov byte ptr [rdi+0x1f2], 0"),
    ("ResumeFromSave", 0x144E1E46E, "41c6871c04000000", "mov byte ptr [r15+0x41c], 0"),
    ("ResumeFromSave", 0x144E1E476, "41c687b701000000", "mov byte ptr [r15+0x1b7], 0"),

    # FilterSavedAssignments (0x144e2b930)
    ("FilterSavedAssignments", 0x144E2B96C, "40383a", "cmp byte ptr [rdx], dil (SearchState.bInProgress)"),
    ("FilterSavedAssignments", 0x144E2B96F, "0f84dc010000", "je 0x144e2bb51 (return empty)"),
    ("FilterSavedAssignments", 0x144E2B981, "e8da4aeeff", "call 0x144d10460 (enum getter)"),
    ("FilterSavedAssignments", 0x144E2B986, "488b7318", "mov rsi, qword ptr [rbx+0x18] (SoulAssignments data)"),
    ("FilterSavedAssignments", 0x144E2B98D, "4c636b20", "movsxd r13, dword ptr [rbx+0x20] (count)"),
    ("FilterSavedAssignments", 0x144E2B991, "49c1e504", "shl r13, 4 (stride 0x10)"),
    ("FilterSavedAssignments", 0x144E2B9D8, "e8c36c4efc", "call 0x1413126a0 (FName to string)"),
    ("FilterSavedAssignments", 0x144E2B9E6, "e8b5ae5efc", "call 0x1414168a0 (enum string to index)"),
    ("FilterSavedAssignments", 0x144E2BA0F, "488d4701", "lea rax, [rdi+1]"),
    ("FilterSavedAssignments", 0x144E2BA13, "4883f801", "cmp rax, 1"),
    ("FilterSavedAssignments", 0x144E2BA17, "0f86e0000000", "jbe 0x144e2bafd (index -1/0 skip)"),
    ("FilterSavedAssignments", 0x144E2BA23, "e848e05efc", "call 0x141419a70 (enum index validity)"),
    ("FilterSavedAssignments", 0x144E2BA7D, "488b4608", "mov rax, qword ptr [rsi+8] (SoulID)"),
    ("FilterSavedAssignments", 0x144E2BA81, "4885c0", "test rax, rax"),
    ("FilterSavedAssignments", 0x144E2BA84, "7477", "je 0x144e2bafd (zero SoulID skip)"),
    ("FilterSavedAssignments", 0x144E2BA99, "ffd0", "call rax (0x144e2a6b0 soul lookup callback)"),
    ("FilterSavedAssignments", 0x144E2BA9B, "84c0", "test al, al"),
    ("FilterSavedAssignments", 0x144E2BADE, "40883b", "mov byte ptr [rbx], dil (out slot)"),
    ("FilterSavedAssignments", 0x144E2BAF0, "48894304", "mov qword ptr [rbx+4], rax (out SoulID)"),
    ("FilterSavedAssignments", 0x144E2BAF8, "e81384feff", "call 0x144e13f10 (insert slot into dedup set after acceptance; first accepted wins)"),
    ("FilterSavedAssignments", 0x144E2BAFD, "4883c610", "add rsi, 0x10 (saved stride 0x10)"),

    # ApplySavedAssignments (0x144e357c0)
    ("ApplySavedAssignments", 0x144E357F9, "e83261ffff", "call 0x144e2b930 (filter saved assignments)"),
    ("ApplySavedAssignments", 0x144E35861, "4d8dae40010000", "lea r13, [r14+0x140] (soul search assignments)"),
    ("ApplySavedAssignments", 0x144E3587B, "e8904de3ff", "call 0x144c6a610 (reset container)"),
    ("ApplySavedAssignments", 0x144E3593A, "e81125ffff", "call 0x144e27e50 (insert assignment)"),
    ("ApplySavedAssignments", 0x144E35961, "e83a44ffff", "call 0x144e29da0 (refresh soul lookup cache)"),
    ("ApplySavedAssignments", 0x144E35970, "e86b26e3ff", "call 0x144c67fe0 (lookup soul at +0x320)"),
    ("ApplySavedAssignments", 0x144E359CE, "e8adb5ffff", "call 0x144e30f80 (downstream cache callback)"),
    ("ApplySavedAssignments", 0x144E359DE, "e85de0ffff", "call 0x144e33a40 (downstream cache callback)"),

    # RestoreSearchOwner (0x144e175b0)
    ("RestoreSearchOwner", 0x144E17695, "4438b3f0010000", "cmp byte ptr [rbx+0x1f0], r14b (owner in search)"),
    ("RestoreSearchOwner", 0x144E1769C, "742a", "je 0x144e176c8 (else 0x144e2e4e0)"),
    ("RestoreSearchOwner", 0x144E176AB, "488b90d8030000", "mov rdx, qword ptr [rax+0x3d8] (save)"),
    ("RestoreSearchOwner", 0x144E176B7, "4881c280020000", "add rdx, 0x280 (SearchState)"),
    ("RestoreSearchOwner", 0x144E176C1, "e8fae00100", "call 0x144e357c0 (apply saved SoulAssignments)"),
    ("RestoreSearchOwner", 0x144E176CF, "e80c6e0100", "call 0x144e2e4e0 (non-saved branch)"),
    ("RestoreSearchOwner", 0x144E176F2, "4438b3f0010000", "cmp byte ptr [rbx+0x1f0], r14b"),
    ("RestoreSearchOwner", 0x144E176FB, "4438b3c8000000", "cmp byte ptr [rbx+0xc8], r14b"),
    ("RestoreSearchOwner", 0x144E17714, "e8e7edfeff", "call 0x144e06500 (SaveProfile helper)"),

    # RestoreRabbitAssignments (0x144e16ae0)
    ("RestoreRabbitAssignments", 0x144E16B09, "488b9900020000", "mov rbx, qword ptr [rcx+0x200] (runtime rabbit array)"),
    ("RestoreRabbitAssignments", 0x144E16B18, "4863b908020000", "movsxd rdi, dword ptr [rcx+0x208] (count)"),
    ("RestoreRabbitAssignments", 0x144E16BA0, "4188bdf3010000", "mov byte ptr [r13+0x1f3], dil (clear rabbit spot slot)"),
    ("RestoreRabbitAssignments", 0x144E16BA7, "4188bdfc010000", "mov byte ptr [r13+0x1fc], dil (clear bRabbitFound)"),
    ("RestoreRabbitAssignments", 0x144E16BAE, "e8bdcefeff", "call 0x144e03a70 (outer auxiliary object getter)"),
    ("RestoreRabbitAssignments", 0x144E16BC5, "4138bdc8000000", "cmp byte ptr [r13+0xc8], dil (runtime gate)"),
    ("RestoreRabbitAssignments", 0x144E16BE6, "410f2fb4240c020000", "comiss xmm6, dword ptr [r12+0x20c] (aux float gate)"),
    ("RestoreRabbitAssignments", 0x144E16BEF, "0f83f9070000", "jae 0x144e173ee (skip unless aux float > 0)"),
    ("RestoreRabbitAssignments", 0x144E16BF5, "4138bdf0010000", "cmp byte ptr [r13+0x1f0], dil (in-search gate)"),
    ("RestoreRabbitAssignments", 0x144E16BFC, "0f8461020000", "je 0x144e16e63 (other restore path)"),
    ("RestoreRabbitAssignments", 0x144E16C1B, "e84098efff", "call 0x144d10460 (enum getter)"),
    ("RestoreRabbitAssignments", 0x144E16C20, "837e280e", "cmp dword ptr [rsi+0x28], 0xe (version gate)"),
    ("RestoreRabbitAssignments", 0x144E16C27, "0f8c85000000", "jl 0x144e16cb2 (legacy single-entry path)"),
    ("RestoreRabbitAssignments", 0x144E16C2D, "39bec0020000", "cmp dword ptr [rsi+0x2c0], edi (RabbitAssignments count)"),
    ("RestoreRabbitAssignments", 0x144E16C35, "4839bea8020000", "cmp qword ptr [rsi+0x2a8], rdi (RabbitSpotName)"),
    ("RestoreRabbitAssignments", 0x144E16C3C, "7574", "jne 0x144e16cb2 (v>=14, count==0, legacy spot -> legacy path)"),
    ("RestoreRabbitAssignments", 0x144E16C48, "488bb6b8020000", "mov rsi, qword ptr [rsi+0x2b8] (RabbitAssignments data)"),
    ("RestoreRabbitAssignments", 0x144E16CB2, "33c0", "xor eax, eax (legacy path)"),
    ("RestoreRabbitAssignments", 0x144E16CBF, "483986a8020000", "cmp qword ptr [rsi+0x2a8], 0 (legacy RabbitSpotName)"),
    ("RestoreRabbitAssignments", 0x144E16CC6, "745c", "je 0x144e16d24 (no legacy entry)"),
    ("RestoreRabbitAssignments", 0x144E16CFB, "488b86a8020000", "mov rax, qword ptr [rsi+0x2a8] (legacy SpotName)"),
    ("RestoreRabbitAssignments", 0x144E16D05, "488b05fc96ce03", "mov rax, qword ptr [rip+...] -> global FName at 0x148b00408"),
    ("RestoreRabbitAssignments", 0x144E16D0C, "48894308", "mov qword ptr [rbx+8], rax (legacy MemoID)"),
    ("RestoreRabbitAssignments", 0x144E16D10, "0fb686b0020000", "movzx eax, byte ptr [rsi+0x2b0] (legacy bRabbitFound)"),
    ("RestoreRabbitAssignments", 0x144E16D17, "884310", "mov byte ptr [rbx+0x10], al"),
    ("RestoreRabbitAssignments", 0x144E16D57, "e844b94ffc", "call 0x1413126a0 (FName to string)"),
    ("RestoreRabbitAssignments", 0x144E16D65, "e836fb5ffc", "call 0x1414168a0 (enum string to index)"),
    ("RestoreRabbitAssignments", 0x144E16D81, "e8ea2c60fc", "call 0x141419a70 (enum validity)"),
    ("RestoreRabbitAssignments", 0x144E16D88, "0f84a8000000", "je 0x144e16e36 (skip invalid)"),
    ("RestoreRabbitAssignments", 0x144E16D91, "0f849f000000", "je 0x144e16e36 (skip slot 0)"),
    ("RestoreRabbitAssignments", 0x144E16DD0, "488d150962b202", "lea rdx, [rip+...] -> 0x14793cfe0 UTF-16 'Resume'"),
    ("RestoreRabbitAssignments", 0x144E16DEA, "e831d94efc", "call 0x141304720 (wide string to FName)"),
    ("RestoreRabbitAssignments", 0x144E16DE7, "88461c", "mov byte ptr [rsi+0x1c], al (runtime bFound)"),
    ("RestoreRabbitAssignments", 0x144E16DEF, "807e1c00", "cmp byte ptr [rsi+0x1c], 0 (bFound check)"),
    ("RestoreRabbitAssignments", 0x144E16DF7, "4889460c", "mov qword ptr [rsi+0xc], rax (runtime extra FName 'Resume')"),
    ("RestoreRabbitAssignments", 0x144E16DFB, "7539", "jne 0x144e16e36 (found entries need no MemoID check)"),
    ("RestoreRabbitAssignments", 0x144E16DFD, "48837e0400", "cmp qword ptr [rsi+4], 0 (unfound entry MemoID zero)"),
    ("RestoreRabbitAssignments", 0x144E16E02, "7432", "je 0x144e16e36 (zero MemoID unfound kept; jump to loop tail)"),
    ("RestoreRabbitAssignments", 0x144E16E0B, "e8a04fffff", "call 0x144e0bdb0 (MemoID lookup predicate for unfound)"),
    ("RestoreRabbitAssignments", 0x144E16E10, "84c0", "test al, al (MemoID lookup true?)"),
    ("RestoreRabbitAssignments", 0x144E16E12, "7422", "je 0x144e16e36 (lookup false keeps entry; jump to loop tail)"),
    ("RestoreRabbitAssignments", 0x144E16E14, "ff4f08", "dec dword ptr [rdi+8] (rollback invalid unfound)"),
    ("RestoreRabbitAssignments", 0x144E16E36, "4883c314", "add rbx, 0x14 (saved rabbit stride 0x14)"),
    ("RestoreRabbitAssignments", 0x144E16E3D, "0f850dffffff", "jne 0x144e16d50 (loop over saved/legacy entries)"),

    # EnumTableGetter (0x144d10460)
    ("EnumTableGetter", 0x144D10460, "4883ec28", "sub rsp, 0x28"),
    ("EnumTableGetter", 0x144D10464, "488b0585d6de03", "mov rax, qword ptr [rip+...] -> 0x148afdaf0 singleton"),
    ("EnumTableGetter", 0x144D1047A, "4c8d05b779bc02", "lea r8, [rip+...] -> 0x1478d7e38 UTF-16 enum name"),
    ("EnumTableGetter", 0x144D10481, "488d0db84effff", "lea rcx, [rip-...] -> 0x144d05340 enum class"),
    ("EnumTableGetter", 0x144D10488, "e843b97bfc", "call 0x1414cbdd0 (static enum constructor)"),
    ("EnumTableGetter", 0x144D1048D, "4889055cd6de03", "mov qword ptr [rip+...], rax -> 0x148afdaf0"),
    ("EnumTableGetter", 0x144D10494, "4883c428", "add rsp, 0x28"),
    ("EnumTableGetter", 0x144D10498, "c3", "ret"),

    # EnumLookupName (0x141415bd0)
    ("EnumLookupName", 0x141415BD6, "48634150", "movsxd rax, dword ptr [rcx+0x50] (enum value count)"),
    ("EnumLookupName", 0x141415BE7, "4c8b4948", "mov r9, qword ptr [rcx+0x48] (enum value array)"),
    ("EnumLookupName", 0x141415BEB, "4c8bd0", "mov r10, rax"),
    ("EnumLookupName", 0x141415BF5, "4d391cc1", "cmp qword ptr [r9+rax*8], r11 (byte slot match)"),
]

# Direct call xrefs (call rel32) verified by scanning .text. Keys are targets.
XREF_TARGETS = {
    "SnapshotStateToSave": 0x144E20EC0,
    "WriteToSaveData": 0x144E35E90,
    "ReadFromSaveData": 0x144E31EC0,
    "GetSearchAssignments": 0x144E2DE00,
    "ConvertSearchAssignments": 0x144E2CC20,
    "SaveProfile": 0x144E06510,
    "CanResumeFromSave": 0x144E181A0,
    "ResumeFromSave": 0x144E1E040,
    "FilterSavedAssignments": 0x144E2B930,
    "ApplySavedAssignments": 0x144E357C0,
    "RestoreSearchOwner": 0x144E175B0,
    "RestoreRabbitAssignments": 0x144E16AE0,
}


class Probe:
    def __init__(self, data: bytes, pe: pefile.PE, exe_path: Path):
        self.data = data
        self.pe = pe
        self.exe_path = exe_path
        self.base = int(pe.OPTIONAL_HEADER.ImageBase)
        self.sections = []
        for section in pe.sections:
            self.sections.append(
                {
                    "name": section.Name.rstrip(b"\0").decode("ascii", "replace"),
                    "virtual_address": f"0x{section.VirtualAddress:x}",
                    "virtual_size": f"0x{section.Misc_VirtualSize:x}",
                    "raw_pointer": f"0x{section.PointerToRawData:x}",
                    "raw_size": f"0x{section.SizeOfRawData:x}",
                    "_va": section.VirtualAddress,
                    "_vsize": section.Misc_VirtualSize,
                    "_raw": section.PointerToRawData,
                    "_rawsize": section.SizeOfRawData,
                }
            )
        self._pdata = self._load_pdata()

    def rva_to_offset(self, rva: int) -> int:
        for section in self.sections:
            start = section["_va"]
            end = start + max(section["_vsize"], section["_rawsize"])
            if start <= rva < end:
                delta = rva - start
                if delta >= section["_rawsize"]:
                    raise ValueError(f"RVA 0x{rva:x} has no raw bytes")
                return section["_raw"] + delta
        raise ValueError(f"RVA 0x{rva:x} outside sections")

    def va_to_offset(self, va: int) -> int:
        rva = va - self.base
        if rva < 0:
            raise ValueError(f"VA 0x{va:x} below image base")
        return self.rva_to_offset(rva)

    def read_bytes(self, va: int, size: int) -> bytes:
        off = self.va_to_offset(va)
        return self.data[off : off + size]

    def read_u16(self, va: int) -> int:
        return struct.unpack_from("<H", self.data, self.va_to_offset(va))[0]

    def read_u32(self, va: int) -> int:
        return struct.unpack_from("<I", self.data, self.va_to_offset(va))[0]

    def read_u64(self, va: int) -> int:
        return struct.unpack_from("<Q", self.data, self.va_to_offset(va))[0]

    def read_cstring(self, va: int, limit: int = 256) -> str:
        off = self.va_to_offset(va)
        raw = self.data[off : off + limit]
        end = raw.find(b"\0")
        if end >= 0:
            raw = raw[:end]
        return raw.decode("ascii", "replace")

    def _load_pdata(self) -> List[Tuple[int, int, int]]:
        pdir = self.pe.OPTIONAL_HEADER.DATA_DIRECTORY[3]
        off = self.rva_to_offset(pdir.VirtualAddress)
        count = pdir.Size // 12
        entries = []
        for i in range(count):
            begin, end, unwind = struct.unpack_from("<III", self.data, off + i * 12)
            entries.append((begin, end, unwind))
        entries.sort()
        return entries

    def pdata_chunk(self, va: int) -> Optional[Tuple[int, int]]:
        rva = va - self.base
        begins = [entry[0] for entry in self._pdata]
        idx = bisect.bisect_right(begins, rva) - 1
        if idx < 0:
            return None
        begin, end, _unwind = self._pdata[idx]
        if begin <= rva < end:
            return self.base + begin, self.base + end
        return None

    def pdata_merged(self, va: int) -> Optional[Tuple[int, int]]:
        chunk = self.pdata_chunk(va)
        if chunk is None:
            return None
        begin_va, end_va = chunk
        begin_rva, end_rva = begin_va - self.base, end_va - self.base
        idx = bisect.bisect_right([e[0] for e in self._pdata], begin_rva) - 1
        start_idx = idx
        while start_idx > 0 and self._pdata[start_idx - 1][1] == self._pdata[start_idx][0]:
            start_idx -= 1
        end_idx = idx
        while end_idx + 1 < len(self._pdata) and self._pdata[end_idx + 1][0] == self._pdata[end_idx][1]:
            end_idx += 1
        return self.base + self._pdata[start_idx][0], self.base + self._pdata[end_idx][1]

    def parse_descriptors(self, array_va: int, count: int) -> List[dict]:
        entries = []
        for index in range(count):
            desc_va = self.read_u64(array_va + 8 * index)
            name_va = self.read_u64(desc_va)
            entries.append(
                {
                    "index": index,
                    "descriptor_va": f"0x{desc_va:x}",
                    "name": self.read_cstring(name_va),
                    "flags_word": self.read_u16(desc_va + 0x30),
                    "offset_field": self.read_u16(desc_va + 0x32),
                    "struct_size_field": self.read_u16(desc_va + 0x34),
                    "type_word": self.read_u16(desc_va + 0x36),
                    "tag_qword": f"0x{self.read_u64(desc_va + 0x18):x}",
                    "aux_qword": f"0x{self.read_u64(desc_va + 0x38):x}",
                }
            )
        return entries

    def scan_direct_calls(self, targets: Dict[str, int]) -> Dict[str, List[str]]:
        text = next(section for section in self.sections if section["name"] == ".text")
        start = text["_raw"]
        end = start + text["_rawsize"]
        buf = self.data[start:end]
        wanted = {va: name for name, va in targets.items()}
        found: Dict[str, List[int]] = {name: [] for name in targets}
        pos = 0
        size = len(buf)
        while True:
            i = buf.find(b"\xe8", pos)
            if i < 0 or i + 5 > size:
                break
            rel = struct.unpack_from("<i", buf, i + 1)[0]
            va = self.base + text["_va"] + i
            target = va + 5 + rel
            name = wanted.get(target)
            if name is not None:
                found[name].append(va)
            pos = i + 1
        result: Dict[str, List[str]] = {}
        for name, callers in found.items():
            result[name] = [f"0x{caller:x}" for caller in sorted(callers)]
        return result


def build_report(exe_path: Path) -> dict:
    errors: List[str] = []
    data = exe_path.read_bytes()
    digest = hashlib.sha256(data).hexdigest()
    if len(data) != EXPECTED_SIZE:
        errors.append(f"size mismatch: got {len(data)}, expected {EXPECTED_SIZE}")
    if digest != EXPECTED_SHA256:
        errors.append(f"sha256 mismatch: got {digest}, expected {EXPECTED_SHA256}")

    pe = pefile.PE(data=data, fast_load=True)
    probe = Probe(data, pe, exe_path)
    image_base = probe.base
    if image_base != 0x140000000:
        errors.append(f"image base mismatch: got 0x{image_base:x}")

    sections = {section["name"]: {k: v for k, v in section.items() if not k.startswith("_")} for section in probe.sections}

    # Descriptor arrays
    search_entries = probe.parse_descriptors(SEARCH_STATE_ARRAY_VA, SEARCH_STATE_ENTRY_COUNT)
    save_entries = probe.parse_descriptors(SAVE_GAME_ARRAY_VA, SAVE_GAME_ENTRY_COUNT)
    actual_search_names = [entry["name"] for entry in search_entries]
    if actual_search_names != SEARCH_STATE_DESCRIPTOR_NAMES:
        errors.append(f"BCS_SearchSaveState descriptor names mismatch: {actual_search_names}")

    search_fields = []
    for index, offset, source, expected_offset_field in SEARCH_STATE_FIELDS:
        entry = search_entries[index]
        ok = entry["offset_field"] == expected_offset_field
        if not ok:
            errors.append(
                f"BCS_SearchSaveState field {entry['name']}[{index}] offset_field=0x{entry['offset_field']:x}, expected 0x{expected_offset_field:x}"
            )
        search_fields.append(
            {
                "name": entry["name"],
                "descriptor_index": index,
                "offset": f"0x{offset:x}",
                "descriptor_offset_field": entry["offset_field"],
                "offset_source": source,
                "ok": ok,
            }
        )
    search_struct_size = search_entries[0]["struct_size_field"]
    if search_struct_size != 0x50:
        errors.append(f"BCS_SearchSaveState struct size field 0x{search_struct_size:x}, expected 0x50")
    # Check the bool entries' padding/struct size fields agree with 0x50.
    for index in (0, 1, 9, 12, 13):
        if search_entries[index]["struct_size_field"] != 0x50:
            errors.append(f"SearchSaveState bool entry {index} struct_size_field != 0x50")
    # Check inner/array pair names and offsets for duplicate entries.
    if search_entries[6]["name"] != "SoulAssignments" or search_entries[7]["name"] != "SoulAssignments":
        errors.append("SoulAssignments descriptor pair mismatch")
    if search_entries[10]["name"] != "RabbitAssignments" or search_entries[11]["name"] != "RabbitAssignments":
        errors.append("RabbitAssignments descriptor pair mismatch")
    if search_entries[7]["offset_field"] != 0x18 or search_entries[11]["offset_field"] != 0x38:
        errors.append("SearchSaveState array descriptor offsets mismatch")
    for index in (6, 10):
        if search_entries[index]["offset_field"] != 0:
            errors.append(f"SearchSaveState inner descriptor {index} offset_field != 0")

    save_key_fields = []
    for index, expected_name, expected_offset in SAVE_GAME_KEY_FIELDS:
        entry = save_entries[index]
        ok = entry["name"] == expected_name and entry["offset_field"] == expected_offset
        if not ok:
            errors.append(
                f"BCS_SaveGame entry {index}: got {entry['name']}@0x{entry['offset_field']:x}, "
                f"expected {expected_name}@0x{expected_offset:x}"
            )
        save_key_fields.append(
            {
                "name": entry["name"],
                "descriptor_index": index,
                "offset": f"0x{expected_offset:x}",
                "descriptor_offset_field": entry["offset_field"],
                "ok": ok,
            }
        )
    save_struct_size = save_entries[6]["struct_size_field"]
    if save_struct_size != 0x2D0:
        errors.append(f"BCS_SaveGame struct size field 0x{save_struct_size:x}, expected 0x2d0")

    # Enum name UTF-16LE.
    enum_raw = probe.read_bytes(ENUM_NAME_VA, 128)
    enum_units = []
    for i in range(0, len(enum_raw) - 1, 2):
        code = struct.unpack_from("<H", enum_raw, i)[0]
        if code == 0:
            break
        enum_units.append(code)
    enum_name = "".join(chr(code) for code in enum_units)
    if enum_name != "EBCS_SearchModeInteractPointID":
        errors.append(f"enum name mismatch: {enum_name!r}")

    def read_widez(va: int, limit: int = 128) -> str:
        raw = probe.read_bytes(va, limit)
        units = []
        for i in range(0, len(raw) - 1, 2):
            code = struct.unpack_from("<H", raw, i)[0]
            if code == 0:
                break
            units.append(code)
        return "".join(chr(code) for code in units)

    resume_label = read_widez(RESUME_LABEL_VA)
    if resume_label != "Resume":
        errors.append(f"resume label literal mismatch: {resume_label!r}")
    empty_fallback_units = struct.unpack_from("<4H", probe.read_bytes(EMPTY_NAME_LITERAL_VA, 8))
    if any(empty_fallback_units):
        errors.append(f"empty fallback literal at 0x{EMPTY_NAME_LITERAL_VA:x} is not empty: {empty_fallback_units}")
    # The legacy global MemoID FName lives in the uninitialized (.bss) tail of
    # .data, so it has no bytes in the on-disk image. Verify the section
    # placement and the RIP-relative target of mov rax,[rip+0x3ce96fc] instead.
    legacy_rva = LEGACY_GLOBAL_MEMO_FNAME_VA - probe.base
    legacy_section = None
    legacy_raw_backed = False
    for section in probe.sections:
        start = section["_va"]
        end = start + max(section["_vsize"], section["_rawsize"])
        if start <= legacy_rva < end:
            legacy_section = section["name"]
            legacy_raw_backed = (legacy_rva - start) < section["_rawsize"]
            break
    if legacy_section != ".data" or legacy_raw_backed:
        errors.append(
            f"legacy global FName at 0x{LEGACY_GLOBAL_MEMO_FNAME_VA:x} expected in uninitialized .data tail, "
            f"got section={legacy_section!r} raw_backed={legacy_raw_backed}"
        )
    legacy_load_target = 0x144E16D0C + 0x03CE96FC
    if legacy_load_target != LEGACY_GLOBAL_MEMO_FNAME_VA:
        errors.append(f"legacy FName rip-relative target mismatch: 0x{legacy_load_target:x}")

    # Function ranges.
    functions = []
    checks_by_fn: Dict[str, List[dict]] = {}
    for function_name, _va, _end, _kind in FUNCTION_RANGES:
        checks_by_fn[function_name] = []

    for function_name, va, expected_end, range_kind in FUNCTION_RANGES:
        chunk = probe.pdata_chunk(va)
        merged = probe.pdata_merged(va)
        selected = chunk if range_kind == "chunk" else merged
        range_ok = selected is not None and selected[0] == va and selected[1] == expected_end
        if not range_ok:
            errors.append(
                f"{function_name} range ({range_kind}) mismatch: got {selected}, expected 0x{va:x}..0x{expected_end:x}"
            )
        functions.append(
            {
                "name": function_name,
                "va": f"0x{va:x}",
                "expected_end": f"0x{expected_end:x}",
                "range_kind": range_kind,
                "pdata_chunk": [f"0x{chunk[0]:x}", f"0x{chunk[1]:x}"] if chunk else None,
                "pdata_merged": [f"0x{merged[0]:x}", f"0x{merged[1]:x}"] if merged else None,
                "range_ok": range_ok,
            }
        )

    # Pinned instruction byte checks.
    check_count = 0
    failed_checks = 0
    for function_name, va, expected_hex, note in INSTRUCTION_CHECKS:
        expected = bytes.fromhex(expected_hex)
        actual = probe.read_bytes(va, len(expected))
        ok = actual == expected
        check_count += 1
        if not ok:
            failed_checks += 1
            errors.append(
                f"instruction check failed at 0x{va:x} ({function_name}: {note}): "
                f"got {actual.hex()}, expected {expected_hex}"
            )
        checks_by_fn[function_name].append(
            {
                "va": f"0x{va:x}",
                "bytes": expected_hex,
                "note": note,
                "ok": ok,
            }
        )
    for function in functions:
        function["checks"] = checks_by_fn.get(function["name"], [])
        function["checks_total"] = len(function["checks"])
        function["checks_ok"] = all(check["ok"] for check in function["checks"])

    # Direct call xrefs.
    xrefs = probe.scan_direct_calls(XREF_TARGETS)
    expected_xrefs = {
        "SnapshotStateToSave": ["0x144e06810", "0x144e0fdc3"],
        "WriteToSaveData": ["0x144d2ad90", "0x144e067b4", "0x144e13929"],
        "ReadFromSaveData": ["0x144d264d0", "0x144e11abb"],
        "GetSearchAssignments": ["0x144d20bd5", "0x144e1b545", "0x144e211c5"],
        "ConvertSearchAssignments": ["0x144e211d2"],
        "SaveProfile": ["0x144e094d3", "0x144e0de47", "0x144e0e063"],
        "CanResumeFromSave": ["0x144d1cd1e", "0x144d909fe"],
        "ResumeFromSave": ["0x144d2764e", "0x144d7365b"],
        "FilterSavedAssignments": ["0x144e357f9"],
        "ApplySavedAssignments": ["0x144e176c1"],
        "RestoreSearchOwner": ["0x144e15fd0", "0x144e164b1"],
        "RestoreRabbitAssignments": ["0x144e15fc2", "0x144e164a3"],
    }
    xrefs_ok = xrefs == expected_xrefs
    if not xrefs_ok:
        errors.append("direct call xref table differs from pinned expected callers")

    report = {
        "schema": SCHEMA,
        "executable": {
            "file_name": exe_path.name,
            "size": len(data),
            "sha256": digest,
            "expected_size": EXPECTED_SIZE,
            "expected_sha256": EXPECTED_SHA256,
            "image_base": f"0x{image_base:x}",
        },
        "pe_sections": {
            name: sections[name] for name in (".text", ".rdata", ".data", ".pdata") if name in sections
        },
        "descriptor_arrays": {
            "BCS_SearchSaveState": {
                "array_va": f"0x{SEARCH_STATE_ARRAY_VA:x}",
                "entry_count": SEARCH_STATE_ENTRY_COUNT,
                "struct_size": f"0x{search_struct_size:x}",
                "entries": search_entries,
                "fields": search_fields,
                "descriptor_names_ok": actual_search_names == SEARCH_STATE_DESCRIPTOR_NAMES,
                "ok": all(field["ok"] for field in search_fields) and search_struct_size == 0x50,
            },
            "BCS_SaveGame": {
                "array_va": f"0x{SAVE_GAME_ARRAY_VA:x}",
                "entry_count": SAVE_GAME_ENTRY_COUNT,
                "struct_size": f"0x{save_struct_size:x}",
                "entries": save_entries,
                "key_fields": save_key_fields,
                "ok": all(field["ok"] for field in save_key_fields) and save_struct_size == 0x2D0,
            },
        },
        "enum": {
            "name_va": f"0x{ENUM_NAME_VA:x}",
            "name": enum_name,
            "name_encoding": "UTF-16LE",
            "getter_va": f"0x{ENUM_GETTER_VA:x}",
            "singleton_va": "0x148afdaf0",
            "lookup_va": f"0x{ENUM_LOOKUP_VA:x}",
        },
        "literal_strings": {
            "resume_label": {
                "va": f"0x{RESUME_LABEL_VA:x}",
                "text": resume_label,
                "encoding": "UTF-16LE",
            },
            "empty_name_fallback": {
                "va": f"0x{EMPTY_NAME_LITERAL_VA:x}",
                "first_utf16_units": list(empty_fallback_units),
                "is_empty": not any(empty_fallback_units),
                "note": "FName conversion 0x141304720 writes zero qword when the wide string is empty (0x141304783..0x141304792).",
            },
            "legacy_global_memo_fname": {
                "va": f"0x{LEGACY_GLOBAL_MEMO_FNAME_VA:x}",
                "section": legacy_section,
                "raw_backed": legacy_raw_backed,
                "rip_load_at": "0x144e16d05",
                "rip_target": f"0x{legacy_load_target:x}",
                "note": "Opaque process-wide FName handle loaded by mov rax,[rip+0x3ce96fc] at 0x144e16d05 into the uninitialized .data tail; runtime-initialized, no bytes in the image.",
            },
        },
        "runtime_layout": {
            "search_save_state_size": "0x50",
            "save_game_size": "0x2d0",
            "searchstate_save_offset": "0x280",
            "soul_assignments_saved_stride": "0x10",
            "rabbit_assignments_saved_stride": "0x14",
            "search_assignment_runtime_stride": "0xc",
            "rabbit_assignment_runtime_stride": "0x20",
            "sparse_map_element_stride": "0x14",
            "recent_acquired_cap": 5,
            "min_resume_save_version": 7,
            "min_rabbit_assignments_version": 14,
        },
        "functions": functions,
        "xrefs": {"callers": xrefs, "expected_callers": expected_xrefs, "ok": xrefs_ok},
        "summary": {
            "functions_checked": len(functions),
            "instruction_checks": check_count,
            "instruction_checks_failed": failed_checks,
            "errors": errors,
            "ok": not errors,
        },
        "unresolved_outside_probe": [
            "outer restore gate 0x144e16bbd..0x144e16bfc: auxiliary object returned by 0x144e03a70 must be non-null with float +0x20c > 0.0, sm+0xc8 == 0, save owner+save non-null, sm+0x1f0 != 0; documented but not modeled beyond the helper gate",
            "the non-saved restore path at 0x144e16e63 when sm+0x1f0 == 0 is not modeled",
            "tail reset helper 0x144e2a9c0 resets soul+0x140 but also releases/updates other soul caches (e.g. +0x190, 0x144e319c0); only the +0x140 assignment reset is modeled; helpers 0x144e365b0/0x144e32490 and callbacks 0x144e30f80/0x144e33a40 are call-site verified only",
            "high-level names of wrappers 0x144e15ce0 and 0x144e16190 and of auxiliary getter 0x144e03a70 are not recovered",
            "ResumeFromSave side effects outside search-state gating (round counter at save-owner+0x26c, alcohol container updates, 0x144e1d560 notification call) are call-site verified but not modeled",
        ],
    }
    return report


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--exe",
        default=os.environ.get("DGPS4_ORIGINAL_EXE", DEFAULT_EXE),
        help="path to PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe",
    )
    parser.add_argument(
        "--out",
        default=None,
        help="output JSON path (default: <repo>/analysis/rev/p06_agent58_persistence.json)",
    )
    args = parser.parse_args(argv)

    exe_path = Path(args.exe)
    if not exe_path.is_file():
        print(f"error: executable not found: {exe_path}", file=sys.stderr)
        return 2
    repo_root = Path(__file__).resolve().parents[2]
    out_path = Path(args.out) if args.out else repo_root / "analysis" / "rev" / "p06_agent58_persistence.json"
    out_path.parent.mkdir(parents=True, exist_ok=True)

    report = build_report(exe_path)
    out_path.write_text(json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8")

    summary = report["summary"]
    print(f"wrote {out_path}")
    print(
        "functions_checked={functions_checked} instruction_checks={instruction_checks} "
        "failed={instruction_checks_failed} errors={error_count} ok={ok}".format(
            error_count=len(summary["errors"]), **summary
        )
    )
    if summary["errors"]:
        for error in summary["errors"]:
            print(f"ERROR: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
