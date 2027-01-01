#!/usr/bin/env python3
"""Agent-43 independent Unicorn harness for par03.

Own PE page loader + hooks. Emulates unmodified shipping-exe function bodies;
only external/UE/CRT helpers are hooked (documented per hook). No exe bytes are
copied into the evidence; only original-eval vs port-model values are recorded.
"""
from __future__ import annotations

import math
import struct
from pathlib import Path

from unicorn import (
    Uc, UC_ARCH_X86, UC_MODE_64, UC_HOOK_CODE, UC_HOOK_MEM_UNMAPPED, UC_PROT_ALL,
)
from unicorn.x86_const import (
    UC_X86_REG_RAX, UC_X86_REG_RBX, UC_X86_REG_RCX, UC_X86_REG_RDX,
    UC_X86_REG_RSI, UC_X86_REG_RDI, UC_X86_REG_RBP, UC_X86_REG_RSP,
    UC_X86_REG_R8, UC_X86_REG_R9, UC_X86_REG_RIP, UC_X86_REG_XMM0,
)

EXE_PATH = Path(r"C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe")

STACK_BASE, STACK_SIZE = 0x70000000, 0x20000
STACK_TOP = STACK_BASE + STACK_SIZE
SENTINEL = 0x50000000
HEAP_BASE, HEAP_SIZE = 0x60000000, 0x400000
STUB_BASE = 0x51000000
FINITE_IAT = 0x1468F2910
DEFAULT_MODS_PTR = 0x14874F600  # real exe rodata, +0x44 = 1.0f (verified)
FAKE_STR = 0x6000E000
FAKE_NAMES = 0x6000E100


class Image:
    def __init__(self, path: Path):
        self.path = path
        self.data = path.read_bytes()
        d = self.data
        pe = struct.unpack_from("<I", d, 0x3C)[0]
        nsec = struct.unpack_from("<H", d, pe + 6)[0]
        opt = pe + 24
        optsz = struct.unpack_from("<H", d, pe + 20)[0]
        self.image_base = struct.unpack_from("<Q", d, opt + 24)[0]
        self.size_of_image = struct.unpack_from("<I", d, opt + 56)[0]
        self.sections = []
        so = opt + optsz
        for i in range(nsec):
            o = so + i * 40
            name = d[o:o + 8].rstrip(b"\0").decode("ascii", "replace")
            vsize, va, rawsize, rawptr = struct.unpack_from("<IIII", d, o + 8)
            self.sections.append((name, va, vsize, rawsize, rawptr))
        self.by_va = {s[1]: s for s in self.sections}

    def section_for_rva(self, rva: int):
        for s in self.sections:
            name, va, vsize, rawsize, rawptr = s
            if va <= rva < va + max(vsize, rawsize):
                return s
        return None


class Emu43:
    def __init__(self, exe_path: Path = EXE_PATH):
        self.img = Image(exe_path)
        self.uc = Uc(UC_ARCH_X86, UC_MODE_64)
        self.mapped: set[int] = set()
        self.hooks: dict[int, object] = {}
        self.heap_ptr = HEAP_BASE + 0x1000
        self.state_base = 0
        self.broadcasts: list[dict] = []
        self.stat_events: list[dict] = []
        self.seq: list[tuple] = []
        self.param_diff_calls: list[tuple[int, int]] = []
        self.getrow_calls: list[int] = []
        self.cached_calls: list[int] = []
        self.rows: dict[int, int] = {}
        self.row_count = 0
        self.alloc_sizes: dict[int, int] = {}

        self.uc.mem_map(STACK_BASE, STACK_SIZE, UC_PROT_ALL)
        self.uc.mem_map(SENTINEL, 0x1000, UC_PROT_ALL)
        self.uc.mem_map(HEAP_BASE, HEAP_SIZE, UC_PROT_ALL)
        self.uc.mem_map(STUB_BASE, 0x4000, UC_PROT_ALL)

        # _finite stub via real IAT slot 0x1468F2910 (CRT math)
        self._map_page(FINITE_IAT)
        finite_stub = STUB_BASE + 0x100
        self.uc.mem_write(finite_stub, b"\xc3")
        self.hooks[finite_stub] = self._h_finite
        self.uc.mem_write(FINITE_IAT, struct.pack("<Q", finite_stub))
        self._map_page(DEFAULT_MODS_PTR)

        # UE/CRT helper hooks (entry patched to ret, callback sets RAX)
        self._hook(0x144480680, self._h_shipping_demo)       # ShippingDemoFlag -> 0
        self._hook(0x144DE61C0, self._h_default_mods)        # DefaultDifficultyModifiers
        self._hook(0x142302EB0, self._h_broadcast)           # multicast delegate broadcast
        self._hook(0x1427E04A0, self._h_get_row_names)       # DataTable GetRowNames (table metadata stub)
        self._hook(0x141162180, self._h_int_to_string)       # int -> FString
        self._hook(0x144D0A010, self._h_fname_helper)        # FName helper (returns 0)
        self._hook(0x1427DA5D0, self._h_find_row)            # DataTable FindRow(encoded level)
        self._hook(0x144E0B870, self._h_game_level_row)      # current game level row (not needed)
        self._hook(0x144E03BF0, self._h_make_param_diff)     # MakeLevelUpParamDiff -> empty TArray
        self._hook(0x144D0D7D0, self._h_noop)                # array free
        self._hook(0x1411C4430, self._h_noop)                # free
        self._hook(0x1411C4590, self._h_noop)                # TLS/allocator lazy-init check (reads gs:[0x58])
        self._hook(0x1411D0190, self._h_realloc)             # FMemory::Realloc(ptr,size,align)
        self._hook(0x14113F360, self._h_array_grow)          # TArray grow helper
        # coin / victory / overkill helpers
        self._hook(0x144DF17E0, self._h_level_outer)         # current game level asset accessor
        self._hook(0x144E0A880, self._h_level_inner)         # level asset -> row/asset accessor
        self._hook(0x14141A2A0, self._h_noop)                # GC/validity touch on component
        self._hook(0x142F057B0, self._h_get_registry)        # subsystem/registry accessor
        self._hook(0x144DE9EC0, self._h_get_stat_mgr)        # stat manager accessor
        self._hook(0x141304720, self._h_make_fname)          # MakeFName(&out, TCHAR*)
        self._hook(0x144DD9DE0, self._h_add_stat)            # AddSaveStat(FName, int32)

        self.uc.hook_add(UC_HOOK_CODE, self._code_hook)
        self.uc.hook_add(UC_HOOK_MEM_UNMAPPED, self._unmapped)

        # configurable hook returns
        self.cfg_level_outer = 0
        self.cfg_level_inner = 0
        self.cfg_registry = 0x6000C000
        self.cfg_stat_mgr = 0x6000C100
        self.level_asset = 0x6000D800
        self.level_inner_obj = 0x6000D900

    # ---------- image paging ----------
    def _map_page(self, va: int):
        page = va & ~0xFFF
        if page in self.mapped:
            return
        self.mapped.add(page)
        self.uc.mem_map(page, 0x1000, UC_PROT_ALL)
        rva = page - self.img.image_base
        if rva < 0 or rva >= self.img.size_of_image:
            return
        sec = self.img.section_for_rva(rva)
        if sec is None:
            return
        _, sva, vsize, rawsize, rawptr = sec
        within = rva - sva
        if within < rawsize:
            n = min(0x1000, rawsize - within)
            self.uc.mem_write(page, self.img.data[rawptr + within: rawptr + within + n])

    def _unmapped(self, uc, access, address, size, value, ud):
        page = address & ~0xFFF
        if page in self.mapped:
            return False
        rva = page - self.img.image_base
        if 0 <= rva < self.img.size_of_image:
            self._map_page(page)
            if ((address + size - 1) & ~0xFFF) != page:
                self._map_page(page + 0x1000)
            return True
        print(f"UNMAPPED access={access} addr={address:#x} size={size} rip={uc.reg_read(UC_X86_REG_RIP):#x}")
        return False

    def _hook(self, va: int, fn):
        self._map_page(va)
        self.uc.mem_write(va, b"\xc3")
        self.hooks[va] = fn

    # ---------- memory / hooks ----------
    def alloc(self, size: int, align: int = 16) -> int:
        p = (self.heap_ptr + align - 1) & ~(align - 1)
        self.heap_ptr = p + size
        assert self.heap_ptr < HEAP_BASE + HEAP_SIZE - 0x1000
        self.alloc_sizes[p] = size
        return p

    def _h_realloc(self, uc):
        old = uc.reg_read(UC_X86_REG_RCX)
        size = uc.reg_read(UC_X86_REG_RDX)
        align = uc.reg_read(UC_X86_REG_R8) & 0xFFFFFFFF
        if size == 0:
            uc.reg_write(UC_X86_REG_RAX, 0)
            return
        newp = self.alloc(size, max(16, align if align <= 0x1000 else 16))
        if old:
            oldsz = self.alloc_sizes.get(old, 0)
            n = min(oldsz, size)
            if n:
                self.uc.mem_write(newp, bytes(self.uc.mem_read(old, n)))
        uc.reg_write(UC_X86_REG_RAX, newp)

    def w32(self, a, v): self.uc.mem_write(a, struct.pack("<I", v & 0xFFFFFFFF))
    def wi32(self, a, v): self.uc.mem_write(a, struct.pack("<i", v))
    def w64(self, a, v): self.uc.mem_write(a, struct.pack("<Q", v & 0xFFFFFFFFFFFFFFFF))
    def wf32(self, a, v): self.uc.mem_write(a, struct.pack("<f", v))
    def r32(self, a): return struct.unpack("<I", self.uc.mem_read(a, 4))[0]
    def ri32(self, a): return struct.unpack("<i", self.uc.mem_read(a, 4))[0]
    def r64(self, a): return struct.unpack("<Q", self.uc.mem_read(a, 8))[0]

    def _h_finite(self, uc):
        bits = uc.reg_read(UC_X86_REG_XMM0)
        d = struct.unpack("<d", struct.pack("<Q", bits & 0xFFFFFFFFFFFFFFFF))[0]
        uc.reg_write(UC_X86_REG_RAX, 1 if math.isfinite(d) else 0)

    def _h_shipping_demo(self, uc):
        uc.reg_write(UC_X86_REG_RAX, 0)

    def _h_default_mods(self, uc):
        uc.reg_write(UC_X86_REG_RAX, DEFAULT_MODS_PTR)

    def _h_noop(self, uc):
        uc.reg_write(UC_X86_REG_RAX, 0)

    def _h_broadcast(self, uc):
        rcx = uc.reg_read(UC_X86_REG_RCX)
        rdx = uc.reg_read(UC_X86_REG_RDX)
        rec = {"delegate_abs": rcx}
        if self.state_base:
            rec["delegate_off"] = rcx - self.state_base
        if rdx:
            try:
                raw = bytes(uc.mem_read(rdx, 8))
                rec["dwords"] = list(struct.unpack("<ii", raw))
                rec["byte0"] = raw[0]
            except Exception:
                pass
        self.broadcasts.append(rec)
        self.seq.append(("broadcast", rec.get("delegate_off", rec["delegate_abs"]),
                         rec.get("dwords"), rec.get("byte0")))

    def _h_get_level_row(self, uc):
        lvl = uc.reg_read(UC_X86_REG_RDX) & 0xFFFFFFFF
        self.getrow_calls.append(lvl)
        uc.reg_write(UC_X86_REG_RAX, self.rows.get(lvl, 0))

    def _h_get_row_names(self, uc):
        rdx = uc.reg_read(UC_X86_REG_RDX)
        self.w64(rdx, FAKE_NAMES)
        self.w32(rdx + 8, self.row_count)
        self.w32(rdx + 12, max(self.row_count, 1))
        uc.reg_write(UC_X86_REG_RAX, rdx)

    def _h_game_level_row(self, uc):
        uc.reg_write(UC_X86_REG_RAX, 0)

    def _h_make_param_diff(self, uc):
        rdx = uc.reg_read(UC_X86_REG_RDX)
        r8 = uc.reg_read(UC_X86_REG_R8)
        self.param_diff_calls.append((rdx, r8))
        rcx = uc.reg_read(UC_X86_REG_RCX)
        self.w64(rcx, 0)
        self.w64(rcx + 8, 0)
        uc.reg_write(UC_X86_REG_RAX, rcx)

    def _h_array_grow(self, uc):
        rdx = uc.reg_read(UC_X86_REG_RDX)  # TArray ptr
        ptr = self.r64(rdx)
        num = self.r32(rdx + 8)
        cap = self.r32(rdx + 12)
        if num + 1 > cap:
            newcap = max(num + 1, cap + 16, 32)
            newptr = self.alloc(newcap * 4)
            if ptr and num:
                self.uc.mem_write(newptr, bytes(self.uc.mem_read(ptr, num * 4)))
            self.w64(rdx, newptr)
            self.w32(rdx + 12, newcap)
        uc.reg_write(UC_X86_REG_RAX, num)

    def _h_level_outer(self, uc):
        uc.reg_write(UC_X86_REG_RAX, self.cfg_level_outer)

    def _h_level_inner(self, uc):
        uc.reg_write(UC_X86_REG_RAX, self.cfg_level_inner)

    def _h_get_registry(self, uc):
        uc.reg_write(UC_X86_REG_RAX, self.cfg_registry)

    def _h_get_stat_mgr(self, uc):
        uc.reg_write(UC_X86_REG_RAX, self.cfg_stat_mgr)

    def _h_int_to_string(self, uc):
        rcx = uc.reg_read(UC_X86_REG_RCX)
        edx = uc.reg_read(UC_X86_REG_RDX)
        self.w32(FAKE_STR, edx & 0xFFFFFFFF)
        self.w64(rcx, FAKE_STR)
        self.w32(rcx + 8, 1)
        self.w32(rcx + 0xC, 2)

    def _h_make_fname(self, uc):
        rcx = uc.reg_read(UC_X86_REG_RCX)
        rdx = uc.reg_read(UC_X86_REG_RDX)
        if rdx >= 0x140000000:
            # TCHAR* string literal (e.g. COIN_ZERO / COIN_EARNED)
            val = rdx
        else:
            val = self.ri32(rdx) if rdx else 0
        self.w64(rcx, val & 0xFFFFFFFFFFFFFFFF)
        uc.reg_write(UC_X86_REG_RAX, rcx)

    def _h_fname_helper(self, uc):
        uc.reg_write(UC_X86_REG_RAX, 0)

    def _h_find_row(self, uc):
        r8 = uc.reg_read(UC_X86_REG_R8) & 0xFFFFFFFF
        row = self.rows.get(r8, 0)
        uc.reg_write(UC_X86_REG_RAX, row)

    def _h_add_stat(self, uc):
        rdx = uc.reg_read(UC_X86_REG_RDX)
        r8 = uc.reg_read(UC_X86_REG_R8)
        name = "UNKNOWN"
        if rdx:
            try:
                if rdx >= 0x140000000:
                    self._map_page(rdx)
                raw = bytes(self.uc.mem_read(rdx, 64))
                name = raw.decode("utf-16-le", "ignore").split("\0")[0]
            except Exception:
                pass
        self.stat_events.append({"name": name, "name_va": rdx, "value": r8})
        self.seq.append(("stat", name, r8))
        uc.reg_write(UC_X86_REG_RAX, 0)

    def _code_hook(self, uc, address, size, ud):
        fn = self.hooks.get(address)
        if fn is not None:
            fn(uc)

    # ---------- call / fixtures ----------
    def call(self, va: int, args=(), stack_args=(), max_insn: int = 400000) -> int:
        sp = STACK_TOP - 0x400
        for i, v in enumerate(stack_args):
            self.w64(sp + 0x28 + i * 8, v)
        self.w64(sp, SENTINEL)
        self.uc.reg_write(UC_X86_REG_RSP, sp)
        for r, v in zip((UC_X86_REG_RCX, UC_X86_REG_RDX, UC_X86_REG_R8, UC_X86_REG_R9), args):
            self.uc.reg_write(r, v & 0xFFFFFFFFFFFFFFFF)
        self.uc.emu_start(va, SENTINEL, count=max_insn)
        rip = self.uc.reg_read(UC_X86_REG_RIP)
        if rip != SENTINEL:
            raise RuntimeError(f"emulation stopped at {rip:#x}, expected {SENTINEL:#x}")
        return self.uc.reg_read(UC_X86_REG_RAX)

    def reset_state(self, base: int = 0x60001000) -> int:
        self.state_base = base
        self.uc.mem_write(base, b"\x00" * 0x500)
        return base

    def write_rule(self, base: int, values: dict[int, object], *, xp_mult=None,
                   overrides: dict[int, int] | None = None) -> int:
        self.uc.mem_write(base, b"\x00" * 0x300)
        for off, v in values.items():
            if isinstance(v, float):
                self.wf32(base + off, v)
            else:
                self.wi32(base + off, v)
        if xp_mult is not None:
            self.wf32(base + 0x84, xp_mult)
        for off, v in (overrides or {}).items():
            self.wi32(base + off, v)
        return base

    def set_rows(self, rows_spec: list[dict] | None, base: int | None = None) -> int:
        if base is None:
            base = self.alloc(0x1000, 0x100)
        self.rows = {}
        self.row_count = 0 if rows_spec is None else len(rows_spec)
        if rows_spec:
            for i, row in enumerate(rows_spec, start=1):
                p = base + (i - 1) * 0x30
                self.wi32(p + 0x08, row.get("XPToThisLevel", 0))
                self.wi32(p + 0x0C, row.get("XPToThisLevelHard", 0))
                self.wi32(p + 0x10, row.get("AlcoholMax", 0))
                self.wi32(p + 0x14, row.get("TrickCount", 0))
                self.wi32(p + 0x18, row.get("HandLimit", 0))
                self.wi32(p + 0x1C, row.get("LP", 0))
                self.wi32(p + 0x20, row.get("SoulCapacity", 0))
                self.wi32(p + 0x24, row.get("SoulVariety", 0))
                self.rows[i] = p
        return base
