#!/usr/bin/env python3
"""F6 agent-38: Unicorn emulation of the real original GetRetryOpenLevelOptions.

Independent, deterministic execution evidence for the original Shipping exe
`0x144e65a70` (impl) over the full F6 truth-table grid and an extended edge
grid. Unlike the static byte-anchor probe (agent-22
`tools/parity/fix12_agent22_retry_open_level_options.py`), this tool runs the
actual decoded x86-64 instructions of the pinned executable in Unicorn, with
only the OS/intrinsics boundary stubbed and asserted (GameInstance getter,
subsystem getter, FString ctor/alloc/memcpy/free, ShippingDemoFlag hook only
when emulating a demo build).

Facts re-verified from the pinned exe bytes (see ANCHORS):
  * impl 0x144e65a70..0x144e65be5 (pdata 0x144e65a70..0x144e65be6).
  * 0x144e65a90 call GameInstance getter 0x143d87310; null -> NewGame literal.
  * 0x144e65a9d call subsystem getter 0x144da8e20; null -> NewGame literal.
  * 0x144e65aad call ChallengeCheck 0x144e0c370:
      - calls ShippingDemoFlag 0x144480680 (bytes 32 c0 c3 = xor al,al; ret)
      - returns (demo==0 && byte[subsystem+0x3f0]==1) exactly.
  * 0x144e65ac2 cmp byte [rbx+0x1b7],0 -> continue flag checked BEFORE block flags.
  * 0x144e65ad9/0x144e65ae2 cmp byte [rbx+0x1d4]/[rbx+0x1b5],0 -> empty literal.
  * Otherwise "From=NewGame?" (0x14793e988, 13 chars); continue is
    "From=Continue?" (0x14793e968, 14 chars); empty path returns FString{0,0}.
  * CORRECTION to agent-22 anchor description: 0x144e65b3d `mov ebx,0xc` is NOT
    the NewGame literal length. It is the temp-cleanup flag word used at
    0x144e65b48 (`and ebx,~8`), 0x144e65b52 (`test bl,4` -> free the NewGame
    temp at [rsp+0x60]) and 0x144e65b69 (`test bl,2` -> free the empty-path
    temp at [rsp+0x40]; empty path sets ebx=0xa at 0x144e65b22). The Continue
    path jumps straight to 0x144e65b73 without using ebx. The real literal
    lengths are observed from the emulated FString ctor (13 / 14).

Usage (from repo root):
  python tools/rev/fix12_agent38_retry_open_level_options_emulation.py \
      --exe C:/dgps4-cache/original/PUKEY_GODDESS_SHOT_TRICK/Binaries/Win64/PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe \
      --out reports/evidence/fix12/agent38

Requires: unicorn (pip install unicorn). Optional: capstone (only for the
disasm annotation echo; anchors/LEAs are validated with raw bytes + struct).
Exit code 0 only when pin, anchors, calls, LEAs, literals and every emulated
row (canonical 192 + extended 1600) match.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import struct
import sys
import time
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_EXE = (
    r"C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64"
    r"\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe"
)
PIN_SIZE = 151393064
PIN_SHA256 = "9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082"

IMPL = 0x144E65A70
IMPL_RET = 0x144E65BE5
CHALLENGE = 0x144E0C370
CHALLENGE_RET = 0x144E0C39A
DEMO = 0x144480680
LIT_CONT = 0x14793E968
LIT_NEW = 0x14793E988
STUB_GI = 0x143D87310
STUB_SUB = 0x144DA8E20
STUB_FSTR_CTOR = 0x14115EC10
STUB_FSTR_ALLOC = 0x14115D520
STUB_MEMCPY = 0x1467D6535
STUB_FREE = 0x1411C4430

STACK = 0x10000000
STACK_SIZE = 0x400000
HEAP = 0x20000000
HEAP_SIZE = 0x200000
OUT = HEAP + 0x4000
FAKE_WIDGET = HEAP + 0x1000
FAKE_GI = HEAP + 0x2000
FAKE_SUB = HEAP + 0x3000
HEAP_BASE = HEAP + 0x10000

CONTINUE_STR = "From=Continue?"
NEWGAME_STR = "From=NewGame?"

# Raw byte anchors (verified against the pinned exe; see tool docstring).
ANCHORS = [
    (0x144E65A70, "48895c240848896c2410565741564883ec70", "impl prologue"),
    (0x144E65A82, "4533f6", "impl: xor r14d,r14d"),
    (0x144E65A85, "488bfa", "impl: mov rdi,rdx (sret FString out)"),
    (0x144E65A90, "e87b18f2fe", "impl: call 0x143d87310 (GameInstance getter)"),
    (0x144E65A95, "4885c0", "impl: test rax,rax"),
    (0x144E65A98, "7435", "impl: je 0x144e65acf (no GI)"),
    (0x144E65A9D, "e87e33f4ff", "impl: call 0x144da8e20 (subsystem getter)"),
    (0x144E65AA5, "4885c0", "impl: test rax,rax"),
    (0x144E65AA8, "7428", "impl: je 0x144e65ad2 (no subsystem)"),
    (0x144E65AAD, "e8be68faff", "impl: call 0x144e0c370 (ChallengeCheck)"),
    (0x144E65AB2, "84c0", "impl: test al,al"),
    (0x144E65AB4, "740c", "impl: je 0x144e65ac2 (not challenge)"),
    (0x144E65AB6, "4c8937", "impl: mov [rdi],r14 (empty FString data=null)"),
    (0x144E65AB9, "4c897708", "impl: mov [rdi+8],r14 (empty FString len/cap=0)"),
    (0x144E65AC2, "4438b3b7010000", "impl: cmp byte [rbx+0x1b7],r14b (continue flag)"),
    (0x144E65AC9, "7407", "impl: je 0x144e65ad2 (no continue)"),
    (0x144E65ACB, "b001", "impl: mov al,1 (continue seen)"),
    (0x144E65AD9, "4438b3d4010000", "impl: cmp byte [rbx+0x1d4],r14b (block flag 1)"),
    (0x144E65AE2, "4438b3b5010000", "impl: cmp byte [rbx+0x1b5],r14b (block flag 2)"),
    (0x144E65AEB, "84c0", "impl: test al,al"),
    (0x144E65AF1, "7425", "impl: je 0x144e65b18 (empty branch)"),
    (0x144E65AF3, "488d156e8ead02", "impl: lea rdx,[rip+0x2ad8e6e] -> 0x14793e968"),
    (0x144E65B18, "4c89742448", "impl: empty path: mov [rsp+0x48],r14"),
    (0x144E65B22, "bb0a000000", "impl: empty path cleanup flag word ebx=0xa (bit1 -> free [rsp+0x40])"),
    (0x144E65B2C, "488d15558ead02", "impl: lea rdx,[rip+0x2ad8e55] -> 0x14793e988"),
    (0x144E65B33, "488d4c2460", "impl: lea rcx,[rsp+0x60] (temp FString)"),
    (0x144E65B3D, "bb0c000000",
     "impl: NewGame-path temp-cleanup flag word ebx=0xc (NOT literal length; "
     "bit2 -> free [rsp+0x60] via test bl,4)"),
    (0x144E65B48, "83e3f7", "impl: and ebx,~8"),
    (0x144E65B52, "f6c304", "impl: test bl,4 (free NewGame temp [rsp+0x60])"),
    (0x144E65B69, "f6c302", "impl: test bl,2 (free empty temp [rsp+0x40])"),
    (0x144E65B7D, "4c8937", "impl: zero sret FString data"),
    (0x144E65BC1, "4885f6", "impl: test rsi,rsi (literal temp)"),
    (0x144E65BE5, "c3", "impl: ret"),
    (0x144E0C370, "40534883ec20488bd9", "ChallengeCheck prologue"),
    (0x144E0C379, "e8024367ff", "ChallengeCheck: call 0x144480680 (ShippingDemoFlag)"),
    (0x144E0C37E, "84c0", "ChallengeCheck: test al,al"),
    (0x144E0C380, "7511", "ChallengeCheck: jne 0x144e0c393 (demo -> false)"),
    (0x144E0C382, "80bbf003000001", "ChallengeCheck: cmp byte [rbx+0x3f0],1 (exact)"),
    (0x144E0C389, "7508", "ChallengeCheck: jne 0x144e0c393"),
    (0x144E0C38B, "b001", "ChallengeCheck: mov al,1"),
    (0x144E0C393, "32c0", "ChallengeCheck: xor al,al"),
    (0x144E0C39A, "c3", "ChallengeCheck: ret"),
    (0x144480680, "32c0c3", "ShippingDemoFlag: xor al,al; ret (false in Shipping)"),
]

CALL_CHECKS = [
    (0x144E65A90, STUB_GI, "impl -> GameInstance getter"),
    (0x144E65A9D, STUB_SUB, "impl -> subsystem getter"),
    (0x144E65AAD, CHALLENGE, "impl -> ChallengeCheck"),
    (0x144E0C379, DEMO, "ChallengeCheck -> ShippingDemoFlag"),
    (0x144E65B64, STUB_FREE, "impl -> free #1"),
    (0x144E65B78, STUB_FREE, "impl -> free #2"),
    (0x144E65BC9, STUB_FREE, "impl -> free #3"),
    (0x144E65B38, STUB_FSTR_CTOR, "impl NewGame -> FString ctor"),
    (0x144E65AFF, STUB_FSTR_CTOR, "impl Continue -> FString ctor"),
]

LEA_CHECKS = [
    (0x144E65AF3, LIT_CONT, CONTINUE_STR, "impl Continue literal"),
    (0x144E65B2C, LIT_NEW, NEWGAME_STR, "impl NewGame literal"),
]

# Anchor addresses that must be visited by at least one emulated row
# (branch coverage proof of the truth table).
TRACE_HOOKS = [
    ("impl_challenge_check", 0x144E65AAD),
    ("impl_continue_check", 0x144E65AC2),
    ("impl_continue_literal", 0x144E65AF3),
    ("impl_block_check", 0x144E65AD9),
    ("impl_empty_literal", 0x144E65B18),
    ("impl_newgame_literal", 0x144E65B2C),
    ("impl_no_gi_path", 0x144E65ACF),
    ("impl_empty_early", 0x144E65AB6),
    ("challenge_entry", CHALLENGE),
    ("challenge_demo_false", 0x144E0C393),
    ("challenge_true", 0x144E0C38B),
    ("demo_flag_entry", DEMO),
]


class PE:
    """Minimal PE32+ parser with RVA<->file-offset mapping."""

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
        self.size_of_headers = struct.unpack_from("<I", data, opt + 60)[0]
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

    def off_for_va(self, va: int):
        rva = va - self.image_base
        for s in self.sections:
            if s["vaddr"] <= rva < s["vaddr"] + max(s["vsize"], s["rawsize"]):
                d = rva - s["vaddr"]
                return s["rawptr"] + d if d < s["rawsize"] else None
        return None

    def read_va(self, va: int, n: int):
        o = self.off_for_va(va)
        if o is None or o + n > len(self.data):
            return None
        return self.data[o:o + n]

    def pdata_lookup(self, va: int):
        prva, psz = self.dd[3]
        o = self.off_for_va(self.image_base + prva)
        if o is None or psz < 12:
            return None
        rva = va - self.image_base
        for i in range(psz // 12):
            b, e, u = struct.unpack_from("<III", self.data, o + 12 * i)
            if b <= rva < e:
                return (hex(self.image_base + b), hex(self.image_base + e),
                        hex(self.image_base + u))
        return None


def u16z(uc, va, maxc=256):
    raw = bytes(uc.mem_read(va, maxc * 2))
    out = []
    for i in range(0, len(raw), 2):
        c = struct.unpack_from("<H", raw, i)[0]
        if c == 0:
            break
        out.append(chr(c))
    return "".join(out)


def expected(has_gi, has_sub, demo, f3f0, f1b7, f1d4, f1b5):
    """Truth table recovered from the byte anchors (static reference)."""
    if not has_gi or not has_sub:
        return NEWGAME_STR
    if (not demo) and ((f3f0 & 0xFF) == 1):
        return ""
    if f1b7 & 0xFF:
        return CONTINUE_STR
    if (f1d4 & 0xFF) or (f1b5 & 0xFF):
        return ""
    return NEWGAME_STR


class Emu:
    def __init__(self, pe: PE, uc_mod):
        Uc = uc_mod.Uc
        self.uc_mod = uc_mod
        self.pe = pe
        self.uc = Uc(uc_mod.UC_ARCH_X86, uc_mod.UC_MODE_64)
        base = pe.image_base
        size = (pe.size_of_image + 0xFFF) & ~0xFFF
        self.uc.mem_map(base, size, uc_mod.UC_PROT_ALL)
        for s in pe.sections:
            if s["rawsize"] > 0 and s["rawptr"] + s["rawsize"] <= len(pe.data):
                self.uc.mem_write(base + s["vaddr"],
                                  pe.data[s["rawptr"]:s["rawptr"] + s["rawsize"]])
        self.uc.mem_map(STACK, STACK_SIZE, uc_mod.UC_PROT_ALL)
        self.uc.mem_map(HEAP, HEAP_SIZE, uc_mod.UC_PROT_ALL)
        self.row = None
        self.done = False
        from unicorn.x86_const import (
            UC_X86_REG_RAX, UC_X86_REG_RBX, UC_X86_REG_RCX, UC_X86_REG_RDX,
            UC_X86_REG_RSI, UC_X86_REG_RDI, UC_X86_REG_RBP, UC_X86_REG_RSP,
            UC_X86_REG_R8, UC_X86_REG_R9, UC_X86_REG_R10, UC_X86_REG_R11,
            UC_X86_REG_R12, UC_X86_REG_R13, UC_X86_REG_R14, UC_X86_REG_R15,
            UC_X86_REG_RIP,
        )
        self.regs = dict(rax=UC_X86_REG_RAX, rbx=UC_X86_REG_RBX,
                         rcx=UC_X86_REG_RCX, rdx=UC_X86_REG_RDX,
                         rsi=UC_X86_REG_RSI, rdi=UC_X86_REG_RDI,
                         rbp=UC_X86_REG_RBP, rsp=UC_X86_REG_RSP,
                         r8=UC_X86_REG_R8, r9=UC_X86_REG_R9,
                         r10=UC_X86_REG_R10, r11=UC_X86_REG_R11,
                         r12=UC_X86_REG_R12, r13=UC_X86_REG_R13,
                         r14=UC_X86_REG_R14, r15=UC_X86_REG_R15,
                         rip=UC_X86_REG_RIP)
        self._hook_code = uc_mod.UC_HOOK_CODE
        self.add_hook(IMPL_RET, self._hook_done)
        self.add_hook(STUB_GI, self._hook_gi)
        self.add_hook(STUB_SUB, self._hook_sub)
        self.add_hook(STUB_FSTR_CTOR, self._hook_ctor)
        self.add_hook(STUB_FSTR_ALLOC, self._hook_alloc)
        self.add_hook(STUB_MEMCPY, self._hook_memcpy)
        self.add_hook(STUB_FREE, self._hook_free)
        for name, va in TRACE_HOOKS:
            self._add_trace(va, name)
        self.uc.reg_write(self.regs["rsp"], STACK + STACK_SIZE - 0x1000)

    def add_hook(self, va, cb):
        return self.uc.hook_add(self._hook_code, cb, begin=va, end=va)

    def _add_trace(self, va, name):
        def h(uc, addr, size, user):
            self.row["trace"].append(name)
        self.uc.hook_add(self._hook_code, h, begin=va, end=va)

    def _ret(self, rax):
        uc = self.uc
        rsp = uc.reg_read(self.regs["rsp"])
        ra = struct.unpack("<Q", uc.mem_read(rsp, 8))[0]
        uc.reg_write(self.regs["rsp"], rsp + 8)
        uc.reg_write(self.regs["rax"], rax & 0xFFFFFFFFFFFFFFFF)
        uc.reg_write(self.regs["rip"], ra)
        uc.emu_stop()

    def _hook_done(self, uc, addr, size, user):
        self.done = True
        uc.emu_stop()

    def _hook_gi(self, uc, addr, size, user):
        self.row["gi_calls"] += 1
        self._ret(FAKE_GI if self.row["has_gi"] else 0)

    def _hook_sub(self, uc, addr, size, user):
        self.row["sub_calls"] += 1
        self._ret(FAKE_SUB if self.row["has_subsystem"] else 0)

    def _hook_ctor(self, uc, addr, size, user):
        out = uc.reg_read(self.regs["rcx"])
        src = uc.reg_read(self.regs["rdx"])
        s = u16z(uc, src)
        n = len(s)
        buf = self.row["bump"]
        enc = s.encode("utf-16-le") + b"\0\0"
        uc.mem_write(buf, enc)
        self.row["bump"] += (len(enc) + 15) & ~15
        uc.mem_write(out, struct.pack("<QII", buf, n, n + 1))
        self.row["ctor"].append({"va": src, "str": s, "len": n})
        self._ret(out)

    def _hook_alloc(self, uc, addr, size, user):
        rsp = uc.reg_read(self.regs["rsp"])
        out_ptr = struct.unpack("<Q", uc.mem_read(rsp + 0x28, 8))[0]
        ln = struct.unpack("<I", uc.mem_read(rsp + 0x30, 4))[0]
        buf = self.row["bump"]
        self.row["bump"] += ((ln * 2) + 31) & ~15
        uc.mem_write(out_ptr, struct.pack("<Q", buf))
        uc.mem_write(out_ptr + 0xC, struct.pack("<I", ln + 1))
        self._ret(buf)

    def _hook_memcpy(self, uc, addr, size, user):
        dst = uc.reg_read(self.regs["rcx"])
        src = uc.reg_read(self.regs["rdx"])
        n = uc.reg_read(self.regs["r8"])
        if n:
            uc.mem_write(dst, bytes(uc.mem_read(src, n)))
        self._ret(dst)

    def _hook_free(self, uc, addr, size, user):
        self._ret(0)

    def _hook_demo_override(self, uc, addr, size, user):
        self._ret(1 if self.row["demo"] else 0)

    def run_row(self, has_gi, has_sub, demo, f3f0, f1b7, f1d4, f1b5):
        uc = self.uc
        self.row = dict(has_gi=has_gi, has_subsystem=has_sub, demo=demo,
                        f3f0=f3f0, f1b7=f1b7, f1d4=f1d4, f1b5=f1b5,
                        trace=[], ctor=[], gi_calls=0, sub_calls=0,
                        bump=HEAP_BASE, demo_hook=False)
        # demo==0 executes the real 0x144480680 bytes; demo==1 is a test-only
        # hook overriding ShippingDemoFlag's return to emulate a demo build.
        h = None
        if demo:
            self.row["demo_hook"] = True
            h = self.add_hook(DEMO, self._hook_demo_override)
        self.done = False
        uc.mem_write(HEAP, bytes(0x1000))
        uc.mem_write(FAKE_SUB, bytes(0x1000))
        uc.mem_write(OUT, bytes(0x40))
        sub = bytearray(0x500)
        sub[0x1B4] = 0
        sub[0x1B5] = f1b5 & 0xFF
        sub[0x1B6] = 0
        sub[0x1B7] = f1b7 & 0xFF
        sub[0x1B8] = 0
        sub[0x1D4] = f1d4 & 0xFF
        sub[0x3F0] = f3f0 & 0xFF
        uc.mem_write(FAKE_SUB, bytes(sub))
        for name in ("rax", "rbx", "rsi", "rdi", "rbp", "r8", "r9", "r10",
                     "r11", "r12", "r13", "r14", "r15"):
            uc.reg_write(self.regs[name], 0)
        rsp0 = STACK + STACK_SIZE - 0x2000
        uc.mem_write(rsp0, struct.pack("<Q", 0xDEADBEEF))
        uc.reg_write(self.regs["rsp"], rsp0)
        uc.reg_write(self.regs["rcx"], FAKE_WIDGET)
        uc.reg_write(self.regs["rdx"], OUT)
        pc = IMPL
        steps = 0
        try:
            while not self.done and steps < 200:
                uc.emu_start(pc, 0, count=200000)
                steps += 1
                pc = uc.reg_read(self.regs["rip"])
                if self.done:
                    break
                if pc == 0xDEADBEEF:
                    raise RuntimeError("returned to sentinel without hitting IMPL_RET")
        finally:
            if h is not None:
                uc.hook_del(h)
        if not self.done:
            raise RuntimeError("emulation did not reach IMPL_RET; RIP=%#x" % pc)
        ptr = struct.unpack("<Q", uc.mem_read(OUT, 8))[0]
        ln = struct.unpack("<I", uc.mem_read(OUT + 8, 4))[0]
        cap = struct.unpack("<I", uc.mem_read(OUT + 0xC, 4))[0]
        if ln and ptr:
            s = u16z(uc, ptr, maxc=ln + 1)[:ln]
        else:
            s = ""
        return dict(observed=s, out_ptr=ptr, out_len=ln, out_cap=cap,
                    ctor=list(self.row["ctor"]), trace=list(self.row["trace"]),
                    gi_calls=self.row["gi_calls"],
                    sub_calls=self.row["sub_calls"],
                    demo_hook=self.row["demo_hook"])


def verify_anchors(pe: PE):
    failed = []
    for va, hx, note in ANCHORS:
        want = bytes.fromhex(hx)
        got = pe.read_va(va, len(want))
        if got != want:
            failed.append(dict(va=hex(va), note=note,
                               want=hx, got=got.hex() if got else None))
    return len(ANCHORS), failed


def verify_calls(pe: PE):
    failed = []
    for va, target, note in CALL_CHECKS:
        raw = pe.read_va(va, 5)
        ok = False
        got = None
        if raw and raw[0] == 0xE8:
            rel = struct.unpack_from("<i", raw, 1)[0]
            got = va + 5 + rel
            ok = got == target
        if not ok:
            failed.append(dict(va=hex(va), note=note, want=hex(target),
                               got=hex(got) if got else None))
    return len(CALL_CHECKS), failed


def verify_leas(pe: PE):
    failed = []
    targets = []
    for va, want, text, note in LEA_CHECKS:
        raw = pe.read_va(va, 7)
        ok = False
        got = None
        if raw and raw[:3] == b"\x48\x8d\x15":
            disp = struct.unpack_from("<i", raw, 3)[0]
            got = va + 7 + disp
            ok = got == want
        if not ok:
            failed.append(dict(va=hex(va), note=note, want=hex(want),
                               got=hex(got) if got else None))
        targets.append((va, want, text, note, got))
    return targets, failed


def verify_literals(pe: PE):
    out = {}
    ok = True
    for label, va, want in (("continue", LIT_CONT, CONTINUE_STR),
                            ("newgame", LIT_NEW, NEWGAME_STR)):
        raw = pe.read_va(va, 64)
        s = ""
        if raw:
            for i in range(0, len(raw) - 1, 2):
                c = struct.unpack_from("<H", raw, i)[0]
                if c == 0:
                    break
                s += chr(c)
        match = (s == want)
        ok = ok and match
        out[label] = dict(va=hex(va), text=s, chars=len(s),
                          utf16le_hex=s.encode("utf-16-le").hex(),
                          terminator_hex="0000",
                          expected=want, ok=match)
    return out, ok


def collect_row(emu, has_gi, has_sub, demo, f3f0, f1b7, f1d4, f1b5):
    r = emu.run_row(has_gi, has_sub, demo, f3f0, f1b7, f1d4, f1b5)
    exp = expected(has_gi, has_sub, demo, f3f0, f1b7, f1d4, f1b5)
    row = dict(has_gi=has_gi, has_subsystem=has_sub, demo_build=demo,
               f3f0=f3f0, f1b7=f1b7, f1d4=f1d4, f1b5=f1b5,
               expected=exp, observed=r["observed"],
               out_len=r["out_len"], out_cap=r["out_cap"],
               out_ptr=hex(r["out_ptr"]), ctor=r["ctor"],
               trace=r["trace"], gi_calls=r["gi_calls"],
               sub_calls=r["sub_calls"], demo_hook=r["demo_hook"])
    errs = []
    if r["observed"] != exp:
        errs.append("value_mismatch")
    if exp == "":
        if not (r["out_len"] == 0 and r["out_cap"] == 0 and r["out_ptr"] == 0):
            errs.append("empty_schema")
        if r["ctor"]:
            errs.append("empty_ctor_called")
    else:
        lit_va = LIT_CONT if exp == CONTINUE_STR else LIT_NEW
        if r["out_len"] != len(exp) or r["out_cap"] != len(exp) + 1:
            errs.append("len_cap_schema")
        if len(r["ctor"]) != 1 or r["ctor"][0]["str"] != exp or r["ctor"][0]["va"] != lit_va:
            errs.append("ctor_mismatch")
    row["errors"] = errs
    return row


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--exe", default=DEFAULT_EXE)
    ap.add_argument("--out", default=str(REPO_ROOT / "reports" / "evidence" / "fix12" / "agent38"))
    args = ap.parse_args(argv)
    exe = Path(args.exe)
    outdir = Path(args.out)
    outdir.mkdir(parents=True, exist_ok=True)

    t0 = time.time()
    pe = PE(exe)
    sha = hashlib.sha256(pe.data).hexdigest()
    pin_ok = (len(pe.data) == PIN_SIZE and sha == PIN_SHA256)
    print("exe", exe, "size", len(pe.data), "sha256", sha, "pin_ok", pin_ok)
    print("image_base", hex(pe.image_base), "size_of_image", hex(pe.size_of_image),
          "sections", len(pe.sections))
    if not pin_ok:
        print("PIN MISMATCH: refusing to emit evidence")
        return 2

    n_anchors, failed_anchors = verify_anchors(pe)
    n_calls, failed_calls = verify_calls(pe)
    lea_targets, failed_leas = verify_leas(pe)
    literals, literals_ok = verify_literals(pe)
    print("anchors %d failed %d; calls %d failed %d; leas %d failed %d; literals_ok %s" % (
        n_anchors, len(failed_anchors), n_calls, len(failed_calls),
        len(lea_targets), len(failed_leas), literals_ok))
    for k, v in literals.items():
        print("literal", k, hex(int(v["va"], 16)), repr(v["text"]), "chars", v["chars"])
    pdata = {name: pe.pdata_lookup(va) for name, va in
             (("impl", IMPL), ("challenge", CHALLENGE))}
    for name, pd in pdata.items():
        print("pdata", name, pd)

    try:
        import unicorn
    except ImportError as e:
        print("MISSING DEPENDENCY: unicorn (%s)" % e)
        return 2

    emu = Emu(pe, unicorn)
    t1 = time.time()

    # Canonical sweep: 2*2*2*3*2*2*2 = 192 rows.
    canon_rows = []
    canon_mismatch = []
    canon_schema = []
    canon_counts = {}
    coverage = {name: 0 for name, _ in TRACE_HOOKS}
    samples = {}
    for has_gi in (0, 1):
        for has_sub in (0, 1):
            for demo in (0, 1):
                for f3f0 in (0, 1, 2):
                    for f1b7 in (0, 1):
                        for f1d4 in (0, 1):
                            for f1b5 in (0, 1):
                                row = collect_row(emu, has_gi, has_sub, demo,
                                                  f3f0, f1b7, f1d4, f1b5)
                                canon_rows.append(row)
                                obs = row["observed"]
                                canon_counts[obs] = canon_counts.get(obs, 0) + 1
                                if row["errors"]:
                                    if "value_mismatch" in row["errors"]:
                                        canon_mismatch.append(row)
                                    if len(row["errors"]) > ("value_mismatch" in row["errors"]):
                                        canon_schema.append(row)
                                for name in set(row["trace"]):
                                    coverage[name] += 1
                                if obs not in samples:
                                    samples[obs] = row

    # Extended edge sweep: 2(sub)*2(demo)*5(f3f0)*5(f1b7)*4(f1d4)*4(f1b5) = 1600.
    ext_mismatch = []
    ext_schema = []
    ext_counts = {}
    ext_total = 0
    for has_sub in (0, 1):
        for demo in (0, 1):
            for f3f0 in (0, 1, 2, 0x80, 0xFF):
                for f1b7 in (0, 1, 0x7F, 0x80, 0xFF):
                    for f1d4 in (0, 1, 0x80, 0xFF):
                        for f1b5 in (0, 1, 0x80, 0xFF):
                            row = collect_row(emu, 1, has_sub, demo, f3f0,
                                              f1b7, f1d4, f1b5)
                            ext_total += 1
                            obs = row["observed"]
                            ext_counts[obs] = ext_counts.get(obs, 0) + 1
                            if row["errors"]:
                                if "value_mismatch" in row["errors"]:
                                    ext_mismatch.append(row)
                                if len(row["errors"]) > ("value_mismatch" in row["errors"]):
                                    ext_schema.append(row)

    t2 = time.time()
    print("canonical rows %d mismatches %d schema_errors %d counts %s" % (
        len(canon_rows), len(canon_mismatch), len(canon_schema),
        json.dumps(canon_counts, sort_keys=True)))
    print("extended rows %d mismatches %d schema_errors %d counts %s" % (
        ext_total, len(ext_mismatch), len(ext_schema),
        json.dumps(ext_counts, sort_keys=True)))
    print("branch row coverage:", json.dumps(coverage, sort_keys=True))
    print("elapsed load %.2fs emulation %.2fs total %.2fs" % (
        t1 - t0, t2 - t1, t2 - t0))

    uncovered = [name for name, _ in TRACE_HOOKS if coverage[name] == 0]
    # demo=0 rows must NOT use the hook (real 0x144480680 bytes executed);
    # demo=1 rows must use it.
    hook_semantics_ok = all(
        (r["demo_hook"] == bool(r["demo_build"])) for r in canon_rows)

    checks = dict(
        pin_ok=pin_ok,
        anchors_failed=len(failed_anchors),
        calls_failed=len(failed_calls),
        leas_failed=len(failed_leas),
        literals_ok=literals_ok,
        canonical_rows=len(canon_rows),
        canonical_mismatches=len(canon_mismatch),
        canonical_schema_errors=len(canon_schema),
        extended_rows=ext_total,
        extended_mismatches=len(ext_mismatch),
        extended_schema_errors=len(ext_schema),
        branch_hooks_uncovered=uncovered,
        demo_hook_semantics_ok=hook_semantics_ok,
    )
    verdict = "PASS" if (
        pin_ok and not failed_anchors and not failed_calls and not failed_leas
        and literals_ok and not canon_mismatch and not canon_schema
        and not ext_mismatch and not ext_schema and not uncovered
        and hook_semantics_ok
    ) else "FAIL"

    evidence = {
        "probe": "fix12_agent38_retry_open_level_options_emulation",
        "verdict": verdict,
        "exe": {
            "path": str(exe),
            "size": len(pe.data),
            "sha256": sha,
            "image_base": hex(pe.image_base),
            "size_of_image": hex(pe.size_of_image),
            "sections": len(pe.sections),
        },
        "unicorn_version": getattr(unicorn, "__version__", "unknown"),
        "pdata": {k: v for k, v in pdata.items() if v},
        "anchors": {
            "count": n_anchors,
            "failed": failed_anchors,
            "corrections": [
                "0x144e65b3d mov ebx,0xc is the temp-cleanup flag word, not the "
                "NewGame literal length (agent-22 anchor description wrong); "
                "literal lengths are 13 (NewGame) and 14 (Continue) from the "
                "emulated FString ctor and verified literal bytes.",
            ],
        },
        "call_checks": {"count": n_calls, "failed": failed_calls},
        "lea_checks": {
            "failed": failed_leas,
            "targets": [dict(va=hex(va), target=hex(want), text=text,
                             note=note, computed=hex(got) if got else None)
                        for va, want, text, note, got in lea_targets],
        },
        "literals": literals,
        "emulation": {
            "entry_va": hex(IMPL),
            "return_va": hex(IMPL_RET),
            "challenge_va": hex(CHALLENGE),
            "demo_flag_va": hex(DEMO),
            "hooked_boundaries": {
                hex(STUB_GI): "GameInstance getter -> FAKE_GI or 0 per row",
                hex(STUB_SUB): "subsystem getter -> FAKE_SUB or 0 per row",
                hex(STUB_FSTR_CTOR): "UE FString ctor from UTF-16 literal -> heap FString{ptr,len,len+1}",
                hex(STUB_FSTR_ALLOC): "FString data alloc",
                hex(STUB_MEMCPY): "memcpy",
                hex(STUB_FREE): "FString free",
                hex(DEMO): "ShippingDemoFlag: demo=0 executes real 32 c0 c3 bytes; "
                           "demo=1 test hook returns 1",
            },
            "canonical_sweep": {
                "grid": "has_gi(2) x has_subsystem(2) x demo_build(2) x f3f0{0,1,2} x f1b7{0,1} x f1d4{0,1} x f1b5{0,1}",
                "rows": len(canon_rows),
                "mismatches": len(canon_mismatch),
                "schema_errors": len(canon_schema),
                "counts_by_result": dict(sorted(canon_counts.items())),
                "mismatch_samples": canon_mismatch[:5],
                "schema_error_samples": canon_schema[:5],
            },
            "extended_sweep": {
                "grid": "has_gi=1 x has_subsystem{0,1} x demo_build{0,1} x f3f0{0,1,2,0x80,0xFF} x f1b7{0,1,0x7F,0x80,0xFF} x f1d4{0,1,0x80,0xFF} x f1b5{0,1,0x80,0xFF}",
                "rows": ext_total,
                "mismatches": len(ext_mismatch),
                "schema_errors": len(ext_schema),
                "counts_by_result": dict(sorted(ext_counts.items())),
                "mismatch_samples": ext_mismatch[:5],
            },
            "branch_hooks": [dict(name=name, va=hex(va), rows_visiting=coverage[name])
                             for name, va in TRACE_HOOKS],
            "samples": [samples[k] for k in sorted(samples)],
        },
        "checks": checks,
    }
    outfile = outdir / "retry_open_level_options_emulation.json"
    outfile.write_text(json.dumps(evidence, indent=1, sort_keys=False) + "\n",
                       encoding="utf-8")
    print("verdict", verdict, "evidence", outfile)
    return 0 if verdict == "PASS" else 1


if __name__ == "__main__":
    sys.exit(main())
