#!/usr/bin/env python3
"""F6 producer-side probe: subsystem flag writers feeding GetRetryOpenLevelOptions.

Independent follow-up to tools/parity/fix12_agent22_retry_open_level_options.py
(which byte-pins the F6 reader impl 0x144e65a70 and its precedence).  This
probe pins the *writer* side from the same original Shipping exe
(sha256 9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082):

  * Named UFUNCTION entries in .rdata (name pointer + thunk pointer):
      AsyncSaveData                        0x144d1c540 -> stub 0x144e06500
                                           -> impl 0x144e06510
      DeleteSaveData                       0x144d1d8a0 -> 0x144e09660
      PrepareChallengeContinueFromTitle    0x144d26330 -> 0x144e0df20
      PrepareChallengeNewGameFromTitle     0x144d26360 -> 0x144e0e010
      StartChallengeFromTitle              0x144d26360 -> 0x144e0e010
      PrepareNormalContinueFromTitle       0x144d26390 -> 0x144e0e300
      ResetProgressForNewGame              0x144d273e0 -> 0x144e106f0
  * Raw byte anchors at every subsystem flag writer site (offsets +0x1b0..+0x1d4,
    +0x3f0, +0x418/+0x419, +0x41a/+0x41c), plus explicit decoy anchors for
    writes that target the progress object `[subsystem+0x3d8]` (or the result
    of 0x144e09c70) and NOT the subsystem flag block.
  * Direct rel32 E8/E9/0F8x xref scan in .text for the reset/prepare/delete/
    retry functions: ResetProgressForNewGame tail-jumps to the challenge reset
    helper 0x144e0e970; 0x144e13420 is the only pinned writer of +0x3f0 and has
    exactly three callers (0x144e0dfe8 dl=1, 0x144e0e049 dl=1, 0x144e0e3c5
    tail-jmp dl=0).
  * Deterministic post-ResetProgressForNewGame outcome table: model of the
    pinned ResetProgressForNewGame + helper control flow feeding the pinned F6
    reader precedence (challenge +0x3f0==1 -> "", +0x1b7 -> From=Continue?,
    +0x1d4/+0x1b5 -> "", else From=NewGame?).  Only static control flow is
    claimed; names for save-state fields +0x1b0/+0x1b4/+0x1b6/+0x1c8 are not
    asserted.
  * Optional Capstone pass (independent of the stdlib anchors): disassembles
    the pinned chunks, scans every memory operand with a flag-block
    displacement and checks the write-VA set per function against the pinned
    expectation; emits annotated disassembly text when requested.

Usage (from repo root):
  python tools/parity/fix12_agent40_retry_writers_probe.py \
      --exe C:/dgps4-cache/original/PUKEY_GODDESS_SHOT_TRICK/Binaries/Win64/PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe \
      --json-out reports/evidence/fix12/agent-40/retry_writers_probe.json \
      --disasm-out reports/evidence/fix12/agent-40/retry_writers_disasm.txt
  python tools/parity/fix12_agent40_retry_writers_probe.py --check <evidence.json>
  python tools/parity/fix12_agent40_retry_writers_probe.py --check-offline <evidence.json>

Exit code 0 only when every pinned table/byte/call/xref/pdata/model check
passes.  Deterministic output: no timestamps, no absolute paths in the JSON.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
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
PIN_IMAGE_BASE = 0x140000000
SCHEMA = "dgps4.fix12.retry_writers_probe/1"

# name/pointer table entries in .rdata: entry_va holds (name_ptr, thunk_ptr).
NAMED_ENTRIES = [
    # name, entry_va, name_str_va, thunk_va, expected call target
    ("AsyncSaveData", 0x1479193D0, 0x1478EADD8, 0x144D1C540, 0x144E06500),
    ("DeleteSaveData", 0x147919430, 0x1478ECF70, 0x144D1D8A0, 0x144E09660),
    ("PrepareChallengeContinueFromTitle", 0x1479199D0, 0x1478E7C38, 0x144D26330, 0x144E0DF20),
    ("PrepareChallengeNewGameFromTitle", 0x1479199E0, 0x1478E8540, 0x144D26360, 0x144E0E010),
    ("StartChallengeFromTitle", 0x147919B90, 0x1478F1DD0, 0x144D26360, 0x144E0E010),
    ("PrepareNormalContinueFromTitle", 0x1479199F0, 0x1478E8C90, 0x144D26390, 0x144E0E300),
    ("ResetProgressForNewGame", 0x147919AA0, 0x1478EBD80, 0x144D273E0, 0x144E106F0),
]

# Stub and impl for AsyncSaveData.
ASYNC_STUB_VA = 0x144E06500
ASYNC_IMPL_VA = 0x144E06510

# ResetProgressForNewGame .pdata chunk chain (9 chunks, contiguous).
RESET_CHUNKS = [
    (0x144E106F0, 0x144E10780), (0x144E10780, 0x144E10844),
    (0x144E10844, 0x144E10CD2), (0x144E10CD2, 0x144E10CF1),
    (0x144E10CF1, 0x144E10D07), (0x144E10D07, 0x144E114E3),
    (0x144E114E3, 0x144E114FD), (0x144E114FD, 0x144E1152D),
    (0x144E1152D, 0x144E1153A),
]

# Expected .pdata chunks for the other pinned functions.
EXPECTED_CHUNKS = {
    "ResetProgressForNewGame": RESET_CHUNKS,
    "helper_144e0e090": [(0x144E0E090, 0x144E0E152), (0x144E0E152, 0x144E0E195),
                         (0x144E0E195, 0x144E0E2F8)],
    "challenge_reset_144e0e970": [(0x144E0E970, 0x144E0EB48)],
    "set_challenge_flag_144e13420": [(0x144E13420, 0x144E13454), (0x144E13454, 0x144E1353F),
                                     (0x144E1353F, 0x144E13556), (0x144E13556, 0x144E13587)],
    "DeleteSaveData_144e09660": [(0x144E09660, 0x144E096C2), (0x144E096C2, 0x144E09749),
                                  (0x144E09749, 0x144E09769), (0x144E09769, 0x144E09776)],
    "PrepareChallengeContinue_144e0df20": [(0x144E0DF20, 0x144E0E002)],
    "PrepareChallengeNewGame_144e0e010": [(0x144E0E010, 0x144E0E08C)],
    "PrepareNormalContinue_144e0e300": [(0x144E0E300, 0x144E0E3E4)],
    "AsyncSaveData_144e06510": [(0x144E06510, 0x144E06618), (0x144E06618, 0x144E06909),
                                (0x144E06909, 0x144E069AF), (0x144E069AF, 0x144E069E9),
                                (0x144E069E9, 0x144E06A1E)],
}

# Raw-byte anchors.  Every hex string was read from the pinned exe.
BYTE_ANCHORS = [
    # --- ResetProgressForNewGame 0x144e106f0 ---
    (0x144E10700, "33f6", "Reset: xor esi,esi (zero reg used for all clears)"),
    (0x144E10711, "80bff003000001", "Reset: cmp byte[rdi+0x3f0],1 (challenge test)"),
    (0x144E10727, "e944e2ffff", "Reset: jmp 0x144e0e970 (challenge reset helper)"),
    (0x144E1072c, "4038b718040000", "Reset: cmp byte[rdi+0x418],sil (blocker 1)"),
    (0x144E10739, "4038b719040000", "Reset: cmp byte[rdi+0x419],sil (blocker 2)"),
    (0x144E10746, "8b97b0010000", "Reset: mov edx,dword[rdi+0x1b0] (save-state value)"),
    (0x144E10750, "6689b7b6010000", "Reset: mov word[rdi+0x1b6],si (clear +0x1b6/+0x1b7)"),
    (0x144E1075a, "4088b7b8010000", "Reset: mov byte[rdi+0x1b8],sil"),
    (0x144E10761, "4889b7c8010000", "Reset: mov qword[rdi+0x1c8],rsi"),
    (0x144E10768, "89b7b0010000", "Reset: mov dword[rdi+0x1b0],esi"),
    (0x144E1076e, "e81dd9ffff", "Reset: call 0x144e0e090 (apply level value)"),
    (0x144E10773, "b001", "Reset: mov al,1 (return true after +0x1b0 branch)"),
    (0x144E1077f, "c3", "Reset: ret (end of +0x1b0 branch)"),
    (0x144E10788, "4038b7b6010000", "Reset: cmp byte[rdi+0x1b6],sil (continue gate)"),
    (0x144E10795, "488b87c8010000", "Reset: mov rax,qword[rdi+0x1c8] (pending save)"),
    (0x144E107d9, "a900002010", "Reset: test eax,0x10200000 (tag filter)"),
    (0x144E107f5, "66c787b60100000001", "Reset: mov word[rdi+0x1b6],0x0100 (+0x1b6=0,+0x1b7=1)"),
    (0x144E107fe, "4088b7d4010000", "Reset: mov byte[rdi+0x1d4],sil (0)"),
    (0x144E10805, "4088b7b5010000", "Reset: mov byte[rdi+0x1b5],sil (0)"),
    (0x144E1080c, "4088b7b8010000", "Reset: mov byte[rdi+0x1b8],sil (0)"),
    (0x144E10813, "e86857ffff", "Reset: call 0x144e05f80"),
    (0x144E10828, "4889b7c8010000", "Reset: mov qword[rdi+0x1c8],rsi (0)"),
    (0x144E1082f, "b001", "Reset: mov al,1 (shared return-true label)"),
    (0x144E10844, "4088b7d4010000", "Reset chunkB: mov byte[rdi+0x1d4],sil (0)"),
    (0x144E1084b, "4088b7b7010000", "Reset chunkB: mov byte[rdi+0x1b7],sil (0)"),
    (0x144E10852, "4038b7b4010000", "Reset chunkB: cmp byte[rdi+0x1b4],sil"),
    (0x144E10866, "66c787b40100000001", "Reset chunkB: mov word[rdi+0x1b4],0x0100 (+0x1b4=0,+0x1b5=1)"),
    (0x144E10C98, "c6871c04000001", "Reset chunkB: mov byte[rdi+0x41c],1"),
    (0x144E10CA9, "4889b7c8010000", "Reset chunkB(1b4==0): mov qword[rdi+0x1c8],rsi (0)"),
    (0x144E10CB0, "4889b7c0010000", "Reset chunkB(1b4==0): mov qword[rdi+0x1c0],rsi (0)"),
    (0x144E10D17, "6689b7b5010000", "Reset chunkB(1b4==0): mov word[rdi+0x1b5],si (clear +0x1b5/+0x1b6)"),
    (0x144E1152D, "32c0", "Reset early exit 0x144e1152d: xor al,al (return false)"),
    # --- helper 0x144e0e090 ---
    (0x144E0E0A0, "80b91804000000", "helper090: cmp byte[rcx+0x418],0"),
    (0x144E0E0B0, "80b91904000000", "helper090: cmp byte[rcx+0x419],0"),
    (0x144E0E0BD, "83fa01", "helper090: cmp edx,1 (level value lower bound)"),
    (0x144E0E0C6, "488b89d0020000", "helper090: mov rcx,[rcx+0x2d0] (cap source)"),
    (0x144E0E0D5, "8b8120010000", "helper090: mov eax,[rcx+0x120] (level cap)"),
    (0x144E0E0E7, "0f4cc7", "helper090: cmovl eax,edi (cap = max(1, cap))"),
    (0x144E0E0EC, "0f8ff3010000", "helper090: jg 0x144e0e2e5 (bounds fail exit)"),
    (0x144E0E1A5, "c6831a04000001", "helper090: mov byte[rbx+0x41a],1 (non-F6 flag)"),
    (0x144E0E200, "c6831a04000001", "helper090: mov byte[rbx+0x41a],1 (non-F6 flag)"),
    (0x144E0E2A0, "c6831c04000001", "helper090: mov byte[rbx+0x41c],1"),
    (0x144E0E2A7, "c683d401000001", "helper090: mov byte[rbx+0x1d4],1"),
    (0x144E0E2BE, "c6831a04000001", "helper090: mov byte[rbx+0x41a],1"),
    (0x144E0E2D2, "b001", "helper090: mov al,1 (success)"),
    (0x144E0E2ED, "32c0", "helper090 early exit 0x144e0e2e5: xor al,al (no flag writes)"),
    # --- challenge reset helper 0x144e0e970 ---
    (0x144E0E992, "80bbf003000001", "challenge_reset: cmp byte[rbx+0x3f0],1"),
    (0x144E0E99F, "388319040000", "challenge_reset: cmp byte[rbx+0x419],al"),
    (0x144E0E9F2, "e8e9a0ffff", "challenge_reset: call 0x144e08ae0 (clear subsystem flags)"),
    (0x144E0EAF5, "c683d401000001", "challenge_reset: mov byte[rbx+0x1d4],1"),
    (0x144E0EB0C, "c6831a04000001", "challenge_reset: mov byte[rbx+0x41a],1"),
    (0x144E0EB20, "b001", "challenge_reset: mov al,1 (success)"),
    (0x144E0EB39, "32c0", "challenge_reset guard fail 0x144e0eb34: xor al,al"),
    (0x144E0EB47, "c3", "challenge_reset guard fail: ret"),
    # --- flag clear helper 0x144e08ae0 ---
    (0x144E08AF8, "4533ff", "clear_flags: xor r15d,r15d"),
    (0x144E08AFB, "c6811c04000000", "clear_flags: mov byte[rcx+0x41c],0"),
    (0x144E08B02, "4c89b9b0010000", "clear_flags: mov qword[rcx+0x1b0],r15 (clears +0x1b0..+0x1b7)"),
    (0x144E08B10, "4488b9b8010000", "clear_flags: mov byte[rcx+0x1b8],r15b"),
    (0x144E08B1A, "4c89b9c8010000", "clear_flags: mov qword[rcx+0x1c8],r15"),
    (0x144E08B21, "4c89b9c0010000", "clear_flags: mov qword[rcx+0x1c0],r15"),
    (0x144E08B28, "4488b9d4010000", "clear_flags: mov byte[rcx+0x1d4],r15b"),
    # --- +0x3f0 writer 0x144e13420 ---
    (0x144E13428, "80b91904000000", "writer3f0: cmp byte[rcx+0x419],0 (guard)"),
    (0x144E13444, "0fb681f0030000", "writer3f0: movzx eax,byte[rcx+0x3f0] (same-value short circuit)"),
    (0x144E1344E, "0f8429010000", "writer3f0: je 0x144e1357d (unchanged -> return true)"),
    (0x144E134B2, "e82956ffff", "writer3f0: call 0x144e08ae0 (clear flags before setting)"),
    (0x144E134B7, "4088abf0030000", "writer3f0: mov byte[rbx+0x3f0],bpl (ONLY pinned +0x3f0 writer)"),
    (0x144E134DE, "48893e", "writer3f0: mov [rsi],rdi ([rbx+0x3d8]=new progress)"),
    (0x144E1353F, "b201", "writer3f0: mov dl,1"),
    (0x144E13544, "e817e5ffff", "writer3f0: call 0x144e11a60"),
    (0x144E13556, "3883f0030000", "writer3f0: cmp byte[rbx+0x3f0],al (read only)"),
    (0x144E1356A, "8b80b4010000", "writer3f0: mov eax,[rax+0x1b4] (progress obj read, NOT flag)"),
    (0x144E13570, "898360020000", "writer3f0: mov [rbx+0x260],eax"),
    (0x144E13576, "c6833202000000", "writer3f0: mov byte[rbx+0x232],0"),
    (0x144E1357D, "b001", "writer3f0: mov al,1 (return true)"),
    # --- DeleteSaveData 0x144e09660 ---
    (0x144E0966A, "33ed", "DeleteSaveData: xor ebp,ebp"),
    (0x144E0966F, "4889a9b0010000", "DeleteSaveData: mov qword[rcx+0x1b0],rbp (clears +0x1b0..+0x1b7)"),
    (0x144E09676, "4088a9b8010000", "DeleteSaveData: mov byte[rcx+0x1b8],bpl"),
    (0x144E0967D, "4889a9c8010000", "DeleteSaveData: mov qword[rcx+0x1c8],rbp"),
    (0x144E09684, "4889a9c0010000", "DeleteSaveData: mov qword[rcx+0x1c0],rbp"),
    (0x144E0968B, "4088a9d4010000", "DeleteSaveData: mov byte[rcx+0x1d4],bpl (0)"),
    (0x144E096AC, "80b9f003000001", "DeleteSaveData: cmp byte[rcx+0x3f0],1"),
    (0x144E096B5, "e8464c0000", "DeleteSaveData: call 0x144e0e300 (PrepareNormalContinue)"),
    # --- Prepare*FromTitle ---
    (0x144E0DF47, "80bbf003000001", "PrepareChallengeContinue: cmp byte[rbx+0x3f0],1"),
    (0x144E0DFE3, "b201", "PrepareChallengeContinue: mov dl,1"),
    (0x144E0DFE8, "e833540000", "PrepareChallengeContinue: call 0x144e13420 (dl=1)"),
    (0x144E0E022, "80bb1904000000", "PrepareChallengeNewGame: cmp byte[rbx+0x419],0"),
    (0x144E0E02B, "80bb1804000000", "PrepareChallengeNewGame: cmp byte[rbx+0x418],0"),
    (0x144E0E044, "b201", "PrepareChallengeNewGame: mov dl,1"),
    (0x144E0E049, "e8d2530000", "PrepareChallengeNewGame: call 0x144e13420 (dl=1)"),
    (0x144E0E055, "e816090000", "PrepareChallengeNewGame: call 0x144e0e970 (challenge reset)"),
    (0x144E0E05E, "33d2", "PrepareChallengeNewGame: xor edx,edx"),
    (0x144E0E063, "e8a884ffff", "PrepareChallengeNewGame: call 0x144e06510 (AsyncSaveData dl=0)"),
    (0x144E0E326, "3883f0030000", "PrepareNormalContinue: cmp byte[rbx+0x3f0],al (al=0)"),
    (0x144E0E3B6, "33d2", "PrepareNormalContinue: xor edx,edx (dl=0)"),
    (0x144E0E3C5, "e956500000", "PrepareNormalContinue: jmp 0x144e13420 (tail, dl=0)"),
    # --- AsyncSaveData stub + impl ---
    (0x144E06500, "b201", "AsyncSaveData stub: mov dl,1"),
    (0x144E06502, "e909000000", "AsyncSaveData stub: jmp 0x144e06510"),
    (0x144E065AF, "4038abf0030000", "AsyncSaveData impl: cmp byte[rbx+0x3f0],bpl (read only)"),
    (0x144E067F6, "4038ab1c040000", "AsyncSaveData impl: cmp byte[rbx+0x41c],bpl (read only)"),
    # Decoys: progress object / other object writes with flag-like offsets.
    (0x144E066A4, "488b8bd8030000", "DECOY ctx: AsyncSaveData rcx=[rbx+0x3d8] (progress obj)"),
    (0x144E066B1, "8981c0010000", "DECOY: [progress+0x1c0] write (not subsystem)"),
    (0x144E066D7, "8981c8010000", "DECOY: [progress+0x1c8] write (not subsystem)"),
    (0x144E0675C, "8881b1010000", "DECOY: [progress+0x1b1] write (not subsystem)"),
    (0x144E06770, "8881b2010000", "DECOY: [progress+0x1b2] write (not subsystem)"),
    (0x144E06789, "8988b4010000", "DECOY: [0x144e09c70() + 0x1b4] write (not subsystem)"),
    (0x144E0687D, "8981d4010000", "DECOY: [progress+0x1d4] write (not subsystem)"),
    (0x144E10975, "8981c8010000", "DECOY: Reset chunkB [progress+0x1c8] write"),
    (0x144E109A9, "8981c0010000", "DECOY: Reset chunkB [progress+0x1c0] write"),
    (0x144E10B07, "8881b1010000", "DECOY: Reset chunkB [progress+0x1b1] write"),
    (0x144E10B22, "8881b2010000", "DECOY: Reset chunkB [progress+0x1b2] write"),
    (0x144E10B63, "8981d4010000", "DECOY: Reset chunkB [progress+0x1d4] write"),
    (0x144E10B8A, "8981b4010000", "DECOY: Reset chunkB [progress+0x1b4] write"),
    (0x144E1147B, "8888b0010000", "DECOY: Reset tail [progress+0x1b0] write"),
    (0x144E1148E, "8981b4010000", "DECOY: Reset tail [progress+0x1b4] write"),
    (0x144E0EA8A, "8888b8010000", "DECOY: challenge_reset [progress+0x1b8] write (not subsystem)"),
]

# Relative call/jmp checks: (site_va, kind, expected_target, desc)
CALL_CHECKS = [
    # thunk -> impl/stub
    (0x144D1C55E, "call", 0x144E06500, "thunk 0x144d1c540 AsyncSaveData -> stub 0x144e06500"),
    (0x144D1D8BE, "call", 0x144E09660, "thunk 0x144d1d8a0 DeleteSaveData -> impl"),
    (0x144D2634E, "call", 0x144E0DF20, "thunk 0x144d26330 PrepareChallengeContinue -> impl"),
    (0x144D2637E, "call", 0x144E0E010, "thunk 0x144d26360 PrepareChallengeNewGame/StartChallenge -> impl"),
    (0x144D263AE, "call", 0x144E0E300, "thunk 0x144d26390 PrepareNormalContinue -> impl"),
    (0x144D273FE, "call", 0x144E106F0, "thunk 0x144d273e0 ResetProgressForNewGame -> impl"),
    # AsyncSaveData stub jmp
    (0x144E06502, "jmp", 0x144E06510, "AsyncSaveData stub -> impl 0x144e06510"),
    # ResetProgressForNewGame internal calls/jumps
    (0x144E10708, "call", 0x144480680, "Reset -> ShippingDemoFlag 0x144480680"),
    (0x144E10727, "jmp", 0x144E0E970, "Reset challenge branch -> helper 0x144e0e970"),
    (0x144E1076E, "call", 0x144E0E090, "Reset +0x1b0 branch -> helper 0x144e0e090"),
    (0x144E10813, "call", 0x144E05F80, "Reset continue-accept -> 0x144e05f80"),
    # helper interactions
    (0x144E0E9F2, "call", 0x144E08AE0, "challenge_reset -> clear_flags 0x144e08ae0"),
    (0x144E134B2, "call", 0x144E08AE0, "writer3f0 -> clear_flags 0x144e08ae0"),
    (0x144E0E055, "call", 0x144E0E970, "PrepareChallengeNewGame -> challenge_reset"),
    (0x144E0E063, "call", 0x144E06510, "PrepareChallengeNewGame -> AsyncSaveData impl (dl=0)"),
    (0x144E096B5, "call", 0x144E0E300, "DeleteSaveData -> PrepareNormalContinue"),
    # 0x3f0 writer callers (all three xrefs)
    (0x144E0DFE8, "call", 0x144E13420, "PrepareChallengeContinue -> writer3f0 (dl=1)"),
    (0x144E0E049, "call", 0x144E13420, "PrepareChallengeNewGame -> writer3f0 (dl=1)"),
    (0x144E0E3C5, "jmp", 0x144E13420, "PrepareNormalContinue -> writer3f0 tail-jmp (dl=0)"),
]

# Direct rel32 xref expectations (E8/E9/0F8x scan over .text).  Each entry maps
# target VA -> (mode, list of (site_va, opcode_kind)).  mode "exact" requires
# set equality; "superset" requires all listed sites present (extra listed).
XREF_EXPECT = {
    0x144E13420: ("exact", [(0x144E0DFE8, "call"), (0x144E0E049, "call"), (0x144E0E3C5, "jmp")]),
    0x144E0DF20: ("exact", [(0x144D2634E, "call")]),
    0x144E0E010: ("exact", [(0x144D2637E, "call")]),
    0x144E0E300: ("superset", [(0x144D263AE, "call"), (0x144E096B5, "call"), (0x144E13383, "call")]),
    0x144E09660: ("superset", [(0x144D1D8BE, "call")]),
    0x144E0E970: ("superset", [(0x144E0E055, "call"), (0x144E10727, "jmp")]),
    0x144E106F0: ("superset", [(0x144D273FE, "call"), (0x144E133C1, "call"), (0x144E6600D, "call")]),
    0x144E06500: ("superset", [(0x144D1C55E, "call")]),
    0x144E06510: ("superset", [(0x144E0E063, "call")]),
    0x144E08AE0: ("superset", [(0x144E0E9F2, "call"), (0x144E134B2, "call")]),
}

FLAG_OFFSETS = [0x1B0, 0x1B1, 0x1B2, 0x1B3, 0x1B4, 0x1B5, 0x1B6, 0x1B7,
                0x1B8, 0x1C0, 0x1C8, 0x1D4, 0x3F0, 0x418, 0x419, 0x41A, 0x41C]
# Ranges whose memory operands with FLAG_OFFSETS displacements are audited.
SCAN_RANGES = {
    "ResetProgressForNewGame": RESET_CHUNKS,
    "helper_144e0e090": EXPECTED_CHUNKS["helper_144e0e090"],
    "challenge_reset_144e0e970": EXPECTED_CHUNKS["challenge_reset_144e0e970"],
    "clear_flags_144e08ae0": [(0x144E08AE0, 0x144E08C30)],
    "set_challenge_flag_144e13420": EXPECTED_CHUNKS["set_challenge_flag_144e13420"],
    "DeleteSaveData_144e09660": EXPECTED_CHUNKS["DeleteSaveData_144e09660"],
    "PrepareChallengeContinue_144e0df20": EXPECTED_CHUNKS["PrepareChallengeContinue_144e0df20"],
    "PrepareChallengeNewGame_144e0e010": EXPECTED_CHUNKS["PrepareChallengeNewGame_144e0e010"],
    "PrepareNormalContinue_144e0e300": EXPECTED_CHUNKS["PrepareNormalContinue_144e0e300"],
    "AsyncSaveData_144e06510": EXPECTED_CHUNKS["AsyncSaveData_144e06510"],
}
# Expected write VA sets (mov with memory destination) for the optional
# Capstone audit.  Includes decoy writes to non-subsystem objects.
EXPECTED_WRITE_VAS = {
    "ResetProgressForNewGame": {
        0x144E10750, 0x144E1075A, 0x144E10761, 0x144E10768, 0x144E107F5,
        0x144E107FE, 0x144E10805, 0x144E1080C, 0x144E10828, 0x144E10844,
        0x144E1084B, 0x144E10866, 0x144E10975, 0x144E109A9, 0x144E10B07,
        0x144E10B22, 0x144E10B63, 0x144E10B8A, 0x144E10C98, 0x144E10CA9,
        0x144E10CB0, 0x144E10D17, 0x144E1147B, 0x144E1148E,
    },
    "helper_144e0e090": {0x144E0E1A5, 0x144E0E200, 0x144E0E2A0, 0x144E0E2A7, 0x144E0E2BE},
    "challenge_reset_144e0e970": {0x144E0EA8A, 0x144E0EAF5, 0x144E0EB0C},
    "clear_flags_144e08ae0": {0x144E08AFB, 0x144E08B02, 0x144E08B10,
                              0x144E08B1A, 0x144E08B21, 0x144E08B28},
    "set_challenge_flag_144e13420": {0x144E134B7},
    "DeleteSaveData_144e09660": {0x144E0966F, 0x144E09676, 0x144E0967D,
                                 0x144E09684, 0x144E0968B},
    "PrepareChallengeContinue_144e0df20": set(),
    "PrepareChallengeNewGame_144e0e010": set(),
    "PrepareNormalContinue_144e0e300": set(),
    "AsyncSaveData_144e06510": {0x144E066B1, 0x144E066D7, 0x144E0675C,
                                0x144E06770, 0x144E06789, 0x144E0687D},
}


class PE:
    """Minimal PE32+ parser with RVA<->file-offset mapping (stdlib only)."""

    def __init__(self, path: Path):
        data = path.read_bytes()
        self.data = data
        if data[:2] != b"MZ":
            raise ValueError("not an MZ image")
        e_lfanew = struct.unpack_from("<I", data, 0x3C)[0]
        if data[e_lfanew:e_lfanew + 4] != b"PE\0\0":
            raise ValueError("missing PE signature")
        coff = e_lfanew + 4
        (self.machine, self.nsec, _ts, _sym, _nsym,
         self.opt_size, self.characteristics) = struct.unpack_from("<HHIIIHH", data, coff)
        opt = coff + 20
        if struct.unpack_from("<H", data, opt)[0] != 0x20B:
            raise ValueError("not PE32+")
        self.image_base = struct.unpack_from("<Q", data, opt + 24)[0]
        self.size_of_image = struct.unpack_from("<I", data, opt + 56)[0]
        self.num_rva_and_sizes = struct.unpack_from("<I", data, opt + 108)[0]
        self.data_dirs = [struct.unpack_from("<II", data, opt + 112 + 8 * i)
                          for i in range(min(self.num_rva_and_sizes, 16))]
        sec = opt + self.opt_size
        self.sections = []
        for i in range(self.nsec):
            off = sec + 40 * i
            name = data[off:off + 8].rstrip(b"\0").decode("ascii", "replace")
            vsize, vaddr, rawsize, rawptr = struct.unpack_from("<IIII", data, off + 8)
            self.sections.append(dict(name=name, vsize=vsize, vaddr=vaddr,
                                      rawsize=rawsize, rawptr=rawptr))
        self._pdata = None

    def off_for_va(self, va: int):
        rva = va - self.image_base
        for s in self.sections:
            if s["vaddr"] <= rva < s["vaddr"] + max(s["vsize"], s["rawsize"]):
                delta = rva - s["vaddr"]
                if delta >= s["rawsize"]:
                    return None
                return s["rawptr"] + delta
        return None

    def read_va(self, va: int, n: int):
        off = self.off_for_va(va)
        if off is None or off + n > len(self.data):
            return None
        return self.data[off:off + n]

    def wstr(self, va: int, maxchars: int = 128):
        off = self.off_for_va(va)
        if off is None:
            return None
        out = []
        for i in range(maxchars):
            if off + 2 * i + 2 > len(self.data):
                break
            ch = struct.unpack_from("<H", self.data, off + 2 * i)[0]
            if ch == 0:
                break
            out.append(chr(ch))
        return "".join(out)

    def cstr(self, va: int, maxchars: int = 128):
        off = self.off_for_va(va)
        if off is None:
            return None
        raw = self.data[off:off + maxchars].split(b"\0", 1)[0]
        return raw.decode("ascii", "replace")

    def pdata_chunks(self):
        if self._pdata is not None:
            return self._pdata
        chunks = []
        if len(self.data_dirs) > 3:
            prva, psize = self.data_dirs[3]
            off = self.off_for_va(self.image_base + prva)
            if off is not None:
                for i in range(psize // 12):
                    begin, end, _unwind = struct.unpack_from("<III", self.data, off + 12 * i)
                    chunks.append((self.image_base + begin, self.image_base + end))
        self._pdata = chunks
        return chunks

    def chunks_for_function(self, start_va: int):
        """Reconstruct a contiguous chunked function starting at start_va."""
        by_begin = {b: e for b, e in self.pdata_chunks()}
        out = []
        va = start_va
        while va in by_begin:
            end = by_begin[va]
            out.append((va, end))
            va = end
        return out

    def section_bytes(self, name: str):
        for s in self.sections:
            if s["name"] == name:
                return s, self.data[s["rawptr"]:s["rawptr"] + s["rawsize"]]
        return None, b""

    def scan_xrefs(self, targets):
        """Collect direct rel32 E8/E9/0F8x xrefs in .text to target VAs."""
        sec, text = self.section_bytes(".text")
        wanted = set(targets)
        found = {t: [] for t in targets}
        if not sec or not text:
            return found
        base = self.image_base + sec["vaddr"]
        for m in re.finditer(rb"[\xe8\xe9]", text):
            i = m.start()
            if i + 5 > len(text):
                continue
            tgt = base + i + 5 + struct.unpack_from("<i", text, i + 1)[0]
            if tgt in wanted:
                found[tgt].append({"site_va": hex(base + i),
                                   "kind": "call" if text[i] == 0xE8 else "jmp"})
        for m in re.finditer(rb"\x0f[\x80-\x8f]", text):
            i = m.start()
            if i + 6 > len(text):
                continue
            tgt = base + i + 6 + struct.unpack_from("<i", text, i + 2)[0]
            if tgt in wanted:
                found[tgt].append({"site_va": hex(base + i), "kind": "jcc"})
        for t in found:
            found[t].sort(key=lambda r: int(r["site_va"], 16))
        return found


def rel_target(pe: PE, site_va: int, kind: str):
    if kind == "call":
        raw = pe.read_va(site_va, 5)
        if raw is None or raw[0] != 0xE8:
            return None
        return site_va + 5 + struct.unpack_from("<i", raw, 1)[0]
    if kind == "jmp":
        raw = pe.read_va(site_va, 5)
        if raw is None or raw[0] != 0xE9:
            return None
        return site_va + 5 + struct.unpack_from("<i", raw, 1)[0]
    raise ValueError("unsupported rel kind: %s" % kind)

FLAG_KEYS = ["1b0", "1b1", "1b2", "1b3", "1b4", "1b5", "1b6", "1b7", "1b8",
             "1c0", "1c8", "1d4", "3f0", "418", "419", "41a", "41c"]

SUBSYSTEM_WRITERS = [
    # function, va, bytes_hex, offset, width, action, f6_inputs, note
    ("ResetProgressForNewGame", 0x144E10750, "6689b7b6010000", "0x1b6", 2,
     "word=0x0000 (si)", ["1b7"], "clears +0x1b6 and +0x1b7"),
    ("ResetProgressForNewGame", 0x144E1075A, "4088b7b8010000", "0x1b8", 1,
     "byte=0 (sil)", [], "clears +0x1b8"),
    ("ResetProgressForNewGame", 0x144E10761, "4889b7c8010000", "0x1c8", 8,
     "qword=0 (rsi)", [], "clears pending save pointer +0x1c8"),
    ("ResetProgressForNewGame", 0x144E10768, "89b7b0010000", "0x1b0", 4,
     "dword=0 (esi)", [], "clears save-state value +0x1b0"),
    ("ResetProgressForNewGame", 0x144E107F5, "66c787b60100000001", "0x1b6", 2,
     "word=0x0100", ["1b7"], "continue-accept: +0x1b6=0, +0x1b7=1"),
    ("ResetProgressForNewGame", 0x144E107FE, "4088b7d4010000", "0x1d4", 1,
     "byte=0 (sil)", ["1d4"], "continue-accept clears +0x1d4"),
    ("ResetProgressForNewGame", 0x144E10805, "4088b7b5010000", "0x1b5", 1,
     "byte=0 (sil)", ["1b5"], "continue-accept clears +0x1b5"),
    ("ResetProgressForNewGame", 0x144E1080C, "4088b7b8010000", "0x1b8", 1,
     "byte=0 (sil)", [], "continue-accept clears +0x1b8"),
    ("ResetProgressForNewGame", 0x144E10828, "4889b7c8010000", "0x1c8", 8,
     "qword=0 (rsi)", [], "continue-accept clears +0x1c8"),
    ("ResetProgressForNewGame", 0x144E10844, "4088b7d4010000", "0x1d4", 1,
     "byte=0 (sil)", ["1d4"], "chunkB entry clears +0x1d4"),
    ("ResetProgressForNewGame", 0x144E1084B, "4088b7b7010000", "0x1b7", 1,
     "byte=0 (sil)", ["1b7"], "chunkB entry clears +0x1b7"),
    ("ResetProgressForNewGame", 0x144E10866, "66c787b40100000001", "0x1b4", 2,
     "word=0x0100", ["1b5"], "chunkB +0x1b4!=0: +0x1b4=0, +0x1b5=1"),
    ("ResetProgressForNewGame", 0x144E10C98, "c6871c04000001", "0x41c", 1,
     "byte=1", [], "chunkB +0x1b4!=0 sets +0x41c (non-F6 flag)"),
    ("ResetProgressForNewGame", 0x144E10CA9, "4889b7c8010000", "0x1c8", 8,
     "qword=0 (rsi)", [], "chunkB +0x1b4==0 clears +0x1c8"),
    ("ResetProgressForNewGame", 0x144E10CB0, "4889b7c0010000", "0x1c0", 8,
     "qword=0 (rsi)", [], "chunkB +0x1b4==0 clears +0x1c0"),
    ("ResetProgressForNewGame", 0x144E10D17, "6689b7b5010000", "0x1b5", 2,
     "word=0x0000 (si)", ["1b5"], "chunkB +0x1b4==0 clears +0x1b5 and +0x1b6"),
    ("helper_144e0e090", 0x144E0E1A5, "c6831a04000001", "0x41a", 1,
     "byte=1", [], "non-F6 flag"),
    ("helper_144e0e090", 0x144E0E200, "c6831a04000001", "0x41a", 1,
     "byte=1", [], "non-F6 flag"),
    ("helper_144e0e090", 0x144E0E2A0, "c6831c04000001", "0x41c", 1,
     "byte=1", [], "non-F6 flag"),
    ("helper_144e0e090", 0x144E0E2A7, "c683d401000001", "0x1d4", 1,
     "byte=1", ["1d4"], "success path sets +0x1d4"),
    ("helper_144e0e090", 0x144E0E2BE, "c6831a04000001", "0x41a", 1,
     "byte=1", [], "non-F6 flag"),
    ("challenge_reset_144e0e970", 0x144E0EAF5, "c683d401000001", "0x1d4", 1,
     "byte=1", ["1d4"], "challenge reset sets +0x1d4 after clear_flags"),
    ("challenge_reset_144e0e970", 0x144E0EB0C, "c6831a04000001", "0x41a", 1,
     "byte=1", [], "non-F6 flag"),
    ("clear_flags_144e08ae0", 0x144E08AFB, "c6811c04000000", "0x41c", 1,
     "byte=0", [], "non-F6 flag"),
    ("clear_flags_144e08ae0", 0x144E08B02, "4c89b9b0010000", "0x1b0", 8,
     "qword=0 (r15)", ["1b5", "1b7"], "clears +0x1b0..+0x1b7"),
    ("clear_flags_144e08ae0", 0x144E08B10, "4488b9b8010000", "0x1b8", 1,
     "byte=0 (r15b)", [], "clears +0x1b8"),
    ("clear_flags_144e08ae0", 0x144E08B1A, "4c89b9c8010000", "0x1c8", 8,
     "qword=0 (r15)", [], "clears +0x1c8"),
    ("clear_flags_144e08ae0", 0x144E08B21, "4c89b9c0010000", "0x1c0", 8,
     "qword=0 (r15)", [], "clears +0x1c0"),
    ("clear_flags_144e08ae0", 0x144E08B28, "4488b9d4010000", "0x1d4", 1,
     "byte=0 (r15b)", ["1d4"], "clears +0x1d4"),
    ("set_challenge_flag_144e13420", 0x144E134B7, "4088abf0030000", "0x3f0", 1,
     "byte=bpl", ["3f0"], "only pinned +0x3f0 writer; callers dl=1,1,0"),
    ("DeleteSaveData_144e09660", 0x144E0966F, "4889a9b0010000", "0x1b0", 8,
     "qword=0 (rbp)", ["1b5", "1b7"], "clears +0x1b0..+0x1b7"),
    ("DeleteSaveData_144e09660", 0x144E09676, "4088a9b8010000", "0x1b8", 1,
     "byte=0 (bpl)", [], "clears +0x1b8"),
    ("DeleteSaveData_144e09660", 0x144E0967D, "4889a9c8010000", "0x1c8", 8,
     "qword=0 (rbp)", [], "clears +0x1c8"),
    ("DeleteSaveData_144e09660", 0x144E09684, "4889a9c0010000", "0x1c0", 8,
     "qword=0 (rbp)", [], "clears +0x1c0"),
    ("DeleteSaveData_144e09660", 0x144E0968B, "4088a9d4010000", "0x1d4", 1,
     "byte=0 (bpl)", ["1d4"], "clears +0x1d4"),
]

DECOY_WRITES = [
    # function, va, bytes_hex, target_object, note
    ("ResetProgressForNewGame", 0x144E10975, "8981c8010000", "[subsystem+0x3d8]+0x1c8",
     "rcx=[rdi+0x3d8] at 0x144e10968 (progress object)"),
    ("ResetProgressForNewGame", 0x144E109A9, "8981c0010000", "[subsystem+0x3d8]+0x1c0",
     "rcx=[rdi+0x3d8] at 0x144e1099c (progress object)"),
    ("ResetProgressForNewGame", 0x144E10B07, "8881b1010000", "[subsystem+0x3d8]+0x1b1",
     "rcx=[rdi+0x3d8] at 0x144e10af9 (progress object)"),
    ("ResetProgressForNewGame", 0x144E10B22, "8881b2010000", "[subsystem+0x3d8]+0x1b2",
     "rcx=[rdi+0x3d8] at 0x144e10b14 (progress object)"),
    ("ResetProgressForNewGame", 0x144E10B63, "8981d4010000", "[subsystem+0x3d8]+0x1d4",
     "rcx=[rdi+0x3d8] at 0x144e10b5c (progress object)"),
    ("ResetProgressForNewGame", 0x144E10B8A, "8981b4010000", "[subsystem+0x3d8]+0x1b4",
     "rcx=[rdi+0x3d8] at 0x144e10b7d (progress object)"),
    ("ResetProgressForNewGame", 0x144E1147B, "8888b0010000", "[subsystem+0x3d8]+0x1b0",
     "rax=[rdi+0x3d8] at 0x144e1146f (progress object)"),
    ("ResetProgressForNewGame", 0x144E1148E, "8981b4010000", "[subsystem+0x3d8]+0x1b4",
     "rcx=[rdi+0x3d8] at 0x144e11481 (progress object)"),
    ("challenge_reset_144e0e970", 0x144E0EA8A, "8888b8010000", "[subsystem+0x3d8]+0x1b8",
     "rax=[rbx+0x3d8] at 0x144e0ea78 (progress object)"),
    ("AsyncSaveData_144e06510", 0x144E066B1, "8981c0010000", "[subsystem+0x3d8]+0x1c0",
     "rcx=[rbx+0x3d8] at 0x144e066a4 (progress object)"),
    ("AsyncSaveData_144e06510", 0x144E066D7, "8981c8010000", "[subsystem+0x3d8]+0x1c8",
     "rcx=[rbx+0x3d8] at 0x144e066ca (progress object)"),
    ("AsyncSaveData_144e06510", 0x144E0675C, "8881b1010000", "[subsystem+0x3d8]+0x1b1",
     "rcx=[rbx+0x3d8] at 0x144e0674e (progress object)"),
    ("AsyncSaveData_144e06510", 0x144E06770, "8881b2010000", "[subsystem+0x3d8]+0x1b2",
     "rcx=[rbx+0x3d8] at 0x144e06762 (progress object)"),
    ("AsyncSaveData_144e06510", 0x144E06789, "8988b4010000", "[0x144e09c70()]+0x1b4",
     "rax = return of 0x144e09c70 at 0x144e06779 (non-subsystem object)"),
    ("AsyncSaveData_144e06510", 0x144E0687D, "8981d4010000", "[subsystem+0x3d8]+0x1d4",
     "rcx=[rbx+0x3d8] at 0x144e06876 (progress object)"),
]

NO_WRITER_FUNCTIONS = [
    ("PrepareChallengeContinue_144e0df20", "reads +0x419, +0x3f0 only; calls writer3f0 with dl=1"),
    ("PrepareChallengeNewGame_144e0e010", "reads +0x419, +0x418 only; calls writer3f0 dl=1 and challenge_reset"),
    ("PrepareNormalContinue_144e0e300", "reads +0x419, +0x3f0 (returns true unchanged if +0x3f0==0); tail-jumps writer3f0 dl=0"),
    ("AsyncSaveData_144e06510", "reads +0x3f0 (0x144e065af) and +0x41c (0x144e067f6) only; flag-like offset writes go to progress/other object"),
]

RESIDUAL_LIMITS = [
    "No live original runtime capture (B_RUNTIME_CAPTURE) here: outcome table is a static control-flow model of the pinned bytes.",
    "Gameplay semantics/names for save-state fields +0x1b0/+0x1b4/+0x1b6/+0x1c8 are not recovered; only reads/writes/tests are modeled.",
    "ShowGrowthScreenLeftOnly body (B_SHOW_GROWTH_LEFT) remains unresolved.",
    "Direct rel32 xref scan covers E8/E9/0F8x in .text only; short rel8 jumps (e.g. 0x144e0963a -> 0x144e09660), indirect calls, vtables and function-pointer tables were not enumerated.",
    "Tag lookup at 0x144e107a5..0x144e107d9 is modeled as boolean (tag_word & 0x10200000) != 0; the tag table source was not resolved further.",
]


def zero_flags():
    return {k: 0 for k in FLAG_KEYS}


def normalize_flags(flags):
    f = zero_flags()
    for k, v in (flags or {}).items():
        if k not in f:
            raise ValueError("unknown flag key: %s" % k)
        f[k] = int(v)
    return f


def evaluate_f6(flags, has_gi=True, has_subsystem=True, demo=False):
    """F6 reader precedence from 0x144e65a70 (byte-pinned by agent22 probe)."""
    f = normalize_flags(flags)
    if not has_gi or not has_subsystem:
        return "From=NewGame?"
    if (not demo) and (f["3f0"] & 0xFF) == 1:
        return ""
    if f["1b7"] & 0xFF:
        return "From=Continue?"
    if (f["1d4"] & 0xFF) or (f["1b5"] & 0xFF):
        return ""
    return "From=NewGame?"


def reset_model(flags0, progress_present=True, tag_word=0,
                e090_bounds_ok=True, demo=False):
    """Model ResetProgressForNewGame 0x144e106f0 + helpers from pinned bytes."""
    f = normalize_flags(flags0)
    if (not demo) and (f["3f0"] & 0xFF) == 1:
        # 0x144e10727 jmp 0x144e0e970 (challenge reset helper)
        if (f["419"] & 0xFF) == 0 and progress_present:
            # call 0x144e08ae0: clear flags; then set +0x1d4=1, +0x41a=1
            for k in ("1b0", "1b1", "1b2", "1b3", "1b4", "1b5", "1b6", "1b7",
                      "1b8", "1c8", "1c0", "1d4", "41c"):
                f[k] = 0
            f["1d4"] = 1
            f["41a"] = 1
            return {"returned": True, "path": "challenge_reset_0x144e0e970",
                    "e090_applied": False, "flags": f}
        return {"returned": False, "path": "challenge_reset_guard_fail_0x144e0eb34",
                "e090_applied": False, "flags": f}
    if (f["418"] & 0xFF) != 0 or (f["419"] & 0xFF) != 0:
        # 0x144e1152d: xor al,al; ret (no writes)
        return {"returned": False, "path": "early_exit_0x144e1152d",
                "e090_applied": False, "flags": f}
    if f["1b0"] != 0:
        # 0x144e10750..0x144e1076e: clear +0x1b6/+0x1b7, +0x1b8, +0x1c8, +0x1b0
        f["1b6"] = 0
        f["1b7"] = 0
        f["1b8"] = 0
        f["1c8"] = 0
        f["1b0"] = 0
        if e090_bounds_ok:
            # helper 0x144e0e090 success path: +0x41c=1, +0x1d4=1, +0x41a=1
            f["41c"] = 1
            f["1d4"] = 1
            f["41a"] = 1
            return {"returned": True, "path": "save_state_1b0_e090_ok",
                    "e090_applied": True, "flags": f}
        return {"returned": True, "path": "save_state_1b0_e090_bounds_fail",
                "e090_applied": False, "flags": f}
    if (f["1b6"] & 0xFF) != 0 and f["1c8"] != 0 and (tag_word & 0x10200000) == 0:
        # 0x144e107f5..0x144e10828 continue-accept
        f["1b6"] = 0
        f["1b7"] = 1  # word[+0x1b6] = 0x0100
        f["1d4"] = 0
        f["1b5"] = 0
        f["1b8"] = 0
        f["1c8"] = 0
        return {"returned": True, "path": "continue_accept_0x144e107e0",
                "e090_applied": False, "flags": f}
    # chunkB 0x144e10844
    f["1d4"] = 0
    f["1b7"] = 0
    if f["1b4"] != 0:
        f["1b4"] = 0
        f["1b5"] = 1  # word[+0x1b4] = 0x0100
        f["41c"] = 1
        return {"returned": True, "path": "chunkB_1b4_nonzero",
                "e090_applied": False, "flags": f}
    f["1c8"] = 0
    f["1c0"] = 0
    f["1b5"] = 0
    f["1b6"] = 0  # word[+0x1b5] = 0
    return {"returned": True, "path": "chunkB_1b4_zero",
            "e090_applied": False, "flags": f}


# Post-reset outcome cases in G10 order (ResetProgressForNewGame ->
# AsyncSaveData -> bStartNewGame=!challenge_choice_only -> GetRetryOpenLevelOptions).
OUTCOME_CASES = [
    dict(name="challenge_reset_clears_and_sets_1d4",
         flags={"3f0": 1, "1b4": 1, "1b5": 1, "1b6": 1, "1b7": 1, "1b8": 1,
                "1c0": 1, "1c8": 1, "1d4": 1, "41c": 1},
         progress_present=True, tag_word=0, e090_bounds_ok=True,
         expect_return=True, expect_path="challenge_reset_0x144e0e970",
         expect_outcome="",
         expect_flags={"3f0": 1, "1b4": 0, "1b5": 0, "1b6": 0, "1b7": 0,
                       "1b8": 0, "1c0": 0, "1c8": 0, "1d4": 1, "41c": 0, "41a": 1}),
    dict(name="challenge_reset_progress_null_guard",
         flags={"3f0": 1, "1d4": 0}, progress_present=False, tag_word=0,
         e090_bounds_ok=True, expect_return=False,
         expect_path="challenge_reset_guard_fail_0x144e0eb34", expect_outcome="",
         expect_flags={"3f0": 1, "1d4": 0}),
    dict(name="challenge_reset_419_guard",
         flags={"3f0": 1, "419": 1, "1d4": 1}, progress_present=True, tag_word=0,
         e090_bounds_ok=True, expect_return=False,
         expect_path="challenge_reset_guard_fail_0x144e0eb34", expect_outcome="",
         expect_flags={"3f0": 1, "419": 1, "1d4": 1}),
    dict(name="early_exit_418",
         flags={"418": 1}, progress_present=True, tag_word=0, e090_bounds_ok=True,
         expect_return=False, expect_path="early_exit_0x144e1152d",
         expect_outcome="From=NewGame?", expect_flags={"418": 1, "3f0": 0}),
    dict(name="early_exit_418_prior_continue",
         flags={"418": 1, "1b7": 1}, progress_present=True, tag_word=0,
         e090_bounds_ok=True, expect_return=False,
         expect_path="early_exit_0x144e1152d", expect_outcome="From=Continue?",
         expect_flags={"418": 1, "1b7": 1}),
    dict(name="early_exit_419_prior_1d4",
         flags={"419": 1, "1d4": 1}, progress_present=True, tag_word=0,
         e090_bounds_ok=True, expect_return=False,
         expect_path="early_exit_0x144e1152d", expect_outcome="",
         expect_flags={"419": 1, "1d4": 1}),
    dict(name="save_1b0_bounds_ok",
         flags={"1b0": 1, "1b6": 1, "1b7": 1, "1b8": 1, "1c8": 1},
         progress_present=True, tag_word=0, e090_bounds_ok=True,
         expect_return=True, expect_path="save_state_1b0_e090_ok",
         expect_outcome="",
         expect_flags={"1b0": 0, "1b6": 0, "1b7": 0, "1b8": 0, "1c8": 0,
                       "1d4": 1, "41c": 1, "41a": 1}),
    dict(name="save_1b0_bounds_fail",
         flags={"1b0": 1, "1b6": 1, "1b7": 1, "1b8": 1, "1c8": 1},
         progress_present=True, tag_word=0, e090_bounds_ok=False,
         expect_return=True, expect_path="save_state_1b0_e090_bounds_fail",
         expect_outcome="From=NewGame?",
         expect_flags={"1b0": 0, "1b6": 0, "1b7": 0, "1b8": 0, "1c8": 0,
                       "1d4": 0, "1b5": 0, "41c": 0, "41a": 0}),
    dict(name="save_1b0_bounds_fail_prior_1b5",
         flags={"1b0": 1, "1b5": 1}, progress_present=True, tag_word=0,
         e090_bounds_ok=False, expect_return=True,
         expect_path="save_state_1b0_e090_bounds_fail", expect_outcome="",
         expect_flags={"1b0": 0, "1b5": 1, "1d4": 0}),
    dict(name="save_1b0_bounds_fail_prior_1d4",
         flags={"1b0": 1, "1d4": 1}, progress_present=True, tag_word=0,
         e090_bounds_ok=False, expect_return=True,
         expect_path="save_state_1b0_e090_bounds_fail", expect_outcome="",
         expect_flags={"1b0": 0, "1d4": 1}),
    dict(name="continue_accept_tag_clear",
         flags={"1b0": 0, "1b4": 0, "1b5": 1, "1b6": 1, "1b7": 0, "1b8": 1,
                "1c8": 1, "1d4": 1},
         progress_present=True, tag_word=0, e090_bounds_ok=True,
         expect_return=True, expect_path="continue_accept_0x144e107e0",
         expect_outcome="From=Continue?",
         expect_flags={"1b5": 0, "1b6": 0, "1b7": 1, "1b8": 0, "1c8": 0, "1d4": 0}),
    dict(name="continue_tag_10200000_blocked",
         flags={"1b4": 0, "1b5": 1, "1b6": 1, "1b7": 1, "1b8": 1, "1c8": 1, "1d4": 1},
         progress_present=True, tag_word=0x10200000, e090_bounds_ok=True,
         expect_return=True, expect_path="chunkB_1b4_zero",
         expect_outcome="From=NewGame?",
         expect_flags={"1b5": 0, "1b6": 0, "1b7": 0, "1c8": 0, "1d4": 0, "1b8": 1}),
    dict(name="continue_tag_00200000_blocked",
         flags={"1b4": 0, "1b6": 1, "1c8": 1},
         progress_present=True, tag_word=0x00200000, e090_bounds_ok=True,
         expect_return=True, expect_path="chunkB_1b4_zero",
         expect_outcome="From=NewGame?",
         expect_flags={"1b5": 0, "1b6": 0, "1b7": 0, "1c8": 0, "1d4": 0}),
    dict(name="continue_skipped_1c8_null",
         flags={"1b4": 0, "1b5": 1, "1b6": 1, "1b7": 1, "1c8": 0, "1d4": 1},
         progress_present=True, tag_word=0, e090_bounds_ok=True,
         expect_return=True, expect_path="chunkB_1b4_zero",
         expect_outcome="From=NewGame?",
         expect_flags={"1b5": 0, "1b6": 0, "1b7": 0, "1d4": 0}),
    dict(name="chunkB_1b4_nonzero_sets_1b5",
         flags={"1b4": 1, "1b5": 0, "1b6": 1, "1b7": 1, "1c8": 1, "1d4": 1, "41c": 0},
         progress_present=True, tag_word=0x10200000, e090_bounds_ok=True,
         expect_return=True, expect_path="chunkB_1b4_nonzero",
         expect_outcome="",
         expect_flags={"1b4": 0, "1b5": 1, "1b6": 1, "1b7": 0, "1d4": 0, "41c": 1}),
    dict(name="chunkB_1b4_zero_clears_1b5_1b6",
         flags={"1b4": 0, "1b5": 1, "1b6": 1, "1b7": 1, "1c0": 1, "1c8": 1, "1d4": 1},
         progress_present=True, tag_word=0x10200000, e090_bounds_ok=True,
         expect_return=True, expect_path="chunkB_1b4_zero",
         expect_outcome="From=NewGame?",
         expect_flags={"1b5": 0, "1b6": 0, "1b7": 0, "1c0": 0, "1c8": 0, "1d4": 0}),
]

EXPECTED_OUTCOME_COUNTS = {"": 8, "From=NewGame?": 6, "From=Continue?": 2}


def build_model():
    rows = []
    for case in OUTCOME_CASES:
        res = reset_model(case["flags"],
                          progress_present=case["progress_present"],
                          tag_word=case["tag_word"],
                          e090_bounds_ok=case["e090_bounds_ok"])
        outcome = evaluate_f6(res["flags"])
        row = {
            "case": case["name"],
            "inputs": {
                "flags": case["flags"],
                "progress_present": case["progress_present"],
                "tag_word": "0x%08x" % case["tag_word"],
                "e090_bounds_ok": case["e090_bounds_ok"],
            },
            "reset_returned": res["returned"],
            "reset_path": res["path"],
            "e090_applied": res["e090_applied"],
            "flags_after": res["flags"],
            "f6_result": outcome,
        }
        rows.append(row)
    counts = {"": 0, "From=NewGame?": 0, "From=Continue?": 0}
    for r in rows:
        counts[r["f6_result"]] = counts.get(r["f6_result"], 0) + 1
    writers = []
    for fn, va, bhex, off, width, action, f6_inputs, note in SUBSYSTEM_WRITERS:
        writers.append({
            "function": fn, "va": hex(va), "bytes_hex": bhex, "offset": off,
            "width": width, "action": action, "f6_inputs": f6_inputs, "note": note,
        })
    decoys = []
    for fn, va, bhex, obj, note in DECOY_WRITES:
        decoys.append({
            "function": fn, "va": hex(va), "bytes_hex": bhex,
            "object": obj, "note": note,
        })
    return {
        "f6_reader_precedence": [
            "!has_gi || !subsystem_present -> 'From=NewGame?'",
            "demo=false && (byte[+0x3f0] & 0xff) == 1 -> '' (ChallengeCheck)",
            "byte[+0x1b7] != 0 -> 'From=Continue?' (checked before +0x1d4/+0x1b5)",
            "byte[+0x1d4] != 0 || byte[+0x1b5] != 0 -> ''",
            "else -> 'From=NewGame?'",
        ],
        "reset_progression": [
            "Shipping demo flag 0x144480680 = false",
            "byte[+0x3f0] == 1 -> tail-jmp 0x144e0e970: guard +0x419==0 && progress(+0x3d8)!=0; clear_flags(+0x1b0..+0x1b7,+0x1b8,+0x1c8,+0x1c0,+0x1d4,+0x41c); set +0x1d4=1,+0x41a=1; +0x3f0 unchanged",
            "byte[+0x418]!=0 || byte[+0x419]!=0 -> 0x144e1152d returns 0 with no writes",
            "dword[+0x1b0]!=0 -> clear +0x1b6/+0x1b7,+0x1b8,+0x1c8,+0x1b0; call 0x144e0e090: bounds [1, max(1, cap+0x120)] ok -> +0x41c=1,+0x1d4=1,+0x41a=1; bounds fail -> no flag writes",
            "byte[+0x1b6]!=0 && qword[+0x1c8]!=0 && (tag_word & 0x10200000)==0 -> word[+0x1b6]=0x0100 (+0x1b7=1), +0x1d4=0,+0x1b5=0,+0x1b8=0,+0x1c8=0",
            "else chunkB 0x144e10844: +0x1d4=0,+0x1b7=0; byte[+0x1b4]!=0 -> word[+0x1b4]=0x0100 (+0x1b5=1),+0x41c=1; byte[+0x1b4]==0 -> +0x1c8=0,+0x1c0=0,word[+0x1b5]=0 (+0x1b5=0,+0x1b6=0)",
            "ResetProgressForNewGame never writes byte[+0x3f0]",
        ],
        "writer_sites": writers,
        "decoy_writes": decoys,
        "no_writer_functions": [{"function": f, "note": n} for f, n in NO_WRITER_FUNCTIONS],
        "outcome_table": rows,
        "outcome_counts": counts,
        "residual_limits": RESIDUAL_LIMITS,
    }

DISASM_RANGES = [
    ("ResetProgressForNewGame_144e106f0", RESET_CHUNKS),
    ("helper_144e0e090", EXPECTED_CHUNKS["helper_144e0e090"]),
    ("challenge_reset_144e0e970", EXPECTED_CHUNKS["challenge_reset_144e0e970"]),
    ("clear_flags_144e08ae0", [(0x144E08AE0, 0x144E08C30)]),
    ("set_challenge_flag_144e13420", EXPECTED_CHUNKS["set_challenge_flag_144e13420"]),
    ("DeleteSaveData_144e09660", EXPECTED_CHUNKS["DeleteSaveData_144e09660"]),
    ("PrepareChallengeContinue_144e0df20", EXPECTED_CHUNKS["PrepareChallengeContinue_144e0df20"]),
    ("PrepareChallengeNewGame_144e0e010", EXPECTED_CHUNKS["PrepareChallengeNewGame_144e0e010"]),
    ("PrepareNormalContinue_144e0e300", EXPECTED_CHUNKS["PrepareNormalContinue_144e0e300"]),
    ("AsyncSaveData_stub_144e06500", [(0x144E06500, 0x144E06507)]),
    ("AsyncSaveData_impl_144e06510", EXPECTED_CHUNKS["AsyncSaveData_144e06510"]),
]


def disassemble_and_scan(pe: PE):
    """Optional Capstone pass: writer audit + annotated disassembly text."""
    try:
        import capstone  # type: ignore
    except Exception as exc:  # pragma: no cover - optional dependency
        return {"status": "SKIPPED", "available": False, "error": str(exc)}, None, None
    md = capstone.Cs(capstone.CS_ARCH_X86, capstone.CS_MODE_64)
    md.detail = True
    version = getattr(capstone, "__version__", "unknown")

    funcs = []
    scan_ok = True
    for fn, chunks in SCAN_RANGES.items():
        reads = []
        writes = []
        for b, e in chunks:
            raw = pe.read_va(b, e - b)
            if raw is None:
                scan_ok = False
                continue
            for ins in md.disasm(raw, b):
                for op in ins.operands:
                    if op.type != capstone.x86.X86_OP_MEM:
                        continue
                    if op.mem.disp not in FLAG_OFFSETS:
                        continue
                    if op.mem.base in (capstone.x86.X86_REG_RSP, capstone.x86.X86_REG_RBP):
                        continue
                    rec = {"va": hex(ins.address), "bytes_hex": ins.bytes.hex(),
                           "disp": hex(op.mem.disp), "mnemonic": ins.mnemonic,
                           "op_str": ins.op_str}
                    if ins.mnemonic == "mov" and ins.operands[0].type == capstone.x86.X86_OP_MEM:
                        writes.append(rec)
                    else:
                        reads.append(rec)
        got_set = {int(r["va"], 16) for r in writes}
        exp_set = EXPECTED_WRITE_VAS.get(fn, set())
        ok = got_set == exp_set
        if not ok:
            scan_ok = False
        funcs.append({
            "function": fn, "ok": ok,
            "write_count": len(writes), "read_count": len(reads),
            "writes": writes,
            "expected_write_vas": sorted(hex(v) for v in exp_set),
            "missing_write_vas": sorted(hex(v) for v in (exp_set - got_set)),
            "unexpected_write_vas": sorted(hex(v) for v in (got_set - exp_set)),
        })
    scan = {"status": "CHECKED", "available": True, "version": version,
            "ok": scan_ok, "functions": funcs}

    lines = []
    ranges_info = []
    for name, chunks in DISASM_RANGES:
        lines.append("######## %s ########" % name)
        count = 0
        for b, e in chunks:
            raw = pe.read_va(b, e - b)
            lines.append("## chunk %#x..%#x (%d bytes)" % (b, e, e - b))
            if raw is None:
                continue
            for ins in md.disasm(raw, b):
                notes = []
                for op in ins.operands:
                    if op.type == capstone.x86.X86_OP_IMM:
                        tgt = op.imm & 0xFFFFFFFFFFFFFFFF
                        if ins.mnemonic == "call":
                            notes.append("call -> %#x" % tgt)
                        elif ins.mnemonic.startswith("j"):
                            notes.append("jmp -> %#x" % tgt)
                    elif op.type == capstone.x86.X86_OP_MEM and op.mem.base == capstone.x86.X86_REG_RIP:
                        tgt = ins.address + ins.size + op.mem.disp
                        note = "rip -> %#x" % tgt
                        w = pe.wstr(tgt, 64)
                        if w and len(w) >= 3 and all(32 <= ord(ch) < 0x3000 for ch in w[:20]):
                            note += " wstr=%r" % w
                        notes.append(note)
                line = "%#x: %-22s %-8s %s" % (ins.address, ins.bytes.hex(),
                                               ins.mnemonic, ins.op_str)
                if notes:
                    line += "   ; " + " | ".join(notes)
                lines.append(line)
                count += 1
        lines.append("")
        ranges_info.append({"name": name, "chunks": [{"begin": hex(b), "end": hex(e)}
                                                      for b, e in chunks],
                            "instructions": count})
    disasm = {"available": True, "version": version, "ranges": ranges_info}
    return scan, disasm, "\n".join(lines) + "\n"


def build_probe(exe_path: Path | None):
    model = build_model()
    if exe_path is None:
        return {
            "schema": SCHEMA, "task": "fix12", "agent": 40,
            "method": "stdlib raw PE anchors + rel32 xref scan + static outcome model; optional Capstone audit",
            "source": {"status": "SKIPPED", "pinned_size": PIN_SIZE,
                       "pinned_sha256": PIN_SHA256,
                       "pinned_image_base": hex(PIN_IMAGE_BASE)},
            "model": model,
        }
    if not exe_path.is_file():
        raise FileNotFoundError("exe not found: %s" % exe_path)
    data = exe_path.read_bytes()
    sha = hashlib.sha256(data).hexdigest()
    size = len(data)
    pe = PE(exe_path)
    problems = []

    # 1. Named .rdata table entries + thunk -> target calls.
    named_rows = []
    for name, entry_va, name_va, thunk_va, want_target in NAMED_ENTRIES:
        raw = pe.read_va(entry_va, 16)
        q0, q1 = struct.unpack_from("<QQ", raw, 0) if raw and len(raw) == 16 else (0, 0)
        got_name = pe.cstr(q0, 128) if q0 else None
        call_va = thunk_va + 0x1E
        got_target = rel_target(pe, call_va, "call")
        first8 = pe.read_va(thunk_va, 8)
        ok = (q0 == name_va and got_name == name and q1 == thunk_va
              and first8 is not None and first8[:4] == b"\x40\x53\x48\x83"
              and got_target == want_target)
        row = {"name": name, "entry_va": hex(entry_va),
               "name_ptr_read": hex(q0), "name_str": got_name,
               "thunk_ptr_read": hex(q1), "thunk_va": hex(thunk_va),
               "thunk_first8_hex": None if first8 is None else first8.hex(),
               "call_va": hex(call_va),
               "call_target": None if got_target is None else hex(got_target),
               "expected_target": hex(want_target), "ok": ok}
        named_rows.append(row)
        if not ok:
            problems.append("named entry mismatch: %s" % name)

    # 2. Raw byte anchors.
    anchor_rows = []
    for va, hexbytes, desc in BYTE_ANCHORS:
        want = bytes.fromhex(hexbytes)
        got = pe.read_va(va, len(want))
        ok = got == want
        anchor_rows.append({"va": hex(va), "bytes_hex": hexbytes, "desc": desc,
                            "ok": ok, "got": None if got is None else got.hex()})
        if not ok:
            problems.append("byte mismatch at %#x (%s): got %s" % (
                va, desc, None if got is None else got.hex()))

    # 3. Relative calls/jumps.
    call_rows = []
    for site_va, kind, want_target, desc in CALL_CHECKS:
        raw = pe.read_va(site_va, 5)
        opcode_ok = raw is not None and raw[0] == (0xE8 if kind == "call" else 0xE9)
        got_target = rel_target(pe, site_va, kind) if kind in ("call", "jmp") else None
        ok = opcode_ok and got_target == want_target
        call_rows.append({"site_va": hex(site_va), "kind": kind,
                          "opcode_ok": opcode_ok,
                          "target": None if got_target is None else hex(got_target),
                          "expected": hex(want_target), "desc": desc, "ok": ok})
        if not ok:
            problems.append("rel %s mismatch at %#x (%s): got %s" % (
                kind, site_va, desc, None if got_target is None else hex(got_target)))

    # 4. .pdata chunk chains.
    pdata_rows = []
    for fn, expected in EXPECTED_CHUNKS.items():
        got = pe.chunks_for_function(expected[0][0])
        ok = got == expected
        pdata_rows.append({"function": fn, "ok": ok,
                           "chunks": [{"begin": hex(b), "end": hex(e), "size": e - b}
                                      for b, e in got],
                           "expected_chunks": len(expected), "got_chunks": len(got)})
        if not ok:
            problems.append("pdata chunk chain mismatch: %s got=%r" % (fn, got))

    # 5. Direct rel32 xref scan.
    found = pe.scan_xrefs(sorted(XREF_EXPECT))
    xref_rows = []
    for target, (mode, expected) in XREF_EXPECT.items():
        got = found.get(target, [])
        got_set = {(int(r["site_va"], 16), r["kind"]) for r in got}
        exp_set = set(expected)
        if mode == "exact":
            ok = got_set == exp_set
        else:
            ok = exp_set.issubset(got_set)
        missing = sorted((hex(va), kind) for va, kind in (exp_set - got_set))
        unexpected = sorted((hex(va), kind) for va, kind in (got_set - exp_set))
        xref_rows.append({"target": hex(target), "mode": mode, "ok": ok,
                          "found": got, "missing": missing,
                          "unexpected": unexpected if mode == "exact" else []})
        if not ok:
            problems.append("xref mismatch for %#x mode=%s missing=%r" % (target, mode, missing))

    # 6. Optional Capstone writer audit + disassembly text.
    scan, disasm, disasm_text = disassemble_and_scan(pe)
    if scan.get("status") == "CHECKED" and not scan.get("ok"):
        problems.append("Capstone writer audit mismatch")

    groups = {
        "named_entries": {"total": len(named_rows),
                          "passed": sum(1 for r in named_rows if r["ok"]),
                          "rows": named_rows},
        "byte_anchors": {"total": len(anchor_rows),
                         "passed": sum(1 for r in anchor_rows if r["ok"]),
                         "rows": anchor_rows},
        "call_checks": {"total": len(call_rows),
                        "passed": sum(1 for r in call_rows if r["ok"]),
                        "rows": call_rows},
        "pdata_chunks": {"total": len(pdata_rows),
                         "passed": sum(1 for r in pdata_rows if r["ok"]),
                         "rows": pdata_rows},
        "xrefs": {"total": len(xref_rows),
                  "passed": sum(1 for r in xref_rows if r["ok"]),
                  "rows": xref_rows},
    }
    for g in groups.values():
        g["ok"] = g["passed"] == g["total"]
    checks = {
        "source_pin_ok": (size == PIN_SIZE and sha == PIN_SHA256
                          and pe.image_base == PIN_IMAGE_BASE),
        "groups": groups,
        "writer_scan": scan,
        "all_ok": (not problems) and all(g["ok"] for g in groups.values())
                  and (scan.get("status") != "CHECKED" or scan.get("ok", False)),
    }
    probe = {
        "schema": SCHEMA, "task": "fix12", "agent": 40,
        "method": "stdlib raw PE anchors + rel32 xref scan + static outcome model; optional Capstone audit",
        "source": {
            "status": "CHECKED", "file": exe_path.name,
            "size": size, "sha256": sha, "image_base": hex(pe.image_base),
            "pinned_size": PIN_SIZE, "pinned_sha256": PIN_SHA256,
            "pinned_image_base": hex(PIN_IMAGE_BASE),
            "size_ok": size == PIN_SIZE, "sha256_ok": sha == PIN_SHA256,
            "image_base_ok": pe.image_base == PIN_IMAGE_BASE,
            "use_of_original_exe": "read-only PE parsing of original Shipping exe; no original bytes committed",
        },
        "checks": checks,
        "problems": problems,
        "model": model,
    }
    if disasm is not None:
        probe["disasm"] = disasm
    canon = {k: v for k, v in probe.items()
             if k not in ("probe_canonical_sha256", "disasm")}
    probe["probe_canonical_sha256"] = hashlib.sha256(
        json.dumps(canon, sort_keys=True, separators=(",", ":"),
                   ensure_ascii=False).encode("utf-8")).hexdigest()
    return probe, disasm_text


def diff_values(ref, gen, path, diffs):
    if isinstance(ref, dict) and isinstance(gen, dict):
        for k in sorted(set(ref) | set(gen)):
            if k not in ref:
                diffs.append((path + "." + k, "<missing>", gen[k]))
            elif k not in gen:
                diffs.append((path + "." + k, ref[k], "<missing>"))
            else:
                diff_values(ref[k], gen[k], path + "." + k, diffs)
    elif isinstance(ref, list) and isinstance(gen, list):
        if len(ref) != len(gen):
            diffs.append((path + ".length", len(ref), len(gen)))
        for i in range(min(len(ref), len(gen))):
            diff_values(ref[i], gen[i], "%s[%d]" % (path, i), diffs)
    elif ref != gen:
        diffs.append((path, ref, gen))


def print_probe_summary(probe):
    src = probe["source"]
    if src.get("status") == "CHECKED":
        g = probe["checks"]["groups"]
        scan = probe["checks"]["writer_scan"]
        scan_text = scan.get("status", "?")
        if scan_text == "CHECKED":
            scan_text += "(%d/%d funcs)" % (
                sum(1 for f in scan["functions"] if f["ok"]), len(scan["functions"]))
        print("exe file=%s size=%d sha256=%s match=%s image_base=%s" % (
            src["file"], src["size"], src["sha256"],
            src["sha256_ok"] and src["size_ok"] and src["image_base_ok"],
            src["image_base"]))
        for name in ("named_entries", "byte_anchors",
                     "call_checks", "pdata_chunks", "xrefs"):
            print("%s=%d/%d" % (name, g[name]["passed"], g[name]["total"]))
        print("writer_scan=%s" % scan_text)
    else:
        print("exe: SKIPPED")
    m = probe["model"]
    print("writer_sites=%d decoy_writes=%d outcome_rows=%d outcome_counts=%s" % (
        len(m["writer_sites"]), len(m["decoy_writes"]),
        len(m["outcome_table"]),
        json.dumps(m["outcome_counts"], sort_keys=True)))
    if "probe_canonical_sha256" in probe:
        print("probe_canonical_sha256=%s" % probe["probe_canonical_sha256"])

def model_problems(model):
    problems = []
    rows = model.get("outcome_table", [])
    if len(rows) != len(OUTCOME_CASES):
        problems.append("outcome row count %d != %d" % (len(rows), len(OUTCOME_CASES)))
    by_case = {r["case"]: r for r in rows}
    for case in OUTCOME_CASES:
        r = by_case.get(case["name"])
        if r is None:
            problems.append("missing outcome case: %s" % case["name"])
            continue
        if r["reset_returned"] != case["expect_return"]:
            problems.append("%s: reset_returned %r != %r" % (
                case["name"], r["reset_returned"], case["expect_return"]))
        if r["reset_path"] != case["expect_path"]:
            problems.append("%s: reset_path %r != %r" % (
                case["name"], r["reset_path"], case["expect_path"]))
        if r["f6_result"] != case["expect_outcome"]:
            problems.append("%s: f6_result %r != %r" % (
                case["name"], r["f6_result"], case["expect_outcome"]))
        for k, v in case["expect_flags"].items():
            got = r["flags_after"].get(k)
            if got != v:
                problems.append("%s: flags_after[%s] %r != %r" % (
                    case["name"], k, got, v))
    if model.get("outcome_counts") != EXPECTED_OUTCOME_COUNTS:
        problems.append("outcome_counts %r != %r" % (
            model.get("outcome_counts"), EXPECTED_OUTCOME_COUNTS))
    return problems


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--repo", default=".", help="repository root (default: cwd)")
    ap.add_argument("--exe", default="", help="original shipping exe path")
    ap.add_argument("--json-out", default="", help="write deterministic probe JSON")
    ap.add_argument("--disasm-out", default="", help="write annotated disassembly text")
    ap.add_argument("--check", default="", help="compare generated probe against reference JSON")
    ap.add_argument("--check-offline", default="",
                    help="validate committed evidence/model without running the exe")
    ap.add_argument("--skip-exe", action="store_true", help="build model section only")
    ap.add_argument("--quiet", action="store_true", help="only print failures and final status")
    args = ap.parse_args(argv)

    # --repo accepted for CLI parity with other probes; paths are explicit.
    _ = Path(args.repo).resolve()

    if args.skip_exe or args.check_offline:
        exe_path = None
    else:
        exe_arg = args.exe or os.environ.get("DG_ORIGINAL_EXE", "") or str(DEFAULT_EXE)
        exe_path = Path(exe_arg)

    disasm_text = None
    try:
        if exe_path is None:
            probe = build_probe(None)
        else:
            probe, disasm_text = build_probe(exe_path)
    except (FileNotFoundError, ValueError) as exc:
        print("ERROR: %s" % exc, file=sys.stderr)
        return 2

    mprobs = model_problems(probe["model"])
    failed = []
    checked = False
    if "checks" in probe:
        checked = True
        c = probe["checks"]
        if not c.get("source_pin_ok"):
            failed.append({"id": "source_pin", "expected": "pinned size/sha256/image_base",
                           "actual": probe["source"]})
        for gname, g in c["groups"].items():
            for row in g["rows"]:
                if not row["ok"]:
                    failed.append({"id": "%s:%s" % (gname, row.get("va") or row.get("name")
                                                   or row.get("function") or row.get("site_va")
                                                   or row.get("target")),
                                   "expected": row, "actual": row})
        scan = c.get("writer_scan", {})
        if scan.get("status") == "CHECKED" and not scan.get("ok"):
            for f in scan.get("functions", []):
                if not f["ok"]:
                    failed.append({"id": "writer_scan:%s" % f["function"],
                                   "expected": f["expected_write_vas"],
                                   "actual": f["writes"]})
        if probe.get("problems"):
            failed.extend({"id": "probe_problem", "expected": "", "actual": p}
                          for p in probe["problems"])

    for p in mprobs:
        failed.append({"id": "model", "expected": "", "actual": p})

    if not args.quiet:
        print_probe_summary(probe)
    for f in failed:
        print("FAIL %s" % f["id"])
        print("     expected=%s" % json.dumps(f["expected"], ensure_ascii=False)[:400])
        print("     actual  =%s" % json.dumps(f["actual"], ensure_ascii=False)[:400])

    if args.json_out:
        out_path = Path(args.json_out)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        text = json.dumps(probe, indent=1, ensure_ascii=False) + "\n"
        with open(out_path, "w", encoding="utf-8", newline="\n") as fh:
            fh.write(text)
        print("wrote %s bytes=%d sha256=%s" % (
            out_path, out_path.stat().st_size,
            hashlib.sha256(out_path.read_bytes()).hexdigest()))

    if args.disasm_out and disasm_text is not None:
        dpath = Path(args.disasm_out)
        dpath.parent.mkdir(parents=True, exist_ok=True)
        with open(dpath, "w", encoding="utf-8", newline="\n") as fh:
            fh.write(disasm_text)
        print("wrote %s bytes=%d sha256=%s" % (
            dpath, dpath.stat().st_size,
            hashlib.sha256(dpath.read_bytes()).hexdigest()))

    rc = 0 if not failed else 1
    if checked:
        g = probe["checks"]["groups"]
        counts = " ".join("%s=%d/%d" % (n, g[n]["passed"], g[n]["total"])
                          for n in ("named_entries", "byte_anchors",
                                    "call_checks", "pdata_chunks", "xrefs"))
        scan = probe["checks"]["writer_scan"]
        scan_txt = scan.get("status", "?")
        if scan_txt == "CHECKED":
            scan_txt += "(%d/%d)" % (sum(1 for f in scan["functions"] if f["ok"]),
                                     len(scan["functions"]))
        print("PASS: %s writer_scan=%s" % (counts, scan_txt)
              if rc == 0 else
              "FAIL: %s writer_scan=%s problems=%d" % (counts, scan_txt, len(failed)))

    if args.check_offline:
        ref_path = Path(args.check_offline)
        if not ref_path.exists():
            print("ERROR: reference JSON not found: %s" % ref_path, file=sys.stderr)
            return 2
        ref = json.loads(ref_path.read_text(encoding="utf-8"))
        ref_problems = []
        if ref.get("schema") != SCHEMA:
            ref_problems.append("schema %r != %r" % (ref.get("schema"), SCHEMA))
        rsrc = ref.get("source", {})
        if (rsrc.get("status") != "CHECKED" or rsrc.get("sha256") != PIN_SHA256
                or rsrc.get("size") != PIN_SIZE
                or not rsrc.get("sha256_ok") or not rsrc.get("size_ok")
                or not rsrc.get("image_base_ok")):
            ref_problems.append("source pin metadata mismatch")
        rchecks = ref.get("checks", {})
        if not rchecks.get("all_ok") or ref.get("problems"):
            ref_problems.append("reference checks not all ok")
        for gname, g in rchecks.get("groups", {}).items():
            if not g.get("ok") or g.get("passed") != g.get("total"):
                ref_problems.append("reference group not ok: %s" % gname)
        rscan = rchecks.get("writer_scan", {})
        if rscan.get("status") != "CHECKED" or not rscan.get("ok"):
            ref_problems.append("reference writer_scan not CHECKED/ok")
        if "probe_canonical_sha256" not in ref:
            ref_problems.append("reference missing probe_canonical_sha256")
        diffs = []
        diff_values(ref.get("model"), probe["model"], "$.model", diffs)
        if ref_problems or diffs:
            for p in ref_problems:
                print("REF PROBLEM: %s" % p)
            for d in diffs:
                print("DIFF %s: ref=%s generated=%s" % d)
            return 1
        rg = rchecks["groups"]
        print("OFFLINE CHECK PASS: model matches %s "
              "(named_entries=%d/%d byte_anchors=%d/%d call_checks=%d/%d "
              "pdata_chunks=%d/%d xrefs=%d/%d outcome_rows=%d)" % (
                  ref_path,
                  rg["named_entries"]["passed"], rg["named_entries"]["total"],
                  rg["byte_anchors"]["passed"], rg["byte_anchors"]["total"],
                  rg["call_checks"]["passed"], rg["call_checks"]["total"],
                  rg["pdata_chunks"]["passed"], rg["pdata_chunks"]["total"],
                  rg["xrefs"]["passed"], rg["xrefs"]["total"],
                  len(probe["model"]["outcome_table"])))
    elif args.check:
        ref_path = Path(args.check)
        if not ref_path.exists():
            print("ERROR: reference JSON not found: %s" % ref_path, file=sys.stderr)
            return 2
        ref = json.loads(ref_path.read_text(encoding="utf-8"))
        gen = {k: v for k, v in probe.items() if k != "disasm"}
        ref_cmp = {k: v for k, v in ref.items() if k != "disasm"}
        diffs = []
        diff_values(ref_cmp, gen, "$", diffs)
        if diffs or rc != 0:
            for d in diffs:
                print("DIFF %s: ref=%s generated=%s" % d)
            return 1
        g = probe["checks"]["groups"]
        print("CHECK PASS: generated probe matches %s "
              "(named_entries=%d/%d byte_anchors=%d/%d call_checks=%d/%d "
              "pdata_chunks=%d/%d xrefs=%d/%d model_outcome_rows=%d "
              "probe_canonical_sha256=%s)" % (
                  ref_path,
                  g["named_entries"]["passed"], g["named_entries"]["total"],
                  g["byte_anchors"]["passed"], g["byte_anchors"]["total"],
                  g["call_checks"]["passed"], g["call_checks"]["total"],
                  g["pdata_chunks"]["passed"], g["pdata_chunks"]["total"],
                  g["xrefs"]["passed"], g["xrefs"]["total"],
                  len(probe["model"]["outcome_table"]),
                  probe["probe_canonical_sha256"]))

    return rc


if __name__ == "__main__":
    sys.exit(main())
