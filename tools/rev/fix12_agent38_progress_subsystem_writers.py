#!/usr/bin/env python3
"""F6 agent-38: retry-state writer ledger for BCS_PlayerProgressSubsystem.

Deterministic scanner + curated, byte-anchored ledger of every write to the
retry-open-level state bytes consumed by GetRetryOpenLevelOptions
(0x144e65a70): +0x1b7 (continue), +0x1d4 / +0x1b5 (block), +0x3f0 (challenge
flag, exact ==1), plus the adjacent retry payload fields (+0x1b0, +0x1b4,
+0x1b6, +0x1b8, +0x1c0, +0x1c8).

Why: agent-22's F6 report delegated writer checks to an agent-36 chat post and
did not verify them; agent-36 attributed 0x144e05f80 / 0x144e06510 writes as
subsystem writes, but those instructions store through `[this+0x3d8]` (the
save object), not `this`. This tool separates:
  * subsystem_this               - store base register proved to be subsystem `this`
  * subsystem_this_via_getter    - base loaded from a subsystem getter (0x144e1a2a0 / 0x144df17e0)
  * save_object                  - base is the save object at [subsystem+0x3d8] or [+0x3e0]
  * unresolved_other_object      - same offset in an object not provably the subsystem
and validates every anchor by: pinned exe hash, exact raw bytes, Capstone decode
at the exact VA (write mnemonic, memory operand disp == field, width), base-load
evidence bytes, and presence in the raw-pattern scan of the .text section.

Usage (from repo root):
  python tools/rev/fix12_agent38_progress_subsystem_writers.py \
      --exe C:/dgps4-cache/original/PUKEY_GODDESS_SHOT_TRICK/Binaries/Win64/PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe \
      --out reports/evidence/fix12/agent38

Requires: capstone (pip install capstone). Exit 0 only when the pin, every
anchor, base-evidence byte check, scan cross-check and truth-field coverage of
the in-scope write scan pass.
"""
from __future__ import annotations

import argparse
import bisect
import hashlib
import json
import struct
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_EXE = (
    r"C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64"
    r"\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe"
)
PIN_SIZE = 151393064
PIN_SHA256 = "9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082"

TRUTH_FIELDS = [0x1B5, 0x1B7, 0x1D4, 0x3F0]
RELATED_FIELDS = [0x1B0, 0x1B4, 0x1B6, 0x1B8, 0x1C0, 0x1C8]
SCAN_FIELDS = TRUTH_FIELDS + RELATED_FIELDS
SCAN_EXCLUDE_BASES = {"rsp", "rbp", "rip"}

# Subsystem-class code windows scanned for candidate writes.
WINDOWS = [
    ("subsystem_class_region_144d11460", 0x144D11460, 0x144D11D00),
    ("subsystem_reset_144df8240", 0x144DF8240, 0x144DF8C00),
    ("subsystem_methods_144e04b00", 0x144E04B00, 0x144E23000),
    ("retry_impl_144e65000", 0x144E65000, 0x144E67000),
]


def E(va, field, width, hexbytes, base, value, func, label, note="",
      base_ev=None, scan_alias=None, confidence="high"):
    return dict(va=va, field=field, width=width, hexbytes=hexbytes, base=base,
                value=value, func=func, label=label, note=note,
                base_ev=base_ev or [], scan_alias=scan_alias or [],
                confidence=confidence)


CTOR = E(0, 0, 0, "", "", "", "0x144d11460", "BCS_PlayerProgressSubsystem ctor")
RP = E(0, 0, 0, "", "", "", "0x144e106f0", "ResetProgressForNewGame")
SAVE_SYNC = "save-object sync copy (fields at same offsets on save object, NOT subsystem)"

LEDGER = [
    # ---- BCS_PlayerProgressSubsystem ctor 0x144d11460 --------------------
    E(0x144D115BF, 0x1C0, 8, "4889bbc0010000", "subsystem_this", "0 (rdi)",
      "0x144d11460", "ctor", "payload ptr cleared",
      [(0x144D1146A, "488bd9", "mov rbx,rcx (this)"),
       (0x144D11472, "33ff", "xor edi,edi (0)")]),
    E(0x144D115C6, 0x1C8, 8, "4889bbc8010000", "subsystem_this", "0 (rdi)",
      "0x144d11460", "ctor", "payload ptr cleared",
      [(0x144D1146A, "488bd9", "mov rbx,rcx (this)"),
       (0x144D11472, "33ff", "xor edi,edi (0)")]),
    E(0x144D1160C, 0x1B0, 8, "4889bbb0010000", "subsystem_this", "0 (rdi)",
      "0x144d11460", "ctor",
      "qword +0x1b0 covers +0x1b0..+0x1b7: clears +0x1b4/+0x1b5/+0x1b6/+0x1b7",
      [(0x144D1146A, "488bd9", "mov rbx,rcx (this)"),
       (0x144D11472, "33ff", "xor edi,edi (0)")]),
    E(0x144D11613, 0x1B8, 1, "4088bbb8010000", "subsystem_this", "0 (dil)",
      "0x144d11460", "ctor", "",
      [(0x144D1146A, "488bd9", "mov rbx,rcx (this)"),
       (0x144D11472, "33ff", "xor edi,edi (0)")]),
    E(0x144D11624, 0x1D4, 1, "4088bbd4010000", "subsystem_this", "0 (dil)",
      "0x144d11460", "ctor", "block flag 1 cleared",
      [(0x144D1146A, "488bd9", "mov rbx,rcx (this)"),
       (0x144D11472, "33ff", "xor edi,edi (0)")]),
    E(0x144D11822, 0x3F0, 1, "4088bbf0030000", "subsystem_this", "0 (dil)",
      "0x144d11460", "ctor", "challenge flag cleared",
      [(0x144D1146A, "488bd9", "mov rbx,rcx (this)"),
       (0x144D11472, "33ff", "xor edi,edi (0)")]),

    # ---- 0x144e08ae0 subsystem state init/reset --------------------------
    E(0x144E08B02, 0x1B0, 8, "4c89b9b0010000", "subsystem_this", "0 (r15)",
      "0x144e08ae0", "state init/reset 0x144e08ae0",
      "qword +0x1b0 clears +0x1b0..+0x1b7 incl +0x1b4/+0x1b5/+0x1b6/+0x1b7; "
      "called from 0x144e0c790, 0x144e0e970, 0x144e11540, 0x144e13420",
      [(0x144E08AF8, "4533ff", "xor r15d,r15d (0)")]),
    E(0x144E08B10, 0x1B8, 1, "4488b9b8010000", "subsystem_this", "0 (r15b)",
      "0x144e08ae0", "state init/reset 0x144e08ae0", "",
      [(0x144E08AF8, "4533ff", "xor r15d,r15d (0)")]),
    E(0x144E08B1A, 0x1C8, 8, "4c89b9c8010000", "subsystem_this", "0 (r15)",
      "0x144e08ae0", "state init/reset 0x144e08ae0", "",
      [(0x144E08AF8, "4533ff", "xor r15d,r15d (0)")]),
    E(0x144E08B21, 0x1C0, 8, "4c89b9c0010000", "subsystem_this", "0 (r15)",
      "0x144e08ae0", "state init/reset 0x144e08ae0", "",
      [(0x144E08AF8, "4533ff", "xor r15d,r15d (0)")]),
    E(0x144E08B28, 0x1D4, 1, "4488b9d4010000", "subsystem_this", "0 (r15b)",
      "0x144e08ae0", "state init/reset 0x144e08ae0", "block flag 1 cleared",
      [(0x144E08AF8, "4533ff", "xor r15d,r15d (0)")]),

    # ---- 0x144e0c790 subsystem method (loads a save object into +0x3d8) --
    E(0x144E0C835, 0x1C0, 8, "48c783c001000000000000", "subsystem_this", "0",
      "0x144e0c790", "save-object setter 0x144e0c790", "payload ptr cleared",
      [(0x144E0C7A4, "488bd9", "mov rbx,rcx (this)")]),
    E(0x144E0C840, 0x1B4, 4, "c783b401000000000000", "subsystem_this", "0",
      "0x144e0c790", "save-object setter 0x144e0c790",
      "dword +0x1b4 covers +0x1b4..+0x1b7: clears +0x1b4/+0x1b5/+0x1b6/+0x1b7",
      [(0x144E0C7A4, "488bd9", "mov rbx,rcx (this)")]),
    E(0x144E0C84A, 0x1C8, 8, "48c783c801000000000000", "subsystem_this", "0",
      "0x144e0c790", "save-object setter 0x144e0c790", "",
      [(0x144E0C7A4, "488bd9", "mov rbx,rcx (this)")]),
    E(0x144E0C855, 0x1B8, 1, "c683b801000000", "subsystem_this", "0",
      "0x144e0c790", "save-object setter 0x144e0c790", "",
      [(0x144E0C7A4, "488bd9", "mov rbx,rcx (this)")]),

    # ---- 0x144e09660 DeleteSaveData --------------------------------------
    E(0x144E0966F, 0x1B0, 8, "4889a9b0010000", "subsystem_this", "0 (rbp)",
      "0x144e09660", "DeleteSaveData",
      "qword +0x1b0 clears +0x1b0..+0x1b7 incl +0x1b4/+0x1b5/+0x1b6/+0x1b7",
      [(0x144E0966A, "33ed", "xor ebp,ebp (0)"),
       (0x144E0966C, "488bd9", "mov rbx,rcx (this)")]),
    E(0x144E09676, 0x1B8, 1, "4088a9b8010000", "subsystem_this", "0 (bpl)",
      "0x144e09660", "DeleteSaveData", "",
      [(0x144E0966A, "33ed", "xor ebp,ebp (0)")]),
    E(0x144E0967D, 0x1C8, 8, "4889a9c8010000", "subsystem_this", "0 (rbp)",
      "0x144e09660", "DeleteSaveData", "",
      [(0x144E0966A, "33ed", "xor ebp,ebp (0)")]),
    E(0x144E09684, 0x1C0, 8, "4889a9c0010000", "subsystem_this", "0 (rbp)",
      "0x144e09660", "DeleteSaveData", "",
      [(0x144E0966A, "33ed", "xor ebp,ebp (0)")]),
    E(0x144E0968B, 0x1D4, 1, "4088a9d4010000", "subsystem_this", "0 (bpl)",
      "0x144e09660", "DeleteSaveData", "block flag 1 cleared",
      [(0x144E0966A, "33ed", "xor ebp,ebp (0)")]),

    # ---- 0x144e0bd20 leaf: clears subset (NOT +1b5/+1b7/+1d4) ------------
    E(0x144E0BD22, 0x1B0, 4, "8981b0010000", "subsystem_this", "0 (eax)",
      "0x144e0bd20", "leaf 0x144e0bd20", "dword +0x1b0 clears +0x1b0..+0x1b3 only",
      [(0x144E0BD20, "33c0", "xor eax,eax (0)")]),
    E(0x144E0BD28, 0x1B4, 1, "8881b4010000", "subsystem_this", "0 (al)",
      "0x144e0bd20", "leaf 0x144e0bd20", "",
      [(0x144E0BD20, "33c0", "xor eax,eax (0)")]),
    E(0x144E0BD2E, 0x1B6, 1, "8881b6010000", "subsystem_this", "0 (al)",
      "0x144e0bd20", "leaf 0x144e0bd20", "",
      [(0x144E0BD20, "33c0", "xor eax,eax (0)")]),
    E(0x144E0BD34, 0x1B8, 1, "8881b8010000", "subsystem_this", "0 (al)",
      "0x144e0bd20", "leaf 0x144e0bd20", "",
      [(0x144E0BD20, "33c0", "xor eax,eax (0)")]),
    E(0x144E0BD3A, 0x1C8, 8, "488981c8010000", "subsystem_this", "0 (rax)",
      "0x144e0bd20", "leaf 0x144e0bd20", "does NOT touch +1b5/+1b7/+1d4",
      [(0x144E0BD20, "33c0", "xor eax,eax (0)")]),

    # ---- 0x144e08260: payload reload --------------------------------------
    E(0x144E082BD, 0x1C0, 8, "4889bbc0010000", "subsystem_this",
      "payload ptr (0x1414efa90 copy or 0x144e04b30 load)",
      "0x144e08260", "payload reload 0x144e08260",
      "called as 0x144e08260(rcx=subsystem) from 0x144df8869",
      [(0x144E0826A, "488bb9d8030000", "mov rdi,[rcx+0x3d8] (save obj)"),
       (0x144E08271, "488bd9", "mov rbx,rcx (this)")]),

    # ---- 0x144e09330 leaf: atomic read-and-clear +0x1d4 ------------------
    E(0x144E09337, 0x1D4, 1, "c681d401000000", "subsystem_this",
      "0 (returns previous byte in eax)",
      "0x144e09330", "atomic read-and-clear +0x1d4",
      "block flag 1 cleared after read",
      [(0x144E09330, "0fb681d4010000", "movzx eax,byte [rcx+0x1d4]")]),

    # ---- 0x144e0e090 (called from ResetProgress path C) ------------------
    E(0x144E0E2A7, 0x1D4, 1, "c683d401000001", "subsystem_this", "1",
      "0x144e0e090", "reset path 0x144e0e090",
      "called only from 0x144e1076e with rcx=rdi=subsystem; also sets +0x41a/+0x41c",
      [(0x144E0E0A7, "488bd9", "mov rbx,rcx (this)"),
       (0x144E1076E, "e81dd9ffff", "call 0x144e0e090 (rcx=rdi=subsystem)")]),

    # ---- 0x144e0e970 (ResetProgressForNewGame challenge tail) ------------
    E(0x144E0EAF5, 0x1D4, 1, "c683d401000001", "subsystem_this", "1",
      "0x144e0e970", "challenge retry reset 0x144e0e970",
      "entry requires byte[+0x3f0]==1, byte[+0x419]==0; tail of ResetProgress "
      "0x144e10727 jmp when challenge flag is set",
      [(0x144E0E982, "488bd9", "mov rbx,rcx (this)"),
       (0x144E0E992, "80bbf003000001", "cmp byte [rbx+0x3f0],1 (entry gate)")]),
    E(0x144E0EA8A, 0x1B8, 1, "8888b8010000", "save_object", "cl",
      "0x144e0e970", "challenge retry reset 0x144e0e970",
      "store via rax=[rbx+0x3d8] (save object, NOT subsystem)",
      [(0x144E0EA78, "488b83d8030000", "mov rax,[rbx+0x3d8]")]),

    # ---- 0x144e0f7e0 leaf ------------------------------------------------
    E(0x144E0F808, 0x1B0, 4, "8991b0010000", "subsystem_this", "edx (clamped 1..max)",
      "0x144e0f7e0", "leaf 0x144e0f7e0", "sets retry open level count",
      [(0x144E0F7E0, "83fa01", "cmp edx,1; jl -> return 0 (edx>=1)")]),
    E(0x144E0F812, 0x1B4, 1, "c681b401000000", "subsystem_this", "0",
      "0x144e0f7e0", "leaf 0x144e0f7e0", ""),
    E(0x144E0F819, 0x1B6, 1, "c681b601000000", "subsystem_this", "0",
      "0x144e0f7e0", "leaf 0x144e0f7e0", ""),
    E(0x144E0F820, 0x1B8, 1, "c681b801000000", "subsystem_this", "0",
      "0x144e0f7e0", "leaf 0x144e0f7e0", ""),
    E(0x144E0F827, 0x1C8, 8, "48c781c801000000000000", "subsystem_this", "0",
      "0x144e0f7e0", "leaf 0x144e0f7e0", ""),

    # ---- 0x144e0f840 leaf ------------------------------------------------
    E(0x144E0F842, 0x1B4, 1, "c681b401000001", "subsystem_this", "1",
      "0x144e0f840", "leaf 0x144e0f840", "writes +1b4=1; does NOT touch +1b5/+1b7/+1d4"),
    E(0x144E0F849, 0x1C8, 8, "488981c8010000", "subsystem_this", "rax (0)",
      "0x144e0f840", "leaf 0x144e0f840", ""),
    E(0x144E0F850, 0x1B0, 4, "8981b0010000", "subsystem_this", "eax (0)",
      "0x144e0f840", "leaf 0x144e0f840", ""),
    E(0x144E0F856, 0x1B6, 1, "c681b601000000", "subsystem_this", "0",
      "0x144e0f840", "leaf 0x144e0f840", ""),
    E(0x144E0F85D, 0x1B8, 1, "c681b801000000", "subsystem_this", "0",
      "0x144e0f840", "leaf 0x144e0f840", ""),

    # ---- 0x144e0f870 root (success + failure paths) ----------------------
    E(0x144E0F8E5, 0x1B4, 1, "c683b401000001", "subsystem_this", "1",
      "0x144e0f870", "retry payload apply 0x144e0f870 (failure path)", ""),
    E(0x144E0F8EC, 0x1B6, 1, "4088abb6010000", "subsystem_this", "bpl (0)",
      "0x144e0f870", "retry payload apply 0x144e0f870 (failure path)", ""),
    E(0x144E0F8F3, 0x1B8, 1, "4088abb8010000", "subsystem_this", "bpl (0)",
      "0x144e0f870", "retry payload apply 0x144e0f870 (failure path)", ""),
    E(0x144E0F8FA, 0x1C8, 8, "4889abc8010000", "subsystem_this", "rbp (0)",
      "0x144e0f870", "retry payload apply 0x144e0f870 (failure path)", ""),
    E(0x144E0F901, 0x1B0, 4, "89abb0010000", "subsystem_this", "ebp (0)",
      "0x144e0f870", "retry payload apply 0x144e0f870 (failure path)", ""),
    E(0x144E0F94D, 0x1C8, 8, "4889bbc8010000", "subsystem_this", "rdi (payload clone)",
      "0x144e0f870", "retry payload apply 0x144e0f870 (success path)", ""),
    E(0x144E0F96B, 0x1B6, 1, "c683b601000001", "subsystem_this", "1",
      "0x144e0f870", "retry payload apply 0x144e0f870 (success path)",
      "+1b6=1 but +1b7 untouched"),
    E(0x144E0F972, 0x1B8, 1, "c683b801000001", "subsystem_this", "1",
      "0x144e0f870", "retry payload apply 0x144e0f870 (success path)", ""),
    E(0x144E0F979, 0x1B4, 1, "4088abb4010000", "subsystem_this", "bpl (0)",
      "0x144e0f870", "retry payload apply 0x144e0f870 (success path)", ""),
    E(0x144E0F980, 0x1B0, 4, "89abb0010000", "subsystem_this", "ebp (0)",
      "0x144e0f870", "retry payload apply 0x144e0f870 (success path)", ""),
    E(0x144E0FCD0, 0x1B4, 1, "c683b401000001", "subsystem_this", "1",
      "0x144e0fcd0", "retry payload apply 0x144e0f870 (failure tail)", ""),
    E(0x144E0FCD7, 0x1B6, 1, "4088abb6010000", "subsystem_this", "bpl (0)",
      "0x144e0fcd0", "retry payload apply 0x144e0f870 (failure tail)", ""),
    E(0x144E0FCDE, 0x1B8, 1, "4088abb8010000", "subsystem_this", "bpl (0)",
      "0x144e0fcd0", "retry payload apply 0x144e0f870 (failure tail)", ""),
    E(0x144E0FCE5, 0x1C8, 8, "4889abc8010000", "subsystem_this", "rbp (0)",
      "0x144e0fcd0", "retry payload apply 0x144e0f870 (failure tail)", ""),
    E(0x144E0FCEC, 0x1B0, 4, "89abb0010000", "subsystem_this", "ebp (0)",
      "0x144e0fcd0", "retry payload apply 0x144e0f870 (failure tail)", ""),

    # ---- 0x144e0fd00 root ------------------------------------------------
    E(0x144E0FD14, 0x1B8, 1, "c681b801000000", "subsystem_this", "0",
      "0x144e0fd00", "retry payload restore 0x144e0fd00", ""),
    E(0x144E0FD66, 0x1C8, 8, "4889bbc8010000", "subsystem_this",
      "rdi (clone of save object [rcx+0x3d8])",
      "0x144e0fd00", "retry payload restore 0x144e0fd00", ""),
    E(0x144E0FDD6, 0x1B6, 1, "888bb6010000", "subsystem_this",
      "cl = payload[+0x280]",
      "0x144e0fd00", "retry payload restore 0x144e0fd00", ""),
    E(0x144E0FDDC, 0x1B4, 1, "c683b401000000", "subsystem_this", "0",
      "0x144e0fd00", "retry payload restore 0x144e0fd00", ""),
    E(0x144E0FDE3, 0x1B0, 4, "c783b001000000000000", "subsystem_this", "0",
      "0x144e0fd00", "retry payload restore 0x144e0fd00", ""),

    # ---- ResetProgressForNewGame 0x144e106f0 (subsystem `this` writes) ---
    E(0x144E10750, 0x1B6, 2, "6689b7b6010000", "subsystem_this",
      "si (0): word +0x1b6 clears +0x1b6 and +0x1b7",
      "0x144e106f0", "ResetProgressForNewGame (path C, +1b0!=0)",
      "clears continue flag +0x1b7 together with +0x1b6",
      [(0x144E10702, "488bf9", "mov rdi,rcx (this)"),
       (0x144E10700, "33f6", "xor esi,esi (0)")]),
    E(0x144E1075A, 0x1B8, 1, "4088b7b8010000", "subsystem_this", "sil (0)",
      "0x144e106f0", "ResetProgressForNewGame (path C, +1b0!=0)", "",
      [(0x144E10702, "488bf9", "mov rdi,rcx (this)"),
       (0x144E10700, "33f6", "xor esi,esi (0)")]),
    E(0x144E10761, 0x1C8, 8, "4889b7c8010000", "subsystem_this", "rsi (0)",
      "0x144e106f0", "ResetProgressForNewGame (path C, +1b0!=0)", "",
      [(0x144E10702, "488bf9", "mov rdi,rcx (this)"),
       (0x144E10700, "33f6", "xor esi,esi (0)")]),
    E(0x144E10768, 0x1B0, 4, "89b7b0010000", "subsystem_this", "esi (0)",
      "0x144e106f0", "ResetProgressForNewGame (path C, +1b0!=0)", "",
      [(0x144E10702, "488bf9", "mov rdi,rcx (this)"),
       (0x144E10700, "33f6", "xor esi,esi (0)")]),
    E(0x144E107F5, 0x1B6, 2, "66c787b60100000001", "subsystem_this",
      "word 0x100: +0x1b6=0, +0x1b7=1 (continue flag SET)",
      "0x144e106f0", "ResetProgressForNewGame (path D, save clone)",
      "word store sets continue byte +0x1b7=1", confidence="high"),
    E(0x144E107FE, 0x1D4, 1, "4088b7d4010000", "subsystem_this", "sil (0)",
      "0x144e106f0", "ResetProgressForNewGame (path D, save clone)", "clears block flag 1"),
    E(0x144E10805, 0x1B5, 1, "4088b7b5010000", "subsystem_this", "sil (0)",
      "0x144e106f0", "ResetProgressForNewGame (path D, save clone)", "clears block flag 2"),
    E(0x144E1080C, 0x1B8, 1, "4088b7b8010000", "subsystem_this", "sil (0)",
      "0x144e106f0", "ResetProgressForNewGame (path D, save clone)", ""),
    E(0x144E10828, 0x1C8, 8, "4889b7c8010000", "subsystem_this", "rsi (0)",
      "0x144e106f0", "ResetProgressForNewGame (path D, save clone)", ""),
    E(0x144E10844, 0x1D4, 1, "4088b7d4010000", "subsystem_this", "sil (0)",
      "0x144e106f0", "ResetProgressForNewGame (boundary 0x144e10844)", ""),
    E(0x144E1084B, 0x1B7, 1, "4088b7b7010000", "subsystem_this", "sil (0)",
      "0x144e106f0", "ResetProgressForNewGame (boundary 0x144e10844)",
      "clears continue flag +0x1b7 when path E not taken"),
    E(0x144E10866, 0x1B4, 2, "66c787b40100000001", "subsystem_this",
      "word 0x100: +0x1b4=0, +0x1b5=1 (block flag 2 SET)",
      "0x144e106f0", "ResetProgressForNewGame (path E, +1b4!=0)",
      "taken when byte[+0x1b4]!=0"),
    E(0x144E10CA9, 0x1C8, 8, "4889b7c8010000", "subsystem_this", "rsi (0)",
      "0x144e106f0", "ResetProgressForNewGame (path E skip join)", ""),
    E(0x144E10CB0, 0x1C0, 8, "4889b7c0010000", "subsystem_this", "rsi (0)",
      "0x144e106f0", "ResetProgressForNewGame (path E skip join)", ""),
    E(0x144E10D17, 0x1B5, 2, "6689b7b5010000", "subsystem_this",
      "si (0): word +0x1b5 clears +0x1b5 and +0x1b6",
      "0x144e106f0", "ResetProgressForNewGame (0x144e10d07 chunk)",
      "word store clears block flag 2 +0x1b5"),

    # ---- 0x144e13350 StartNewGameWithDifficulty --------------------------
    E(0x144E1339F, 0x1B0, 4, "89abb0010000", "subsystem_this", "ebp (0)",
      "0x144e13350", "StartNewGameWithDifficulty",
      "dword +0x1b0 clears +0x1b0..+0x1b3",
      [(0x144E13361, "488bd9", "mov rbx,rcx (this)"),
       (0x144E13391, "33ed", "xor ebp,ebp (0)")]),
    E(0x144E133A5, 0x1D4, 1, "4088abd4010000", "subsystem_this", "bpl (0)",
      "0x144e13350", "StartNewGameWithDifficulty", "clears block flag 1",
      [(0x144E13361, "488bd9", "mov rbx,rcx (this)"),
       (0x144E13391, "33ed", "xor ebp,ebp (0)")]),

    # ---- 0x144e13420 challenge flag setter --------------------------------
    E(0x144E134B7, 0x3F0, 1, "4088abf0030000", "subsystem_this",
      "bpl (zero-extended dl argument, movzx ebp,dl at 0x144e13432)",
      "0x144e13420", "challenge flag setter 0x144e13420",
      "the ONLY subsystem +0x3f0 writer besides the ctor clear at 0x144d11822; "
      "argument/caller side is outside this ledger's write scan",
      [(0x144E13432, "0fb6ea", "movzx ebp,dl"),
       (0x144E13435, "488bd9", "mov rbx,rcx (this)")]),

    # ---- 0x144e187b0 reset/free payload pointers -------------------------
    E(0x144E187E3, 0x1C0, 8, "4889b3c0010000", "subsystem_this", "rsi (0)",
      "0x144e187b0", "payload release 0x144e187b0", "frees [rcx+0x1c0] then clears",
      [(0x144E187C6, "488bd9", "mov rbx,rcx (this)"),
       (0x144E187E1, "33f6", "xor esi,esi (0)")]),
    E(0x144E18802, 0x1C8, 8, "4889b3c8010000", "subsystem_this", "rsi (0)",
      "0x144e187b0", "payload release 0x144e187b0", "frees [rcx+0x1c8] then clears",
      [(0x144E187C6, "488bd9", "mov rbx,rcx (this)"),
       (0x144E187E1, "33f6", "xor esi,esi (0)")]),

    # ---- 0x144e1b440 load payload pointers from assets -------------------
    E(0x144E1B48B, 0x1C0, 8, "48898bc0010000", "subsystem_this",
      "rcx = *0x144e13ae0(...)", "0x144e1b440", "payload load 0x144e1b440",
      "frees old [rbx+0x1c0] then stores loaded asset ptr",
      [(0x144E1B446, "488bd9", "mov rbx,rcx (this)")]),
    E(0x144E1B4C1, 0x1C8, 8, "48898bc8010000", "subsystem_this",
      "rcx = *0x144d4c5a0(...)", "0x144e1b440", "payload load 0x144e1b440",
      "frees old [rbx+0x1c8] then stores loaded asset ptr",
      [(0x144E1B446, "488bd9", "mov rbx,rcx (this)")]),

    # ---- 0x144e1e386: true +0x1b7 clearer via 0x144e1a2a0 getter ----------
    E(0x144E1E476, 0x1B7, 1, "41c687b701000000", "subsystem_this_via_getter", "0",
      "0x144e1e040", "retry consume 0x144e1e040 (chained funclet 0x144e1e386)",
      "ONLY subsystem +0x1b7 clearer besides ResetProgress; value 0 only; "
      "same block writes byte [r15+0x41c]=0 at 0x144e1e46e",
      [(0x144E1E0C6, "e8d5c1ffff", "call 0x144e1a2a0 (subsystem getter)"),
       (0x144E1E0CD, "4c8bf8", "mov r15,rax"),
       (0x144E1E46E, "41c6871c04000000", "mov byte [r15+0x41c],0 (same-register subsystem state write)")]),

    # ---- 0x144df886e: true +0x1b5 clearer via getter 0x144df17e0 ----------
    E(0x144DF886E, 0x1B5, 1, "4488abb5010000", "subsystem_this_via_getter", "r13b (0)",
      "0x144df8240", "world/save tick 0x144df8240 (chained funclet 0x144df841a)",
      "rbx = 0x144df17e0(rdi); then calls subsystem methods 0x144e0ffa0(rcx=rbx) "
      "and 0x144e08260(rcx=rbx) before clearing +0x1b5",
      [(0x144DF8848, "e8938fffff", "call 0x144df17e0"),
       (0x144DF884D, "488bd8", "mov rbx,rax"),
       (0x144DF8861, "e83a770100", "call 0x144e0ffa0 (rcx=rax)"),
       (0x144DF8866, "488bcb", "mov rcx,rbx"),
       (0x144DF8869, "e8f2f90000", "call 0x144e08260 (rcx=rbx)")]),

    # ---- 0x144df8730: same offset in unresolved outer object (not attributed)
    E(0x144DF8730, 0x3F0, 4, "4489aff0030000", "unresolved_other_object", "r13d (0)",
      "0x144df8240", "world/save tick 0x144df8240 (chained funclet 0x144df841a)",
      "dword +0x3f0 = 0 in outer object rdi (also touches +0x460/+0x634/+0x638/+0x63c); "
      "the actual subsystem is resolved later via 0x144df17e0 into rbx, so this "
      "store is NOT attributed to the subsystem +0x3f0 challenge byte",
      [], confidence="low"),

    # ---- sibling ctor-like functions sharing the offset range (unresolved) -
    E(0x144D11A84, 0x1B0, 2, "668983b0010000", "unresolved_other_object", "ax",
      "0x144d11930", "unclassified ctor-like 0x144d11930",
      "pdata 0x144d11930..0x144d11b9f, adjacent to subsystem ctor "
      "0x144d11460..0x144d11922. rbx=rcx. Ctor-like init of a larger object "
      "up to +0x1c8; touches NO truth fields (+0x1d4/+0x1b5/+0x1b7/+0x3f0). "
      "Not provably BCS_PlayerProgressSubsystem (likely save object or a "
      "sibling class with overlapping offsets): NOT attributed.",
      [(0x144D11936, "488bd9", "mov rbx,rcx (this)")], confidence="low"),
    E(0x144D11A91, 0x1B4, 4, "8983b4010000", "unresolved_other_object", "eax",
      "0x144d11930", "unclassified ctor-like 0x144d11930",
      "same function as 0x144d11a84; not attributed", confidence="low"),
    E(0x144D11A97, 0x1B8, 1, "8883b8010000", "unresolved_other_object", "al",
      "0x144d11930", "unclassified ctor-like 0x144d11930",
      "same function as 0x144d11a84; not attributed", confidence="low"),
    E(0x144D11CC3, 0x1B0, 8, "48898bb0010000", "unresolved_other_object",
      "rcx (0)", "0x144d11ba0", "unclassified ctor-like 0x144d11ba0",
      "pdata 0x144d11ba0..0x144d11e6a. rbx=rcx; zero-init of a larger object "
      "up to +0x1c8; touches NO truth fields. Not provably "
      "BCS_PlayerProgressSubsystem: NOT attributed.",
      [(0x144D11BA6, "488bd9", "mov rbx,rcx (this)"),
       (0x144D11BAE, "33c9", "xor ecx,ecx (0)")], confidence="low"),
    E(0x144D11CCA, 0x1B8, 8, "48898bb8010000", "unresolved_other_object",
      "rcx (0)", "0x144d11ba0", "unclassified ctor-like 0x144d11ba0",
      "same function as 0x144d11cc3; not attributed", confidence="low"),
    E(0x144D11CD1, 0x1C0, 8, "48898bc0010000", "unresolved_other_object",
      "rcx (0)", "0x144d11ba0", "unclassified ctor-like 0x144d11ba0",
      "same function as 0x144d11cc3; not attributed", confidence="low"),
    E(0x144D11CD8, 0x1C8, 8, "48898bc8010000", "unresolved_other_object",
      "rcx (0)", "0x144d11ba0", "unclassified ctor-like 0x144d11ba0",
      "same function as 0x144d11cc3; not attributed", confidence="low"),

    # ---- save-object writes misattributed to the subsystem ----------------
    E(0x144E06046, 0x1C8, 4, "8981c8010000", "save_object",
      "copy of payload [rdi+0x1c8]", "0x144e05f80", SAVE_SYNC,
      "NOT a subsystem write: rcx=[rbx+0x3d8] at 0x144e06034. Chained pdata "
      "funclet 0x144e05f98..0x144e0608a. Raw scanner reports a misaligned "
      "duplicate at 0x144e06045 (40 89 81 c8 01 00 00) because byte 0x40 is "
      "the last byte of mov rsi,[rsp+0x40] at 0x144e06041; the real "
      "instruction starts at 0x144e06046.",
      [(0x144E06034, "488b8bd8030000", "mov rcx,[rbx+0x3d8]")],
      scan_alias=[0x144E06045]),
    E(0x144E0606C, 0x1C0, 4, "8981c0010000", "save_object",
      "copy of payload [rdi+0x1c0]", "0x144e05f80", SAVE_SYNC,
      "NOT a subsystem write: rcx=[rbx+0x3d8] at 0x144e0605f; chained funclet "
      "0x144e05f98..0x144e0608a",
      [(0x144E0605F, "488b8bd8030000", "mov rcx,[rbx+0x3d8]")]),
    E(0x144E061F2, 0x1D4, 4, "8981d4010000", "save_object",
      "copy of subsystem [rbx+0x250]", "0x144e05f80", SAVE_SYNC,
      "NOT a subsystem write: rcx=[rbx+0x3d8] immediately before store; "
      "chained pdata funclet 0x144e0608a..0x144e062df of primary 0x144e05f80",
      [(0x144E061EB, "488b8bd8030000", "mov rcx,[rbx+0x3d8]")]),
    E(0x144E06219, 0x1B4, 4, "8981b4010000", "save_object",
      "copy of subsystem [rbx+0x260]", "0x144e05f80", SAVE_SYNC,
      "NOT a subsystem write: rcx=[rbx+0x3d8] at 0x144e0620c; chained funclet "
      "0x144e0608a..0x144e062df",
      [(0x144E0620C, "488b8bd8030000", "mov rcx,[rbx+0x3d8]")]),
    E(0x144E06789, 0x1B4, 4, "8988b4010000", "save_object",
      "copy of subsystem [rbx+0x260]", "0x144e06510", SAVE_SYNC,
      "NOT a subsystem write: rax=0x144e09c70(this) returns active save object "
      "([this+0x3e0] or [this+0x3d8] or 0x144e04b30)",
      [(0x144E06779, "e8f2340000", "call 0x144e09c70 (active save object)")]),
    E(0x144E0687D, 0x1D4, 4, "8981d4010000", "save_object",
      "copy of subsystem [rbx+0x250]", "0x144e06510", SAVE_SYNC,
      "NOT a subsystem write: rcx=[rbx+0x3d8] at 0x144e06876",
      [(0x144E06876, "488b8bd8030000", "mov rcx,[rbx+0x3d8]")]),
    E(0x144E066B1, 0x1C0, 4, "8981c0010000", "save_object",
      "copy of subsystem [rbx+0x240]", "0x144e06510", SAVE_SYNC,
      "NOT a subsystem write: rcx=[rbx+0x3d8] at 0x144e066a4",
      [(0x144E066A4, "488b8bd8030000", "mov rcx,[rbx+0x3d8]")]),
    E(0x144E066D7, 0x1C8, 4, "8981c8010000", "save_object",
      "copy of subsystem [rbx+0x244]", "0x144e06510", SAVE_SYNC,
      "NOT a subsystem write: rcx=[rbx+0x3d8] at 0x144e066ca",
      [(0x144E066CA, "488b8bd8030000", "mov rcx,[rbx+0x3d8]")]),
    E(0x144E0D1C8, 0x1B0, 1, "c680b001000001", "save_object", "1",
      "0x144e0d150", "save object activation 0x144e0d150",
      "NOT subsystem: rax=[rbx+0x3e0] else [rbx+0x3d8] (rcx=subsystem this)",
      [(0x144E0D1A0, "488b83e0030000", "mov rax,[rbx+0x3e0]"),
       (0x144E0D1B8, "488b83d8030000", "mov rax,[rbx+0x3d8]")]),
    E(0x144E0D5E8, 0x1B8, 1, "c683b801000001", "save_object", "1",
      "0x144e0d530", "save object flag 0x144e0d530",
      "NOT subsystem: rbx=[rcx+0x3d8]",
      [(0x144E0D53A, "488b99d8030000", "mov rbx,[rcx+0x3d8]")]),
    E(0x144E0F164, 0x1B4, 4, "8988b4010000", "save_object",
      "copy of subsystem [rbx+0x260]",
      "0x144e0f100", "challenge increment 0x144e0f100",
      "NOT subsystem: rax=0x144e09c70(this) returns active save object",
      [(0x144E0F154, "e817abffff", "call 0x144e09c70 (active save object)")]),
    E(0x144E0FBCB, 0x1D4, 4, "8981d4010000", "save_object",
      "copy of subsystem [rbx+0x250]", "0x144e0f870", SAVE_SYNC,
      "NOT subsystem: rcx=[rbx+0x3d8] at 0x144e0fbc4",
      [(0x144E0FBC4, "488b8bd8030000", "mov rcx,[rbx+0x3d8]")]),
    E(0x144E0FBF2, 0x1B4, 4, "8981b4010000", "save_object",
      "copy of subsystem [rbx+0x260]", "0x144e0f870", SAVE_SYNC,
      "NOT subsystem: rcx=[rbx+0x3d8] at 0x144e0fbe5",
      [(0x144E0FBE5, "488b8bd8030000", "mov rcx,[rbx+0x3d8]")]),
    E(0x144E0FA33, 0x1C8, 4, "8981c8010000", "save_object",
      "copy of payload [rsi+0x1c8]", "0x144e0f870", SAVE_SYNC,
      "NOT subsystem: rcx=[rbx+0x3d8] at 0x144e0fa1f",
      [(0x144E0FA1F, "488b8bd8030000", "mov rcx,[rbx+0x3d8]")]),
    E(0x144E0FA59, 0x1C0, 4, "8981c0010000", "save_object",
      "copy of payload [rsi+0x1c0]", "0x144e0f870", SAVE_SYNC,
      "NOT subsystem: rcx=[rbx+0x3d8] at 0x144e0fa4c",
      [(0x144E0FA4C, "488b8bd8030000", "mov rcx,[rbx+0x3d8]")]),
    E(0x144E10975, 0x1C8, 4, "8981c8010000", "save_object",
      "copy of payload [rax+0x1c8]", "0x144e106f0", SAVE_SYNC,
      "NOT subsystem: rcx=[rdi+0x3d8] at 0x144e10968",
      [(0x144E10968, "488b8fd8030000", "mov rcx,[rdi+0x3d8]")]),
    E(0x144E109A9, 0x1C0, 4, "8981c0010000", "save_object",
      "copy of payload [rax+0x1c0]", "0x144e106f0", SAVE_SYNC,
      "NOT subsystem: rcx=[rdi+0x3d8] at 0x144e1099c",
      [(0x144E1099C, "488b8fd8030000", "mov rcx,[rdi+0x3d8]")]),
    E(0x144E10B63, 0x1D4, 4, "8981d4010000", "save_object",
      "copy of subsystem [rdi+0x250]", "0x144e106f0", SAVE_SYNC,
      "NOT subsystem: rcx=[rdi+0x3d8] at 0x144e10b5c",
      [(0x144E10B5C, "488b8fd8030000", "mov rcx,[rdi+0x3d8]")]),
    E(0x144E10B8A, 0x1B4, 4, "8981b4010000", "save_object",
      "copy of subsystem [rdi+0x260]", "0x144e106f0", SAVE_SYNC,
      "NOT subsystem: rcx=[rdi+0x3d8] at 0x144e10b7d",
      [(0x144E10B7D, "488b8fd8030000", "mov rcx,[rdi+0x3d8]")]),
    E(0x144E1147B, 0x1B0, 1, "8888b0010000", "save_object",
      "byte from stack temp [rsp+0x42]", "0x144e106f0", SAVE_SYNC,
      "NOT subsystem: rax=[rdi+0x3d8] at 0x144e1146f; predecessor at "
      "0x144e11476 (0fb64c2442). Raw scanner also reports a misaligned "
      "duplicate at 0x144e1147a (42 88 88 b0 01 00 00) that decodes with a "
      "spurious REX.X prefix; the real instruction starts at 0x144e1147b.",
      [(0x144E1146F, "488b87d8030000", "mov rax,[rdi+0x3d8]"),
       (0x144E11476, "0fb64c2442", "movzx ecx,byte [rsp+0x42]")],
      scan_alias=[0x144E1147A]),
    E(0x144E1148E, 0x1B4, 4, "8981b4010000", "save_object",
      "copy of subsystem [rdi+0x260]", "0x144e106f0", SAVE_SYNC,
      "NOT subsystem: rcx=[rdi+0x3d8] at 0x144e11481",
      [(0x144E11481, "488b8fd8030000", "mov rcx,[rdi+0x3d8]")]),
]


class PE:
    def __init__(self, path: Path):
        data = path.read_bytes()
        self.data = data
        if data[:2] != b"MZ":
            raise ValueError("not MZ")
        e = struct.unpack_from("<I", data, 0x3C)[0]
        if data[e:e + 4] != b"PE\0\0":
            raise ValueError("not PE")
        coff = e + 4
        self.machine, self.nsec = struct.unpack_from("<HH", data, coff)
        optsz = struct.unpack_from("<H", data, coff + 16)[0]
        opt = coff + 20
        if struct.unpack_from("<H", data, opt)[0] != 0x20B:
            raise ValueError("not PE32+")
        self.image_base = struct.unpack_from("<Q", data, opt + 24)[0]
        self.size_of_image = struct.unpack_from("<I", data, opt + 56)[0]
        self.num_dd = struct.unpack_from("<I", data, opt + 108)[0]
        self.dd = [struct.unpack_from("<II", data, opt + 112 + 8 * i)
                   for i in range(min(self.num_dd, 16))]
        sec = opt + optsz
        self.sections = []
        for i in range(self.nsec):
            o = sec + 40 * i
            name = data[o:o + 8].rstrip(b"\0").decode("ascii", "replace")
            vs, va, rs, rp = struct.unpack_from("<IIII", data, o + 8)
            self.sections.append(dict(name=name, vaddr=va, vsize=vs,
                                      rawsize=rs, rawptr=rp))
        # pdata
        prva, psz = self.dd[3]
        po = self.off_for_rva(prva)
        self.pdata = []
        if po is not None:
            for i in range(psz // 12):
                b, en, u = struct.unpack_from("<III", data, po + 12 * i)
                if b or en:
                    self.pdata.append((b, en, u))
        self.pdata.sort()
        self._pbeg = [x[0] for x in self.pdata]

    def off_for_rva(self, rva):
        for s in self.sections:
            if s["vaddr"] <= rva < s["vaddr"] + max(s["vsize"], s["rawsize"]):
                d = rva - s["vaddr"]
                return s["rawptr"] + d if d < s["rawsize"] else None
        return None

    def off_for_va(self, va):
        return self.off_for_rva(va - self.image_base)

    def read_va(self, va, n):
        o = self.off_for_va(va)
        if o is None or o + n > len(self.data):
            return None
        return self.data[o:o + n]

    def pdata_at(self, va):
        rva = va - self.image_base
        i = bisect.bisect_right(self._pbeg, rva) - 1
        if i >= 0 and self.pdata[i][0] <= rva < self.pdata[i][1]:
            b, en, u = self.pdata[i]
            return (self.image_base + b, self.image_base + en)
        return None

    def pdata_info(self, va):
        rva = va - self.image_base
        i = bisect.bisect_right(self._pbeg, rva) - 1
        if i >= 0 and self.pdata[i][0] <= rva < self.pdata[i][1]:
            b, en, u = self.pdata[i]
            o = self.off_for_rva(u)
            flags = (self.data[o] >> 3) if o is not None and o < len(self.data) else 0
            return dict(root=hex(self.image_base + b),
                        end=hex(self.image_base + en),
                        unwind=hex(self.image_base + u),
                        unwind_flags=flags,
                        chained_funclet=bool(flags & 4))
        return None


def scan_text(pe: PE, md, fields):
    """Raw-pattern candidate scan for displacements in `fields`."""
    from capstone.x86 import X86_OP_MEM
    hits = {}
    for s in pe.sections:
        if s["name"] != ".text":
            continue
        blob = pe.data[s["rawptr"]:s["rawptr"] + s["rawsize"]]
        for target in fields:
            pat = struct.pack("<I", target)
            pos = 0
            while True:
                k = blob.find(pat, pos)
                if k < 0:
                    break
                pos = k + 1
                for start in range(max(0, k - 12), k + 1):
                    chunk = blob[start:start + 15]
                    insns = list(md.disasm(chunk, 0, count=1))
                    if not insns:
                        continue
                    ins = insns[0]
                    if not (start <= k and k + 4 <= start + ins.size):
                        continue
                    if not any(op.type == X86_OP_MEM and op.mem.disp == target
                               for op in ins.operands):
                        continue
                    good = False
                    for op in ins.operands:
                        if op.type == X86_OP_MEM and op.mem.disp == target:
                            b = ins.reg_name(op.mem.base) if op.mem.base else ""
                            if b in SCAN_EXCLUDE_BASES:
                                continue
                            good = True
                    if not good:
                        continue
                    va = pe.image_base + s["vaddr"] + start
                    if va in hits:
                        if target not in hits[va]["fields"]:
                            hits[va]["fields"].append(target)
                        break
                    real = list(md.disasm(blob[start:start + ins.size], va, count=1))[0]
                    hits[va] = dict(
                        va=va, fields=[target], mnemonic=real.mnemonic,
                        op_str=real.op_str, bytes=real.bytes.hex(),
                        size=real.size, scan_access=classify(real),
                        pdata=pe.pdata_at(va))
                    break
    return hits


def classify(ins):
    from capstone.x86 import X86_OP_MEM
    ops = ins.operands
    mn = ins.mnemonic
    if not ops:
        return None
    op0 = ops[0]
    if op0.type == X86_OP_MEM:
        if mn == "mov" and not (len(ops) > 1 and ops[1].type == X86_OP_MEM
                                and ops[1].mem.disp == op0.mem.disp):
            return "write"
        if mn in ("cmp", "test", "movzx", "movsx", "movsxd", "lea"):
            return "read"
        if mn in ("inc", "dec", "add", "sub", "and", "or", "xor", "not", "neg"):
            return "rmw"
        return "op:" + mn
    return "read"


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--exe", default=DEFAULT_EXE)
    ap.add_argument("--out", default=str(REPO_ROOT / "reports" / "evidence" / "fix12" / "agent38"))
    args = ap.parse_args(argv)
    exe = Path(args.exe)
    outdir = Path(args.out)
    outdir.mkdir(parents=True, exist_ok=True)

    pe = PE(exe)
    sha = hashlib.sha256(pe.data).hexdigest()
    pin_ok = (len(pe.data) == PIN_SIZE and sha == PIN_SHA256)
    print("exe", exe, "size", len(pe.data), "sha256", sha, "pin_ok", pin_ok)
    if not pin_ok:
        print("PIN MISMATCH: refusing to emit evidence")
        return 2

    try:
        from capstone import Cs, CS_ARCH_X86, CS_MODE_64
        from capstone.x86 import X86_OP_MEM
    except ImportError as e:
        print("MISSING DEPENDENCY: capstone (%s)" % e)
        return 2

    md = Cs(CS_ARCH_X86, CS_MODE_64)
    md.detail = True

    # 1. Scan .text for candidate displacements of all retry fields.
    all_hits = scan_text(pe, md, SCAN_FIELDS)
    in_scope = []
    for h in all_hits.values():
        for wname, ws, we in WINDOWS:
            if ws <= h["va"] < we:
                hh = dict(h)
                hh["window"] = wname
                in_scope.append(hh)
                break
    in_scope.sort(key=lambda h: h["va"])
    scan_by_va = {h["va"]: h for h in in_scope}
    in_scope_writes = [h for h in in_scope if h["scan_access"] in ("write", "rmw")]
    print("scan: total candidates %d, in-scope %d, in-scope writes %d" % (
        len(all_hits), len(in_scope), len(in_scope_writes)))

    # 2. Validate every ledger anchor (bytes + capstone decode + base evidence).
    errors = []
    entries = []
    for e in LEDGER:
        va = e["va"]
        raw = bytes.fromhex(e["hexbytes"])
        got = pe.read_va(va, len(raw))
        dec_ok = False
        dec_info = None
        if got != raw:
            errors.append(dict(va=hex(va), kind="bytes_mismatch",
                               want=e["hexbytes"], got=got.hex() if got else None))
        insns = list(md.disasm(got or b"", va, count=1)) if got else []
        if len(insns) != 1 or insns[0].size != len(raw) or insns[0].bytes != raw:
            errors.append(dict(va=hex(va), kind="decode_mismatch",
                               insns=[(hex(i.address), i.bytes.hex(), i.mnemonic, i.op_str) for i in insns]))
        else:
            ins = insns[0]
            op0 = ins.operands[0] if ins.operands else None
            mem_ok = (op0 is not None and op0.type == X86_OP_MEM
                      and op0.mem.disp == e["field"])
            width_ok = mem_ok and (op0.size == e["width"])
            reg_ok = mem_ok and ins.reg_name(op0.mem.base) not in SCAN_EXCLUDE_BASES
            write_ok = ins.mnemonic.startswith("mov") and (
                len(ins.operands) < 2 or ins.operands[1].type != X86_OP_MEM
                or ins.operands[1].mem.disp != e["field"])
            dec_ok = bool(mem_ok and width_ok and reg_ok and write_ok)
            dec_info = dict(mnemonic=ins.mnemonic, op_str=ins.op_str,
                            base=ins.reg_name(op0.mem.base) if mem_ok else None,
                            disp=op0.mem.disp if mem_ok else None,
                            width=op0.size if mem_ok else None)
            if not dec_ok:
                errors.append(dict(va=hex(va), kind="decode_semantics",
                                   dec=dec_info, field=hex(e["field"]),
                                   want_width=e["width"]))
        base_ok = True
        for bva, bhx, bnote in e["base_ev"]:
            braw = bytes.fromhex(bhx)
            if pe.read_va(bva, len(braw)) != braw:
                base_ok = False
                errors.append(dict(va=hex(va), kind="base_evidence_mismatch",
                                   base_va=hex(bva), want=bhx, note=bnote))
        # scan cross-check
        scan_va = None
        if va in scan_by_va:
            scan_va = va
        else:
            for al in e["scan_alias"]:
                if al in scan_by_va:
                    scan_va = al
                    break
        if scan_va is None:
            errors.append(dict(va=hex(va), kind="not_in_scan"))
        covers = [e["field"] + i for i in range(e["width"])]
        entries.append(dict(
            va=hex(va), field=hex(e["field"]), width=e["width"],
            covers=[hex(c) for c in covers], base=e["base"],
            value=e["value"], func=e["func"], label=e["label"],
            bytes=e["hexbytes"], decoded=dec_info,
            pdata=pe.pdata_info(va),
            base_evidence=[dict(va=hex(bva), bytes=bhx, note=bnote)
                           for bva, bhx, bnote in e["base_ev"]],
            scan_va=hex(scan_va) if scan_va is not None else None,
            scan_misaligned_alias=bool(scan_va is not None and scan_va != va),
            confidence=e["confidence"], note=e["note"],
            ok=bool(dec_ok and base_ok and scan_va is not None and got == raw)))
    print("ledger entries %d ok %d errors %d" % (
        len(entries), sum(1 for x in entries if x["ok"]), len(errors)))

    # 3. Coverage of in-scope scan writes by field.
    ledger_vas = set()
    for e in LEDGER:
        ledger_vas.add(e["va"])
        ledger_vas.update(e["scan_alias"])

    def ledger_for_field(f):
        out = []
        for e in LEDGER:
            if e["field"] <= f < e["field"] + e["width"]:
                out.append(e)
        return out

    uncovered = []
    truth_cov = {}
    for f in SCAN_FIELDS:
        hits = [h for h in in_scope_writes if f in h["fields"]]
        uncovered_f = [h for h in hits if h["va"] not in ledger_vas]
        kind = "truth" if f in TRUTH_FIELDS else "related"
        if kind == "truth":
            truth_cov[hex(f)] = dict(
                scan_writes=len(hits),
                ledger_entries=len(ledger_for_field(f)),
                uncovered=[dict(va=hex(h["va"]), bytes=h["bytes"],
                                mnemonic=h["mnemonic"], op_str=h["op_str"])
                           for h in uncovered_f],
            )
        for h in uncovered_f:
            uncovered.append(dict(field=hex(f), kind=kind, va=hex(h["va"]),
                                  mnemonic=h["mnemonic"], op_str=h["op_str"],
                                  bytes=h["bytes"],
                                  window=h["window"],
                                  pdata=[hex(x) for x in h["pdata"]] if h["pdata"] else None))
    print("uncovered in-scope writes: %d (truth fields: %d)" % (
        len(uncovered), sum(1 for u in uncovered if u["kind"] == "truth")))
    for k, v in sorted(truth_cov.items()):
        print("truth field %s: scan_writes %d ledger_entries %d uncovered %d" % (
            k, v["scan_writes"], v["ledger_entries"], len(v["uncovered"])))

    # 4. Classification summaries.
    by_base = {}
    for e in LEDGER:
        by_base[e["base"]] = by_base.get(e["base"], 0) + 1
    by_func = {}
    for e in LEDGER:
        k = e["func"] + " " + e["label"]
        by_func.setdefault(k, []).append(e)
    truth_writers = {}
    for f in TRUTH_FIELDS:
        es = ledger_for_field(f)
        truth_writers[hex(f)] = dict(
            attributed=[dict(va=hex(e["va"]), base=e["base"], value=e["value"],
                             func=e["func"], label=e["label"]) for e in es
                        if e["base"].startswith("subsystem")],
            non_subsystem=[dict(va=hex(e["va"]), base=e["base"], value=e["value"],
                                func=e["func"]) for e in es
                           if not e["base"].startswith("subsystem")],
        )
    print("by base:", json.dumps(by_base, sort_keys=True))
    for f in TRUTH_FIELDS:
        tw = truth_writers[hex(f)]
        print("truth +%#x attributed subsystem writers: %d, non-subsystem: %d" % (
            f, len(tw["attributed"]), len(tw["non_subsystem"])))

    # 5. Verdict: every in-scope scan write must be accounted for in the ledger
    # and every ledger entry must validate, pass decode/base checks and be in
    # the raw scan.
    verdict = "PASS" if (pin_ok and not errors and not uncovered
                         and all(x["ok"] for x in entries)) else "FAIL"
    evidence = {
        "probe": "fix12_agent38_progress_subsystem_writers",
        "verdict": verdict,
        "exe": {"path": str(exe), "size": len(pe.data), "sha256": sha,
                "image_base": hex(pe.image_base),
                "size_of_image": hex(pe.size_of_image)},
        "windows": [dict(name=n, start=hex(s), end=hex(e)) for n, s, e in WINDOWS],
        "scan_fields": [hex(f) for f in SCAN_FIELDS],
        "truth_fields": [hex(f) for f in TRUTH_FIELDS],
        "scan_summary": {
            "total_candidates_in_text": len(all_hits),
            "in_scope_candidates": len(in_scope),
            "in_scope_writes": len(in_scope_writes),
            "in_scope_hits": [
                dict(va=hex(h["va"]), fields=[hex(f) for f in h["fields"]],
                     access=h["scan_access"], mnemonic=h["mnemonic"],
                     op_str=h["op_str"], bytes=h["bytes"], window=h["window"])
                for h in in_scope
            ],
        },
        "ledger_summary": {
            "entries": len(entries),
            "ok": sum(1 for x in entries if x["ok"]),
            "errors": errors,
            "by_base": dict(sorted(by_base.items())),
            "truth_field_writers": truth_writers,
            "uncovered_in_scope_writes": uncovered,
            "truth_field_scan_coverage": truth_cov,
        },
        "ledger": entries,
        "corrections": [
            "agent-36/agent-22 attributed the save-sync stores (+0x1d4/+0x1b4) "
            "to the subsystem. All of them store through the save object at "
            "[this+0x3d8] or the active save object returned by 0x144e09c70, "
            "NOT through the subsystem `this`: primary 0x144e05f80 (chained "
            "funclets 0x144e05f98/0x144e0608a) stores 0x144e061f2 (+0x1d4), "
            "0x144e06219 (+0x1b4), 0x144e06046 (+0x1c8), 0x144e0606c (+0x1c0); "
            "primary 0x144e06510 (chained funclet 0x144e06618) stores "
            "0x144e06789 (+0x1b4), 0x144e0687d (+0x1d4), 0x144e066b1 (+0x1c0), "
            "0x144e066d7 (+0x1c8); also 0x144e0f164 (in 0x144e0f100 via "
            "0x144e09c70), 0x144e0d1c8/0x144e0d5e8, and the ResetProgressForNewGame "
            "segment 0x144e10975/0x144e109a9/0x144e10b63/0x144e10b8a/0x144e1147b/"
            "0x144e1148e.",
            "agent-22 anchor 0x144e65b3d described as 'NewGame literal length' is "
            "the temp-cleanup flag word (see sibling emulation probe).",
            "true subsystem +0x1b7 writers are only 0x144e1084b (clear via sil=0), "
            "0x144e107f5 (word +0x1b6=0x100 sets +0x1b7=1), 0x144e10750 (word "
            "+0x1b6=si clears +0x1b7) and 0x144e1e476 (clear via getter r15).",
            "true subsystem +0x1b5 writers: init/clear at 0x144d1160c/0x144e08b02/"
            "0x144e0c840/0x144e0966f, clear 0x144e10805, set 0x144e10866 (word "
            "0x100), clear 0x144e10d17 (word), clear 0x144df886e (getter).",
            "true subsystem +0x1d4 writers: clear at 0x144d11624/0x144e08b28/"
            "0x144e0968b/0x144e107fe/0x144e10844/0x144e133a5/0x144e09337(read+"
            "clear); set 1 at 0x144e0e2a7/0x144e0eaf5; plus ctor/method clears.",
            "true subsystem +0x3f0 writers: clear 0x144d11822 (ctor), set 0x144e134b7 "
            "(value from edx arg, gate for +0x3f0==1 challenge state); 0x144df8730 "
            "is a dword clear on an unresolved outer object, not attributed.",
            "sibling ctor-like functions 0x144d11930 (pdata 0x144d11930..0x144d11b9f) "
            "and 0x144d11ba0 (pdata 0x144d11ba0..0x144d11e6a) write +0x1b0/+0x1b4/"
            "+0x1b8/+0x1c0/+0x1c8 but touch no truth fields and are not provably "
            "the subsystem; classified unresolved_other_object, not attributed.",
            "scanner misalignment notes: 0x144e1147a and 0x144e06045 are misaligned "
            "aliases of real stores at 0x144e1147b and 0x144e06046.",
        ],
    }
    outfile = outdir / "progress_subsystem_writers.json"
    outfile.write_text(json.dumps(evidence, indent=1) + "\n", encoding="utf-8")
    print("verdict", verdict, "evidence", outfile)
    return 0 if verdict == "PASS" else 1


if __name__ == "__main__":
    sys.exit(main())
