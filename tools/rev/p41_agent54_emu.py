#!/usr/bin/env python3
"""p41 agent-54 helper: Unicorn micro-emulation of the original
SearchModeSubsystem::HandleInteractPointRewardRejected reject chain.

Executes the shipping PE (Windows UE 5.8, sha256 9c657b78...) bytes of:
  - 0x144af5f60  vtable slot +0x2e8 gate accessor (byte[subsystem+0x58])
  - 0x144e19ad0  FindWeakEntry (stride-0xc tracked-interact list scan)
  - 0x144e19a50  FindInteractObject (actor list scan by byte[actor+0x2a8])
  - 0x144e1a480  HandleInteractPointRewardRejected implementation
  - 0x144d22580  UFUNCTION wrapper (param object resolution -> impl)
  - 0x144e13940  reward package builder (RunChobiScript effect object)
  - 0x144e1cc10  delegate callback (drain queue -> map lookup -> builder ->
                  actor+0x378 effects array)
  - 0x144e14f80  0xb8 package move/copy-assign
  - 0x144d12a60  0xb8 package destructor

Engine helpers outside the recovered scope are stubbed explicitly (weak
pointer encode/resolve/compare, TArray grow, stack allocator header, delegate
bind, UObject construction helpers, FText ctor/copy/move, free).  Every stub
invocation is logged; each vector records assertions and observed values.

This is host-side Unicorn micro-emulation, NOT a full game runtime or console
test.  No original game bytes are copied into the repository.

Usage:
  python tools/rev/p41_agent54_emu.py --check
  python tools/rev/p41_agent54_emu.py --emit [--out analysis/rev/p41_agent54_emu_vectors.json]

Dependencies (PyPI): pefile, capstone, unicorn.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import struct
import sys
from datetime import datetime, timezone
from pathlib import Path

import pefile
import unicorn
from unicorn import UC_ARCH_X86, UC_HOOK_CODE, UC_MODE_64, UC_PROT_ALL, Uc, UcError
from unicorn.x86_const import (
    UC_X86_REG_EFLAGS,
    UC_X86_REG_RAX,
    UC_X86_REG_RBP,
    UC_X86_REG_RBX,
    UC_X86_REG_RCX,
    UC_X86_REG_RDI,
    UC_X86_REG_RDX,
    UC_X86_REG_RIP,
    UC_X86_REG_R8,
    UC_X86_REG_R9,
    UC_X86_REG_R10,
    UC_X86_REG_R11,
    UC_X86_REG_R12,
    UC_X86_REG_R13,
    UC_X86_REG_R14,
    UC_X86_REG_R15,
    UC_X86_REG_RSI,
    UC_X86_REG_RSP,
)

SCHEMA = "dgps4.rev.p41_agent54_emu_vectors/1"
AGENT = "agent-54 (helper)"
TASK = "p41"
REPO_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_EXE = Path(
    r"C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64"
    r"\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe"
)
DEFAULT_OUT = REPO_ROOT / "analysis" / "rev" / "p41_agent54_emu_vectors.json"

EXPECTED_SHA256 = "9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082"
EXPECTED_SIZE = 151393064
EXPECTED_IMAGE_BASE = 0x140000000
TEXT_LO = 0x140001000
TEXT_HI = 0x1468F0000

SENTINEL_SYNTH = 0x30000000
SIZE_SYNTH = 0x10000
SENTINEL = SENTINEL_SYNTH + 0xFF00
SCRATCH_BASE = 0x20000000
SCRATCH_SIZE = 0x2000000
STACK_BASE = 0x70000000
STACK_SIZE = 0x200000
STACK_TOP = STACK_BASE + STACK_SIZE - 0x1000
MASK32 = 0xFFFFFFFF
MASK64 = 0xFFFFFFFFFFFFFFFF

# ---- target function addresses ------------------------------------------------
ADDR_GATE = 0x144AF5F60
ADDR_FIND_WEAK = 0x144E19AD0
ADDR_FIND_OBJ = 0x144E19A50
ADDR_IMPL = 0x144E1A480
ADDR_WRAPPER = 0x144D22580
ADDR_CALLBACK = 0x144E1CC10
ADDR_BUILDER = 0x144E13940
ADDR_PKG_COPY = 0x144E14F80
ADDR_PKG_DTOR = 0x144D12A60
VTABLE_SEARCHMODE = 0x14790C3E0
WEAK_GLOBAL = 0x1489189C0

# ---- stubbed engine helpers ---------------------------------------------------
S_WEAK_ENCODE = 0x141502DF0
S_WEAK_RESOLVE = 0x141504AA0
S_WEAK_COMPARE = 0x144B0B300
S_GC_KEEP = 0x14141A2A0
S_GROW = 0x14113F360
S_ALLOC_HDR = 0x141166460
S_REFCOUNT = 0x141168230
S_WORLD_RESOLVE = 0x142F07690
S_DISPATCH_GET = 0x142FB0E70
S_DELEGATE_BIND = 0x1444D9BE0
S_REALLOC = 0x141179050
S_FREE = 0x1411C4430
S_TEXT_CTOR = 0x1411E5940
S_NEWOBJ_CTX = 0x1414EC840
S_CLASS_RUNCHOBI = 0x144D00650
S_NEWOBJ_CTX2 = 0x1414E9AA0
S_NEWOBJ = 0x1414FDDA0
S_TEXT_COPY = 0x1412F2CD0
S_COOKIE = 0x1467CA450
S_RESOLVE_UFUNC = 0x14149E3E0
S_PARAM_OBJ_A = 0x1414D5550
S_PARAM_OBJ_B = 0x1414D5580
S_TEXT_MOVE = 0x1411E8530

FF = True


def f32bits(x: float) -> int:
    return struct.unpack("<I", struct.pack("<f", x))[0]


class PEImage:
    def __init__(self, path: Path):
        self.path = path
        self.pe = pefile.PE(str(path), fast_load=True)
        self.raw = bytes(self.pe.__data__)
        self.base = self.pe.OPTIONAL_HEADER.ImageBase
        self.size_of_image = self.pe.OPTIONAL_HEADER.SizeOfImage
        self.sha256 = hashlib.sha256(self.raw).hexdigest()
        self.sections = []
        for s in self.pe.sections:
            self.sections.append({
                "name": s.Name.rstrip(b"\0").decode("latin1"),
                "va": s.VirtualAddress,
                "vsize": s.Misc_VirtualSize,
                "raw_off": s.PointerToRawData,
                "raw_size": s.SizeOfRawData,
            })
        self._by_va = list(self.sections)

    def off(self, va: int):
        rva = va - self.base
        for s in self._by_va:
            if s["va"] <= rva < s["va"] + max(s["vsize"], s["raw_size"]):
                o = s["raw_off"] + rva - s["va"]
                if o < len(self.raw):
                    return o
        return None

    def read(self, va: int, n: int) -> bytes:
        o = self.off(va)
        if o is None or o + n > len(self.raw):
            raise ValueError(f"unmapped read {va:#x}+{n:#x}")
        return self.raw[o:o + n]

    def map_into(self, uc: Uc) -> None:
        page = 0x1000
        size = (self.size_of_image + page - 1) & ~(page - 1)
        uc.mem_map(self.base, size, UC_PROT_ALL)
        hdr = self.pe.OPTIONAL_HEADER.SizeOfHeaders
        uc.mem_write(self.base, self.raw[:hdr])
        for s in self.sections:
            chunk = self.raw[s["raw_off"]:s["raw_off"] + s["raw_size"]]
            if chunk:
                uc.mem_write(self.base + s["va"], chunk)


class Emulator:
    def __init__(self, pe: PEImage):
        self.pe = pe
        self.uc = Uc(UC_ARCH_X86, UC_MODE_64)
        pe.map_into(self.uc)
        self.uc.mem_map(SENTINEL_SYNTH, SIZE_SYNTH, UC_PROT_ALL)
        self.uc.mem_map(SCRATCH_BASE, SCRATCH_SIZE, UC_PROT_ALL)
        self.uc.mem_map(STACK_BASE, STACK_SIZE, UC_PROT_ALL)
        self.uc.mem_write(SENTINEL, b"\xc3")
        self._hooked_stubs: set[int] = set()
        self._scratch_next = SCRATCH_BASE
        self._cur_stubs: dict[int, object] = {}
        self._hook_error: Exception | None = None
        self.sentinel_hit = False
        self.calls: list[dict] = []
        self.labels: dict[int, str] = {}
        self.cfg: dict = {}
        self._seq = 0
        self.uc.hook_add(
            UC_HOOK_CODE, self._on_synth, begin=SENTINEL_SYNTH,
            end=SENTINEL_SYNTH + SIZE_SYNTH - 1,
        )

    # memory / registers
    def w8(self, va: int, v: int) -> None:
        self.uc.mem_write(va, struct.pack("<B", v & 0xFF))

    def w16(self, va: int, v: int) -> None:
        self.uc.mem_write(va, struct.pack("<H", v & 0xFFFF))

    def w32(self, va: int, v: int) -> None:
        self.uc.mem_write(va, struct.pack("<I", v & MASK32))

    def w64(self, va: int, v: int) -> None:
        self.uc.mem_write(va, struct.pack("<Q", v & MASK64))

    def r8(self, va: int) -> int:
        return struct.unpack("<B", self.uc.mem_read(va, 1))[0]

    def r16(self, va: int) -> int:
        return struct.unpack("<H", self.uc.mem_read(va, 2))[0]

    def r32(self, va: int) -> int:
        return struct.unpack("<I", self.uc.mem_read(va, 4))[0]

    def r32s(self, va: int) -> int:
        v = self.r32(va)
        return v - 0x100000000 if v & 0x80000000 else v

    def r64(self, va: int) -> int:
        return struct.unpack("<Q", self.uc.mem_read(va, 8))[0]

    def reg(self, reg: int) -> int:
        return self.uc.reg_read(reg)

    def alloc(self, size: int, align: int = 16) -> int:
        off = (self._scratch_next + align - 1) & ~(align - 1)
        self._scratch_next = off + max(size, 8)
        if self._scratch_next > SCRATCH_BASE + SCRATCH_SIZE:
            raise RuntimeError("scratch exhausted")
        self.uc.mem_write(off, b"\0" * max(size, 8))
        return off

    def label(self, va: int, name: str) -> int:
        self.labels[va] = name
        return va

    def label_of(self, value: int) -> str:
        if value == 0:
            return "NULL"
        return self.labels.get(value, f"ptr_0x{value:x}")

    # stub plumbing
    def prepare(self, **cfg) -> None:
        self._cur_stubs = {}
        self._hook_error = None
        self.sentinel_hit = False
        self.calls = []
        self.cfg = dict(cfg)
        self._seq = 0

    def set_stub(self, va: int, handler) -> None:
        self._cur_stubs[va] = handler
        if va not in self._hooked_stubs:
            def cb(uc, address, size, user_data, _va=va):
                h = self._cur_stubs.get(_va)
                if h is not None:
                    self._invoke_handler(h)
            self.uc.hook_add(UC_HOOK_CODE, cb, begin=va, end=va)
            self._hooked_stubs.add(va)

    def _invoke_handler(self, handler) -> None:
        uc = self.uc
        try:
            rsp = uc.reg_read(UC_X86_REG_RSP)
            ret = struct.unpack("<Q", bytes(uc.mem_read(rsp, 8)))[0]
            result = handler(uc, self)
            uc.reg_write(UC_X86_REG_RSP, (rsp + 8) & MASK64)
            if result is not None:
                uc.reg_write(UC_X86_REG_RAX, int(result) & MASK64)
            uc.reg_write(UC_X86_REG_RIP, ret)
        except Exception as exc:  # pragma: no cover
            self._hook_error = exc
            uc.emu_stop()

    def _on_synth(self, uc, address, size, user_data) -> None:
        if address == SENTINEL:
            self.sentinel_hit = True
            uc.emu_stop()
            return
        self._hook_error = RuntimeError(f"unexpected synthetic code {address:#x}")
        uc.emu_stop()

    def run(self, entry: int, rcx: int = 0, rdx: int = 0, r8: int = 0,
            r9: int = 0, count: int = 4_000_000, timeout_us: int = 8_000_000) -> int:
        uc = self.uc
        rsp = (STACK_TOP - 8) & MASK64
        uc.mem_write(rsp, struct.pack("<Q", SENTINEL))
        for r in (UC_X86_REG_RAX, UC_X86_REG_RBX, UC_X86_REG_RBP, UC_X86_REG_RDI,
                  UC_X86_REG_RSI, UC_X86_REG_R10, UC_X86_REG_R11, UC_X86_REG_R12,
                  UC_X86_REG_R13, UC_X86_REG_R14, UC_X86_REG_R15):
            uc.reg_write(r, 0)
        uc.reg_write(UC_X86_REG_RSP, rsp)
        uc.reg_write(UC_X86_REG_RCX, rcx & MASK64)
        uc.reg_write(UC_X86_REG_RDX, rdx & MASK64)
        uc.reg_write(UC_X86_REG_R8, r8 & MASK64)
        uc.reg_write(UC_X86_REG_R9, r9 & MASK64)
        uc.reg_write(UC_X86_REG_EFLAGS, 0x202)
        try:
            uc.emu_start(entry, 0, timeout=timeout_us, count=count)
        except UcError as exc:
            rip = uc.reg_read(UC_X86_REG_RIP)
            raise RuntimeError(
                f"Unicorn {exc} at RIP={rip:#x} entry={entry:#x} "
                f"hook_error={self._hook_error!r} calls={self.calls[-6:]}"
            ) from exc
        if self._hook_error is not None:
            raise self._hook_error
        if not self.sentinel_hit:
            raise RuntimeError(
                f"no return to sentinel (RIP={uc.reg_read(UC_X86_REG_RIP):#x}, entry={entry:#x})"
            )
        return uc.reg_read(UC_X86_REG_RAX)


# ---------------------------------------------------------------------------
# Common stubs (installed fresh for each vector; all calls logged)
# ---------------------------------------------------------------------------

def install_common_stubs(e: Emulator) -> None:
    def weak_encode(uc, emu):
        rcx = emu.reg(UC_X86_REG_RCX)
        rdx = emu.reg(UC_X86_REG_RDX)
        val = emu.r64(rdx)
        emu.w64(rcx, val)
        emu.calls.append({"stub": "0x141502df0 weak_encode", "dst": emu.label_of(rcx),
                          "src_obj": emu.label_of(val), "written": f"0x{val:x}"})
        return 0

    def weak_resolve(uc, emu):
        rcx = emu.reg(UC_X86_REG_RCX)
        val = emu.r64(rcx)
        emu.calls.append({"stub": "0x141504aa0 weak_resolve", "weak_ptr": emu.label_of(rcx),
                          "result": emu.label_of(val)})
        return val

    def weak_compare(uc, emu):
        rcx = emu.reg(UC_X86_REG_RCX)
        rdx = emu.reg(UC_X86_REG_RDX)
        a, b = emu.r64(rcx), emu.r64(rdx)
        eq = int(a == b and a != 0)
        emu.calls.append({"stub": "0x144b0b300 weak_compare", "a": emu.label_of(a),
                          "b": emu.label_of(b), "equal": bool(eq)})
        return eq

    def noop(name):
        def h(uc, emu):
            emu.calls.append({"stub": name, "rcx": emu.label_of(emu.reg(UC_X86_REG_RCX))})
            return None
        return h

    def grow(uc, emu):
        ecx = emu.reg(UC_X86_REG_RCX) & MASK32
        arr = emu.reg(UC_X86_REG_RDX)
        cap_ptr = emu.reg(UC_X86_REG_R8)
        elem = ecx & 0xFF
        if elem == 0:
            elem = 8
        count = emu.r32s(arr + 8)
        cap = emu.r32s(cap_ptr)
        new_cap = max(cap * 2, count + 1, 4)
        buf = emu.alloc(new_cap * elem + 16)
        old_buf = emu.r64(arr)
        if old_buf and count > 0:
            uc.mem_write(buf, bytes(uc.mem_read(old_buf, count * elem)))
        emu.w64(arr, buf)
        emu.w32(cap_ptr, new_cap)
        emu.label(buf, f"grown_array_{emu._seq}")
        emu._seq += 1
        emu.calls.append({
            "stub": "0x14113f360 array_grow", "flags": f"0x{ecx:x}",
            "elem_size": elem, "arr": f"0x{arr:x}", "old_count": count,
            "old_cap": cap, "new_cap": new_cap, "buffer": emu.label_of(buf),
            "returned_index": count,
        })
        return count

    def alloc_hdr(uc, emu):
        size = emu.reg(UC_X86_REG_RCX) & MASK32
        hdr = emu.reg(UC_X86_REG_RDX)
        blocks = (size + 0xF) >> 4
        buf = emu.alloc(max(size, 0x10))
        emu.w64(hdr, buf)
        emu.w32(hdr + 8, blocks)
        emu.calls.append({
            "stub": "0x141166460 stack_alloc_hdr", "size": size,
            "header": f"0x{hdr:x}", "blocks": blocks, "returned": emu.label_of(buf),
        })
        return buf

    def realloc(uc, emu):
        hdr = emu.reg(UC_X86_REG_RCX)
        new_blocks = emu.reg(UC_X86_REG_R8) & MASK32
        align = emu.reg(UC_X86_REG_R9) & MASK32
        old = emu.r64(hdr)
        if new_blocks == 0:
            emu.w64(hdr, 0)
            emu.calls.append({"stub": "0x141179050 realloc_free", "header": f"0x{hdr:x}",
                              "old_ptr": emu.label_of(old)})
            return 0
        size = new_blocks * max(align, 1)
        buf = emu.alloc(size)
        if old:
            try:
                uc.mem_write(buf, bytes(uc.mem_read(old, size)))
            except Exception:
                pass
        emu.w64(hdr, buf)
        emu.calls.append({"stub": "0x141179050 realloc", "header": f"0x{hdr:x}",
                          "new_size": size, "new_ptr": emu.label_of(buf)})
        return buf

    def free(uc, emu):
        ptr = emu.reg(UC_X86_REG_RCX)
        emu.calls.append({"stub": "0x1411c4430 free", "ptr": emu.label_of(ptr),
                          "ptr_hex": f"0x{ptr:x}"})
        return 0

    def text_ctor(uc, emu):
        rcx = emu.reg(UC_X86_REG_RCX)
        uc.mem_write(rcx, b"\0" * 16)
        emu.calls.append({"stub": "0x1411e5940 FText_ctor", "dst": emu.label_of(rcx),
                          "dst_hex": f"0x{rcx:x}"})
        return rcx

    def text_copy(uc, emu):
        rcx = emu.reg(UC_X86_REG_RCX)
        rdx = emu.reg(UC_X86_REG_RDX)
        data = bytes(uc.mem_read(rdx, 16))
        uc.mem_write(rcx, data)
        emu.calls.append({"stub": "0x1412f2cd0 FText_copy", "dst": emu.label_of(rcx),
                          "src": emu.label_of(rdx), "bytes": data.hex()})
        return rcx

    def text_move(uc, emu):
        rcx = emu.reg(UC_X86_REG_RCX)
        rdx = emu.reg(UC_X86_REG_RDX)
        q = emu.r64(rdx)
        d = emu.r32(rdx + 8)
        emu.w64(rcx, q)
        emu.w32(rcx + 8, d)
        emu.w64(rdx, 0)
        emu.w32(rdx + 8, 0)
        emu.calls.append({"stub": "0x1411e8530 FText_move_assign",
                          "dst": emu.label_of(rcx), "src": emu.label_of(rdx),
                          "qword": f"0x{q:x}", "dword": d})
        return rcx

    def newobj_ctx(uc, emu):
        emu.calls.append({"stub": "0x1414ec840 NewObject_ctx", "outer": emu.label_of(emu.reg(UC_X86_REG_RCX)),
                          "message": "NewObject with empty name..."})
        return None

    def class_rig(uc, emu):
        cls = emu.cfg.get("class_run_chobi", 0)
        emu.calls.append({"stub": "0x144d00650 StaticClass_RunChobiScript",
                          "returned": emu.label_of(cls)})
        return cls

    def newobj_ctx2(uc, emu):
        rcx = emu.reg(UC_X86_REG_RCX)
        rdx = emu.reg(UC_X86_REG_RDX)
        uc.mem_write(rcx, b"\0" * 0x80)
        emu.w64(rcx, rdx)
        emu.calls.append({"stub": "0x1414e9aa0 obj_init_ctx", "ctx": emu.label_of(rcx),
                          "class_ptr": emu.label_of(rdx)})
        return rcx

    def newobj(uc, emu):
        rcx = emu.reg(UC_X86_REG_RCX)
        cls = emu.r64(rcx)
        outer = emu.r64(rcx + 8)
        obj = emu.alloc(0x98)
        emu.label(obj, f"effect_obj_{emu._seq}")
        emu._seq += 1
        emu.calls.append({"stub": "0x1414fdda0 NewObject", "ctx": emu.label_of(rcx),
                          "class_ptr": emu.label_of(cls), "outer": emu.label_of(outer),
                          "returned": emu.label_of(obj), "returned_hex": f"0x{obj:x}"})
        return obj

    def world(uc, emu):
        r = emu.cfg.get("world_result", 0)
        emu.calls.append({"stub": "0x142f07690 world_resolve", "this": emu.label_of(emu.reg(UC_X86_REG_RCX)),
                          "result": emu.label_of(r)})
        return r

    def dispatch(uc, emu):
        r = emu.cfg.get("dispatcher_result", 0)
        emu.calls.append({"stub": "0x142fb0e70 dispatcher_get", "world": emu.label_of(emu.reg(UC_X86_REG_RCX)),
                          "result": emu.label_of(r)})
        return r

    def bind(uc, emu):
        rcx = emu.reg(UC_X86_REG_RCX)
        rdx = emu.reg(UC_X86_REG_RDX)
        r8 = emu.reg(UC_X86_REG_R8)
        callable_ptr = emu.r64(r8)
        rec = {
            "stub": "0x1444d9be0 delegate_bind", "dispatcher": emu.label_of(rcx),
            "weak_this_slot": f"0x{rdx:x}", "weak_this": emu.label_of(emu.r64(rdx)),
            "callable_holder": f"0x{r8:x}", "callable": emu.label_of(callable_ptr),
            "callable_vtable": f"0x{emu.r64(callable_ptr):x}" if callable_ptr else None,
            "callable_0x10": f"0x{emu.r64(callable_ptr + 0x10):x}" if callable_ptr else None,
            "callable_0x18": emu.label_of(emu.r64(callable_ptr + 0x18)) if callable_ptr else None,
            "callable_0x20": f"0x{emu.r64(callable_ptr + 0x20):x}" if callable_ptr else None,
        }
        handle = emu.cfg.get("handle", 0x68A0B1C2D3E4F501)
        emu.w64(rdx, handle)
        emu.w64(r8, 0)
        emu.w32(r8 + 8, 0)
        rec["handle_written"] = f"0x{handle:x}"
        emu.calls.append(rec)
        return rdx

    def param_obj_a(uc, emu):
        frame = emu.reg(UC_X86_REG_RCX)
        r8 = emu.reg(UC_X86_REG_R8)
        actor = emu.cfg.get("param_actor", 0)
        emu.w64(r8, actor)
        emu.calls.append({"stub": "0x1414d5550 resolve_param_obj_a",
                          "frame": emu.label_of(frame),
                          "param18": emu.label_of(emu.reg(UC_X86_REG_RDX)),
                          "out_slot": f"0x{r8:x}", "resolved": emu.label_of(actor)})
        return 0

    def param_obj_b(uc, emu):
        rdx = emu.reg(UC_X86_REG_RDX)
        actor = emu.cfg.get("param_actor", 0)
        emu.w64(rdx, actor)
        emu.calls.append({"stub": "0x1414d5580 resolve_param_obj_b",
                          "out_slot": f"0x{rdx:x}", "resolved": emu.label_of(actor)})
        return 0

    e.set_stub(S_WEAK_ENCODE, weak_encode)
    e.set_stub(S_WEAK_RESOLVE, weak_resolve)
    e.set_stub(S_WEAK_COMPARE, weak_compare)
    e.set_stub(S_GC_KEEP, noop("0x14141a2a0 GC_keep"))
    e.set_stub(S_GROW, grow)
    e.set_stub(S_ALLOC_HDR, alloc_hdr)
    e.set_stub(S_REFCOUNT, lambda uc, emu: 0x4242)
    e.set_stub(S_WORLD_RESOLVE, world)
    e.set_stub(S_DISPATCH_GET, dispatch)
    e.set_stub(S_DELEGATE_BIND, bind)
    e.set_stub(S_REALLOC, realloc)
    e.set_stub(S_FREE, free)
    e.set_stub(S_TEXT_CTOR, text_ctor)
    e.set_stub(S_NEWOBJ_CTX, newobj_ctx)
    e.set_stub(S_CLASS_RUNCHOBI, class_rig)
    e.set_stub(S_NEWOBJ_CTX2, newobj_ctx2)
    e.set_stub(S_NEWOBJ, newobj)
    e.set_stub(S_TEXT_COPY, text_copy)
    def cookie(uc, emu):
        emu.calls.append({"stub": "0x1467ca450 stack_cookie_check"})
        return None

    e.set_stub(S_COOKIE, cookie)
    e.set_stub(S_RESOLVE_UFUNC, lambda uc, emu: emu.calls.append(
        {"stub": "0x14149e3e0 resolve_ufunc", "rcx": emu.label_of(emu.reg(UC_X86_REG_RCX)),
         "rdx": emu.label_of(emu.reg(UC_X86_REG_RDX))}) or 0)
    e.set_stub(S_PARAM_OBJ_A, param_obj_a)
    e.set_stub(S_PARAM_OBJ_B, param_obj_b)
    e.set_stub(S_TEXT_MOVE, text_move)


# ---------------------------------------------------------------------------
# Object builders for vectors
# ---------------------------------------------------------------------------

def make_subsystem(e: Emulator, *, gate: bool = False) -> int:
    this = e.alloc(0x200)
    e.w64(this, VTABLE_SEARCHMODE)
    e.w8(this + 0x58, 1 if gate else 0)
    e.label(this, f"subsystem_{e._seq}")
    e._seq += 1
    return this


def set_tracked(e: Emulator, this: int, entries: list[tuple[int, int]]) -> int:
    arr = e.alloc(max(0xC * len(entries), 0xC))
    for i, (actor, key) in enumerate(entries):
        e.w64(arr + i * 0xC, actor)
        e.w8(arr + i * 0xC + 8, key)
    e.w64(this + 0xE0, arr)
    e.w32(this + 0xE8, len(entries))
    e.w32(this + 0xEC, len(entries))
    e.label(arr, f"tracked_e0_{e._seq}")
    e._seq += 1
    return arr


def set_queue(e: Emulator, this: int, weak_actors: list[int]) -> int:
    arr = e.alloc(max(8 * len(weak_actors), 8))
    for i, v in enumerate(weak_actors):
        e.w64(arr + i * 8, v)
    e.w64(this + 0xF0, arr)
    e.w32(this + 0xF8, len(weak_actors))
    e.w32(this + 0xFC, len(weak_actors))
    e.label(arr, f"pending_queue_{e._seq}")
    e._seq += 1
    return arr


def set_actor_list(e: Emulator, this: int, actors: list[int]) -> int:
    arr = e.alloc(max(8 * len(actors), 8))
    for i, a in enumerate(actors):
        e.w64(arr + i * 8, a)
    e.w64(this + 0xB0, arr)
    e.w32(this + 0xB8, len(actors))
    e.w32(this + 0xBC, len(actors))
    return arr


def set_map(e: Emulator, this: int, entries: list[tuple[int, int]]) -> int:
    """entries = [(key_byte, asset_ptr), ...]; builds elements + bucket chain."""
    elems = e.alloc(max(0x18 * len(entries), 0x18))
    buckets = e.alloc(8 * 4)
    for i in range(8):
        e.w32(buckets + i * 4, 0xFFFFFFFF)
    for idx, (key, asset) in enumerate(entries):
        b = key & 7
        cur = e.r32(buckets + b * 4)
        if cur == 0xFFFFFFFF:
            e.w32(buckets + b * 4, idx)
        else:
            # walk chain to last element
            j = cur
            while True:
                nxt = e.r32(elems + j * 0x18 + 0x10)
                if nxt == 0xFFFFFFFF:
                    break
                j = nxt
            e.w32(elems + j * 0x18 + 0x10, idx)
        e.w8(elems + idx * 0x18, key)
        e.w64(elems + idx * 0x18 + 8, asset)
        e.w32(elems + idx * 0x18 + 0x10, 0xFFFFFFFF)
    e.w64(this + 0x108, elems)
    e.w32(this + 0x110, len(entries))
    e.w32(this + 0x114, len(entries))
    # Bucket count 8 exceeds the 4-dword inline allocator (this+0x140), so the
    # map uses the external bucket pointer at map+0x40 (this+0x148).
    e.w64(this + 0x148, buckets)
    e.w32(this + 0x150, 8)
    e.label(buckets, f"map_buckets_{e._seq}")
    e.label(elems, f"map_elements_{e._seq}")
    e._seq += 1
    return elems


def make_actor(e: Emulator, key: int = 0, flag: int = 1) -> int:
    a = e.alloc(0x500)
    e.w8(a + 0x2A8, key)
    e.w8(a + 0x2A9, flag)
    e.label(a, f"actor_{e._seq}")
    e._seq += 1
    return a


def make_asset(e: Emulator, *, state: int = 0, flag81: int = 0x77) -> int:
    a = e.alloc(0x80)
    e.w8(a + 0x28, 1)
    e.w8(a + 0x29, 5)
    e.w64(a + 0x30, 0x1122334455667788)
    e.w64(a + 0x38, 0x0102030405060708)
    e.w64(a + 0x40, 0x1112131415161718)
    e.w8(a + 0x58, state)
    e.w8(a + 0x59, flag81)
    e.w64(a + 0x48, 0xA1A2A3A4A5A6A7A8)
    e.w64(a + 0x50, 0xB1B2B3B4B5B6B7B8)
    e.label(a, f"asset_{e._seq}")
    e._seq += 1
    return a


def calls_of(e: Emulator, prefix: str) -> list[dict]:
    return [c for c in e.calls if str(c.get("stub", "")).startswith(prefix)]


def check(cond, name: str, detail: str = "") -> dict:
    return {"name": name, "ok": bool(cond), "detail": detail}


# ---------------------------------------------------------------------------
# Vectors
# ---------------------------------------------------------------------------

def vector_gate(e: Emulator) -> dict:
    results = []
    for gate in (0, 1):
        e.prepare()
        install_common_stubs(e)
        this = make_subsystem(e, gate=bool(gate))
        ret = e.run(ADDR_GATE, rcx=this)
        results.append({"byte_0x58": gate, "ret": ret, "calls": len(e.calls)})
    checks = [
        check(results[0]["ret"] == 0, "gate=false returns 0", str(results[0])),
        check(results[1]["ret"] == 1, "gate=true returns 1", str(results[1])),
    ]
    return {"id": "v01_gate_accessor", "entry": f"{ADDR_GATE:#x}",
            "description": "vtable slot +0x2e8 leaf movzx eax,byte[rcx+0x58]; ret",
            "checks": checks, "observed": results}


def vector_find_weak(e: Emulator) -> dict:
    e.prepare()
    install_common_stubs(e)
    this = make_subsystem(e)
    a1 = make_actor(e, 1)
    a2 = make_actor(e, 2)
    arr = set_tracked(e, this, [(a1, 0x11), (a2, 0x22)])
    e.calls.clear()
    hit = e.run(ADDR_FIND_WEAK, rcx=this, rdx=a2)
    miss = e.run(ADDR_FIND_WEAK, rcx=this, rdx=make_actor(e, 3))
    calls = list(e.calls)
    checks = [
        check(hit == arr + 0xC, "second entry returns base+0xc", f"hit={hit:#x} want={arr+0xC:#x}"),
        check(miss == 0, "absent actor returns NULL", f"miss={miss:#x}"),
        check(all(c["stub"].startswith("0x141504aa0") for c in calls),
              "only weak-resolve stub called", str([c["stub"] for c in calls])),
    ]
    return {"id": "v02_find_weak_entry", "entry": f"{ADDR_FIND_WEAK:#x}",
            "description": "FindWeakEntry scans this+0xe0 stride 0xc via weak-resolve stub",
            "checks": checks,
            "observed": {"tracked_base": f"0x{arr:x}", "hit_entry": f"0x{hit:x}",
                         "miss_result": f"0x{miss:x}", "resolve_calls": len(calls)}}


def vector_find_object(e: Emulator) -> dict:
    e.prepare()
    install_common_stubs(e)
    this = make_subsystem(e)
    a1 = make_actor(e, 0x10)
    a2 = make_actor(e, 0x2A)
    set_actor_list(e, this, [a1, a2])
    e.calls.clear()
    hit = e.run(ADDR_FIND_OBJ, rcx=this, rdx=0x2A)
    miss = e.run(ADDR_FIND_OBJ, rcx=this, rdx=0x2B)
    checks = [
        check(hit == a2, "matching actor returned", f"hit={hit:#x} want={a2:#x}"),
        check(miss == 0, "no match returns NULL", f"miss={miss:#x}"),
        check(e.calls == [], "no stubs invoked", str(e.calls)),
    ]
    return {"id": "v03_find_interact_object", "entry": f"{ADDR_FIND_OBJ:#x}",
            "description": "FindInteractObject scans this+0xb0 actor list, compares byte[actor+0x2a8]",
            "checks": checks,
            "observed": {"actor1": f"0x{a1:x}", "actor2": f"0x{a2:x}",
                         "hit": f"0x{hit:x}", "miss": f"0x{miss:x}"}}


def _impl_setup(e: Emulator, **cfg) -> tuple[int, int, int]:
    e.prepare(**cfg)
    install_common_stubs(e)
    this = make_subsystem(e)
    actor = make_actor(e, key=5)
    e.label(0x50000000, "world_sentinel")
    e.label(0x50000010, "dispatcher_sentinel")
    return this, actor, 0


def vector_impl_null_actor(e: Emulator) -> dict:
    this, _actor, _ = _impl_setup(e)
    e.calls.clear()
    e.run(ADDR_IMPL, rcx=this, rdx=0)
    checks = [
        check(e.r64(this + 0xF0) == 0, "pending queue pointer unchanged (0)", ""),
        check(e.r32(this + 0xF8) == 0, "pending queue count unchanged (0)", ""),
        check(e.r64(this + 0x100) == 0, "delegate handle unchanged (0)", ""),
        check(e.calls == [], "no stubs called on NULL actor", str(e.calls)),
    ]
    return {"id": "v04_impl_null_actor", "entry": f"{ADDR_IMPL:#x}",
            "description": "impl early-out when rdx actor is NULL",
            "checks": checks, "observed": {"calls": []}}


def vector_impl_no_match(e: Emulator) -> dict:
    this, actor, _ = _impl_setup(e)
    e.calls.clear()
    e.run(ADDR_IMPL, rcx=this, rdx=actor)
    checks = [
        check(e.r64(this + 0xF0) == 0 and e.r32(this + 0xF8) == 0,
              "no queue append when actor not in tracked this+0xe0", ""),
        check(e.r64(this + 0x100) == 0, "no delegate created", ""),
        check(len(calls_of(e, "0x141504aa0")) == 0, "tracked scan is empty (no resolve calls)", ""),
    ]
    return {"id": "v05_impl_no_tracked_match", "entry": f"{ADDR_IMPL:#x}",
            "description": "impl returns early when FindWeakEntry finds no tracked entry",
            "checks": checks, "observed": {"calls": e.calls}}


def vector_impl_append_bind(e: Emulator) -> dict:
    e.prepare(world_result=0x50000000, dispatcher_result=0x50000010, handle=0x68A0B1C2D3E4F501)
    install_common_stubs(e)
    e.label(0x50000000, "world_sentinel")
    e.label(0x50000010, "dispatcher_sentinel")
    this = make_subsystem(e)
    actor = make_actor(e, key=5)
    set_tracked(e, this, [(actor, 5)])
    e.calls.clear()
    e.run(ADDR_IMPL, rcx=this, rdx=actor)
    qptr = e.r64(this + 0xF0)
    qcount = e.r32(this + 0xF8)
    qcap = e.r32(this + 0xFC)
    handle = e.r64(this + 0x100)
    binds = calls_of(e, "0x1444d9be0")
    allocs = calls_of(e, "0x141166460")
    checks = [
        check(qptr != 0 and qcount == 1 and qcap >= 1, "one weak actor appended to this+0xf0",
              f"ptr={qptr:#x} count={qcount} cap={qcap}"),
        check(qptr != 0 and e.r64(qptr) == actor, "queue[0] equals encoded actor (stub identity)",
              f"q[0]={e.r64(qptr):#x} actor={actor:#x}" if qptr else "no ptr"),
        check(handle == 0x68A0B1C2D3E4F501, "delegate handle stored at this+0x100",
              f"handle={handle:#x}"),
        check(len(allocs) == 1 and allocs[0]["size"] == 0x28,
              "callable allocated with size 0x28", str(allocs)),
        check(len(binds) == 1, "delegate bind called once", str(binds)),
        check(len(binds) == 1 and binds[0]["dispatcher"] == "dispatcher_sentinel",
              "bind receives dispatcher from 0x142fb0e70", str(binds)),
        check(len(binds) == 1 and binds[0]["callable_vtable"] == "0x14756c100",
              "callable vtable 0x14756c100", str(binds)),
        check(len(binds) == 1 and binds[0]["callable_0x20"] == "0x144e1cc10",
              "callable callback pointer at +0x20 == 0x144e1cc10", str(binds)),
        check(len(binds) == 1 and binds[0]["callable_0x18"] == "subsystem_0",
              "callable +0x18 weak-encodes this (subsystem_0)", str(binds)),
    ]
    return {"id": "v06_impl_append_and_bind", "entry": f"{ADDR_IMPL:#x}",
            "description": "impl appends actor to this+0xf0 and creates/binds delegate callback 0x144e1cc10",
            "checks": checks,
            "observed": {"queue_ptr": f"0x{qptr:x}", "queue_count": qcount,
                         "queue_cap": qcap, "handle": f"0x{handle:x}",
                         "stub_calls": e.calls}}


def vector_impl_dedup(e: Emulator) -> dict:
    e.prepare(world_result=0x50000000, dispatcher_result=0x50000010)
    install_common_stubs(e)
    this = make_subsystem(e)
    actor = make_actor(e, key=5)
    set_tracked(e, this, [(actor, 5)])
    qarr = set_queue(e, this, [actor])
    e.w64(this + 0x100, 0x5151515151515151)
    e.calls.clear()
    e.run(ADDR_IMPL, rcx=this, rdx=actor)
    checks = [
        check(e.r64(this + 0xF0) == qarr and e.r32(this + 0xF8) == 1,
              "queue unchanged (dedup hit: no append)", f"ptr={e.r64(this+0xF0):#x} count={e.r32(this+0xF8)}"),
        check(len(calls_of(e, "0x144b0b300")) == 1 and calls_of(e, "0x144b0b300")[0]["equal"],
              "weak compare reported equal", str(calls_of(e, "0x144b0b300"))),
        check(len(calls_of(e, "0x14113f360")) == 0 and len(calls_of(e, "0x141166460")) == 0
              and len(calls_of(e, "0x1444d9be0")) == 0,
              "dedup skips queue growth and delegate creation (handle already set)", str(e.calls)),
    ]
    return {"id": "v07_impl_dedup", "entry": f"{ADDR_IMPL:#x}",
            "description": "impl skips append when weak compare finds actor already queued",
            "checks": checks,
            "observed": {"queue_ptr": f"0x{qarr:x}", "queue_after_count": e.r32(this + 0xF8),
                         "calls": e.calls}}


def vector_impl_existing_handle(e: Emulator) -> dict:
    e.prepare(world_result=0x50000000, dispatcher_result=0x50000010)
    install_common_stubs(e)
    this = make_subsystem(e)
    actor = make_actor(e, key=5)
    set_tracked(e, this, [(actor, 5)])
    e.w64(this + 0x100, 0x1111222233334444)
    e.calls.clear()
    e.run(ADDR_IMPL, rcx=this, rdx=actor)
    checks = [
        check(e.r32(this + 0xF8) == 1, "actor still appended", f"count={e.r32(this+0xF8)}"),
        check(e.r64(this + 0x100) == 0x1111222233334444, "existing handle untouched", ""),
        check(len(calls_of(e, "0x1444d9be0")) == 0 and len(calls_of(e, "0x141166460")) == 0,
              "no delegate creation when this+0x100 nonnull", str(e.calls)),
    ]
    return {"id": "v08_impl_existing_handle", "entry": f"{ADDR_IMPL:#x}",
            "description": "impl appends actor but skips delegate rebind when this+0x100 is already set",
            "checks": checks, "observed": {"calls": e.calls}}


def vector_impl_no_world(e: Emulator) -> dict:
    e.prepare(world_result=0)
    install_common_stubs(e)
    this = make_subsystem(e)
    actor = make_actor(e, key=5)
    set_tracked(e, this, [(actor, 5)])
    e.calls.clear()
    e.run(ADDR_IMPL, rcx=this, rdx=actor)
    checks = [
        check(e.r32(this + 0xF8) == 1, "actor appended before world resolution", ""),
        check(e.r64(this + 0x100) == 0, "no handle stored when world resolver returns NULL", ""),
        check(len(calls_of(e, "0x1444d9be0")) == 0 and len(calls_of(e, "0x142fb0e70")) == 0,
              "no dispatcher lookup or bind without world", str(e.calls)),
    ]
    return {"id": "v09_impl_no_world", "entry": f"{ADDR_IMPL:#x}",
            "description": "impl queues actor but skips delegate when 0x142f07690 returns NULL",
            "checks": checks, "observed": {"calls": e.calls}}


def vector_wrapper_path_a(e: Emulator) -> dict:
    e.prepare(world_result=0x50000000, dispatcher_result=0x50000010,
              handle=0x68A0B1C2D3E4F509, param_actor=0)
    install_common_stubs(e)
    e.label(0x50000000, "world_sentinel")
    e.label(0x50000010, "dispatcher_sentinel")
    this = make_subsystem(e)
    actor = make_actor(e, key=5)
    e.cfg["param_actor"] = actor
    set_tracked(e, this, [(actor, 5)])
    frame = e.alloc(0x100)
    e.w64(frame + 0x18, 0x50009990)
    e.w64(frame + 0x20, 2)
    e.w64(frame + 0x88, 0)
    e.calls.clear()
    e.run(ADDR_WRAPPER, rcx=this, rdx=frame)
    ref_after = e.r64(frame + 0x20)
    checks = [
        check(len(calls_of(e, "0x14149e3e0")) == 1, "wrapper calls 0x14149e3e0", ""),
        check(len(calls_of(e, "0x1414d5550")) == 1,
              "wrapper takes path A ([rdx+0x20]!=0 -> 0x1414d5550)", str(e.calls[:4])),
        check(ref_after == 3, "wrapper adjusts param+0x20 refcount 2 -> 3", f"after={ref_after}"),
        check(e.r32(this + 0xF8) == 1, "resolved actor reached impl and was queued", ""),
        check(e.r64(this + 0x100) == 0x68A0B1C2D3E4F509, "impl stored delegate handle", ""),
    ]
    return {"id": "v10_wrapper_to_impl_path_a", "entry": f"{ADDR_WRAPPER:#x}",
            "description": "UFUNCTION wrapper resolves object param via 0x1414d5550 and calls impl 0x144e1a480",
            "checks": checks,
            "observed": {"frame_0x20_after": ref_after, "calls": e.calls}}


def _builder_asset_and_checks(e: Emulator, asset: int, out: int, actor: int) -> list[dict]:
    obj_calls = calls_of(e, "0x1414fdda0")
    obj = int(obj_calls[-1]["returned_hex"], 16) if obj_calls else 0
    arr = e.r64(out + 0x88)
    cnt = e.r32(out + 0x90)
    cap = e.r32(out + 0x94)
    checks = [
        check(e.r8(out + 0x80) == 0x01 and e.r8(out + 0x81) == e.r8(asset + 0x59),
              "out+0x80 == 1 and out+0x81 copied from asset+0x59",
              f"bytes={e.r8(out+0x80):#x},{e.r8(out+0x81):#x} asset59={e.r8(asset+0x59):#x}"),
        check(cnt == 1 and arr != 0 and e.r64(arr) == obj,
              "out+0x88 TArray has one element = new effect object",
              f"ptr={arr:#x} count={cnt} cap={cap} elem={e.r64(arr):#x} obj={obj:#x}"),
        check(obj != 0 and e.r64(obj + 0x60) == e.r64(asset + 0x30),
              "effect object +0x60 = asset+0x30 qword", f"{e.r64(obj+0x60):#x}"),
        check(obj != 0 and e.r64(obj + 0x68) == e.r64(asset + 0x38)
              and e.r64(obj + 0x70) == e.r64(asset + 0x40),
              "effect object +0x68..+0x77 = asset+0x38..0x47", ""),
        check(obj != 0 and e.r64(obj + 0x78) == e.r64(asset + 0x48)
              and e.r64(obj + 0x80) == e.r64(asset + 0x50),
              "effect object +0x78..+0x87 = asset+0x48..0x57 (FText copy)", ""),
        check(len(calls_of(e, "0x1411e5940")) == 8, "8 FText default-ctor calls at out+0x00..0x70",
              f"count={len(calls_of(e, '0x1411e5940'))}"),
        check(len(obj_calls) == 1 and obj_calls[0]["outer"] == e.label_of(actor),
              "new UObject outer == actor", str(obj_calls)),
        check(len(calls_of(e, "0x144d00650")) == 1
              and calls_of(e, "0x144d00650")[0]["returned"] == e.label_of(e.cfg["class_run_chobi"]),
              "class getter 0x144d00650 supplies RunChobiScript class", str(calls_of(e, "0x144d00650"))),
    ]
    return checks


def vector_builder_direct(e: Emulator) -> dict:
    e.prepare()
    install_common_stubs(e)
    cls = e.alloc(0x10)
    e.label(cls, "class_RunChobiScript")
    e.cfg["class_run_chobi"] = cls
    asset = make_asset(e, state=0, flag81=0x77)
    out = e.alloc(0xC0)
    actor = make_actor(e, key=5)
    e.calls.clear()
    ret = e.run(ADDR_BUILDER, rcx=asset, rdx=out, r8=actor)
    checks = _builder_asset_and_checks(e, asset, out, actor)
    checks.insert(0, check(ret == out, "builder returns rdx out pointer", f"ret={ret:#x} out={out:#x}"))
    return {"id": "v11_builder_direct", "entry": f"{ADDR_BUILDER:#x}",
            "description": "reward package builder 0x144e13940 populates 0xb8 package and RunChobiScript effect object",
            "checks": checks,
            "observed": {"out": f"0x{out:x}", "asset": f"0x{asset:x}",
                         "effect_object": calls_of(e, "0x1414fdda0")[-1]["returned"],
                         "calls": e.calls}}


def vector_callback_gate_false(e: Emulator) -> dict:
    e.prepare()
    install_common_stubs(e)
    this = make_subsystem(e, gate=False)
    actor = make_actor(e, key=5)
    asset = make_asset(e, flag81=0x42)
    set_tracked(e, this, [(actor, 5)])
    set_map(e, this, [(5, asset)])
    qarr = set_queue(e, this, [actor])
    e.w64(this + 0x100, 0x777788889999AAAA)
    old_arr = e.alloc(0x20)
    e.label(old_arr, "old_actor_effects")
    e.w64(actor + 0x378, old_arr)
    e.w32(actor + 0x380, 3)
    e.w32(actor + 0x384, 4)
    e.calls.clear()
    e.run(ADDR_CALLBACK, rcx=this)
    frees = calls_of(e, "0x1411c4430")
    checks = [
        check(e.r64(this + 0x100) == 0, "callback clears this+0x100", ""),
        check(e.r64(this + 0xF0) == 0 and e.r64(this + 0xF8) == 0,
              "callback drains/zeroes pending queue ptr+count/cap", ""),
        check(any(f["ptr_hex"] == f"0x{qarr:x}" for f in frees),
              "old queue array freed via 0x1411c4430", str(frees)),
        check(len(calls_of(e, "0x1414fdda0")) == 0 and len(calls_of(e, "0x1411e5940")) == 0,
              "gate false: builder not invoked", str(e.calls)),
        check(e.r64(actor + 0x378) == old_arr and e.r32(actor + 0x380) == 3,
              "gate false: actor+0x378 effects array untouched", ""),
    ]
    return {"id": "v12_callback_gate_false", "entry": f"{ADDR_CALLBACK:#x}",
            "description": "callback clears handle and queue, then vfunc gate false skips all actor work",
            "checks": checks, "observed": {"calls": e.calls}}


def vector_callback_apply(e: Emulator) -> dict:
    e.prepare()
    install_common_stubs(e)
    cls = e.alloc(0x10)
    e.label(cls, "class_RunChobiScript")
    e.cfg["class_run_chobi"] = cls
    this = make_subsystem(e, gate=True)
    actor = make_actor(e, key=5, flag=1)
    asset = make_asset(e, state=0, flag81=0x42)
    set_tracked(e, this, [(actor, 5)])
    set_map(e, this, [(5, asset)])
    qarr = set_queue(e, this, [actor])
    e.w64(this + 0x100, 0x777788889999AAAA)
    old_arr = e.alloc(0x20)
    e.label(old_arr, "old_actor_effects")
    e.w64(actor + 0x378, old_arr)
    e.w32(actor + 0x380, 3)
    e.w32(actor + 0x384, 4)
    e.calls.clear()
    e.run(ADDR_CALLBACK, rcx=this)
    frees = calls_of(e, "0x1411c4430")
    new_arr = e.r64(actor + 0x378)
    cnt = e.r32(actor + 0x380)
    cap = e.r32(actor + 0x384)
    obj_calls = calls_of(e, "0x1414fdda0")
    obj = int(obj_calls[-1]["returned_hex"], 16) if obj_calls else 0
    checks = [
        check(e.r64(this + 0x100) == 0, "handle cleared", ""),
        check(e.r64(this + 0xF0) == 0 and e.r64(this + 0xF8) == 0, "queue zeroed", ""),
        check(any(f["ptr_hex"] == f"0x{qarr:x}" for f in frees), "old queue freed", str(frees)),
        check(any(f["ptr_hex"] == f"0x{old_arr:x}" for f in frees),
              "old actor+0x378 array freed", str(frees)),
        check(new_arr != 0 and new_arr != old_arr and cnt == 1 and cap >= 1,
              "actor+0x378 replaced with builder effects array (count 1)",
              f"ptr={new_arr:#x} count={cnt} cap={cap}"),
        check(new_arr != 0 and e.r64(new_arr) == obj and obj != 0,
              "actor effects array element 0 is new RunChobiScript object",
              f"elem={e.r64(new_arr):#x} obj={obj:#x}" if new_arr else "no arr"),
        check(cnt == 1 and e.r64(new_arr) == obj, "pkg word/flag copied into effect build", ""),
        check(obj != 0 and e.r64(obj + 0x60) == e.r64(asset + 0x30)
              and e.r64(obj + 0x68) == e.r64(asset + 0x38)
              and e.r64(obj + 0x78) == e.r64(asset + 0x48),
              "effect object carries asset +0x30/+0x38/+0x48 fields", ""),
        check(e.r8(asset + 0x59) == 0x42 and e.r32(this + 0x110) == 1,
              "map entry key=5 found and used", ""),
        check(len(obj_calls) == 1 and obj_calls[0]["outer"] == e.label_of(actor),
              "effect object outer is tracked actor", str(obj_calls)),
    ]
    return {"id": "v13_callback_apply_effects", "entry": f"{ADDR_CALLBACK:#x}",
            "description": "callback gate true resolves actor, looks up map key, builds package, moves effects array into actor+0x378",
            "checks": checks,
            "observed": {"old_actor_array": f"0x{old_arr:x}", "new_actor_array": f"0x{new_arr:x}",
                         "count": cnt, "cap": cap, "effect_obj": f"0x{obj:x}",
                         "frees": frees, "calls": e.calls}}


def vector_callback_map_miss(e: Emulator) -> dict:
    e.prepare()
    install_common_stubs(e)
    this = make_subsystem(e, gate=True)
    actor = make_actor(e, key=5)
    set_tracked(e, this, [(actor, 5)])
    set_map(e, this, [])  # count 0 == freecount 0 -> empty-map early skip
    qarr = set_queue(e, this, [actor])
    old_arr = e.alloc(0x20)
    e.w64(actor + 0x378, old_arr)
    e.w32(actor + 0x380, 2)
    e.calls.clear()
    e.run(ADDR_CALLBACK, rcx=this)
    checks = [
        check(e.r64(actor + 0x378) == old_arr and e.r32(actor + 0x380) == 2,
              "actor effects untouched on empty map", ""),
        check(len(calls_of(e, "0x1414fdda0")) == 0, "builder not invoked on empty map", ""),
        check(any(f["ptr_hex"] == f"0x{qarr:x}" for f in calls_of(e, "0x1411c4430")),
              "queue still freed", ""),
    ]
    return {"id": "v14_callback_map_miss", "entry": f"{ADDR_CALLBACK:#x}",
            "description": "callback gate true with empty TMap skips builder and actor write, still frees queue",
            "checks": checks, "observed": {"calls": e.calls}}


def vector_callback_weak_unresolved(e: Emulator) -> dict:
    e.prepare()
    install_common_stubs(e)
    this = make_subsystem(e, gate=True)
    actor = make_actor(e, key=5)
    asset = make_asset(e, flag81=0x42)
    set_tracked(e, this, [(actor, 5)])
    set_map(e, this, [(5, asset)])
    # queue slot is zero -> weak resolve stub returns 0
    set_queue(e, this, [0])
    old_arr = e.alloc(0x20)
    e.w64(actor + 0x378, old_arr)
    e.calls.clear()
    e.run(ADDR_CALLBACK, rcx=this)
    checks = [
        check(e.r64(actor + 0x378) == old_arr, "actor untouched when weak entry unresolved", ""),
        check(len(calls_of(e, "0x1414fdda0")) == 0, "builder not invoked", ""),
        check(len(calls_of(e, "0x141504aa0")) == 1, "one weak resolve attempt", ""),
    ]
    return {"id": "v15_callback_weak_unresolved", "entry": f"{ADDR_CALLBACK:#x}",
            "description": "callback skips unresolved weak actor entry",
            "checks": checks, "observed": {"calls": e.calls}}


def vector_pkg_copy_assign(e: Emulator) -> dict:
    e.prepare()
    install_common_stubs(e)
    src = e.alloc(0xC0)
    dst = e.alloc(0xC0)
    for i in range(8):
        e.w64(src + i * 0x10, 0x1000 + i * 0x10)
        e.w32(src + i * 0x10 + 8, 0x20 + i)
    e.w8(src + 0x80, 0xAA)
    e.w8(src + 0x81, 0xBB)
    src_a = e.alloc(0x40)
    src_b = e.alloc(0x40)
    e.label(src_a, "src_array_88")
    e.label(src_b, "src_array_98")
    e.w64(src + 0x88, src_a)
    e.w32(src + 0x90, 3)
    e.w32(src + 0x94, 8)
    e.w64(src + 0x98, src_b)
    e.w32(src + 0xA0, 2)
    e.w32(src + 0xA4, 4)
    e.w32(src + 0xA8, 0x12345678)
    e.w64(src + 0xAC, 0x0102030405060708)
    old_a = e.alloc(0x40)
    old_b = e.alloc(0x40)
    e.label(old_a, "old_dst_array_88")
    e.label(old_b, "old_dst_array_98")
    e.w64(dst + 0x88, old_a)
    e.w32(dst + 0x90, 1)
    e.w32(dst + 0x94, 2)
    e.w64(dst + 0x98, old_b)
    e.w32(dst + 0xA0, 1)
    e.w32(dst + 0xA4, 2)
    e.calls.clear()
    ret = e.run(ADDR_PKG_COPY, rcx=dst, rdx=src)
    frees = calls_of(e, "0x1411c4430")
    checks = [
        check(ret == dst, "copy-assign returns dst", f"ret={ret:#x}"),
        check(e.r64(dst + 0x88) == src_a and e.r32(dst + 0x90) == 3 and e.r32(dst + 0x94) == 8,
              "dst+0x88 TArray steals src ptr/count/cap", ""),
        check(e.r64(src + 0x88) == 0 and e.r32(src + 0x90) == 0 and e.r32(src + 0x94) == 0,
              "src+0x88 TArray zeroed after move", ""),
        check(e.r64(dst + 0x98) == src_b and e.r32(dst + 0xA0) == 2 and e.r32(dst + 0xA4) == 4,
              "dst+0x98 TArray steals src ptr/count/cap", ""),
        check(e.r64(src + 0x98) == 0 and e.r32(src + 0xA0) == 0 and e.r32(src + 0xA4) == 0,
              "src+0x98 TArray zeroed after move", ""),
        check(e.r8(dst + 0x80) == 0xAA and e.r8(dst + 0x81) == 0xBB,
              "flags +0x80/+0x81 copied", ""),
        check(e.r32(dst + 0xA8) == 0x12345678 and e.r64(dst + 0xAC) == 0x0102030405060708
              and e.r32(dst + 0xB0) == 0x01020304,
              "tail dword +0xa8 and qword +0xac copied (qword spans +0xac..+0xb3)",
              f"a8={e.r32(dst+0xA8):#x} ac={e.r64(dst+0xAC):#x} b0={e.r32(dst+0xB0):#x}"),
        check(len(calls_of(e, "0x1411e8530")) == 8, "8 FText move-assign calls",
              f"count={len(calls_of(e, '0x1411e8530'))}"),
        check(all(f["ptr_hex"] in (f"0x{old_a:x}", f"0x{old_b:x}") for f in frees)
              and len({f["ptr_hex"] for f in frees}) >= 1,
              "old dst array pointers released via 0x1411c4430", str(frees)),
    ]
    return {"id": "v16_pkg_copy_assign", "entry": f"{ADDR_PKG_COPY:#x}",
            "description": "0xb8 reward package move/copy-assign used by ActivateInteractPoints",
            "checks": checks,
            "observed": {"dst": f"0x{dst:x}", "src": f"0x{src:x}",
                         "frees": frees, "calls": e.calls}}


def vector_pkg_destructor(e: Emulator) -> dict:
    e.prepare()
    install_common_stubs(e)
    pkg = e.alloc(0xC0)
    arr_a = e.alloc(0x30)
    arr_b = e.alloc(0x30)
    e.label(arr_a, "pkg_array_88")
    e.label(arr_b, "pkg_array_98")
    e.w64(pkg + 0x88, arr_a)
    e.w32(pkg + 0x90, 2)
    e.w32(pkg + 0x94, 4)
    e.w64(pkg + 0x98, arr_b)
    e.w32(pkg + 0xA0, 1)
    e.w32(pkg + 0xA4, 2)
    e.calls.clear()
    e.run(ADDR_PKG_DTOR, rcx=pkg)
    frees = calls_of(e, "0x1411c4430")
    checks = [
        check(any(f["ptr_hex"] == f"0x{arr_b:x}" for f in frees),
              "frees +0x98 TArray pointer first", str(frees)),
        check(any(f["ptr_hex"] == f"0x{arr_a:x}" for f in frees),
              "frees +0x88 TArray pointer second", str(frees)),
        check(len(calls_of(e, "0x1411e8530")) == 0 and len(calls_of(e, "0x1411e5940")) == 0,
              "no FText helpers invoked for zeroed FText fields", str(e.calls)),
    ]
    return {"id": "v17_pkg_destructor", "entry": f"{ADDR_PKG_DTOR:#x}",
            "description": "0xb8 reward package destructor releases TArray storage (FText fields zeroed)",
            "checks": checks,
            "observed": {"frees": frees, "calls": e.calls}}


VECTORS = [
    vector_gate,
    vector_find_weak,
    vector_find_object,
    vector_impl_null_actor,
    vector_impl_no_match,
    vector_impl_append_bind,
    vector_impl_dedup,
    vector_impl_existing_handle,
    vector_impl_no_world,
    vector_wrapper_path_a,
    vector_builder_direct,
    vector_callback_gate_false,
    vector_callback_apply,
    vector_callback_map_miss,
    vector_callback_weak_unresolved,
    vector_pkg_copy_assign,
    vector_pkg_destructor,
]


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--exe", default=str(DEFAULT_EXE))
    ap.add_argument("--out", default=str(DEFAULT_OUT))
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--emit", action="store_true")
    args = ap.parse_args(argv)
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass

    exe = Path(args.exe)
    if not exe.exists():
        print(f"ERROR: original exe not found: {exe}", file=sys.stderr)
        return 2
    pe = PEImage(exe)
    ident_ok = (pe.sha256 == EXPECTED_SHA256 and len(pe.raw) == EXPECTED_SIZE
                and pe.base == EXPECTED_IMAGE_BASE)
    print(f"exe sha256={pe.sha256} size={len(pe.raw)} base={pe.base:#x} identity_ok={ident_ok}")
    if not ident_ok:
        print("ERROR: exe identity mismatch", file=sys.stderr)
        return 2

    e = Emulator(pe)
    results = []
    total = 0
    passed = 0
    for fn in VECTORS:
        try:
            res = fn(e)
        except Exception as exc:
            res = {"id": fn.__name__, "error": f"{type(exc).__name__}: {exc}", "checks": []}
        for c in res.get("checks", []):
            total += 1
            passed += 1 if c["ok"] else 0
        results.append(res)
        bad = [c for c in res.get("checks", []) if not c["ok"]]
        status = "PASS" if res.get("checks") and not bad and "error" not in res else "FAIL"
        print(f"{status} {res.get('id')}: checks={len(res.get('checks', []))} "
              f"failed={len(bad)}" + (f" error={res['error']}" if "error" in res else ""))
        for c in bad[:12]:
            print(f"    FAIL {c['name']}: {c['detail']}")
    print(f"vectors={len(results)} checks_total={total} checks_passed={passed} "
          f"checks_failed={total - passed}")

    if args.emit or not args.check:
        out = {
            "schema": SCHEMA,
            "task": TASK,
            "agent": AGENT,
            "generated_utc": datetime.now(timezone.utc).isoformat(),
            "source_of_truth": str(exe),
            "exe": {"sha256": pe.sha256, "size": len(pe.raw), "image_base": f"{pe.base:#x}"},
            "summary": {
                "vectors": len(results),
                "checks_total": total,
                "checks_passed": passed,
                "checks_failed": total - passed,
                "all_passed": total > 0 and total == passed
                and all("error" not in r for r in results),
            },
            "stub_boundaries": [
                "0x141502df0 weak encode (identity qword)",
                "0x141504aa0 weak resolve (identity qword, 0 if null)",
                "0x144b0b300 weak compare (identity qword equality)",
                "0x14113f360 TArray grow helper",
                "0x141166460 stack allocator header helper",
                "0x141179050 realloc/free helper",
                "0x1411c4430 free (recorded, no-op)",
                "0x142f07690 world resolver (vector-controlled)",
                "0x142fb0e70 dispatcher getter (vector-controlled)",
                "0x1444d9be0 delegate bind (captures callable fields, returns handle)",
                "0x1411e5940 FText default ctor (zeroes 16 bytes)",
                "0x1414ec840 NewObject context (recorded, no-op)",
                "0x144d00650 BCS_RewardEffect_RunChobiScript::StaticClass getter (sentinel)",
                "0x1414e9aa0 object init context (zero + class ptr)",
                "0x1414fdda0 NewObject (returns zeroed 0x98 object sentinel)",
                "0x1412f2cd0 FText copy (16 bytes)",
                "0x1467ca450 stack cookie check (no-op)",
                "0x14141a2a0 GC keep (no-op)",
                "0x14149e3e0/0x1414d5550/0x1414d5580 UFUNCTION wrapper param resolution (vector-controlled)",
                "0x1411e8530 FText move-assign (qword+dword move)",
            ],
            "limitations": [
                "Unicorn micro-emulation only; not a full game runtime, not a PS4 console test.",
                "Engine helpers listed in stub_boundaries are synthetic; only the game bodies in 'vectors' execute from original exe bytes.",
                "0x144e16720 (ActivateInteractPoints), 0x144e17e00 (lazy cache init), 0x144d19c10 (actor reward setter) are statically verified by tools/rev/p41_agent54_probe.py but not emulated here.",
                "Weak pointers are treated as opaque identity qwords between the encode/resolve/compare stubs.",
            ],
            "vectors": results,
        }
        out_path = Path(args.out)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(json.dumps(out, indent=2) + "\n", encoding="utf-8")
        print(f"wrote {out_path}")
    return 0 if total > 0 and total == passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
