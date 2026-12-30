#!/usr/bin/env python3
"""p06 helper (agent-13): deterministic Unicorn emulation of the shipping
UE5.8 BCS_SoulSubsystem implementation bodies for search/soul acquisition and
search spot assignment drawing.

Executes original x86-64 bytes mapped from the shipping Windows PE at
0x140000000.  Engine allocators / map containers outside the recovered scope
are replaced by explicit, logged stubs.  No game binary or image is copied
into the repo; only small derived evidence JSON is emitted.

Covered original bodies:
  * BCS_SoulSubsystem::AcquireSoul (impl 0x144e293e0) - full success path,
    early rejections, deterministic 5-entry recent list, non-demo append gate,
    coin deduction and inline acquired-count map increment.
  * GetEffectiveRequiredCoin (0x144e2d9e0) - executed for real inside the
    AcquireSoul vectors.
  * Eligibility predicate 0x144e2f600 (used by draw) - real body executed
    inside draw vectors and in direct gate vectors.
  * DrawSearchAssignments 0x144e2c080 - AppearOn distinct-byte selection,
    mode filtering, assigned-byte TSet filtering, Fisher-Yates shuffle,
    limit/weightCap clamping, A/B branch selection and fixed-spot draw.
  * Grouped uniform pick 0x144e2f820 - real body executed for group key 0
    (single-member groups) from inside 0x144e2c080.
  * TArray append helper 0x144e31de0 executed for real for the recent list.

Stub boundaries are recorded in the emitted evidence.  PE core adapted from
agent-30/p41 helper tools/rev/p41_agent30_emu.py (same fleet, MIT-style
internal reuse) with attribution.

Usage:
  python tools/rev/p06_agent13_emu.py --check
  python tools/rev/p06_agent13_emu.py --emit --out analysis/rev/p06_agent13_emu_vectors.json
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import platform
import re
import struct
import sys
from pathlib import Path

import capstone
import pefile
import unicorn
from unicorn import UC_ARCH_X86, UC_HOOK_CODE, UC_MODE_64, UC_PROT_ALL, Uc, UcError
from unicorn.x86_const import (
    UC_X86_REG_EFLAGS, UC_X86_REG_RAX, UC_X86_REG_RBP, UC_X86_REG_RBX,
    UC_X86_REG_RCX, UC_X86_REG_RDI, UC_X86_REG_RDX, UC_X86_REG_RIP,
    UC_X86_REG_R8, UC_X86_REG_R9, UC_X86_REG_R10, UC_X86_REG_R11,
    UC_X86_REG_R12, UC_X86_REG_R13, UC_X86_REG_R14, UC_X86_REG_R15,
    UC_X86_REG_RSI, UC_X86_REG_RSP, UC_X86_REG_XMM0,
)

SCHEMA = "dgps4.rev.p06_agent13_emu_vectors/1"
REPO_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_EXE = Path(
    r"C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64"
    r"\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe"
)
DEFAULT_OUT = REPO_ROOT / "analysis" / "rev" / "p06_agent13_emu_vectors.json"
EXPECTED_SHA256 = "9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082"
EXPECTED_SIZE = 151393064
TEXT_LO, TEXT_HI = 0x140001000, 0x1468F0000

# Original body addresses.
VA_ACQUIRE_SOUL = 0x144E293E0
VA_CAN_ACQUIRE_SOUL = 0x144E2A6D0
VA_GET_EFFECTIVE_REQUIRED = 0x144E2D9E0
VA_BUILD_SEARCH = 0x144E2A3F0
VA_DRAW_ASSIGNMENTS = 0x144E2C080
VA_ELIGIBILITY = 0x144E2F600
VA_DRAW_UNIFORM_PICK = 0x144E2F820
VA_FIND_SOUL = 0x144E2D440
VA_GET_PROGRESS = 0x144E2DC40
VA_GET_EFFECTIVE_RATE = 0x144E0AB30
VA_DEMO_BUILD = 0x144480680
VA_REFRESH_SOURCES = 0x144E29DA0
VA_GET_LEVEL_DATA = 0x144E0AEC0
VA_HAS_FINAL_LEVEL_FLAG = 0x144E0C540
VA_FINAL_FLAG_SATISFIED = 0x144E0BDB0
VA_SNAPSHOT_TAKE = 0x144E2A860
VA_SNAPSHOT_DIFF = 0x144E2B520
VA_SNAPSHOT_DTOR = 0x144AEE120
VA_RECENT_APPEND = 0x144E31DE0
VA_RECENT_GATE = 0x144E36370
VA_GRANT_KEY_ITEM = 0x144E2E240
VA_SET_DIRTY = 0x144E32490
VA_BROADCAST = 0x142302EB0
VA_PROGRESS_AFTER = 0x144E06500
VA_SET_COIN = 0x144E12810
VA_TSET_INSERT = 0x144E13F10
VA_RECORD_INIT = 0x144E275A0
VA_GROUP_INIT = 0x144E275D0
VA_GROUP_DESTROY = 0x144E27600
VA_TA_GROW = 0x14113F360
VA_TA_SHRINK = 0x14113FD70
VA_TA_CLEAR = 0x1411400D0
VA_FREE = 0x1411C4430
VA_TMAP_DESTROY = 0x141188350
VA_TSET_DESTROY = 0x144D12910
VA_TMAP_FIND = 0x1418274D0
VA_TMAP_FIND_OR_ADD = 0x1412DECD0
VA_SPARSE_BITS_COPY = 0x14115D520
VA_CHALLENGE_COUNT = 0x144DCDAC0
VA_MEMMOVE_THUNK = 0x1467D653B
VA_MEMCPY_THUNK = 0x1467D6535
VA_COOKIE_CHECK = 0x1467CA450
VA_FINITE_IAT = 0x1468F2910
ADDR_DEFAULT_MULT_F32 = 0x146926338
ADDR_MAX_REQUIRED_F64 = 0x14695A190
ADDR_100_F32 = 0x1469263F0
ADDR_BUILD_OPTIONAL_INIT_FLAG = 0x1489189C0

# BuildSearchAssignments 0x144e2a3f0 external edges (see static_facts).
VA_CRT_RAND_IAT = 0x1468F2E28
VA_FMALLOC_THUNK = 0x1411D0190
VA_REF_ADD = 0x141402360
VA_REF_RELEASE = 0x1414D0A20
VA_BUILD_CONSTRUCT = 0x144E291F0
VA_BUILD_OPTIONAL_INIT = 0x14141A2A0
VA_BUILD_CONTAINER_RESET = 0x144C6A610
VA_BUILD_CONTAINER_CLEAR = 0x1411400D0
VA_BUILD_CONTAINER_REBUILD = 0x141151160
VA_BUILD_CONTAINER_REKEY = 0x144E32F80
VA_BUILD_ENTRY_INSERT = 0x144E27E50
VA_BUILD_MAP_FIND = 0x144C67FE0
VA_BUILD_FINALIZE = 0x144E30F80
VA_BUILD_REAPPLY = 0x144E33A40

MASK32 = 0xFFFFFFFF
MASK64 = 0xFFFFFFFFFFFFFFFF


def s32(v: int) -> int:
    v &= MASK32
    return v - (1 << 32) if v >= (1 << 31) else v


def f32bits(x: float) -> int:
    return struct.unpack("<I", struct.pack("<f", x))[0]


def bitsf32(b: int) -> float:
    return struct.unpack("<f", struct.pack("<I", b & MASK32))[0]


def lcg_step(s: int) -> int:
    return (s * 0xBB38435 + 0x3619636B) & MASK32


def lcg_frac(s: int) -> float:
    """float((state >> 9) | 0x3f800000) - 1.0f, in [0,1)."""
    return struct.unpack("<f", struct.pack("<I", (s >> 9) | 0x3F800000))[0] - 1.0


def lcg_index(s: int, n: int) -> int:
    return int(math.floor(lcg_frac(s) * n))


class PEImage:
    def __init__(self, path: Path):
        self.path = path
        self.raw = path.read_bytes()
        self.size = len(self.raw)
        self.sha256 = hashlib.sha256(self.raw).hexdigest()
        self.pe = pefile.PE(data=self.raw, fast_load=True)
        self.image_base = self.pe.OPTIONAL_HEADER.ImageBase
        self.size_of_image = self.pe.OPTIONAL_HEADER.SizeOfImage
        self.sections = [
            {
                "name": s.Name.decode("ascii", "replace").rstrip("\x00"),
                "va": s.VirtualAddress, "vsize": s.Misc_VirtualSize,
                "raw_off": s.PointerToRawData, "raw_size": s.SizeOfRawData,
            }
            for s in self.pe.sections
        ]

    def va_to_off(self, va: int) -> int | None:
        rva = va - self.image_base
        for sec in self.sections:
            if sec["va"] <= rva < sec["va"] + sec["raw_size"]:
                return sec["raw_off"] + (rva - sec["va"])
        return None

    def read(self, va: int, size: int) -> bytes:
        off = self.va_to_off(va)
        return b"" if off is None else self.raw[off:off + size]

    def f32(self, va: int):
        b = self.read(va, 4)
        return struct.unpack("<f", b)[0] if len(b) == 4 else None

    def f64(self, va: int):
        b = self.read(va, 8)
        return struct.unpack("<d", b)[0] if len(b) == 8 else None

    def is_text(self, va: int) -> bool:
        return TEXT_LO <= va < TEXT_HI

    def map_into(self, uc: Uc) -> None:
        page = 0x1000
        size = (self.size_of_image + page - 1) & ~(page - 1)
        uc.mem_map(self.image_base, size, UC_PROT_ALL)
        hdr = self.pe.OPTIONAL_HEADER.SizeOfHeaders
        uc.mem_write(self.image_base, self.raw[:hdr])
        for sec in self.sections:
            chunk = self.raw[sec["raw_off"]:sec["raw_off"] + sec["raw_size"]]
            if chunk:
                uc.mem_write(self.image_base + sec["va"], chunk)


SYNTH_BASE, SYNTH_SIZE = 0x30000000, 0x20000
SENTINEL = SYNTH_BASE + 0xFF00
SCRATCH_BASE, SCRATCH_SIZE = 0x20000000, 0x2000000
STACK_BASE, STACK_SIZE = 0x70000000, 0x400000
STACK_TOP = STACK_BASE + STACK_SIZE - 0x1000


class Emulator:
    def __init__(self, pe: PEImage):
        self.pe = pe
        self.uc = Uc(UC_ARCH_X86, UC_MODE_64)
        pe.map_into(self.uc)
        self.uc.mem_map(SYNTH_BASE, SYNTH_SIZE, UC_PROT_ALL)
        self.uc.mem_map(SCRATCH_BASE, SCRATCH_SIZE, UC_PROT_ALL)
        self.uc.mem_map(STACK_BASE, STACK_SIZE, UC_PROT_ALL)
        self.uc.mem_write(SENTINEL, b"\xc3")
        self._scratch_next = SCRATCH_BASE
        self._tramp_next = SYNTH_BASE + 0x20
        self._hooked_stubs: set[int] = set()
        self._cur_stubs: dict[int, object] = {}
        self._cur_tramps: dict[int, object] = {}
        self._restores: list[tuple[int, bytes]] = []
        self._hook_error: Exception | None = None
        self.sentinel_hit = False
        self.calls: list[dict] = []
        self.labels: dict[int, str] = {}
        self.reset_state()
        self.uc.hook_add(UC_HOOK_CODE, self._on_synth_code,
                         begin=SYNTH_BASE, end=SYNTH_BASE + SYNTH_SIZE - 1)

    def reset_state(self) -> None:
        self.calls = []
        self.tmap_values: dict[tuple[int, int], int] = {}
        self.tset_stub_state: dict[int, list[int]] = {}
        self.tmap_find_result: dict[tuple[int, int], int] = {}
        self.progress_ptr = 0
        self.souls: dict[int, int] = {}
        self.rate_by_progress: dict[int, int] = {}
        self.final_level_flag = 0
        self.challenge_count = 0
        self.flag_satisfied = 0
        self.level_data_by_level: dict[int, int] = {}
        self.recent_gate_override = None
        self.stub_boundaries: list[str] = []

    # memory helpers
    def w8(self, va, v): self.uc.mem_write(va, struct.pack("<B", v & 0xFF))
    def w16(self, va, v): self.uc.mem_write(va, struct.pack("<H", v & 0xFFFF))
    def w32(self, va, v): self.uc.mem_write(va, struct.pack("<I", v & MASK32))
    def w64(self, va, v): self.uc.mem_write(va, struct.pack("<Q", v & MASK64))
    def w32f(self, va, x): self.w32(va, f32bits(x))
    def r8(self, va): return self.uc.mem_read(va, 1)[0]
    def r16(self, va): return struct.unpack("<H", self.uc.mem_read(va, 2))[0]
    def r32(self, va): return struct.unpack("<I", self.uc.mem_read(va, 4))[0]
    def r32s(self, va): return s32(self.r32(va))
    def r32f(self, va): return bitsf32(self.r32(va))
    def r64(self, va): return struct.unpack("<Q", self.uc.mem_read(va, 8))[0]
    def reg(self, r): return self.uc.reg_read(r)
    def label(self, va, name): self.labels[va] = name; return va
    def label_of(self, v): return "NULL" if v == 0 else self.labels.get(v, f"ptr_0x{v:x}")

    def alloc(self, size: int, align: int = 16) -> int:
        off = (self._scratch_next + align - 1) & ~(align - 1)
        self._scratch_next = off + max(size, 8)
        if self._scratch_next > SCRATCH_BASE + SCRATCH_SIZE:
            raise RuntimeError("scratch exhausted")
        self.uc.mem_write(off, b"\x00" * max(size, 8))
        return off

    def patch_bytes(self, va, data):
        old = bytes(self.uc.mem_read(va, len(data)))
        self._restores.append((va, old))
        self.uc.mem_write(va, data)

    def restore_patches(self):
        for va, old in reversed(self._restores):
            self.uc.mem_write(va, old)
        self._restores.clear()

    def prepare(self):
        self._cur_stubs = {}
        self._cur_tramps = {}
        self._restores = []
        self._hook_error = None
        self.sentinel_hit = False
        self.calls = []
        self.labels = {}
        self.reset_state()

    def set_stub(self, va: int, handler):
        self._cur_stubs[va] = handler
        if va not in self._hooked_stubs:
            def cb(uc, address, size, user_data, _va=va):
                h = self._cur_stubs.get(_va)
                if h is not None:
                    self._invoke_handler(h)
            self.uc.hook_add(UC_HOOK_CODE, cb, begin=va, end=va)
            self._hooked_stubs.add(va)

    def new_tramp(self, handler):
        addr = self._tramp_next
        self._tramp_next += 0x10
        if addr >= SENTINEL - 0x10:
            raise RuntimeError("trampolines exhausted")
        self.uc.mem_write(addr, b"\xc3")
        self._cur_tramps[addr] = handler
        return addr

    def _invoke_handler(self, handler):
        uc = self.uc
        try:
            rsp = uc.reg_read(UC_X86_REG_RSP)
            ret = struct.unpack("<Q", bytes(uc.mem_read(rsp, 8)))[0]
            result = handler(uc, self)
            uc.reg_write(UC_X86_REG_RSP, (rsp + 8) & MASK64)
            if result is not None:
                uc.reg_write(UC_X86_REG_RAX, int(result) & MASK64)
            uc.reg_write(UC_X86_REG_RIP, ret)
        except Exception as exc:
            self._hook_error = exc
            uc.emu_stop()

    def _on_synth_code(self, uc, address, size, user_data):
        if address == SENTINEL:
            self.sentinel_hit = True
            uc.emu_stop()
            return
        handler = self._cur_tramps.get(address)
        if handler is None:
            self._hook_error = RuntimeError(f"unexpected synth address 0x{address:x}")
            uc.emu_stop()
            return
        self._invoke_handler(handler)

    def run(self, entry, rcx=0, rdx=0, r8=0, r9=0, count=4_000_000, timeout_us=8_000_000):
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
        self.sentinel_hit = False
        try:
            uc.emu_start(entry, 0, timeout=timeout_us, count=count)
        except UcError as exc:
            rip = uc.reg_read(UC_X86_REG_RIP)
            raise RuntimeError(
                f"Unicorn {exc} at RIP=0x{rip:x} entry=0x{entry:x} "
                f"hook_error={self._hook_error!r} calls={self.calls[-6:]}") from exc
        if self._hook_error is not None:
            raise self._hook_error
        if not self.sentinel_hit:
            raise RuntimeError(f"no return (RIP=0x{uc.reg_read(UC_X86_REG_RIP):x})")
        return uc.reg_read(UC_X86_REG_RAX)


# ---------------------------------------------------------------------------
# Stub installation (common to every vector)
# ---------------------------------------------------------------------------

def log(emu: Emulator, **kw):
    emu.calls.append(kw)


def install_common_stubs(emu: Emulator):
    """Install deterministic stand-ins for allocators/engine containers only."""
    def free_stub(uc, e):
        log(e, stub="free_noop", rcx=hex(e.reg(UC_X86_REG_RCX)))
        return 0
    emu.set_stub(VA_FREE, free_stub)

    def fmalloc_thunk_stub(uc, e):
        # FMemory-style allocator thunk 0x1411d0190 (jmp [vtable+0x38]) reached
        # from transient TArray/group allocations (e.g. inside grouped pick
        # 0x144e2f820).  Caller-observed arguments: rdx=size, r8=alignment.
        size = e.reg(UC_X86_REG_RDX)
        align = e.reg(UC_X86_REG_R8)
        p = e.alloc(max(size, 16), max(align & 0xFFFF, 16))
        log(e, stub="fmalloc_thunk_1411d0190", size=size, align=align,
            result=hex(p))
        return p
    emu.set_stub(VA_FMALLOC_THUNK, fmalloc_thunk_stub)

    def cookie_stub(uc, e):
        # __security_check_cookie preserves the caller's RAX return value.
        return None
    emu.set_stub(VA_COOKIE_CHECK, cookie_stub)

    def memmove_stub(uc, e):
        dst, src, n = e.reg(UC_X86_REG_RCX), e.reg(UC_X86_REG_RDX), e.reg(UC_X86_REG_R8)
        if n:
            data = bytes(uc.mem_read(src, n))
            uc.mem_write(dst, data)
        log(e, stub="memmove", dst=hex(dst), src=hex(src), n=n)
        return dst
    emu.set_stub(VA_MEMMOVE_THUNK, memmove_stub)
    emu.set_stub(VA_MEMCPY_THUNK, memmove_stub)

    def grow_stub(uc, e):
        # TArray emplace/grow: ecx packs elemSize(low byte), align; rdx=TArray*,
        # r8=&capacity.  Returns old capacity == index of appended item.
        packed = e.reg(UC_X86_REG_RCX) & 0xFFFF
        elemsize = packed & 0xFF
        arr = e.reg(UC_X86_REG_RDX)
        cap_ptr = e.reg(UC_X86_REG_R8)
        old_cap = e.r32(cap_ptr)
        count = e.r32(arr + 8)
        new_cap = 4 if old_cap == 0 else (old_cap + 1) + 16 + ((old_cap + 1) * 3 >> 3)
        new_data = e.alloc(new_cap * elemsize, 16)
        old_data = e.r64(arr)
        if old_data and count:
            uc.mem_write(new_data, bytes(uc.mem_read(old_data, min(count, old_cap) * elemsize)))
        e.w64(arr, new_data)
        e.w32(arr + 0xC, new_cap)
        e.w32(cap_ptr, new_cap)
        log(e, stub="tarray_grow", elemsize=elemsize, old_cap=old_cap,
            new_cap=new_cap, old_count=count, array=hex(arr))
        return old_cap
    emu.set_stub(VA_TA_GROW, grow_stub)

    def shrink_stub(uc, e):
        # FUN_14113fd70(elemSize, align, TArray*, newCount, capPtr)
        arr = e.reg(UC_X86_REG_R8)
        new_count = s32(e.reg(UC_X86_REG_R9))
        e.w32(arr + 8, new_count)
        log(e, stub="tarray_shrink", array=hex(arr), new_count=new_count)
        return 0
    emu.set_stub(VA_TA_SHRINK, shrink_stub)

    def clear_stub(uc, e):
        arr = e.reg(UC_X86_REG_R8) if e.reg(UC_X86_REG_R8) else e.reg(UC_X86_REG_RCX)
        # Signature FUN_1411400d0(elemSize, align, count, TArray*, ...)
        # find the TArray* argument: r9 in the call observed from 0x144e31de0
        arr = e.reg(UC_X86_REG_R9)
        if arr:
            e.w32(arr + 8, 0)
        log(e, stub="tarray_clear", array=hex(arr))
        return 0
    emu.set_stub(VA_TA_CLEAR, clear_stub)

    def tset_insert_stub(uc, e):
        # 0x144e13f10(TSet*, outIdx?, record*, outBool?) for TSet<uint8>; the
        # element record's first byte is the key.  Fill sparse-array/TSet fields
        # used by inline lookups in the caller (offsets recovered from disasm).
        base = e.reg(UC_X86_REG_RCX)
        rec = e.reg(UC_X86_REG_R8)
        key = e.r8(rec)
        keys = e.tset_stub_state.setdefault(base, [])
        added = key not in keys
        if added:
            keys.append(key)
        elems = e.alloc(0xC * max(8, len(keys) + 1), 16)
        buckets = e.alloc(4 * 8, 16)
        for i in range(8):
            e.w32(buckets + i * 4, 0xFFFFFFFF)
        for i, k in enumerate(keys):
            b = k & 7
            head = e.r32(buckets + b * 4)
            e.w8(elems + i * 0xC, k)
            e.w32(elems + i * 0xC + 4, head)
            e.w32(elems + i * 0xC + 8, 0)
            e.w32(buckets + b * 4, i)
        e.w64(base + 0x00, elems)
        e.w32(base + 0x08, len(keys))
        e.w32(base + 0x34, 0)
        e.w64(base + 0x40, buckets)
        e.w32(base + 0x48, 8)
        log(e, stub="tset_insert_byte", tset=hex(base), key=key, added=added)
        return 0
    emu.set_stub(VA_TSET_INSERT, tset_insert_stub)

    def noop(name):
        def f(uc, e):
            log(e, stub=name)
            return 0
        return f
    emu.set_stub(VA_TMAP_DESTROY, noop("tmap_destroy_noop"))
    emu.set_stub(VA_TSET_DESTROY, noop("tset_destroy_noop"))
    emu.set_stub(VA_GROUP_DESTROY, noop("group_array_destroy_noop"))
    emu.set_stub(VA_SNAPSHOT_DTOR, noop("snapshot_dtor_noop"))

    # _finite IAT slot: patch to a trampoline implementing C _finite(double).
    def finite_impl(uc, e):
        d = struct.unpack("<d", (e.reg(UC_X86_REG_XMM0) & MASK64).to_bytes(8, "little"))[0]
        return 1 if math.isfinite(d) else 0
    emu.patch_bytes(VA_FINITE_IAT, struct.pack("<Q", emu.new_tramp(finite_impl)))

    # Recovered-scope helpers replaced explicitly for the vectors below.
    def get_progress_stub(uc, e):
        log(e, stub="GetProgress", this=hex(e.reg(UC_X86_REG_RCX)),
            result=hex(e.progress_ptr))
        return e.progress_ptr
    emu.set_stub(VA_GET_PROGRESS, get_progress_stub)

    def find_soul_stub(uc, e):
        this = e.reg(UC_X86_REG_RCX)
        sid = e.reg(UC_X86_REG_RDX)
        res = e.souls.get(sid, 0)
        log(e, stub="FindSoulByID", this=hex(this), soul_id=sid, result=hex(res))
        return res
    emu.set_stub(VA_FIND_SOUL, find_soul_stub)

    def rate_stub(uc, e):
        prog = e.reg(UC_X86_REG_RCX)
        res = e.rate_by_progress.get(prog, e.rate_by_progress.get(0, 0))
        log(e, stub="GetEffectiveRateStruct", progress=hex(prog), result=hex(res))
        return res
    emu.set_stub(VA_GET_EFFECTIVE_RATE, rate_stub)

    def demo_stub(uc, e):
        log(e, stub="DemoBuild_call", result=0)
        return 0
    emu.set_stub(VA_DEMO_BUILD, demo_stub)

    def refresh_stub(uc, e):
        log(e, stub="RefreshSources", this=hex(e.reg(UC_X86_REG_RCX)))
        return 0
    emu.set_stub(VA_REFRESH_SOURCES, refresh_stub)

    def final_flag_stub(uc, e):
        log(e, stub="HasFinalLevelFlag", progress=hex(e.reg(UC_X86_REG_RCX)),
            result=e.final_level_flag)
        return e.final_level_flag
    emu.set_stub(VA_HAS_FINAL_LEVEL_FLAG, final_flag_stub)

    def flag_sat_stub(uc, e):
        log(e, stub="FinalFlagSatisfied", progress=hex(e.reg(UC_X86_REG_RCX)),
            flag=e.reg(UC_X86_REG_RDX), result=e.flag_satisfied)
        return e.flag_satisfied
    emu.set_stub(VA_FINAL_FLAG_SATISFIED, flag_sat_stub)

    def tmap_find_stub(uc, e):
        m = e.reg(UC_X86_REG_RCX)
        k = e.reg(UC_X86_REG_RDX)
        ptr = e.tmap_find_result.get((m, k), 0)
        log(e, stub="TMapFind_u64_int", map=hex(m), key=k, result=hex(ptr),
            value=(e.r32s(ptr) if ptr else None))
        return ptr
    emu.set_stub(VA_TMAP_FIND, tmap_find_stub)

    def tmap_add_stub(uc, e):
        m = e.reg(UC_X86_REG_RCX)
        h = e.reg(UC_X86_REG_RDX)
        kptr = e.reg(UC_X86_REG_R8)
        k = e.r64(kptr)
        key = (m, k)
        if key not in e.tmap_find_result:
            valptr = e.alloc(8, 8)
            e.w32(valptr, 0)
            e.tmap_find_result[key] = valptr
            log(e, stub="TMapFindOrAdd_u64_int", map=hex(m), hash32=h, key=k,
                returned=hex(valptr), initial=0)
        else:
            valptr = e.tmap_find_result[key]
            log(e, stub="TMapFindOrAdd_u64_int", map=hex(m), hash32=h, key=k,
                returned=hex(valptr), initial=e.r32s(valptr))
        return valptr
    emu.set_stub(VA_TMAP_FIND_OR_ADD, tmap_add_stub)

    def snapshot_take_stub(uc, e):
        out = e.reg(UC_X86_REG_RCX)
        prog = e.reg(UC_X86_REG_RDX)
        uc.mem_write(out, b"\x00" * 0x50)
        log(e, stub="SnapshotTake", out=hex(out), progress=hex(prog))
        return out
    emu.set_stub(VA_SNAPSHOT_TAKE, snapshot_take_stub)

    def snapshot_diff_stub(uc, e):
        out = e.reg(UC_X86_REG_RCX)
        sid = e.reg(UC_X86_REG_RDX)
        uc.mem_write(out, b"\x00" * 0x18)
        e.w64(out, sid)
        log(e, stub="SnapshotDiff", out=hex(out), soul_id=sid,
            old_snap=hex(e.reg(UC_X86_REG_R8)), new_snap=hex(e.reg(UC_X86_REG_R9)))
        return out
    emu.set_stub(VA_SNAPSHOT_DIFF, snapshot_diff_stub)

    def set_coin_stub(uc, e):
        # Real 0x144e12810 (thunk to 0x144e12820) clamps arg2 to
        # [0, max] where max = [progress+0x2d0]+0xe4 or INT_MAX, writes
        # [progress+0x238], and broadcasts a coin-change event.  The stub
        # reproduces the clamp/write only and logs the event-capable boundary.
        prog = e.reg(UC_X86_REG_RCX)
        arg = s32(e.reg(UC_X86_REG_RDX))
        old = e.r32s(prog + 0x238)
        max_field = e.r64(prog + 0x2D0)
        coin_max = e.r32s(max_field + 0xE4) if max_field else 0x7FFFFFFF
        new_coins = min(arg, coin_max)
        if new_coins < 0:
            new_coins = 0
        e.w32(prog + 0x238, new_coins)
        log(e, stub="SetCoin_144e12810", progress=hex(prog), old_coin=old,
            arg=arg, coin_max=coin_max, new_coin=new_coins)
        return None
    emu.set_stub(VA_SET_COIN, set_coin_stub)

    def grant_key_stub(uc, e):
        log(e, stub="GrantKeyItem", this=hex(e.reg(UC_X86_REG_RCX)),
            key_id=hex(e.reg(UC_X86_REG_RDX)))
        return 0
    emu.set_stub(VA_GRANT_KEY_ITEM, grant_key_stub)

    def set_dirty_stub(uc, e):
        log(e, stub="AfterAcquireStateUpdate_144e32490",
            this=hex(e.reg(UC_X86_REG_RCX)), arg=e.reg(UC_X86_REG_RDX))
        return 0
    emu.set_stub(VA_SET_DIRTY, set_dirty_stub)

    def broadcast_stub(uc, e):
        rcx = e.reg(UC_X86_REG_RCX)
        rdx = e.reg(UC_X86_REG_RDX)
        payload = e.r64(rdx) if rdx else 0
        log(e, stub="BroadcastSoulAcquired", delegate=hex(rcx), arg_ptr=hex(rdx),
            soul_ptr=hex(payload))
        return 0
    emu.set_stub(VA_BROADCAST, broadcast_stub)

    def progress_after_stub(uc, e):
        log(e, stub="ProgressAfterAcquire_144e06500",
            progress=hex(e.reg(UC_X86_REG_RCX)))
        return 0
    emu.set_stub(VA_PROGRESS_AFTER, progress_after_stub)


def install_draw_extras(emu: Emulator):
    def level_data_stub(uc, e):
        prog = e.reg(UC_X86_REG_RCX)
        level = s32(e.reg(UC_X86_REG_RDX))
        ptr = e.level_data_by_level.get(level, 0)
        log(e, stub="GetLevelData", progress=hex(prog), level=level, result=hex(ptr))
        return ptr
    emu.set_stub(VA_GET_LEVEL_DATA, level_data_stub)

    def challenge_count_stub(uc, e):
        log(e, stub="ChallengeProgressCount", source=hex(e.reg(UC_X86_REG_RCX)),
            result=e.challenge_count)
        return e.challenge_count
    emu.set_stub(VA_CHALLENGE_COUNT, challenge_count_stub)

    def sparse_copy_stub(uc, e):
        # Used only inside eligibility's challenge-count branch; vectors avoid it.
        log(e, stub="SparseArrayCopy_14115d520")
        return 0
    emu.set_stub(VA_SPARSE_BITS_COPY, sparse_copy_stub)


# ---------------------------------------------------------------------------
# Object / map builders
# ---------------------------------------------------------------------------

def make_rate_struct(e: Emulator, multiplier: float, progress: int) -> int:
    r = e.alloc(0x60)
    e.w32f(r + 0x40, multiplier)
    e.rate_by_progress[progress] = r
    return r


def make_progress(e: Emulator, *, level=1, phase=1, coins=0, final_flag=0) -> int:
    p = e.alloc(0x380)
    e.w32(p + 0x19c, level)
    e.w32(p + 0x274, phase)
    e.w32(p + 0x238, coins)
    p = e.label(p, "progress")
    e.progress_ptr = p
    e.final_level_flag = final_flag
    make_rate_struct(e, 1.0, p)
    return p


def make_soul(e: Emulator, *,
              enabled=1, category=0, required_coin=100, multiplier=1.0,
              recent_gate=b"\x00" * 0x38, reward_loops_zero=True) -> int:
    s = e.alloc(0x240)
    s = e.label(s, "soul")
    e.w8(s + 0x30, enabled)
    e.w8(s + 0x3C, category)
    e.w32(s + 0xF0, required_coin)
    # reward entry arrays at 0x168/0x170, 0x178/0x180 and key items 0x190/0x198
    # remain zero -> loops skipped; key item parser never resolves.
    uc = e.uc
    uc.mem_write(s + 0x1D8, recent_gate)
    return s


def make_spawn_gate(**overrides) -> bytes:
    # 0x144e36370 accepts (returns true -> skip this+0x108 append) when
    # |float - 1.0f| <= eps and +4/+8/+c == 0 and +0x10 <= 0 and +0x30 == 0.
    # Setting bytes at +4 nonzero forces return false -> append id.
    b = bytearray(0x38)
    struct.pack_into("<f", b, 0, 1.0)
    for k, v in overrides.items():
        if k == "float0":
            struct.pack_into("<f", b, 0, v)
        elif k == "dword":
            struct.pack_into("<i", b, 4, v)
        elif k == "offset":
            off, val = v
            struct.pack_into("<i", b, off, val)
    return bytes(b)


def make_spot_object(e: Emulator, *, obj_id: int, enabled=1, category=0,
                     required_coin=10, weight=10, group_key=0, mode=0,
                     min_level=1, stage_list=(), min_phase=1,
                     challenge_gate=0, required_soul_ids=(), required_flag=0,
                     final_gate=0, appearon_flag=0, appearon=()) -> int:
    o = e.alloc(0x220)
    e.w8(o + 0x30, enabled)
    e.w64(o + 0x34, obj_id)
    e.w8(o + 0x3C, category)
    e.w32(o + 0xF0, required_coin)
    e.w32(o + 0xF4, weight)
    e.w64(o + 0xF8, group_key)
    e.w8(o + 0x100, mode)
    e.w32(o + 0x108, min_level)
    if stage_list:
        p = e.alloc(4 * len(stage_list))
        for i, v in enumerate(stage_list):
            e.w32(p + 4 * i, v)
        e.w64(o + 0x110, p)
        e.w32(o + 0x118, len(stage_list))
    e.w32(o + 0x120, min_phase)
    e.w32(o + 0x124, challenge_gate)
    if required_soul_ids:
        p = e.alloc(8 * len(required_soul_ids))
        for i, v in enumerate(required_soul_ids):
            e.w64(p + 8 * i, v)
        e.w64(o + 0x128, p)
        e.w32(o + 0x130, len(required_soul_ids))
    e.w64(o + 0x138, required_flag)
    e.w8(o + 0x140, appearon_flag)
    e.w64(o + 0x198, final_gate)
    if appearon:
        p = e.alloc(len(appearon))
        for i, v in enumerate(appearon):
            e.w8(p + i, v)
        e.w64(o + 0x148, p)
        e.w32(o + 0x150, len(appearon))
    return o


def install_spot_map(e: Emulator, this: int, objs: list[int]) -> None:
    """Build the sparse map at this+0x320 exactly as iterated by 0x141149f80.

    Layout from disassembly: elements ptr +0, sparse count +8, inline bit array
    +0x10..0x1f, bit-array ptr +0x20, NumBits +0x28, MaxBits +0x2c, first free
    +0x30, free count +0x34, hash ptr +0x40, hash size +0x48.  Entry stride 0x18
    with object pointer at +8.
    """
    m = this + 0x320
    n = len(objs)
    elems = e.alloc(0x18 * max(n, 1))
    for i, o in enumerate(objs):
        e.w64(elems + i * 0x18, i + 1)
        e.w64(elems + i * 0x18 + 8, o)
    e.w64(m + 0x00, elems)
    e.w32(m + 0x08, n)
    words = [0, 0, 0, 0]
    for i in range(n):
        words[i // 32] |= 1 << (i % 32)
    for i, w in enumerate(words):
        e.w32(m + 0x10 + i * 4, w)
    e.w64(m + 0x20, 0)
    e.w32(m + 0x28, n)
    e.w32(m + 0x2C, 0x80)
    e.w32(m + 0x30, 0xFFFFFFFF)
    e.w32(m + 0x34, 0)
    e.w64(m + 0x38, 0)
    e.w64(m + 0x40, 0)
    e.w32(m + 0x48, 0)


def make_level_data(e: Emulator, *, limit=0, weight_cap=100, byte_list=()) -> int:
    ld = e.alloc(0x80)
    e.w32(ld + 0x58, limit)
    e.w32(ld + 0x5C, weight_cap)
    if byte_list:
        p = e.alloc(len(byte_list))
        for i, b in enumerate(byte_list):
            e.w8(p + i, b)
        e.w64(ld + 0x60, p)
        e.w32(ld + 0x68, len(byte_list))
    return ld


def setup_draw_world(e: Emulator, *, level=1, phase=1, final_flag=0):
    this = e.alloc(0x600)
    this = e.label(this, "this")
    e.w8(this + 0x3C0, 1)
    e.w8(this + 0x3C1, 0)
    progress = make_progress(e, level=level, phase=phase, coins=0, final_flag=final_flag)
    return this, progress


def read_out_records(e: Emulator, out_tarray: int) -> list[dict]:
    ptr = e.r64(out_tarray)
    count = e.r32s(out_tarray + 8)
    recs = []
    for i in range(count):
        b = ptr + i * 0xC
        recs.append({"byte": e.r8(b), "id": e.r64(b + 4),
                     "raw_hex": bytes(e.uc.mem_read(b, 0xC)).hex()})
    return recs


# ---------------------------------------------------------------------------
# Vector runner
# ---------------------------------------------------------------------------

def run_draw_vector(emu: Emulator, vid: str, desc: str, *, param3: int, seed: int,
                    spots: list[int], level_bytes=(), limit=0, weight_cap=100,
                    level=1, phase=1, final_flag=0, expected=None) -> dict:
    emu.prepare()
    install_common_stubs(emu)
    install_draw_extras(emu)
    this, progress = setup_draw_world(emu, level=level, phase=phase,
                                      final_flag=final_flag)
    install_spot_map(emu, this, spots)
    ld = make_level_data(emu, limit=limit, weight_cap=weight_cap,
                         byte_list=level_bytes)
    emu.level_data_by_level[level] = ld
    state = emu.alloc(8)
    emu.w32(state, seed)
    emu.w32(state + 4, seed)
    out = emu.alloc(0x20)
    rax = emu.run(VA_DRAW_ASSIGNMENTS, rcx=this, rdx=out,
                  r8=param3, r9=state)
    recs = read_out_records(emu, out)
    final_state = emu.r32(state + 4)
    calls = list(emu.calls)
    stub_names = sorted({c.get("stub") for c in calls if c.get("stub")})
    result = {
        "id": vid, "description": desc,
        "entry": f"0x{VA_DRAW_ASSIGNMENTS:x}",
        "inputs": {
            "param3_byte": param3, "seed_state": seed, "level": level,
            "phase": phase, "final_level_flag": final_flag,
            "level_data": {"limit": limit, "weight_cap": weight_cap,
                           "bytes": list(level_bytes)},
            "spots": [{"id": emu.r64(s + 0x34), "category": emu.r8(s + 0x3C),
                       "weight": emu.r32s(s + 0xF4),
                       "group_key": emu.r64(s + 0xF8),
                       "mode": emu.r8(s + 0x100),
                       "enabled": emu.r8(s + 0x30),
                       "min_level": emu.r32s(s + 0x108),
                       "min_phase": emu.r32s(s + 0x120),
                       "appearon_flag": emu.r8(s + 0x140),
                       "stage_list": ([emu.r32(emu.r64(s + 0x110) + 4 * i)
                                       for i in range(emu.r32s(s + 0x118))]
                                      if emu.r64(s + 0x110) else []),
                       "appearon": [emu.r8(emu.r64(s + 0x148) + i)
                                    for i in range(emu.r32s(s + 0x150))]}
                      for s in spots],
        },
        "output_records": recs,
        "final_state": final_state,
        "final_state_hex": f"0x{final_state:08x}",
        "rax": hex(rax),
        "stub_names": stub_names,
        "call_count": len(calls),
    }
    if expected is not None:
        got_bi = [(r["byte"], r["id"]) for r in recs]
        exp_bi = [(r["byte"], r["id"]) for r in expected["records"]]
        assert got_bi == exp_bi, (vid, got_bi, exp_bi)
        assert final_state == expected["final_state"], (vid, final_state, expected["final_state"])
        result["assertions"] = "passed"
    return result


# Independent Python model of 0x144e2c080 (for expected vectors and tests).
def model_draw(param3, seed, spots, level_bytes, limit, weight_cap, level, phase):
    state = seed
    recs = []
    assigned = set()

    def step_index(n):
        nonlocal state
        state = lcg_step(state)
        return lcg_index(state, n)

    # Pass 1: AppearOn objects.  Modes: 0 accepted iff param3!=0, 1 accepted
    # iff param3==0 (param3 ^ 1), 2 always, 3/other rejected.
    for sp in spots:
        if not sp.get("enabled", 1):
            continue
        if sp.get("appearon_flag", 0) == 0 or not sp.get("appearon"):
            continue
        m = sp["mode"]
        if m == 0:
            ok = param3 != 0
        elif m == 1:
            ok = (param3 ^ 1) != 0
        elif m == 2:
            ok = True
        else:
            ok = False
        if not ok:
            continue
        if level < sp.get("min_level", 1) or phase < sp.get("min_phase", 1):
            continue
        if sp.get("stage_list") and level not in sp["stage_list"]:
            continue
        distinct = []
        for b in sp["appearon"]:
            if b != 0 and b not in distinct:
                distinct.append(b)
        if not distinct:
            continue
        idx = 0 if len(distinct) < 2 else step_index(len(distinct))
        chosen = distinct[idx]
        recs.append({"byte": chosen, "id": sp.get("obj_id", sp.get("id"))})
        assigned.add(chosen)

    if param3 != 0:
        lvl_bytes = []
        for b in level_bytes:
            if b != 0 and b not in assigned and b not in lvl_bytes:
                lvl_bytes.append(b)
        n = len(lvl_bytes)
        # forward Fisher-Yates with rem = n-i
        i = 0
        rem = n
        while i < n - 1:
            j = i + step_index(rem)
            lvl_bytes[i], lvl_bytes[j] = lvl_bytes[j], lvl_bytes[i]
            i += 1
            rem -= 1
        lim = min(limit, n)
        lim = lim if lim > 0 else 0
        cap = min(weight_cap, 100)
        cap = cap if cap > 0 else 0
        A, B = [], []
        for sp in spots:
            if not sp.get("enabled", 1):
                continue
            if sp.get("weight", 0) <= 0:
                continue
            if sp.get("appearon_flag", 0) != 0 or sp.get("appearon"):
                continue
            if sp.get("mode") not in (0, 2):
                continue
            if level < sp.get("min_level", 1) or phase < sp.get("min_phase", 1):
                continue
            if sp.get("stage_list") and level not in sp["stage_list"]:
                continue
            cat = sp.get("category", 0)
            if cat == 0:
                A.append(sp)
            elif cat == 1:
                B.append(sp)
        for i in range(lim):
            if not A and not B:
                break
            roll = step_index(100)
            chosen = None
            if roll < cap:
                if A:
                    chosen, A = pick_uniform_group(A, step_index)
                else:
                    chosen, B = pick_weighted_b(B, step_index)
            else:
                if B:
                    chosen, B = pick_weighted_b(B, step_index)
                elif A:
                    chosen, A = pick_uniform_group(A, step_index)
            if chosen is None:
                break
            recs.append({"byte": lvl_bytes[i],
                         "id": chosen.get("obj_id", chosen.get("id"))})
    return recs, state


def pick_weighted_b(B, step):
    total = sum(max(0, sp.get("weight", 0)) for sp in B)
    if total <= 0:
        return None, B
    roll = step(total)
    chosen_i = None
    for i, sp in enumerate(B):
        w = max(0, sp.get("weight", 0))
        if roll < w:
            chosen_i = i
            break
        roll -= w
    if chosen_i is None:
        chosen_i = len(B) - 1
    chosen = B[chosen_i]
    return chosen, B[:chosen_i] + B[chosen_i + 1:]


def pick_uniform_group(A, step):
    """0x144e2f820 grouped uniform pick: group_key==0 -> own group, else merge
    by key; group weight = max(member weights); roll over sum of group weights,
    then uniform roll over the chosen group's members (always consumes the
    second LCG step when member count >= 1)."""
    groups = []
    for idx, sp in enumerate(A):
        key = sp.get("group_key", 0)
        grp = None
        if key != 0:
            for g in groups:
                if g["key"] == key:
                    grp = g
                    break
        if grp is None:
            grp = {"key": key, "members": [], "weight": 0}
            groups.append(grp)
        grp["members"].append(idx)
        w = max(0, sp.get("weight", 0))
        if w > grp["weight"]:
            grp["weight"] = w
    total = sum(g["weight"] for g in groups)
    if total <= 0:
        return None, A
    roll = step(total)
    chosen_g = None
    for g in groups:
        if roll < g["weight"]:
            chosen_g = g
            break
        roll -= g["weight"]
    if chosen_g is None:
        return None, A
    cnt = len(chosen_g["members"])
    mi = step(cnt) if cnt > 0 else 0
    ai = chosen_g["members"][mi]
    chosen = A[ai]
    return chosen, A[:ai] + A[ai + 1:]


# ---------------------------------------------------------------------------
# BuildSearchAssignments wrapper vector (0x144e2a3f0)
# ---------------------------------------------------------------------------

def _ensure_draw_entry_hook(emu: Emulator) -> None:
    if getattr(emu, "_p06_draw_entry_hook", False):
        return

    def cb(uc, address, size, user_data):
        cap = getattr(emu, "_p06_draw_capture", None)
        if cap is None:
            return
        r9 = uc.reg_read(UC_X86_REG_R9)
        cap["calls"] += 1
        cap["seed_ptr"] = r9
        if r9:
            cap["seed_pair"] = [emu.r32(r9), emu.r32(r9 + 4)]
        cap["rcx"] = uc.reg_read(UC_X86_REG_RCX)
        cap["rdx"] = uc.reg_read(UC_X86_REG_RDX)
        cap["r8"] = uc.reg_read(UC_X86_REG_R8)

    emu.uc.hook_add(UC_HOOK_CODE, cb, begin=VA_DRAW_ASSIGNMENTS,
                    end=VA_DRAW_ASSIGNMENTS)
    emu._p06_draw_entry_hook = True


def run_build_vector(emu: Emulator, vid: str, desc: str, *, param3: int,
                     rand_value: int, spots: list[dict], level_bytes=(),
                     limit: int = 0, weight_cap: int = 100, level: int = 1,
                     phase: int = 1, prev_present: bool = True,
                     demo_byte: int = 0, slot_values=None,
                     expected=None) -> dict:
    """Execute the real BuildSearchAssignments body with post-draw semantic
    callees (0x144e291f0/0x144e27e50/0x144c67fe0/0x144e30f80/0x144e33a40)
    replaced by logged stubs; rand() is a patched IAT trampoline."""
    slot_values = dict(slot_values or {})
    emu.prepare()
    install_common_stubs(emu)
    install_draw_extras(emu)
    _ensure_draw_entry_hook(emu)

    rand_state = {"calls": 0}

    def rand_handler(uc, e):
        rand_state["calls"] += 1
        log(e, stub="crt_rand", result=rand_value)
        return rand_value
    emu.patch_bytes(VA_CRT_RAND_IAT, struct.pack("<Q", emu.new_tramp(rand_handler)))

    this, _progress = setup_draw_world(emu, level=level, phase=phase)
    emu.w8(this + 0x3C1, demo_byte)
    spot_vas = [make_spot_object(emu, **kw) for kw in spots]
    install_spot_map(emu, this, spot_vas)
    ld = make_level_data(emu, limit=limit, weight_cap=weight_cap,
                         byte_list=level_bytes)
    emu.level_data_by_level[level] = ld

    prev_obj = 0
    if prev_present:
        prev_obj = emu.alloc(0x40, 16)
        emu.w64(this + 0x190, prev_obj)
    prev_before = emu.r64(this + 0x190)

    out = emu.alloc(0x20)
    new_assign = emu.alloc(0x100, 16)
    capture = {"calls": 0, "seed_ptr": 0, "seed_pair": None,
               "rcx": 0, "rdx": 0, "r8": 0}
    events = {
        "construct_calls": [], "entry_inserts": [], "map_lookups": [],
        "finalize": None, "reapply": [], "ref_add": [], "ref_release": [],
        "optional_init": [], "container_reset": [], "container_rekey": [],
        "container_rebuild": [], "refresh_sources": [], "demo_build": [],
    }
    new_ptr = {"value": new_assign}

    def stub_construct(uc, e):
        events["construct_calls"].append({
            "this": hex(e.reg(UC_X86_REG_RCX)),
            "rdx": e.reg(UC_X86_REG_RDX), "r8": e.reg(UC_X86_REG_R8),
            "r9": e.reg(UC_X86_REG_R9),
        })
        return new_ptr["value"]
    emu.set_stub(VA_BUILD_CONSTRUCT, stub_construct)
    emu.set_stub(VA_BUILD_OPTIONAL_INIT,
                 lambda uc, e: (events["optional_init"].append(
                     hex(e.reg(UC_X86_REG_RCX))), 0)[1])
    emu.set_stub(VA_BUILD_CONTAINER_RESET,
                 lambda uc, e: (events["container_reset"].append(
                     hex(e.reg(UC_X86_REG_RCX))), 0)[1])
    emu.set_stub(VA_BUILD_CONTAINER_REBUILD,
                 lambda uc, e: (events["container_rebuild"].append(
                     hex(e.reg(UC_X86_REG_RCX))), 0)[1])
    emu.set_stub(VA_BUILD_CONTAINER_REKEY,
                 lambda uc, e: (events["container_rekey"].append(
                     hex(e.reg(UC_X86_REG_RCX))), 0)[1])

    def stub_entry_insert(uc, e):
        pair_ptr = e.reg(UC_X86_REG_R8)
        rec_ptr = e.r64(pair_ptr)
        events["entry_inserts"].append({
            "container": hex(e.reg(UC_X86_REG_RCX)),
            "record_ptr": hex(rec_ptr),
            "byte": e.r8(rec_ptr),
            "id": hex(e.r64(rec_ptr + 4)),
        })
        log(e, stub="BuildEntryInsert_144e27e50", record=hex(rec_ptr),
            byte=e.r8(rec_ptr), id=e.r64(rec_ptr + 4))
        return 0
    emu.set_stub(VA_BUILD_ENTRY_INSERT, stub_entry_insert)

    slots = {}
    for k, v in slot_values.items():
        sl = emu.alloc(8, 8)
        emu.w64(sl, v & MASK64)
        slots[k] = sl

    def stub_map_find(uc, e):
        key = e.reg(UC_X86_REG_RDX)
        res = slots.get(key, 0)
        events["map_lookups"].append({
            "map": hex(e.reg(UC_X86_REG_RCX)), "key": key,
            "found_ptr": hex(res),
            "value": hex(e.r64(res)) if res else None,
        })
        log(e, stub="BuildMapFind_144c67fe0", key=key, result=hex(res))
        return res
    emu.set_stub(VA_BUILD_MAP_FIND, stub_map_find)

    def stub_finalize(uc, e):
        arr = e.reg(UC_X86_REG_R8)
        ptr = e.r64(arr)
        cnt = e.r32s(arr + 8)
        vals = [e.r64(ptr + i * 8) for i in range(cnt)] if ptr and cnt > 0 else []
        events["finalize"] = {
            "this": hex(e.reg(UC_X86_REG_RCX)),
            "assign": hex(e.reg(UC_X86_REG_RDX)),
            "count": cnt, "values": [hex(v) for v in vals],
            "r9": e.reg(UC_X86_REG_R9),
        }
        log(e, stub="BuildFinalize_144e30f80", assign=hex(e.reg(UC_X86_REG_RDX)),
            count=cnt, values=[hex(v) for v in vals])
        return 0
    emu.set_stub(VA_BUILD_FINALIZE, stub_finalize)

    def stub_reapply(uc, e):
        events["reapply"].append({"this": hex(e.reg(UC_X86_REG_RCX)),
                                  "prev": hex(e.reg(UC_X86_REG_RDX))})
        log(e, stub="BuildReapply_144e33a40", prev=hex(e.reg(UC_X86_REG_RDX)))
        return 0
    emu.set_stub(VA_BUILD_REAPPLY, stub_reapply)

    def stub_ref_add(uc, e):
        events["ref_add"].append(hex(e.reg(UC_X86_REG_RCX)))
        log(e, stub="RefAdd_141402360", rcx=hex(e.reg(UC_X86_REG_RCX)))
        return e.reg(UC_X86_REG_RCX)
    emu.set_stub(VA_REF_ADD, stub_ref_add)

    def stub_ref_release(uc, e):
        events["ref_release"].append(hex(e.reg(UC_X86_REG_RCX)))
        log(e, stub="RefRelease_1414d0a20", rcx=hex(e.reg(UC_X86_REG_RCX)))
        return 0
    emu.set_stub(VA_REF_RELEASE, stub_ref_release)

    emu._p06_draw_capture = capture
    try:
        rax = emu.run(VA_BUILD_SEARCH, rcx=this, rdx=out, r8=param3, r9=0)
    finally:
        emu._p06_draw_capture = None

    recs = read_out_records(emu, out)
    after_190 = emu.r64(this + 0x190)
    calls = list(emu.calls)
    events["refresh_sources"] = [c for c in calls if c.get("stub") == "RefreshSources"]
    events["demo_build"] = [c for c in calls if c.get("stub") == "DemoBuild_call"]

    result = {
        "id": vid, "description": desc,
        "entry": f"0x{VA_BUILD_SEARCH:x}",
        "inputs": {
            "param3_byte": param3, "rand_value": rand_value,
            "prev_present": prev_present, "demo_byte_3c1": demo_byte,
            "level": level, "phase": phase,
            "level_data": {"limit": limit, "weight_cap": weight_cap,
                           "bytes": list(level_bytes)},
            "spots": spots,
            "slot_values": {str(k): hex(v) for k, v in slot_values.items()},
        },
        "outputs": {
            "return_is_out": rax == out,
            "rand_calls": rand_state["calls"],
            "draw_capture_calls": capture["calls"],
            "draw_seed_pair_hex": ([f"0x{x:08x}" for x in capture["seed_pair"]]
                                   if capture["seed_pair"] else None),
            "draw_seed_ptr_is_stack": bool(capture["seed_ptr"]),
            "draw_args": {"rcx_is_this": capture["rcx"] == this,
                          "rdx_is_out": capture["rdx"] == out,
                          "r8_byte": capture["r8"]},
            "records": recs,
            "prev_assignment_before": hex(prev_before),
            "assignment_after": hex(after_190),
            "assignment_replaced": after_190 == new_assign,
            "construct_calls": events["construct_calls"],
            "entry_inserts": events["entry_inserts"],
            "map_lookups": events["map_lookups"],
            "finalize": events["finalize"],
            "reapply": events["reapply"],
            "ref_add": events["ref_add"],
            "ref_release": events["ref_release"],
            "optional_init": events["optional_init"],
            "container_reset": events["container_reset"],
            "container_rekey": events["container_rekey"],
            "container_rebuild": events["container_rebuild"],
            "refresh_sources_calls": len(events["refresh_sources"]),
            "demo_build_calls": len(events["demo_build"]),
            "stub_names": sorted({c.get("stub") for c in calls if c.get("stub")}),
            "call_count": len(calls),
        },
    }
    if expected is not None:
        got_records = [(r["byte"], r["id"]) for r in recs]
        assert got_records == expected["records"], (vid, got_records, expected["records"])
        assert rax == out, (vid, "return != out")
        assert rand_state["calls"] == 1, (vid, "rand calls", rand_state["calls"])
        assert capture["calls"] == 1, (vid, "draw capture", capture["calls"])
        assert capture["seed_pair"] == [rand_value, rand_value], (
            vid, capture["seed_pair"], rand_value)
        assert capture["rcx"] == this and capture["rdx"] == out and capture["r8"] == param3
        assert after_190 == new_assign
        assert events["finalize"]["assign"] == hex(new_assign)
        assert events["finalize"]["values"] == expected["finalize_values"], (
            vid, events["finalize"]["values"], expected["finalize_values"])
        assert len(events["entry_inserts"]) == len(recs)
        assert len(events["map_lookups"]) == len(recs)
        assert len(events["refresh_sources"]) == expected["refresh_calls"]
        if prev_present:
            assert events["ref_add"] == [hex(prev_obj)]
            assert events["reapply"] == [{"this": hex(this), "prev": hex(prev_obj)}]
            assert events["ref_release"] == [hex(prev_obj)]
        else:
            assert events["ref_add"] == [] and events["reapply"] == []
            assert events["ref_release"] == []
        result["assertions"] = "passed"
    return result


# ---------------------------------------------------------------------------
# AcquireSoul vectors
# ---------------------------------------------------------------------------

ACQUIRE_STUB_NAMES = [
    "FindSoulByID", "GetProgress", "GetEffectiveRateStruct", "SnapshotTake",
    "SnapshotDiff", "SetCoin_144e12810", "TMapFindOrAdd_u64_int",
    "BroadcastSoulAcquired", "AfterAcquireStateUpdate_144e32490",
    "ProgressAfterAcquire_144e06500",
]


def acquire_case(emu: Emulator, vid: str, desc: str, *, soul_id=0x1001,
                 soul_present=True, soul_enabled=1, soul_category=0,
                 required_coin=100, multiplier=1.0, coins=200,
                 acquired_value=0, gate_bytes=None, recent_pre=None,
                 call_twice=False) -> dict:
    emu.prepare()
    install_common_stubs(emu)
    this = emu.label(emu.alloc(0x600), "this")
    this_base = this
    emu.w8(this + 0x3C0, 1)
    emu.w8(this + 0x3C1, 0)
    progress = make_progress(emu, level=2, phase=2, coins=coins)
    make_rate_struct(emu, multiplier, progress)
    gate = gate_bytes if gate_bytes is not None else make_spawn_gate()
    soul = make_soul(emu, enabled=soul_enabled, category=soul_category,
                     required_coin=required_coin, multiplier=multiplier,
                     recent_gate=gate)
    if soul_present:
        emu.souls[soul_id] = soul
    if acquired_value:
        # Pre-existing acquired count map entry for the non-unique reject test.
        ptr = emu.alloc(8, 8)
        emu.w32(ptr, acquired_value)
        emu.tmap_find_result[(this + 0x78, soul_id)] = ptr
    if recent_pre:
        buf = emu.alloc(8 * max(5, len(recent_pre) + 2))
        for i, v in enumerate(recent_pre):
            emu.w64(buf + 8 * i, v)
        emu.w64(this + 0x118, buf)
        emu.w32(this + 0x120, len(recent_pre))
        emu.w32(this + 0x124, len(recent_pre))
    rax = emu.run(VA_ACQUIRE_SOUL, rcx=this, rdx=soul_id)
    calls = list(emu.calls)
    tmap_val = None
    added_ptr = None
    for c in calls:
        if c.get("stub") == "TMapFindOrAdd_u64_int":
            added_ptr = int(c["returned"], 16)
            tmap_val = emu.r32s(added_ptr)
    # Read fields after execution.
    recent_ptr = emu.r64(this + 0x118)
    recent_count = emu.r32s(this + 0x120)
    recent_ids = [emu.r64(recent_ptr + i * 8) for i in range(max(0, min(recent_count, 16)))] if recent_ptr else []
    spawn_ptr = emu.r64(this + 0x108)
    spawn_count = emu.r32s(this + 0x110)
    spawn_ids = [emu.r64(spawn_ptr + i * 8) for i in range(max(0, min(spawn_count, 16)))] if spawn_ptr else []
    reduce_calls = [c for c in calls if c.get("stub") == "SetCoin_144e12810"]
    snap_calls = [c for c in calls if c.get("stub") == "SnapshotTake"]
    diff_calls = [c for c in calls if c.get("stub") == "SnapshotDiff"]
    bcast = [c for c in calls if c.get("stub") == "BroadcastSoulAcquired"]
    grant = [c for c in calls if c.get("stub") == "GrantKeyItem"]
    result = {
        "id": vid, "description": desc,
        "entry": f"0x{VA_ACQUIRE_SOUL:x}",
        "inputs": {
            "soul_id": soul_id, "soul_present": soul_present,
            "soul_enabled": soul_enabled, "soul_category": soul_category,
            "required_coin_field": required_coin, "multiplier": multiplier,
            "coins_before": coins, "acquired_count_before": acquired_value,
            "recent_before": list(recent_pre or []),
            "gate_bytes_hex": gate.hex(),
        },
        "outputs": {
            "rax": hex(rax), "coins_after": emu.r32s(progress + 0x238),
            "acquired_map_increment": tmap_val,
            "recent_ids_after": recent_ids,
            "spawn_ids_after": spawn_ids,
            "set_coin_calls": reduce_calls,
            "snapshot_take_calls": len(snap_calls),
            "snapshot_diff_calls": len(diff_calls),
            "broadcast_calls": bcast,
            "grant_key_item_calls": len(grant),
            "effective_required_coin_decision": (
                None if not reduce_calls else coins - reduce_calls[0]["new_coin"]),
        },
        "stub_names": sorted({c.get("stub") for c in calls if c.get("stub")}),
        "call_count": len(calls),
    }
    return result


# ---------------------------------------------------------------------------
# Eligibility direct vectors
# ---------------------------------------------------------------------------

def eligibility_case(emu: Emulator, vid: str, desc: str, *, obj_kwargs=None,
                     level=2, phase=3, acquired_value=0, required_acquired=None,
                     final_flag=0, flag_satisfied=0, expect=1) -> dict:
    emu.prepare()
    install_common_stubs(emu)
    this = emu.alloc(0x600)
    emu.w8(this + 0x3C0, 1)
    progress = make_progress(emu, level=level, phase=phase, coins=0,
                             final_flag=final_flag)
    obj_kwargs = dict(obj_kwargs or {})
    obj = make_spot_object(emu, obj_id=0x2001, **obj_kwargs)
    if acquired_value:
        ptr = emu.alloc(8, 8)
        emu.w32(ptr, acquired_value)
        emu.tmap_find_result[(this + 0x78, emu.r64(obj + 0x34))] = ptr
    if required_acquired:
        for sid, val in required_acquired.items():
            ptr = emu.alloc(8, 8)
            emu.w32(ptr, val)
            emu.tmap_find_result[(this + 0x78, sid)] = ptr
    emu.flag_satisfied = flag_satisfied
    rax = emu.run(VA_ELIGIBILITY, rcx=this, rdx=obj, r8=level, r9=phase)
    got = rax & 0xFF
    assert got == expect, (vid, got, expect)
    return {
        "id": vid, "description": desc, "entry": f"0x{VA_ELIGIBILITY:x}",
        "inputs": {"level": level, "phase": phase, "acquired_value": acquired_value,
                   "final_level_flag": final_flag, "flag_satisfied": flag_satisfied,
                   "object": {k: list(v) if isinstance(v, tuple) else v
                              for k, v in obj_kwargs.items()}},
        "expected_return_al": expect, "observed_return_al": got,
        "assertions": "passed",
        "stub_names": sorted({c.get("stub") for c in emu.calls if c.get("stub")}),
    }


# ---------------------------------------------------------------------------
# Full check entry point
# ---------------------------------------------------------------------------

def static_facts(pe: PEImage) -> dict:
    def entry_meta(va):
        b = pe.read(va, 32)
        b16 = pe.read(va, 16)
        return {
            "va": f"0x{va:x}", "in_text": pe.is_text(va),
            "entry32_sha256": hashlib.sha256(b).hexdigest(),
            "entry16_hex": b16.hex(),
        }

    # Decode mode-2 stage jump target evidence in draw_assignments: bytes at
    # the stage switch.  Record a disassembly slice for permanent evidence.
    md = capstone.Cs(capstone.CS_ARCH_X86, capstone.CS_MODE_64)
    stage_slice = []
    for ins in md.disasm(pe.read(0x144E2C310, 0x70), 0x144E2C310):
        stage_slice.append(f"0x{ins.address:x}: {ins.mnemonic} {ins.op_str}")

    def slice_lines(lo: int, n: int) -> list[str]:
        return [f"0x{i.address:x}: {i.mnemonic} {i.op_str}"
                for i in md.disasm(pe.read(lo, n), lo)]

    def lcg_sites(lo: int, hi: int) -> list[str]:
        hits = []
        for ins in md.disasm(pe.read(lo, hi - lo), lo):
            t = f"{ins.mnemonic} {ins.op_str}"
            if "0xbb38435" in t or "0x3619636b" in t:
                hits.append(f"0x{ins.address:x}: {t}")
        return hits

    def utf16z(va: int, max_bytes: int = 128) -> str:
        raw = pe.read(va, max_bytes)
        out = []
        for i in range(0, len(raw) - 1, 2):
            ch = raw[i] | (raw[i + 1] << 8)
            if ch == 0:
                break
            out.append(chr(ch))
        return "".join(out)

    # --- BuildSearchAssignments static evidence ---------------------------
    build_slice = slice_lines(0x144E2A3F0, 0x2B1)
    build_role_by_site = {
        0x144E2A418: "rand() via IAT 0x1468f2e28 (eax copied to seed pair)",
        0x144E2A43E: "DrawSearchAssignments(this, out, param3, &seed_pair)",
        0x144E2A458: "AddRef(prev assignment at this+0x190)",
        0x144E2A486: "construct new assignment 0x144e291f0(this,0,0x40,0)",
        0x144E2A49F: "optional init 0x14141a2a0(new) guarded by global byte",
        0x144E2A4BD: "container reset helper 0x144c6a610(this+0x140)",
        0x144E2A4ED: "container TArray clear 0x1411400d0",
        0x144E2A51C: "container sparse rebuild 0x141151160",
        0x144E2A52F: "container rekey 0x144e32f80(this+0x140) when flag bl",
        0x144E2A571: "per-record entry insert 0x144e27e50(container, 0, &pair{rec, rec+4}, 0)",
        0x144E2A5C4: "DemoBuild() probe 0x144480680 inside loop 2",
        0x144E2A5D1: "RefreshSources(this) 0x144e29da0 when 3c0!=0 and 3c1!=DemoBuild",
        0x144E2A5E0: "map find 0x144c67fe0(this+0x320, record.id)",
        0x144E2A60B: "TArray grow 0x14113f360 for mapped value array (elemSize 8)",
        0x144E2A643: "finalize 0x144e30f80(this, this+0x190, &mapped_values, 0)",
        0x144E2A66D: "reapply prev 0x144e33a40(this, prev) when prev!=0",
        0x144E2A684: "free mapped value array 0x1411c4430",
        0x144E2A691: "release prev 0x1414d0a20(prev) when prev!=0",
    }
    build_calls = []
    for ins in md.disasm(pe.read(0x144E2A3F0, 0x2B1), 0x144E2A3F0):
        if ins.mnemonic != "call":
            continue
        tgt_text = None
        if ins.op_str.startswith("0x"):
            tgt_text = f"0x{int(ins.op_str, 16):x}"
        elif "rip" in ins.op_str:
            m = re.search(r"rip ([+-]) (0x[0-9a-f]+)", ins.op_str)
            if m:
                disp = int(m.group(2), 16)
                if m.group(1) == "-":
                    disp = -disp
                ptr = ins.address + ins.size + disp
                tgt_text = f"IAT@0x{ptr:x}"
        build_calls.append({
            "site": f"0x{ins.address:x}", "target": tgt_text,
            "role": build_role_by_site.get(ins.address, ""),
        })

    seed_copy_insns = slice_lines(0x144E2A418, 0x2B)

    pe.pe.parse_data_directories(directories=[
        pefile.DIRECTORY_ENTRY["IMAGE_DIRECTORY_ENTRY_IMPORT"]])
    imports_by_slot = {}
    for entry in getattr(pe.pe, "DIRECTORY_ENTRY_IMPORT", []):
        for imp in entry.imports:
            imports_by_slot.setdefault(imp.address, {
                "dll": entry.dll.decode("ascii", "replace"),
                "symbol": imp.name.decode("ascii", "replace") if imp.name else None,
                "ordinal": imp.ordinal,
                "iat_va": f"0x{imp.address:x}",
            })
    rand_import = imports_by_slot.get(VA_CRT_RAND_IAT)
    srand_slot = 0x1468F2E40
    srand_import = imports_by_slot.get(srand_slot)
    qpc_slot = 0x1468F1B40
    qpc_import = imports_by_slot.get(qpc_slot)
    build_call_bytes = pe.read(0x144E2A418, 6)
    build_call_disp = struct.unpack("<i", build_call_bytes[2:6])[0]
    build_call_target = 0x144E2A41E + build_call_disp

    def iat_call_xrefs(slot: int) -> list[str]:
        """All `ff 15 disp32` (call qword ptr [rip+disp32]) sites targeting slot."""
        hits = []
        for sec in pe.sections:
            if sec["name"] != ".text":
                continue
            data = pe.raw[sec["raw_off"]:sec["raw_off"] + sec["raw_size"]]
            base = pe.image_base + sec["va"]
            pos = 0
            while True:
                j = data.find(b"\xff\x15", pos)
                if j < 0:
                    break
                if j + 6 <= len(data):
                    disp = struct.unpack_from("<i", data, j + 2)[0]
                    if base + j + 6 + disp == slot:
                        hits.append(f"0x{base + j:x}")
                pos = j + 1
        return hits

    rand_xrefs = iat_call_xrefs(VA_CRT_RAND_IAT)
    srand_xrefs = iat_call_xrefs(srand_slot)
    fixed_seed_va = 0x147553C98
    fixed_seed_text = utf16z(fixed_seed_va, 64)

    optional_global = {
        "va": f"0x{ADDR_BUILD_OPTIONAL_INIT_FLAG:x}",
        "disassembly_test": "cmp byte ptr [rip+0x3aee52e], r15b at 0x144e2a48b",
    }
    for sec in pe.sections:
        sec_va = pe.image_base + sec["va"]
        if sec_va <= ADDR_BUILD_OPTIONAL_INIT_FLAG < sec_va + sec["vsize"]:
            delta = ADDR_BUILD_OPTIONAL_INIT_FLAG - sec_va
            raw_bytes = pe.read(ADDR_BUILD_OPTIONAL_INIT_FLAG, 4)
            optional_global.update({
                "section": sec["name"],
                "section_raw_size": hex(sec["raw_size"]),
                "section_virtual_size": hex(sec["vsize"]),
                "offset_in_section": hex(delta),
                "in_file_backed_raw": delta < sec["raw_size"],
                "file_bytes_hex": raw_bytes.hex() if raw_bytes else None,
                "zero_initialized_bss": delta >= sec["raw_size"],
            })
            break

    return {
        "exe": {"path": str(pe.path), "size": pe.size, "sha256": pe.sha256,
                "image_base": f"0x{pe.image_base:x}"},
        "identity_ok": (pe.sha256 == EXPECTED_SHA256 and pe.size == EXPECTED_SIZE),
        "constants": {
            "default_multiplier_1f": {
                "va": f"0x{ADDR_DEFAULT_MULT_F32:x}", "value": pe.f32(ADDR_DEFAULT_MULT_F32),
                "raw": pe.read(ADDR_DEFAULT_MULT_F32, 4).hex()},
            "max_required_double": {
                "va": f"0x{ADDR_MAX_REQUIRED_F64:x}", "value": pe.f64(ADDR_MAX_REQUIRED_F64),
                "raw": pe.read(ADDR_MAX_REQUIRED_F64, 8).hex()},
            "hundred_f32": {
                "va": f"0x{ADDR_100_F32:x}", "value": pe.f32(ADDR_100_F32),
                "raw": pe.read(ADDR_100_F32, 4).hex()},
        },
        "functions": {
            "AcquireSoul_impl": dict(entry_meta(VA_ACQUIRE_SOUL),
                                     role="soul award full body (void return)"),
            "CanAcquireSoul_impl": entry_meta(VA_CAN_ACQUIRE_SOUL),
            "GetEffectiveRequiredCoin": entry_meta(VA_GET_EFFECTIVE_REQUIRED),
            "BuildSearchAssignments": entry_meta(VA_BUILD_SEARCH),
            "DrawSearchAssignments": entry_meta(VA_DRAW_ASSIGNMENTS),
            "Eligibility_144e2f600": entry_meta(VA_ELIGIBILITY),
            "DrawGroupedUniformPick": entry_meta(VA_DRAW_UNIFORM_PICK),
            "RecentAppend_144e31de0": entry_meta(VA_RECENT_APPEND),
            "SpawnGate_144e36370": entry_meta(VA_RECENT_GATE),
        },
        "stage_mode_disassembly_144e2c310": stage_slice,
        "required_coin_rounding_disassembly_144e29480": slice_lines(0x144E29480, 0xE0),
        "draw_lcg_disassembly_sites": lcg_sites(0x144E2C080, 0x144E2F480),
        "pick_lcg_disassembly_sites": lcg_sites(0x144E2F820, 0x144E2FFEA),
        "pick_weighted_tail_disassembly_144e2fea0": slice_lines(0x144E2FEA0, 0xEA),
        "build_search_disassembly_144e2a3f0": build_slice,
        "build_search_call_graph": build_calls,
        "build_search_rand_import": {
            "call_site": "0x144e2a418",
            "call_bytes": build_call_bytes.hex(),
            "computed_iat_target": f"0x{build_call_target:x}",
            "iat_slot_matches_import": build_call_target == VA_CRT_RAND_IAT,
            "import": rand_import,
            "seed_copy_disassembly_144e2a418": seed_copy_insns,
            "seed_pair_stack_offsets": ["[rsp+0x90]", "[rsp+0x94]"],
            "draw_seed_arg": "r9 = &[rsp+0x90] from lea r9,[rsp+0x90] at 0x144e2a41e",
        },
        "rand_srand_seeding_chain": {
            "rand_import": rand_import,
            "rand_iat_call_xrefs": rand_xrefs,
            "srand_iat_slot": f"0x{srand_slot:x}",
            "srand_import": srand_import,
            "srand_iat_call_xrefs": srand_xrefs,
            "game_srand_call_site": "0x144468878",
            "seeding_disassembly_144468847": slice_lines(0x144468847, 0x3E),
            "qpc_iat_slot": f"0x{qpc_slot:x}",
            "qpc_import": qpc_import,
            "fixed_seed_string": {"va": f"0x{fixed_seed_va:x}",
                                  "text": fixed_seed_text},
            "interpretation": (
                "Engine/game init checks the UTF-16 'FixedSeed' option, calls "
                "KERNEL32!QueryPerformanceCounter twice and seeds CRT srand() with "
                "the low dword of the first QPC value at 0x144468878; the low dword "
                "of the second QPC is stored via 0x1411a40c0. The FixedSeed branch "
                "at 0x144468869 passes r15d to srand() (r15d source not resolved). "
                "BuildSearchAssignments calls CRT rand() at 0x144e2a418."),
        },
        "build_search_structure": {
            "out_record_stride_bytes": 12,
            "out_record_loop_evidence": "index scaling lea rcx,[rax+rax*2]; lea r14,[rbx+rcx*4] and add rbx,0xc at 0x144e2a576/0x144e2a623",
            "seed_state_evolves_only_second_dword": "Draw 0x144e2c080 evolves state at [seed+4]; Build writes rand() eax to both [rsp+0x90] and [rsp+0x94]",
            "optional_init_global": optional_global,
            "prev_assignment_field": "this+0x190",
            "prev_lifecycle": "save prev -> AddRef 0x141402360; construct new 0x144e291f0(this,0,0x40,0) -> store this+0x190; after finalize Reapply 0x144e33a40(this,prev); free mapped array; RefRelease 0x1414d0a20(prev)",
            "container_at_this_plus_0x140": "reset ([+0x48]>1 check or 0x144c6a610; clear TArray; [+0x30]=-1; [+0x34]=0; clamp [+0x2c] to 0x80) then per-record insert 0x144e27e50; if constructed new with flag bl: [+0x48]=1 and 0x144e32f80",
            "loop2_filter": "DemoBuild compare gated by byte [this+0x3c0]!=0; mismatch [this+0x3c1]!=DemoBuild() calls 0x144e29da0(this) per record; map key = record.id ([rec+4]); value [ptr] appended only if ptr and [ptr] nonzero",
        },
        "strings_utf16": {
            "SOUL_GET_event": {"va": "0x14793d270", "text": utf16z(0x14793D270)},
            "snapshot_format": {"va": "0x14793d288", "text": utf16z(0x14793D288)},
            "list_separator": {"va": "0x146937300", "text": utf16z(0x146937300)},
            "SEARCH_COUNT": {"va": "0x14793cec8", "text": utf16z(0x14793CEC8)},
            "TOILET_SEARCH": {"va": "0x14793cee8", "text": utf16z(0x14793CEE8)},
        },
        "lcg_constants": {"mul": "0xbb38435", "add": "0x3619636b",
                          "fraction": "float((state>>9)|0x3f800000)-1.0f"},
    }


def build_vectors(emu: Emulator) -> dict:
    out = {}

    # --- AcquireSoul success and rejection vectors -------------------------
    acq = []
    r = acquire_case(emu, "acquire_01_success_round_and_broadcast",
                     "Success: base 100 * rate 1.25 -> required 125; coins 200 -> 75; "
                     "map increment 1; recent=[id]; gate false appends spawn id; broadcast; "
                     "progress after hook",
                     soul_id=0x1001, required_coin=100, multiplier=1.25, coins=200,
                     gate_bytes=make_spawn_gate(dword=1))
    assert r["outputs"]["coins_after"] == 75
    assert r["outputs"]["acquired_map_increment"] == 1
    assert r["outputs"]["recent_ids_after"] == [0x1001]
    assert r["outputs"]["spawn_ids_after"] == [0x1001]
    assert r["outputs"]["effective_required_coin_decision"] == 125
    assert r["outputs"]["snapshot_take_calls"] == 2
    assert r["outputs"]["snapshot_diff_calls"] == 1
    assert len(r["outputs"]["broadcast_calls"]) == 1
    assert r["outputs"]["broadcast_calls"][0]["soul_ptr"] != "NULL"
    acq.append(r)

    r = acquire_case(emu, "acquire_02_success_floor_33x1p5",
                     "roundpd(...,1) floor: base 33 * 1.5 = 49.5 -> effective required 49; "
                     "coins 100 -> 51",
                     soul_id=0x1002, required_coin=33, multiplier=1.5, coins=100)
    assert r["outputs"]["effective_required_coin_decision"] == 49
    assert r["outputs"]["coins_after"] == 51
    acq.append(r)

    r = acquire_case(emu, "acquire_03_success_negative_rate_fallback",
                     "negative rate multiplier fails <0 check -> fallback 1.0; base 40 -> 40",
                     soul_id=0x1003, required_coin=40, multiplier=-2.0, coins=100)
    assert r["outputs"]["effective_required_coin_decision"] == 40
    assert r["outputs"]["coins_after"] == 60
    acq.append(r)

    r = acquire_case(emu, "acquire_04_reject_missing_soul",
                     "missing soul -> no coin move, no map increment, no recent append",
                     soul_id=0x1999, soul_present=False, coins=200)
    assert r["outputs"]["coins_after"] == 200
    assert r["outputs"]["set_coin_calls"] == []
    assert r["outputs"]["recent_ids_after"] == []
    acq.append(r)

    r = acquire_case(emu, "acquire_05_reject_disabled_soul",
                     "soul+0x30==0 -> early reject",
                     soul_id=0x1004, soul_enabled=0, coins=200)
    assert r["outputs"]["coins_after"] == 200
    assert r["outputs"]["set_coin_calls"] == []
    acq.append(r)

    r = acquire_case(emu, "acquire_06_reject_already_acquired_nonunique",
                     "category 0 + acquired count map value 1 -> early reject",
                     soul_id=0x1005, soul_category=0, acquired_value=1, coins=200)
    assert r["outputs"]["coins_after"] == 200
    assert r["outputs"]["set_coin_calls"] == []
    acq.append(r)

    r = acquire_case(emu, "acquire_07_unique_ignores_acquired_map",
                     "category 1 (unique) skips acquired-count reject and succeeds",
                     soul_id=0x1006, soul_category=1, acquired_value=1,
                     required_coin=10, multiplier=1.0, coins=50)
    assert r["outputs"]["coins_after"] == 40
    assert r["outputs"]["acquired_map_increment"] == 2
    acq.append(r)

    r = acquire_case(emu, "acquire_08_reject_insufficient_coins",
                     "coins 49 < required 50 -> reject",
                     soul_id=0x1007, required_coin=50, multiplier=1.0, coins=49)
    assert r["outputs"]["coins_after"] == 49
    assert r["outputs"]["set_coin_calls"] == []
    acq.append(r)

    r = acquire_case(emu, "acquire_09_recent_cap_five",
                     "existing recent [1,2,3], append id -> [1,2,3,id] (helper 0x144e31de0)",
                     soul_id=0x1008, required_coin=0, coins=0,
                     recent_pre=[1, 2, 3])
    assert r["outputs"]["recent_ids_after"] == [1, 2, 3, 0x1008]
    acq.append(r)

    r = acquire_case(emu, "acquire_10_recent_cap_truncates",
                     "existing recent [1,2,3,4,5], append id -> [2,3,4,5,id]",
                     soul_id=0x1009, required_coin=0, coins=0,
                     recent_pre=[1, 2, 3, 4, 5])
    assert r["outputs"]["recent_ids_after"] == [2, 3, 4, 5, 0x1009]
    acq.append(r)

    r = acquire_case(emu, "acquire_11_spawn_gate_true_skips_append",
                     "zeroed 0x1d8 gate -> 0x144e36370 true -> id NOT appended to this+0x108",
                     soul_id=0x100A, required_coin=0, coins=0,
                     gate_bytes=make_spawn_gate())
    assert r["outputs"]["spawn_ids_after"] == []
    acq.append(r)

    r = acquire_case(emu, "acquire_12_spawn_gate_false_appends_append",
                     "gate dword +4 nonzero -> 0x144e36370 false -> id appended to this+0x108",
                     soul_id=0x100B, required_coin=0, coins=0,
                     gate_bytes=make_spawn_gate(dword=1))
    assert r["outputs"]["spawn_ids_after"] == [0x100B]
    acq.append(r)

    r = acquire_case(emu, "acquire_13_exact_coins_boundary",
                     "coins == required (75 == 75) succeeds; coins become 0",
                     soul_id=0x100C, required_coin=75, multiplier=1.0, coins=75)
    assert r["outputs"]["coins_after"] == 0
    assert r["outputs"]["effective_required_coin_decision"] == 75
    assert len(r["outputs"]["set_coin_calls"]) == 1
    acq.append(r)

    r = acquire_case(emu, "acquire_14_zero_required_skips_setcoin",
                     "negative base clamped to 0 -> required 0; success; SetCoin not called",
                     soul_id=0x100D, required_coin=-100, multiplier=2.0, coins=10)
    assert r["outputs"]["coins_after"] == 10
    assert r["outputs"]["set_coin_calls"] == []
    assert r["outputs"]["acquired_map_increment"] == 1
    acq.append(r)

    r = acquire_case(emu, "acquire_15_huge_required_clamps_intmax",
                     "base INT_MAX * 2.0 -> roundpd 4294967294 -> clamped to INT_MAX; "
                     "coins INT_MAX succeeds and become 0",
                     soul_id=0x100E, required_coin=0x7FFFFFFF, multiplier=2.0,
                     coins=0x7FFFFFFF)
    assert r["outputs"]["effective_required_coin_decision"] == 0x7FFFFFFF
    assert r["outputs"]["coins_after"] == 0
    acq.append(r)

    r = acquire_case(emu, "acquire_16_infinite_rate_fallback",
                     "rate +inf fails _finite -> fallback 1.0; base 60 -> required 60; "
                     "coins 100 -> 40",
                     soul_id=0x100F, required_coin=60, multiplier=float("inf"), coins=100)
    assert r["outputs"]["effective_required_coin_decision"] == 60
    assert r["outputs"]["coins_after"] == 40
    acq.append(r)

    r = acquire_case(emu, "acquire_17_negative_acquired_count_not_rejected",
                     "category 0, acquired map count -3 clamps to 0 in precheck (passes); "
                     "success increments the map value -3 -> -2",
                     soul_id=0x1010, soul_category=0, acquired_value=-3,
                     required_coin=10, multiplier=1.0, coins=50)
    assert r["outputs"]["coins_after"] == 40
    assert r["outputs"]["acquired_map_increment"] == -2
    acq.append(r)
    out["acquire_soul_vectors"] = acq

    # --- Eligibility vectors ----------------------------------------------
    elig = []
    elig.append(eligibility_case(
        emu, "elig_01_normal_pass",
        "enabled, level/phase >= mins, no challenge gate, no required list -> 1",
        obj_kwargs={"enabled": 1, "min_level": 2, "min_phase": 3}, level=2, phase=3, expect=1))
    elig.append(eligibility_case(
        emu, "elig_02_disabled",
        "enabled byte 0 -> 0",
        obj_kwargs={"enabled": 0}, expect=0))
    elig.append(eligibility_case(
        emu, "elig_03_stage_below_min",
        "level 1 < min 2 -> 0",
        obj_kwargs={"min_level": 2}, level=1, phase=3, expect=0))
    elig.append(eligibility_case(
        emu, "elig_04_stage_not_in_list",
        "stage list [1,3] excludes level 2 -> 0",
        obj_kwargs={"min_level": 1, "stage_list": (1, 3)}, level=2, phase=3, expect=0))
    elig.append(eligibility_case(
        emu, "elig_05_stage_in_list",
        "stage list [1,3] includes level 3 -> 1",
        obj_kwargs={"min_level": 1, "stage_list": (1, 3)}, level=3, phase=3, expect=1))
    elig.append(eligibility_case(
        emu, "elig_06_phase_below_min",
        "phase 2 < min 3 -> 0",
        obj_kwargs={"min_phase": 3}, level=2, phase=2, expect=0))
    elig.append(eligibility_case(
        emu, "elig_07_acquired_nonunique",
        "category 0, acquired map count 1 -> 0",
        obj_kwargs={"category": 0}, acquired_value=1, expect=0))
    elig.append(eligibility_case(
        emu, "elig_08_acquired_unique_ignored",
        "category 1, acquired map count 1 ignored -> 1",
        obj_kwargs={"category": 1}, acquired_value=1, expect=1))
    elig.append(eligibility_case(
        emu, "elig_09_required_soul_missing",
        "required soul IDs [0x77,0x88], 0x77 present, 0x88 missing -> 0",
        obj_kwargs={"required_soul_ids": (0x77, 0x88)},
        required_acquired={0x77: 1}, expect=0))
    elig.append(eligibility_case(
        emu, "elig_10_required_soul_present",
        "required soul IDs [0x77,0x88], both map counts >=1 -> 1",
        obj_kwargs={"required_soul_ids": (0x77, 0x88)},
        required_acquired={0x77: 1, 0x88: 2}, expect=1))
    elig.append(eligibility_case(
        emu, "elig_11_required_flag_false",
        "required flag 0x555, flag lookup false -> 0",
        obj_kwargs={"required_flag": 0x555}, flag_satisfied=0, expect=0))
    elig.append(eligibility_case(
        emu, "elig_12_required_flag_true",
        "required flag 0x555, flag lookup true -> 1",
        obj_kwargs={"required_flag": 0x555}, flag_satisfied=1, expect=1))
    elig.append(eligibility_case(
        emu, "elig_13_final_level_flag_gate_zero",
        "final-level flag true + obj+0x198==0 -> 1",
        obj_kwargs={"category": 1, "final_gate": 0}, final_flag=1, expect=1))
    elig.append(eligibility_case(
        emu, "elig_14_final_level_flag_gate_nonzero",
        "final-level flag true + obj+0x198!=0 -> 0",
        obj_kwargs={"category": 1, "final_gate": 1}, final_flag=1, expect=0))
    out["eligibility_vectors"] = elig

    # --- Draw vectors ------------------------------------------------------
    draw = []
    # V1 param3=0: mode0 skipped, mode1 accepted, mode2 accepted; no pass 2.
    spots = [
        dict(obj_id=0x11, category=0, weight=10, mode=1, appearon_flag=1,
             appearon=(3,), min_level=1, min_phase=1),
        dict(obj_id=0x12, category=0, weight=10, mode=0, appearon_flag=1,
             appearon=(4,), min_level=1, min_phase=1),
        dict(obj_id=0x13, category=0, weight=10, mode=2, appearon_flag=1,
             appearon=(9, 4, 9, 0), min_level=1, min_phase=1),
        dict(obj_id=0x14, category=0, weight=10, mode=1, appearon_flag=1,
             appearon=(0, 0), min_level=1, min_phase=1),
        dict(obj_id=0x15, category=0, weight=10, mode=3, appearon_flag=1,
             appearon=(8,), min_level=1, min_phase=1),
    ]
    spot_vas = [make_spot_object(emu, **kw) for kw in spots]
    seed = 0x12345678
    exp_recs, exp_state = model_draw(0, seed, spots, [], 0, 100, 1, 1)
    exp_recs0 = exp_recs
    exp_state0 = exp_state
    draw.append(run_draw_vector(
        emu, "draw_01_mode_matrix_param3_zero",
        "param3=0: mode0 rejected, mode1 accepted (bVar7^1), mode2 accepted, mode3 rejected; "
        "AppearOn distinct nonzero order-preserving [9,4]; single-byte no LCG; 2-byte consumes LCG",
        param3=0, seed=seed, spots=spot_vas, level_bytes=(), limit=0,
        weight_cap=100, level=1, phase=1,
        expected={"records": exp_recs0, "final_state": exp_state0}))

    # V2 param3=1: pass1 contains accepted modes 0/2; pass2 filters assigned
    # bytes, dedupes [1,2,1,0,5,6], shuffles, limit=2, weightCap=100 -> A.
    spots = [
        dict(obj_id=0x21, category=0, weight=10, mode=0, appearon_flag=1,
             appearon=(2,), min_level=1, min_phase=1),
        dict(obj_id=0x22, category=0, weight=10, mode=1, appearon_flag=1,
             appearon=(7,), min_level=1, min_phase=1),  # rejected param3=1
        dict(obj_id=0x23, category=0, weight=10, mode=2, appearon_flag=1,
             appearon=(3, 3, 0), min_level=1, min_phase=1),
        # Fixed A candidates key=0 (single-member groups), win candidate mode 0 or 2
        dict(obj_id=0x24, category=0, weight=10, group_key=0, mode=0,
             appearon_flag=0, min_level=1, min_phase=1),
        dict(obj_id=0x25, category=0, weight=30, group_key=0, mode=2,
             appearon_flag=0, min_level=1, min_phase=1),
        # Fixed B candidate
        dict(obj_id=0x26, category=1, weight=15, group_key=0, mode=0,
             appearon_flag=0, min_level=1, min_phase=1),
    ]
    spot_vas = [make_spot_object(emu, **kw) for kw in spots]
    seed = 0x0BADF00D
    # Need grouped A pick expected; write a local reference using stateful closure.
    def model_draw_v2():
        st = seed
        recs = []
        assigned = set()
        def step_idx(n):
            nonlocal st
            st = lcg_step(st)
            return lcg_index(st, n)
        # pass1
        for sp in spots:
            if not sp.get("appearon_flag") or not sp.get("appearon"):
                continue
            m = sp["mode"]
            ok = {0: True, 1: False, 2: True}.get(m, False)  # param3=1
            if not ok:
                continue
            distinct = []
            for b in sp["appearon"]:
                if b and b not in distinct:
                    distinct.append(b)
            if not distinct:
                continue
            idx = 0 if len(distinct) < 2 else step_idx(len(distinct))
            recs.append({"byte": distinct[idx], "id": sp["obj_id"]})
            assigned.add(distinct[idx])
        lvl = []
        for b in (1, 2, 1, 0, 5, 6):
            if b and b not in assigned and b not in lvl:
                lvl.append(b)
        n = len(lvl)
        for i in range(n - 1):
            j = i + step_idx(n - i)
            lvl[i], lvl[j] = lvl[j], lvl[i]
        A = [dict(sp) for sp in spots if sp["category"] == 0 and not sp.get("appearon") and sp["weight"] > 0 and sp["mode"] in (0, 2)]
        B = [dict(sp) for sp in spots if sp["category"] == 1 and not sp.get("appearon") and sp["weight"] > 0 and sp["mode"] in (0, 2)]
        for i in range(min(2, n)):
            roll = step_idx(100)
            # weightCap=100 => always A while A nonempty
            assert roll < 100 and A
            # grouped uniform pick: keys 0 => each own group weighted by weight
            total = sum(x["weight"] for x in A)
            r = step_idx(total)
            chosen_i = None
            for gi, g in enumerate(A):
                if r < g["weight"]:
                    chosen_i = gi; break
                r -= g["weight"]
            assert chosen_i is not None
            member = A[chosen_i]
            # group count 1 consumes second LCG step uniformly
            step_idx(1)
            recs.append({"byte": lvl[i], "id": member["obj_id"]})
            A.pop(chosen_i)
        return recs, st
    exp_recs2, exp_state2 = model_draw_v2()
    draw.append(run_draw_vector(
        emu, "draw_02_param3_one_filter_shuffle_A_priority",
        "param3=1: pass1 takes mode0/2 and inserts assigned bytes; pass2 removes assigned/zero "
        "dedupes [1,2,1,0,5,6], Fisher-Yates shuffles, limit=2, weightCap=100 -> A grouped pick "
        "(keys 0 => single-member groups; consumes roll100 + group roll + member roll)",
        param3=1, seed=seed, spots=spot_vas, level_bytes=(1, 2, 1, 0, 5, 6),
        limit=2, weight_cap=100, level=1, phase=1,
        expected={"records": exp_recs2, "final_state": exp_state2}))

    # V3 B-only weighted picks, weightCap=0 so roll100 >= cap, A empty -> B.
    spots = [
        dict(obj_id=0x31, category=1, weight=15, group_key=0, mode=0,
             appearon_flag=0, min_level=1, min_phase=1),
        dict(obj_id=0x32, category=1, weight=5, group_key=0, mode=2,
             appearon_flag=0, min_level=1, min_phase=1),
    ]
    spot_vas = [make_spot_object(emu, **kw) for kw in spots]
    seed = 0xCAFEBABE
    # Model B-only: pass1 none; shuffle [4,6,8] (n=3) consumes 2; then 2 picks
    # each consumes roll100 + roll(sum weights) (A empty -> B path).
    st = seed
    lvl = [4, 6, 8]
    for i in range(len(lvl) - 1):
        st = lcg_step(st); j = i + lcg_index(st, len(lvl) - i)
        lvl[i], lvl[j] = lvl[j], lvl[i]
    B = [dict(sp) for sp in spots]
    recs3 = []
    for i in range(min(2, len(lvl))):
        st = lcg_step(st)  # roll100
        roll100 = lcg_index(st, 100)
        assert roll100 >= 0  # weightCap=0, A empty -> B either way
        total = sum(x["weight"] for x in B)
        st = lcg_step(st); r = lcg_index(st, total)
        ci = None
        for bi, sp in enumerate(B):
            if r < sp["weight"]:
                ci = bi; break
            r -= sp["weight"]
        assert ci is not None
        chosen = B.pop(ci)
        recs3.append({"byte": lvl[i], "id": chosen["obj_id"]})
    draw.append(run_draw_vector(
        emu, "draw_03_B_weighted_only",
        "param3=1, no pass1, level bytes [4,6,8] shuffled, limit=2, weightCap=0, A empty -> "
        "B weighted by max(0,weight): consumes roll100 then second LCG roll over sum(weights)",
        param3=1, seed=seed, spots=spot_vas, level_bytes=(4, 6, 8),
        limit=2, weight_cap=0, level=1, phase=1,
        expected={"records": recs3, "final_state": st}))

    # V4 B then A fallback: weightCap=0, B has one, A has two, limit=3.
    spots = [
        dict(obj_id=0x41, category=0, weight=10, group_key=0, mode=0,
             appearon_flag=0, min_level=1, min_phase=1),
        dict(obj_id=0x42, category=0, weight=20, group_key=0, mode=2,
             appearon_flag=0, min_level=1, min_phase=1),
        dict(obj_id=0x43, category=1, weight=7, group_key=0, mode=0,
             appearon_flag=0, min_level=1, min_phase=1),
    ]
    spot_vas = [make_spot_object(emu, **kw) for kw in spots]
    seed = 0xDEADBEEF
    st = seed
    lvl = [11, 12, 13]
    for i in range(len(lvl) - 1):
        st = lcg_step(st); j = i + lcg_index(st, len(lvl) - i)
        lvl[i], lvl[j] = lvl[j], lvl[i]
    A = [dict(sp) for sp in spots if sp["category"] == 0]
    B = [dict(sp) for sp in spots if sp["category"] == 1]
    recs4 = []
    for i in range(3):
        st = lcg_step(st)  # roll100
        if B:
            # roll>=0, weightCap=0 => B weighted (single element: sum=weight; roll sum)
            total = sum(x["weight"] for x in B)
            st = lcg_step(st)
            r = lcg_index(st, total)
            ci = None
            for bi, sp in enumerate(B):
                if r < sp["weight"]:
                    ci = bi; break
                r -= sp["weight"]
            chosen = B.pop(ci)
        else:
            # B empty => A uniform grouped (keys 0: each own group; member LCG)
            total = sum(x["weight"] for x in A)
            st = lcg_step(st); r = lcg_index(st, total)
            ci = None
            for gi, g in enumerate(A):
                if r < g["weight"]:
                    ci = gi; break
                r -= g["weight"]
            chosen = A.pop(ci)
            st = lcg_step(st); lcg_index(st, 1)
        recs4.append({"byte": lvl[i], "id": chosen["obj_id"]})
    draw.append(run_draw_vector(
        emu, "draw_04_B_then_A_fallback",
        "param3=1, weightCap=0, A/B both populated, limit=3: first pick B weighted, then "
        "B empty so remaining picks fall back to A grouped uniform (keys 0)",
        param3=1, seed=seed, spots=spot_vas, level_bytes=(11, 12, 13),
        limit=3, weight_cap=0, level=1, phase=1,
        expected={"records": recs4, "final_state": st}))

    # V5 limit/weightCap clamps + level data gate + eligibility false.
    # level limit=99 -> clamped to byte list length; weightCap=250 -> 100.
    spots = [
        dict(obj_id=0x51, category=0, weight=10, group_key=0, mode=0,
             appearon_flag=0, min_level=1, min_phase=1),
        dict(obj_id=0x52, category=0, weight=10, group_key=0, mode=0,
             appearon_flag=0, min_level=5, min_phase=1),  # fails eligibility
        dict(obj_id=0x53, category=0, weight=0, group_key=0, mode=0,
             appearon_flag=0, min_level=1, min_phase=1),  # weight 0 excluded
    ]
    spot_vas = [make_spot_object(emu, **kw) for kw in spots]
    seed = 0x01020304
    st = seed
    lvl = [21, 22, 23, 24]
    for i in range(len(lvl) - 1):
        st = lcg_step(st); j = i + lcg_index(st, len(lvl) - i)
        lvl[i], lvl[j] = lvl[j], lvl[i]
    A = [dict(sp) for sp in spots if sp["category"] == 0 and sp["weight"] > 0 and sp["min_level"] <= 1]
    recs5 = []
    # limit=99 clamped to 4; weightCap=250 clamped to 100; only one eligible A ->
    # first pick consumes roll100 + group roll(total=10) + member roll(1); then A
    # empty -> loop breaks with only 1 record.
    st = lcg_step(st); roll100 = lcg_index(st, 100)
    assert roll100 < 100
    st = lcg_step(st); r = lcg_index(st, 10)
    st = lcg_step(st); lcg_index(st, 1)
    recs5.append({"byte": lvl[0], "id": A[0]["obj_id"]})
    draw.append(run_draw_vector(
        emu, "draw_05_clamps_and_eligibility_filter",
        "limit=99 clamped to available unique level bytes; weightCap=250 clamped to 100; "
        "min_level=5 candidate fails real eligibility; weight=0 candidate excluded; loop stops "
        "when A and B are empty",
        param3=1, seed=seed, spots=spot_vas, level_bytes=(21, 22, 23, 24),
        limit=99, weight_cap=250, level=1, phase=1,
        expected={"records": recs5, "final_state": st}))

    # V6 A empty, weightCap=100: roll is always < cap; A empty so draw takes B.
    spots = [
        dict(obj_id=0x61, category=1, weight=20, group_key=0, mode=0,
             appearon_flag=0, min_level=1, min_phase=1),
        dict(obj_id=0x62, category=1, weight=10, group_key=0, mode=2,
             appearon_flag=0, min_level=1, min_phase=1),
    ]
    spot_vas = [make_spot_object(emu, **kw) for kw in spots]
    seed = 0x13579BDF
    st = seed
    lvl = [2, 4, 5]
    for i in range(len(lvl) - 1):
        st = lcg_step(st)
        j = i + lcg_index(st, len(lvl) - i)
        lvl[i], lvl[j] = lvl[j], lvl[i]
    B = [dict(sp) for sp in spots]
    recs6 = []
    for i in range(len(lvl)):
        if not B:
            break
        st = lcg_step(st)  # roll100 (< weightCap=100)
        total = sum(x["weight"] for x in B)
        st = lcg_step(st)  # weighted roll over B
        r = lcg_index(st, total)
        ci = None
        for bi, sp in enumerate(B):
            if r < sp["weight"]:
                ci = bi
                break
            r -= sp["weight"]
        assert ci is not None
        chosen = B.pop(ci)
        recs6.append({"byte": lvl[i], "id": chosen["obj_id"]})
    draw.append(run_draw_vector(
        emu, "draw_06_A_empty_roll_below_cap_takes_B",
        "param3=1, A empty, weightCap=100: every roll100 < 100, A empty falls through to "
        "B weighted pick; 3 unique level bytes, 2 B objects -> 2 records, third iteration breaks",
        param3=1, seed=seed, spots=spot_vas, level_bytes=(2, 4, 5),
        limit=3, weight_cap=100, level=1, phase=1,
        expected={"records": recs6, "final_state": st}))

    # V7 grouped uniform pick with shared nonzero group_key (0x144e2f820).
    # Group 7 has members [0x71(w10,mode0), 0x72(w30,mode2)] -> weight max=30;
    # group 9 has [0x73(w20,mode0)] -> weight 20.  B has cat1 0x74(w5).
    spots = [
        dict(obj_id=0x71, category=0, weight=10, group_key=7, mode=0,
             appearon_flag=0, min_level=1, min_phase=1),
        dict(obj_id=0x72, category=0, weight=30, group_key=7, mode=2,
             appearon_flag=0, min_level=1, min_phase=1),
        dict(obj_id=0x73, category=0, weight=20, group_key=9, mode=0,
             appearon_flag=0, min_level=1, min_phase=1),
        dict(obj_id=0x74, category=1, weight=5, group_key=0, mode=0,
             appearon_flag=0, min_level=1, min_phase=1),
    ]
    spot_vas = [make_spot_object(emu, **kw) for kw in spots]
    seed = 0x2468ACE1
    exp_recs7, exp_state7 = model_draw(1, seed, spots, (1, 2, 3), 2, 100, 1, 1)
    assert [(r["byte"], r["id"]) for r in exp_recs7] == [(1, 0x72), (3, 0x73)], exp_recs7
    draw.append(run_draw_vector(
        emu, "draw_07_grouped_pick_shared_keys",
        "param3=1, no pass1; level bytes [1,2,3] shuffled limit 2 cap 100; A candidates "
        "share group_key 7 (weights 10/30 -> group weight max=30) and key 9 (weight 20), "
        "B cat1 present but cap 100 prefers A; two picks consume roll100 + group roll over "
        "sum(group weights)=50 + member roll over chosen group's member count",
        param3=1, seed=seed, spots=spot_vas, level_bytes=(1, 2, 3),
        limit=2, weight_cap=100, level=1, phase=1,
        expected={"records": exp_recs7, "final_state": exp_state7}))
    out["draw_assignment_vectors"] = draw

    # --- BuildSearchAssignments wrapper vectors ---------------------------
    builts = []
    bspots1 = [
        dict(obj_id=0x81, category=0, weight=10, group_key=0, mode=0,
             appearon_flag=1, appearon=(5, 6), min_level=1, min_phase=1),
        dict(obj_id=0x82, category=0, weight=10, group_key=0, mode=0,
             appearon_flag=0, min_level=1, min_phase=1),
        dict(obj_id=0x83, category=1, weight=10, group_key=0, mode=0,
             appearon_flag=0, min_level=1, min_phase=1),
    ]
    brand1 = 0x13572468
    brec1, _ = model_draw(1, brand1, bspots1, (7, 8), 2, 100, 1, 1)
    assert [(r["byte"], r["id"]) for r in brec1] == [(5, 0x81), (7, 0x82), (8, 0x83)]
    builts.append(run_build_vector(
        emu, "build_01_wrapper_lifecycle_and_draw_seed",
        "rand()=0x13572468 copied to both seed dwords -> Draw consumes it (pass1 appearon "
        "0x81 gets byte 5, pass2 bytes 7,8 for 0x82/0x83); prev assignment at this+0x190 "
        "AddRef'd, replaced by 0x144e291f0 return, mapped values passed to finalize "
        "0x144e30f80, prev reapplied via 0x144e33a40 and released",
        param3=1, rand_value=brand1, spots=bspots1, level_bytes=(7, 8),
        limit=2, weight_cap=100, level=1, phase=1, prev_present=True,
        demo_byte=0,
        slot_values={0x81: 0xABCD0081, 0x82: 0xABCD0082, 0x83: 0xABCD0083},
        expected={
            "records": [(5, 0x81), (7, 0x82), (8, 0x83)],
            "finalize_values": ["0xabcd0081", "0xabcd0082", "0xabcd0083"],
            "refresh_calls": 0, "prev": True,
        }))

    bspots2 = [
        dict(obj_id=0x91, category=0, weight=10, group_key=0, mode=0,
             appearon_flag=0, min_level=1, min_phase=1),
        dict(obj_id=0x92, category=0, weight=10, group_key=0, mode=0,
             appearon_flag=0, min_level=1, min_phase=1),
        dict(obj_id=0x93, category=1, weight=10, group_key=0, mode=0,
             appearon_flag=0, min_level=1, min_phase=1),
    ]
    brand2 = 0x22222222
    brec2, _ = model_draw(1, brand2, bspots2, (9, 10, 11), 3, 100, 1, 1)
    builts.append(run_build_vector(
        emu, "build_02_no_prev_demo_mismatch_null_map_values",
        "prev assignment null -> no AddRef/Reapply/Release; this+0x3c1=1 != DemoBuild()=0 "
        "-> RefreshSources 0x144e29da0 called once at Draw entry + once per record in Build "
        "loop (4 total); map lookup values: 0x91 present nonzero (appended), 0x92 present "
        "zero (skipped), 0x93 absent (skipped)",
        param3=1, rand_value=brand2, spots=bspots2, level_bytes=(9, 10, 11),
        limit=3, weight_cap=100, level=1, phase=1, prev_present=False,
        demo_byte=1, slot_values={0x91: 0xABCD0091, 0x92: 0x00000000},
        expected={
            "records": [(r["byte"], r["id"]) for r in brec2],
            "finalize_values": ["0xabcd0091"],
            "refresh_calls": 4, "prev": False,
        }))
    out["build_search_vectors"] = builts
    return out


def full_check(exe_path: Path = DEFAULT_EXE) -> dict:
    pe = PEImage(exe_path)
    emu = Emulator(pe)
    facts = static_facts(pe)
    if not facts["identity_ok"]:
        raise RuntimeError("shipping exe identity mismatch")
    vectors = build_vectors(emu)
    return {
        "schema": SCHEMA,
        "task": "p06", "agent": "agent-13 (helper)",
        "generated_by": "tools/rev/p06_agent13_emu.py",
        "environment": {
            "python": platform.python_version(),
            "unicorn": getattr(unicorn, "__version__", "unknown"),
            "pefile": getattr(pefile, "__version__", "unknown"),
            "capstone": getattr(capstone, "__version__", "unknown"),
        },
        "static_facts": facts,
        "stub_boundaries": [
            "Allocator/free (0x1411c4430) -> no-op logger; FMemory allocator thunk (0x1411d0190) -> deterministic bump allocator logger (transient temp arrays in grouped pick 0x144e2f820)",
            "TArray grow/shrink/clear (0x14113f360/0x14113fd70/0x1411400d0) -> deterministic Python memory manager",
            "TSet<uint8> insert (0x144e13f10) -> stub fills exact sparse/hash fields for inline lookup",
            "TMap<uint64,int> Find/FindOrAdd (0x1418274d0/0x1412decd0) -> deterministic dict; AcquireSoul inline map probe still executes real bytes",
            "GetProgress (0x144e2dc40), FindSoulByID (0x144e2d440), GetEffectiveRateStruct (0x144e0ab30), GetLevelData (0x144e0aec0), HasFinalLevelFlag (0x144e0c540), FinalFlagSatisfied (0x144e0bdb0), RefreshSources (0x144e29da0), DemoBuild (0x144480680) -> logged value stubs",
            "AcquireSoul side effects: SnapshotTake/Diff (0x144e2a860/0x144e2b520), ReduceCoins (0x144e12810), AfterAcquireStateUpdate (0x144e32490), Broadcast (0x142302eb0), ProgressAfterAcquire (0x144e06500) -> logged stubs; GrantKeyItem recorded if called",
            "CRT helpers: _finite IAT patched to real IEEE test trampoline; memmove/memcpy thunks stubbed; stack cookie check stubbed; PE TArray/TSet/TMap destructors no-op",
            "BuildSearchAssignments vectors: rand IAT 0x1468f2e28 patched to a logged trampoline returning the vector's rand_value; post-draw callees 0x144e291f0 (construct), 0x144e27e50 (entry insert), 0x144c67fe0 (map find), 0x144e30f80 (finalize), 0x144e33a40 (reapply), 0x141402360/0x1414d0a20 (AddRef/Release), 0x144c6a610/0x141151160/0x144e32f80 (container helpers, owned by agent-18), 0x14141a2a0 (optional init) -> logged stubs; DrawSearchAssignments executes its real body",
        ],
        "vectors": vectors,
    }


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--exe", type=Path, default=DEFAULT_EXE)
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--emit", action="store_true")
    ap.add_argument("--out", type=Path, default=DEFAULT_OUT)
    args = ap.parse_args(argv)
    if not (args.check or args.emit):
        args.check = True
    result = full_check(args.exe)
    acq = result["vectors"]["acquire_soul_vectors"]
    elig = result["vectors"]["eligibility_vectors"]
    draw = result["vectors"]["draw_assignment_vectors"]
    builts = result["vectors"]["build_search_vectors"]
    print(f"exe sha256={result['static_facts']['exe']['sha256']} size={result['static_facts']['exe']['size']}")
    print(f"acquire vectors: {len(acq)} passed")
    for v in acq:
        print(" ", v["id"], "coins", v["inputs"]["coins_before"], "->",
              v["outputs"]["coins_after"], "recent", v["outputs"]["recent_ids_after"],
              "spawn", v["outputs"]["spawn_ids_after"])
    print(f"eligibility vectors: {len(elig)} passed")
    print(f"draw vectors: {len(draw)} passed")
    for v in draw:
        print(" ", v["id"], "records", [(r["byte"], hex(r["id"])) for r in v["output_records"]],
              "final_state", v["final_state_hex"])
    print(f"build vectors: {len(builts)} passed")
    for v in builts:
        print(" ", v["id"], "rand_calls", v["outputs"]["rand_calls"],
              "seed_pair", v["outputs"]["draw_seed_pair_hex"],
              "records", [(r["byte"], hex(r["id"])) for r in v["outputs"]["records"]],
              "finalize", v["outputs"]["finalize"]["values"] if v["outputs"]["finalize"] else None)
    if args.emit:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(json.dumps(result, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        print(f"wrote {args.out} ({args.out.stat().st_size} bytes)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
