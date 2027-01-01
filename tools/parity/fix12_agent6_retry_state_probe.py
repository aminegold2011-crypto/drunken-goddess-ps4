#!/usr/bin/env python3
"""fix12 agent-6 probe: recovered retry-save state machine (original Shipping exe).

Self-contained (stdlib only). Proves from the pinned original Shipping exe
(size 151393064, sha256 9c657b78...5aa082) that:

  * RetryFromLastBattleOnRetry 0x144e0f840:
      byte[+0x1b4]=1; qword[+0x1c8]=0; dword[+0x1b0]=0;
      byte[+0x1b6]=0; byte[+0x1b8]=0; ret.
  * RetryFromPreviousSearchOnRetry 0x144e0f870 (+ fallback 0x144e0fcd0):
      null +0x1c0 / class check test eax,0x10200000 / byte[snapshot+0x280]==0
        -> fallback (+1b4=1,+1b6=0,+1b8=0,+1c8=0,+1b0=0);
      success: deep copy snapshot into +0x1c8 via 0x1414efa90, if +0x290>0
        then copy+0x28c=+0x290; +1b6=1,+1b8=1,+1b4=0,+1b0=0; save field copies
        and call 0x144e11a60; +0x41c=1; +0x41a 0->1 broadcast 0x142302eb0;
        dword[+0x26c]=dword[+0x1d0]; tail jmp 0x144e06510(this, 0).
  * RetryFromSearchOnRetry 0x144e0fd00:
      +0x1b8=0; copy save[+0x3d8] (0x1414efa90) or new save (0x144e04b30)
        into +0x1c8; call 0x144e13730; snapshot helper 0x144e20ec0 writes
        copy+0x280 when byte[obj+0xc8]==0; +1b6=byte[copy+0x280];
        +1b4=0; +1b0=0.
  * ResetProgressForNewGame 0x144e106f0:
      ChallengeCheck (!demo && byte[+0x3f0]==1) tail-jumps 0x144e0e970 which
        rechecks !demo, +3f0==1, byte[+0x419]==0 (not +0x418), creates a new
        save, calls 0x144e08ae0 (+1d0=1, clears +41c/qword+1b0/+1b8/+1c8/
        +1c0/+1d4), then sets +1d4=1, byte[+0x232]=0, broadcasts on +41a
        and returns 1;
      normal: byte[+0x418] or byte[+0x419] -> return 0;
        dword[+0x1b0]!=0 -> word[+1b6]=0,+1b8=0,+1c8=0,+1b0=0, call
          0x144e0e090(this, old), return 1;
        byte[+0x1b6]!=0 and +1c8 class-valid -> word[+1b6]=0x0100,
          +1d4=0,+1b5=0,+1b8=0, call 0x144e05f80(this,+1c8,bl), if bl
          +26c=+1d0, +1c8=0, return 1;
        clears +1d4,+1b7; byte[+0x1b4]!=0 -> word[+1b4]=0x0100 (1b4=0,1b5=1),
          if +1c0 class-valid restore save fields and +26c=+1d0; +41c=1;
          call 0x144e0d290; return 1;
        else qword[+1c8]=0,qword[+1c0]=0,word[+1b5]=0; rebuild; return 1.

Also encodes the recovered transition rules in a Python reference model and
checks a scenario matrix, and confirms the decoded story bundle carries the
three RetryFrom*OnRetry commands plus ApplyBattleStartBonus.

Usage:
  python tools/parity/fix12_agent6_retry_state_probe.py \
      --exe C:/dgps4-cache/original/PUKEY_GODDESS_SHOT_TRICK/Binaries/Win64/PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe \
      --out reports/evidence/fix12/agent6

Exit code 0 only when every pinned check passes.
"""
from __future__ import annotations

import argparse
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
PIN_IMAGE_BASE = 0x140000000

F_LAST_BATTLE = 0x144E0F840
F_PREV_SEARCH = 0x144E0F870
F_PREV_FALLBACK = 0x144E0FCD0
F_FROM_SEARCH = 0x144E0FD00
F_RESET = 0x144E106F0
F_CHALLENGE_TAIL = 0x144E0E970
F_CHALLENGE_CLEAR = 0x144E08AE0
F_PENDING_CALLBACK = 0x144E0E090
F_GET_RETRY_OPTIONS = 0x144E65A70
F_CHALLENGE_CHECK = 0x144E0C370


class PE:
    """Minimal PE32+ parser with RVA<->file-offset mapping."""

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
        magic = struct.unpack_from("<H", data, opt)[0]
        if magic != 0x20B:
            raise ValueError("not PE32+ (magic=%#x)" % magic)
        self.image_base = struct.unpack_from("<Q", data, opt + 24)[0]
        self.size_of_image = struct.unpack_from("<I", data, opt + 56)[0]
        self.size_of_headers = struct.unpack_from("<I", data, opt + 60)[0]
        self.num_rva_and_sizes = struct.unpack_from("<I", data, opt + 108)[0]
        self.data_dirs = []
        dd = opt + 112
        for i in range(min(self.num_rva_and_sizes, 16)):
            rva, size = struct.unpack_from("<II", data, dd + 8 * i)
            self.data_dirs.append((rva, size))
        sec = opt + self.opt_size
        self.sections = []
        for i in range(self.nsec):
            off = sec + 40 * i
            name = data[off:off + 8].rstrip(b"\0").decode("ascii", "replace")
            vsize, vaddr, rawsize, rawptr = struct.unpack_from("<IIII", data, off + 8)
            chars = struct.unpack_from("<I", data, off + 36)[0]
            self.sections.append(dict(name=name, vsize=vsize, vaddr=vaddr,
                                      rawsize=rawsize, rawptr=rawptr, chars=chars))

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

    def pdata_entries(self):
        if len(self.data_dirs) <= 3:
            return []
        prva, psize = self.data_dirs[3]
        off = self.off_for_va(self.image_base + prva)
        if off is None or psize < 12:
            return []
        out = []
        for i in range(psize // 12):
            begin, end, unwind = struct.unpack_from("<III", self.data, off + 12 * i)
            out.append((self.image_base + begin, self.image_base + end,
                        self.image_base + unwind))
        return out

    def pdata_lookup(self, va: int):
        rva = va - self.image_base
        for begin, end, unwind in self.pdata_entries():
            if (begin - self.image_base) <= rva < (end - self.image_base):
                return {"begin_va": hex(begin), "end_va": hex(end),
                        "unwind_va": hex(unwind)}
        return None

    def pdata_fragments(self, va: int):
        rva = va - self.image_base
        out = []
        for begin, end, unwind in self.pdata_entries():
            if (begin - self.image_base) <= rva < (end - self.image_base):
                out.append({"begin_va": hex(begin), "end_va": hex(end),
                            "unwind_va": hex(unwind)})
        return out


def rel32_target(pe: PE, call_va: int):
    raw = pe.read_va(call_va, 5)
    if raw is None or raw[0] != 0xE8:
        return None
    rel = struct.unpack_from("<i", raw, 1)[0]
    return call_va + 5 + rel


def rel32_jmp_target(pe: PE, jmp_va: int):
    raw = pe.read_va(jmp_va, 5)
    if raw is None or raw[0] != 0xE9:
        return None
    rel = struct.unpack_from("<i", raw, 1)[0]
    return jmp_va + 5 + rel


# Raw-byte anchors pinned from the original Shipping exe (verified 2027-01-01).
BYTE_CHECKS = [
    # --- 0x144e0f840 RetryFromLastBattleOnRetry (leaf, no pdata) -----------
    (0x144E0F840,
     "33c0c681b401000001488981c80100008981b0010000c681b601000000c681b801000000c3",
     "RetryFromLastBattleOnRetry: xor eax,eax; byte[rcx+1b4]=1; [rcx+1c8]=rax; "
     "[rcx+1b0]=eax; byte[rcx+1b6]=0; byte[rcx+1b8]=0; ret"),
    # --- 0x144e0f870 RetryFromPreviousSearchOnRetry -------------------------
    (0x144E0F870, "48895c2420554883ec30",
     "RetryFromPreviousSearch prologue"),
    (0x144E0F87A, "488b81c0010000",
     "RetryFromPreviousSearch: mov rax,[rcx+0x1c0] (previous-search snapshot)"),
    (0x144E0F886, "4885c00f8441040000",
     "RetryFromPreviousSearch: null snapshot -> je 0x144e0fcd0 fallback"),
    (0x144E0F8C0, "a9000020100f8505040000",
     "RetryFromPreviousSearch: test eax,0x10200000; jne 0x144e0fcd0 (class check)"),
    (0x144E0F8D0, "488bbbc0010000",
     "RetryFromPreviousSearch: mov rdi,[rbx+0x1c0]"),
    (0x144E0F8D7, "4038af800200007532",
     "RetryFromPreviousSearch: cmp byte[rdi+0x280],bpl; jne success path (0x912)"),
    (0x144E0F8E0,
     "488b7c2450c683b4010000014088abb60100004088abb80100004889abc801000089abb0010000",
     "inline fallback: byte[+1b4]=1; +1b6=0; +1b8=0; qword[+1c8]=0; dword[+1b0]=0"),
    (0x144E0F912, "33c9",
     "success path: xor ecx,ecx"),
    (0x144E0F954, "8b879002000085c07e0689878c020000",
     "if dword[rdi+0x290]>0 (signed) then dword[rdi+0x28c]=dword[rdi+0x290]"),
    (0x144E0F96B, "c683b601000001",
     "success: byte[rbx+0x1b6]=1"),
    (0x144E0F972, "c683b801000001",
     "success: byte[rbx+0x1b8]=1"),
    (0x144E0F979, "4088abb4010000",
     "success: byte[rbx+0x1b4]=0"),
    (0x144E0F980, "89abb0010000",
     "success: dword[rbx+0x1b0]=0"),
    (0x144E0FCA6, "8b83d001000033d2488bcb89836c020000",
     "success tail: eax=dword[+1d0]; dword[+0x26c]=eax"),
    (0x144E0FCCB, "e94068ffff",
     "success tail: jmp 0x144e06510 (save/subsystem sync)"),
    (0x144E0FCD0,
     "c683b4010000014088abb60100004088abb80100004889abc801000089abb0010000",
     "fallback 0x144e0fcd0: +1b4=1; +1b6=0; +1b8=0; qword[+1c8]=0; dword[+1b0]=0"),
    # --- 0x144e0fd00 RetryFromSearchOnRetry --------------------------------
    (0x144E0FD00, "48895c2410574883ec20",
     "RetryFromSearchOnRetry prologue"),
    (0x144E0FD0A, "488bb9d8030000",
     "RetryFromSearch: mov rdi,[rcx+0x3d8] (current save)"),
    (0x144E0FD14, "c681b801000000",
     "RetryFromSearch: byte[rcx+0x1b8]=0"),
    (0x144E0FD1E, "7425",
     "RetryFromSearch: null save -> je 0x144e0fd45 (new save 0x144e04b30)"),
    (0x144E0FD43, "eb05",
     "RetryFromSearch: skip new-save call"),
    (0x144E0FD66, "4889bbc8010000",
     "RetryFromSearch: qword[rbx+0x1c8]=copy"),
    (0x144E0FD6D, "488bcb",
     "RetryFromSearch: mov rcx,rbx before 0x144e13730"),
    (0x144E0FD70, "e8bb390000",
     "RetryFromSearch: call 0x144e13730(this, copy)"),
    (0x144E0FD7B, "ff9070010000",
     "RetryFromSearch: call vtable[+0x170] getter"),
    (0x144E0FD89, "e8729cfaff",
     "RetryFromSearch: call 0x144db9a00"),
    (0x144E0FD99, "488b91e8020000488bc8ffd2",
     "RetryFromSearch: call vtable[+0x2e8]"),
    (0x144E0FDA9, "80bfc8000000007516",
     "RetryFromSearch: cmp byte[rdi+0xc8],0; jne skip snapshot"),
    (0x144E0FDB2, "488b93c8010000488bcf4881c280020000",
     "RetryFromSearch: rdx = [rbx+0x1c8]+0x280"),
    (0x144E0FDC3, "e8f8100100",
     "RetryFromSearch: call 0x144e20ec0 (search snapshot -> copy+0x280)"),
    (0x144E0FDC8, "488b83c8010000",
     "RetryFromSearch: rax=[rbx+0x1c8]"),
    (0x144E0FDCF, "0fb68880020000888bb6010000",
     "RetryFromSearch: byte[+1b6]=byte[copy+0x280]"),
    (0x144E0FDDC, "c683b401000000",
     "RetryFromSearch: byte[+1b4]=0"),
    (0x144E0FDE3, "c783b001000000000000",
     "RetryFromSearch: dword[+1b0]=0"),
    (0x144E0FDF7, "c3",
     "RetryFromSearch: ret"),
    # --- 0x144e106f0 ResetProgressForNewGame --------------------------------
    (0x144E106F0, "40555657488d6c24d04881ec30010000",
     "ResetProgressForNewGame prologue"),
    (0x144E10708, "e873ff66ff",
     "Reset: call 0x144480680 ShippingDemoFlag"),
    (0x144E1070D, "84c0751b",
     "Reset: test al,al; jne 0x144e1072c normal path (demo)"),
    (0x144E10711, "80bff0030000017512",
     "Reset: cmp byte[rdi+0x3f0],1; jne normal path (exact equality)"),
    (0x144E10727, "e944e2ffff",
     "Reset: tail jmp 0x144e0e970 challenge path"),
    (0x144E1072C, "4038b718040000",
     "Reset normal: cmp byte[rdi+0x418],sil"),
    (0x144E10733, "0f85f40d0000",
     "Reset normal: jne 0x144e1152d (return 0)"),
    (0x144E10739, "4038b719040000",
     "Reset normal: cmp byte[rdi+0x419],sil"),
    (0x144E10740, "0f85e70d0000",
     "Reset normal: jne 0x144e1152d (return 0)"),
    (0x144E10746, "8b97b001000085d27430",
     "Reset: edx=dword[+1b0]; test edx,edx; je 0x144e10780"),
    (0x144E10750, "6689b7b6010000",
     "Reset pending-token: word[+1b6]=0 (1b6/1b7)"),
    (0x144E1075A, "4088b7b8010000",
     "Reset pending-token: byte[+1b8]=0"),
    (0x144E10761, "4889b7c8010000",
     "Reset pending-token: qword[+1c8]=0"),
    (0x144E10768, "89b7b0010000",
     "Reset pending-token: dword[+1b0]=0"),
    (0x144E1076E, "e81dd9ffff",
     "Reset pending-token: call 0x144e0e090(this, old token)"),
    (0x144E10773, "b001",
     "Reset pending-token: mov al,1 (return 1)"),
    (0x144E10788, "4038b7b6010000",
     "Reset: cmp byte[rdi+0x1b6],sil"),
    (0x144E1078F, "0f84af000000",
     "Reset: je 0x144e10844 (no pending search)"),
    (0x144E10795, "488b87c80100004885c00f849f000000",
     "Reset: rax=[rdi+0x1c8]; test; je 0x144e10844"),
    (0x144E107D9, "a9000020107564",
     "Reset: test eax,0x10200000; jne 0x144e10844 (class check)"),
    (0x144E107E0, "0fb69fb8010000",
     "Reset consumed-continue: bl=byte[+1b8]"),
    (0x144E107F5, "66c787b60100000001",
     "Reset consumed-continue: word[+1b6]=0x0100 (1b6=0,1b7=1)"),
    (0x144E107FE, "4088b7d4010000",
     "Reset consumed-continue: byte[+1d4]=0"),
    (0x144E10805, "4088b7b5010000",
     "Reset consumed-continue: byte[+1b5]=0"),
    (0x144E1080C, "4088b7b8010000",
     "Reset consumed-continue: byte[+1b8]=0"),
    (0x144E10813, "e86857ffff",
     "Reset consumed-continue: call 0x144e05f80(this, +1c8, bl)"),
    (0x144E10818, "84db740c",
     "Reset consumed-continue: test bl,bl; je skip +26c shift"),
    (0x144E1081C, "8b87d001000089876c020000",
     "Reset consumed-continue: if bl dword[+26c]=dword[+1d0]"),
    (0x144E10828, "4889b7c8010000",
     "Reset consumed-continue: qword[+1c8]=0"),
    (0x144E1082F, "b001",
     "Reset consumed-continue: mov al,1"),
    (0x144E10844, "4088b7d40100004088b7b7010000",
     "Reset: byte[+1d4]=0; byte[+1b7]=0"),
    (0x144E10852, "4038b7b4010000",
     "Reset: cmp byte[+1b4],sil"),
    (0x144E10859, "0f844a040000",
     "Reset: je 0x144e10ca9 (new-game clear path)"),
    (0x144E10866, "66c787b40100000001",
     "Reset last-battle: word[+1b4]=0x0100 (1b4=0,1b5=1)"),
    (0x144E10C98, "c6871c04000001",
     "Reset last-battle: byte[+41c]=1"),
    (0x144E10C9F, "e8ecc5ffff",
     "Reset last-battle: call 0x144e0d290"),
    (0x144E10CA9, "4889b7c80100004889b7c0010000",
     "Reset new-game: qword[+1c8]=0; qword[+1c0]=0"),
    (0x144E10D17, "6689b7b5010000",
     "Reset new-game: word[+1b5]=0 (1b5/1b6)"),
    (0x144E1152D, "32c0",
     "Reset blocked: xor al,al (return 0)"),
    (0x144E11539, "c3",
     "Reset blocked: ret"),
    # --- 0x144e0e970 challenge tail -----------------------------------------
    (0x144E0E970,
     "48895c240848897c241855488bec4883ec70488bd9",
     "Challenge tail prologue"),
    (0x144E0E985, "e8f61c67ff",
     "Challenge tail: call 0x144480680 ShippingDemoFlag"),
    (0x144E0E98A, "84c00f85a2010000",
     "Challenge tail: test al,al; jne 0x144e0eb34 (return 0)"),
    (0x144E0E992, "80bbf0030000010f8595010000",
     "Challenge tail: cmp byte[rbx+0x3f0],1; jne 0x144e0eb34"),
    (0x144E0E99F, "3883190400000f8589010000",
     "Challenge tail: cmp byte[rbx+0x419],al(0); jne 0x144e0eb34 (+418 not checked)"),
    (0x144E0E9AB, "488bcb",
     "Challenge tail: mov rcx,rbx before new save call"),
    (0x144E0E9AE, "e87d61ffff",
     "Challenge tail: call 0x144e04b30 (new save)"),
    (0x144E0E9B9, "0f8475010000",
     "Challenge tail: null save -> je 0x144e0eb34 (return 0)"),
    (0x144E0E9F2, "e8e9a0ffff",
     "Challenge tail: call 0x144e08ae0 (clear retry state)"),
    (0x144E0EAEE, "80bb1a04000000",
     "Challenge tail: cmp byte[rbx+0x41a],0"),
    (0x144E0EAF5, "c683d401000001",
     "Challenge tail: byte[+1d4]=1"),
    (0x144E0EAFC, "c6833202000000",
     "Challenge tail: byte[+0x232]=0"),
    (0x144E0EB03, "751b",
     "Challenge tail: jne 0x144e0eb20 (broadcast only when +41a was 0)"),
    (0x144E0EB0C, "c6831a04000001",
     "Challenge tail: byte[+41a]=1"),
    (0x144E0EB17, "c6451801",
     "Challenge tail: event arg byte=1 (broadcast)"),
    (0x144E0EB1B, "e890434ffd",
     "Challenge tail: call 0x142302eb0 (event broadcast)"),
    (0x144E0EB20, "b001",
     "Challenge tail: mov al,1 (return 1)"),
    # --- 0x144e08ae0 challenge clear helper ---------------------------------
    (0x144E08AFB, "c6811c04000000",
     "Challenge clear: byte[+41c]=0"),
    (0x144E08B02, "4c89b9b0010000",
     "Challenge clear: qword[+1b0]=0 (dword 1b0 + bytes 1b4..1b7)"),
    (0x144E08B10, "4488b9b8010000",
     "Challenge clear: byte[+1b8]=0"),
    (0x144E08B1A, "4c89b9c8010000",
     "Challenge clear: qword[+1c8]=0"),
    (0x144E08B21, "4c89b9c0010000",
     "Challenge clear: qword[+1c0]=0"),
    (0x144E08B28, "4488b9d4010000",
     "Challenge clear: byte[+1d4]=0"),
    (0x144E08B2F, "c781d001000001000000",
     "Challenge clear: dword[+1d0]=1"),
]

# Relative call checks: (call_va, expected_target, description).
CALL_CHECKS = [
    (0x144E0F92F, 0x1414EFA90, "RetryFromPreviousSearch: deep copy snapshot"),
    (0x144E0F99E, 0x144E04B30, "RetryFromPreviousSearch: new save when +3d8 null"),
    (0x144E0FC74, 0x144E11A60, "RetryFromPreviousSearch: save restore helper"),
    (0x144E0FCA1, 0x142302EB0, "RetryFromPreviousSearch: broadcast on +41a 0->1"),
    (0x144E0FD3E, 0x1414EFA90, "RetryFromSearch: deep copy save[+3d8]"),
    (0x144E0FD45, 0x144E04B30, "RetryFromSearch: new save when +3d8 null"),
    (0x144E0FD70, 0x144E13730, "RetryFromSearch: fill save copy from subsystem"),
    (0x144E0FD89, 0x144DB9A00, "RetryFromSearch: search object getter"),
    (0x144E0FDC3, 0x144E20EC0, "RetryFromSearch: search snapshot -> copy+0x280"),
    (0x144E10708, 0x144480680, "Reset: ShippingDemoFlag"),
    (0x144E1076E, 0x144E0E090, "Reset pending-token: callback(this, old)"),
    (0x144E10813, 0x144E05F80, "Reset consumed-continue: retry restore call"),
    (0x144E10C9F, 0x144E0D290, "Reset restored-last-battle: helper call"),
    (0x144E0E985, 0x144480680, "Challenge tail: ShippingDemoFlag"),
    (0x144E0E9AE, 0x144E04B30, "Challenge tail: new save"),
    (0x144E0E9F2, 0x144E08AE0, "Challenge tail: clear retry state"),
    (0x144E0EB1B, 0x142302EB0, "Challenge tail: event broadcast"),
]

# Relative tail-jmp checks.
JMP_CHECKS = [
    (0x144E0FCCB, 0x144E06510, "RetryFromPreviousSearch success tail jmp"),
    (0x144E10727, 0x144E0E970, "Reset challenge tail jmp"),
]


def pdata_for(pe: PE, va: int):
    return pe.pdata_lookup(va)


class RetryModel:
    """Python reference model of the recovered subsystem retry bytes."""

    def __init__(self):
        self.dword_1b0 = 0
        self.b1b4 = False
        self.b1b5 = False
        self.b1b6 = False
        self.b1b7 = False
        self.b1b8 = False
        self.b1d4 = False
        self.f3f0 = 0
        self.f418 = False
        self.f419 = False
        self.demo = False
        self.prev = None       # dict(present,present_valid,flag280,c290,c28c)
        self.copy = None
        self.d1d0 = 0
        self.d26c = 0
        self.f41c = False
        self.f41a = False

    def last_battle(self):
        self.copy = None
        self.b1b4 = True
        self.b1b6 = False
        self.b1b8 = False
        self.dword_1b0 = 0

    def _fallback(self):
        self.copy = None
        self.b1b4 = True
        self.b1b6 = False
        self.b1b8 = False
        self.dword_1b0 = 0

    def previous_search(self):
        snap = self.prev
        if not snap or not snap.get("present") or not snap.get("valid", True):
            self._fallback()
            return
        if not snap.get("flag280", False):
            self._fallback()
            return
        c = dict(snap)
        self.copy = c
        if c.get("c290", 0) > 0:
            c["c28c"] = c["c290"]
        self.b1b6 = True
        self.b1b8 = True
        self.b1b4 = False
        self.dword_1b0 = 0
        self.f41c = True
        if not self.f41a:
            self.f41a = True
        self.d26c = self.d1d0

    def from_search(self, flag280):
        self.b1b8 = False
        self.copy = {"present": True, "valid": True, "flag280": bool(flag280),
                     "c290": 0, "c28c": 0}
        self.b1b6 = bool(flag280)
        self.b1b4 = False
        self.dword_1b0 = 0

    def reset(self):
        # Returns dict(branch, returned, ...) mirroring RetryResetResult.
        if not self.demo and (self.f3f0 & 0xFF) == 1:
            if self.f419:
                return {"branch": "Challenge", "returned": False}
            self.dword_1b0 = 0
            self.b1b4 = self.b1b5 = self.b1b6 = self.b1b7 = False
            self.b1b8 = False
            self.prev = None
            self.copy = None
            self.b1d4 = False
            self.d1d0 = 1
            self.f41c = False
            self.b1d4 = True
            res = {"branch": "Challenge", "returned": True, "cleared": True}
            if not self.f41a:
                res["broadcast_41a"] = True
            self.f41a = True
            return res
        if self.f418 or self.f419:
            return {"branch": "Blocked", "returned": False}
        if self.dword_1b0 != 0:
            old = self.dword_1b0
            self.b1b6 = self.b1b7 = self.b1b8 = False
            self.copy = None
            self.dword_1b0 = 0
            return {"branch": "PendingToken1b0", "returned": True,
                    "pending_token": old}
        if self.b1b6 and self.copy and self.copy.get("present") and self.copy.get("valid", True):
            bl = self.b1b8
            self.b1b6 = False
            self.b1b7 = True
            self.b1d4 = False
            self.b1b5 = False
            self.b1b8 = False
            res = {"branch": "ConsumedContinue", "returned": True, "dispatched": True}
            if bl:
                self.d26c = self.d1d0
                res["shifted_26c"] = True
            self.copy = None
            return res
        self.b1d4 = False
        self.b1b7 = False
        if self.b1b4:
            self.b1b4 = False
            self.b1b5 = True
            res = {"branch": "RestoredLastBattle", "returned": True, "set_41c": True}
            if self.prev and self.prev.get("present") and self.prev.get("valid", True):
                self.d26c = self.d1d0
                res["restored_save"] = True
                res["shifted_26c"] = True
            self.f41c = True
            return res
        self.copy = None
        self.prev = None
        self.b1b5 = self.b1b6 = False
        return {"branch": "ClearedToNewGame", "returned": True, "cleared": True}


def snap(flag280, c290=0, c28c=0, present=True, valid=True):
    return {"present": present, "valid": valid, "flag280": flag280,
            "c290": c290, "c28c": c28c}


def run_model_cases():
    cases = []

    def record(name, fn, checks):
        m = RetryModel()
        info = fn(m) or {}
        state = {
            "dword_1b0": m.dword_1b0, "1b4": m.b1b4, "1b5": m.b1b5,
            "1b6": m.b1b6, "1b7": m.b1b7, "1b8": m.b1b8, "1d4": m.b1d4,
            "dword_1d0": m.d1d0, "dword_26c": m.d26c, "41c": m.f41c,
            "41a": m.f41a,
            "prev_present": bool(m.prev and m.prev.get("present")),
            "copy_present": bool(m.copy and m.copy.get("present")),
            "copy_c290": (m.copy or {}).get("c290"),
            "copy_c28c": (m.copy or {}).get("c28c"),
            "copy_flag280": (m.copy or {}).get("flag280"),
        }
        problems = []
        for key, want in checks.items():
            if key == "info":
                got = info
            else:
                got = state.get(key)
            if got != want:
                problems.append("%s: want %r got %r" % (key, want, got))
        cases.append({"case": name, "info": info, "state": state,
                      "expected": checks, "ok": not problems,
                      "problems": problems})

    # Command transitions.
    def cmd_last(m):
        m.b1b5 = m.b1b7 = m.b1d4 = True
        m.prev = snap(True, 11, 4)
        m.copy = snap(True, 3, 2)
        m.dword_1b0 = 0x55
        m.last_battle()
    record("last_battle_exact_bytes", cmd_last, {
        "1b4": True, "1b6": False, "1b8": False, "dword_1b0": 0,
        "copy_present": False, "1b5": True, "1b7": True, "1d4": True,
        "prev_present": True})

    def cmd_prev_ok(m):
        m.b1b5 = m.b1b7 = m.b1d4 = True
        m.d1d0 = 0x1234
        m.prev = snap(True, 7, 3)
        m.previous_search()
    record("previous_search_success", cmd_prev_ok, {
        "1b6": True, "1b8": True, "1b4": False, "dword_1b0": 0,
        "41c": True, "41a": True, "dword_26c": 0x1234,
        "copy_present": True, "copy_flag280": True, "copy_c290": 7,
        "copy_c28c": 7, "1b5": True, "1b7": True, "1d4": True})

    def cmd_prev_nonpos(m):
        m.prev = snap(True, 0, 5)
        m.previous_search()
        m2 = RetryModel()
        m2.prev = snap(True, -4, 6)
        m2.previous_search()
        return {"zero_c28c": m.copy["c28c"], "neg_c28c": m2.copy["c28c"]}
    record("previous_search_290_le_0_keeps_28c", cmd_prev_nonpos, {
        "info": {"zero_c28c": 5, "neg_c28c": 6}, "1b6": True})

    def cmd_prev_flag0(m):
        m.dword_1b0 = 0x44
        m.b1b6 = m.b1b8 = True
        m.copy = snap(True, 1, 1)
        m.prev = snap(False, 0, 0)
        m.previous_search()
    record("previous_search_flag280_false_fallback", cmd_prev_flag0, {
        "1b4": True, "1b6": False, "1b8": False,
        "copy_present": False, "dword_1b0": 0, "prev_present": True})

    def cmd_prev_null(m):
        m.prev = None
        m.previous_search()
    record("previous_search_null_fallback", cmd_prev_null, {
        "1b4": True, "1b6": False, "1b8": False, "copy_present": False})

    def cmd_prev_class_bad(m):
        m.prev = snap(True, 4, 4, valid=False)
        m.previous_search()
    record("previous_search_class_check_fallback", cmd_prev_class_bad, {
        "1b4": True, "1b6": False, "1b8": False, "copy_present": False})

    def cmd_search_true(m):
        m.dword_1b0 = 0x66
        m.b1b4 = m.b1b5 = m.b1b7 = m.b1b8 = m.b1d4 = True
        m.prev = snap(True, 9, 8)
        m.from_search(True)
    record("from_search_flag280_true", cmd_search_true, {
        "1b8": False, "1b6": True, "1b4": False, "dword_1b0": 0,
        "copy_present": True, "copy_flag280": True, "copy_c290": 0,
        "copy_c28c": 0, "1b5": True, "1b7": True, "1d4": True,
        "prev_present": True})

    def cmd_search_false(m):
        m.from_search(False)
    record("from_search_flag280_false", cmd_search_false, {
        "1b6": False, "1b4": False, "copy_present": True,
        "copy_flag280": False})

    # Reset branches.
    def r_blocked(flag):
        def fn(m):
            if flag == 418:
                m.f418 = True
            else:
                m.f419 = True
            m.dword_1b0 = 0x12
            m.b1b4 = m.b1b5 = m.b1b6 = m.b1b7 = m.b1b8 = m.b1d4 = True
            m.f41c = True
            m.prev = snap(True, 5, 5)
            m.copy = snap(True, 6, 6)
            return m.reset()
        return fn
    record("reset_blocked_418", r_blocked(418), {
        "info": {"branch": "Blocked", "returned": False},
        "dword_1b0": 0x12, "1b4": True, "1b5": True, "1b6": True,
        "1b7": True, "1b8": True, "1d4": True, "41c": True,
        "prev_present": True, "copy_present": True})
    record("reset_blocked_419", r_blocked(419), {
        "info": {"branch": "Blocked", "returned": False}, "dword_1b0": 0x12})

    def r_pending(m):
        m.dword_1b0 = 0xABCD
        m.b1b4 = m.b1b5 = m.b1b6 = m.b1b7 = m.b1b8 = m.b1d4 = True
        m.f41c = True
        m.prev = snap(True, 2, 2)
        m.copy = snap(True, 3, 3)
        return m.reset()
    record("reset_pending_token_1b0", r_pending, {
        "info": {"branch": "PendingToken1b0", "returned": True,
                 "pending_token": 0xABCD},
        "dword_1b0": 0, "1b4": True, "1b5": True, "1b6": False,
        "1b7": False, "1b8": False, "1d4": True, "41c": True,
        "prev_present": True, "copy_present": False})

    def r_consumed_bl1(m):
        m.b1b5 = m.b1b6 = m.b1b8 = m.b1d4 = True
        m.f41c = True
        m.d1d0 = 0x77
        m.prev = snap(True, 8, 8)
        m.copy = snap(True, 9, 9)
        return m.reset()
    record("reset_consumed_continue_bl1", r_consumed_bl1, {
        "info": {"branch": "ConsumedContinue", "returned": True,
                 "dispatched": True, "shifted_26c": True},
        "dword_26c": 0x77, "1b6": False, "1b7": True, "1d4": False,
        "1b5": False, "1b8": False, "copy_present": False,
        "prev_present": True, "41c": True})

    def r_consumed_bl0(m):
        m.b1b6 = True
        m.d1d0 = 0x99
        m.d26c = 0x11
        m.copy = snap(True, 0, 0)
        return m.reset()
    record("reset_consumed_continue_bl0", r_consumed_bl0, {
        "info": {"branch": "ConsumedContinue", "returned": True,
                 "dispatched": True},
        "dword_26c": 0x11, "1b7": True, "1b6": False})

    def r_copy_class_bad(m):
        m.b1b6 = m.b1b8 = m.b1b7 = m.b1d4 = True
        m.copy = snap(True, 0, 0, valid=False)
        return m.reset()
    record("reset_copy_class_bad_falls_through", r_copy_class_bad, {
        "info": {"branch": "ClearedToNewGame", "returned": True,
                 "cleared": True},
        "1b6": False, "1b7": False, "1d4": False, "copy_present": False})

    def r_restore(m):
        m.b1b4 = m.b1b5 = m.b1b7 = m.b1b8 = m.b1d4 = True
        m.d1d0 = 0x31
        m.d26c = 0x10
        m.prev = snap(False, 0, 0)
        return m.reset()
    record("reset_restored_last_battle_usable_prev", r_restore, {
        "info": {"branch": "RestoredLastBattle", "returned": True,
                 "set_41c": True, "restored_save": True,
                 "shifted_26c": True},
        "dword_26c": 0x31, "1b4": False, "1b5": True, "1b7": False,
        "1d4": False, "1b8": True, "41c": True})

    def r_restore_null(m):
        m.b1b4 = True
        m.b1d4 = True
        m.d1d0 = 0x32
        m.d26c = 0x20
        m.prev = None
        return m.reset()
    record("reset_restored_last_battle_null_prev", r_restore_null, {
        "info": {"branch": "RestoredLastBattle", "returned": True,
                 "set_41c": True},
        "dword_26c": 0x20, "1b5": True, "1d4": False, "41c": True})

    def r_restore_bad(m):
        m.b1b4 = True
        m.prev = snap(True, 2, 2, valid=False)
        return m.reset()
    record("reset_restored_last_battle_class_bad_prev", r_restore_bad, {
        "info": {"branch": "RestoredLastBattle", "returned": True,
                 "set_41c": True},
        "1b5": True})

    def r_clear(m):
        m.b1b6 = m.b1b7 = m.b1b8 = m.b1b5 = m.b1d4 = True
        m.f41c = True
        m.prev = snap(True, 3, 3)
        m.copy = snap(True, 4, 4, valid=False)
        return m.reset()
    record("reset_cleared_to_new_game", r_clear, {
        "info": {"branch": "ClearedToNewGame", "returned": True,
                 "cleared": True},
        "copy_present": False, "prev_present": False, "1b5": False,
        "1b6": False, "1b7": False, "1d4": False, "1b8": True, "41c": True})

    def r_challenge_reset(m, f418=False):
        m.f3f0 = 1
        m.f418 = f418
        m.dword_1b0 = 0xDEAD
        m.b1b4 = m.b1b5 = m.b1b6 = m.b1b7 = m.b1b8 = m.b1d4 = True
        m.f41c = True
        m.prev = snap(True, 1, 1)
        m.copy = snap(True, 2, 2)
        return m.reset()
    record("reset_challenge_tail", lambda m: r_challenge_reset(m, True), {
        "info": {"branch": "Challenge", "returned": True,
                 "cleared": True, "broadcast_41a": True},
        "dword_1b0": 0, "1b4": False, "1b5": False, "1b6": False,
        "1b7": False, "1b8": False, "1d4": True, "dword_1d0": 1,
        "41c": False, "41a": True, "prev_present": False,
        "copy_present": False})

    def r_challenge_419(m):
        m.f3f0 = 1
        m.f419 = True
        m.b1b4 = m.b1d4 = True
        m.f41c = True
        return m.reset()
    record("reset_challenge_recheck_419_returns_false", r_challenge_419, {
        "info": {"branch": "Challenge", "returned": False},
        "1b4": True, "1d4": True, "41c": True, "dword_1d0": 0})

    def r_challenge_214(m):
        m.f3f0 = 2
        return m.reset()
    record("reset_3f0_eq_2_not_challenge", r_challenge_214, {
        "info": {"branch": "ClearedToNewGame", "returned": True,
                 "cleared": True}})

    def r_demo(m):
        m.f3f0 = 1
        m.demo = True
        m.b1b4 = True
        return m.reset()
    record("reset_demo_3f0_eq_1_normal_path", r_demo, {
        "info": {"branch": "RestoredLastBattle", "returned": True,
                 "set_41c": True}, "1b5": True})

    def r_demo_blocked(m):
        m.f3f0 = 1
        m.demo = True
        m.f418 = True
        return m.reset()
    record("reset_demo_blocked_418", r_demo_blocked, {
        "info": {"branch": "Blocked", "returned": False}})

    return cases


def bundle_checks():
    path = REPO_ROOT / "analysis" / "gameplay" / "story_bundle.json"
    out = {"path": str(path), "ok": False, "commands": {}, "problems": []}
    if not path.is_file():
        out["problems"].append("story_bundle.json missing")
        return out
    doc = json.loads(path.read_text(encoding="utf-8"))
    wanted = {
        "BCS_ChobiCommand_RetryFromLastBattleOnRetry": [
            ("cs_event_end06_00", 17)],
        "BCS_ChobiCommand_RetryFromPreviousSearchOnRetry": [
            ("cs_event_end09_00", 26), ("cs_event_end10_00", 34)],
        "BCS_ChobiCommand_RetryFromSearchOnRetry": [
            ("cs_event_100_00", 11), ("cs_event_end02_00", 54),
            ("cs_event_end03_00", 27), ("cs_event_end05_00", 11),
            ("cs_event_end07_01", 25), ("cs_event_end08_00", 31)],
        "BCS_ChobiCommand_ApplyBattleStartBonus": [
            ("cs_battle_start", 0)],
    }
    found = {key: [] for key in wanted}
    for script in doc.get("assets", []):
        for exp in script.get("exports", []):
            cls = exp.get("class_name", "")
            if cls in wanted:
                found[cls].append((script.get("script_id"), exp.get("export_index")))
    for cls, expect in wanted.items():
        got = sorted(found[cls])
        exp = sorted(expect)
        out["commands"][cls] = {"found": got, "expected": exp,
                                "ok": got == exp}
        if got != exp:
            out["problems"].append("%s exports %r != %r" % (cls, got, exp))
    out["ok"] = not out["problems"]
    return out


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--exe", default=DEFAULT_EXE)
    ap.add_argument("--out", default=str(REPO_ROOT / "reports" / "evidence" / "fix12" / "agent6"))
    ap.add_argument("--skip-exe", action="store_true",
                    help="skip original-exe byte checks (model + bundle only)")
    args = ap.parse_args()

    out_dir = Path(args.out)
    out_dir.mkdir(parents=True, exist_ok=True)
    problems = []

    exe_path = Path(args.exe)
    exe_section = {"path": str(exe_path), "skipped": bool(args.skip_exe)}
    byte_results = []
    call_results = []
    jmp_results = []
    functions = {}

    if not args.skip_exe:
        if not exe_path.is_file():
            problems.append("exe not found: %s" % exe_path)
        else:
            raw = exe_path.read_bytes()
            size = len(raw)
            sha = hashlib.sha256(raw).hexdigest()
            pe = PE(exe_path)
            exe_section.update({
                "size": size, "sha256": sha, "image_base": hex(pe.image_base),
                "pinned_size": PIN_SIZE, "pinned_sha256": PIN_SHA256,
                "pinned_image_base": hex(PIN_IMAGE_BASE),
                "size_ok": size == PIN_SIZE, "sha256_ok": sha == PIN_SHA256,
            })
            if size != PIN_SIZE:
                problems.append("exe size mismatch: %d != %d" % (size, PIN_SIZE))
            if sha != PIN_SHA256:
                problems.append("exe sha256 mismatch: %s" % sha)
            if pe.image_base != PIN_IMAGE_BASE:
                problems.append("image base mismatch: %#x" % pe.image_base)

            for va, hexbytes, desc in BYTE_CHECKS:
                want = bytes.fromhex(hexbytes)
                got = pe.read_va(va, len(want))
                ok = got == want
                byte_results.append({"va": hex(va), "bytes": hexbytes,
                                     "desc": desc, "ok": ok,
                                     "got": None if got is None else got.hex()})
                if not ok:
                    problems.append("byte mismatch at %#x (%s): got %s" % (
                        va, desc, None if got is None else got.hex()))

            for va, target, desc in CALL_CHECKS:
                got = rel32_target(pe, va)
                ok = got == target
                call_results.append({"va": hex(va),
                                     "target": None if got is None else hex(got),
                                     "expected": hex(target), "desc": desc,
                                     "ok": ok})
                if not ok:
                    problems.append("call target mismatch at %#x (%s): got %s" % (
                        va, desc, None if got is None else hex(got)))

            for va, target, desc in JMP_CHECKS:
                got = rel32_jmp_target(pe, va)
                ok = got == target
                jmp_results.append({"va": hex(va),
                                    "target": None if got is None else hex(got),
                                    "expected": hex(target), "desc": desc,
                                    "ok": ok})
                if not ok:
                    problems.append("jmp target mismatch at %#x (%s): got %s" % (
                        va, desc, None if got is None else hex(got)))

            for name, va in [
                ("retry_from_last_battle_on_retry", F_LAST_BATTLE),
                ("retry_from_previous_search_on_retry", F_PREV_SEARCH),
                ("retry_fallback_tail", F_PREV_FALLBACK),
                ("retry_from_search_on_retry", F_FROM_SEARCH),
                ("reset_progress_for_new_game", F_RESET),
                ("challenge_tail", F_CHALLENGE_TAIL),
                ("challenge_clear", F_CHALLENGE_CLEAR),
                ("pending_token_callback", F_PENDING_CALLBACK),
                ("get_retry_open_level_options", F_GET_RETRY_OPTIONS),
                ("challenge_check", F_CHALLENGE_CHECK),
            ]:
                functions[name] = {"va": hex(va), "pdata": pdata_for(pe, va)}
            functions["retry_from_previous_search_on_retry"]["pdata_fragments"] = \
                pe.pdata_fragments(F_PREV_SEARCH)

    model_cases = run_model_cases()
    for case in model_cases:
        if not case["ok"]:
            problems.append("model case failed: %s (%s)" % (
                case["case"], "; ".join(case["problems"])))

    bundle = bundle_checks()
    if not bundle["ok"]:
        problems.extend("bundle: " + p for p in bundle["problems"])

    report = {
        "schema": "fix12.agent6.retry_save_state_probe.v1",
        "task": "fix12",
        "agent": 6,
        "method": "raw PE byte/call/jmp anchors (stdlib) + recovered reference model + decoded bundle check",
        "exe": exe_section,
        "functions": functions,
        "byte_checks": {
            "total": len(byte_results),
            "passed": sum(1 for c in byte_results if c["ok"]),
            "rows": byte_results,
        },
        "call_checks": {
            "total": len(call_results),
            "passed": sum(1 for c in call_results if c["ok"]),
            "rows": call_results,
        },
        "jmp_checks": {
            "total": len(jmp_results),
            "passed": sum(1 for c in jmp_results if c["ok"]),
            "rows": jmp_results,
        },
        "recovered_rules": [
            "RetryFromLastBattleOnRetry 0x144e0f840: +1b4=1, qword +1c8=0, dword +1b0=0, +1b6=0, +1b8=0",
            "RetryFromPreviousSearchOnRetry 0x144e0f870: null/class-invalid +1c0 or byte[+0x280]==0 -> fallback 0x144e0fcd0 (+1b4=1,+1b6=0,+1b8=0,+1c8=0,+1b0=0); success copies snapshot to +1c8, +0x28c=+0x290 when +0x290>0, sets +1b6=+1b8=1, +1b4=+1b0=0, +41c=1, +41a broadcast, +26c=+1d0, tail-jumps 0x144e06510",
            "RetryFromSearchOnRetry 0x144e0fd00: +1b8=0; copy save[+3d8] or new save into +1c8; call 0x144e13730; search snapshot 0x144e20ec0 writes copy+0x280 unless obj+0xc8!=0; +1b6=copy[+0x280]; +1b4=0; +1b0=0",
            "ResetProgressForNewGame 0x144e106f0 challenge: !demo && byte[+3f0]==1 -> 0x144e0e970 rechecks !demo, +3f0==1, +419==0 (not +418); new save via 0x144e04b30; 0x144e08ae0 clears +41c/qword+1b0/+1b8/+1c8/+1c0/+1d4 and sets +1d0=1; tail sets +1d4=1, +232=0, +41a broadcast, returns 1",
            "ResetProgressForNewGame 0x144e106f0 normal precedence: +418|+419 -> return 0; +1b0 -> clear +1b6/+1b7/+1b8/+1c8/+1b0, call 0x144e0e090, return 1; +1b6 & usable +1c8 -> word[+1b6]=0x0100, +1d4=+1b5=+1b8=0, call 0x144e05f80, if bl +26c=+1d0, +1c8=0, return 1; +1b4 -> +1b4=0,+1b5=1, restore +1c0 save when usable (+26c=+1d0), +41c=1, call 0x144e0d290, return 1; else +1c8=+1c0=0, word[+1b5]=0, rebuild, return 1",
        ],
        "model_cases": {
            "total": len(model_cases),
            "passed": sum(1 for c in model_cases if c["ok"]),
            "rows": model_cases,
        },
        "bundle_commands": bundle,
        "problems": problems,
        "verdict": "PASS" if not problems else "FAIL",
    }

    probe_path = out_dir / "retry_save_state_probe.json"
    probe_path.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n",
                          encoding="utf-8", newline="\n")

    if not args.skip_exe:
        print("exe: %s (%d B, sha256 %s)" % (
            exe_path, exe_section.get("size", -1), exe_section.get("sha256")))
        print("pins: size_ok=%s sha256_ok=%s image_base=%s" % (
            exe_section.get("size_ok"), exe_section.get("sha256_ok"),
            exe_section.get("image_base")))
        print("byte_checks: %d/%d" % (report["byte_checks"]["passed"],
                                      len(byte_results)))
        print("call_checks: %d/%d" % (report["call_checks"]["passed"],
                                      len(call_results)))
        print("jmp_checks: %d/%d" % (report["jmp_checks"]["passed"],
                                     len(jmp_results)))
    print("model_cases: %d/%d" % (report["model_cases"]["passed"],
                                  len(model_cases)))
    print("bundle_commands_ok: %s" % bundle["ok"])
    print("wrote: %s" % probe_path)
    if problems:
        for p in problems:
            print("PROBLEM: %s" % p)
        print("VERDICT: FAIL")
        return 1
    print("VERDICT: PASS")
    return 0


if __name__ == "__main__":
    sys.exit(main())
