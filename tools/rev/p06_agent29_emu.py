#!/usr/bin/env python3
"""p06 agent-29: full-body Unicorn vectors for three BCS functions.

Targets (shipping exe PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe):
  * BCS_SoulSubsystem::MakeInteractPointData        0x144e2ee00
  * BCS_SearchModeSubsystem::RefreshKeyItemDisplays 0x144e1b940
  * BCS_SearchModeSubsystem::HandleInteractPointRewardRejected 0x144e1a480

Every vector executes the complete target function body, including the real
__security_check_cookie at 0x1467ca450 for MIPD/RKID. The GC global byte at
0x1489189c0 (zero-fill in the mapped image) is set from the test fixture so
both the zero and non-zero branch of the GC addref checks execute.

RefreshKeyItemDisplays runs the real Unreal TSet / TSparseArray / TBitArray
code (0x144e20640, 0x144e1d4d0, 0x141278800, 0x141149f80, 0x14113f800,
0x141144e90, 0x141144990, 0x141151160, 0x1411522e0, 0x1411400d0, 0x144d12910);
only leaf memory operations (malloc/realloc/free/memcpy) are fixtures.

Usage:
  python tools/rev/p06_agent29_emu.py --check
  python tools/rev/p06_agent29_emu.py --out analysis/rev/p06_agent29_vectors.json --check
"""

import argparse
import hashlib
import json
import struct
import sys
from pathlib import Path

from unicorn import Uc, UcError, UC_ARCH_X86, UC_MODE_64, UC_PROT_ALL, UC_HOOK_CODE
from unicorn.x86_const import (
    UC_X86_REG_RAX, UC_X86_REG_RBX, UC_X86_REG_RCX, UC_X86_REG_RDX,
    UC_X86_REG_RSI, UC_X86_REG_RDI, UC_X86_REG_RBP, UC_X86_REG_RSP,
    UC_X86_REG_R8, UC_X86_REG_R9, UC_X86_REG_R10, UC_X86_REG_R11,
    UC_X86_REG_R12, UC_X86_REG_R13, UC_X86_REG_R14, UC_X86_REG_R15,
    UC_X86_REG_RIP, UC_X86_REG_EFLAGS,
    UC_X86_REG_XMM0, UC_X86_REG_XMM1, UC_X86_REG_XMM2, UC_X86_REG_XMM3,
    UC_X86_REG_XMM4, UC_X86_REG_XMM5, UC_X86_REG_XMM6, UC_X86_REG_XMM7,
    UC_X86_REG_XMM8, UC_X86_REG_XMM9, UC_X86_REG_XMM10, UC_X86_REG_XMM11,
    UC_X86_REG_XMM12, UC_X86_REG_XMM13, UC_X86_REG_XMM14, UC_X86_REG_XMM15,
)

EXE_SIZE = 151393064
EXE_SHA256 = "9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082"
DEFAULT_EXE = (
    r"C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64"
    r"\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe"
)

STACK_BASE = 0x20000000
STACK_SIZE = 0x800000
SCRATCH_BASE = 0x30000000
SCRATCH_SIZE = 0x800000
STUB_BASE = 0x40000000
STUB_SIZE = 0x10000
SENTINEL = 0x50000000

STUB_ADDREF = STUB_BASE + 0x100
STUB_RELEASE = STUB_BASE + 0x110
STUB_TOGGLE348 = STUB_BASE + 0x120
STUB_VT0 = STUB_BASE + 0x130
STUB_NAMES = {
    STUB_ADDREF: "vtable_addref",
    STUB_RELEASE: "vtable_release",
    STUB_TOGGLE348: "vtable_toggle348",
    STUB_VT0: "vtable_vt0",
}

MAKE_INTERACT = 0x144E2EE00
REFRESH_KEYITEM = 0x144E1B940
REWARD_REJECTED = 0x144E1A480
GC_BYTE = 0x1489189C0
RKID_CLASS_GLOBAL = 0x148B00EF8
SECURITY_COOKIE = 0x1487EEE00

# RIP-relative literal used by MakeInteractPointData (0x144e2f0a1 lea rdx)
MIPD_LITERAL_RDX = 0x14697BA80
# Constants materialised by HIPR delegate binding (0x144e1a5b6/0x144e1a5c9/0x144e1a613)
HIPR_VTABLE_1 = 0x146922B70
HIPR_VTABLE_2 = 0x14756C100
HIPR_CALLBACK = 0x144E1CC10

MASK64 = (1 << 64) - 1
ALL_GPRS = [
    UC_X86_REG_RAX, UC_X86_REG_RBX, UC_X86_REG_RCX, UC_X86_REG_RDX,
    UC_X86_REG_RSI, UC_X86_REG_RDI, UC_X86_REG_RBP, UC_X86_REG_RSP,
    UC_X86_REG_R8, UC_X86_REG_R9, UC_X86_REG_R10, UC_X86_REG_R11,
    UC_X86_REG_R12, UC_X86_REG_R13, UC_X86_REG_R14, UC_X86_REG_R15,
]
ALL_XMMS = [
    UC_X86_REG_XMM0, UC_X86_REG_XMM1, UC_X86_REG_XMM2, UC_X86_REG_XMM3,
    UC_X86_REG_XMM4, UC_X86_REG_XMM5, UC_X86_REG_XMM6, UC_X86_REG_XMM7,
    UC_X86_REG_XMM8, UC_X86_REG_XMM9, UC_X86_REG_XMM10, UC_X86_REG_XMM11,
    UC_X86_REG_XMM12, UC_X86_REG_XMM13, UC_X86_REG_XMM14, UC_X86_REG_XMM15,
]


def hx(v):
    if isinstance(v, bool):
        return v
    if isinstance(v, int):
        return v if v < 0 else "0x%x" % v
    if isinstance(v, (bytes, bytearray)):
        return bytes(v).hex()
    if isinstance(v, (list, tuple)):
        return [hx(x) for x in v]
    if isinstance(v, dict):
        return {k: hx(x) for k, x in v.items()}
    return v


class Emu:
    def __init__(self, exe_path: str):
        import pefile

        self.exe_path = str(exe_path)
        blob = Path(exe_path).read_bytes()
        self.exe_size = len(blob)
        self.exe_sha256 = hashlib.sha256(blob).hexdigest()
        if self.exe_size != EXE_SIZE:
            raise SystemExit("unexpected exe size %d" % self.exe_size)
        if self.exe_sha256 != EXE_SHA256:
            raise SystemExit("unexpected exe sha256 %s" % self.exe_sha256)
        pe = pefile.PE(data=blob, fast_load=True)
        self.base = int(pe.OPTIONAL_HEADER.ImageBase)
        self.image_size = int(pe.OPTIONAL_HEADER.SizeOfImage)
        self.uc = Uc(UC_ARCH_X86, UC_MODE_64)
        self.uc.mem_map(self.base, (self.image_size + 0xFFF) & ~0xFFF, UC_PROT_ALL)
        self.uc.mem_write(self.base, blob[: int(pe.OPTIONAL_HEADER.SizeOfHeaders)])
        for sec in pe.sections:
            raw = blob[int(sec.PointerToRawData): int(sec.PointerToRawData) + int(sec.SizeOfRawData)]
            if raw:
                self.uc.mem_write(self.base + int(sec.VirtualAddress), raw)
        self.uc.mem_map(STACK_BASE, STACK_SIZE, UC_PROT_ALL)
        self.uc.mem_map(SCRATCH_BASE, SCRATCH_SIZE, UC_PROT_ALL)
        self.uc.mem_map(STUB_BASE, STUB_SIZE, UC_PROT_ALL)
        self.uc.mem_write(STUB_BASE, b"\xc3" * STUB_SIZE)
        self.uc.mem_map(SENTINEL, 0x1000, UC_PROT_ALL)
        self.uc.mem_write(SENTINEL, b"\xcc")
        self.heap_ptr = SCRATCH_BASE
        self.stack_used = 0
        self._hooks = {}
        self._recording = False
        self.hook_calls = []
        self.events = []
        self.insn_count = 0
        self._cb = self._on_code
        self.uc.hook_add(UC_HOOK_CODE, self._cb, begin=self.base,
                         end=self.base + self.image_size - 1)
        self.uc.hook_add(UC_HOOK_CODE, self._cb, begin=STUB_BASE,
                         end=STUB_BASE + STUB_SIZE - 1)

    def _on_code(self, uc, address, size, user_data):
        if not self._recording:
            return
        self.insn_count += 1
        if STUB_BASE <= address < STUB_BASE + STUB_SIZE:
            name = STUB_NAMES.get(address)
            if name is None:
                return
            rsp = int(uc.reg_read(UC_X86_REG_RSP))
            rec = {
                "addr": address, "rcx": int(uc.reg_read(UC_X86_REG_RCX)),
                "rdx": int(uc.reg_read(UC_X86_REG_RDX)),
                "r8": int(uc.reg_read(UC_X86_REG_R8)),
                "r9": int(uc.reg_read(UC_X86_REG_R9)),
                "rsp": rsp, "stk_ret": self.u64(rsp),
            }
            self.hook_calls.append(rec)
            self.events.append({"name": name, "rcx": rec["rcx"], "rdx": rec["rdx"],
                                "r8": rec["r8"], "r9": rec["r9"]})
            return
        fn = self._hooks.get(address)
        if fn is None:
            return
        rsp = int(uc.reg_read(UC_X86_REG_RSP))
        rec = {
            "addr": address,
            "rcx": int(uc.reg_read(UC_X86_REG_RCX)),
            "rdx": int(uc.reg_read(UC_X86_REG_RDX)),
            "r8": int(uc.reg_read(UC_X86_REG_R8)),
            "r9": int(uc.reg_read(UC_X86_REG_R9)),
            "rsp": rsp,
            "stk_ret": self.u64(rsp),
            "stk_28": self.u64(rsp + 0x28),
            "stk_30": self.u64(rsp + 0x30),
        }
        self.hook_calls.append(rec)
        rv = fn(self, address, rec)
        if rv is None:
            rv = 0
        uc.reg_write(UC_X86_REG_RAX, int(rv) & MASK64)
        uc.reg_write(UC_X86_REG_RSP, rsp + 8)
        uc.reg_write(UC_X86_REG_RIP, rec["stk_ret"])

    # --- memory helpers -----------------------------------------------------
    def alloc(self, size: int, align: int = 16) -> int:
        if size <= 0:
            size = 8
        p = (self.heap_ptr + align - 1) & ~(align - 1)
        self.uc.mem_write(p, b"\0" * size)
        self.heap_ptr = p + size
        if self.heap_ptr >= SCRATCH_BASE + SCRATCH_SIZE - 0x1000:
            raise RuntimeError("scratch heap exhausted")
        return p

    def read(self, addr: int, n: int) -> bytes:
        return bytes(self.uc.mem_read(addr, n))

    def write(self, addr: int, data: bytes):
        self.uc.mem_write(addr, data)

    def u8(self, addr: int) -> int:
        return self.read(addr, 1)[0]

    def w8(self, addr: int, v: int):
        self.write(addr, bytes([v & 0xFF]))

    def u16(self, addr: int) -> int:
        return struct.unpack("<H", self.read(addr, 2))[0]

    def w16(self, addr: int, v: int):
        self.write(addr, struct.pack("<H", v & 0xFFFF))

    def u32(self, addr: int) -> int:
        return struct.unpack("<I", self.read(addr, 4))[0]

    def i32(self, addr: int) -> int:
        return struct.unpack("<i", self.read(addr, 4))[0]

    def w32(self, addr: int, v: int):
        self.write(addr, struct.pack("<I", v & 0xFFFFFFFF))

    def u64(self, addr: int) -> int:
        return struct.unpack("<Q", self.read(addr, 8))[0]

    def w64(self, addr: int, v: int):
        self.write(addr, struct.pack("<Q", v & MASK64))

    def make_vtable(self) -> int:
        vt = self.alloc(0x360)
        self.w64(vt + 0x00, STUB_VT0)
        self.w64(vt + 0x08, STUB_ADDREF)
        self.w64(vt + 0x10, STUB_RELEASE)
        self.w64(vt + 0x348, STUB_TOGGLE348)
        return vt

    def make_obj(self, size: int = 0x400) -> int:
        obj = self.alloc(size)
        self.w64(obj, self.make_vtable())
        return obj

    # --- execution ----------------------------------------------------------
    def call(self, va: int, rcx=0, rdx=0, r8=0, r9=0, hooks=None, max_insns=2_000_000):
        self._hooks = hooks or {}
        self.hook_calls = []
        self.events = []
        self.insn_count = 0
        uc = self.uc
        self.stack_used += 0x10000
        rsp = STACK_BASE + STACK_SIZE - self.stack_used - 8
        if rsp <= STACK_BASE + 0x1000:
            raise RuntimeError("stack slots exhausted")
        uc.mem_write(rsp - 0x2000, b"\0" * 0x4000)
        self.w64(rsp, SENTINEL)
        for r in ALL_GPRS:
            uc.reg_write(r, 0)
        for r in ALL_XMMS:
            uc.reg_write(r, 0)
        uc.reg_write(UC_X86_REG_EFLAGS, 0x202)
        uc.reg_write(UC_X86_REG_RSP, rsp)
        uc.reg_write(UC_X86_REG_RCX, rcx & MASK64)
        uc.reg_write(UC_X86_REG_RDX, rdx & MASK64)
        uc.reg_write(UC_X86_REG_R8, r8 & MASK64)
        uc.reg_write(UC_X86_REG_R9, r9 & MASK64)
        error = None
        self._recording = True
        try:
            uc.emu_start(va, SENTINEL, count=max_insns)
        except UcError as exc:
            error = str(exc)
        finally:
            self._recording = False
        rip = int(uc.reg_read(UC_X86_REG_RIP))
        return {
            "ok": error is None and rip == SENTINEL,
            "error": error,
            "final_rip": rip,
            "rax": int(uc.reg_read(UC_X86_REG_RAX)),
            "rsp": int(uc.reg_read(UC_X86_REG_RSP)),
            "insns_executed": self.insn_count,
            "hook_calls": list(self.hook_calls),
            "events": list(self.events),
        }


class Vector:
    def __init__(self, vid, group, fn_va, fn_name, desc, hooks_desc):
        self.id = vid
        self.group = group
        self.fn_va = fn_va
        self.fn_name = fn_name
        self.desc = desc
        self.hooks_desc = hooks_desc
        self.checks = []
        self.run = None
        self.extra = {}

    def check(self, name, actual, expected):
        ok = actual == expected
        self.checks.append({"name": name, "ok": bool(ok),
                            "actual": hx(actual), "expected": hx(expected)})
        return ok

    def attach(self, run):
        self.run = run
        self.check("emulation_completed", run["ok"], True)
        if not run["ok"]:
            self.check("emulation_error", run["error"], None)
            self.check("final_rip", run["final_rip"], SENTINEL)
        return run

    def calls(self, addr):
        return [c for c in self.run["hook_calls"] if c["addr"] == addr]

    def events_named(self, name):
        return [ev for ev in self.run["events"] if ev["name"] == name]

    def to_dict(self):
        counts = {}
        for c in self.run["hook_calls"]:
            k = "0x%x" % c["addr"]
            counts[k] = counts.get(k, 0) + 1
        passed = all(c["ok"] for c in self.checks)
        return {
            "id": self.id,
            "group": self.group,
            "function_name": self.fn_name,
            "function_va": "0x%x" % self.fn_va,
            "description": self.desc,
            "intercepted_calls": self.hooks_desc,
            "expected": hx(self.extra.get("expected", {})),
            "actual": hx(self.extra.get("actual", {})),
            "checks": self.checks,
            "passed": passed,
            "insns_executed": self.run["insns_executed"] if self.run else 0,
            "final_rax": "0x%x" % (self.run["rax"] & MASK64) if self.run else None,
            "hook_call_counts": counts,
            "hook_calls": hx(self.run["hook_calls"]) if self.run else [],
            "events": hx(self.run["events"]) if self.run else [],
        }


# ---------------------------------------------------------------------------
# Shared fixture helpers
# ---------------------------------------------------------------------------
def tarray_bytes(e: Emu, ptrs):
    if not ptrs:
        return 0, 0, 0
    buf = e.alloc(8 * len(ptrs))
    for i, p in enumerate(ptrs):
        e.w64(buf + 8 * i, p)
    return buf, len(ptrs), len(ptrs)


def make_grow_hook(st):
    """TArray::Grow (0x14113f360) fixture: rdx=TArray*, r8=&capacity, ecx=id."""
    def h(emu, addr, c):
        arr = c["rdx"]
        cap_slot = c["r8"]
        old_count = emu.u32(arr + 8)
        old_ptr = emu.u64(arr)
        cap = st.get("grow_cap", 4)
        buf = emu.alloc(8 * cap)
        if old_ptr and old_count:
            emu.write(buf, emu.read(old_ptr, 8 * min(old_count, cap)))
        emu.w64(arr, buf)
        emu.w32(cap_slot, cap)
        st.setdefault("grow_calls", []).append(
            {"arr": arr, "id": c["rcx"], "old_count": old_count, "cap": cap, "buf": buf})
        return old_count
    return h


def make_low_level_hooks(st):
    """Leaf memory fixtures so real Unreal containers can execute."""
    slot_sizes = st.setdefault("slot_sizes", {})

    def h_quantize(emu, addr, c):
        # 0x1411cfb60 = FMemory::QuantizeSize(Size=rcx, Alignment=rdx):
        # returns the allocator's quantized BYTE COUNT (not a pointer).
        # The null-GMalloc fallback path returns Size unchanged.
        size = c["rcx"]
        st.setdefault("quantize_calls", []).append({"size": size})
        return size

    def h_realloc(emu, addr, c):
        # 0x1411790a0(&ptr_slot, old_count, new_count, elem_size)
        slot = c["rcx"]
        old = emu.u64(slot)
        old_bytes = slot_sizes.get(slot, 0)
        new_count = c["r8"] & 0xFFFFFFFF
        elem = c["r9"] & 0xFFFFFFFF
        new_bytes = new_count * elem
        newp = emu.alloc(new_bytes) if new_bytes else 0
        if old and newp and old_bytes:
            n = min(old_bytes, new_bytes)
            if n:
                emu.write(newp, emu.read(old, n))
        emu.w64(slot, newp)
        slot_sizes[slot] = new_bytes
        st.setdefault("realloc_calls", []).append(
            {"slot": slot, "old": old, "old_bytes": old_bytes,
             "new_count": new_count, "elem": elem, "new": newp})
        return newp

    def h_free(emu, addr, c):
        st.setdefault("free_calls", []).append({"ptr": c["rcx"]})
        return 0

    def h_memcpy(emu, addr, c):
        dst, src, n = c["rcx"], c["rdx"], c["r8"] & 0xFFFFFFFF
        if n:
            emu.write(dst, emu.read(src, n))
        return dst

    return {
        0x1411CFB60: h_quantize,
        0x1411790A0: h_realloc,
        0x1411C4430: h_free,
        0x1467D653B: h_memcpy,
        0x1467D6535: h_memcpy,
    }

# ---------------------------------------------------------------------------
# MakeInteractPointData 0x144e2ee00 full body
# ---------------------------------------------------------------------------
H_INIT_WEAK = 0x1411E5940
H_SELECT_CHECK = 0x141205D30
H_REQUIRED_COIN = 0x144E2D9E0
H_ENSURE_LIT = 0x1414EC840
H_CDO = 0x144D00740
H_FACTORY_STRUCT = 0x1414E9AA0
H_NEW_OBJECT = 0x1414FDDA0
H_GC_ADDREF = 0x14141A2A0


def group_make_interact_point_data(e: Emu, out: list):
    GROUP = "soul_MakeInteractPointData"
    FN = "BCS_SoulSubsystem::MakeInteractPointData impl (0x144e2ee00)"

    def mk(vid, desc, *, src_nonnull, select=True, coin=350, release=False,
           gc=False, same_ptr=False, grow_cap=4, soul_id=0x1122334455667788):
        soul = e.alloc(0x100)
        init_obj = e.make_obj()
        outbuf = e.alloc(0x100)
        e.write(outbuf, b"\xaa" * 0x100)
        cdo = e.make_obj()
        new_obj = e.make_obj()
        release_vtable = e.make_vtable() if release else 0
        st = {"init_obj": init_obj, "select": 1 if select else 0, "coin": coin,
              "grow_cap": grow_cap, "release_vtable": release_vtable,
              "factory_rcx": 0}
        src = 0
        fields = {}
        if src_nonnull:
            src = e.alloc(0x120)
            if same_ptr:
                a = b = c = d = f = g = init_obj
            else:
                a, b, c, d, f, g = [e.make_obj() for _ in range(6)]
            fields = {
                "a": (a, 0x101), "b": (b, 0x202), "c": (c, 0x303),
                "d": (d, 0x404), "f": (f, 0x505), "g": (g, 0x606),
            }
            e.w64(src + 0x34, soul_id)
            e.w64(src + 0x40, a); e.w32(src + 0x48, 0x101)
            e.w64(src + 0x50, b); e.w32(src + 0x58, 0x202)
            e.w64(src + 0x60, c); e.w32(src + 0x68, 0x303)
            e.w64(src + 0x70, g); e.w32(src + 0x78, 0x606)
            e.w64(src + 0x80, d); e.w32(src + 0x88, 0x404)
            e.w64(src + 0x90, f); e.w32(src + 0x98, 0x505)

        def h_init(emu, addr, c):
            slot = c["rcx"]
            emu.w64(slot, init_obj)
            emu.events.append({"name": "init_addref", "slot": slot, "obj": init_obj})
            emu.w32(slot + 8, 0)
            return 0

        def h_select(emu, addr, c):
            return st["select"]

        def h_coin(emu, addr, c):
            return st["coin"]

        def h_factory(emu, addr, c):
            p = c["rcx"]
            st["factory_rcx"] = p
            emu.write(p, b"\0" * 0x70)
            emu.w64(p, c["rdx"])
            emu.w64(p + 8, 0x7777)
            if release_vtable:
                emu.w64(p + 0x40, 1)
                emu.w64(p + 0x50, release_vtable)
                emu.w64(p + 0x68, 0)
            return 0

        def h_newobj(emu, addr, c):
            st["struct_plus8_at_newobj"] = emu.u64(c["rcx"] + 8)
            return new_obj

        def h_gc(emu, addr, c):
            return 0

        hooks = {
            H_INIT_WEAK: h_init,
            H_SELECT_CHECK: h_select,
            H_REQUIRED_COIN: h_coin,
            H_ENSURE_LIT: lambda emu, addr, c: 0,
            H_CDO: lambda emu, addr, c, _cdo=cdo: _cdo,
            H_FACTORY_STRUCT: h_factory,
            H_NEW_OBJECT: h_newobj,
            0x14113F360: make_grow_hook(st),
            H_GC_ADDREF: h_gc,
        }
        e.w8(GC_BYTE, 1 if gc else 0)
        try:
            r = e.call(MAKE_INTERACT, rcx=soul, rdx=outbuf, r8=src, hooks=hooks)
        finally:
            e.w8(GC_BYTE, 0)
        v = Vector(
            vid, GROUP, MAKE_INTERACT, FN, desc,
            [
                "0x1411e5940 (weak/strong ptr init) fixture: sets each out slot to init_obj, records init_addref, sets dword+8=0",
                "0x141205d30 (field predicate) fixture -> %d" % st["select"],
                "0x144e2d9e0 (RequiredCoin) fixture -> %d" % coin,
                "0x1414ec840 (debug/ensure helper) fixture -> 0",
                "0x144d00740 (CDO getter) fixture -> cdo object",
                "0x1414e9aa0 (factory arg init) fixture: writes cdo at +0, factory id 0x7777 at +8, zeros +0x10..+0x6f%s" % (", sets +0x40=1 and +0x50=release_vtable" if release else ""),
                "0x1414fdda0 (NewObject) fixture -> new_obj",
                "0x14113f360 (TArray grow) fixture: honours grow_cap and returns old count",
                "0x1467ca450 (__security_check_cookie) is NOT hooked; the real exe code executes",
                "virtual AddRef (+8) / Release (+0x10) calls land on ret stubs and are recorded as events",
            ],
        )
        v.attach(r)
        v.check("ret_out", r["rax"], outbuf)
        init_calls = v.calls(H_INIT_WEAK)
        v.check("init_call_count", len(init_calls), 8)
        v.check("init_slot_args",
                [c["rcx"] for c in init_calls],
                [outbuf + 0x10 * i for i in range(8)])
        v.check("out_word_80", e.u16(outbuf + 0x80), 0x0100)
        # The target writes a 16-bit 0x0100 at +0x80 (0x144e2ee7d and again at
        # 0x144e2f08d) and never touches +0x82..+0x87 or +0xb4..end; the 0xaa
        # pre-fill must survive there.
        v.check("out_82_87_untouched", e.read(outbuf + 0x82, 6), b"\xaa" * 6)
        v.check("out_b4_end_untouched", e.read(outbuf + 0xB4, 0x4C), b"\xaa" * 0x4C)
        init_addrefs = v.events_named("init_addref")
        v.check("init_addref_events", len(init_addrefs), 8)

        if not src_nonnull:
            v.check("out_ptrs_init", [e.u64(outbuf + 0x10 * i) for i in range(8)], [init_obj] * 8)
            v.check("out_ids_zero", [e.u32(outbuf + 0x10 * i + 8) for i in range(8)], [0] * 8)
            v.check("out_88_zeros",
                    [e.u64(outbuf + 0x88), e.u64(outbuf + 0x90), e.u64(outbuf + 0x98),
                     e.u64(outbuf + 0xa0), e.u64(outbuf + 0xa8), e.u32(outbuf + 0xb0)],
                    [0, 0, 0, 0, 0, 0])
            for h in (H_SELECT_CHECK, H_REQUIRED_COIN, H_ENSURE_LIT, H_CDO,
                      H_FACTORY_STRUCT, H_NEW_OBJECT, H_GC_ADDREF):
                v.check("no_call_0x%x" % h, len(v.calls(h)), 0)
            v.check("no_vtable_addref", len(v.events_named("vtable_addref")), 0)
            v.check("no_vtable_release", len(v.events_named("vtable_release")), 0)
            v.check("insns_reasonable", 40 <= r["insns_executed"] <= 120, True)
        else:
            exp_slot6 = fields["b"] if select else fields["g"]
            exp_ptrs = [fields["a"][0], fields["b"][0], fields["c"][0], fields["d"][0],
                        fields["f"][0], fields["a"][0], exp_slot6[0], fields["c"][0]]
            exp_ids = [fields["a"][1], fields["b"][1], fields["c"][1], fields["d"][1],
                       fields["f"][1], fields["a"][1], exp_slot6[1], fields["c"][1]]
            v.check("out_ptrs", [e.u64(outbuf + 0x10 * i) for i in range(8)], exp_ptrs)
            v.check("out_ids", [e.u32(outbuf + 0x10 * i + 8) for i in range(8)], exp_ids)
            v.check("slot5_duplicates_src40",
                    [e.u64(outbuf + 0x50), e.u32(outbuf + 0x58)],
                    [fields["a"][0], fields["a"][1]])
            sel = v.calls(H_SELECT_CHECK)
            v.check("select_call_count", len(sel), 1)
            if sel:
                v.check("select_call_arg", sel[0]["rcx"], src + 0x70)
            coin_calls = v.calls(H_REQUIRED_COIN)
            v.check("coin_call_count", len(coin_calls), 1)
            if coin_calls:
                v.check("coin_args", [coin_calls[0]["rcx"], coin_calls[0]["rdx"]], [soul, src])
            v.check("out_a8_coin", e.u32(outbuf + 0xa8), coin)
            v.check("out_ac_soulid", e.u64(outbuf + 0xac), soul_id)
            # qword SoulID at +0xac overlaps the dword zeroed at +0xb0
            # (0x144e2eea9), so out+0xb0 ends as the high dword of SoulID.
            v.check("out_b0_high_soulid_dword", e.u32(outbuf + 0xb0),
                    (soul_id >> 32) & 0xFFFFFFFF)
            ens = v.calls(H_ENSURE_LIT)
            v.check("ensure_call_count", len(ens), 1)
            if ens:
                v.check("ensure_args", [ens[0]["rcx"], ens[0]["rdx"]], [soul, MIPD_LITERAL_RDX])
            cdo_calls = v.calls(H_CDO)
            v.check("cdo_call_count", len(cdo_calls), 1)
            if cdo_calls:
                v.check("cdo_arg", cdo_calls[0]["rcx"], 0)
            fac = v.calls(H_FACTORY_STRUCT)
            v.check("factory_call_count", len(fac), 1)
            if fac:
                v.check("factory_arg_cdo", fac[0]["rdx"], cdo)
                v.check("factory_struct_cdo_field", e.u64(fac[0]["rcx"]), cdo)
                v.check("factory_struct_soul_field_at_newobj", st.get("struct_plus8_at_newobj"), soul)
            newc = v.calls(H_NEW_OBJECT)
            v.check("newobj_call_count", len(newc), 1)
            if newc and fac:
                v.check("newobj_arg_struct", newc[0]["rcx"], fac[0]["rcx"])
            v.check("newobj_soulid_field", e.u64(new_obj + 0x60), soul_id)
            grow = v.calls(0x14113F360)
            v.check("grow_call_count", len(grow), 1)
            if grow:
                v.check("grow_args", [grow[0]["rcx"], grow[0]["rdx"], grow[0]["r8"]],
                        [0x808, outbuf + 0x88, outbuf + 0x94])
            arr_ptr, arr_cnt, arr_cap = e.u64(outbuf + 0x88), e.u32(outbuf + 0x90), e.u32(outbuf + 0x94)
            v.check("array_count", arr_cnt, 1)
            v.check("array_cap", arr_cap, grow_cap)
            v.check("array_element", e.u64(arr_ptr) if arr_ptr else 0, new_obj)
            gc_calls = v.calls(H_GC_ADDREF)
            v.check("gc_addref_count", len(gc_calls), 2 if gc else 0)
            if gc:
                v.check("gc_addref_args", [c["rcx"] for c in gc_calls], [new_obj, new_obj])
            addrefs = [ev["rcx"] for ev in v.events_named("vtable_addref")]
            releases_all = [ev["rcx"] for ev in v.events_named("vtable_release")]
            releases = [rcx for rcx in releases_all if rcx == init_obj]
            if same_ptr:
                v.check("no_vtable_addref", addrefs, [])
                v.check("no_vtable_release", releases_all, [])
            else:
                v.check("vtable_addref_objs", addrefs, exp_ptrs)
                v.check("vtable_release_init_objs", releases, [init_obj] * 8)
            struct_rels = [ev for ev in v.events_named("vtable_release")
                           if fac and ev["rcx"] == fac[0]["rcx"] + 0x50]
            if release:
                v.check("factory_struct_release_count", len(struct_rels), 1)
            else:
                v.check("factory_struct_release_count", len(struct_rels), 0)
            v.check("insns_reasonable", 100 <= r["insns_executed"] <= 400, True)
        v.extra["expected"] = {
            "src_nonnull": src_nonnull, "select": select, "gc": gc, "coin": coin,
            "out_ptr_slots": 8, "ret": "out",
        }
        v.extra["actual"] = {
            "insns": r["insns_executed"], "hook_calls": len(r["hook_calls"]),
            "events": len(r["events"]), "array_count": e.u32(outbuf + 0x90),
        }
        out.append(v)

    mk("MIPD_1_src_null_initializes_out_only",
       "r8 (src) == 0: the full prologue still runs (8x 0x1411e5940 slot init, word+0x80=0x100, TArray/counters zeroed), then returns out; no selection/coin/reward-object calls and the real cookie check passes.",
       src_nonnull=False)
    mk("MIPD_2_select_true_copies_src50_to_slot6",
       "src non-null, 0x141205d30(src+0x70) returns 1 -> r14=0, so out+0x60/+0x68 copy src+0x50/+0x58. All 8 slots copy ids/pointers with vtable AddRef(new)+Release(init_obj). out+0x50 duplicates src+0x40 (confirmed); coin=350; SoulID written unaligned at out+0xac; new reward object appended to out+0x88 TArray with count=1/cap=4 and [obj+0x60]=SoulID.",
       src_nonnull=True, select=True, coin=350, gc=False)
    mk("MIPD_3_select_false_uses_src70_for_slot6",
       "src non-null, 0x141205d30(src+0x70) returns 0 -> r14=0x20, so out+0x60/+0x68 copy src+0x70/+0x78; out+0x50 still duplicates src+0x40. AddRef order follows slot order.",
       src_nonnull=True, select=False, coin=0, gc=False)
    mk("MIPD_4_same_src_ptrs_skip_refcount",
       "All five source pointers equal the init_obj returned by the 0x1411e5940 fixture, so every pointer compare hits the je short-circuit: zero vtable AddRef/Release events, but ids, coin, SoulID, reward object append and cookie still execute.",
       src_nonnull=True, select=True, coin=42, gc=False, same_ptr=True)
    mk("MIPD_5_gc_off_reward_append",
       "GC byte 0x1489189c0 == 0: both post-[obj+0x60] and post-append checks skip 0x14141a2a0 (0 GC calls); reward object still appended via grow fixture.",
       src_nonnull=True, select=True, coin=999999, gc=False)
    mk("MIPD_6_gc_on_reward_append",
       "GC byte 0x1489189c0 == 1: 0x14141a2a0 is called twice with rcx=new_obj, once after writing [new_obj+0x60]=SoulID and once after storing it into the TArray.",
       src_nonnull=True, select=True, coin=1, gc=True)
    mk("MIPD_7_factory_struct_release_and_gc",
       "Factory struct fixture sets +0x40=1 and +0x50=fake vtable, so the 0x144e2f0de..0x144e2f103 cleanup calls vtable+0x10 on struct+0x50 (one vtable_release event) in addition to the 8 init_obj releases; GC flag on -> 2 addref calls.",
       src_nonnull=True, select=True, coin=777, gc=True, release=True)


# ---------------------------------------------------------------------------
# HandleInteractPointRewardRejected 0x144e1a480 full body
# ---------------------------------------------------------------------------
H_WEAK_GET = 0x141504AA0
H_WEAK_INIT = 0x141502DF0
H_WEAK_CMP = 0x144B0B300
H_HIPR_OUTER = 0x142F07690
H_HIPR_DISPATCH = 0x142FB0E70
H_HIPR_ALLOC28 = 0x141166460
H_HIPR_GETID = 0x141168230
H_HIPR_BIND = 0x1444D9BE0
H_HIPR_RELEASE_TEMP = 0x141179050


def group_handle_interact_point_reward_rejected(e: Emu, out: list):
    GROUP = "searchmode_HandleInteractPointRewardRejected"
    FN = "BCS_SearchModeSubsystem::HandleInteractPointRewardRejected impl (0x144e1a480)"

    def mk(vid, desc, *, gc=False, preexisting=None, outer=0, delegate_id=0x1234,
           delegate_handle=0x55AA, delegate_temp=False, delegate_temp_count=1,
           expect_match=True, preset_100=0, obj_null=False, alloc_null=False):
        obj = e.make_obj()
        this = e.alloc(0x280)
        # Two weak entries (0xc stride each): the first resolves to null, the
        # second resolves to obj. Exercises the real 0x144e19ad0 scan stride
        # and count (this+0xe0 / this+0xe8) before HandleInteractPointRewardRejected
        # continues.
        rejected_block = e.alloc(0x18)
        rejected_skip = rejected_block
        rejected_buf = rejected_block + 0xC
        e.w32(rejected_skip, 0xAAAA0001)
        e.w32(rejected_skip + 4, 0x2)
        e.w32(rejected_buf, 0x1111)
        e.w32(rejected_buf + 4, 0x2222)
        e.w64(this + 0xE0, rejected_block)
        e.w32(this + 0xE8, 2)
        weak_map = {rejected_skip: 0, rejected_buf: obj if expect_match else 0}
        slot_sizes = {}
        st = {
            "outer": outer, "dispatcher": e.make_obj(), "delegate_id": delegate_id,
            "delegate_handle": delegate_handle, "grow_cap": 4, "slot_sizes": slot_sizes,
            "delegate_temp": delegate_temp, "delegate_temp_count": delegate_temp_count,
            "handle_map": {},
            "weak_handle": 0x00000001000000AA, "alloc_null": alloc_null,
            "rejected_skip": rejected_skip, "rejected_buf": rejected_buf,
        }
        temp_obj = e.make_obj() if delegate_temp else 0
        st["handle_map"] = {obj: 0x00000002000000BB, this: 0x00000003000000CC}
        if preexisting is not None:
            buf = e.alloc(8 * max(1, len(preexisting)))
            for i, h in enumerate(preexisting):
                e.w64(buf + 8 * i, h)
            e.w64(this + 0xF0, buf)
            e.w32(this + 0xF8, len(preexisting))
            e.w32(this + 0xFC, max(len(preexisting), 4))
        e.w64(this + 0x100, preset_100)

        def h_weak_get(emu, addr, c):
            return weak_map.get(c["rcx"], 0)

        def h_gc(emu, addr, c):
            return 0

        def h_weak_init(emu, addr, c):
            dest, srcslot = c["rcx"], c["rdx"]
            src_obj = emu.u64(srcslot)
            if src_obj in st["handle_map"]:
                h = st["handle_map"][src_obj]
            elif src_obj == this:
                h = st["handle_map"][this]
            else:
                h = st["weak_handle"] if src_obj else 0
            emu.w64(dest, h)
            st.setdefault("weak_init", []).append({"dest": dest, "src_obj": src_obj, "handle": h})
            return 0

        def h_cmp(emu, addr, c):
            return 1 if emu.u64(c["rcx"]) == emu.u64(c["rdx"]) else 0

        def h_outer(emu, addr, c):
            return st["outer"]

        def h_dispatch(emu, addr, c):
            return st["dispatcher"]

        def h_alloc28(emu, addr, c):
            if st["alloc_null"]:
                st["delegate_block"] = 0
                return 0
            p = emu.alloc(0x28)
            st["delegate_block"] = p
            return p

        def h_getid(emu, addr, c):
            return st["delegate_id"]

        def h_bind(emu, addr, c):
            r8 = c["r8"]
            st["bind_r8"] = r8
            if delegate_temp:
                emu.w64(r8, temp_obj)
                emu.w32(r8 + 8, delegate_temp_count)
            else:
                emu.w64(r8, 0)
                emu.w32(r8 + 8, 0)
            holder = emu.alloc(8)
            emu.w64(holder, st["delegate_handle"])
            return holder

        hooks = {
            H_WEAK_GET: h_weak_get,
            H_GC_ADDREF: h_gc,
            H_WEAK_INIT: h_weak_init,
            H_WEAK_CMP: h_cmp,
            0x14113F360: make_grow_hook(st),
            H_HIPR_OUTER: h_outer,
            H_HIPR_DISPATCH: h_dispatch,
            H_HIPR_ALLOC28: h_alloc28,
            H_HIPR_GETID: h_getid,
            H_HIPR_BIND: h_bind,
            H_HIPR_RELEASE_TEMP: lambda emu, addr, c: 0,
            0x1411C4430: lambda emu, addr, c: 0,
        }
        e.w8(GC_BYTE, 1 if gc else 0)
        try:
            r = e.call(REWARD_REJECTED, rcx=this, rdx=0 if obj_null else obj, hooks=hooks)
        finally:
            e.w8(GC_BYTE, 0)
        v = Vector(
            vid, GROUP, REWARD_REJECTED, FN, desc,
            [
                "0x144e19ad0 (find rejected entry in this+0xe0, count this+0xe8, 0xc stride) runs REAL code; it calls 0x141504aa0(entry) which is a fixture: entry0 (rejected_skip) -> 0, entry1 (rejected_buf) -> %s" % ("obj" if expect_match else "null"),
                "0x1489189c0 GC byte set to %d by vector" % (1 if gc else 0),
                "0x14141a2a0 (GC addref) fixture records calls",
                "0x141502df0 (weak handle init) fixture writes handle_map[object]",
                "0x144b0b300 (weak handle equality) fixture compares qword [elem] vs qword [handle]",
                "0x14113f360 (TArray grow/add) fixture honours grow_cap and returns old count",
                "0x142f07690 (outer getter) fixture -> %d; 0x142fb0e70 -> dispatcher object" % outer,
                "0x141166460 (0x28-byte allocate) fixture returns zeroed block%s; 0x141168230 -> 0x%x; 0x1444d9be0 -> pointer to handle 0x%x" % (" or null (alloc_null)" if alloc_null else "", delegate_id, delegate_handle),
                "virtual slot-0 call on delegate temp / vtable calls land on ret stubs",
            ],
        )
        v.attach(r)
        if obj_null:
            v.check("no_hook_calls", len(r["hook_calls"]), 0)
            v.check("insns_early_return", r["insns_executed"] <= 6, True)
            v.check("this_100_unchanged", e.u64(this + 0x100), preset_100)
            v.extra["expected"] = {"obj_null": True}
            v.extra["actual"] = {"insns": r["insns_executed"], "hook_calls": 0}
            out.append(v)
            return
        if not expect_match:
            wg = v.calls(H_WEAK_GET)
            v.check("weak_get_scan_sequence", [c["rcx"] for c in wg],
                    [rejected_skip, rejected_buf])
            v.check("only_weak_get_called", [c["addr"] for c in r["hook_calls"]],
                    [H_WEAK_GET, H_WEAK_GET])
            v.check("weak_get_query_ptr", [c["rdx"] for c in wg], [obj, obj])
            v.check("this_100_unchanged", e.u64(this + 0x100), preset_100)
            v.check("this_f0_untouched", [e.u64(this + 0xF0), e.u32(this + 0xF8)], [0, 0])
            v.check("insns_early_exit", 15 <= r["insns_executed"] <= 80, True)
            v.extra["expected"] = {"expect_match": False, "gc": gc, "outer": outer}
            v.extra["actual"] = {"insns": r["insns_executed"], "hook_calls": len(r["hook_calls"])}
            out.append(v)
            return

        weak_get = v.calls(H_WEAK_GET)
        v.check("weak_get_scan_sequence", [c["rcx"] for c in weak_get],
                [rejected_skip, rejected_buf])
        v.check("weak_get_query_ptr", [c["rdx"] for c in weak_get], [obj, obj])
        gc_calls = v.calls(H_GC_ADDREF)
        v.check("gc_addref_obj_prefix", [c["rcx"] for c in gc_calls[:2]],
                [obj, obj] if gc else [])

        weak_init = v.calls(H_WEAK_INIT)
        wi_events = st.get("weak_init", [])
        block = st.get("delegate_block", 0)
        do_bind = bool(outer and not preset_100)
        do_block = bool(do_bind and not alloc_null)
        v.check("weak_init_calls", len(wi_events), 1 + (1 if do_block else 0))
        if wi_events:
            v.check("weak_init_obj0", [wi_events[0]["src_obj"], wi_events[0]["handle"]],
                    [obj, st["handle_map"][obj]])
        if weak_init:
            v.check("weak_init_obj0_args",
                    [weak_init[0]["rcx"], weak_init[0]["rdx"]],
                    [weak_init[0]["rsp"] + 0x70, weak_init[0]["rsp"] + 0x78])
            if do_block:
                v.check("weak_init_this_args",
                        [weak_init[1]["rcx"], weak_init[1]["rdx"]],
                        [block + 0x18, weak_init[1]["rsp"] + 0x70])
        if do_block and len(wi_events) > 1:
            v.check("weak_init_this_entry",
                    [wi_events[1]["src_obj"], wi_events[1]["handle"], wi_events[1]["dest"]],
                    [this, st["handle_map"][this], block + 0x18])

        cmp_calls = v.calls(H_WEAK_CMP)
        grow_calls = v.calls(0x14113F360)
        handle = st["handle_map"][obj]
        pre = list(preexisting) if preexisting is not None else None
        if pre is None:
            v.check("grow_call_count", len(grow_calls), 1)
            if grow_calls:
                v.check("grow_args", [grow_calls[0]["rcx"], grow_calls[0]["rdx"], grow_calls[0]["r8"]],
                        [0x408, this + 0xF0, this + 0xFC])
            v.check("array_after", [e.u32(this + 0xF8), e.u32(this + 0xFC)], [1, 4])
            arr = e.u64(this + 0xF0)
            v.check("array_elem0", e.u64(arr) if arr else 0, handle)
            v.check("cmp_calls", len(cmp_calls), 0)
        else:
            buf = e.u64(this + 0xF0)
            dup_idx = pre.index(handle) if handle in pre else None
            exp_cmp = (dup_idx + 1) if dup_idx is not None else len(pre)
            v.check("cmp_call_count", len(cmp_calls), exp_cmp)
            if cmp_calls:
                base_rsp = cmp_calls[0]["rsp"]
                v.check("cmp_call_args", [(c["rcx"], c["rdx"]) for c in cmp_calls],
                        [(buf + 8 * i, base_rsp + 0x70) for i in range(len(cmp_calls))])
            if dup_idx is not None:
                v.check("no_grow_on_duplicate", len(grow_calls), 0)
                v.check("array_count_cap_unchanged",
                        [e.u32(this + 0xF8), e.u32(this + 0xFC)],
                        [len(pre), max(len(pre), 4)])
                v.check("array_values_unchanged",
                        [e.u64(buf + 8 * i) for i in range(len(pre))], pre)
            else:
                v.check("no_grow_when_capacity_available", len(grow_calls), 0)
                v.check("array_count_incremented", e.u32(this + 0xF8), len(pre) + 1)
                v.check("array_appended_at_count",
                        e.u64(buf + 8 * len(pre)), handle)

        exp_gc = ([obj, obj] if gc else []) + ([this, this] if (gc and do_block) else [])
        v.check("gc_addref_sequence", [c["rcx"] for c in gc_calls], exp_gc)

        if not do_bind:
            if not outer:
                v.check("outer_skips_delegate",
                        [len(v.calls(H_HIPR_OUTER)), e.u64(this + 0x100)],
                        [1, preset_100])
                v.check("no_alloc28", len(v.calls(H_HIPR_ALLOC28)), 0)
            else:
                v.check("existing_delegate_skips_outer",
                        [len(v.calls(H_HIPR_OUTER)), len(v.calls(H_HIPR_ALLOC28)),
                         e.u64(this + 0x100)],
                        [0, 0, preset_100])
        else:
            v.check("outer_call", v.calls(H_HIPR_OUTER)[0]["rcx"]
                    if v.calls(H_HIPR_OUTER) else 0, this)
            v.check("dispatch_call_outer_arg",
                    v.calls(H_HIPR_DISPATCH)[0]["rcx"] if v.calls(H_HIPR_DISPATCH) else 0,
                    outer)
            alloc28 = v.calls(H_HIPR_ALLOC28)
            v.check("alloc28_call_count", len(alloc28), 1)
            if alloc28:
                v.check("alloc28_size", alloc28[0]["rcx"], 0x28)
            bind_calls = v.calls(H_HIPR_BIND)
            v.check("bind_call_count", len(bind_calls), 1)
            if bind_calls:
                v.check("bind_args",
                        [bind_calls[0]["rcx"], bind_calls[0]["rdx"], bind_calls[0]["r8"]],
                        [st["dispatcher"], bind_calls[0]["rsp"] + 0x78,
                         bind_calls[0]["rsp"] + 0x28])
            v.check("delegate_handle_stored", e.u64(this + 0x100), delegate_handle)
            if alloc_null:
                v.check("alloc_null_skips_getid", len(v.calls(H_HIPR_GETID)), 0)
                v.check("alloc_null_no_block", block, 0)
            else:
                v.check("delegate_block_vtable2", e.u64(block) if block else 0, HIPR_VTABLE_2)
                v.check("delegate_block_id", e.u64(block + 0x10) if block else 0, delegate_id)
                v.check("delegate_block_this_handle", e.u64(block + 0x18) if block else 0,
                        st["handle_map"][this])
                v.check("delegate_block_callback", e.u64(block + 0x20) if block else 0,
                        HIPR_CALLBACK)
                if delegate_temp and delegate_temp_count != 0:
                    vt0 = v.events_named("vtable_vt0")
                    v.check("delegate_temp_vt0",
                            [(ev["rcx"], ev["rdx"]) for ev in vt0], [(temp_obj, 0)])
                    rel_temp = v.calls(H_HIPR_RELEASE_TEMP)
                    v.check("delegate_temp_release_count", len(rel_temp), 1)
                    if rel_temp:
                        v.check("delegate_temp_release_args",
                                [rel_temp[0]["rcx"], rel_temp[0]["rdx"],
                                 rel_temp[0]["r8"], rel_temp[0]["r9"]],
                                [st.get("bind_r8", 0), 0, 0, 0x10])
                    v.check("delegate_temp_free",
                            [c["rcx"] for c in v.calls(0x1411C4430)], [temp_obj])
                elif delegate_temp:
                    # count == 0: 0x144e1a640 jumps to 0x144e1a66d, skipping
                    # the vtable slot-0 call and 0x141179050, but still frees a
                    # non-null temp pointer with 0x1411c4430.
                    v.check("delegate_temp_zero_count_no_vt0",
                            len(v.events_named("vtable_vt0")), 0)
                    v.check("delegate_temp_zero_count_no_release_temp",
                            len(v.calls(H_HIPR_RELEASE_TEMP)), 0)
                    v.check("delegate_temp_zero_count_free_only",
                            [c["rcx"] for c in v.calls(0x1411C4430)], [temp_obj])
                else:
                    v.check("no_temp_vtable_release_free",
                            [len(v.events_named("vtable_vt0")),
                             len(v.calls(H_HIPR_RELEASE_TEMP)),
                             len(v.calls(0x1411C4430))], [0, 0, 0])
        v.check("insns_reasonable", 20 <= r["insns_executed"] <= 400, True)
        v.extra["expected"] = {"gc": gc, "preexisting": pre is not None,
                               "outer": outer, "delegate_temp": delegate_temp,
                               "delegate_temp_count": delegate_temp_count if delegate_temp else 0,
                               "obj_null": False, "expect_match": True,
                               "alloc_null": alloc_null}
        v.extra["actual"] = {"insns": r["insns_executed"],
                             "hook_calls": len(r["hook_calls"]),
                             "events": len(r["events"]),
                             "this_100": e.u64(this + 0x100),
                             "array_count": e.u32(this + 0xF8)}
        out.append(v)

    mk("HIPR_0_obj_null_returns_early",
       "rdx (rejected object) == 0 -> test rdx,rdx / je ret before any push; zero hook calls and no state change.",
       obj_null=True, gc=True, outer=1)
    mk("HIPR_0b_rejected_not_found_returns_early",
       "Real 0x144e19ad0 scans both 0xc-stride entries in this+0xe0 (weak getter fixture returns 0 for both), returns 0 -> HandleInteractPointRewardRejected returns early at 0x144e1a49d. With GC byte=1 and outer configured, still no GC addref, no append, no delegate binding; this+0xf0 and this+0x100 untouched.",
       expect_match=False, gc=True, outer=1)
    mk("HIPR_1_gc_off_append_no_delegate",
       "Rejected object found on the second weak entry via real 0x144e19ad0. GC byte 0 -> no 0x14141a2a0 calls; weak handle init fixture stores handle 0x2000000bb; this+0xf0 empty -> grow (ecx=0x408) and append; outer getter returns 0 -> delegate binding skipped, this+0x100 stays 0.",
       gc=False, outer=0)
    mk("HIPR_2_gc_on_append_no_delegate",
       "GC byte 1 -> 0x14141a2a0(obj) called twice around the 0x141502df0 weak-handle init (then both GC re-checks in delegate path are not reached because outer=0); append + skip delegate as in HIPR_1.",
       gc=True, outer=0)
    mk("HIPR_3_gc_on_duplicate_skip_append",
       "this+0xf0 holds [0x4000000dd, 0x2000000bb]; weak equality fixture compares handle 0x2000000bb against element 0 (false) then element 1 (true) -> 2 comparisons at stride 8, no grow and no append; GC addref still runs twice (rcx=obj).",
       gc=True, outer=0, preexisting=[0x00000004000000DD, 0x00000002000000BB])
    mk("HIPR_3b_nonduplicate_existing_array_appends",
       "this+0xf0 already holds one non-matching handle with capacity 4: one weak compare fails, count<cap so no grow call, weak handle appended at index 1 and count becomes 2.",
       gc=False, outer=0, preexisting=[0x00000004000000DD])
    mk("HIPR_4_gc_on_full_delegate_binding",
       "GC byte 1 + outer non-null: after append, this+0x100==0 so the full delegate path runs: outer getter(this), dispatcher, allocate 0x28 block, write final vtable 0x14756c100 / id at +0x10 / this weak handle at +0x18 / callback 0x144e1cc10 at +0x20, 4 GC addrefs total (obj,obj,this,this), 0x1444d9be0 called with dispatcher, &weak(handle slot) and &delegate temp, handle stored at this+0x100, no temp pending so no cleanup.",
       gc=True, outer=1)
    mk("HIPR_5_gc_on_existing_delegate_skips_binding",
       "this+0x100 already non-zero (0xDEAD) -> after append the 0x142f07690 delegate path is skipped entirely (outer getter 0 calls); this+0x100 unchanged and only the 2 obj GC addrefs run.",
       gc=True, outer=1, preset_100=0xDEAD)
    mk("HIPR_6_gc_on_delegate_temp_cleanup",
       "0x1444d9be0 fixture writes a pending delegate temp (ptr=temp_obj, count=1 at rsp+0x20/+0x28): target calls vtable slot 0 on temp_obj (rcx=temp_obj, rdx=0), then 0x141179050(&temp,0,0,0x10) and 0x1411c4430(temp_obj).",
       gc=True, outer=1, delegate_temp=True)
    mk("HIPR_7_delegate_alloc_null_skips_block_init",
       "outer non-null but 0x141166460 returns 0: target skips object init, both GC(this) addrefs and the second weak-handle init, yet still calls 0x1444d9be0 with &weak and &delegate temp and stores the returned handle at this+0x100. GC calls total = 2 (obj only).",
       gc=True, outer=1, alloc_null=True)
    mk("HIPR_8_delegate_temp_zero_count_frees_ptr_only",
       "0x1444d9be0 fixture writes ptr=temp_obj with count=0 at rsp+0x20/+0x28: 0x144e1a63b sees count==0 and jumps to 0x144e1a66d, skipping vtable slot 0 and 0x141179050, but because ptr is non-null calls 0x1411c4430(temp_obj) at 0x144e1a672.",
       gc=True, outer=1, delegate_temp=True, delegate_temp_count=0)


# ---------------------------------------------------------------------------
# RefreshKeyItemDisplays 0x144e1b940 full body (real TSet/TSparseArray/TBitArray)
# ---------------------------------------------------------------------------
H_GET_SOUL = 0x144E1A3C0
H_DEMO_BUILD = 0x144480680
H_HAS_KEY = 0x144E2E7E0
H_GET_KEY_ITEMS = 0x144E2D4B0
H_INTERACT_OBJ = 0x144E1A2A0
H_FORCE_SHOW = 0x144E0C540
H_TOGGLE_CB = 0x144D19C10


def group_refresh_key_item_displays(e: Emu, out: list):
    GROUP = "searchmode_RefreshKeyItemDisplays"
    FN = "BCS_SearchModeSubsystem::RefreshKeyItemDisplays impl (0x144e1b940)"

    def mk(vid, desc, *, demo_build=False, class_match=False, class_owned=False,
           items=(), owned_handles=(), displays=(), flag_15a=0, interact_obj=False,
           force_show=False, gc=False, soul_null=False):
        # class_match: soul+0xd8 class array contains the global class pointer
        # class_owned: return value of 0x144e2e7e0(soul, class_ptr). NOTE the
        # target sets the force-show flag to 1 only when this returns 0
        # (0x144e1b9df mov byte [rsp+0x30],1; test al,al; je keep; fallthrough
        # 0x144e1b9e8 mov byte [rsp+0x30],0).
        st = {"slot_sizes": {}}
        this = e.alloc(0x300)
        soul = 0 if soul_null else e.alloc(0x200)
        class_ptr = e.alloc(0x40)
        other_class = e.alloc(0x40)
        e.w32(class_ptr, 0xCAFE0001)
        e.w32(other_class, 0xCAFE0002)
        e.w64(RKID_CLASS_GLOBAL, class_ptr)
        weak_map = {}
        interact_ptr = e.make_obj() if interact_obj else 0
        if not soul_null:
            classes = []
            if demo_build:
                classes = [other_class, class_ptr] if class_match else [other_class]
            if classes:
                cbuf = e.alloc(8 * len(classes))
                for i, cp in enumerate(classes):
                    e.w64(cbuf + 8 * i, cp)
                e.w64(soul + 0xD8, cbuf)
                e.w32(soul + 0xE0, len(classes))
            else:
                e.w64(soul + 0xD8, 0)
                e.w32(soul + 0xE0, 0)

        # key item objects handed out by 0x144e2d4b0 fixture
        item_objs = []
        item_specs = []
        for it in items:
            if it is None:
                item_specs.append(None)
                continue
            key, handle = it
            ob = e.alloc(0x80)
            e.w8(ob + 0x60, key)
            e.w64(ob + 0x2C, handle)
            item_objs.append(ob)
            item_specs.append({"obj": ob, "key": key, "handle": handle})

        # display objects in this+0xb0 array
        disp_specs = []
        for d in displays:
            if d is None:
                disp_specs.append(None)
                continue
            ob = e.make_obj(0x400)
            e.w8(ob + 0x2A8, d["key"])
            e.w8(ob + 0x5D, d.get("shown", 0))
            disp_specs.append({"obj": ob, "key": d["key"],
                               "shown": d.get("shown", 0),
                               "in_rejected": bool(d.get("in_rejected", False))})
        # this+0xb0 display array
        if disp_specs:
            dbuf = e.alloc(8 * len(disp_specs))
            for i, ds in enumerate(disp_specs):
                e.w64(dbuf + 8 * i, ds["obj"] if ds else 0)
            e.w64(this + 0xB0, dbuf)
            e.w32(this + 0xB8, len(disp_specs))
            e.w32(this + 0xBC, len(disp_specs))
        # this+0xe0 rejected weak entries (0xc stride)
        rejected = [ds for ds in disp_specs if ds and ds["in_rejected"]]
        if rejected:
            rbuf = e.alloc(0xC * len(rejected))
            for i, ds in enumerate(rejected):
                e.w32(rbuf + 0xC * i, 0x700 + i)
                e.w32(rbuf + 0xC * i + 4, i + 1)
                weak_map[rbuf + 0xC * i] = ds["obj"]
            e.w64(this + 0xE0, rbuf)
            e.w32(this + 0xE8, len(rejected))
            e.w32(this + 0xEC, len(rejected))
        e.w8(this + 0x15A, 1 if flag_15a else 0)
        owned_set = set(owned_handles)

        def h_get_soul(emu, addr, c):
            return soul

        def h_demo(emu, addr, c):
            return 1 if demo_build else 0

        def h_has_key(emu, addr, c):
            k = c["rdx"]
            if k == class_ptr:
                return 1 if class_owned else 0
            return 1 if k in owned_set else 0

        def h_get_items(emu, addr, c):
            array_out = c["rdx"]
            if not item_objs:
                emu.w64(array_out, 0)
                emu.w32(array_out + 8, 0)
                emu.w32(array_out + 0xC, 0)
                st["items_buf"] = 0
            else:
                buf = emu.alloc(8 * len(item_objs))
                for i, ob in enumerate(item_objs):
                    emu.w64(buf + 8 * i, ob)
                emu.w64(array_out, buf)
                emu.w32(array_out + 8, len(item_objs))
                emu.w32(array_out + 0xC, len(item_objs))
                st["items_buf"] = buf
            return 0

        def h_interact(emu, addr, c):
            return interact_ptr

        def h_force(emu, addr, c):
            return 1 if force_show else 0

        hooks = {
            H_GET_SOUL: h_get_soul,
            H_DEMO_BUILD: h_demo,
            H_HAS_KEY: h_has_key,
            H_GET_KEY_ITEMS: h_get_items,
            H_INTERACT_OBJ: h_interact,
            H_FORCE_SHOW: h_force,
            H_TOGGLE_CB: lambda emu, addr, c: 0,
            H_WEAK_GET: lambda emu, addr, c, _m=weak_map: _m.get(c["rcx"], 0),
            H_GC_ADDREF: lambda emu, addr, c: 0,
        }
        hooks.update(make_low_level_hooks(st))
        e.w8(GC_BYTE, 1 if gc else 0)
        try:
            r = e.call(REFRESH_KEYITEM, rcx=this, hooks=hooks)
        finally:
            e.w8(GC_BYTE, 0)
        v = Vector(
            vid, GROUP, REFRESH_KEYITEM, FN, desc,
            [
                "0x144e1a3c0 (soul subsystem getter) fixture -> %s" % ("null" if soul_null else "soul"),
                "0x144480680 (DemoBuild flag) fixture -> %d" % (1 if demo_build else 0),
                "0x144e2e7e0 (has-key-item lookup) fixture: rdx==class_ptr -> %d, else 1 iff handle in owned set" % (1 if class_owned else 0),
                "0x144e2d4b0 (get owned key-item array) fixture -> %d item pointer(s)" % len(item_objs),
                "0x144e1a2a0 (get interact object) fixture -> %s; 0x144e0c540 -> %d" % ("obj" if interact_ptr else "null", 1 if force_show else 0),
                "0x144d19c10 (state-changed callback) fixture records rcx",
                "0x141504aa0 (weak getter) fixture resolves this+0xe0 entries to rejected display objects",
                "0x14141a2a0 (GC addref) fixture records calls; GC byte 0x1489189c0=%d" % (1 if gc else 0),
                "TSet/TSparseArray/TBitArray code runs REAL: 0x144e20640, 0x144e1d4d0, 0x141278800, 0x141149f80, 0x14113f800, 0x141144e90, 0x141144990, 0x141151160, 0x1411522e0, 0x1411400d0, 0x144d12910",
                "leaf fixtures: 0x1411cfb60 QuantizeSize(Size,Align)->Size, 0x1411790a0 TArray realloc(ptr_slot,align,new_count,elem), 0x1411c4430 free, 0x1467d6535/0x1467d653b memcpy",
                "0x1467ca450 (__security_check_cookie) is NOT hooked; real exe code executes",
            ],
        )
        v.attach(r)
        if soul_null:
            v.check("no_demo_call", len(v.calls(H_DEMO_BUILD)), 0)
            v.check("no_items_call", len(v.calls(H_GET_KEY_ITEMS)), 0)
            v.check("insns_small", r["insns_executed"] <= 40, True)
            v.extra["expected"] = {"soul_null": True}
            v.extra["actual"] = {"insns": r["insns_executed"]}
            out.append(v)
            return

        # ---- expected has-key lookup sequence --------------------------------
        class_lookup = bool(demo_build and class_match)
        gate_true = bool(class_lookup and not class_owned)
        exp_has = []
        if class_lookup:
            exp_has.append(class_ptr)
        seen_flag = {}
        for sp in item_specs:
            if sp is None or sp["key"] == 0:
                continue
            k = sp["key"]
            if seen_flag.get(k, 0) == 0:
                exp_has.append(sp["handle"])
                seen_flag[k] = 1 if sp["handle"] in owned_set else 0
        flags = {0x10: 0, 0x11: 0}
        for sp in item_specs:
            if sp is None or sp["key"] == 0:
                continue
            k = sp["key"]
            if flags.get(k, 0) == 0:
                flags[k] = 1 if sp["handle"] in owned_set else 0
        # display loop expectations
        rejected_objs = {ds["obj"] for ds in disp_specs if ds and ds["in_rejected"]}
        exp_toggles = []   # (obj, dl)
        exp_callbacks = []
        exp_thread_calls = 0
        for ds in disp_specs:
            if ds is None:
                continue
            if ds["key"] not in flags:
                continue
            owned = flags[ds["key"]] == 1
            forced = bool(flag_15a or gate_true or (interact_ptr and force_show) or
                          (not owned))
            if forced:
                exp_toggles.append((ds["obj"], 1))
                final_dl = 0
            else:
                exp_toggles.append((ds["obj"], 0))
                final_dl = 1 if ds["obj"] in rejected_objs else 0
            if (ds["shown"] & 1) != final_dl:
                exp_callbacks.append(ds["obj"])

        hs = v.calls(H_GET_SOUL)
        v.check("get_soul_args", [c["rcx"] for c in hs], [this])
        demo = v.calls(H_DEMO_BUILD)
        v.check("demo_call_count", len(demo), 1)
        items_calls = v.calls(H_GET_KEY_ITEMS)
        v.check("get_items_call_count", len(items_calls), 1)
        if items_calls:
            v.check("get_items_args", items_calls[0]["rcx"], soul)
        hk = v.calls(H_HAS_KEY)
        v.check("has_key_lookup_sequence", [c["rdx"] for c in hk], exp_has)
        toggles_actual = sorted([(ev["rcx"], ev["rdx"] & 0xFF)
                                 for ev in v.events_named("vtable_toggle348")])
        toggles_expected = sorted(exp_toggles)
        v.check("toggle348_events", toggles_actual, toggles_expected)
        cbs = v.calls(H_TOGGLE_CB)
        v.check("state_changed_callbacks", sorted([c["rcx"] for c in cbs]),
                sorted(exp_callbacks))
        gc_calls = v.calls(H_GC_ADDREF)
        if gc:
            n_entries = len(flags)
            nonnull_displays = [ds["obj"] for ds in disp_specs if ds is not None]
            exp_gc = sorted([o for _ in range(n_entries) for o in nonnull_displays])
            v.check("gc_addref_display_loop", sorted([c["rcx"] for c in gc_calls]), exp_gc)
        else:
            v.check("no_gc_addref_calls", len(gc_calls), 0)
        frees = [c["ptr"] for c in st.get("free_calls", [])]
        items_buf = st.get("items_buf", 0)
        head = [items_buf] if items_buf else []
        v.check("items_array_free_first", frees[:len(head)], head)
        reallocs = st.get("realloc_calls", [])
        fixture_bufs = {rr["new"] for rr in reallocs if rr["new"]}
        if items_buf:
            fixture_bufs.add(items_buf)
        v.check("all_frees_are_fixture_buffers", all(p in fixture_bufs for p in frees), True)
        # TSet destructor (0x144d12910) shrinks its TArray via 0x1411400d0 ->
        # 0x1411790a0(slot, old, new_count=0, elem=0xc); the real
        # 0x1411790a0 frees the old buffer internally, so no 0x1411c4430 call
        # for the element array. When the set grows enough to spill hash
        # buckets out of the inline slot, the helper at 0x141152790 allocates
        # a 4-byte-element buffer at set+0x40 via 0x1411790a0; the epilogue
        # at 0x144e1c188 calls 0x1411c4430 on [rbp-0x10] = set+0x40.
        set_slot = reallocs[0]["slot"] if reallocs else 0
        hash_rr = [rr for rr in reallocs if rr["slot"] == set_slot + 0x40]
        hash_bufs = [rr["new"] for rr in hash_rr if rr["new"]]
        v.check("tset_hash_slot_elem4", all(rr["elem"] == 4 for rr in hash_rr), True)
        v.check("tset_hash_buckets_freed",
                (len(hash_rr) == 0) or (len(hash_bufs) > 0 and all(p in frees for p in hash_bufs)), True)
        v.extra["hash_bufs"] = hash_bufs
        v.check("tset_destructor_realloc_to_zero",
                any(rr["new_count"] == 0 and rr["elem"] == 0xC and rr["old"] != 0
                    for rr in reallocs), True)
        v.check("insns_reasonable", 350 <= r["insns_executed"] <= 5000, True)
        v.extra["expected"] = {
            "gate_true": gate_true, "set_flags": {str(k): val for k, val in sorted(flags.items())},
            "has_key_sequence": exp_has, "toggles": toggles_expected,
            "callbacks": sorted(exp_callbacks),
        }
        v.extra["actual"] = {
            "set_flags": {str(k): val for k, val in sorted(flags.items())},
            "insns": r["insns_executed"], "hook_calls": len(r["hook_calls"]),
            "malloc_calls": len(st.get("malloc_calls", [])),
            "realloc_calls": len(st.get("realloc_calls", [])),
            "free_calls": len(frees),
        }
        out.append(v)

    mk("RKID_1_soul_null_returns_early",
       "0x144e1a3c0 returns null -> immediate jump to cookie epilogue; no DemoBuild/TSet work, no toggles, real cookie passes.",
       soul_null=True)
    mk("RKID_2_demo_off_empty_items_empty_displays",
       "DemoBuild=0, no class gate call, no owned key items, no displays: full TSet setup/teardown executes via real container code (initial fixed keys 0x10 and 0x11 are inserted by the function itself), no toggle or state callback.",
       demo_build=False, items=(), displays=())
    mk("RKID_3_demo_on_class_present_not_owned_gate_true",
       "DemoBuild=1, soul+0xd8 array contains the class pointer loaded from global 0x148b00ef8, and 0x144e2e7e0(soul, class) returns 0. Because of the inverted store at 0x144e1b9df..0x144e1b9e6, [rsp+0x30] becomes 1 (gate true). Owned key 5 display takes the forced toggle branch: vtable+0x348(display, dl=1); then dl is zeroed at 0x144e1c11f so shown bit 0 == final dl 0 -> no callback.",
       demo_build=True, class_match=True, class_owned=False, items=[(5, 0x1005)], owned_handles=[0x1005],
       displays=[{"key": 5, "shown": 0}])
    mk("RKID_4_demo_on_class_absent_gate_false",
       "DemoBuild=1 but soul+0xd8 array lacks the global class pointer -> gate flag false; owned key 5 display follows toggle(dl=0) + rejected scan (empty) -> final dl=0, shown 0 -> no callback. Differs from RKID_3 only by the gate.",
       demo_build=True, class_match=False, items=[(5, 0x1005)], owned_handles=[0x1005],
       displays=[{"key": 5, "shown": 0}])
    mk("RKID_4b_demo_on_class_present_owned_gate_false",
       "DemoBuild=1, class present in soul+0xd8, but 0x144e2e7e0(soul, class) returns 1 -> the fallthrough at 0x144e1b9e8 overwrites [rsp+0x30] with 0 (gate false). Owned key 5 display follows toggle(dl=0) + rejected scan (empty) -> final dl=0, shown 0 -> no callback. Proves the inverted sense of the class predicate.",
       demo_build=True, class_match=True, class_owned=True, items=[(5, 0x1005)], owned_handles=[0x1005],
       displays=[{"key": 5, "shown": 0}])
    mk("RKID_5_dedupe_owned_lookup_and_callbacks",
       "Items [null, key5/h0x1005 (owned), key9/h0x1009 (not owned), key5/h0x2005]: has_key is called only for 0x1005 and 0x1009 (duplicate key5 skips because entry flag already 1). Display key5 shown=1, owned flag=1, gate=0 -> toggle(dl=0), final dl=0 != shown 1 -> 0x144d19c10(disp). Display key9 owned flag=0 -> toggle(dl=1), shown 0 == final 0 -> no callback. Display key7 not in set -> untouched.",
       items=[None, (5, 0x1005), (9, 0x1009), (5, 0x2005)], owned_handles=[0x1005],
       displays=[{"key": 5, "shown": 1}, {"key": 9, "shown": 0}, {"key": 7, "shown": 1}])
    mk("RKID_6_force_show_via_interact_object",
       "Owned key5 display, 0x144e1a2a0 returns non-null interact object and 0x144e0c540(obj) returns 1 -> forced branch toggle(dl=1); shown bit 0 == final dl 0 -> no callback.",
       items=[(5, 0x1005)], owned_handles=[0x1005],
       displays=[{"key": 5, "shown": 0}], interact_obj=True, force_show=True)
    mk("RKID_7_flag_15a_shortcircuits_force_check",
       "this+0x15a == 1 short-circuits to toggle(dl=1) before 0x144e0c540 is consulted: interact object getter still runs, force-show helper is NOT called (0 calls).",
       items=[(5, 0x1005)], owned_handles=[0x1005],
       displays=[{"key": 5, "shown": 0}], flag_15a=1, interact_obj=True, force_show=False)
    mk("RKID_8_rejected_weak_entry_sets_final_dl",
       "Owned key5 display shown=0, gate=0, no force: toggle(dl=0), then this+0xe0 weak scan resolves the display via 0x141504aa0 -> final dl=1 != shown 0 -> 0x144d19c10(disp).",
       items=[(5, 0x1005)], owned_handles=[0x1005],
       displays=[{"key": 5, "shown": 0, "in_rejected": True}])
    mk("RKID_9_gc_global_on_per_entry_display_addref",
       "GC byte 0x1489189c0 == 1, empty items (set has fixed keys 0x10 and 0x11), displays key5 and key7: 0x14141a2a0(display) is called once per set entry per non-null display = 2*2 = 4 times even though neither key matches any entry.",
       gc=True, items=(), displays=[{"key": 5, "shown": 0}, {"key": 7, "shown": 0}])
    mk("RKID_10_preseeded_keys_10_11_take_part",
       "The function pre-inserts set entries key=0x10 (word 0x0010 at 0x144e1bac6) and key=0x11 (word 0x0011 at 0x144e1bd76) with flag 0. Items (0x10, handle 0x1010 owned) and (0x11, handle 0x1011 unowned) update those entries through the same has-key path: lookups [0x1010, 0x1011], flags {0x10:1, 0x11:0}. Display key 0x10 shown=0: owned, gate=0 -> toggle(dl=0), empty weak scan, final dl=0 == shown -> no callback. Display key 0x11 shown=0: unowned -> forced toggle(dl=1), final dl 0 -> no callback.",
       items=[(0x10, 0x1010), (0x11, 0x1011)], owned_handles=[0x1010],
       displays=[{"key": 0x10, "shown": 0}, {"key": 0x11, "shown": 0}])


# ---------------------------------------------------------------------------
# Vector assembly / CLI
# ---------------------------------------------------------------------------
def build_vectors(e: Emu):
    out = []
    group_make_interact_point_data(e, out)
    group_handle_interact_point_reward_rejected(e, out)
    group_refresh_key_item_displays(e, out)
    return out


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--exe", default=DEFAULT_EXE)
    repo_root = Path(__file__).resolve().parents[2]
    ap.add_argument("--out", default=str(repo_root / "analysis" / "rev" / "p06_agent29_vectors.json"))
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--quiet", action="store_true")
    args = ap.parse_args(argv)

    e = Emu(args.exe)
    vectors = build_vectors(e)
    results = [v.to_dict() for v in vectors]
    payload = {
        "schema": "p06_agent29_vectors_v1",
        "exe": {"path": args.exe, "size": e.exe_size, "sha256": e.exe_sha256, "base": "0x%x" % e.base},
        "tool": "tools/rev/p06_agent29_emu.py",
        "unicorn": __import__("unicorn").__version__,
        "vector_count": len(results),
        "passed": sum(1 for r in results if r["passed"]),
        "failed": sum(1 for r in results if not r["passed"]),
        "vectors": results,
    }
    out_path = Path(args.out)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    text = json.dumps(payload, indent=2, sort_keys=True) + "\n"
    out_path.write_text(text, encoding="utf-8")
    if not args.quiet:
        for v in vectors:
            status = "PASS" if all(c["ok"] for c in v.checks) else "FAIL"
            print("%-4s %-46s insns=%d checks=%d" % (
                status, v.id, v.run["insns_executed"] if v.run else 0, len(v.checks)))
            if status == "FAIL":
                for c in v.checks:
                    if not c["ok"]:
                        print("       CHECK %s: actual=%r expected=%r" % (
                            c["name"], c["actual"], c["expected"]))
                if v.run and not v.run["ok"]:
                    print("       emulation error=%r rip=0x%x" % (v.run["error"], v.run["final_rip"]))
        print("vectors=%d passed=%d failed=%d -> %s" % (
            payload["vector_count"], payload["passed"], payload["failed"], out_path))
    if args.check and payload["failed"]:
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())


