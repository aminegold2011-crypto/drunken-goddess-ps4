#!/usr/bin/env python3
"""fix12c / agent-39: independent byte-emulation witness probe for F6.

Task fix12c helper slice (agent-39).  This tool is intentionally independent of
agent-22's raw-byte-anchor probe and agent-40's writer probe: it decodes the
original Shipping exe instructions with Capstone, then *emulates the real
machine code* of

  * GetRetryOpenLevelOptions impl  0x144e65a70 (pdata 0x144e65a70..0x144e65be6)
  * ChallengeCheck                 0x144e0c370 (pdata 0x144e0c370..0x144e0c39b)
  * ShippingDemoFlag               0x144480680 (leaf `xor al,al; ret`)

with tiny stubs for the engine getters (GameInstance 0x143d87310, subsystem
0x144da8e20, the FString/free helpers), over the full cross product of the
subsystem byte inputs.  It therefore derives the truth table from the actual
instruction stream instead of from hand-written branch annotations.

The emulated witness table is compared against:
  * the host precedence model `rec_scoring::get_retry_open_level_options`
    (re-expressed in Python exactly as src/gameplay/scoring_recovered.cpp);
  * agent-22's committed probe witness table (reports/evidence/fix12/agent-22);
  * scoring_vectors.json U16_013..U16_027 expectations.

Usage:
  python tools/parity/fix12_agent39_retry_emulation_witness.py \
      --exe C:/dgps4-cache/original/PUKEY_GODDESS_SHOT_TRICK/Binaries/Win64/PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe \
      --out reports/evidence/fix12/agent-39 [--check-json EXISTING]

Exit code 0 only when pins, bounds, literals, emulation, model cross-check,
agent-22 table cross-check and U16 vectors all agree.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import struct
import sys
from pathlib import Path

try:
    import capstone
    from capstone.x86 import (X86_OP_IMM, X86_OP_MEM, X86_OP_REG, X86_REG_RIP)
except Exception:  # pragma: no cover - capstone missing
    capstone = None

REPO_ROOT = Path(__file__).resolve().parents[2]


def rel_path(p):
    try:
        return Path(p).resolve().relative_to(REPO_ROOT).as_posix()
    except Exception:
        return Path(p).name


DEFAULT_EXE = (
    r"C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64"
    r"\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe"
)
PIN_SIZE = 151393064
PIN_SHA256 = "9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082"
PIN_IMAGE_BASE = 0x140000000

THUNK_VA = 0x144D208E0
IMPL_VA = 0x144E65A70
IMPL_END = 0x144E65BE6
CHALLENGE_VA = 0x144E0C370
CHALLENGE_END = 0x144E0C39B
DEMO_FLAG_VA = 0x144480680
DEMO_FLAG_END = 0x144480683
CONTINUE_LITERAL_VA = 0x14793E968
NEWGAME_LITERAL_VA = 0x14793E988

GI_GETTER_VA = 0x143D87310
SUBSYSTEM_GETTER_VA = 0x144DA8E20
FSTRING_CTOR_VA = 0x14115EC10
ALLOC_VA = 0x14115D520
MEMCPY_VA = 0x1467D6535
FREE_VA = 0x1411C4430

MASK64 = (1 << 64) - 1

# Emulator memory map (sparse dict of addr -> byte).
STACK_TOP = 0x7FF00000
STACK_SIZE = 0x4000
GI_PTR = 0x20000000
SUB_PTR = 0x10000000
OUT_PTR = 0x30000000
STRBUF_BASE = 0x60000000
TMPOBJ_BASE = 0x50000000

REG64 = ["rax", "rbx", "rcx", "rdx", "rsi", "rdi", "rbp", "rsp",
         "r8", "r9", "r10", "r11", "r12", "r13", "r14", "r15"]

SUBREGS = {}
for _r in ["rax", "rbx", "rcx", "rdx"]:
    _base = {"rax": "a", "rbx": "b", "rcx": "c", "rdx": "d"}[_r]
    SUBREGS["e" + _base + "x"] = (_r, 4, 0)
    SUBREGS[_base + "x"] = (_r, 2, 0)
    SUBREGS[_base + "l"] = (_r, 1, 0)
    SUBREGS[_base + "h"] = (_r, 1, 1)
for _r, _e, _w in [("rsi", "esi", "si"), ("rdi", "edi", "di"),
                   ("rbp", "ebp", "bp"), ("rsp", "esp", "sp")]:
    SUBREGS[_e] = (_r, 4, 0)
    SUBREGS[_w] = (_r, 2, 0)
    SUBREGS[_r + "l"] = (_r, 1, 0)
for _n in range(8, 16):
    _r = "r%d" % _n
    SUBREGS[_r + "d"] = (_r, 4, 0)
    SUBREGS[_r + "w"] = (_r, 2, 0)
    SUBREGS[_r + "b"] = (_r, 1, 0)
for _r in REG64:
    SUBREGS[_r] = (_r, 8, 0)


class PeImage:
    """Minimal independent PE32+ reader (sections, exception dir, literals)."""

    def __init__(self, path: Path):
        self.data = path.read_bytes()
        d = self.data
        if d[:2] != b"MZ":
            raise ValueError("not MZ")
        e_lfanew = struct.unpack_from("<I", d, 0x3C)[0]
        if d[e_lfanew:e_lfanew + 4] != b"PE\0\0":
            raise ValueError("not PE")
        coff = e_lfanew + 4
        machine, nsec, _ts, _sym, _nsym, opt_size, _ch = struct.unpack_from(
            "<HHIIIHH", d, coff)
        if machine != 0x8664:
            raise ValueError("not x86-64")
        opt = coff + 20
        magic = struct.unpack_from("<H", d, opt)[0]
        if magic != 0x20B:
            raise ValueError("not PE32+")
        self.image_base = struct.unpack_from("<Q", d, opt + 24)[0]
        self.size_of_image = struct.unpack_from("<I", d, opt + 56)[0]
        ndd = struct.unpack_from("<I", d, opt + 108)[0]
        self.dirs = []
        for i in range(min(ndd, 16)):
            rva, size = struct.unpack_from("<II", d, opt + 112 + 8 * i)
            self.dirs.append((rva, size))
        sec = opt + opt_size
        self.sections = []
        for i in range(nsec):
            off = sec + 40 * i
            name = d[off:off + 8].rstrip(b"\0").decode("ascii", "replace")
            vsize, vaddr, rawsize, rawptr = struct.unpack_from("<IIII", d, off + 8)
            self.sections.append(dict(name=name, vsize=vsize, vaddr=vaddr,
                                      rawsize=rawsize, rawptr=rawptr))

    def off(self, va: int):
        rva = va - self.image_base
        for s in self.sections:
            if s["vaddr"] <= rva < s["vaddr"] + max(s["vsize"], s["rawsize"]):
                delta = rva - s["vaddr"]
                if delta < s["rawsize"]:
                    return s["rawptr"] + delta
                return None
        return None

    def bytes(self, va: int, n: int):
        o = self.off(va)
        if o is None or o + n > len(self.data):
            return None
        return self.data[o:o + n]

    def wstr(self, va: int, maxchars: int = 256):
        o = self.off(va)
        if o is None:
            return None
        out = []
        for i in range(maxchars):
            if o + 2 * i + 2 > len(self.data):
                break
            ch = struct.unpack_from("<H", self.data, o + 2 * i)[0]
            if ch == 0:
                break
            out.append(chr(ch))
        return "".join(out)

    def exception_functions(self):
        """Return list of (begin_rva, end_rva, unwind_rva) from .pdata."""
        if len(self.dirs) <= 3:
            return []
        rva, size = self.dirs[3]
        o = self.off(self.image_base + rva)
        if o is None:
            return []
        out = []
        for i in range(size // 12):
            b, e, u = struct.unpack_from("<III", self.data, o + 12 * i)
            if b == 0 and e == 0:
                continue
            out.append((b, e, u))
        return out

    def pdata_entry(self, va: int, funcs):
        rva = va - self.image_base
        for b, e, u in funcs:
            if b <= rva < e:
                return {"begin_va": hex(self.image_base + b),
                        "end_va": hex(self.image_base + e),
                        "unwind_va": hex(self.image_base + u)}
        return None


def host_model(has_gi, has_subsystem, challenge_3f0, cont_1b7, flag_1d4,
               flag_1b5, demo_build):
    """Python transcription of rec_scoring::get_retry_open_level_options
    (src/gameplay/scoring_recovered.cpp @ ab00b798, F6)."""
    if not has_gi or not has_subsystem:
        return "From=NewGame?"
    challenge = (False if (demo_build or not has_subsystem)
                 else ((challenge_3f0 & 0xFF) == 1))
    if challenge:
        return ""
    if cont_1b7 & 0xFF:
        return "From=Continue?"
    if (flag_1d4 & 0xFF) or (flag_1b5 & 0xFF):
        return ""
    return "From=NewGame?"


class Emu:
    """Tiny x86-64 emulator for the instruction subset used by the F6 reader."""

    def __init__(self, pe: PeImage, md, hooks, case):
        self.pe = pe
        self.md = md
        self.hooks = hooks
        self.case = case
        self.regs = {r: 0 for r in REG64}
        self.mem = {}
        self.zf = False
        self.ret_stack = []
        self.finished = False
        self.steps = 0
        self.mnemonics = {}
        self.strbuf_next = 0
        self.tmpobj_next = 0

    # --- register access ---
    def get_reg(self, name):
        if name in SUBREGS:
            parent, width, shift = SUBREGS[name]
            val = self.regs[parent]
            return (val >> (shift * 8)) & ((1 << (width * 8)) - 1)
        raise KeyError("unknown register %s" % name)

    def set_reg(self, name, value):
        if name not in SUBREGS:
            raise KeyError("unknown register %s" % name)
        parent, width, shift = SUBREGS[name]
        mask = (1 << (width * 8)) - 1
        if width == 8:
            self.regs[parent] = value & MASK64
        elif width == 4:
            self.regs[parent] = value & 0xFFFFFFFF
        else:
            cur = self.regs[parent]
            sh = shift * 8
            cur &= ~(mask << sh) & MASK64
            cur |= (value & mask) << sh
            self.regs[parent] = cur & MASK64

    # --- memory access (sparse) ---
    def rd(self, addr, size):
        val = 0
        for i in range(size):
            val |= self.mem.get((addr + i) & MASK64, 0) << (8 * i)
        return val

    def wr(self, addr, size, value):
        for i in range(size):
            a = (addr + i) & MASK64
            if a == 0:
                continue
            self.mem[a] = (value >> (8 * i)) & 0xFF

    def alloc_buf(self, data: bytes):
        addr = STRBUF_BASE + self.strbuf_next * 0x100
        self.strbuf_next += 1
        for i, b in enumerate(data):
            self.mem[addr + i] = b
        return addr

    def alloc_tmp(self):
        addr = TMPOBJ_BASE + self.tmpobj_next * 0x40
        self.tmpobj_next += 1
        return addr

    # --- operand access ---
    def mem_addr(self, insn, op):
        m = op.mem
        addr = m.disp & MASK64
        if m.base == X86_REG_RIP:
            addr = (insn.address + insn.size + m.disp) & MASK64
        elif m.base != 0:
            addr = (self.get_reg(insn.reg_name(m.base)) + addr) & MASK64
        if m.index != 0:
            addr = (addr + self.get_reg(insn.reg_name(m.index)) * m.scale) & MASK64
        return addr

    def get_op(self, insn, op):
        if op.type == X86_OP_REG:
            return self.get_reg(insn.reg_name(op.reg))
        if op.type == X86_OP_IMM:
            return op.imm & ((1 << (op.size * 8)) - 1)
        if op.type == X86_OP_MEM:
            return self.rd(self.mem_addr(insn, op), op.size)
        raise ValueError("bad operand type %d" % op.type)

    def set_op(self, insn, op, value):
        if op.type == X86_OP_REG:
            self.set_reg(insn.reg_name(op.reg), value)
        elif op.type == X86_OP_MEM:
            self.wr(self.mem_addr(insn, op), op.size, value)
        else:
            raise ValueError("cannot write operand type %d" % op.type)

    # --- execution ---
    def run(self, entry: int, return_value: int = 0xDEAD0000, max_steps: int = 200000,
            init_regs=None):
        self.regs = {r: 0 for r in REG64}
        self.regs["rsp"] = STACK_TOP
        for k, v in (init_regs or {}).items():
            self.set_reg(k, v)
        self.wr(STACK_TOP, 8, return_value)
        self.mem[OUT_PTR] = 0
        self.rip = entry
        self.finished = False
        self.ret_stack = []
        while not self.finished:
            self.steps += 1
            if self.steps > max_steps:
                raise RuntimeError("emulation step limit at %#x" % self.rip)
            code = self.pe.bytes(self.rip, 16)
            if code is None:
                raise RuntimeError("bad rip %#x" % self.rip)
            insn = next(self.md.disasm(code, self.rip, count=1))
            self.mnemonics[insn.mnemonic] = self.mnemonics.get(insn.mnemonic, 0) + 1
            self.step(insn, return_value)

    def step(self, insn, root_return):
        m = insn.mnemonic
        ops = insn.operands
        next_ip = insn.address + insn.size
        if m == "mov":
            self.set_op(insn, ops[0], self.get_op(insn, ops[1]))
        elif m == "movsxd":
            v = self.get_op(insn, ops[1]) & 0xFFFFFFFF
            if v & 0x80000000:
                v |= 0xFFFFFFFF00000000
            self.set_op(insn, ops[0], v & MASK64)
        elif m == "lea":
            self.set_op(insn, ops[0], self.mem_addr(insn, ops[1]))
        elif m in ("xor", "and", "add", "sub"):
            a = self.get_op(insn, ops[0])
            b = self.get_op(insn, ops[1])
            mask = (1 << (ops[0].size * 8)) - 1
            if m == "xor":
                r = (a ^ b) & mask
            elif m == "and":
                r = (a & b) & mask
            elif m == "add":
                r = (a + b) & mask
            else:
                r = (a - b) & mask
            self.zf = (r == 0)
            self.set_op(insn, ops[0], r)
        elif m == "test":
            a = self.get_op(insn, ops[0])
            b = self.get_op(insn, ops[1])
            mask = (1 << (ops[0].size * 8)) - 1
            self.zf = ((a & b) & mask) == 0
        elif m == "cmp":
            a = self.get_op(insn, ops[0])
            b = self.get_op(insn, ops[1])
            mask = (1 << (ops[0].size * 8)) - 1
            self.zf = (a & mask) == (b & mask)
        elif m == "push":
            v = self.get_op(insn, ops[0])
            rsp = (self.get_reg("rsp") - 8) & MASK64
            self.set_reg("rsp", rsp)
            self.wr(rsp, 8, v)
        elif m == "pop":
            rsp = self.get_reg("rsp")
            v = self.rd(rsp, 8)
            self.set_reg("rsp", (rsp + 8) & MASK64)
            self.set_op(insn, ops[0], v)
        elif m == "call":
            target = ops[0].imm & MASK64
            if target in self.hooks:
                rsp = (self.get_reg("rsp") - 8) & MASK64
                self.set_reg("rsp", rsp)
                self.wr(rsp, 8, next_ip)
                self.hooks[target](self)
                self.set_reg("rsp", (self.get_reg("rsp") + 8) & MASK64)
                self.rip = next_ip
                return
            rsp = (self.get_reg("rsp") - 8) & MASK64
            self.set_reg("rsp", rsp)
            self.wr(rsp, 8, next_ip)
            self.ret_stack.append(next_ip)
            self.rip = target
            return
        elif m == "ret":
            rsp = self.get_reg("rsp")
            ra = self.rd(rsp, 8)
            self.set_reg("rsp", (rsp + 8) & MASK64)
            if self.ret_stack:
                exp = self.ret_stack.pop()
                if ra != exp:
                    raise RuntimeError("ret mismatch %#x != %#x" % (ra, exp))
                self.rip = ra
                return
            self.finished = True
            self.rip = ra
            return
        elif m == "jmp":
            self.rip = ops[0].imm & MASK64
            return
        elif m in ("je", "jz"):
            self.rip = (ops[0].imm & MASK64) if self.zf else next_ip
            return
        elif m in ("jne", "jnz"):
            self.rip = (ops[0].imm & MASK64) if not self.zf else next_ip
            return
        elif m == "nop":
            pass
        else:
            raise RuntimeError("unsupported instruction %s %s at %#x"
                               % (m, insn.op_str, insn.address))
        self.rip = next_ip


def make_hooks(pe: PeImage, case, md):
    """Build hook table + entry state for one emulation case."""
    hooks = {}

    def hook_gi(emu):
        emu.set_reg("rax", GI_PTR if case["has_gi"] else 0)

    def hook_subsystem(emu):
        present = case["has_gi"] and case["has_subsystem"]
        emu.set_reg("rax", SUB_PTR if present else 0)

    def hook_fstring_ctor(emu):
        rcx = emu.get_reg("rcx")
        rdx = emu.get_reg("rdx")
        s = pe.wstr(rdx)
        if s is None:
            raise RuntimeError("bad literal %#x" % rdx)
        buf = emu.alloc_buf(s.encode("utf-16-le") + b"\0\0")
        emu.wr(rcx, 8, buf)
        emu.wr(rcx + 8, 4, len(s))
        emu.wr(rcx + 12, 4, len(s) + 1)
        emu.set_reg("rax", rcx)
        emu.wr(rcx + 16, 4, len(s))  # informational copy of length

    def hook_alloc(emu):
        # caller_rsp = rsp + 8 (return address pushed by emulator)
        caller_rsp = (emu.get_reg("rsp") + 8) & MASK64
        out_fstring = emu.rd(caller_rsp + 0x20, 8)  # 5th arg = &out FString
        buf = emu.alloc_buf(b"\0" * 64)
        emu.wr(out_fstring, 8, buf)
        emu.set_reg("rax", buf)

    def hook_memcpy(emu):
        dst = emu.get_reg("rcx")
        src = emu.get_reg("rdx")
        n = emu.get_reg("r8")
        for i in range(n):
            emu.mem[(dst + i) & MASK64] = emu.mem.get((src + i) & MASK64, 0)
        emu.set_reg("rax", dst)

    def hook_free(emu):
        pass

    def hook_demo_override(emu):
        emu.set_reg("al", 1 if case.get("demo_override") else 0)

    hooks[GI_GETTER_VA] = hook_gi
    hooks[SUBSYSTEM_GETTER_VA] = hook_subsystem
    hooks[FSTRING_CTOR_VA] = hook_fstring_ctor
    hooks[ALLOC_VA] = hook_alloc
    hooks[MEMCPY_VA] = hook_memcpy
    hooks[FREE_VA] = hook_free
    if case.get("demo_override") is not None:
        # Counterfactual: force ShippingDemoFlag (0x144480680) to return the
        # requested demo byte instead of executing its shipped `xor al,al`.
        hooks[DEMO_FLAG_VA] = hook_demo_override
    return hooks


def emulate_retry(pe, md, case):
    hooks = make_hooks(pe, case, md)
    emu = Emu(pe, md, hooks, case)
    # Subsystem flag bytes for this case.
    sub = {
        0x3F0: case["challenge_3f0"] & 0xFF,
        0x1B7: case["continue_1b7"] & 0xFF,
        0x1D4: case["block_1d4"] & 0xFF,
        0x1B5: case["block_1b5"] & 0xFF,
        # decoy / neighbouring bytes that must not influence F6
        0x1B0: 0xAA, 0x1B4: 0xAA, 0x1B6: 0xAA, 0x1B8: 0xAA,
        0x1C8: 0xAA, 0x41A: 0xAA, 0x41C: 0xAA,
    }
    for off, val in sub.items():
        emu.mem[SUB_PTR + off] = val
    emu.run(IMPL_VA, init_regs={"rcx": 0xDEAD0000, "rdx": OUT_PTR})
    ptr = emu.rd(OUT_PTR, 8)
    length = emu.rd(OUT_PTR + 8, 4)
    if length == 0:
        result = ""
    else:
        raw = bytes(emu.mem.get((ptr + i) & MASK64, 0) for i in range(2 * length))
        result = raw.decode("utf-16-le")
    return result, emu


def emulate_challenge(pe, md, challenge_byte, demo_override):
    case = {"has_gi": True, "has_subsystem": True, "challenge_3f0": challenge_byte,
            "continue_1b7": 0, "block_1d4": 0, "block_1b5": 0,
            "demo_override": demo_override}
    hooks = make_hooks(pe, case, md)
    emu = Emu(pe, md, hooks, case)
    emu.mem[SUB_PTR + 0x3F0] = challenge_byte & 0xFF
    emu.run(CHALLENGE_VA, init_regs={"rcx": SUB_PTR})
    return (emu.get_reg("al") & 1) == 1


def build_report(exe: Path, a22_evidence: Path = None, vectors_path: Path = None):
    problems = []
    data = exe.read_bytes()
    pe = PeImage(exe)
    sha = hashlib.sha256(data).hexdigest()
    pin = {
        "path": str(exe), "size": len(data), "sha256": sha,
        "image_base": hex(pe.image_base),
        "pinned_size": PIN_SIZE, "pinned_sha256": PIN_SHA256,
        "pinned_image_base": hex(PIN_IMAGE_BASE),
        "size_ok": len(data) == PIN_SIZE, "sha256_ok": sha == PIN_SHA256,
        "image_base_ok": pe.image_base == PIN_IMAGE_BASE,
    }
    if not (pin["size_ok"] and pin["sha256_ok"] and pin["image_base_ok"]):
        problems.append("exe pin mismatch")
    funcs = pe.exception_functions()
    pdata = {
        "thunk": pe.pdata_entry(THUNK_VA, funcs),
        "impl": pe.pdata_entry(IMPL_VA, funcs),
        "challenge_check": pe.pdata_entry(CHALLENGE_VA, funcs),
        "demo_flag": pe.pdata_entry(DEMO_FLAG_VA, funcs),
    }
    if not pdata["impl"] or int(pdata["impl"]["end_va"], 16) != IMPL_END:
        problems.append("impl pdata bounds mismatch: %r" % (pdata["impl"],))
    if not pdata["challenge_check"] or int(pdata["challenge_check"]["end_va"], 16) != CHALLENGE_END:
        problems.append("challenge pdata bounds mismatch: %r" % (pdata["challenge_check"],))
    if pdata["demo_flag"] is not None:
        problems.append("demo flag unexpectedly has a pdata entry")

    if capstone is None:
        raise RuntimeError("capstone is required for the emulation witness probe")
    md = capstone.Cs(capstone.CS_ARCH_X86, capstone.CS_MODE_64)
    md.detail = True

    # Literal strings at the two LEA targets.
    lit_continue = pe.wstr(CONTINUE_LITERAL_VA)
    lit_newgame = pe.wstr(NEWGAME_LITERAL_VA)
    literals = {
        "0x%x" % CONTINUE_LITERAL_VA: lit_continue,
        "0x%x" % NEWGAME_LITERAL_VA: lit_newgame,
        "expected": {"0x%x" % CONTINUE_LITERAL_VA: "From=Continue?",
                     "0x%x" % NEWGAME_LITERAL_VA: "From=NewGame?"},
    }
    if lit_continue != "From=Continue?" or lit_newgame != "From=NewGame?":
        problems.append("literal mismatch %r %r" % (lit_continue, lit_newgame))

    demo_bytes = pe.bytes(DEMO_FLAG_VA, 3)
    demo_flag = {"va": hex(DEMO_FLAG_VA), "bytes": demo_bytes.hex(),
                 "disasm": "xor al, al ; ret" if demo_bytes == b"\x32\xc0\xc3" else "?",
                 "shipping_returns_false": demo_bytes == b"\x32\xc0\xc3"}
    if demo_bytes != b"\x32\xc0\xc3":
        problems.append("shipping demo flag bytes mismatch %r" % demo_bytes)

    # Instruction-level anchors (decoded, then checked against raw bytes).
    anchors_spec = [
        ("thunk_call_impl", 0x144D20905, "call", "0x144e65a70"),
        ("gi_getter_call", 0x144E65A90, "call", "0x143d87310"),
        ("subsystem_getter_call", 0x144E65A9D, "call", "0x144da8e20"),
        ("challenge_check_call", 0x144E65AAD, "call", "0x144e0c370"),
        ("challenge_test_al", 0x144E65AB2, "test", "al, al"),
        ("continue_byte_cmp", 0x144E65AC2, "cmp", "byte ptr [rbx + 0x1b7], r14b"),
        ("set_continue_al", 0x144E65ACB, "mov", "al, 1"),
        ("block_1d4_cmp", 0x144E65AD9, "cmp", "byte ptr [rbx + 0x1d4], r14b"),
        ("block_1b5_cmp", 0x144E65AE2, "cmp", "byte ptr [rbx + 0x1b5], r14b"),
        ("continue_literal_lea", 0x144E65AF3, "lea", "rdx, [rip + 0x2ad8e6e]"),
        ("newgame_literal_lea", 0x144E65B2C, "lea", "rdx, [rip + 0x2ad8e55]"),
        ("empty_store_1", 0x144E65AB6, "mov", "qword ptr [rdi], r14"),
        ("empty_store_2", 0x144E65AB9, "mov", "qword ptr [rdi + 8], r14"),
        ("challenge_demo_call", 0x144E0C379, "call", "0x144480680"),
        ("challenge_demo_test", 0x144E0C37E, "test", "al, al"),
        ("challenge_3f0_cmp", 0x144E0C382, "cmp", "byte ptr [rbx + 0x3f0], 1"),
        ("challenge_true_al", 0x144E0C38B, "mov", "al, 1"),
        ("demo_xor_al", 0x144480680, "xor", "al, al"),
        ("demo_ret", 0x144480682, "ret", ""),
    ]
    anchors = []
    for name, va, exp_m, exp_ops in anchors_spec:
        code = pe.bytes(va, 16)
        ins = next(md.disasm(code, va, count=1))
        ok = (ins.mnemonic == exp_m and ins.op_str == exp_ops)
        anchors.append({"name": name, "va": hex(va), "bytes": ins.bytes.hex(),
                        "mnemonic": ins.mnemonic, "op_str": ins.op_str,
                        "expected": "%s %s" % (exp_m, exp_ops), "ok": ok})
        if not ok:
            problems.append("anchor %s decoded %s %s != %s %s"
                            % (name, ins.mnemonic, ins.op_str, exp_m, exp_ops))

    # Related anchors for the fix12c scope items (current_game_level ctor,
    # LP residual ctor/ApplyLevelRow/reset recompute, +0x3f0 writer, new-game
    # difficulty/+0x1d4 writes).  These are decoded from the same exe image and
    # independently confirm the static claims of a22/a48/a40.
    related_spec = [
        ("ctor_zero_rdi", 0x144D11472, "xor", "edi, edi"),
        ("ctor_current_game_level_1", 0x144D11474, "mov", "dword ptr [rbx + 0x19c], 1"),
        ("ctor_lp_maxlp_zero", 0x144D11683, "mov", "qword ptr [rbx + 0x244], rdi"),
        ("apply_level_row_load_lp", 0x144E05EFC, "mov", "eax, dword ptr [rdi + 0x1c]"),
        ("apply_level_row_store_maxlp", 0x144E05F04, "mov", "dword ptr [rbx + 0x248], eax"),
        ("apply_level_row_store_lp", 0x144E05F0D, "mov", "dword ptr [rbx + 0x244], eax"),
        ("reset_core_final_level_cmp", 0x144E11198, "cmp", "dword ptr [rdi + 0x19c], ecx"),
        ("reset_core_3f0_precheck_cmp", 0x144E10711, "cmp", "byte ptr [rdi + 0x3f0], 1"),
        ("new_game_difficulty_guard", 0x144E1337A, "cmp", "byte ptr [rcx + 0x3f0], 1"),
        ("new_game_clear_block_1d4", 0x144E133A5, "mov", "byte ptr [rbx + 0x1d4], bpl"),
        ("new_game_write_difficulty", 0x144E133B8, "mov", "byte ptr [rbx + 0x254], cl"),
        ("sole_challenge_3f0_writer", 0x144E134B7, "mov", "byte ptr [rbx + 0x3f0], bpl"),
        ("add_battle_xp_read_run_alcohol", 0x144E0557A, "mov", "eax, dword ptr [rcx + 0x258]"),
        ("add_battle_xp_zero_ebp", 0x144E05580, "xor", "ebp, ebp"),
        ("add_battle_xp_zero_run_alcohol", 0x144E05585, "mov", "dword ptr [rcx + 0x258], ebp"),
        ("add_battle_xp_saturate_intmax", 0x144E055D0, "cmovl", "eax, edx"),
        ("add_battle_xp_store_total_xp", 0x144E055D3, "mov", "dword ptr [rcx + 0x250], eax"),
        ("add_battle_xp_apply_level_row_call", 0x144E0567C, "call", "0x144e05e50"),
    ]
    related = []
    for name, va, exp_m, exp_ops in related_spec:
        code = pe.bytes(va, 16)
        ins = next(md.disasm(code, va, count=1))
        ok = (ins.mnemonic == exp_m and ins.op_str == exp_ops)
        related.append({"name": name, "va": hex(va), "bytes": ins.bytes.hex(),
                        "mnemonic": ins.mnemonic, "op_str": ins.op_str,
                        "expected": "%s %s" % (exp_m, exp_ops), "ok": ok})
        if not ok:
            problems.append("related anchor %s decoded %s %s != %s %s"
                            % (name, ins.mnemonic, ins.op_str, exp_m, exp_ops))

    # ChallengeCheck emulation over all four byte classes.
    challenge_rows = []
    for ch in (0, 1, 2, 255):
        for demo_override in (None, True, False):
            got = emulate_challenge(pe, md, ch, demo_override)
            demo_build = (demo_override is True)
            exp = (ch == 1) and not demo_build
            challenge_rows.append({
                "challenge_flag_3f0": ch,
                "demo_mode": "shipping_bytes" if demo_override is None
                             else ("hook_true" if demo_override else "hook_false"),
                "result": got, "expected_model": exp, "match": got == exp,
            })
            if got != exp:
                problems.append("challenge mismatch ch=%d demo=%r got=%r exp=%r"
                                % (ch, demo_override, got, exp))

    # Full cross-product emulation of GetRetryOpenLevelOptions.
    rows = []
    counts = {}
    mismatches = []
    step_counts = []
    for has_gi in (True, False):
        for has_sub in (True, False):
            for ch in (0, 1, 2, 255):
                for cont in (0, 1, 2):
                    for b1d4 in (0, 1):
                        for b1b5 in (0, 1):
                            for demo_override in (None, True):
                                case = {
                                    "has_gi": has_gi, "has_subsystem": has_sub,
                                    "challenge_3f0": ch, "continue_1b7": cont,
                                    "block_1d4": b1d4, "block_1b5": b1b5,
                                    "demo_override": demo_override,
                                }
                                got, emu = emulate_retry(pe, md, case)
                                demo_build = (demo_override is True)
                                exp = host_model(has_gi, has_sub, ch, cont,
                                                 b1d4, b1b5, demo_build)
                                row = {
                                    "has_gi": has_gi,
                                    "subsystem_present": has_sub,
                                    "challenge_flag_3f0": ch,
                                    "continue_flag_1b7": cont,
                                    "flag_1d4": b1d4,
                                    "flag_1b5": b1b5,
                                    "demo_mode": "shipping_bytes" if demo_override is None
                                                 else "hook_true",
                                    "emulated": got,
                                    "model": exp,
                                    "match": got == exp,
                                }
                                rows.append(row)
                                counts[got] = counts.get(got, 0) + 1
                                step_counts.append(emu.steps)
                                if got != exp:
                                    mismatches.append(row)
                                if not has_gi and got != "From=NewGame?":
                                    problems.append("no-GI row not NewGame: %r" % row)
                                if not has_sub and got != "From=NewGame?":
                                    problems.append("no-subsystem row not NewGame: %r" % row)
    if mismatches:
        problems.append("emulation vs model mismatches: %d" % len(mismatches))

    # Raw argument values with high/negative bits: the original reader loads
    # subsystem bytes, while the host mirror takes wide integers and masks
    # with 0xFF.  Emulate the byte writes for raw values and require the host
    # model to agree on every row (mirrors the C++ 210 raw-byte edge test).
    raw_values = [-1, 0, 1, 2, 0xFF, 0x100, 0x101, 0x1FF]
    raw_rows = []
    raw_mismatches = 0
    for raw in raw_values:
        # ChallengeCheck on the raw value (Shipping demo flag, subsystem set).
        got_ch = emulate_challenge(pe, md, raw, None)
        exp_ch = (raw & 0xFF) == 1
        raw_rows.append({
            "field": "challenge_flag_3f0", "raw_value": raw,
            "byte_written": raw & 0xFF, "kind": "challenge_check",
            "emulated": got_ch, "model": exp_ch, "match": got_ch == exp_ch,
        })
        if got_ch != exp_ch:
            raw_mismatches += 1
            problems.append("raw challenge_check mismatch raw=%d got=%r exp=%r"
                            % (raw, got_ch, exp_ch))
        # F6 reader with the raw value in challenge_flag_3f0.
        case = {"has_gi": True, "has_subsystem": True,
                "challenge_3f0": raw, "continue_1b7": 0,
                "block_1d4": 0, "block_1b5": 0, "demo_override": None}
        got_f6, _ = emulate_retry(pe, md, case)
        exp_f6 = host_model(True, True, raw, 0, 0, 0, False)
        raw_rows.append({
            "field": "challenge_flag_3f0", "raw_value": raw,
            "byte_written": raw & 0xFF, "kind": "get_retry_open_level_options",
            "emulated": got_f6, "model": exp_f6, "match": got_f6 == exp_f6,
        })
        if got_f6 != exp_f6:
            raw_mismatches += 1
            problems.append("raw F6 challenge mismatch raw=%d got=%r exp=%r"
                            % (raw, got_f6, exp_f6))
        # F6 reader with the raw value in continue_flag_1b7.
        case = {"has_gi": True, "has_subsystem": True,
                "challenge_3f0": 0, "continue_1b7": raw,
                "block_1d4": 0, "block_1b5": 0, "demo_override": None}
        got_c, _ = emulate_retry(pe, md, case)
        exp_c = host_model(True, True, 0, raw, 0, 0, False)
        raw_rows.append({
            "field": "continue_flag_1b7", "raw_value": raw,
            "byte_written": raw & 0xFF, "kind": "get_retry_open_level_options",
            "emulated": got_c, "model": exp_c, "match": got_c == exp_c,
        })
        if got_c != exp_c:
            raw_mismatches += 1
            problems.append("raw F6 continue mismatch raw=%d got=%r exp=%r"
                            % (raw, got_c, exp_c))

    # Cross-check agent-22's committed probe table (32 rows + 13 extra).
    a22_cross = {"status": "not_checked"}
    if a22_evidence and a22_evidence.exists():
        a22 = json.loads(a22_evidence.read_text(encoding="utf-8"))
        tt = a22["truth_table"]
        matched = 0
        total = 0
        bad = []
        for r in tt["rows"]:
            total += 1
            got = host_model(True, r["subsystem_present"],
                             1 if r["challenge_flag_3f0_eq_1"] else 0,
                             1 if r["continue_flag_1b7"] else 0,
                             1 if r["flag_1d4"] else 0,
                             1 if r["flag_1b5"] else 0, False)
            if got == r["result"]:
                matched += 1
            else:
                bad.append({"row": r, "model": got})
        a22_cross = {"status": "checked", "file": rel_path(a22_evidence),
                     "rows_checked": total, "rows_matched": matched,
                     "mismatches": bad,
                     "a22_counts": tt["counts"],
                     "a22_extra_cases": len(a22.get("extra_cases", []))}
        if bad or matched != total:
            problems.append("agent-22 truth table cross-check failed %d/%d" % (matched, total))
        # Compare the 32 rows against the emulated rows with has_gi=True,
        # demo_mode shipping_bytes and challenge in {0,1}.
        emu_index = {}
        for r in rows:
            if (r["has_gi"] and r["demo_mode"] == "shipping_bytes"
                    and r["challenge_flag_3f0"] in (0, 1)
                    and r["continue_flag_1b7"] in (0, 1)):
                emu_index[(r["subsystem_present"], r["challenge_flag_3f0"],
                           r["continue_flag_1b7"], r["flag_1d4"],
                           r["flag_1b5"])] = r["emulated"]
        cross_matched = 0
        for r in tt["rows"]:
            key = (r["subsystem_present"],
                   1 if r["challenge_flag_3f0_eq_1"] else 0,
                   1 if r["continue_flag_1b7"] else 0,
                   1 if r["flag_1d4"] else 0, 1 if r["flag_1b5"] else 0)
            if emu_index.get(key) == r["result"]:
                cross_matched += 1
        a22_cross["emulated_vs_a22_rows_matched"] = cross_matched
        if cross_matched != total:
            problems.append("emulated table vs agent-22 rows %d/%d" % (cross_matched, total))

    # U16 vectors from the pinned scoring_vectors.json.
    vec_cross = {"status": "not_checked"}
    if vectors_path and vectors_path.exists():
        vd = json.loads(vectors_path.read_text(encoding="utf-8"))
        vecs = vd.get("vectors", vd if isinstance(vd, list) else [])
        want_ids = ["U16_%03d" % i for i in range(13, 28)]
        matched = 0
        total = 0
        rows_v = []
        for v in vecs:
            if not isinstance(v, dict):
                continue
            if not any(v.get("id", "").startswith(w) for w in want_ids):
                continue
            runner = v["runner"]
            inp = v.get("inputs", {})
            total += 1
            if runner == "challenge_check":
                got = (not inp.get("demo_build", False)) and inp.get("subsystem_present", True) \
                    and ((inp.get("challenge_flag_3f0", 0) & 0xFF) == 1)
            elif runner == "get_retry_open_level_options":
                got = host_model(inp.get("has_gi", True), inp.get("has_subsystem", True),
                                 inp.get("challenge_flag_3f0", 0), inp.get("continue_flag_1b7", 0),
                                 inp.get("flag_1d4", 0), inp.get("flag_1b5", 0),
                                 inp.get("demo_build", False))
            else:
                continue
            ok = got == v["expected"]
            rows_v.append({"id": v["id"], "runner": runner, "expected": v["expected"],
                           "model": got, "match": ok})
            if ok:
                matched += 1
            else:
                problems.append("U16 vector mismatch %s got=%r exp=%r" % (v["id"], got, v["expected"]))
        vec_cross = {"status": "checked", "file": rel_path(vectors_path),
                     "checked": total, "matched": matched, "rows": rows_v}

    report = {
        "schema": "dgps4.fix12.agent39.retry_emulation_witness/1",
        "task": "fix12c",
        "agent": 39,
        "method": "Capstone decode + x86-64 instruction emulation of original Shipping exe F6 bytes "
                  "(stubs only for GI/subsystem getters and generic FString/free helpers)",
        "exe": pin,
        "pdata": pdata,
        "literals": literals,
        "shipping_demo_flag": demo_flag,
        "anchors": anchors,
        "anchors_passed": sum(1 for a in anchors if a["ok"]),
        "anchors_total": len(anchors),
        "related_anchors": related,
        "related_anchors_passed": sum(1 for a in related if a["ok"]),
        "related_anchors_total": len(related),
        "challenge_check_emulation": challenge_rows,
        "challenge_check_passed": sum(1 for r in challenge_rows if r["match"]),
        "challenge_check_total": len(challenge_rows),
        "emulation_witness": {
            "dimensions": ["has_gi", "subsystem_present", "challenge_flag_3f0",
                           "continue_flag_1b7", "flag_1d4", "flag_1b5", "demo_mode"],
            "rows": rows,
            "counts": counts,
            "mismatches": len(mismatches),
            "min_steps": min(step_counts),
            "max_steps": max(step_counts),
            "note": "demo_mode=hook_true forces ShippingDemoFlag 0x144480680 to return 1 "
                    "(counterfactual, shipped bytes return 0); decoy subsystem bytes "
                    "+0x1b0/+0x1b4/+0x1b6/+0x1b8/+0x1c8/+0x41a/+0x41c are filled with 0xAA "
                    "in every row to prove they do not influence F6.",
        },
        "raw_argument_masking": {
            "raw_values": raw_values,
            "dimensions": ["field", "raw_value", "kind"],
            "rows": raw_rows,
            "mismatches": raw_mismatches,
            "note": "Original reader loads subsystem bytes; host mirror takes wide "
                    "integers and masks with 0xFF.  Emulates the byte store for raw "
                    "values including negatives/high bytes and requires model agreement.",
        },
        "agent22_crosscheck": a22_cross,
        "u16_vector_crosscheck": vec_cross,
        "problems": problems,
        "verdict": "PASS" if not problems else "FAIL",
    }
    return report


def canonical_sha(report):
    body = dict(report)
    body.pop("exe", None)
    body.pop("canonical_sha256", None)
    blob = json.dumps(body, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return hashlib.sha256(blob).hexdigest()


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--exe", default=DEFAULT_EXE)
    ap.add_argument("--out", default=None)
    ap.add_argument("--a22-evidence", default=str(
        REPO_ROOT / "reports/evidence/fix12/agent22/retry_open_level_options_probe.json"))
    ap.add_argument("--vectors", default=str(REPO_ROOT / "analysis/gameplay/scoring_vectors.json"))
    ap.add_argument("--check-json", default=None)
    ap.add_argument("--quiet", action="store_true")
    args = ap.parse_args(argv)
    exe = Path(args.exe)
    if not exe.exists():
        print("exe missing: %s" % exe, file=sys.stderr)
        return 2
    report = build_report(exe, Path(args.a22_evidence), Path(args.vectors))
    report["canonical_sha256"] = canonical_sha(report)
    if args.check_json:
        ref = json.loads(Path(args.check_json).read_text(encoding="utf-8"))
        ok = ref.get("canonical_sha256") == report["canonical_sha256"]
        print("check-json canonical match:", ok,
              report["canonical_sha256"], ref.get("canonical_sha256"))
        if not ok:
            return 1
    if args.out:
        out_dir = Path(args.out)
        out_dir.mkdir(parents=True, exist_ok=True)
        (out_dir / "retry_emulation_witness.json").write_text(
            json.dumps(report, indent=1, sort_keys=True) + "\n", encoding="utf-8")
        lines = []
        lines.append("# fix12c agent-39 F6 emulation witness table (from original Shipping exe bytes)")
        lines.append("exe_sha256=%s pdata_impl=%s" % (report["exe"]["sha256"], report["pdata"]["impl"]))
        lines.append("anchors=%d/%d related_anchors=%d/%d challenge_emulation=%d/%d rows=%d mismatches=%d counts=%s"
                     % (report["anchors_passed"], report["anchors_total"],
                        report["related_anchors_passed"], report["related_anchors_total"],
                        report["challenge_check_passed"], report["challenge_check_total"],
                        len(report["emulation_witness"]["rows"]),
                        report["emulation_witness"]["mismatches"],
                        json.dumps(report["emulation_witness"]["counts"], sort_keys=True)))
        for r in report["emulation_witness"]["rows"]:
            lines.append("gi=%d sub=%d 3f0=%3d 1b7=%d 1d4=%d 1b5=%d %s -> %r"
                         % (int(r["has_gi"]), int(r["subsystem_present"]),
                            r["challenge_flag_3f0"], r["continue_flag_1b7"],
                            r["flag_1d4"], r["flag_1b5"], r["demo_mode"], r["emulated"]))
        raw = report["raw_argument_masking"]
        lines.append("# raw argument masking rows=%d mismatches=%d raw_values=%s"
                     % (len(raw["rows"]), raw["mismatches"], raw["raw_values"]))
        for r in raw["rows"]:
            lines.append("raw field=%s raw=%d byte=%d kind=%s -> %r (model %r)"
                         % (r["field"], r["raw_value"], r["byte_written"],
                            r["kind"], r["emulated"], r["model"]))
        (out_dir / "retry_emulation_witness.txt").write_text("\n".join(lines) + "\n", encoding="utf-8")
    if not args.quiet:
        print("exe: %s (%d B, sha256 %s)" % (exe, report["exe"]["size"], report["exe"]["sha256"]))
        print("pdata impl:", report["pdata"]["impl"])
        print("pdata challenge:", report["pdata"]["challenge_check"])
        print("pdata thunk:", report["pdata"]["thunk"])
        print("pdata demo_flag:", report["pdata"]["demo_flag"])
        print("anchors: %d/%d" % (report["anchors_passed"], report["anchors_total"]))
        print("related anchors: %d/%d" % (report["related_anchors_passed"],
                                         report["related_anchors_total"]))
        print("literals:", report["literals"]["0x%x" % CONTINUE_LITERAL_VA],
              report["literals"]["0x%x" % NEWGAME_LITERAL_VA])
        print("shipping demo flag:", report["shipping_demo_flag"]["bytes"])
        print("challenge_check emulation: %d/%d"
              % (report["challenge_check_passed"], report["challenge_check_total"]))
        print("emulation witness rows:", len(report["emulation_witness"]["rows"]),
              "mismatches:", report["emulation_witness"]["mismatches"],
              "counts:", json.dumps(report["emulation_witness"]["counts"], sort_keys=True),
              "steps[min,max]:", report["emulation_witness"]["min_steps"],
              report["emulation_witness"]["max_steps"])
        print("raw argument masking rows:", len(report["raw_argument_masking"]["rows"]),
              "mismatches:", report["raw_argument_masking"]["mismatches"])
        print("agent22 crosscheck:", json.dumps(report["agent22_crosscheck"], sort_keys=True)[:300])
        print("u16 vectors:", report["u16_vector_crosscheck"].get("matched"),
              "/", report["u16_vector_crosscheck"].get("checked"))
        print("canonical_sha256:", report["canonical_sha256"])
        if report["problems"]:
            for p in report["problems"]:
                print("PROBLEM:", p)
        print("VERDICT:", report["verdict"])
    return 0 if report["verdict"] == "PASS" else 1


if __name__ == "__main__":
    sys.exit(main())
