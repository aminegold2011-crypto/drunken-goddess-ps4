#!/usr/bin/env python3
"""Agent-17 P02-C independent Unicorn emulation harness for original scoring funcs.

Emulates the *unmodified* shipping-exe function bodies (only UE helper callees are
hooked, documented per hook) and exposes a small API to run tests against the
candidate port reference model.  No original binary content is committed.
"""
from __future__ import annotations

import math
import struct
import sys
from pathlib import Path

from unicorn import (
    Uc, UC_ARCH_X86, UC_MODE_64, UC_HOOK_CODE, UC_HOOK_MEM_UNMAPPED,
    UC_PROT_ALL,
)
from unicorn.x86_const import (
    UC_X86_REG_RAX, UC_X86_REG_RBX, UC_X86_REG_RCX, UC_X86_REG_RDX,
    UC_X86_REG_RSI, UC_X86_REG_RDI, UC_X86_REG_RBP, UC_X86_REG_RSP,
    UC_X86_REG_R8, UC_X86_REG_R9, UC_X86_REG_R10, UC_X86_REG_R11,
    UC_X86_REG_R12, UC_X86_REG_R13, UC_X86_REG_R14, UC_X86_REG_R15,
    UC_X86_REG_RIP, UC_X86_REG_EFLAGS, UC_X86_REG_XMM0,
)

sys.path.insert(0, str(Path(__file__).resolve().parent))
from exe_tools import PE, IMAGE_BASE  # noqa: E402

STACK_BASE = 0x70000000
STACK_SIZE = 0x20000
STACK_TOP = STACK_BASE + STACK_SIZE
SENTINEL = 0x50000000
FAKE_BASE = 0x60000000
FAKE_SIZE = 0x100000
FAKE_STR = 0x6000E000
FAKE_DEFAULT_MODS = 0x6000D000

# helper VAs (UE functions external to the scoring core)
V_SHIPPING_DEMO_FLAG = 0x144480680
V_DEFAULT_MODS = 0x144DE61C0
V_INT_TO_STRING = 0x141162180
V_MAKE_FNAME = 0x141304720
V_FNAME_HELPER = 0x144D0A010
V_FIND_ROW = 0x1427DA5D0
V_FREE = 0x1411C4430
V_GET_ROW_NAMES = 0x1427E04A0
V_ARRAY_GROW = 0x14113F360
V_BROADCAST = 0x142302EB0
V_CALC_CACHED = 0x144E07E80
V_PROGRESS_LOOKUP = 0x144E0B870  # external BCS progress-object lookup (returns ptr or null)
V_MAKE_PARAM_DIFF = 0x144E03BF0
V_ARRAY_FREE = 0x144D0D7D0
# 0x144E07F57 is `ff15b3a9ae01` = call qword ptr [rip+0x1aea9b3] through the
# real import slot FINITE_IAT (api-ms-win-crt-math-l1-1-0.dll!_finite).  The
# slot is redirected to a hooked stub that mirrors CRT _finite(xmm0 double).
# The stub lives on its own page so the FAKE_BASE allocator layout is unchanged.
FINITE_IAT = 0x1468F2910
FINITE_STUB_PAGE = 0x51000000
FINITE_STUB = FINITE_STUB_PAGE + 0x100

# function ranges (start, length covering body)
FUNCS = {
    "add_battle_xp": (0x144E05570, 0x2A0),
    "apply_level_row": (0x144E05E50, 0x140),
    "calc_cached_alcohol": (0x144E07E80, 0x90),
    "effective_total_xp_impl": (0x144E07F00, 0xC0),
    "calc_level_for_xp": (0x144E07FB0, 0x170),
    "get_cumulative_xp_table": (0x144E0A7B0, 0xD0),
    "get_difficulty": (0x144E0AAD0, 0x70),
    "get_difficulty_preview": (0x144E0ABB0, 0x170),
    "get_effective_total_xp_thunk": (0x144E0AD70, 0x70),
    "get_level_row": (0x144E0B130, 0x90),
    "get_max_player_level": (0x144E0B670, 0xA0),
}

# floating point helpers via ctypes-free struct
def f32_bits_to_double(bits: int) -> float:
    return struct.unpack("<f", struct.pack("<I", bits & 0xFFFFFFFF))[0]

def double_to_f32_bits(value: float) -> int:
    return struct.unpack("<I", struct.pack("<f", value))[0]


class Emu:
    def __init__(self, pe: PE | None = None):
        self.pe = pe or PE()
        self.uc = Uc(UC_ARCH_X86, UC_MODE_64)
        self.mapped_pages: set[int] = set()
        self.hooked: dict[int, object] = {}
        self.alloc_ptr = FAKE_BASE + 0x1000
        self.broadcasts: list[dict] = []
        self.param_diff_calls: list[tuple[int, int, int]] = []
        self.cached_calc_calls: list[int] = []
        self.calc_cached_return = 0
        self.progress_calls: list[int] = []
        self.progress_ptr = 0
        self.row_count = 0
        self.rows: dict[int, int] = {}
        self.state_base = 0
        self.table_ptr = FAKE_BASE + 0xF000
        self.grow_calls = 0

        self.uc.mem_map(STACK_BASE, STACK_SIZE, UC_PROT_ALL)
        self.uc.mem_map(SENTINEL, 0x1000, UC_PROT_ALL)
        self.uc.mem_map(FAKE_BASE, FAKE_SIZE, UC_PROT_ALL)
        # fake default modifier object: +0x44 = 1.0f (verified in exe rodata 0x14874f644)
        self.uc.mem_write(FAKE_DEFAULT_MODS + 0x44, struct.pack("<f", 1.0))

        # map function pages
        for _, (va, ln) in FUNCS.items():
            self._map_code_range(va, ln)
        # map hook pages and patch helper entry to `ret`
        self._install_hook(V_SHIPPING_DEMO_FLAG, self._h_shipping_demo)
        self._install_hook(V_DEFAULT_MODS, self._h_default_mods)
        self._install_hook(V_INT_TO_STRING, self._h_int_to_string)
        self._install_hook(V_MAKE_FNAME, self._h_make_fname)
        self._install_hook(V_FNAME_HELPER, self._h_fname_helper)
        self._install_hook(V_FIND_ROW, self._h_find_row)
        self._install_hook(V_FREE, self._h_free)
        self._install_hook(V_GET_ROW_NAMES, self._h_get_row_names)
        self._install_hook(V_ARRAY_GROW, self._h_array_grow)
        self._install_hook(V_BROADCAST, self._h_broadcast)
        # fix03: do NOT hook V_CALC_CACHED (0x144E07E80) - execute the real
        # shipping-exe body; only the external 0x144E0B870 lookup is hooked.
        self._install_hook(V_PROGRESS_LOOKUP, self._h_progress_lookup)
        self._install_hook(V_MAKE_PARAM_DIFF, self._h_make_param_diff)
        self._install_hook(V_ARRAY_FREE, self._h_array_free)
        # real CRT _finite at IAT 0x1468F2910: point the import slot at a
        # hooked `ret` stub; 0x144E07F57 call qword ptr [rip+0x1aea9b3]
        # invokes _h_finite(xmm0) -> eax (1 finite, 0 NaN/+-inf).
        self._map_page(FINITE_IAT)
        self.uc.mem_map(FINITE_STUB_PAGE, 0x1000, UC_PROT_ALL)
        self.mapped_pages.add(FINITE_STUB_PAGE)
        self.uc.mem_write(FINITE_STUB, b"\xc3")
        self.hooked[FINITE_STUB] = self._h_finite
        self.w64(FINITE_IAT, FINITE_STUB)

        self.uc.hook_add(UC_HOOK_CODE, self._code_hook)
        self.uc.hook_add(UC_HOOK_MEM_UNMAPPED, self._unmapped_hook)
        # rodata constants read by GetEffectiveTotalXP_impl
        for va in (0x146926338, 0x14695A190):
            self._map_page(va)

    def _in_image(self, va: int) -> bool:
        rva = va - IMAGE_BASE
        if rva < 0 or rva >= self.pe.size_of_image:
            return False
        for s in self.pe.sections:
            span = max(s["vsize"], s["rawsize"])
            if s["vaddr"] <= rva < s["vaddr"] + span:
                return True
        return False

    def _unmapped_hook(self, uc, access, address, size, value, user_data):
        page = address & ~0xFFF
        if page in self.mapped_pages:
            return False
        if self._in_image(page):
            self._map_page(page)
            # map adjacent page too if access crosses page boundary
            if (address + size - 1) & ~0xFFF != page:
                self._map_page(page + 0x1000)
            return True
        return False

    # ---- memory helpers -------------------------------------------------
    def _map_page(self, va: int):
        page = va & ~0xFFF
        if page in self.mapped_pages:
            return
        self.mapped_pages.add(page)
        self.uc.mem_map(page, 0x1000, UC_PROT_ALL)
        # fill with original image bytes if backed by a section (incl. bss zeros)
        rva = page - IMAGE_BASE
        for s in self.pe.sections:
            span = max(s["vsize"], s["rawsize"])
            if s["vaddr"] <= rva < s["vaddr"] + span:
                start_in_sec = rva - s["vaddr"]
                n = min(0x1000, span - start_in_sec)
                raw_off = s["rawptr"] + start_in_sec
                if start_in_sec < s["rawsize"]:
                    avail = min(n, s["rawsize"] - start_in_sec)
                    data = self.pe.data[raw_off:raw_off + avail]
                else:
                    data = b""
                if data:
                    self.uc.mem_write(page, data)
                break

    def _map_code_range(self, va: int, length: int):
        a = va & ~0xFFF
        end = va + length
        while a < end:
            self._map_page(a)
            a += 0x1000

    def _install_hook(self, va: int, fn):
        self._map_page(va)
        self.uc.mem_write(va, b"\xc3")  # ret
        self.hooked[va] = fn

    def alloc(self, size: int, align: int = 16) -> int:
        p = (self.alloc_ptr + align - 1) & ~(align - 1)
        self.alloc_ptr = p + size
        assert self.alloc_ptr < FAKE_BASE + FAKE_SIZE - 0x1000
        return p

    def w32(self, addr: int, v: int):
        self.uc.mem_write(addr, struct.pack("<I", v & 0xFFFFFFFF))

    def w64(self, addr: int, v: int):
        self.uc.mem_write(addr, struct.pack("<Q", v & 0xFFFFFFFFFFFFFFFF))

    def wi32(self, addr: int, v: int):
        self.uc.mem_write(addr, struct.pack("<i", v))

    def wf32(self, addr: int, v: float):
        self.uc.mem_write(addr, struct.pack("<f", v))

    def r32(self, addr: int) -> int:
        return struct.unpack("<I", self.uc.mem_read(addr, 4))[0]

    def ri32(self, addr: int) -> int:
        return struct.unpack("<i", self.uc.mem_read(addr, 4))[0]

    def r64(self, addr: int) -> int:
        return struct.unpack("<Q", self.uc.mem_read(addr, 8))[0]

    # ---- helper hooks ---------------------------------------------------
    def _h_shipping_demo(self, uc):
        uc.reg_write(UC_X86_REG_RAX, 0)

    def _h_default_mods(self, uc):
        uc.reg_write(UC_X86_REG_RAX, FAKE_DEFAULT_MODS)

    def _h_int_to_string(self, uc):
        rcx = uc.reg_read(UC_X86_REG_RCX)  # FString out
        edx = uc.reg_read(UC_X86_REG_RDX)  # int
        # encode raw int32 at FAKE_STR; treat 0 as empty (not used for positive level)
        self.w32(FAKE_STR, edx)
        self.w64(rcx, FAKE_STR)
        self.w32(rcx + 8, 1)
        self.w32(rcx + 0xC, 2)

    def _h_make_fname(self, uc):
        rcx = uc.reg_read(UC_X86_REG_RCX)
        rdx = uc.reg_read(UC_X86_REG_RDX)
        level = self.ri32(rdx) if rdx else 0
        self.w64(rcx, level & 0xFFFFFFFF)
        uc.reg_write(UC_X86_REG_RAX, rcx)

    def _h_fname_helper(self, uc):
        uc.reg_write(UC_X86_REG_RAX, 0)

    def _h_find_row(self, uc):
        r8 = uc.reg_read(UC_X86_REG_R8) & 0xFFFFFFFF
        # r8d is encoded level
        lvl = r8
        row = self.rows.get(lvl, 0)
        uc.reg_write(UC_X86_REG_RAX, row)

    def _h_free(self, uc):
        pass

    def _h_array_free(self, uc):
        pass

    def _h_get_row_names(self, uc):
        rdx = uc.reg_read(UC_X86_REG_RDX)
        self.w64(rdx, FAKE_BASE + 0xE100)
        self.w32(rdx + 8, self.row_count)
        self.w32(rdx + 0xC, max(self.row_count, 1))
        uc.reg_write(UC_X86_REG_RAX, rdx)

    def _h_find_row_dummy(self, uc):
        uc.reg_write(UC_X86_REG_RAX, 0)

    def _h_array_grow(self, uc):
        rdx = uc.reg_read(UC_X86_REG_RDX)  # TArray ptr
        ptr = self.r64(rdx)
        num = self.r32(rdx + 8)
        cap = self.r32(rdx + 0xC)
        if num + 1 > cap:
            newcap = max(num + 1, cap + 16, 32)
            newptr = self.alloc(newcap * 4)
            if ptr and num:
                data = bytes(self.uc.mem_read(ptr, num * 4))
                self.uc.mem_write(newptr, data)
            self.w64(rdx, newptr)
            self.w32(rdx + 0xC, newcap)
        self.grow_calls += 1
        uc.reg_write(UC_X86_REG_RAX, num)

    def _h_broadcast(self, uc):
        rcx = uc.reg_read(UC_X86_REG_RCX)
        rdx = uc.reg_read(UC_X86_REG_RDX)
        rec = {"delegate_abs": rcx, "payload_ptr": rdx}
        if self.state_base:
            rec["delegate_off"] = rcx - self.state_base
        if rdx:
            try:
                raw = bytes(uc.mem_read(rdx, 8))
                rec["dwords"] = list(struct.unpack("<ii", raw))
                rec["byte0"] = raw[0]
            except Exception as e:  # pragma: no cover
                rec["err"] = str(e)
        self.broadcasts.append(rec)

    def _h_finite(self, uc):
        # CRT _finite(double xmm0) -> eax 1 when finite, 0 for NaN/+-inf.
        bits = uc.reg_read(UC_X86_REG_XMM0) & 0xFFFFFFFFFFFFFFFF
        x = struct.unpack("<d", struct.pack("<Q", bits))[0]
        uc.reg_write(UC_X86_REG_RAX, 1 if math.isfinite(x) else 0)

    def _h_calc_cached(self, uc):
        self.cached_calc_calls.append(uc.reg_read(UC_X86_REG_RCX))
        uc.reg_write(UC_X86_REG_RAX, self.calc_cached_return & 0xFFFFFFFF)

    def _h_progress_lookup(self, uc):
        # 0x144E0B870(arg=state ptr): external UE subsystem lookup; returns the
        # progress object pointer (0 when the subsystem/object is absent).
        self.progress_calls.append(uc.reg_read(UC_X86_REG_RCX))
        uc.reg_write(UC_X86_REG_RAX, self.progress_ptr & 0xFFFFFFFFFFFFFFFF)

    def _h_make_param_diff(self, uc):
        rcx = uc.reg_read(UC_X86_REG_RCX)
        rdx = uc.reg_read(UC_X86_REG_RDX)
        r8 = uc.reg_read(UC_X86_REG_R8)
        r9 = uc.reg_read(UC_X86_REG_R9)
        self.param_diff_calls.append((rdx, r8, r9))
        self.w64(rcx, 0)
        self.w64(rcx + 8, 0)
        uc.reg_write(UC_X86_REG_RAX, rcx)

    def _code_hook(self, uc, address, size, user_data):
        fn = self.hooked.get(address)
        if fn is not None:
            fn(uc)

    # ---- call helper ----------------------------------------------------
    def call(self, name_or_va, args=(), max_insn: int = 300000) -> int:
        if isinstance(name_or_va, str):
            va = FUNCS[name_or_va][0]
        else:
            va = name_or_va
        sp = STACK_TOP - 0x200
        self.w64(sp, SENTINEL)
        self.uc.reg_write(UC_X86_REG_RSP, sp)
        regs = [UC_X86_REG_RCX, UC_X86_REG_RDX, UC_X86_REG_R8, UC_X86_REG_R9]
        for i, r in enumerate(regs):
            self.uc.reg_write(r, args[i] if i < len(args) else 0)
        # clear flags/volatile state not needed; stop at sentinel
        self.uc.emu_start(va, SENTINEL, count=max_insn)
        rip = self.uc.reg_read(UC_X86_REG_RIP)
        if rip != SENTINEL:
            raise RuntimeError(f"emulation stopped at {rip:#x} (expected sentinel)")
        return self.uc.reg_read(UC_X86_REG_RAX)

    # ---- synthetic objects ---------------------------------------------
    def setup_state(self, base: int = FAKE_BASE) -> int:
        self.state_base = base
        self.uc.mem_write(base, b"\x00" * 0x500)
        return base

    def write_rule(self, base: int, *, xp_mult: float = 1.0, max_alcohol: int = 99,
                   game_levels: int = 5, max_level_override: int = 0) -> int:
        self.uc.mem_write(base, b"\x00" * 0x200)
        self.wf32(base + 0x84, xp_mult)
        self.wi32(base + 0xF8, max_alcohol)
        self.wi32(base + 0x120, game_levels)
        self.wi32(base + 0x180, max_level_override)
        return base

    def set_rows(self, rows_spec: list[dict] | None, base: int | None = None):
        """rows_spec: list of row dicts (level 1..N). None => table ptr 0."""
        if base is None:
            base = self.alloc(0x1000, 0x100)
        self.rows = {}
        self.row_count = 0 if rows_spec is None else len(rows_spec)
        if rows_spec is not None:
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


def real_rows_from_candidate(candidate_root: Path) -> list[dict]:
    import json
    p = candidate_root / "analysis" / "gameplay" / "extracted" / "data" / "tables" / "DT_PlayerLevelStatus.json"
    d = json.loads(p.read_text(encoding="utf-8"))
    return [d["rows"][str(i)] for i in range(1, d["rowCount"] + 1)]
