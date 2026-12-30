#!/usr/bin/env python3
"""p41 agent-30 helper: direct Unicorn emulation of SoulSubsystem and
SearchModeSubsystem implementation bodies from the shipping Windows exe.

This complements the other p41 helper deliverables without overlapping them:
  * agent-8 emulates the 33 slot-84 BCS_ChobiCondition_* / BCS_ChobiCommand_*
    classes (which sit above the subsystems).
  * agent-30 (this file) emulates the native subsystem implementation bodies
    that those classes and the HUD/gameplay call into:
      - BCS_SoulSubsystem impls: GetEffectiveRequiredCoin, CanAcquireSoul,
        AcquireSoul (early-out paths), GrantKeyItem, RemoveKeyItem,
        ReturnKeyItemOnCurrentWin (+ helper 0x144e2b060), TryAdvanceGameLevelOnRoundStart
        (+ gating helper 0x144e2e820), GetSpecialDrinkRateMultiplier,
        IsSoulAcquired, HasKeyItem, HasEverAcquiredKeyItem, IsFinalLevelCleared,
        GetAssignedSoul, GetRecentAcquiredSouls.
      - BCS_SearchModeSubsystem impls: OnUpdateAlcohol (thunk 0x144e1b430 ->
        0x144e20da0), ReduceSearchCount (0x144e1b8d0).
      - ReadFromSaveData (0x144e31ec0) and WriteToSaveData (0x144e35e90) are
        registered with wrapper/impl static facts only; they are NOT emulated
        here (agent-60 owns persistence; see docs/rev/p41_agent30_emulation.md).
      - helper_soul_FindSoulByID/FindKeyItemByID/GetEffectiveRate/HasMaxLevelFlag/
        ByteMapFind execute for real inside the groups above (not stubbed).
  * agent-41/50/60/8 cover the widescreen probe, raw bytefacts, persistence
    callers, and slot-84 classes respectively.

Everything below executes original x86-64 bytes mapped from the shipping PE at
0x140000000.  Engine object resolvers, allocators, delegates, and TMap/TArray
helpers that are outside the recovered scope are replaced by explicit stubs.
Each vector records its stub boundaries, stub calls (arguments), assertions,
and observed outputs.  No game file is copied into the repo.

Usage:
  python tools/rev/p41_agent30_emu.py --check
  python tools/rev/p41_agent30_emu.py --emit [--out analysis/rev/p41_agent30_emu_vectors.json]

Dependencies (PyPI): pefile, capstone, unicorn.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import platform
import struct
import sys
from datetime import datetime, timezone
from pathlib import Path

import capstone
import pefile
import unicorn
from unicorn import (
    UC_ARCH_X86,
    UC_HOOK_CODE,
    UC_MODE_64,
    UC_PROT_ALL,
    Uc,
    UcError,
)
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
    UC_X86_REG_XMM0,
)

SCHEMA = "dgps4.rev.p41_agent30_emu_vectors/1"
AGENT = "agent-30 (helper)"
TASK = "p41"
REPO_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_EXE = Path(
    r"C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64"
    r"\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe"
)
DEFAULT_OUT = REPO_ROOT / "analysis" / "rev" / "p41_agent30_emu_vectors.json"

EXPECTED_SHA256 = "9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082"
EXPECTED_SIZE = 151393064
EXPECTED_IMAGE_BASE = 0x140000000
TEXT_LO = 0x140001000
TEXT_HI = 0x1468F0000

# Key data addresses recovered from the exe bodies (see static_facts()).
ADDR_DEFAULT_MULT_F32 = 0x146926338      # 1.0f (fallback rate multiplier)
ADDR_MAX_REQUIRED_DOUBLE = 0x14695A190   # 2147483647.0
ADDR_DEMO_STUB = 0x144480680             # xor al,al; ret (DemoBuild always false)
ADDR_FINITE_IAT = 0x1468F2910            # import slot called by 0x144e2da2c / 0x144e2a78e
ADDR_MEMMOVE_IAT = 0x1468F2448           # import slot behind 0x1467d653b
ADDR_MEMCPY_IAT = 0x1468F24A8            # import slot behind 0x1467d6535
ADDR_WEAK_PTR_GLOBAL = 0x1489189C0       # BSS byte in .data (zero in mapped image)
ADDR_ONUPDATEALCOHOL_THUNK = 0x144E1B430  # jmp 0x144e20da0
ADDR_ONUPDATEALCOHOL_BODY = 0x144E20DA0

KEY_LITERALS = {
    0x14793D2A0: "KEY_SILVER",
    0x14793CD58: "KEY_GOLD",
    0x147939960: "KEY_GODDESS_FRAGMENT",
}

# Public UFUNCTION wrappers -> implementation bodies (from agent-41 wrapper map
# cross-checked against the decompiled p01 wrappers; impl bytes are hashed in
# the static facts section and executed below).
FUNCS = {
    "soul_GetEffectiveRequiredCoin": {
        "wrapper": 0x144D1F4B0, "impl": 0x144E2D9E0,
        "role": "effective soul required-coin calculation (final-level rate, floor rounding, clamp)",
    },
    "soul_CanAcquireSoul": {
        "wrapper": 0x144D1CAD0, "impl": 0x144E2A6D0,
        "role": "soul acquisition eligibility (acquirable flag, search count gate, coin check)",
    },
    "soul_AcquireSoul": {
        "wrapper": 0x144D1AD20, "impl": 0x144E293E0,
        "role": "soul award (early-out paths emulated; full award body documented as not fully emulated)",
    },
    "soul_GrantKeyItem": {
        "wrapper": 0x144D22000, "impl": 0x144E2E240,
        "role": "grant key item (current + ever arrays, meta unlock for KEY_SILVER/KEY_GOLD/KEY_GODDESS_FRAGMENT, level unlock loop)",
    },
    "soul_RemoveKeyItem": {
        "wrapper": 0x144D26E70, "impl": 0x144E342A0,
        "role": "remove all occurrences of a key item from the current key array",
    },
    "soul_ReturnKeyItemOnCurrentWin": {
        "wrapper": 0x144D27660, "impl": 0x144E35A30,
        "role": "return key items eligible on the current win count",
    },
    "soul_TryAdvanceGameLevelOnRoundStart": {
        "wrapper": 0x144D2AA70, "impl": 0x144E35B20,
        "role": "advance game level on round start, gate via 0x144e2e820, remove consumed keys",
    },
    "soul_GetSpecialDrinkRateMultiplier": {
        "wrapper": 0x144D218A0, "impl": 0x144E2E120,
        "role": "sparse map lookup for special drink rate multiplier",
    },
    "soul_IsSoulAcquired": {
        "wrapper": 0x144D24110, "impl": 0x144E2EA20,
        "role": "soul acquired check via search-count map at this+0x78",
    },
    "soul_HasKeyItem": {
        "wrapper": 0x144D22D70, "impl": 0x144E2E7E0,
        "role": "current key-item array membership",
    },
    "soul_HasEverAcquiredKeyItem": {
        "wrapper": 0x144D22C90, "impl": 0x144E2E7A0,
        "role": "ever-acquired key-item array membership",
    },
    "soul_IsFinalLevelCleared": {
        "wrapper": 0x144D239D0, "impl": 0x144E2E9B0,
        "role": "final level cleared check (level >= max level and gate 0x144e2e820)",
    },
    "soul_GetAssignedSoul": {
        "wrapper": 0x144D1E430, "impl": 0x144E2D9B0,
        "role": "assigned soul lookup (byte-key sparse map at this+0x140 -> FindSoulByID)",
    },
    "soul_GetRecentAcquiredSouls": {
        "wrapper": 0x144D20760, "impl": 0x144E2DCD0,
        "role": "map this+0x118 soul pointers through this+0x320 soul map into out array",
    },
    "soul_ReadFromSaveData": {
        "wrapper": 0x144D26460, "impl": 0x144E31EC0,
        "role": "load soul/search state from save object (not emulated here; static wrapper/impl facts only)",
    },
    "soul_WriteToSaveData": {
        "wrapper": 0x144D2AD20, "impl": 0x144E35E90,
        "role": "store soul/search state into save object (not emulated here; static wrapper/impl facts only)",
    },
    "searchmode_OnUpdateAlcohol": {
        "wrapper": 0x144D25A00, "impl": 0x144E1B430,
        "body": 0x144E20DA0,
        "role": "update search availability counters from alcohol/owner data (thunk -> 0x144e20da0)",
    },
    "searchmode_ReduceSearchCount": {
        "wrapper": 0x144D264F0, "impl": 0x144E1B8D0,
        "role": "decrement search count unless skip-next flag is set",
    },
    # Internal helpers emulated directly as well.
    "helper_soul_FindSoulByID": {
        "wrapper": None, "impl": 0x144E2D440,
        "role": "map this+0x320 lookup via 0x144c67fe0 (used by CanAcquireSoul/GetAssignedSoul)",
    },
    "helper_soul_FindKeyItemByID": {
        "wrapper": None, "impl": 0x144E2CFD0,
        "role": "map this+0x370 lookup (used by GrantKeyItem)",
    },
    "helper_soul_GetEffectiveRate": {
        "wrapper": None, "impl": 0x144E0AB30,
        "role": "selects final-level/challenge flag rate struct; falls back to 0x144de61c0",
    },
    "helper_soul_HasMaxLevelFlag": {
        "wrapper": None, "impl": 0x144E0C540,
        "role": "true iff data asset has >1 levels and current level == level count (GrantKeyItem gate)",
    },
    "helper_soul_GatherReturnKeys": {
        "wrapper": None, "impl": 0x144E2B060,
        "role": "gather key items to return for the current win index from level win table",
    },
    "helper_soul_CanAdvanceLevelGate": {
        "wrapper": None, "impl": 0x144E2E820,
        "role": "level-advance gate (level data flags, approval byte, counter threshold, required keys)",
    },
    "helper_soul_ByteMapFind": {
        "wrapper": None, "impl": 0x144E2CF60,
        "role": "byte-key sparse map find used by GetAssignedSoul",
    },
}

# Helpers that have no standalone vector group but are executed unmodified
# (never stubbed) inside the vectors of their callers.
EMBEDDED_HELPERS = {
    "helper_soul_FindSoulByID",
    "helper_soul_FindKeyItemByID",
    "helper_soul_GetEffectiveRate",
    "helper_soul_HasMaxLevelFlag",
    "helper_soul_ByteMapFind",
}

# ---------------------------------------------------------------------------
# Addressing / low-level helpers
# ---------------------------------------------------------------------------

MASK64 = (1 << 64) - 1
MASK32 = (1 << 32) - 1


def s32(v: int) -> int:
    v &= MASK32
    return v - (1 << 32) if v >= (1 << 31) else v


def f32bits(x: float) -> int:
    return struct.unpack("<I", struct.pack("<f", x))[0]


def bitsf32(b: int) -> float:
    return struct.unpack("<f", struct.pack("<I", b & MASK32))[0]


def al(rax: int) -> int:
    return rax & 0xFF


def eax(rax: int) -> int:
    return rax & MASK32


class PEImage:
    """Read-only raw-file view of the shipping PE."""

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
                "va": s.VirtualAddress,
                "vsize": s.Misc_VirtualSize,
                "raw_off": s.PointerToRawData,
                "raw_size": s.SizeOfRawData,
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
        if off is None:
            return b""
        return self.raw[off : off + size]

    def u64(self, va: int) -> int | None:
        b = self.read(va, 8)
        return struct.unpack("<Q", b)[0] if len(b) == 8 else None

    def f32(self, va: int) -> float | None:
        b = self.read(va, 4)
        return struct.unpack("<f", b)[0] if len(b) == 4 else None

    def f64(self, va: int) -> float | None:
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
            chunk = self.raw[sec["raw_off"] : sec["raw_off"] + sec["raw_size"]]
            if chunk:
                uc.mem_write(self.image_base + sec["va"], chunk)


SYNTH_CODE_BASE = 0x30000000
SYNTH_CODE_SIZE = 0x10000
SENTINEL = SYNTH_CODE_BASE + 0xFF00
SCRATCH_BASE = 0x20000000
SCRATCH_SIZE = 0x1000000
STACK_BASE = 0x70000000
STACK_SIZE = 0x200000
STACK_TOP = STACK_BASE + STACK_SIZE - 0x1000


class Emulator:
    """Maps the PE once; each vector prepares fresh stubs and runs one body.

    Stubs replace engine object resolvers / map / array helpers at explicit
    addresses.  The body under test and any immediate pure helper (unless
    explicitly listed as a stub boundary) executes unmodified from the mapped
    shipping exe bytes.
    """

    def __init__(self, pe: PEImage):
        self.pe = pe
        self.uc = Uc(UC_ARCH_X86, UC_MODE_64)
        pe.map_into(self.uc)
        self.uc.mem_map(SYNTH_CODE_BASE, SYNTH_CODE_SIZE, UC_PROT_ALL)
        self.uc.mem_map(SCRATCH_BASE, SCRATCH_SIZE, UC_PROT_ALL)
        self.uc.mem_map(STACK_BASE, STACK_SIZE, UC_PROT_ALL)
        self.uc.mem_write(SENTINEL, b"\xc3")
        self._hooked_stubs: set[int] = set()
        self._scratch_next = SCRATCH_BASE
        self._tramp_next = SYNTH_CODE_BASE + 0x20
        self._cur_stubs: dict[int, object] = {}
        self._cur_tramps: dict[int, object] = {}
        self._restores: list[tuple[int, bytes]] = []
        self._hook_error: Exception | None = None
        self.sentinel_hit = False
        self.calls: list[dict] = []
        self.labels: dict[int, str] = {}
        self.uc.hook_add(
            UC_HOOK_CODE,
            self._on_synth_code,
            begin=SYNTH_CODE_BASE,
            end=SYNTH_CODE_BASE + SYNTH_CODE_SIZE - 1,
        )

    # ----- raw memory / registers -----
    def w8(self, va: int, v: int) -> None:
        self.uc.mem_write(va, struct.pack("<B", v & 0xFF))

    def w16(self, va: int, v: int) -> None:
        self.uc.mem_write(va, struct.pack("<H", v & 0xFFFF))

    def w32(self, va: int, v: int) -> None:
        self.uc.mem_write(va, struct.pack("<I", v & MASK32))

    def w64(self, va: int, v: int) -> None:
        self.uc.mem_write(va, struct.pack("<Q", v & MASK64))

    def w32f(self, va: int, x: float) -> None:
        self.w32(va, f32bits(x))

    def r8(self, va: int) -> int:
        return struct.unpack("<B", self.uc.mem_read(va, 1))[0]

    def r16(self, va: int) -> int:
        return struct.unpack("<H", self.uc.mem_read(va, 2))[0]

    def r32(self, va: int) -> int:
        return struct.unpack("<I", self.uc.mem_read(va, 4))[0]

    def r32s(self, va: int) -> int:
        return s32(self.r32(va))

    def r32f(self, va: int) -> float:
        return bitsf32(self.r32(va))

    def r64(self, va: int) -> int:
        return struct.unpack("<Q", self.uc.mem_read(va, 8))[0]

    def reg(self, reg: int) -> int:
        return self.uc.reg_read(reg)

    def label(self, va: int, name: str) -> int:
        self.labels[va] = name
        return va

    def label_of(self, value: int) -> str:
        if value == 0:
            return "NULL"
        return self.labels.get(value, f"ptr_0x{value:x}")

    # ----- scratch allocation / patching -----
    def alloc(self, size: int, align: int = 16) -> int:
        off = (self._scratch_next + align - 1) & ~(align - 1)
        self._scratch_next = off + max(size, 8)
        if self._scratch_next > SCRATCH_BASE + SCRATCH_SIZE:
            raise RuntimeError("synthetic scratch exhausted")
        self.uc.mem_write(off, b"\x00" * max(size, 8))
        return off

    def patch_bytes(self, va: int, data: bytes) -> None:
        old = bytes(self.uc.mem_read(va, len(data)))
        self._restores.append((va, old))
        self.uc.mem_write(va, data)

    def patch_u64(self, va: int, v: int) -> None:
        self.patch_bytes(va, struct.pack("<Q", v & MASK64))

    def restore_patches(self) -> None:
        for va, old in reversed(self._restores):
            self.uc.mem_write(va, old)
        self._restores.clear()

    # ----- stub / trampoline plumbing -----
    def prepare(self) -> None:
        self._cur_stubs = {}
        self._cur_tramps = {}
        self._restores = []
        self._hook_error = None
        self.sentinel_hit = False
        self.calls = []
        self.labels = {}

    def set_stub(self, va: int, handler) -> None:
        self._cur_stubs[va] = handler
        if va not in self._hooked_stubs:
            def cb(uc, address, size, user_data, _va=va):
                handler_now = self._cur_stubs.get(_va)
                if handler_now is None:
                    return
                self._invoke_handler(handler_now)
            self.uc.hook_add(UC_HOOK_CODE, cb, begin=va, end=va)
            self._hooked_stubs.add(va)

    def new_tramp(self, handler) -> int:
        addr = self._tramp_next
        self._tramp_next += 0x10
        if addr >= SENTINEL - 0x10:
            raise RuntimeError("synthetic trampoline page exhausted")
        self.uc.mem_write(addr, b"\xc3")
        self._cur_tramps[addr] = handler
        return addr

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
        except Exception as exc:
            self._hook_error = exc
            uc.emu_stop()

    def _on_synth_code(self, uc, address, size, user_data) -> None:
        if address == SENTINEL:
            self.sentinel_hit = True
            uc.emu_stop()
            return
        handler = self._cur_tramps.get(address)
        if handler is None:
            self._hook_error = RuntimeError(f"unexpected synthetic code hit 0x{address:x}")
            uc.emu_stop()
            return
        self._invoke_handler(handler)

    # ----- run -----
    def run(self, entry: int, rcx: int = 0, rdx: int = 0, r8: int = 0, r9: int = 0,
            count: int = 2_000_000, timeout_us: int = 4_000_000) -> int:
        uc = self.uc
        rsp = (STACK_TOP - 8) & MASK64
        uc.mem_write(rsp, struct.pack("<Q", SENTINEL))
        for r in (
            UC_X86_REG_RAX, UC_X86_REG_RBX, UC_X86_REG_RBP, UC_X86_REG_RDI,
            UC_X86_REG_RSI, UC_X86_REG_R10, UC_X86_REG_R11, UC_X86_REG_R12,
            UC_X86_REG_R13, UC_X86_REG_R14, UC_X86_REG_R15,
        ):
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
                f"Unicorn error {exc} at RIP=0x{rip:x} entry=0x{entry:x} "
                f"hook_error={self._hook_error!r} calls={self.calls[-6:]}"
            ) from exc
        if self._hook_error is not None:
            raise self._hook_error
        if not self.sentinel_hit:
            raise RuntimeError(
                f"function did not return to sentinel (RIP=0x{uc.reg_read(UC_X86_REG_RIP):x}, "
                f"entry=0x{entry:x})"
            )
        return uc.reg_read(UC_X86_REG_RAX)

    def finish(self) -> list[dict]:
        calls = list(self.calls)
        self.restore_patches()
        return calls


# ---------------------------------------------------------------------------
# Static facts (read-only from exe bytes)
# ---------------------------------------------------------------------------

def disasm_at(pe: PEImage, va: int, n: int = 64) -> list:
    md = capstone.Cs(capstone.CS_ARCH_X86, capstone.CS_MODE_64)
    return list(md.disasm(pe.read(va, n), va))


def static_facts(pe: PEImage) -> dict:
    funcs = {}
    for name, meta in FUNCS.items():
        entry = meta["impl"]
        b32 = pe.read(entry, 32)
        rec = {
            "wrapper_va": f"0x{meta['wrapper']:x}" if meta.get("wrapper") else None,
            "impl_va": f"0x{entry:x}",
            "role": meta["role"],
            "impl_entry32_sha256": hashlib.sha256(b32).hexdigest(),
            "in_text": pe.is_text(entry),
        }
        if meta.get("body"):
            rec["body_va"] = f"0x{meta['body']:x}"
            thunk = pe.read(entry, 5)
            rel = struct.unpack("<i", thunk[1:5])[0] if len(thunk) == 5 and thunk[0] == 0xE9 else None
            rec["thunk_is_jmp_rel32"] = bool(thunk and thunk[0] == 0xE9)
            rec["thunk_target_va"] = f"0x{entry + 5 + rel:x}" if rel is not None else None
            rec["thunk_targets_body"] = (entry + 5 + rel == meta["body"]) if rel is not None else False
        funcs[name] = rec

    wf = pe.read(0x144D1F4B0, 16)
    literals = {}
    for va, name in KEY_LITERALS.items():
        raw = pe.read(va, 64)
        s = raw.decode("utf-16le", "replace").split("\x00")[0]
        literals[name] = {
            "va": f"0x{va:x}",
            "decoded_utf16le": s,
            "matches_name": s == name,
        }

    demo = pe.read(ADDR_DEMO_STUB, 4)
    return {
        "exe": {
            "path": str(pe.path),
            "size": pe.size,
            "sha256": pe.sha256,
            "image_base": f"0x{pe.image_base:x}",
            "text_lo": f"0x{TEXT_LO:x}",
            "text_hi": f"0x{TEXT_HI:x}",
        },
        "identity_ok": (
            pe.sha256 == EXPECTED_SHA256
            and pe.size == EXPECTED_SIZE
            and pe.image_base == EXPECTED_IMAGE_BASE
        ),
        "constants": {
            "default_multiplier_f32": {
                "va": f"0x{ADDR_DEFAULT_MULT_F32:x}",
                "value": pe.f32(ADDR_DEFAULT_MULT_F32),
                "raw": pe.read(ADDR_DEFAULT_MULT_F32, 4).hex(),
            },
            "max_required_double": {
                "va": f"0x{ADDR_MAX_REQUIRED_DOUBLE:x}",
                "value": pe.f64(ADDR_MAX_REQUIRED_DOUBLE),
                "raw": pe.read(ADDR_MAX_REQUIRED_DOUBLE, 8).hex(),
            },
            "demo_build_stub": {
                "va": f"0x{ADDR_DEMO_STUB:x}",
                "bytes": demo.hex(),
                "expected": "32c0c3cc",
                "matches": demo.hex() == "32c0c3cc",
            },
            "finite_iat_slot": {
                "va": f"0x{ADDR_FINITE_IAT:x}",
                "raw": pe.read(ADDR_FINITE_IAT, 8).hex(),
            },
            "memmove_iat_slot": {
                "va": f"0x{ADDR_MEMMOVE_IAT:x}",
                "raw": pe.read(ADDR_MEMMOVE_IAT, 8).hex(),
            },
            "memcpy_iat_slot": {
                "va": f"0x{ADDR_MEMCPY_IAT:x}",
                "raw": pe.read(ADDR_MEMCPY_IAT, 8).hex(),
            },
            "weak_ptr_global": {
                "va": f"0x{ADDR_WEAK_PTR_GLOBAL:x}",
                "note": "in .data BSS (zero-filled when mapped); weak-ptr refcount branch is not taken",
            },
        },
        "key_literals": literals,
        "wrapper_sample_bytes_144d1f4b0": wf.hex(),
        "functions": funcs,
    }


# ---------------------------------------------------------------------------
# Stub helper factory functions
# ---------------------------------------------------------------------------

def log_call(e: Emulator, **kw) -> None:
    e.calls.append(kw)


def set_simple_stub(e: Emulator, va: int, name: str, ret_value=None, *, ret_fn=None):
    """Install a stub that logs register state and returns a fixed/dynamic value."""
    def h(uc, emu):
        rec = {
            "stub": name,
            "va": f"0x{va:x}",
            "rcx": emu.label_of(emu.reg(UC_X86_REG_RCX)),
            "rdx": emu.label_of(emu.reg(UC_X86_REG_RDX)),
            "r8": emu.label_of(emu.reg(UC_X86_REG_R8)),
            "r9": emu.label_of(emu.reg(UC_X86_REG_R9)),
        }
        emu.calls.append(rec)
        if ret_fn is not None:
            return ret_fn(emu, rec)
        return ret_value
    e.set_stub(va, h)
    return h


def patch_finite(e: Emulator) -> None:
    """Patch the _finite import slot with a real finite-check trampoline."""
    def h(uc, emu):
        bits = emu.reg(UC_X86_REG_XMM0) & MASK64
        d = struct.unpack("<d", bits.to_bytes(8, "little"))[0]
        res = 1 if math.isfinite(d) else 0
        emu.calls.append({
            "stub": "_finite",
            "va": f"0x{ADDR_FINITE_IAT:x}",
            "xmm0_double": d if math.isfinite(d) else str(d),
            "result": res,
        })
        return res
    e.patch_u64(ADDR_FINITE_IAT, e.new_tramp(h))


def patch_memmove(e: Emulator) -> None:
    def h(uc, emu):
        dst = emu.reg(UC_X86_REG_RCX)
        src = emu.reg(UC_X86_REG_RDX)
        n = emu.reg(UC_X86_REG_R8)
        data = bytes(uc.mem_read(src, n)) if n else b""
        if n:
            uc.mem_write(dst, data)
        emu.calls.append({
            "stub": "memmove",
            "va": f"0x{ADDR_MEMMOVE_IAT:x}",
            "dst": f"0x{dst:x}", "src": f"0x{src:x}", "n": n,
        })
        return dst
    e.patch_u64(ADDR_MEMMOVE_IAT, e.new_tramp(h))


def patch_memcpy(e: Emulator) -> None:
    def h(uc, emu):
        dst = emu.reg(UC_X86_REG_RCX)
        src = emu.reg(UC_X86_REG_RDX)
        n = emu.reg(UC_X86_REG_R8)
        data = bytes(uc.mem_read(src, n)) if n else b""
        if n:
            uc.mem_write(dst, data)
        emu.calls.append({
            "stub": "memcpy",
            "va": f"0x{ADDR_MEMCPY_IAT:x}",
            "dst": f"0x{dst:x}", "src": f"0x{src:x}", "n": n,
        })
        return dst
    e.patch_u64(ADDR_MEMCPY_IAT, e.new_tramp(h))


def make_progress(emu: Emulator, *, level=1, coins=0, num_levels=1,
                  rate_f32=1.0, challenge_flag=0, max_level=None) -> tuple[int, int]:
    """Synthetic PlayerProgress object (used with stubbed 0x144e2dc40)."""
    p = emu.alloc(0x500)
    data = emu.alloc(0x300)
    emu.w32(p + 0x19C, level)
    emu.w32(p + 0x238, coins)
    emu.w64(p + 0x2D0, data)
    emu.w32(data + 0x120, num_levels)
    emu.w32(data + 0x80, f32bits(rate_f32))
    emu.w8(p + 0x254, challenge_flag)
    emu.w32(p + 0x270, 0)
    emu.w32(p + 0x26C, 0)
    emu.w32(p + 0x274, 0)
    return p, data


def install_progress_stub(e: Emulator, progress: int, name="0x144e2dc40 progress_resolver"):
    def h(uc, emu):
        emu.calls.append({"stub": name, "va": "0x144e2dc40"})
        return progress
    e.set_stub(0x144E2DC40, h)


def install_default_rate_stub(e: Emulator, default_mult: float = 1.0):
    """Stub 0x144de61c0 (TLS-backed global default rate) with a synthetic struct.

    Callers read float at [returned + 0x40].
    """
    ds = e.alloc(0x100)
    e.w32f(ds + 0x40, default_mult)
    e.label(ds, "default_rate_struct")

    def h(uc, emu):
        emu.calls.append({"stub": "0x144de61c0 default_rate", "returned": emu.label_of(ds)})
        return ds
    e.set_stub(0x144DE61C0, h)
    return ds


def make_int_cell(emu: Emulator, value: int, label: str | None = None) -> int:
    cell = emu.alloc(16)
    emu.w32(cell, value)
    if label:
        emu.label(cell, label)
    return cell


def install_soul_map_stub(e: Emulator, map_base: int, mapping: dict[int, dict[int, object]],
                          name: str = "0x144c67fe0 map_find"):
    """Stub TMap find at 0x144c67fe0.

    mapping: {map_base: {key_ptr: value_ptr | [value_ptr, ...]}}.  The stub
    returns a cell whose [0] is the value pointer (FindSoulByID returns [cell]).
    List values are consumed one per lookup; after the last item, lookups miss.
    """
    entries: dict[tuple[int, int], dict] = {}
    for base, table in mapping.items():
        for k, v in table.items():
            vals = list(v) if isinstance(v, list) else None
            first = vals[0] if vals else (0 if vals is not None else v)
            cell = e.alloc(16)
            e.w64(cell, first)
            entries[(base, k)] = {"cell": cell, "vals": vals, "served": 0}

    def h(uc, emu):
        rcx = emu.reg(UC_X86_REG_RCX)
        rdx = emu.reg(UC_X86_REG_RDX)
        ent = entries.get((rcx, rdx))
        rec = {
            "stub": name,
            "va": "0x144c67fe0",
            "map_base": emu.label_of(rcx),
            "key": emu.label_of(rdx),
            "found": False,
        }
        if ent is None:
            emu.calls.append(rec)
            return 0
        if ent["vals"] is not None:
            if ent["served"] >= len(ent["vals"]):
                emu.calls.append(rec)
                return 0
            val = ent["vals"][ent["served"]]
            ent["served"] += 1
            emu.w64(ent["cell"], val or 0)
            rec["value_index"] = ent["served"] - 1
        rec["found"] = True
        rec["cell_value"] = emu.label_of(emu.r64(ent["cell"]))
        rec["returned_cell"] = emu.label_of(ent["cell"])
        emu.calls.append(rec)
        return ent["cell"]

    e.set_stub(0x144C67FE0, h)
    return entries


def install_simple_map_lookup(e: Emulator, va: int, name: str, table: dict[int, int]):
    """Stub 0x1418274d0-style lookup returning pointer to an int (or 0)."""
    cells = {}
    for k, v in table.items():
        cells[k] = make_int_cell(e, v, f"count_cell_{k:x}")

    def h(uc, emu):
        rdx = emu.reg(UC_X86_REG_RDX)
        hit = cells.get(rdx)
        rec = {
            "stub": name,
            "va": f"0x{va:x}",
            "map": emu.label_of(emu.reg(UC_X86_REG_RCX)),
            "key": emu.label_of(rdx),
            "found": hit is not None,
        }
        emu.calls.append(rec)
        return hit if hit is not None else 0
    e.set_stub(va, h)


def xmm0_low_f32(e: Emulator) -> float:
    return bitsf32(e.reg(UC_X86_REG_XMM0) & MASK32)


def install_grow_stub(e: Emulator, name: str = "0x14113f360 array_grow"):
    """Stub TArray growth helper 0x14113f360.

    Returns the old element index in RAX (caller stores element at [ptr + rax*8]
    then count=rax+1), growing capacity when count == *cap_ptr.
    """
    def h(uc, emu):
        ecx = emu.reg(UC_X86_REG_RCX) & MASK32
        arr = emu.reg(UC_X86_REG_RDX)
        cap_ptr = emu.reg(UC_X86_REG_R8)
        count = emu.r32s(arr + 8)
        cap = emu.r32s(cap_ptr)
        elem = ecx & 0xFF
        new_cap = max(cap * 2, count + 1, 1)
        new_buf = emu.alloc(new_cap * max(elem, 8) + 16)
        old_buf = emu.r64(arr)
        old_count = max(count, 0)
        if old_buf and old_count:
            uc.mem_write(new_buf, bytes(uc.mem_read(old_buf, old_count * elem)))
        emu.w64(arr, new_buf)
        emu.w32(cap_ptr, new_cap)
        emu.label(new_buf, f"grown_array_{emu._grow_seq}")
        emu._grow_seq += 1
        emu.calls.append({
            "stub": name, "va": "0x14113f360",
            "ecx": f"0x{ecx:x}", "elem_size": elem,
            "arr": f"0x{arr:x}", "old_count": count, "old_cap": cap,
            "new_cap": new_cap, "returned_index": old_count,
        })
        return old_count
    if not hasattr(e, "_grow_seq"):
        e._grow_seq = 0
    e.set_stub(0x14113F360, h)


def install_reserve_stub(e: Emulator, cap_override: int | None = None):
    """Stub TArray reserve helper 0x1411400d0.

    Caller: 0x1411400d0(ecx=8, edx=8, r8d=requested, r9=array, stack+0x20=0,
    stack+0x28=&capacity).  Allocates a scratch buffer and records it.
    """
    def h(uc, emu):
        r8d = emu.reg(UC_X86_REG_R8) & MASK32
        arr = emu.reg(UC_X86_REG_R9)
        rsp = emu.reg(UC_X86_REG_RSP)
        cap_ptr = emu.r64(rsp + 0x30)
        cap = r8d if cap_override is None else cap_override
        buf = emu.alloc(max(cap, 1) * 8 + 16)
        emu.w64(arr, buf)
        if cap_ptr:
            emu.w32(cap_ptr, cap)
        emu.label(buf, f"reserved_array_{emu._reserve_seq}")
        emu._reserve_seq += 1
        emu.calls.append({
            "stub": "0x1411400d0 array_reserve", "va": "0x1411400d0",
            "requested": r8d, "capacity_set": cap,
            "arr": f"0x{arr:x}", "buffer": f"0x{buf:x}",
        })
        return 0
    if not hasattr(e, "_reserve_seq"):
        e._reserve_seq = 0
    e.set_stub(0x1411400D0, h)


def make_class_object(e: Emulator, label: str = "game_class") -> int:
    """Minimal class metadata object satisfying 0x144d053b0 class check.

    Consumers load [C+0x38] (count) and compare [S+0x30][count] == C+0x30.
    """
    c = e.alloc(0x40)
    e.w32(c + 0x38, 1)
    e.label(c, label)
    return c


def make_resolved_object(e: Emulator, key_ptr: int, class_obj: int, *,
                         pass_check: bool = True, label: str | None = None) -> int:
    """Minimal reflected object R for the 0x1414ae5b0 resolver boundary.

    R+0x10 -> S ; S+0x38 = class count (1) ; S+0x30 -> array ;
    array[1] == class+0x30 when pass_check else 0 ; R+0x2c = key pointer.
    """
    r = e.alloc(0x40)
    s = e.alloc(0x40)
    arr = e.alloc(0x18)
    e.w64(r + 0x10, s)
    e.w32(s + 0x38, 1)
    e.w64(s + 0x30, arr)
    e.w64(arr + 8, (class_obj + 0x30) if pass_check else 0)
    e.w64(r + 0x2c, key_ptr)
    if label:
        e.label(r, label)
    return r


def install_entry_resolver(e: Emulator, mapping: dict[int, object],
                           class_va: int = 0x144D053B0,
                           class_obj: int | None = None) -> int:
    """Stub reflected-entry resolution boundaries used by gather/gate/0x144e34710.

    mapping: {entry_base: R | None | [R|None, ...]} consumed per lookup at
    0x1414ae5b0(rcx=entry_base).  0x1414d5a90(rcx=entry_base+8) is stubbed as a
    resolver-retry trigger.  class_va returns the shared class object.
    """
    c = class_obj if class_obj is not None else make_class_object(e)
    state: dict[int, dict] = {}
    for entry_base, val in mapping.items():
        seq = list(val) if isinstance(val, list) else [val]
        state[entry_base] = {"seq": seq, "i": 0}

    def resolve_h(uc, emu):
        entry = emu.reg(UC_X86_REG_RCX)
        st = state.get(entry)
        rec = {"stub": "0x1414ae5b0 reflect_resolve", "va": "0x1414ae5b0",
               "entry": emu.label_of(entry)}
        if st is None or st["i"] >= len(st["seq"]):
            rec["returned"] = "NULL"
            emu.calls.append(rec)
            return 0
        val = st["seq"][st["i"]]
        st["i"] += 1
        rec["returned"] = emu.label_of(val) if val else "NULL"
        rec["attempt"] = st["i"]
        emu.calls.append(rec)
        return val or 0

    def weak_h(uc, emu):
        rcx = emu.reg(UC_X86_REG_RCX)
        emu.calls.append({
            "stub": "0x1414d5a90 weak_resolve", "va": "0x1414d5a90",
            "rcx": emu.label_of(rcx),
            "rdx": emu.reg(UC_X86_REG_RDX) & MASK64,
            "r8d": emu.reg(UC_X86_REG_R8) & MASK32,
        })
        return 0

    def class_h(uc, emu):
        emu.calls.append({"stub": f"0x{class_va:x} class_resolver",
                          "va": f"0x{class_va:x}",
                          "ecx": emu.reg(UC_X86_REG_RCX) & MASK32,
                          "returned": emu.label_of(c)})
        return c

    e.set_stub(0x1414AE5B0, resolve_h)
    e.set_stub(0x1414D5A90, weak_h)
    e.set_stub(class_va, class_h)
    return c


def install_broadcast_stub(e: Emulator, name: str = "0x142302eb0 broadcast") -> None:
    def h(uc, emu):
        rcx = emu.reg(UC_X86_REG_RCX)
        rdx = emu.reg(UC_X86_REG_RDX)
        rec = {"stub": name, "va": "0x142302eb0", "delegate": emu.label_of(rcx)}
        try:
            rec["payload_i32"] = [emu.r32s(rdx), emu.r32s(rdx + 4)]
            rec["payload_qword"] = f"0x{emu.r64(rdx):x}"
        except Exception:
            pass
        emu.calls.append(rec)
        return 0
    e.set_stub(0x142302EB0, h)


def layout_entry_block(e: Emulator, class_obj: int, entries: list) -> tuple[int, dict]:
    """Lay out a contiguous 0x28-stride reflected entry array.

    entries: list of (flag_dword, steps) where steps is a list of
    None | (key_ptr, pass_check, label).  Returns (block_ptr, resolver_mapping).
    """
    block = e.alloc(max(len(entries), 1) * 0x28)
    mapping = {}
    for ei, (flag, steps) in enumerate(entries):
        eb = block + ei * 0x28
        e.w64(eb + 8, 1 if flag else 0)
        seq = []
        for st in steps:
            if st is None:
                seq.append(0)
            else:
                key, pass_check, lbl = st
                seq.append(make_resolved_object(e, key, class_obj,
                                                pass_check=pass_check, label=lbl))
        mapping[eb] = seq
    return block, mapping


def layout_groups(e: Emulator, class_obj: int, group_specs: list) -> tuple[int, dict]:
    """Lay out level-data group array at stride 0x18.

    group_specs: list of (group_index, entries) accepted by layout_entry_block.
    """
    garr = e.alloc(max(len(group_specs), 1) * 0x18)
    e.label(garr, "gather_groups")
    mapping = {}
    for gi, (idx, entries) in enumerate(group_specs):
        ga = garr + gi * 0x18
        e.w32(ga, idx)
        e.w32(ga + 4, 0)
        block, m = layout_entry_block(e, class_obj, entries)
        e.w64(ga + 8, block)
        e.w32(ga + 0x10, len(entries))
        mapping.update(m)
    return garr, mapping


def setup_level_scene(e: Emulator, *, level: int, max_level: int, idx270: int,
                      idx26c: int, idx274: int, group_specs: list,
                      label_L: str = "level_data"):
    """Create progress + level data + resolver mapping for gather/gate tests."""
    p, _ = make_progress(e, level=level, coins=0, num_levels=max(max_level, 1))
    e.w32(p + 0x270, idx270)
    e.w32(p + 0x26c, idx26c)
    e.w32(p + 0x274, idx274)
    e.label(p, "progress")
    L = e.alloc(0x120)
    e.label(L, label_L)
    c = make_class_object(e)
    garr, mapping = layout_groups(e, c, group_specs)
    e.w64(L + 0x80, garr)
    e.w32(L + 0x88, len(group_specs))
    install_entry_resolver(e, mapping, class_obj=c)
    return p, L, c, mapping


# ---------------------------------------------------------------------------
# Vector execution framework
# ---------------------------------------------------------------------------

def run_vector(emu: Emulator, *, vid: str, fn_name: str, entry_va: int,
               wrapper_va: int | None, desc: str, stub_boundaries: list[str],
               setup) -> dict:
    """Run one vector.  setup(emu) returns dict:
        regs: dict with optional rcx/rdx/r8/r9
        checks: list of (name, expected, callable(rax, calls) -> actual)
        extra: optional extra dict merged into vector record
    """
    emu.prepare()
    spec = setup(emu)
    regs = spec.get("regs", {})
    rax = emu.run(
        entry_va,
        rcx=regs.get("rcx", 0),
        rdx=regs.get("rdx", 0),
        r8=regs.get("r8", 0),
        r9=regs.get("r9", 0),
    )
    xmm0_bits = emu.reg(UC_X86_REG_XMM0)
    calls = emu.finish()
    assertions = []
    for name, expected, fn in spec.get("checks", []):
        actual = fn(rax, calls)
        assertions.append({
            "name": name,
            "expected": expected,
            "actual": actual,
            "pass": actual == expected,
        })
    vec = {
        "id": vid,
        "function": fn_name,
        "entry_va": f"0x{entry_va:x}",
        "wrapper_va": f"0x{wrapper_va:x}" if wrapper_va else None,
        "entry_sha256_32": hashlib.sha256(emu.pe.read(entry_va, 32)).hexdigest(),
        "rax": f"0x{rax & MASK64:x}",
        "xmm0_low_bits": f"0x{xmm0_bits & MASK32:08x}",
        "xmm0_low_f32": bitsf32(xmm0_bits),
        "description": desc,
        "stub_boundaries": list(stub_boundaries),
        "inputs": spec.get("inputs", {regs.get("rcx", 0): "rcx", regs.get("rdx", 0): "rdx"}),
        "stub_calls": calls,
        "assertions": assertions,
        "assertions_total": len(assertions),
        "assertions_pass": sum(1 for a in assertions if a["pass"]),
    }
    vec["pass"] = vec["assertions_total"] > 0 and vec["assertions_pass"] == vec["assertions_total"]
    spec_extra = spec.get("extra")
    if spec_extra:
        vec.update(spec_extra)
    return vec


def checks(*items):
    return list(items)


def stub_calls_named(calls: list[dict], name: str) -> list[dict]:
    return [c for c in calls if c.get("stub") == name]


def stub_names(calls: list[dict]) -> list[str]:
    return [c.get("stub", "") for c in calls]


# ---------------------------------------------------------------------------
# Group 1: soul_GetEffectiveRequiredCoin 0x144e2d9e0
# ---------------------------------------------------------------------------

COIN_BOUNDARIES_COMMON = [
    "0x144e2dc40 progress resolver -> synthetic PlayerProgress (or NULL)",
    "0x144e0ab30 real body executed; 0x144de61c0 default-rate resolver -> synthetic struct (+0x40 float)",
    "0x1468f2910 _finite IAT slot -> real IEEE finite-check trampoline",
]


def build_coin_vectors(emu: Emulator) -> list[dict]:
    entry = 0x144E2D9E0
    wrap = 0x144D1F4B0
    fn = "soul_GetEffectiveRequiredCoin"
    out = []

    # 1. null soul def -> 0
    def s1(e):
        def h(uc, em):
            em.calls.append({"stub": "0x144e2dc40 progress_resolver", "called": True})
            return 0
        e.set_stub(0x144E2DC40, h)
        soul = e.alloc(0x100)
        return {"regs": {"rcx": 0xDEAD0000, "rdx": 0}, "inputs": {"rcx": "0xDEAD0000", "rdx": None},
                "checks": [("rax", 0, lambda a, c: al(a)),
                           ("progress_resolver_not_called", 0, lambda a, c: len(c))]}
    out.append(run_vector(emu, vid="coin_01_null_soul", fn_name=fn, entry_va=entry, wrapper_va=wrap,
                          desc="rdx==0 soul def returns 0 without calling the progress resolver",
                          stub_boundaries=["none (early-out before any call)"], setup=s1))

    # 2. progress NULL -> default multiplier 1.0 from exe constant, base 100 -> 100
    def s2(e):
        install_progress_stub(e, 0)
        patch_finite(e)
        install_default_rate_stub(e)
        soul = e.alloc(0x100)
        e.w32(soul + 0xF0, 100)
        return {"regs": {"rcx": 0x1000, "rdx": soul}, "inputs": {"soul_required_coin_f0": 100, "progress": None},
                "checks": [
                    ("required_coin", 100, lambda a, c: eax(a)),
                    ("finite_called", 1, lambda a, c: len(stub_calls_named(c, "_finite"))),
                    ("default_stub_not_called", 0, lambda a, c: len(stub_calls_named(c, "0x144de61c0 default_rate"))),
                ]}
    out.append(run_vector(emu, vid="coin_02_null_progress_default_one", fn_name=fn, entry_va=entry, wrapper_va=wrap,
                          desc="progress NULL -> f32 1.0 (0x146926338) multiplier; base 100 -> 100",
                          stub_boundaries=COIN_BOUNDARIES_COMMON, setup=s2))

    # 3. final level (level == num_levels > 1) uses data asset rate at data+0x80 (via 0x144e0ab30 returning data+0x40)
    def s3(e):
        p, data = make_progress(e, level=3, coins=0, num_levels=3, rate_f32=1.5)
        install_progress_stub(e, p)
        patch_finite(e)
        install_default_rate_stub(e, 1.0)
        soul = e.alloc(0x100)
        e.w32(soul + 0xF0, 100)
        return {"regs": {"rcx": 0x1000, "rdx": soul}, "inputs": {"soul_required_coin_f0": 100, "progress_level": 3, "num_levels": 3, "data_rate_f80": 1.5},
                "checks": [
                    ("required_coin", 150, lambda a, c: eax(a)),
                    ("finite_arg", 1.5, lambda a, c: stub_calls_named(c, "_finite")[0]["xmm0_double"]),
                    ("default_stub_called", 0, lambda a, c: len(stub_calls_named(c, "0x144de61c0 default_rate"))),
                ]}
    out.append(run_vector(emu, vid="coin_03_final_level_rate_1p5", fn_name=fn, entry_va=entry, wrapper_va=wrap,
                          desc="level==num_levels(3) selects data rate 1.5; base 100 -> 150",
                          stub_boundaries=COIN_BOUNDARIES_COMMON, setup=s3))

    # 4. challenge-ish flag [progress+0x254]==1 selects data rate even when not final level
    def s4(e):
        p, data = make_progress(e, level=1, coins=0, num_levels=3, rate_f32=2.0, challenge_flag=1)
        install_progress_stub(e, p)
        patch_finite(e)
        install_default_rate_stub(e, 1.0)
        soul = e.alloc(0x100)
        e.w32(soul + 0xF0, 70)
        return {"regs": {"rcx": 0x1000, "rdx": soul}, "inputs": {"soul_required_coin_f0": 70, "progress_level": 1, "num_levels": 3, "flag_254": 1, "data_rate_f80": 2.0},
                "checks": [
                    ("required_coin", 140, lambda a, c: eax(a)),
                    ("default_stub_called", 0, lambda a, c: len(stub_calls_named(c, "0x144de61c0 default_rate"))),
                ]}
    out.append(run_vector(emu, vid="coin_04_flag254_rate_2p0", fn_name=fn, entry_va=entry, wrapper_va=wrap,
                          desc="progress+0x254==1 selects data rate 2.0; base 70 -> 140",
                          stub_boundaries=COIN_BOUNDARIES_COMMON, setup=s4))

    # 5. non-final level, flag 0 -> 0x144de61c0 default struct used
    def s5(e):
        p, data = make_progress(e, level=1, coins=0, num_levels=3, rate_f32=1.5, challenge_flag=0)
        install_progress_stub(e, p)
        patch_finite(e)
        install_default_rate_stub(e, 1.0)
        soul = e.alloc(0x100)
        e.w32(soul + 0xF0, 100)
        return {"regs": {"rcx": 0x1000, "rdx": soul}, "inputs": {"soul_required_coin_f0": 100, "progress_level": 1, "num_levels": 3, "flag_254": 0},
                "checks": [
                    ("required_coin", 100, lambda a, c: eax(a)),
                    ("default_stub_called", 1, lambda a, c: len(stub_calls_named(c, "0x144de61c0 default_rate"))),
                ]}
    out.append(run_vector(emu, vid="coin_05_nonfinal_fallback_default", fn_name=fn, entry_va=entry, wrapper_va=wrap,
                          desc="non-final level with flag 0x254==0 falls through 0x144e0ab30 to default rate struct; base 100 -> 100",
                          stub_boundaries=COIN_BOUNDARIES_COMMON, setup=s5))

    # 6. negative multiplier -> rejected by comiss < 0, fallback 1.0
    def s6(e):
        p, data = make_progress(e, level=3, coins=0, num_levels=3, rate_f32=-2.0)
        install_progress_stub(e, p)
        patch_finite(e)
        install_default_rate_stub(e, 1.0)
        soul = e.alloc(0x100)
        e.w32(soul + 0xF0, 100)
        return {"regs": {"rcx": 0x1000, "rdx": soul}, "inputs": {"soul_required_coin_f0": 100, "data_rate_f80": -2.0},
                "checks": [
                    ("required_coin", 100, lambda a, c: eax(a)),
                    ("finite_result", 1, lambda a, c: stub_calls_named(c, "_finite")[0]["result"]),
                ]}
    out.append(run_vector(emu, vid="coin_06_negative_rate_fallback", fn_name=fn, entry_va=entry, wrapper_va=wrap,
                          desc="finite but negative multiplier (-2.0) rejected by sign test -> default 1.0; base 100 -> 100",
                          stub_boundaries=COIN_BOUNDARIES_COMMON, setup=s6))

    # 7. NaN multiplier -> _finite returns 0 -> fallback 1.0
    def s7(e):
        p, data = make_progress(e, level=3, coins=0, num_levels=3, rate_f32=float("nan"))
        install_progress_stub(e, p)
        patch_finite(e)
        install_default_rate_stub(e, 1.0)
        soul = e.alloc(0x100)
        e.w32(soul + 0xF0, 100)
        return {"regs": {"rcx": 0x1000, "rdx": soul}, "inputs": {"soul_required_coin_f0": 100, "data_rate_f80": "NaN"},
                "checks": [
                    ("required_coin", 100, lambda a, c: eax(a)),
                    ("finite_result", 0, lambda a, c: stub_calls_named(c, "_finite")[0]["result"]),
                ]}
    out.append(run_vector(emu, vid="coin_07_nan_rate_fallback", fn_name=fn, entry_va=entry, wrapper_va=wrap,
                          desc="NaN multiplier fails _finite -> default 1.0; base 100 -> 100",
                          stub_boundaries=COIN_BOUNDARIES_COMMON, setup=s7))

    # 8. rounding: roundpd imm 1 = floor -> 41 * 2.6 = 106.6 -> 106
    def s8(e):
        p, data = make_progress(e, level=3, coins=0, num_levels=3, rate_f32=2.6)
        install_progress_stub(e, p)
        patch_finite(e)
        install_default_rate_stub(e, 1.0)
        soul = e.alloc(0x100)
        e.w32(soul + 0xF0, 41)
        return {"regs": {"rcx": 0x1000, "rdx": soul}, "inputs": {"soul_required_coin_f0": 41, "data_rate_f80": 2.6},
                "checks": [("required_coin_floor", 106, lambda a, c: eax(a))]}
    out.append(run_vector(emu, vid="coin_08_floor_rounding", fn_name=fn, entry_va=entry, wrapper_va=wrap,
                          desc="roundpd imm=1 floors 41*2.6=106.6 -> 106 (not 107)",
                          stub_boundaries=COIN_BOUNDARIES_COMMON, setup=s8))

    # 9. negative base clamped to 0
    def s9(e):
        p, data = make_progress(e, level=3, coins=0, num_levels=3, rate_f32=1.5)
        install_progress_stub(e, p)
        patch_finite(e)
        install_default_rate_stub(e, 1.0)
        soul = e.alloc(0x100)
        e.w32(soul + 0xF0, (-50) & MASK32)
        return {"regs": {"rcx": 0x1000, "rdx": soul}, "inputs": {"soul_required_coin_f0": -50, "data_rate_f80": 1.5},
                "checks": [("required_coin", 0, lambda a, c: eax(a))]}
    out.append(run_vector(emu, vid="coin_09_negative_base_zero", fn_name=fn, entry_va=entry, wrapper_va=wrap,
                          desc="negative base (signed cmovs) clamped to 0 -> 0",
                          stub_boundaries=COIN_BOUNDARIES_COMMON, setup=s9))

    # 10. saturation to INT_MAX via double 2147483647.0 clamp
    def s10(e):
        p, data = make_progress(e, level=3, coins=0, num_levels=3, rate_f32=10.0)
        install_progress_stub(e, p)
        patch_finite(e)
        install_default_rate_stub(e, 1.0)
        soul = e.alloc(0x100)
        e.w32(soul + 0xF0, 0x7FFFFFFF)
        return {"regs": {"rcx": 0x1000, "rdx": soul}, "inputs": {"soul_required_coin_f0": 2147483647, "data_rate_f80": 10.0},
                "checks": [("required_coin", 0x7FFFFFFF, lambda a, c: eax(a))]}
    out.append(run_vector(emu, vid="coin_10_clamp_int_max", fn_name=fn, entry_va=entry, wrapper_va=wrap,
                          desc="2147483647 * 10 saturates at the 2147483647.0 double constant (0x14695a190)",
                          stub_boundaries=COIN_BOUNDARIES_COMMON, setup=s10))
    return out


# ---------------------------------------------------------------------------
# Group 2: soul_CanAcquireSoul 0x144e2a6d0
# ---------------------------------------------------------------------------

ACQ_BOUNDARIES = [
    "0x144c67fe0 TMap find (souls this+0x320) -> cell containing soul def pointer or 0",
    "0x1418274d0 TMap find (search counts this+0x78) -> int cell or 0",
    "0x144e2dc40 progress resolver -> synthetic PlayerProgress (or NULL)",
    "0x144e0ab30 real body; 0x144de61c0 default-rate resolver -> synthetic struct",
    "0x1468f2910 _finite IAT -> IEEE finite trampoline",
]


def build_canacquire_vectors(emu: Emulator) -> list[dict]:
    entry = 0x144E2A6D0
    wrap = 0x144D1CAD0
    fn = "soul_CanAcquireSoul"
    out = []
    KEY = 0x55550000

    def base_ctx(e, *, soul=None, count_val=None, progress="default", coins=50, req=100,
                 num_levels=1, level=1, rate=1.0, soul_multi=None):
        this = e.alloc(0x500)
        # Steady-state cache flags: lazy table init 0x144e29da0 already done, and
        # [this+0x3c1] == DemoBuild() (0), so FindSoulByID goes straight to TMap find.
        e.w8(this + 0x3C0, 1)
        e.w8(this + 0x3C1, 0)
        p = 0
        if progress == "default":
            p, data = make_progress(e, level=level, coins=coins, num_levels=num_levels, rate_f32=rate)
        elif isinstance(progress, int):
            p = progress
        install_progress_stub(e, p)
        patch_finite(e)
        install_default_rate_stub(e, 1.0)
        # soul map
        if soul is None:
            soul = e.alloc(0x100)
            e.w8(soul + 0x30, 1)
            e.w8(soul + 0x3C, 1)
        if soul_multi is not None:
            table = {this + 0x320: {KEY: soul_multi}}
        else:
            table = {this + 0x320: {KEY: soul}}
        install_soul_map_stub(e, this + 0x320, table)
        e.label(soul, "soul_def")
        e.w32(soul + 0xF0, req)
        if count_val is not None:
            install_simple_map_lookup(e, 0x1418274D0, "0x1418274d0 count_lookup", {KEY: count_val})
        else:
            install_simple_map_lookup(e, 0x1418274D0, "0x1418274d0 count_lookup", {})
        return this, p, soul

    def make_vector(vid, desc, ctx):
        return run_vector(emu, vid=vid, fn_name=fn, entry_va=entry, wrapper_va=wrap, desc=desc,
                          stub_boundaries=ACQ_BOUNDARIES, setup=ctx)

    # 1. soul not found -> 0
    def s1(e):
        this = e.alloc(0x500)
        e.w8(this + 0x3C0, 1)
        e.w8(this + 0x3C1, 0)
        install_soul_map_stub(e, this + 0x320, {this + 0x320: {}})
        return {"regs": {"rcx": this, "rdx": KEY}, "inputs": {"this": "soul_subsystem", "key": hex(KEY)},
                "checks": [("can_acquire", 0, lambda a, c: al(a)),
                           ("progress_not_called", 0, lambda a, c: len(stub_calls_named(c, "0x144e2dc40 progress_resolver")))]}
    out.append(make_vector("canacq_01_soul_not_found", "FindSoulByID miss -> false", s1))

    # 2. soul+0x30 == 0 -> 0
    def s2(e):
        this, p, soul = base_ctx(e)
        e.w8(soul + 0x30, 0)
        return {"regs": {"rcx": this, "rdx": KEY}, "inputs": {"soul_30": 0},
                "checks": [("can_acquire", 0, lambda a, c: al(a)),
                           ("progress_not_called", 0, lambda a, c: len(stub_calls_named(c, "0x144e2dc40 progress_resolver")))]}
    out.append(make_vector("canacq_02_not_acquirable_flag", "soul+0x30==0 -> false without coin check", s2))

    # 3. soul+0x3c != 1 and search count 3 > 0 -> 0
    def s3(e):
        this, p, soul = base_ctx(e, count_val=3, coins=999)
        e.w8(soul + 0x3C, 0)
        return {"regs": {"rcx": this, "rdx": KEY}, "inputs": {"soul_3c": 0, "search_count": 3, "coins": 999},
                "checks": [("can_acquire", 0, lambda a, c: al(a)),
                           ("count_lookup_called", 1, lambda a, c: len(stub_calls_named(c, "0x1418274d0 count_lookup"))),
                           ("progress_not_called", 0, lambda a, c: len(stub_calls_named(c, "0x144e2dc40 progress_resolver")))]}
    out.append(make_vector("canacq_03_search_count_gt0_blocks", "soul+0x3c==0 and search count 3 -> blocked before coin check", s3))

    # 4. count 0, coins 50, req 100 -> 0
    def s4(e):
        this, p, soul = base_ctx(e, count_val=0, coins=50, req=100)
        e.w8(soul + 0x3C, 0)
        return {"regs": {"rcx": this, "rdx": KEY}, "inputs": {"search_count": 0, "coins": 50, "required": 100},
                "checks": [("can_acquire", 0, lambda a, c: al(a)),
                           ("count_lookup_called", 1, lambda a, c: len(stub_calls_named(c, "0x1418274d0 count_lookup")))]}
    out.append(make_vector("canacq_04_coins_short", "search count 0, coins 50 < required 100 -> false", s4))

    # 5. coins == required exactly -> 1
    def s5(e):
        this, p, soul = base_ctx(e, count_val=0, coins=100, req=100)
        e.w8(soul + 0x3C, 0)
        return {"regs": {"rcx": this, "rdx": KEY}, "inputs": {"search_count": 0, "coins": 100, "required": 100},
                "checks": [("can_acquire", 1, lambda a, c: al(a))]}
    out.append(make_vector("canacq_05_coins_equal", "coins == required == 100 -> true (signed setge)", s5))

    # 6. soul+0x3c == 1 bypasses search-count gate even with count 99 -> 1
    def s6(e):
        this, p, soul = base_ctx(e, count_val=99, coins=150, req=100)
        e.w8(soul + 0x3C, 1)
        return {"regs": {"rcx": this, "rdx": KEY}, "inputs": {"soul_3c": 1, "search_count": 99, "coins": 150, "required": 100},
                "checks": [("can_acquire", 1, lambda a, c: al(a)),
                           ("count_lookup_called", 0, lambda a, c: len(stub_calls_named(c, "0x1418274d0 count_lookup")))]}
    out.append(make_vector("canacq_06_flag3c_bypasses_count", "soul+0x3c==1 skips search-count lookup -> true", s6))

    # 7. progress NULL -> 0
    def s7(e):
        this, p, soul = base_ctx(e, count_val=0, progress=0, coins=0, req=100)
        e.w8(soul + 0x3C, 0)
        return {"regs": {"rcx": this, "rdx": KEY}, "inputs": {"progress": None},
                "checks": [("can_acquire", 0, lambda a, c: al(a))]}
    out.append(make_vector("canacq_07_progress_null", "progress resolver NULL -> false", s7))

    # 8/9. final-level rate 1.5 base 100 -> required 150; coins 149 false, 150 true
    def s8(e):
        this, p, soul = base_ctx(e, count_val=0, coins=149, req=100, num_levels=3, level=3, rate=1.5)
        e.w8(soul + 0x3C, 0)
        return {"regs": {"rcx": this, "rdx": KEY}, "inputs": {"coins": 149, "required_effective": 150},
                "checks": [("can_acquire", 0, lambda a, c: al(a)),
                           ("finite_arg", 1.5, lambda a, c: stub_calls_named(c, "_finite")[0]["xmm0_double"])]}
    out.append(make_vector("canacq_08_effective_150_coins149", "final-level rate 1.5 * 100 floors to 150; coins 149 -> false", s8))

    def s9(e):
        this, p, soul = base_ctx(e, count_val=0, coins=150, req=100, num_levels=3, level=3, rate=1.5)
        e.w8(soul + 0x3C, 0)
        return {"regs": {"rcx": this, "rdx": KEY}, "inputs": {"coins": 150, "required_effective": 150},
                "checks": [("can_acquire", 1, lambda a, c: al(a))]}
    out.append(make_vector("canacq_09_effective_150_coins150", "final-level rate 1.5 * 100 = 150; coins 150 -> true", s9))

    # 10. second FindSoulByID returns NULL (cell 0) -> required treated as 0; coins 7 -> true, -1 -> false
    def s10(e):
        this, p, soul = base_ctx(e, count_val=0, coins=7, req=100)
        install_soul_map_stub(e, this + 0x320, {this + 0x320: {KEY: [soul, 0]}})
        e.w8(soul + 0x3C, 0)
        return {"regs": {"rcx": this, "rdx": KEY}, "inputs": {"soul_lookup_values": ["soul_def", None], "coins": 7},
                "checks": [("can_acquire", 1, lambda a, c: al(a)),
                           ("lookup_calls", 2, lambda a, c: len([x for x in c if x.get("stub") == "0x144c67fe0 map_find"]))]}
    out.append(make_vector("canacq_10_second_lookup_null_coins7", "second FindSoulByID NULL -> required 0; coins 7 >= 0 -> true", s10))

    def s11(e):
        this, p, soul = base_ctx(e, count_val=0, coins=(-1) & MASK32, req=100)
        install_soul_map_stub(e, this + 0x320, {this + 0x320: {KEY: [soul, 0]}})
        e.w8(soul + 0x3C, 0)
        return {"regs": {"rcx": this, "rdx": KEY}, "inputs": {"soul_lookup_values": ["soul_def", None], "coins": -1},
                "checks": [("can_acquire", 0, lambda a, c: al(a))]}
    out.append(make_vector("canacq_11_second_lookup_null_coins_neg1", "second FindSoulByID NULL -> required 0; coins -1 -> false", s11))

    return out


# ---------------------------------------------------------------------------
# Group 3: soul_AcquireSoul 0x144e293e0 (early-out paths)
# ---------------------------------------------------------------------------

ACQUIRE_BOUNDARIES = [
    "0x144c67fe0 TMap find (souls this+0x320) -> cell with soul def or 0",
    "0x1418274d0 search-count lookup (this+0x78) -> int cell or 0",
    "0x144e2dc40 progress resolver -> synthetic PlayerProgress (or NULL)",
    "0x144e0ab30 real body; 0x144de61c0 default-rate resolver -> synthetic struct",
    "0x1468f2910 _finite IAT -> IEEE finite trampoline",
    "0x1467ca450 __security_check_cookie -> no-op (cookie value is constant inside mapped image)",
]


def build_acquire_vectors(emu: Emulator) -> list[dict]:
    entry = 0x144E293E0
    wrap = 0x144D1AD20
    fn = "soul_AcquireSoul"
    out = []
    KEY = 0x66660000

    def cookie_stub(e):
        def h(uc, em):
            em.calls.append({"stub": "0x1467ca450 __security_check_cookie"})
            return 0
        e.set_stub(0x1467CA450, h)

    def make(vid, desc, setup):
        return run_vector(emu, vid=vid, fn_name=fn, entry_va=entry, wrapper_va=wrap, desc=desc,
                          stub_boundaries=ACQUIRE_BOUNDARIES, setup=setup)

    # 1. soul not found -> false
    def s1(e):
        cookie_stub(e)
        this = e.alloc(0x500)
        e.w8(this + 0x3C0, 1)
        e.w8(this + 0x3C1, 0)
        install_soul_map_stub(e, this + 0x320, {this + 0x320: {}})
        return {"regs": {"rcx": this, "rdx": KEY}, "inputs": {"key": hex(KEY), "soul_map": "miss"},
                "checks": [("acquired", 0, lambda a, c: al(a)),
                           ("cookie_check_called", 1, lambda a, c: len(stub_calls_named(c, "0x1467ca450 __security_check_cookie")))]}
    out.append(make("acquire_01_soul_not_found", "FindSoulByID miss -> false (cookie-check epilogue runs)", s1))

    # 2. soul+0x30 == 0 -> false
    def s2(e):
        cookie_stub(e)
        this = e.alloc(0x500)
        e.w8(this + 0x3C0, 1)
        e.w8(this + 0x3C1, 0)
        soul = e.alloc(0x100)
        e.w8(soul + 0x30, 0)
        e.w8(soul + 0x3C, 1)
        install_soul_map_stub(e, this + 0x320, {this + 0x320: {KEY: soul}})
        return {"regs": {"rcx": this, "rdx": KEY}, "inputs": {"soul_30": 0},
                "checks": [("acquired", 0, lambda a, c: al(a))]}
    out.append(make("acquire_02_not_acquirable", "soul+0x30==0 -> false", s2))

    # 3. search count > 0 and soul+0x3c != 1 -> false
    def s3(e):
        cookie_stub(e)
        this = e.alloc(0x500)
        e.w8(this + 0x3C0, 1)
        e.w8(this + 0x3C1, 0)
        soul = e.alloc(0x100)
        e.w8(soul + 0x30, 1)
        e.w8(soul + 0x3C, 0)
        e.w32(soul + 0xF0, 0)
        install_soul_map_stub(e, this + 0x320, {this + 0x320: {KEY: soul}})
        install_simple_map_lookup(e, 0x1418274D0, "0x1418274d0 count_lookup", {KEY: 2})
        return {"regs": {"rcx": this, "rdx": KEY}, "inputs": {"search_count": 2, "soul_3c": 0},
                "checks": [("acquired", 0, lambda a, c: al(a)),
                           ("progress_not_called", 0, lambda a, c: len(stub_calls_named(c, "0x144e2dc40 progress_resolver")))]}
    out.append(make("acquire_03_search_count_blocks", "soul+0x3c==0 and search count 2 -> false before progress lookup", s3))

    # 4. progress NULL -> false
    def s4(e):
        cookie_stub(e)
        this = e.alloc(0x500)
        e.w8(this + 0x3C0, 1)
        e.w8(this + 0x3C1, 0)
        soul = e.alloc(0x100)
        e.w8(soul + 0x30, 1)
        e.w8(soul + 0x3C, 1)
        e.w32(soul + 0xF0, 10)
        install_soul_map_stub(e, this + 0x320, {this + 0x320: {KEY: soul}})
        install_progress_stub(e, 0)
        patch_finite(e)
        install_default_rate_stub(e)
        return {"regs": {"rcx": this, "rdx": KEY}, "inputs": {"progress": None},
                "checks": [("acquired", 0, lambda a, c: al(a))]}
    out.append(make("acquire_04_progress_null", "progress resolver NULL -> false", s4))

    # 5. coins 9 < required 10 -> false (inlined effective-coin computation executes)
    def s5(e):
        cookie_stub(e)
        this = e.alloc(0x500)
        e.w8(this + 0x3C0, 1)
        e.w8(this + 0x3C1, 0)
        soul = e.alloc(0x100)
        e.w8(soul + 0x30, 1)
        e.w8(soul + 0x3C, 1)
        e.w32(soul + 0xF0, 10)
        install_soul_map_stub(e, this + 0x320, {this + 0x320: {KEY: soul}})
        p, data = make_progress(e, level=1, coins=9, num_levels=1, rate_f32=1.0)
        install_progress_stub(e, p)
        patch_finite(e)
        install_default_rate_stub(e, 1.0)
        return {"regs": {"rcx": this, "rdx": KEY}, "inputs": {"coins": 9, "required": 10, "soul_3c": 1},
                "checks": [("acquired", 0, lambda a, c: al(a)),
                           ("finite_called", 1, lambda a, c: len(stub_calls_named(c, "_finite"))),
                           ("soul_lookups", 2, lambda a, c: len([x for x in c if x.get("stub") == "0x144c67fe0 map_find"]))]}
    out.append(make("acquire_05_coins_short", "soul+0x3c==1 skips count gate; coins 9 < required 10 -> false", s5))

    return out


# ---------------------------------------------------------------------------
# Group 4: soul_GetSpecialDrinkRateMultiplier 0x144e2e120 (pure body)
# ---------------------------------------------------------------------------

def build_ratemult_vectors(emu: Emulator) -> list[dict]:
    entry = 0x144E2E120
    wrap = 0x144D218A0
    fn = "soul_GetSpecialDrinkRateMultiplier"
    out = []

    def make(vid, desc, setup):
        return run_vector(emu, vid=vid, fn_name=fn, entry_va=entry, wrapper_va=wrap,
                          desc=desc, stub_boundaries=["none (pure in-object sparse map lookup)"],
                          setup=setup)

    # 1. empty map: [this+0x2d0] == [this+0x2fc] -> default 1.0f
    def s1(e):
        this = e.alloc(0x400)
        e.w32(this + 0x2D0, 0)
        e.w32(this + 0x2FC, 0)
        return {"regs": {"rcx": this, "rdx": 0x12345678},
                "inputs": {"map_count_2d0": 0, "map_count_2fc": 0, "key": "0x12345678"},
                "checks": [("returned_multiplier_f32", 1.0, lambda a, c: xmm0_low_f32(emu))]}
    out.append(make("ratemult_01_empty_default", "equal counts (empty map) -> 1.0f constant 0x146926338", s1))

    # 2. inline bucket array, direct hit at entry 0
    def s2(e):
        this = e.alloc(0x400)
        e.w32(this + 0x2D0, 1)
        e.w32(this + 0x2FC, 0)
        e.w64(this + 0x308, 0)              # use inline buckets at this+0x300
        e.w32(this + 0x310, 4)              # bucket count 4 -> mask 3
        key = 0x12345678
        bucket = key & 3                    # 0
        e.w32(this + 0x300 + bucket * 4, 0) # bucket 0 -> entry index 0
        entries = e.alloc(0x40)
        e.w64(this + 0x2C8, entries)
        e.w32(entries + 0x00, key)
        e.w32f(entries + 0x04, 2.5)
        e.w32(entries + 0x08, 0xFFFFFFFF)   # next = -1
        return {"regs": {"rcx": this, "rdx": key},
                "inputs": {"key": hex(key), "bucket": bucket, "entry_value": 2.5},
                "checks": [("returned_multiplier_f32", 2.5, lambda a, c: xmm0_low_f32(emu))]}
    out.append(make("ratemult_02_inline_bucket_hit", "inline bucket table at this+0x300; key 0x12345678 -> value 2.5", s2))

    # 3. separate bucket array pointer at this+0x308, chain entry 1 -> entry 0 hit
    def s3(e):
        this = e.alloc(0x400)
        e.w32(this + 0x2D0, 2)
        e.w32(this + 0x2FC, 1)
        buckets = e.alloc(0x40)
        e.w64(this + 0x308, buckets)
        e.w32(this + 0x300, 0xFFFFFFFF)     # inline garbage must be ignored
        e.w32(this + 0x304, 0xFFFFFFFF)
        e.w32(this + 0x310, 2)              # mask 1
        key = 0x0BADF00D
        bucket = key & 1                    # 1
        e.w32(buckets + bucket * 4, 1)      # bucket -> entry 1 (head)
        entries = e.alloc(0x60)
        e.w64(this + 0x2C8, entries)
        # entry 0: actual match
        e.w32(entries + 0x00, key)
        e.w32f(entries + 0x04, 0.75)
        e.w32(entries + 0x08, 0xFFFFFFFF)
        # entry 1: different key, chains to 0
        e.w32(entries + 0x10, key ^ 0x100)
        e.w32f(entries + 0x14, 9.0)
        e.w32(entries + 0x18, 0)
        return {"regs": {"rcx": this, "rdx": key},
                "inputs": {"key": hex(key), "bucket": bucket, "chain": [1, 0], "entry0_value": 0.75},
                "checks": [("returned_multiplier_f32", 0.75, lambda a, c: xmm0_low_f32(emu))]}
    out.append(make("ratemult_03_pointer_buckets_chain", "bucket ptr at this+0x308; entry1 mismatch -> next=0 hit 0.75", s3))

    # 4. bucket == -1 -> default
    def s4(e):
        this = e.alloc(0x400)
        e.w32(this + 0x2D0, 1); e.w32(this + 0x2FC, 0)
        e.w64(this + 0x308, 0); e.w64(this + 0x300, 0xFFFFFFFFFFFFFFFF)
        e.w32(this + 0x310, 4)
        return {"regs": {"rcx": this, "rdx": 0x55},
                "inputs": {"bucket": -1},
                "checks": [("returned_multiplier_f32", 1.0, lambda a, c: xmm0_low_f32(emu))]}
    out.append(make("ratemult_04_empty_bucket_default", "bucket index -1 -> default 1.0f", s4))

    # 5. chain misses (all next=-1) -> default
    def s5(e):
        this = e.alloc(0x400)
        e.w32(this + 0x2D0, 2); e.w32(this + 0x2FC, 0)
        e.w64(this + 0x308, 0); e.w32(this + 0x310, 4)
        key = 4
        e.w32(this + 0x300 + (key & 3) * 4, 0)
        entries = e.alloc(0x40)
        e.w64(this + 0x2C8, entries)
        e.w32(entries + 0x00, 99); e.w32f(entries + 0x04, 3.0); e.w32(entries + 0x08, 1)
        e.w32(entries + 0x10, 98); e.w32f(entries + 0x14, 4.0); e.w32(entries + 0x18, 0xFFFFFFFF)
        return {"regs": {"rcx": this, "rdx": key},
                "inputs": {"key": key, "chain": [0, 1], "stored_keys": [99, 98]},
                "checks": [("returned_multiplier_f32", 1.0, lambda a, c: xmm0_low_f32(emu))]}
    out.append(make("ratemult_05_chain_miss_default", "bucket chain keys 99,98 miss key 4 -> default 1.0f", s5))

    # 6. zero value is returned as 0.0 (not fallback); key 0 with bucket 0
    def s6(e):
        this = e.alloc(0x400)
        e.w32(this + 0x2D0, 1); e.w32(this + 0x2FC, 0)
        e.w64(this + 0x308, 0); e.w32(this + 0x310, 1)
        e.w32(this + 0x300, 0)
        entries = e.alloc(0x20)
        e.w64(this + 0x2C8, entries)
        e.w32(entries + 0x00, 0); e.w32f(entries + 0x04, 0.0); e.w32(entries + 0x08, 0xFFFFFFFF)
        return {"regs": {"rcx": this, "rdx": 0},
                "inputs": {"key": 0, "bucket_count": 1, "value": 0.0},
                "checks": [("returned_multiplier_bits", "0x00000000", lambda a, c: f"0x{(emu.reg(UC_X86_REG_XMM0) & MASK32):08x}")]}
    out.append(make("ratemult_06_zero_value", "explicit 0.0 entry value is returned (not replaced by 1.0)", s6))
    return out


# ---------------------------------------------------------------------------
# Group 5: soul_IsSoulAcquired 0x144e2ea20
# ---------------------------------------------------------------------------

def build_isacquired_vectors(emu: Emulator) -> list[dict]:
    entry = 0x144E2EA20
    wrap = 0x144D24110
    fn = "soul_IsSoulAcquired"
    out = []
    KEY = 0x77770000
    bounds = ["0x1418274d0 search-count map lookup (this+0x78) -> int cell or 0"]

    def make(vid, desc, ctx):
        return run_vector(emu, vid=vid, fn_name=fn, entry_va=entry, wrapper_va=wrap,
                          desc=desc, stub_boundaries=bounds, setup=ctx)

    # 1. map miss -> false
    def s_miss(e):
        this = e.alloc(0x300)
        e.label(this + 0x78, "map_this_plus_78")
        install_simple_map_lookup(e, 0x1418274D0, "0x1418274d0 count_lookup", {})
        return {"regs": {"rcx": this, "rdx": KEY},
                "inputs": {"key": hex(KEY), "count_lookup": "miss"},
                "checks": [("is_acquired", 0, lambda a, c: al(a)),
                           ("map_arg_rcx_is_this_plus_78", "map_this_plus_78", lambda a, c: c[0].get("map")),
                           ("lookup_called", 1, lambda a, c: len(stub_calls_named(c, "0x1418274d0 count_lookup")))]}
    out.append(make("isacquired_01_miss", "map miss -> false", s_miss))

    for suffix, desc, stored, expected in [
        ("02_zero", "stored count 0 -> false", 0, 0),
        ("03_negative", "stored count -3 clamped by cmovs to 0 -> false", (-3) & MASK32, 0),
        ("04_one", "stored count 1 -> true", 1, 1),
        ("05_large", "stored count 100 -> true", 100, 1),
    ]:
        def s(e, stored=stored, expected=expected):
            this = e.alloc(0x300)
            e.label(this + 0x78, "map_this_plus_78")
            install_simple_map_lookup(e, 0x1418274D0, "0x1418274d0 count_lookup", {KEY: stored})
            return {"regs": {"rcx": this, "rdx": KEY},
                    "inputs": {"key": hex(KEY), "stored_count": s32(stored)},
                    "checks": [("is_acquired", expected, lambda a, c: al(a)),
                               ("map_arg_rcx_is_this_plus_78", "map_this_plus_78", lambda a, c: c[0].get("map")),
                               ("lookup_called", 1, lambda a, c: len(stub_calls_named(c, "0x1418274d0 count_lookup")))]}
        out.append(make(f"isacquired_{suffix}", desc, s))
    return out


# ---------------------------------------------------------------------------
# Group 6: soul_HasKeyItem 0x144e2e7e0 / soul_HasEverAcquiredKeyItem 0x144e2e7a0
# ---------------------------------------------------------------------------

def build_haskey_vectors(emu: Emulator) -> list[dict]:
    out = []
    bounds = ["none (pure in-object array scan)"]

    def setup_array(e, ptr_off, count_off, keys):
        this = e.alloc(0x200)
        arr = e.alloc(max(len(keys), 1) * 8 + 8)
        for i, k in enumerate(keys):
            e.w64(arr + i * 8, k)
        e.w64(this + ptr_off, arr)
        e.w32(this + count_off, len(keys))
        e.label(this, "key_subsystem")
        return this, arr

    for fn, entry, wrap, ptr_off, count_off, prefix, arr_name in [
        ("soul_HasKeyItem", 0x144E2E7E0, 0x144D22D70, 0xC8, 0xD0, "haskey", "current"),
        ("soul_HasEverAcquiredKeyItem", 0x144E2E7A0, 0x144D22C90, 0xD8, 0xE0, "hasever", "ever"),
    ]:
        cases = [
            ("01_null_key", "rdx==0 -> false without scan", 0, [0x11110000, 0x22220000], 0),
            ("02_empty_array", "count 0 -> false", 0x11110000, [], 0),
            ("03_first", "first element matches -> true", 0x11110000, [0x11110000, 0x22220000, 0x33330000], 1),
            ("04_last", "last element matches -> true", 0x33330000, [0x11110000, 0x22220000, 0x33330000], 1),
            ("05_miss", "pointer not present -> false", 0x99990000, [0x11110000, 0x22220000], 0),
        ]
        for suffix, desc, key, keys, expected in cases:
            def s(e, key=key, keys=keys, ptr_off=ptr_off, count_off=count_off, expected=expected, arr_name=arr_name):
                this, arr = setup_array(e, ptr_off, count_off, keys)
                return {"regs": {"rcx": this, "rdx": key},
                        "inputs": {"key": hex(key) if key else None, arr_name + "_array": [hex(k) for k in keys]},
                        "checks": [("has_key", expected, lambda a, c: al(a))]}
            out.append(run_vector(emu, vid=f"{prefix}_{suffix}", fn_name=fn, entry_va=entry,
                                  wrapper_va=wrap, desc=f"{arr_name} array: {desc}",
                                  stub_boundaries=bounds, setup=s))
    return out


# ---------------------------------------------------------------------------
# Group 7: soul_IsFinalLevelCleared 0x144e2e9b0
# ---------------------------------------------------------------------------

def build_finalcleared_vectors(emu: Emulator) -> list[dict]:
    entry = 0x144E2E9B0
    wrap = 0x144D239D0
    fn = "soul_IsFinalLevelCleared"
    out = []
    bounds = [
        "0x144e2dc40 progress resolver -> synthetic PlayerProgress (or NULL)",
        "0x144e0b640 max-level resolver -> synthetic int cell / return value",
        "0x144e2e820 level-advance gate -> real body in gate vectors; stubbed here to isolate caller",
    ]

    def make(vid, desc, setup):
        return run_vector(emu, vid=vid, fn_name=fn, entry_va=entry, wrapper_va=wrap,
                          desc=desc, stub_boundaries=bounds, setup=setup)

    def install_max_stub(e, value):
        def h(uc, em):
            em.calls.append({"stub": "0x144e0b640 max_level", "returned": value})
            return value
        e.set_stub(0x144E0B640, h)

    def install_gate_stub(e, value):
        def h(uc, em):
            em.calls.append({
                "stub": "0x144e2e820 advance_gate",
                "this": em.label_of(em.reg(UC_X86_REG_RCX)),
                "progress": em.label_of(em.reg(UC_X86_REG_RDX)),
                "r8d": em.reg(UC_X86_REG_R8) & MASK32,
                "returned": value,
            })
            return value
        e.set_stub(0x144E2E820, h)

    # 1. progress NULL -> false
    def s1(e):
        this = e.alloc(0x200)
        install_progress_stub(e, 0)
        return {"regs": {"rcx": this}, "inputs": {"progress": None},
                "checks": [("cleared", 0, lambda a, c: al(a)),
                           ("max_not_called", 0, lambda a, c: len(stub_calls_named(c, "0x144e0b640 max_level")))]}
    out.append(make("finalcleared_01_progress_null", "progress resolver NULL -> false", s1))

    # 2. max <= 0 -> false
    def s2(e):
        this = e.alloc(0x200)
        p, _ = make_progress(e, level=1)
        install_progress_stub(e, p)
        install_max_stub(e, 0)
        return {"regs": {"rcx": this}, "inputs": {"max_level": 0},
                "checks": [("cleared", 0, lambda a, c: al(a)),
                           ("gate_not_called", 0, lambda a, c: len(stub_calls_named(c, "0x144e2e820 advance_gate")))]}
    out.append(make("finalcleared_02_max_zero", "max level 0 -> false before gate", s2))

    # 3. level < max -> false
    def s3(e):
        this = e.alloc(0x200)
        p, _ = make_progress(e, level=2)
        install_progress_stub(e, p)
        install_max_stub(e, 3)
        return {"regs": {"rcx": this}, "inputs": {"level": 2, "max_level": 3},
                "checks": [("cleared", 0, lambda a, c: al(a)),
                           ("gate_not_called", 0, lambda a, c: len(stub_calls_named(c, "0x144e2e820 advance_gate"))),
                           ("max_called", 2, lambda a, c: len(stub_calls_named(c, "0x144e0b640 max_level")))]}
    out.append(make("finalcleared_03_level_below_max", "level 2 < max 3 -> false; max resolver called twice (check + compare)", s3))

    # 4. level == max, gate true -> true
    def s4(e):
        this = e.alloc(0x200); e.label(this, "soul_subsystem")
        p, _ = make_progress(e, level=3); e.label(p, "progress")
        install_progress_stub(e, p)
        install_max_stub(e, 3)
        install_gate_stub(e, 1)
        return {"regs": {"rcx": this}, "inputs": {"level": 3, "max_level": 3, "gate": 1},
                "checks": [("cleared", 1, lambda a, c: al(a)),
                           ("gate_called_once", 1, lambda a, c: len(stub_calls_named(c, "0x144e2e820 advance_gate"))),
                           ("gate_this_arg", "soul_subsystem", lambda a, c: stub_calls_named(c, "0x144e2e820 advance_gate")[0]["this"]),
                           ("gate_progress_arg", "progress", lambda a, c: stub_calls_named(c, "0x144e2e820 advance_gate")[0]["progress"]),
                           ("gate_delta_arg", 0, lambda a, c: stub_calls_named(c, "0x144e2e820 advance_gate")[0]["r8d"])]}
    out.append(make("finalcleared_04_level_eq_max_gate_true", "level == max == 3 and gate(==0 delta) true -> true", s4))

    # 5. level == max, gate false -> false
    def s5(e):
        this = e.alloc(0x200)
        p, _ = make_progress(e, level=3)
        install_progress_stub(e, p)
        install_max_stub(e, 3)
        install_gate_stub(e, 0)
        return {"regs": {"rcx": this}, "inputs": {"level": 3, "max_level": 3, "gate": 0},
                "checks": [("cleared", 0, lambda a, c: al(a)),
                           ("gate_called_once", 1, lambda a, c: len(stub_calls_named(c, "0x144e2e820 advance_gate")))]}
    out.append(make("finalcleared_05_gate_false", "level == max but gate false -> false", s5))

    # 6. max negative -> false (jle)
    def s6(e):
        this = e.alloc(0x200)
        p, _ = make_progress(e, level=1)
        install_progress_stub(e, p)
        install_max_stub(e, -5)
        return {"regs": {"rcx": this}, "inputs": {"max_level": -5},
                "checks": [("cleared", 0, lambda a, c: al(a)),
                           ("gate_not_called", 0, lambda a, c: len(stub_calls_named(c, "0x144e2e820 advance_gate")))]}
    out.append(make("finalcleared_06_max_negative", "max level -5 -> false", s6))
    return out


# ---------------------------------------------------------------------------
# Group 8: soul_GetAssignedSoul 0x144e2d9b0 / byte map 0x144e2cf60
# ---------------------------------------------------------------------------

def build_assigned_vectors(emu: Emulator) -> list[dict]:
    entry = 0x144E2D9B0
    wrap = 0x144D1E430
    fn = "soul_GetAssignedSoul"
    out = []
    bounds = [
        "byte-key sparse map at this+0x140 is real in-object data (not stubbed)",
        "0x144c67fe0 TMap find (souls this+0x320) -> cell with soul def pointer or 0",
    ]
    SOUL_KEY = 0x77770000

    def make(vid, desc, setup):
        return run_vector(emu, vid=vid, fn_name=fn, entry_va=entry, wrapper_va=wrap,
                          desc=desc, stub_boundaries=bounds, setup=setup)

    def build_byte_map(e, this, entries_spec, *, bucket_count=4, use_external=False,
                       counts_equal=False):
        """entries_spec: list of (key_byte, soul_key_qword, next_i32)."""
        mapbase = this + 0x140
        e.w32(mapbase + 0x08, 1)
        e.w32(mapbase + 0x34, 1 if counts_equal else 0)
        e.w32(mapbase + 0x48, bucket_count)
        if use_external:
            buckets = e.alloc(0x40)
            e.w64(mapbase + 0x40, buckets)
            e.label(buckets, "byte_map_buckets")
            e.w32(mapbase + 0x38, 0xFFFFFFFF)
        else:
            # Inline bucket array occupies the 8 bytes at map+0x38..0x3f, so
            # inline buckets are limited to 2 dwords; map+0x40 is the heap pointer.
            assert bucket_count <= 2, "inline bucket table holds at most 2 entries"
            buckets = mapbase + 0x38
            for i in range(bucket_count):
                e.w32(buckets + i * 4, 0xFFFFFFFF)
            e.w64(mapbase + 0x40, 0)
        e_entries = e.alloc(max(len(entries_spec), 1) * 0x14 + 0x10)
        e.w64(mapbase, e_entries)
        e.label(e_entries, "byte_map_entries")
        for i, spec in enumerate(entries_spec):
            kb, val, nxt = spec
            base = e_entries + i * 0x14
            e.w8(base, kb)
            e.w64(base + 4, val)
            e.w32(base + 0x0C, nxt)
        return mapbase, buckets, e_entries

    # 1. counts equal -> lookup returns NULL without touching map fields
    def s1(e):
        this = e.alloc(0x500)
        e.w8(this + 0x3C0, 1); e.w8(this + 0x3C1, 0)
        build_byte_map(e, this, [], bucket_count=2, counts_equal=True)
        install_soul_map_stub(e, this + 0x320, {this + 0x320: {}})
        return {"regs": {"rcx": this, "rdx": 0x2A}, "inputs": {"key_byte": 0x2A, "map_counts_equal": True},
                "checks": [("assigned_soul", 0, lambda a, c: a & MASK64),
                           ("soul_map_not_called", 0, lambda a, c: len([x for x in c if x.get("stub") == "0x144c67fe0 map_find"]))]}
    out.append(make("assigned_01_counts_equal_null", "byte map [count]==[+0x34] -> early NULL -> 0", s1))

    # 2. bucket -1 -> null
    def s2(e):
        this = e.alloc(0x500)
        e.w8(this + 0x3C0, 1); e.w8(this + 0x3C1, 0)
        build_byte_map(e, this, [(0x2A, SOUL_KEY, -1)], bucket_count=2)
        install_soul_map_stub(e, this + 0x320, {this + 0x320: {}})
        return {"regs": {"rcx": this, "rdx": 0x2A}, "inputs": {"key_byte": 0x2A},
                "checks": [("assigned_soul", 0, lambda a, c: a & MASK64),
                           ("soul_map_not_called", 0, lambda a, c: len([x for x in c if x.get("stub") == "0x144c67fe0 map_find"]))]}
    out.append(make("assigned_02_empty_bucket", "bucket index -1 -> 0", s2))

    # 3. chain mismatch then hit (inline buckets)
    def s3(e):
        this = e.alloc(0x500); e.label(this, "soul_subsystem")
        e.w8(this + 0x3C0, 1); e.w8(this + 0x3C1, 0)
        soul = e.alloc(0x100); e.label(soul, "soul_def")
        mapbase, buckets, entries = build_byte_map(
            e, this, [(0x2B, 0x11110000, -1), (0x2A, SOUL_KEY, 0), (0x29, 0x22220000, -1)],
            bucket_count=2)
        # key 0x2A & 1 = 0 -> inline bucket 0 head entry 1 (mismatch 0x2B) -> next 0 hit 0x2A
        e.w32(buckets + 0 * 4, 1)
        e.label(SOUL_KEY, "soul_key_77770000")
        e.label(this + 0x320, "soul_map_this_plus_320")
        install_soul_map_stub(e, this + 0x320, {this + 0x320: {SOUL_KEY: soul}})
        return {"regs": {"rcx": this, "rdx": 0x2A},
                "inputs": {"key_byte": "0x2a", "bucket_table": [1, 0xffffffff],
                           "entry_chain": ["entry1 key 0x2b -> next 0", "entry0 key 0x2a -> soul key 0x77770000"]},
                "checks": [("assigned_soul", "soul_def", lambda a, c: emu.label_of(a & MASK64)),
                           ("soul_map_calls", 1, lambda a, c: len([x for x in c if x.get("stub") == "0x144c67fe0 map_find"])),
                           ("soul_map_key_arg", "soul_key_77770000", lambda a, c: [x for x in c if x.get("stub") == "0x144c67fe0 map_find"][0]["key"]),
                           ("soul_map_base_arg", "soul_map_this_plus_320", lambda a, c: [x for x in c if x.get("stub") == "0x144c67fe0 map_find"][0]["map_base"])]}
    out.append(make("assigned_03_chain_hit_inline_buckets", "inline buckets (2 slots): hash bucket 0 -> entry1(0x2b) -> entry0(0x2a) -> FindSoulByID(0x77770000)", s3))

    # 4. external buckets pointer used
    def s4(e):
        this = e.alloc(0x500); e.label(this, "soul_subsystem")
        e.w8(this + 0x3C0, 1); e.w8(this + 0x3C1, 0)
        soul = e.alloc(0x100); e.label(soul, "soul_def")
        mapbase, buckets, entries = build_byte_map(
            e, this, [(0x01, 0x33330000, -1)], bucket_count=4, use_external=True)
        # key 1 & 3 = 1 -> bucket[1] (inline at +0x38 is garbage -1, external must be used)
        e.w32(buckets + 1 * 4, 0)
        e.label(0x33330000, "soul_key_33330000")
        install_soul_map_stub(e, this + 0x320, {this + 0x320: {0x33330000: soul}})
        return {"regs": {"rcx": this, "rdx": 0x01},
                "inputs": {"key_byte": "0x01", "external_buckets": True, "soul_key": "0x33330000"},
                "checks": [("assigned_soul", "soul_def", lambda a, c: emu.label_of(a & MASK64)),
                           ("soul_map_key_arg", "soul_key_33330000", lambda a, c: [x for x in c if x.get("stub") == "0x144c67fe0 map_find"][0]["key"])]}
    out.append(make("assigned_04_external_buckets", "bucket pointer at map+0x40 used instead of inline +0x38", s4))

    # 5. chain miss ending -1 -> null
    def s5(e):
        this = e.alloc(0x500)
        e.w8(this + 0x3C0, 1); e.w8(this + 0x3C1, 0)
        mapbase, buckets, entries = build_byte_map(
            e, this, [(0x10, 0xAAA00000, 1), (0x11, 0xBBB00000, -1)], bucket_count=2)
        # key 0x12 & 1 = 0 -> bucket0 -> entry0 (mismatch 0x10) -> entry1 (mismatch 0x11) -> -1
        e.w32(buckets + 0 * 4, 0)
        install_soul_map_stub(e, this + 0x320, {this + 0x320: {}})
        return {"regs": {"rcx": this, "rdx": 0x12},
                "inputs": {"key_byte": "0x12", "chain": ["entry0 0x10", "entry1 0x11", "end -1"]},
                "checks": [("assigned_soul", 0, lambda a, c: a & MASK64),
                           ("soul_map_not_called", 0, lambda a, c: len([x for x in c if x.get("stub") == "0x144c67fe0 map_find"]))]}
    out.append(make("assigned_05_chain_miss", "inline bucket 0 -> entry0/1 mismatched -> next -1 -> 0", s5))

    # 6. soul key resolves to 0 map value (cell 0) -> FindSoulByID returns 0
    def s6(e):
        this = e.alloc(0x500); e.label(this, "soul_subsystem")
        e.w8(this + 0x3C0, 1); e.w8(this + 0x3C1, 0)
        mapbase, buckets, entries = build_byte_map(
            e, this, [(0x03, 0x44440000, -1)], bucket_count=2)
        e.w32(buckets + 1 * 4, 0)
        install_soul_map_stub(e, this + 0x320, {this + 0x320: {0x44440000: 0}})
        return {"regs": {"rcx": this, "rdx": 0x03},
                "inputs": {"key_byte": "0x03", "soul_key": "0x44440000", "soul_map_value": 0},
                "checks": [("assigned_soul", 0, lambda a, c: a & MASK64),
                           ("soul_map_calls", 1, lambda a, c: len([x for x in c if x.get("stub") == "0x144c67fe0 map_find"]))]}
    out.append(make("assigned_06_soul_map_value_zero", "byte map hit -> FindSoulByID value 0 -> returns 0", s6))
    return out


# ---------------------------------------------------------------------------
# Group 9: soul_GetRecentAcquiredSouls 0x144e2dcd0
# ---------------------------------------------------------------------------

def build_recent_vectors(emu: Emulator) -> list[dict]:
    entry = 0x144E2DCD0
    wrap = 0x144D20760
    fn = "soul_GetRecentAcquiredSouls"
    out = []
    bounds = [
        "0x1411400d0 TArray reserve -> scratch buffer",
        "0x14113f360 TArray grow -> scratch buffer grow",
        "0x144c67fe0 TMap find (this+0x320) -> cell containing soul def pointer or 0",
        "0x144e29da0 lazy cache init -> sets [this+0x3c0]=1,[this+0x3c1]=0 (only when flags require it)",
    ]

    def make(vid, desc, setup):
        return run_vector(emu, vid=vid, fn_name=fn, entry_va=entry, wrapper_va=wrap,
                          desc=desc, stub_boundaries=bounds, setup=setup)

    # 1. empty recent list -> out zeroed, no reserve/lookups
    def s1(e):
        this = e.alloc(0x500)
        e.w8(this + 0x3C0, 1); e.w8(this + 0x3C1, 0)
        e.w32(this + 0x120, 0)
        out_s = e.alloc(0x20); e.label(out_s, "out")
        install_reserve_stub(e)
        install_grow_stub(e)
        install_soul_map_stub(e, this + 0x320, {this + 0x320: {}})
        return {"regs": {"rcx": this, "rdx": out_s},
                "inputs": {"recent_count": 0},
                "checks": [("returned_out", "out", lambda a, c: emu.label_of(a & MASK64)),
                           ("out_ptr", 0, lambda a, c: emu.r64(out_s)),
                           ("out_count", 0, lambda a, c: emu.r32(out_s + 8)),
                           ("reserve_not_called", 0, lambda a, c: len(stub_calls_named(c, "0x1411400d0 array_reserve"))),
                           ("map_lookup_not_called", 0, lambda a, c: len([x for x in c if x.get("stub") == "0x144c67fe0 map_find"]))]}
    out.append(make("recent_01_empty", "this+0x120 == 0 -> out {0,0,0}, no reserve/lookups", s1))

    # 2. 4 recent keys: one miss, one null value, two hits -> 2 pointers appended
    def s2(e):
        this = e.alloc(0x500); e.label(this, "soul_subsystem")
        e.w8(this + 0x3C0, 1); e.w8(this + 0x3C1, 0)
        soul_a = e.alloc(0x100); e.label(soul_a, "soul_A")
        soul_b = e.alloc(0x100); e.label(soul_b, "soul_B")
        keys = e.alloc(0x40); e.label(keys, "recent_keys")
        K1, K2, K3, K4 = 0x11110000, 0x22220000, 0x33330000, 0x44440000
        e.w64(keys + 0, K1); e.w64(keys + 8, K2); e.w64(keys + 16, K3); e.w64(keys + 24, K4)
        e.w64(this + 0x118, keys); e.w32(this + 0x120, 4)
        e.label(K1, "key_11110000"); e.label(K2, "key_22220000"); e.label(K3, "key_33330000"); e.label(K4, "key_44440000")
        out_s = e.alloc(0x20); e.label(out_s, "out")
        install_reserve_stub(e)
        install_grow_stub(e)
        install_soul_map_stub(e, this + 0x320, {this + 0x320: {K1: soul_a, K2: 0, K4: soul_b}})
        return {"regs": {"rcx": this, "rdx": out_s},
                "inputs": {"recent_keys": ["key_11110000", "key_22220000", "key_33330000", "key_44440000"],
                           "map": {"key_11110000": "soul_A", "key_22220000": 0, "key_33330000": "miss", "key_44440000": "soul_B"}},
                "checks": [("returned_out", "out", lambda a, c: emu.label_of(a & MASK64)),
                           ("out_count", 2, lambda a, c: emu.r32(out_s + 8)),
                           ("out_cap", 4, lambda a, c: emu.r32(out_s + 0xc)),
                           ("out_element_0", "soul_A", lambda a, c: emu.label_of(emu.r64(emu.r64(out_s) + 0))),
                           ("out_element_1", "soul_B", lambda a, c: emu.label_of(emu.r64(emu.r64(out_s) + 8))),
                           ("reserve_called_once", 1, lambda a, c: len(stub_calls_named(c, "0x1411400d0 array_reserve"))),
                           ("map_lookup_calls", 4, lambda a, c: len([x for x in c if x.get("stub") == "0x144c67fe0 map_find"]))]}
    out.append(make("recent_02_filter_and_append", "4 recent keys: 2 hits non-null appended, 1 null value, 1 miss skipped", s2))

    # 3. forced growth path: reserve sets cap=1, count=3 -> grow on 2nd and 3rd append
    def s3(e):
        this = e.alloc(0x500); e.label(this, "soul_subsystem")
        e.w8(this + 0x3C0, 1); e.w8(this + 0x3C1, 0)
        souls = [e.alloc(0x100) for _ in range(3)]
        for i, sp in enumerate(souls):
            e.label(sp, f"soul_{i}")
        keys = e.alloc(0x40); e.label(keys, "recent_keys")
        ks = [0x55000000 + i for i in range(3)]
        for i, k in enumerate(ks):
            e.w64(keys + i * 8, k); e.label(k, f"key_{i}")
        e.w64(this + 0x118, keys); e.w32(this + 0x120, 3)
        out_s = e.alloc(0x20); e.label(out_s, "out")
        install_reserve_stub(e, cap_override=1)
        install_grow_stub(e)
        install_soul_map_stub(e, this + 0x320, {this + 0x320: {ks[i]: souls[i] for i in range(3)}})
        return {"regs": {"rcx": this, "rdx": out_s},
                "inputs": {"recent_keys": 3, "reserve_capacity": 1},
                "checks": [("out_count", 3, lambda a, c: emu.r32(out_s + 8)),
                           ("grow_calls", 2, lambda a, c: len(stub_calls_named(c, "0x14113f360 array_grow"))),
                           ("grow_ecx_args", ["0x808", "0x808"], lambda a, c: [x["ecx"] for x in stub_calls_named(c, "0x14113f360 array_grow")]),
                           ("out_element_0", "soul_0", lambda a, c: emu.label_of(emu.r64(emu.r64(out_s) + 0))),
                           ("out_element_1", "soul_1", lambda a, c: emu.label_of(emu.r64(emu.r64(out_s) + 8))),
                           ("out_element_2", "soul_2", lambda a, c: emu.label_of(emu.r64(emu.r64(out_s) + 16)))]}
    out.append(make("recent_03_grow_path", "reserve gives capacity 1; appending 3 elements grows twice (ecx=0x808) and preserves order", s3))

    # 4. lazy cache init branch: [this+0x3c0]==0 triggers 0x144e29da0 before first lookup
    def s4(e):
        this = e.alloc(0x500); e.label(this, "soul_subsystem")
        e.w8(this + 0x3C0, 0); e.w8(this + 0x3C1, 0)
        soul = e.alloc(0x100); e.label(soul, "soul_A")
        keys = e.alloc(0x20); e.label(keys, "recent_keys")
        K = 0x66660000; e.w64(keys, K); e.w64(keys + 8, 0x66660001)
        e.w64(this + 0x118, keys); e.w32(this + 0x120, 2)
        out_s = e.alloc(0x20); e.label(out_s, "out")
        install_reserve_stub(e); install_grow_stub(e)

        def init_h(uc, em):
            em.calls.append({"stub": "0x144e29da0 lazy_cache_init", "this": em.label_of(em.reg(UC_X86_REG_RCX))})
            th = em.reg(UC_X86_REG_RCX)
            em.w8(th + 0x3C0, 1); em.w8(th + 0x3C1, 0)
            return 0
        e.set_stub(0x144E29DA0, init_h)
        install_soul_map_stub(e, this + 0x320, {this + 0x320: {K: soul}})
        return {"regs": {"rcx": this, "rdx": out_s},
                "inputs": {"this_3c0": 0, "recent_count": 2},
                "checks": [("lazy_init_calls", 1, lambda a, c: len(stub_calls_named(c, "0x144e29da0 lazy_cache_init"))),
                           ("out_count", 1, lambda a, c: emu.r32(out_s + 8)),
                           ("out_element_0", "soul_A", lambda a, c: emu.label_of(emu.r64(emu.r64(out_s))))]}
    out.append(make("recent_04_lazy_cache_init", "[this+0x3c0]==0 -> 0x144e29da0 called once (sets flags), then normal lookup", s4))
    return out


# ---------------------------------------------------------------------------
# Group 10: soul_GrantKeyItem 0x144e2e240
# ---------------------------------------------------------------------------

def build_grant_vectors(emu: Emulator) -> list[dict]:
    entry = 0x144E2E240
    wrap = 0x144D22000
    fn = "soul_GrantKeyItem"
    out = []
    bounds = [
        "0x144e2dc40 progress resolver -> synthetic PlayerProgress (or NULL)",
        "0x144e0c540 final-level gate runs real body (0x144480680 DemoBuild runs real bytes)",
        "0x144e2cfd0 FindKeyItemByID runs real body; its TMap this+0x370 lookup 0x144c67fe0 is stubbed",
        "0x142f057b0 game instance resolver -> synthetic GI or NULL",
        "0x144de9ec0 metadata resolver -> synthetic meta or NULL",
        "0x14130a6e0 FName key comparison -> compares key ptr against real KEY_* literals 0x14793d2a0/0x14793cd58/0x147939960",
        "0x144dd9de0 metadata unlock -> log only",
        "0x14113f360 TArray grow -> scratch buffer grow (ecx=0x408)",
        "0x144e0c900 keydef condition resolver -> fixed resolved ptr/NULL per entry",
        "0x144e136c0 progress unlock -> log only",
        "0x142302eb0 delegate broadcast -> log only",
    ]
    KEY = 0x90010000
    KEY_OLD = 0x9000FFFF

    def make(vid, desc, setup):
        return run_vector(emu, vid=vid, fn_name=fn, entry_va=entry, wrapper_va=wrap,
                          desc=desc, stub_boundaries=bounds, setup=setup)

    def prepare_scene(e, *, progress, keydef_entries=None, key_present_map=True,
                      current_keys=None, current_cap=0, ever_keys=None, ever_cap=0,
                      gi=None, meta=None, key_name="KEY_GOLD",
                      cond_results=None, label_key="key_item"):
        """Build one GrantKeyItem scene.  progress=None means resolver NULL."""
        this = e.alloc(0x500)
        e.label(this, "soul_subsystem")
        e.w8(this + 0x3C0, 1)
        e.w8(this + 0x3C1, 0)
        key = KEY
        e.label(key, label_key)
        this_p = progress
        install_progress_stub(e, this_p)
        keydef = e.alloc(0x200)
        e.label(keydef, "keydef")
        if key_present_map:
            e.label(this + 0x370, "key_map_this_plus_370")
            install_soul_map_stub(e, this + 0x370, {this + 0x370: {key: keydef}})
        else:
            install_soul_map_stub(e, this + 0x370, {this + 0x370: {}})
        # keydef unlock condition entries at +0x68 / +0x70 (stride 0x28)
        entries = keydef_entries or []
        if entries:
            block = e.alloc(len(entries) * 0x28)
            e.w64(keydef + 0x68, block)
            e.w32(keydef + 0x70, len(entries))
            cond_state = {}
            for i, (active, result_lbl_or_val) in enumerate(entries):
                eb = block + i * 0x28
                e.w64(eb + 8, 1 if active else 0)
                cond_state[eb] = result_lbl_or_val
            def cond_h(uc, em):
                eb = em.reg(UC_X86_REG_RCX)
                val = cond_state.get(eb, 0)
                em.calls.append({
                    "stub": "0x144e0c900 keydef_condition",
                    "va": "0x144e0c900",
                    "entry": em.label_of(eb),
                    "returned": em.label_of(val) if val else "NULL",
                })
                return val or 0
            e.set_stub(0x144E0C900, cond_h)
        else:
            e.w64(keydef + 0x68, 0)
            e.w32(keydef + 0x70, 0)
            def cond_h(uc, em):
                em.calls.append({"stub": "0x144e0c900 keydef_condition", "va": "0x144e0c900",
                                 "entry": em.label_of(em.reg(UC_X86_REG_RCX)), "returned": "NULL"})
                return 0
            e.set_stub(0x144E0C900, cond_h)

        def unlock_progress_h(uc, em):
            em.calls.append({
                "stub": "0x144e136c0 progress_unlock", "va": "0x144e136c0",
                "progress": em.label_of(em.reg(UC_X86_REG_RCX)),
                "resolved": em.label_of(em.reg(UC_X86_REG_RDX)),
            })
            return 0
        e.set_stub(0x144E136C0, unlock_progress_h)

        # key arrays current (this+0xc8/+d0/+cc) and ever (this+0xd8/+e0/+dc)
        cur_keys = current_keys or []
        cur_buf = e.alloc(max(current_cap, len(cur_keys), 1) * 8 + 16)
        e.label(cur_buf, "current_key_array")
        for i, k in enumerate(cur_keys):
            e.w64(cur_buf + i * 8, k)
        e.w64(this + 0xC8, cur_buf)
        e.w32(this + 0xD0, len(cur_keys))
        e.w32(this + 0xD4, current_cap)
        ev_keys = ever_keys or []
        ev_buf = e.alloc(max(ever_cap, len(ev_keys), 1) * 8 + 16)
        e.label(ev_buf, "ever_key_array")
        for i, k in enumerate(ev_keys):
            e.w64(ev_buf + i * 8, k)
        e.w64(this + 0xD8, ev_buf)
        e.w32(this + 0xE0, len(ev_keys))
        e.w32(this + 0xE4, ever_cap)
        install_grow_stub(e)
        install_broadcast_stub(e)

        def gi_h(uc, em):
            em.calls.append({"stub": "0x142f057b0 game_instance", "va": "0x142f057b0",
                             "this": em.label_of(em.reg(UC_X86_REG_RCX)),
                             "returned": em.label_of(gi) if gi else "NULL"})
            return gi or 0
        e.set_stub(0x142F057B0, gi_h)

        def meta_h(uc, em):
            em.calls.append({"stub": "0x144de9ec0 metadata", "va": "0x144de9ec0",
                             "gi": em.label_of(em.reg(UC_X86_REG_RCX)),
                             "returned": em.label_of(meta) if meta else "NULL"})
            return meta or 0
        e.set_stub(0x144DE9EC0, meta_h)

        key_names = {key: key_name} if key_name else {}

        def cmp_h(uc, em):
            kptr = em.reg(UC_X86_REG_RCX)
            lit = em.reg(UC_X86_REG_RDX)
            lit_name = KEY_LITERALS.get(lit, f"0x{lit:x}")
            kname = key_names.get(kptr)
            res = 1 if kname == lit_name else 0
            em.calls.append({
                "stub": "0x14130a6e0 key_name_compare", "va": "0x14130a6e0",
                "key": em.label_of(kptr), "literal": lit_name, "match": bool(res),
            })
            return res
        e.set_stub(0x14130A6E0, cmp_h)

        def unlock_meta_h(uc, em):
            em.calls.append({
                "stub": "0x144dd9de0 meta_unlock", "va": "0x144dd9de0",
                "meta": em.label_of(em.reg(UC_X86_REG_RCX)),
                "key": em.label_of(em.reg(UC_X86_REG_RDX)),
                "r8d": em.reg(UC_X86_REG_R8) & MASK32,
            })
            return 0
        e.set_stub(0x144DD9DE0, unlock_meta_h)
        return this, key, keydef

    # 1. final-level gate 0x144e0c540 true -> early false
    def s1(e):
        p, _ = make_progress(e, level=3, coins=0, num_levels=3, rate_f32=1.0)
        this, key, keydef = prepare_scene(e, progress=p)
        return {"regs": {"rcx": this, "rdx": key},
                "inputs": {"progress_level": 3, "data_num_levels": 3},
                "checks": [("granted", 0, lambda a, c: al(a)),
                           ("progress_resolver_calls", 1, lambda a, c: len(stub_calls_named(c, "0x144e2dc40 progress_resolver"))),
                           ("key_lookup_not_called", 0, lambda a, c: len([x for x in c if x.get("stub") == "0x144c67fe0 map_find"])),
                           ("broadcast_not_called", 0, lambda a, c: len(stub_calls_named(c, "0x142302eb0 broadcast")))]}
    out.append(make("grant_01_final_level_blocks", "level==num_levels(3, >1) -> 0x144e0c540 true -> return 0 before key lookup", s1))

    # 2. key def not found -> false
    def s2(e):
        this, key, keydef = prepare_scene(e, progress=0, key_present_map=False)
        return {"regs": {"rcx": this, "rdx": key},
                "inputs": {"progress": None, "key_map": "miss"},
                "checks": [("granted", 0, lambda a, c: al(a)),
                           ("map_lookup_calls", 1, lambda a, c: len([x for x in c if x.get("stub") == "0x144c67fe0 map_find"])),
                           ("broadcast_not_called", 0, lambda a, c: len(stub_calls_named(c, "0x142302eb0 broadcast")))]}
    out.append(make("grant_02_keydef_not_found", "progress NULL skips final gate; FindKeyItemByID miss -> 0", s2))

    def resolved_scene(e, *, key_name="KEY_GOLD", gi=True, meta=True, keydef_entries=True,
                       current_keys=None, current_cap=0, ever_keys=None, ever_cap=0,
                       progress_nonnull=True):
        p = None
        if progress_nonnull:
            p, _ = make_progress(e, level=1, coins=0, num_levels=3, rate_f32=1.0)
            e.label(p, "progress")
        gi_ptr = e.alloc(0x40) if gi else 0
        meta_ptr = e.alloc(0x40) if meta else 0
        if gi_ptr:
            e.label(gi_ptr, "game_instance")
        if meta_ptr:
            e.label(meta_ptr, "drunken_meta")
        resolved1 = e.alloc(0x40) if keydef_entries else 0
        if resolved1:
            e.label(resolved1, "resolved_unlock_condition")
        entries = []
        if keydef_entries:
            entries = [(False, 0), (True, resolved1), (True, 0)]
        this, key, keydef = prepare_scene(
            e, progress=p, keydef_entries=entries, gi=gi_ptr, meta=meta_ptr,
            key_name=key_name, current_keys=current_keys, current_cap=current_cap,
            ever_keys=ever_keys, ever_cap=ever_cap)
        e.label(this + 0x58, "soul_subsystem+0x58")
        return this, key, p, gi_ptr, meta_ptr, resolved1

    # 3. KEY_GOLD unlock + append both arrays + condition loop + broadcast
    def s3(e):
        this, key, p, gi, meta, res1 = resolved_scene(e, key_name="KEY_GOLD")
        return {"regs": {"rcx": this, "rdx": key},
                "inputs": {"progress_level": 1, "num_levels": 3, "key_name": "KEY_GOLD",
                           "current_array": [], "ever_array": [], "keydef_conditions": ["inactive", "resolved", "null_result"]},
                "checks": [
                    ("granted", 1, lambda a, c: al(a)),
                    ("current_count", 1, lambda a, c: emu.r32(this + 0xD0)),
                    ("current_key0", "key_item", lambda a, c: emu.label_of(emu.r64(emu.r64(this + 0xC8)))),
                    ("ever_count", 1, lambda a, c: emu.r32(this + 0xE0)),
                    ("ever_key0", "key_item", lambda a, c: emu.label_of(emu.r64(emu.r64(this + 0xD8)))),
                    ("grow_calls", 2, lambda a, c: len(stub_calls_named(c, "0x14113f360 array_grow"))),
                    ("grow_fmt", ["0x408", "0x408"], lambda a, c: [x["ecx"] for x in stub_calls_named(c, "0x14113f360 array_grow")]),
                    ("compare_literals", ["KEY_SILVER", "KEY_GOLD"], lambda a, c: [x["literal"] for x in stub_calls_named(c, "0x14130a6e0 key_name_compare")]),
                    ("meta_unlock_calls", 1, lambda a, c: len(stub_calls_named(c, "0x144dd9de0 meta_unlock"))),
                    ("meta_unlock_meta", "drunken_meta", lambda a, c: stub_calls_named(c, "0x144dd9de0 meta_unlock")[0]["meta"]),
                    ("meta_unlock_key", "key_item", lambda a, c: stub_calls_named(c, "0x144dd9de0 meta_unlock")[0]["key"]),
                    ("meta_unlock_flag", 1, lambda a, c: stub_calls_named(c, "0x144dd9de0 meta_unlock")[0]["r8d"]),
                    ("condition_resolver_calls", 2, lambda a, c: len(stub_calls_named(c, "0x144e0c900 keydef_condition"))),
                    ("progress_unlock_calls", 1, lambda a, c: len(stub_calls_named(c, "0x144e136c0 progress_unlock"))),
                    ("progress_unlock_resolved", "resolved_unlock_condition", lambda a, c: stub_calls_named(c, "0x144e136c0 progress_unlock")[0]["resolved"]),
                    ("progress_unlock_progress", "progress", lambda a, c: stub_calls_named(c, "0x144e136c0 progress_unlock")[0]["progress"]),
                    ("broadcast_calls", 1, lambda a, c: len(stub_calls_named(c, "0x142302eb0 broadcast"))),
                    ("broadcast_delegate", "soul_subsystem+0x58", lambda a, c: stub_calls_named(c, "0x142302eb0 broadcast")[0]["delegate"]),
                    ("progress_resolver_calls", 2, lambda a, c: len(stub_calls_named(c, "0x144e2dc40 progress_resolver"))),
                ]}
    out.append(make("grant_03_gold_append_unlock_broadcast", "new KEY_GOLD keydef: gate false, append current+ever (grow x2), silver/gold compare -> meta unlock(meta,key,1), 1 condition applied, broadcast, true", s3))

    # 4. KEY_SILVER matches first literal
    def s4(e):
        this, key, p, gi, meta, res1 = resolved_scene(e, key_name="KEY_SILVER", keydef_entries=False)
        return {"regs": {"rcx": this, "rdx": key}, "inputs": {"key_name": "KEY_SILVER"},
                "checks": [("granted", 1, lambda a, c: al(a)),
                           ("compare_literals", ["KEY_SILVER"], lambda a, c: [x["literal"] for x in stub_calls_named(c, "0x14130a6e0 key_name_compare")]),
                           ("meta_unlock_calls", 1, lambda a, c: len(stub_calls_named(c, "0x144dd9de0 meta_unlock"))),
                           ("condition_loop_calls", 0, lambda a, c: len(stub_calls_named(c, "0x144e0c900 keydef_condition"))),
                           ("broadcast_calls", 1, lambda a, c: len(stub_calls_named(c, "0x142302eb0 broadcast")))]}
    out.append(make("grant_04_silver_first_literal", "KEY_SILVER matches first literal -> short-circuit compare, unlock, no keydef condition entries", s4))

    # 5. KEY_GODDESS_FRAGMENT matches third literal
    def s5(e):
        this, key, p, gi, meta, res1 = resolved_scene(e, key_name="KEY_GODDESS_FRAGMENT", keydef_entries=False)
        return {"regs": {"rcx": this, "rdx": key}, "inputs": {"key_name": "KEY_GODDESS_FRAGMENT"},
                "checks": [("granted", 1, lambda a, c: al(a)),
                           ("compare_literals", ["KEY_SILVER", "KEY_GOLD", "KEY_GODDESS_FRAGMENT"], lambda a, c: [x["literal"] for x in stub_calls_named(c, "0x14130a6e0 key_name_compare")]),
                           ("meta_unlock_calls", 1, lambda a, c: len(stub_calls_named(c, "0x144dd9de0 meta_unlock")))]}
    out.append(make("grant_05_goddess_fragment_third_literal", "KEY_GODDESS_FRAGMENT matches third literal after silver/gold misses -> unlock", s5))

    # 6. unrelated key name -> compares all three, no unlock
    def s6(e):
        this, key, p, gi, meta, res1 = resolved_scene(e, key_name="KEY_OTHER", keydef_entries=False)
        return {"regs": {"rcx": this, "rdx": key}, "inputs": {"key_name": "KEY_OTHER"},
                "checks": [("granted", 1, lambda a, c: al(a)),
                           ("compare_literals", ["KEY_SILVER", "KEY_GOLD", "KEY_GODDESS_FRAGMENT"], lambda a, c: [x["literal"] for x in stub_calls_named(c, "0x14130a6e0 key_name_compare")]),
                           ("compare_matches", [False, False, False], lambda a, c: [x["match"] for x in stub_calls_named(c, "0x14130a6e0 key_name_compare")]),
                           ("meta_unlock_calls", 0, lambda a, c: len(stub_calls_named(c, "0x144dd9de0 meta_unlock"))),
                           ("broadcast_calls", 1, lambda a, c: len(stub_calls_named(c, "0x142302eb0 broadcast")))]}
    out.append(make("grant_06_other_key_no_unlock", "unmatched key name compares all 3 literals, no meta unlock; arrays appended and broadcast still happen", s6))

    # 7. game instance NULL -> skip metadata block
    def s7(e):
        this, key, p, gi, meta, res1 = resolved_scene(e, key_name="KEY_GOLD", gi=False, meta=False)
        return {"regs": {"rcx": this, "rdx": key}, "inputs": {"game_instance": None, "key_name": "KEY_GOLD"},
                "checks": [("granted", 1, lambda a, c: al(a)),
                           ("gi_calls", 1, lambda a, c: len(stub_calls_named(c, "0x142f057b0 game_instance"))),
                           ("meta_calls", 0, lambda a, c: len(stub_calls_named(c, "0x144de9ec0 metadata"))),
                           ("compare_calls", 0, lambda a, c: len(stub_calls_named(c, "0x14130a6e0 key_name_compare"))),
                           ("meta_unlock_calls", 0, lambda a, c: len(stub_calls_named(c, "0x144dd9de0 meta_unlock"))),
                           ("current_count", 1, lambda a, c: emu.r32(this + 0xD0)),
                           ("broadcast_calls", 1, lambda a, c: len(stub_calls_named(c, "0x142302eb0 broadcast")))]}
    out.append(make("grant_07_gameinstance_null", "0x142f057b0 NULL -> skips meta resolver/compare/unlock; arrays still appended, keydef loop runs, broadcast", s7))

    # 8. metadata NULL -> skip compare/unlock
    def s8(e):
        this, key, p, gi, meta, res1 = resolved_scene(e, key_name="KEY_GOLD", gi=True, meta=False)
        return {"regs": {"rcx": this, "rdx": key}, "inputs": {"metadata": None},
                "checks": [("granted", 1, lambda a, c: al(a)),
                           ("gi_calls", 1, lambda a, c: len(stub_calls_named(c, "0x142f057b0 game_instance"))),
                           ("meta_calls", 1, lambda a, c: len(stub_calls_named(c, "0x144de9ec0 metadata"))),
                           ("compare_calls", 0, lambda a, c: len(stub_calls_named(c, "0x14130a6e0 key_name_compare"))),
                           ("meta_unlock_calls", 0, lambda a, c: len(stub_calls_named(c, "0x144dd9de0 meta_unlock"))),
                           ("broadcast_calls", 1, lambda a, c: len(stub_calls_named(c, "0x142302eb0 broadcast")))]}
    out.append(make("grant_08_metadata_null", "game instance present but 0x144de9ec0 NULL -> skips compare/unlock", s8))

    # 9. duplicate in BOTH arrays -> r10b=0 -> early return 1 without broadcast or second progress call
    def s9(e):
        p, _ = make_progress(e, level=1, coins=0, num_levels=3)
        this, key, keydef = prepare_scene(
            e, progress=p, keydef_entries=[(True, 0)], gi=0, meta=0,
            current_keys=[KEY], current_cap=4, ever_keys=[KEY], ever_cap=4)
        return {"regs": {"rcx": this, "rdx": key},
                "inputs": {"current_array": ["key_item"], "ever_array": ["key_item"]},
                "checks": [("granted", 1, lambda a, c: al(a)),
                           ("current_count", 1, lambda a, c: emu.r32(this + 0xD0)),
                           ("ever_count", 1, lambda a, c: emu.r32(this + 0xE0)),
                           ("grow_calls", 0, lambda a, c: len(stub_calls_named(c, "0x14113f360 array_grow"))),
                           ("progress_resolver_calls", 1, lambda a, c: len(stub_calls_named(c, "0x144e2dc40 progress_resolver"))),
                           ("condition_calls", 0, lambda a, c: len(stub_calls_named(c, "0x144e0c900 keydef_condition"))),
                           ("broadcast_calls", 0, lambda a, c: len(stub_calls_named(c, "0x142302eb0 broadcast")))]}
    out.append(make("grant_09_duplicate_both_arrays", "key already in current and ever: no appends; ever duplicate with r10b=0 -> skip broadcast/keydef loop, return 1", s9))

    # 10. duplicate in current only; ever missing -> ever appended, second loop + broadcast run
    def s10(e):
        p, _ = make_progress(e, level=1, coins=0, num_levels=3)
        res = e.alloc(0x40); e.label(res, "resolved_cond")
        this, key, keydef = prepare_scene(
            e, progress=p, keydef_entries=[(True, res)], gi=0, meta=0,
            current_keys=[KEY], current_cap=4, ever_keys=[], ever_cap=0)
        return {"regs": {"rcx": this, "rdx": key},
                "inputs": {"current_array": ["key_item"], "ever_array": []},
                "checks": [("granted", 1, lambda a, c: al(a)),
                           ("current_count", 1, lambda a, c: emu.r32(this + 0xD0)),
                           ("ever_count", 1, lambda a, c: emu.r32(this + 0xE0)),
                           ("ever_key0", "key_item", lambda a, c: emu.label_of(emu.r64(emu.r64(this + 0xD8)))),
                           ("grow_calls", 1, lambda a, c: len(stub_calls_named(c, "0x14113f360 array_grow"))),
                           ("grow_fmt", ["0x408"], lambda a, c: [x["ecx"] for x in stub_calls_named(c, "0x14113f360 array_grow")]),
                           ("progress_resolver_calls", 2, lambda a, c: len(stub_calls_named(c, "0x144e2dc40 progress_resolver"))),
                           ("condition_calls", 1, lambda a, c: len(stub_calls_named(c, "0x144e0c900 keydef_condition"))),
                           ("progress_unlock_calls", 1, lambda a, c: len(stub_calls_named(c, "0x144e136c0 progress_unlock"))),
                           ("broadcast_calls", 1, lambda a, c: len(stub_calls_named(c, "0x142302eb0 broadcast")))]}
    out.append(make("grant_10_duplicate_current_only", "duplicate in current, absent from ever: append ever only, progress/keydef loop and broadcast run", s10))

    # 11. duplicate in ever only (current missing): append current (r10b=1), then ever dup path jumps to broadcast, skipping second progress loop
    def s11(e):
        p, _ = make_progress(e, level=1, coins=0, num_levels=3)
        res = e.alloc(0x40); e.label(res, "resolved_cond")
        this, key, keydef = prepare_scene(
            e, progress=p, keydef_entries=[(True, res)], gi=0, meta=0,
            current_keys=[], current_cap=0, ever_keys=[KEY], ever_cap=4)
        return {"regs": {"rcx": this, "rdx": key},
                "inputs": {"current_array": [], "ever_array": ["key_item"], "inconsistent": True},
                "checks": [("granted", 1, lambda a, c: al(a)),
                           ("current_count", 1, lambda a, c: emu.r32(this + 0xD0)),
                           ("current_key0", "key_item", lambda a, c: emu.label_of(emu.r64(emu.r64(this + 0xC8)))),
                           ("ever_count", 1, lambda a, c: emu.r32(this + 0xE0)),
                           ("grow_calls", 1, lambda a, c: len(stub_calls_named(c, "0x14113f360 array_grow"))),
                           ("progress_resolver_calls", 1, lambda a, c: len(stub_calls_named(c, "0x144e2dc40 progress_resolver"))),
                           ("condition_calls", 0, lambda a, c: len(stub_calls_named(c, "0x144e0c900 keydef_condition"))),
                           ("progress_unlock_calls", 0, lambda a, c: len(stub_calls_named(c, "0x144e136c0 progress_unlock"))),
                           ("broadcast_calls", 1, lambda a, c: len(stub_calls_named(c, "0x142302eb0 broadcast")))]}
    out.append(make("grant_11_ever_duplicate_current_missing", "inconsistent state: append current (r10b=1) then ever duplicate out-of-line 0x144e2e412 -> jump to broadcast, skip second progress resolver/keydef loop, return 1", s11))

    # 12. current array full at cap 1 -> grow copies old entry, then append
    def s12(e):
        p, _ = make_progress(e, level=1, coins=0, num_levels=3)
        this, key, keydef = prepare_scene(
            e, progress=p, keydef_entries=[], gi=0, meta=0,
            current_keys=[KEY_OLD], current_cap=1, ever_keys=[], ever_cap=0)
        e.label(KEY_OLD, "old_key_item")
        return {"regs": {"rcx": this, "rdx": key},
                "inputs": {"current_array": ["old_key_item"], "current_capacity": 1},
                "checks": [("granted", 1, lambda a, c: al(a)),
                           ("current_count", 2, lambda a, c: emu.r32(this + 0xD0)),
                           ("current_key0", "old_key_item", lambda a, c: emu.label_of(emu.r64(emu.r64(this + 0xC8)))),
                           ("current_key1", "key_item", lambda a, c: emu.label_of(emu.r64(emu.r64(this + 0xC8) + 8))),
                           ("grow_calls", 2, lambda a, c: len(stub_calls_named(c, "0x14113f360 array_grow"))),
                           ("first_grow_old_count", 1, lambda a, c: stub_calls_named(c, "0x14113f360 array_grow")[0]["old_count"]),
                           ("first_grow_old_cap", 1, lambda a, c: stub_calls_named(c, "0x14113f360 array_grow")[0]["old_cap"]),
                           ("first_grow_new_cap", 2, lambda a, c: stub_calls_named(c, "0x14113f360 array_grow")[0]["new_cap"])]}
    out.append(make("grant_12_current_grow_preserves_old", "current count==cap==1: grow (ecx=0x408) copies old entry and appends key -> [old, key]", s12))
    return out


# ---------------------------------------------------------------------------
# Group 11: soul_RemoveKeyItem 0x144e342a0
# ---------------------------------------------------------------------------

def build_removekey_vectors(emu: Emulator) -> list[dict]:
    entry = 0x144E342A0
    wrap = 0x144D26E70
    fn = "soul_RemoveKeyItem"
    out = []
    bounds = [
        "0x1468f2448 memmove IAT slot -> real byte copy trampoline (via 0x1467d653b jump slot)",
        "0x142302eb0 delegate broadcast -> log only",
    ]

    def make(vid, desc, setup):
        return run_vector(emu, vid=vid, fn_name=fn, entry_va=entry, wrapper_va=wrap,
                          desc=desc, stub_boundaries=bounds, setup=setup)

    def scene(e, keys, cap=None, key_to_remove=None, key_label="remove_key"):
        this = e.alloc(0x500)
        e.label(this, "soul_subsystem")
        e.label(this + 0x58, "delegate_this_plus_58")
        cap = len(keys) if cap is None else cap
        arr = e.alloc(max(cap, len(keys), 1) * 8 + 16)
        e.label(arr, "current_key_array")
        for i, k in enumerate(keys):
            e.w64(arr + i * 8, k)
        e.w64(this + 0xC8, arr)
        e.w32(this + 0xD0, len(keys))
        e.w32(this + 0xD4, cap)
        patch_memmove(e)
        install_broadcast_stub(e)
        if key_to_remove is None:
            sk = 0xDEAD0000
        else:
            sk = key_to_remove
            e.label(sk, key_label)
        return this, arr, sk

    # 1. empty array -> false, no calls
    def s1(e):
        this, arr, key = scene(e, [], key_to_remove=0xAA000001)
        return {"regs": {"rcx": this, "rdx": key}, "inputs": {"count": 0},
                "checks": [("removed_any", 0, lambda a, c: al(a)),
                           ("count_after", 0, lambda a, c: emu.r32(this + 0xD0)),
                           ("memmove_calls", 0, lambda a, c: len(stub_calls_named(c, "memmove"))),
                           ("broadcast_calls", 0, lambda a, c: len(stub_calls_named(c, "0x142302eb0 broadcast")))]}
    out.append(make("removekey_01_empty", "count==0 -> return 0, no memmove/broadcast", s1))

    # 2. remove middle element
    def s2(e):
        keys = [0xAA000001, 0xAA000002, 0xAA000003]
        for k in keys: e.label(k, f"key_{k:x}")
        this, arr, key = scene(e, keys, key_to_remove=0xAA000002)
        return {"regs": {"rcx": this, "rdx": key}, "inputs": {"array": [hex(k) for k in keys], "remove": "key_aa000002"},
                "checks": [("removed_any", 1, lambda a, c: al(a)),
                           ("count_after", 2, lambda a, c: emu.r32(this + 0xD0)),
                           ("arr0", "key_aa000001", lambda a, c: emu.label_of(emu.r64(arr))),
                           ("arr1", "key_aa000003", lambda a, c: emu.label_of(emu.r64(arr + 8))),
                           ("broadcast_calls", 1, lambda a, c: len(stub_calls_named(c, "0x142302eb0 broadcast"))),
                           ("broadcast_delegate", "delegate_this_plus_58", lambda a, c: stub_calls_named(c, "0x142302eb0 broadcast")[0]["delegate"])]}
    out.append(make("removekey_02_single_middle", "[A,B,C] remove B -> in-place [A,C], count 2, broadcast, true", s2))

    # 3. remove multiple non-adjacent
    def s3(e):
        keys = [0xBB000001, 0xAA000009, 0xBB000001, 0xAA000008, 0xBB000001]
        for k in set(keys): e.label(k, f"key_{k:x}")
        this, arr, key = scene(e, keys, key_to_remove=0xBB000001)
        return {"regs": {"rcx": this, "rdx": key},
                "inputs": {"array": [hex(k) for k in keys], "remove": "key_bb000001 (3 occurrences)"},
                "checks": [("removed_any", 1, lambda a, c: al(a)),
                           ("count_after", 2, lambda a, c: emu.r32(this + 0xD0)),
                           ("arr0", "key_aa000009", lambda a, c: emu.label_of(emu.r64(arr))),
                           ("arr1", "key_aa000008", lambda a, c: emu.label_of(emu.r64(arr + 8))),
                           ("broadcast_calls", 1, lambda a, c: len(stub_calls_named(c, "0x142302eb0 broadcast"))),
                           ("memmove_calls_ge1", True, lambda a, c: len(stub_calls_named(c, "memmove")) >= 1)]}
    out.append(make("removekey_03_multiple_occurrences", "[K,A,K,B,K] remove K -> [A,B], count 2, broadcast, true", s3))

    # 4. key absent -> false, no memmove/broadcast
    def s4(e):
        keys = [0xAA000001, 0xAA000002]
        for k in keys: e.label(k, f"key_{k:x}")
        this, arr, key = scene(e, keys, key_to_remove=0xCC000001, key_label="absent_key")
        return {"regs": {"rcx": this, "rdx": key}, "inputs": {"array": [hex(k) for k in keys], "remove": "absent_key"},
                "checks": [("removed_any", 0, lambda a, c: al(a)),
                           ("count_after", 2, lambda a, c: emu.r32(this + 0xD0)),
                           ("arr0", "key_aa000001", lambda a, c: emu.label_of(emu.r64(arr))),
                           ("arr1", "key_aa000002", lambda a, c: emu.label_of(emu.r64(arr + 8))),
                           ("memmove_calls", 0, lambda a, c: len(stub_calls_named(c, "memmove"))),
                           ("broadcast_calls", 0, lambda a, c: len(stub_calls_named(c, "0x142302eb0 broadcast")))]}
    out.append(make("removekey_04_absent", "key not in [A,B] -> no memmove, count unchanged, returns 0, no broadcast", s4))

    # 5. remove all occurrences -> count 0 but removed>0 -> broadcast & true
    def s5(e):
        keys = [0xBB000001, 0xBB000001]
        e.label(0xBB000001, "key_bb000001")
        this, arr, key = scene(e, keys, key_to_remove=0xBB000001)
        return {"regs": {"rcx": this, "rdx": key},
                "inputs": {"array": [hex(k) for k in keys], "remove": "key_bb000001"},
                "checks": [("removed_any", 1, lambda a, c: al(a)),
                           ("count_after", 0, lambda a, c: emu.r32(this + 0xD0)),
                           ("broadcast_calls", 1, lambda a, c: len(stub_calls_named(c, "0x142302eb0 broadcast")))]}
    out.append(make("removekey_05_all_removed", "[K,K] remove K -> count 0, removed>0 so broadcast and return true", s5))

    # 6. first element kept, later removed, memmove shifts kept run
    def s6(e):
        keys = [0xAA000001, 0xBB000001, 0xAA000002, 0xBB000001]
        for k in set(keys): e.label(k, f"key_{k:x}")
        this, arr, key = scene(e, keys, key_to_remove=0xBB000001)
        return {"regs": {"rcx": this, "rdx": key},
                "inputs": {"array": [hex(k) for k in keys], "remove": "key_bb000001"},
                "checks": [("removed_any", 1, lambda a, c: al(a)),
                           ("count_after", 2, lambda a, c: emu.r32(this + 0xD0)),
                           ("arr0", "key_aa000001", lambda a, c: emu.label_of(emu.r64(arr))),
                           ("arr1", "key_aa000002", lambda a, c: emu.label_of(emu.r64(arr + 8))),
                           ("broadcast_calls", 1, lambda a, c: len(stub_calls_named(c, "0x142302eb0 broadcast")))]}
    out.append(make("removekey_06_kept_runs_compacted", "[A,K,B,K] remove K -> [A,B] via run compaction and memmove", s6))

    # 7. rdx=0 (null key) removes NULL entries too (no null guard)
    def s7(e):
        keys = [0, 0xAA000001, 0]
        e.label(0xAA000001, "key_aa000001")
        this, arr, key = scene(e, keys, key_to_remove=None)
        return {"regs": {"rcx": this, "rdx": 0},
                "inputs": {"array": [0, "key_aa000001", 0], "remove": None},
                "checks": [("removed_any", 1, lambda a, c: al(a)),
                           ("count_after", 1, lambda a, c: emu.r32(this + 0xD0)),
                           ("arr0", "key_aa000001", lambda a, c: emu.label_of(emu.r64(arr))),
                           ("broadcast_calls", 1, lambda a, c: len(stub_calls_named(c, "0x142302eb0 broadcast")))]}
    out.append(make("removekey_07_null_key_removes_nulls", "rdx==0 has no early guard: filters NULL entries from [NULL,A,NULL]", s7))
    return out


# ---------------------------------------------------------------------------
# Group 12: helper soul_GatherReturnKeys 0x144e2b060
# ---------------------------------------------------------------------------

def build_gather_vectors(emu: Emulator) -> list[dict]:
    entry = 0x144E2B060
    wrap = None
    fn = "helper_soul_GatherReturnKeys"
    out = []
    bounds = [
        "0x144e2dc40 progress resolver -> synthetic PlayerProgress or NULL",
        "0x144e0aec0 level-data resolver -> synthetic LevelData (0x144e0a880 real tail-jump runs)",
        "0x144e0a7a0 real body returns [progress+0x270]",
        "0x1414ae5b0/0x1414d5a90 reflected-entry resolver/weak-resolve -> synthetic objects",
        "0x144d053b0 class resolver -> synthetic class object",
        "0x14113f360 TArray grow -> scratch buffer grow (ecx=0x408)",
    ]

    def make(vid, desc, setup):
        return run_vector(emu, vid=vid, fn_name=fn, entry_va=entry, wrapper_va=wrap,
                          desc=desc, stub_boundaries=bounds, setup=setup)

    def install_level_stub(e, L):
        def h(uc, em):
            em.calls.append({
                "stub": "0x144e0aec0 level_data_resolver", "va": "0x144e0aec0",
                "progress": em.label_of(em.reg(UC_X86_REG_RCX)),
                "level": s32(em.reg(UC_X86_REG_RDX) & MASK32),
                "returned": em.label_of(L) if L else "NULL",
            })
            return L or 0
        e.set_stub(0x144E0AEC0, h)

    # 1. progress NULL -> out zeroed, returns &out
    def s1(e):
        this = e.alloc(0x300); e.label(this, "soul_subsystem")
        out_s = e.alloc(0x20); e.label(out_s, "out")
        install_progress_stub(e, 0)
        return {"regs": {"rcx": this, "rdx": out_s}, "inputs": {"progress": None},
                "checks": [("returned_out", "out", lambda a, c: emu.label_of(a & MASK64)),
                           ("out_ptr", 0, lambda a, c: emu.r64(out_s)),
                           ("out_count", 0, lambda a, c: emu.r32(out_s + 8)),
                           ("level_resolver_not_called", 0, lambda a, c: len(stub_calls_named(c, "0x144e0aec0 level_data_resolver")))]}
    out.append(make("gather_01_progress_null", "progress resolver NULL -> out {0,0,0}, no level resolve", s1))

    # 2. level data NULL -> out empty
    def s2(e):
        this = e.alloc(0x300); e.label(this, "soul_subsystem")
        p, _ = make_progress(e, level=2)
        e.label(p, "progress")
        out_s = e.alloc(0x20); e.label(out_s, "out")
        install_progress_stub(e, p)
        install_level_stub(e, 0)
        return {"regs": {"rcx": this, "rdx": out_s}, "inputs": {"progress_level": 2, "level_data": None},
                "checks": [("returned_out", "out", lambda a, c: emu.label_of(a & MASK64)),
                           ("out_count", 0, lambda a, c: emu.r32(out_s + 8)),
                           ("level_resolver_calls", 1, lambda a, c: len(stub_calls_named(c, "0x144e0aec0 level_data_resolver"))),
                           ("level_arg", 2, lambda a, c: stub_calls_named(c, "0x144e0aec0 level_data_resolver")[0]["level"]),
                           ("resolver_not_called", 0, lambda a, c: len(stub_calls_named(c, "0x1414ae5b0 reflect_resolve")))]}
    out.append(make("gather_02_leveldata_null", "0x144e0a880(progress) -> 0x144e0aec0(progress, level=2) NULL -> out empty", s2))

    # 3. group selection + entry walk + dedupe + grow
    def s3(e):
        this = e.alloc(0x300); e.label(this, "soul_subsystem")
        K1, K2, KDUP = 0x11110001, 0x11110002, 0x11110001
        e.label(K1, "K1"); e.label(K2, "K2")
        groups = [
            (1, [(True, [(0xBAD10001, True, "R_trap")]), (True, [(0xBAD10002, True, "R_trap2")])]),
            (2, [
                (False, []),                                              # +8 == 0 skip
                (True, [(K1, True, "R1")]),                               # direct hit -> K1
                (True, [None, (K2, True, "R2")]),                         # null then weak retry -> K2
                (True, [(K1, True, "R1_dup")]),                           # duplicate key K1 ignored
                (True, [(0xBAD00001, False, "R_badclass")]),              # class fail
                (True, [(0, True, "R_nullkey")]),                         # key == 0
                (True, [None]),                                           # fail after retry
            ]),
            (0, [(True, [(0xBAD10003, True, "R_unused")])]),                # other idx never visited
        ]
        p, L, c, mapping = setup_level_scene(
            e, level=2, max_level=5, idx270=2, idx26c=5, idx274=1,
            group_specs=groups)
        out_s = e.alloc(0x20); e.label(out_s, "out")
        install_progress_stub(e, p)
        install_level_stub(e, L)
        install_grow_stub(e)
        return {"regs": {"rcx": this, "rdx": out_s},
                "inputs": {"level": 2, "progress_270": 2, "progress_26c": 5, "progress_274": 1,
                           "computed_group_index": 2,
                           "groups": {"1": "skipped (trap entries)", "2": "selected: 7 entries", "0": "skipped"}},
                "checks": [
                    ("returned_out", "out", lambda a, c: emu.label_of(a & MASK64)),
                    ("out_count", 2, lambda a, c: emu.r32(out_s + 8)),
                    ("out_key0", "K1", lambda a, c: emu.label_of(emu.r64(emu.r64(out_s)))),
                    ("out_key1", "K2", lambda a, c: emu.label_of(emu.r64(emu.r64(out_s) + 8))),
                    ("grow_calls", 2, lambda a, c: len(stub_calls_named(c, "0x14113f360 array_grow"))),
                    ("grow_fmt", ["0x408", "0x408"], lambda a, c: [x["ecx"] for x in stub_calls_named(c, "0x14113f360 array_grow")]),
                    ("resolver_calls", 8, lambda a, c: len(stub_calls_named(c, "0x1414ae5b0 reflect_resolve"))),
                    ("weak_resolver_calls", 2, lambda a, c: len(stub_calls_named(c, "0x1414d5a90 weak_resolve"))),
                    ("class_resolver_calls", 5, lambda a, c: len(stub_calls_named(c, "0x144d053b0 class_resolver"))),
                ]}
    out.append(make("gather_03_group_select_entries", "idx = (2<5)+1 = 2; only group 2 scanned: skip flag0, direct R1, null->weak->R2, duplicate K1, bad class, key0, null retry; out [K1,K2]", s3))

    # 4. threshold not less: 0x144e0a7a0 result == progress+0x26c -> idx = 0 + 274
    def s4(e):
        this = e.alloc(0x300); e.label(this, "soul_subsystem")
        K = 0x22220001; e.label(K, "K_threshold")
        groups = [
            (3, [(True, [(0xBAD10004, True, "R_wrong")])]),
            (2, [(True, [(K, True, "R_hit")])]),
        ]
        p, L, c, mapping = setup_level_scene(
            e, level=2, max_level=5, idx270=5, idx26c=5, idx274=2,
            group_specs=groups)
        out_s = e.alloc(0x20); e.label(out_s, "out")
        install_progress_stub(e, p); install_level_stub(e, L); install_grow_stub(e)
        return {"regs": {"rcx": this, "rdx": out_s},
                "inputs": {"progress_270": 5, "progress_26c": 5, "progress_274": 2, "computed_group_index": 2},
                "checks": [("out_count", 1, lambda a, c: emu.r32(out_s + 8)),
                           ("out_key0", "K_threshold", lambda a, c: emu.label_of(emu.r64(emu.r64(out_s)))),
                           ("resolver_calls", 1, lambda a, c: len(stub_calls_named(c, "0x1414ae5b0 reflect_resolve")))]}
    out.append(make("gather_04_index_threshold_equal", "[progress+0x270]==[progress+0x26c] -> setl false (0), +[+0x274]=2 -> group 2 selected (not 3)", s4))

    # 5. empty matching group -> out empty, no resolver calls
    def s5(e):
        this = e.alloc(0x300); e.label(this, "soul_subsystem")
        groups = [(0, [])]
        p, L, c, mapping = setup_level_scene(
            e, level=1, max_level=1, idx270=0, idx26c=0, idx274=0, group_specs=groups)
        out_s = e.alloc(0x20); e.label(out_s, "out")
        install_progress_stub(e, p); install_level_stub(e, L); install_grow_stub(e)
        return {"regs": {"rcx": this, "rdx": out_s},
                "inputs": {"computed_group_index": 0, "matching_entries": 0},
                "checks": [("out_count", 0, lambda a, c: emu.r32(out_s + 8)),
                           ("resolver_calls", 0, lambda a, c: len(stub_calls_named(c, "0x1414ae5b0 reflect_resolve"))),
                           ("grow_calls", 0, lambda a, c: len(stub_calls_named(c, "0x14113f360 array_grow")))]}
    out.append(make("gather_05_empty_group", "matching group has 0 entries -> out stays empty", s5))
    return out


# ---------------------------------------------------------------------------
# Group 13: soul_ReturnKeyItemOnCurrentWin 0x144e35a30
# ---------------------------------------------------------------------------

def build_returnkey_vectors(emu: Emulator) -> list[dict]:
    entry = 0x144E35A30
    wrap = 0x144D27660
    fn = "soul_ReturnKeyItemOnCurrentWin"
    out = []
    bounds = [
        "0x144e2b060 gather helper -> stub returning synthetic out array (or real body in integration vector)",
        "0x1411c4430 free -> log only (zeroes nothing, returns)",
        "0x144e2e240 GrantKeyItem -> log only (returns 1)",
        "0x1412bc710 post-grant callback -> log only",
    ]

    def make(vid, desc, setup, bounds_override=None):
        return run_vector(emu, vid=vid, fn_name=fn, entry_va=entry, wrapper_va=wrap,
                          desc=desc, stub_boundaries=bounds_override or bounds, setup=setup)

    def scene(e, *, gather_keys, current_keys=None, key=0x70000001, key_label="return_key"):
        this = e.alloc(0x500); e.label(this, "soul_subsystem")
        e.label(this + 0xE8, "callback_this_plus_e8")
        # current key array this+0xc8
        cur = current_keys or []
        arr = e.alloc(max(len(cur), 1) * 8 + 16)
        e.label(arr, "current_key_array")
        for i, k in enumerate(cur):
            e.w64(arr + i * 8, k)
        e.w64(this + 0xC8, arr); e.w32(this + 0xD0, len(cur)); e.w32(this + 0xD4, len(cur))
        e.label(key, key_label)
        # gather out buffer
        gout_arr = e.alloc(max(len(gather_keys), 1) * 8 + 16)
        e.label(gout_arr, "gather_out_array")
        for i, k in enumerate(gather_keys):
            e.w64(gout_arr + i * 8, k)

        def gather_h(uc, em):
            out_ptr = em.reg(UC_X86_REG_RDX)
            em.w64(out_ptr, gout_arr if gather_keys else 0)
            em.w32(out_ptr + 8, len(gather_keys))
            em.w32(out_ptr + 0xC, len(gather_keys))
            em.calls.append({
                "stub": "0x144e2b060 gather_return_keys", "va": "0x144e2b060",
                "this": em.label_of(em.reg(UC_X86_REG_RCX)),
                "out_ptr": em.label_of(out_ptr),
                "out_array": em.label_of(gout_arr) if gather_keys else "NULL",
                "out_count": len(gather_keys),
            })
            return out_ptr
        e.set_stub(0x144E2B060, gather_h)

        def free_h(uc, em):
            em.calls.append({"stub": "0x1411c4430 free", "va": "0x1411c4430",
                             "ptr": em.label_of(em.reg(UC_X86_REG_RCX))})
            return 0
        e.set_stub(0x1411C4430, free_h)

        def grant_h(uc, em):
            em.calls.append({
                "stub": "0x144e2e240 GrantKeyItem", "va": "0x144e2e240",
                "this": em.label_of(em.reg(UC_X86_REG_RCX)),
                "key": em.label_of(em.reg(UC_X86_REG_RDX)),
            })
            return 1
        e.set_stub(0x144E2E240, grant_h)

        def cb_h(uc, em):
            em.calls.append({
                "stub": "0x1412bc710 post_grant_callback", "va": "0x1412bc710",
                "rcx": em.label_of(em.reg(UC_X86_REG_RCX)),
                "rdx": em.label_of(em.reg(UC_X86_REG_RDX)),
            })
            return 0
        e.set_stub(0x1412BC710, cb_h)
        return this, key, gout_arr

    # 1. null key -> 0, no calls
    def s1(e):
        this = e.alloc(0x400)
        return {"regs": {"rcx": this, "rdx": 0}, "inputs": {"key": None},
                "checks": [("returned", 0, lambda a, c: al(a)),
                           ("calls", 0, lambda a, c: len(c))]}
    out.append(make("returnkey_01_null_key", "rdx==0 -> return false immediately, no stubs called", s1))

    # 2. key not in gathered return list -> free out array, return 0
    def s2(e):
        A, K = 0x7000000A, 0x70000001
        e.label(A, "key_A"); e.label(K, "return_key")
        this, key, gout = scene(e, gather_keys=[A], current_keys=[], key=K)
        return {"regs": {"rcx": this, "rdx": key}, "inputs": {"gather_out": ["key_A"], "key": "return_key"},
                "checks": [("returned", 0, lambda a, c: al(a)),
                           ("gather_calls", 1, lambda a, c: len(stub_calls_named(c, "0x144e2b060 gather_return_keys"))),
                           ("free_calls", 1, lambda a, c: len(stub_calls_named(c, "0x1411c4430 free"))),
                           ("free_ptr", "gather_out_array", lambda a, c: stub_calls_named(c, "0x1411c4430 free")[0]["ptr"]),
                           ("grant_calls", 0, lambda a, c: len(stub_calls_named(c, "0x144e2e240 GrantKeyItem"))),
                           ("callback_calls", 0, lambda a, c: len(stub_calls_named(c, "0x1412bc710 post_grant_callback")))]}
    out.append(make("returnkey_02_not_in_out", "gathered list [A] does not contain key -> frees out array, returns false", s2))

    # 3. key in out, not current -> free, GrantKeyItem, callback, return 1
    def s3(e):
        K, A = 0x70000001, 0x7000000A
        e.label(K, "return_key"); e.label(A, "key_A")
        this, key, gout = scene(e, gather_keys=[A, K], current_keys=[A], key=K)
        return {"regs": {"rcx": this, "rdx": key},
                "inputs": {"gather_out": ["key_A", "return_key"], "current_array": ["key_A"], "key": "return_key"},
                "checks": [("returned", 1, lambda a, c: al(a)),
                           ("free_calls", 1, lambda a, c: len(stub_calls_named(c, "0x1411c4430 free"))),
                           ("grant_calls", 1, lambda a, c: len(stub_calls_named(c, "0x144e2e240 GrantKeyItem"))),
                           ("grant_this", "soul_subsystem", lambda a, c: stub_calls_named(c, "0x144e2e240 GrantKeyItem")[0]["this"]),
                           ("grant_key", "return_key", lambda a, c: stub_calls_named(c, "0x144e2e240 GrantKeyItem")[0]["key"]),
                           ("callback_calls", 1, lambda a, c: len(stub_calls_named(c, "0x1412bc710 post_grant_callback"))),
                           ("callback_rcx", "callback_this_plus_e8", lambda a, c: stub_calls_named(c, "0x1412bc710 post_grant_callback")[0]["rcx"]),
                           ("broadcast_not_called", 0, lambda a, c: len(stub_calls_named(c, "0x142302eb0 broadcast")))]}
    out.append(make("returnkey_03_grant_and_callback", "key in gathered list, absent from current array -> free, GrantKeyItem(this,key), callback(this+0xe8), return true", s3))

    # 4. key in out AND already current -> free, no grant/callback, return 1
    def s4(e):
        K = 0x70000001; e.label(K, "return_key")
        this, key, gout = scene(e, gather_keys=[K], current_keys=[K], key=K)
        return {"regs": {"rcx": this, "rdx": key},
                "inputs": {"gather_out": ["return_key"], "current_array": ["return_key"]},
                "checks": [("returned", 1, lambda a, c: al(a)),
                           ("free_calls", 1, lambda a, c: len(stub_calls_named(c, "0x1411c4430 free"))),
                           ("grant_calls", 0, lambda a, c: len(stub_calls_named(c, "0x144e2e240 GrantKeyItem"))),
                           ("callback_calls", 0, lambda a, c: len(stub_calls_named(c, "0x1412bc710 post_grant_callback")))]}
    out.append(make("returnkey_04_already_current", "key in gathered list and already in current array -> skip grant/callback, return true", s4))

    # 5. gather returns empty -> no free (ptr 0), return 0
    def s5(e):
        K = 0x70000001; e.label(K, "return_key")
        this, key, gout = scene(e, gather_keys=[], current_keys=[], key=K)
        return {"regs": {"rcx": this, "rdx": key}, "inputs": {"gather_out": []},
                "checks": [("returned", 0, lambda a, c: al(a)),
                           ("free_calls", 0, lambda a, c: len(stub_calls_named(c, "0x1411c4430 free"))),
                           ("grant_calls", 0, lambda a, c: len(stub_calls_named(c, "0x144e2e240 GrantKeyItem")))]}
    out.append(make("returnkey_05_empty_gather", "gather returns count 0 / ptr NULL -> no free, returns false", s5))

    # 6. integration: real gather helper 0x144e2b060 feeds the return path
    def s6(e):
        K = 0x70000001; e.label(K, "return_key")
        this = e.alloc(0x500); e.label(this, "soul_subsystem")
        e.label(this + 0xE8, "callback_this_plus_e8")
        # current array empty
        cur_buf = e.alloc(0x20)
        e.w64(this + 0xC8, cur_buf); e.w32(this + 0xD0, 0); e.w32(this + 0xD4, 0)
        p, L, c, mapping = setup_level_scene(
            e, level=1, max_level=1, idx270=0, idx26c=0, idx274=0,
            group_specs=[(0, [(True, [(K, True, "R_return")])])])
        install_progress_stub(e, p)
        def lvl_h(uc, em):
            em.calls.append({"stub": "0x144e0aec0 level_data_resolver", "va": "0x144e0aec0",
                             "level": s32(em.reg(UC_X86_REG_RDX) & MASK32),
                             "returned": "level_data"})
            return L
        e.set_stub(0x144E0AEC0, lvl_h)
        install_grow_stub(e)
        free_calls = []
        def free_h(uc, em):
            free_calls.append(em.reg(UC_X86_REG_RCX))
            em.calls.append({"stub": "0x1411c4430 free", "va": "0x1411c4430",
                             "ptr": f"0x{em.reg(UC_X86_REG_RCX):x}"})
            return 0
        e.set_stub(0x1411C4430, free_h)
        def grant_h(uc, em):
            em.calls.append({"stub": "0x144e2e240 GrantKeyItem", "va": "0x144e2e240",
                             "this": em.label_of(em.reg(UC_X86_REG_RCX)),
                             "key": em.label_of(em.reg(UC_X86_REG_RDX))})
            return 1
        e.set_stub(0x144E2E240, grant_h)
        def cb_h(uc, em):
            em.calls.append({"stub": "0x1412bc710 post_grant_callback", "va": "0x1412bc710",
                             "rcx": em.label_of(em.reg(UC_X86_REG_RCX))})
            return 0
        e.set_stub(0x1412BC710, cb_h)
        return {"regs": {"rcx": this, "rdx": K},
                "inputs": {"level": 1, "group0": [{"flag": 1, "key": "return_key"}], "current_array": []},
                "checks": [("returned", 1, lambda a, c: al(a)),
                           ("level_resolver_calls", 1, lambda a, c: len(stub_calls_named(c, "0x144e0aec0 level_data_resolver"))),
                           ("grow_calls", 1, lambda a, c: len(stub_calls_named(c, "0x14113f360 array_grow"))),
                           ("free_calls", 1, lambda a, c: len(stub_calls_named(c, "0x1411c4430 free"))),
                           ("free_nonnull", True, lambda a, c: len(free_calls) == 1 and free_calls[0] != 0),
                           ("grant_calls", 1, lambda a, c: len(stub_calls_named(c, "0x144e2e240 GrantKeyItem"))),
                           ("grant_key", "return_key", lambda a, c: stub_calls_named(c, "0x144e2e240 GrantKeyItem")[0]["key"]),
                           ("callback_calls", 1, lambda a, c: len(stub_calls_named(c, "0x1412bc710 post_grant_callback")))]}
    out.append(make("returnkey_06_integration_real_gather", "real 0x144e2b060 gathers key from group 0 -> return path frees out array, grants key, invokes callback, returns true",
                    s6, bounds_override=[
                        "0x144e2b060 real body executed inside 0x144e35a30; its internals use progress/level/entry/class/grow stubs",
                        "0x1411c4430 free, 0x144e2e240 GrantKeyItem, 0x1412bc710 callback -> log only",
                    ]))
    return out


# ---------------------------------------------------------------------------
# Group 14: helper_soul_CanAdvanceLevelGate 0x144e2e820
# ---------------------------------------------------------------------------

def build_gate_vectors(emu: Emulator) -> list[dict]:
    entry = 0x144E2E820
    fn = "helper_soul_CanAdvanceLevelGate"
    out = []
    bounds = [
        "0x144e2dc40 progress resolver -> synthetic PlayerProgress (or NULL)",
        "0x144e0b640 max-level resolver -> synthetic int (stub)",
        "0x144e0aec0 level-data resolver -> synthetic LevelData / NULL",
        "0x1414ae5b0/0x1414d5a90 reflected-entry resolver/weak-resolve -> synthetic objects",
        "0x144d053b0 class resolver -> synthetic class object",
    ]

    def make(vid, desc, setup):
        return run_vector(emu, vid=vid, fn_name=fn, entry_va=entry, wrapper_va=None,
                          desc=desc, stub_boundaries=bounds, setup=setup)

    def install_max_stub(e, value):
        def h(uc, em):
            em.calls.append({"stub": "0x144e0b640 max_level", "returned": value})
            return value
        e.set_stub(0x144E0B640, h)

    def install_level_stub(e, L):
        def h(uc, em):
            em.calls.append({
                "stub": "0x144e0aec0 level_data_resolver", "va": "0x144e0aec0",
                "progress": em.label_of(em.reg(UC_X86_REG_RCX)),
                "level": s32(em.reg(UC_X86_REG_RDX) & MASK32),
                "returned": em.label_of(L) if L else "NULL",
            })
            return L or 0
        e.set_stub(0x144E0AEC0, h)

    def gate_scene(e, *, level=1, max_level=5, idx274=0, delta=0, exists=1, approval=0,
                   threshold=0, this_31a=0, entries=None, current_keys=None,
                   L_null=False, progress_null=False):
        this = e.alloc(0x500)
        e.label(this, "soul_subsystem")
        e.w8(this + 0x31A, this_31a)
        cur = current_keys or []
        arr = e.alloc(max(len(cur), 1) * 8 + 16)
        for i, k in enumerate(cur):
            e.w64(arr + i * 8, k)
        e.w64(this + 0xC8, arr)
        e.w32(this + 0xD0, len(cur))
        e.w32(this + 0xD4, len(cur))
        p, _ = make_progress(e, level=level)
        e.w32(p + 0x274, idx274)
        e.label(p, "progress")
        install_progress_stub(e, 0 if progress_null else p)
        install_max_stub(e, max_level)
        L = None
        if not L_null:
            L = e.alloc(0x120)
            e.label(L, "level_data")
            e.w8(L + 0x90, exists)
            e.w8(L + 0x91, approval)
            e.w32(L + 0xA8, threshold)
            c = make_class_object(e)
            ents = entries or []
            block, mapping = layout_entry_block(e, c, ents)
            e.w64(L + 0x98, block if ents else 0)
            e.w32(L + 0xA0, len(ents))
            install_entry_resolver(e, mapping, class_obj=c)
        install_level_stub(e, L)
        return this, p, L

    # 1. progress NULL -> false
    def s1(e):
        this, p, L = gate_scene(e, progress_null=True)
        return {"regs": {"rcx": this, "rdx": 0, "r8": 0}, "inputs": {"progress": None},
                "checks": [("allowed", 0, lambda a, c: al(a)),
                           ("max_not_called", 0, lambda a, c: len(stub_calls_named(c, "0x144e0b640 max_level"))),
                           ("level_not_called", 0, lambda a, c: len(stub_calls_named(c, "0x144e0aec0 level_data_resolver")))]}
    out.append(make("gate_01_progress_null", "rdx==0 -> false before max/level resolution", s1))

    # 2. level data NULL -> false
    def s2(e):
        this, p, L = gate_scene(e, level=2, max_level=5, L_null=True)
        return {"regs": {"rcx": this, "rdx": p, "r8": 0}, "inputs": {"level": 2, "max_level": 5, "level_data": None},
                "checks": [("allowed", 0, lambda a, c: al(a)),
                           ("level_resolver_calls", 1, lambda a, c: len(stub_calls_named(c, "0x144e0aec0 level_data_resolver"))),
                           ("level_resolver_arg", 2, lambda a, c: stub_calls_named(c, "0x144e0aec0 level_data_resolver")[0]["level"])]}
    out.append(make("gate_02_leveldata_null", "level=min(5,2)=2 resolver returns NULL -> false", s2))

    # 3. L+0x90 exists flag == 0 -> false, entries not scanned
    def s3(e):
        K = 0x60000001
        this, p, L = gate_scene(e, exists=0, entries=[(True, [(K, True, "R_never")])],
                                current_keys=[K])
        return {"regs": {"rcx": this, "rdx": p, "r8": 0},
                "inputs": {"level_data_90_exists": 0, "entries": 1, "current_keys": ["K"]},
                "checks": [("allowed", 0, lambda a, c: al(a)),
                           ("resolver_not_called", 0, lambda a, c: len(stub_calls_named(c, "0x1414ae5b0 reflect_resolve")))]}
    out.append(make("gate_03_exists_flag_zero", "level data +0x90 == 0 -> false without scanning entries", s3))

    # 4. approval=0, [p+0x274]+delta < [L+0xa8] -> false
    def s4(e):
        K = 0x60000001
        this, p, L = gate_scene(e, exists=1, approval=0, idx274=2, threshold=10,
                                entries=[(True, [(K, True, "R_never")])], current_keys=[K])
        return {"regs": {"rcx": this, "rdx": p, "r8": 3},
                "inputs": {"idx274": 2, "delta": 3, "threshold": 10},
                "checks": [("allowed", 0, lambda a, c: al(a)),
                           ("resolver_not_called", 0, lambda a, c: len(stub_calls_named(c, "0x1414ae5b0 reflect_resolve")))]}
    out.append(make("gate_04_counter_below_threshold", "approval byte 0: 2+3=5 < threshold 10 -> false, entries not scanned", s4))

    # 5. approval=0, counter sum == threshold (not less) -> proceeds, single key present -> true
    def s5(e):
        K = 0x60000001; e.label(K, "key_K1")
        c = None
        this, p, L = gate_scene(e, max_level=5, level=1, exists=1, approval=0, idx274=7, threshold=10,
                                entries=[(True, [(K, True, "R_K1")])], current_keys=[K])
        return {"regs": {"rcx": this, "rdx": p, "r8": 3},
                "inputs": {"level": 1, "max_level": 5, "idx274": 7, "delta": 3, "threshold": 10,
                           "entries": [{"flag": 1, "key": "key_K1"}], "current_keys": ["key_K1"]},
                "checks": [("allowed", 1, lambda a, c: al(a)),
                           ("level_resolver_arg", 1, lambda a, c: stub_calls_named(c, "0x144e0aec0 level_data_resolver")[0]["level"]),
                           ("resolver_calls", 1, lambda a, c: len(stub_calls_named(c, "0x1414ae5b0 reflect_resolve"))),
                           ("class_calls", 1, lambda a, c: len(stub_calls_named(c, "0x144d053b0 class_resolver")))]}
    out.append(make("gate_05_counter_equal_threshold_key_present", "approval 0: 7+3 == 10 (jl false) -> scan: active entry resolves to current key -> true", s5))

    # 6. approval=1 requires this+0x31a != 0
    def s6(e):
        K = 0x60000001
        this, p, L = gate_scene(e, exists=1, approval=1, this_31a=0, idx274=0, threshold=100,
                                entries=[(True, [(K, True, "R_K1")])], current_keys=[K])
        return {"regs": {"rcx": this, "rdx": p, "r8": 0},
                "inputs": {"approval_byte_91": 1, "this_31a": 0},
                "checks": [("allowed", 0, lambda a, c: al(a)),
                           ("resolver_not_called", 0, lambda a, c: len(stub_calls_named(c, "0x1414ae5b0 reflect_resolve")))]}
    out.append(make("gate_06_approval_needs_31a", "approval byte 1 and this+0x31a==0 -> false before threshold/entries", s6))

    # 7. approval=1 and this+0x31a=1 -> skips counter threshold, scans entries -> true
    def s7(e):
        K = 0x60000001; e.label(K, "key_K1")
        this, p, L = gate_scene(e, exists=1, approval=1, this_31a=1, idx274=0, threshold=100,
                                entries=[(True, [(K, True, "R_K1")])], current_keys=[K])
        return {"regs": {"rcx": this, "rdx": p, "r8": 0},
                "inputs": {"approval_byte_91": 1, "this_31a": 1, "idx274": 0, "threshold": 100},
                "checks": [("allowed", 1, lambda a, c: al(a)),
                           ("resolver_calls", 1, lambda a, c: len(stub_calls_named(c, "0x1414ae5b0 reflect_resolve")))]}
    out.append(make("gate_07_approval_with_31a_set", "approval byte 1 + this+0x31a=1 bypasses counter check; key present -> true", s7))

    # 8. no entries -> vacuously true
    def s8(e):
        this, p, L = gate_scene(e, exists=1, approval=0, idx274=0, threshold=0, entries=[], current_keys=[])
        return {"regs": {"rcx": this, "rdx": p, "r8": 0}, "inputs": {"entries": 0},
                "checks": [("allowed", 1, lambda a, c: al(a)),
                           ("resolver_not_called", 0, lambda a, c: len(stub_calls_named(c, "0x1414ae5b0 reflect_resolve")))]}
    out.append(make("gate_08_empty_entries", "no gating entries to check -> returns true", s8))

    # 9. second key missing from current array -> false
    def s9(e):
        K1, K2 = 0x60000001, 0x60000002
        e.label(K1, "key_K1"); e.label(K2, "key_K2")
        this, p, L = gate_scene(e, exists=1, approval=0, idx274=0, threshold=0,
                                entries=[(True, [(K1, True, "R_K1")]), (True, [(K2, True, "R_K2")])],
                                current_keys=[K1])
        return {"regs": {"rcx": this, "rdx": p, "r8": 0},
                "inputs": {"entries": ["key_K1", "key_K2"], "current_keys": ["key_K1"]},
                "checks": [("allowed", 0, lambda a, c: al(a)),
                           ("resolver_calls", 2, lambda a, c: len(stub_calls_named(c, "0x1414ae5b0 reflect_resolve"))),
                           ("class_calls", 2, lambda a, c: len(stub_calls_named(c, "0x144d053b0 class_resolver")))]}
    out.append(make("gate_09_second_key_missing", "entry1 key present; entry2 key K2 absent from current array -> false", s9))

    # 10. inactive entry (flag 0 at entry+8) skipped
    def s10(e):
        K = 0x60000001; e.label(K, "key_K1")
        this, p, L = gate_scene(e, exists=1, approval=0, idx274=0, threshold=0,
                                entries=[(False, []), (True, [(K, True, "R_K1")])],
                                current_keys=[K])
        return {"regs": {"rcx": this, "rdx": p, "r8": 0},
                "inputs": {"entry0_flag": 0, "entry1_key": "key_K1"},
                "checks": [("allowed", 1, lambda a, c: al(a)),
                           ("resolver_calls", 1, lambda a, c: len(stub_calls_named(c, "0x1414ae5b0 reflect_resolve")))]}
    out.append(make("gate_10_inactive_entry_skipped", "entry with qword [entry+8]==0 skipped; active entry present -> true", s10))

    # 11. unresolved active entry -> false
    def s11(e):
        this, p, L = gate_scene(e, exists=1, approval=0, idx274=0, threshold=0,
                                entries=[(True, [None, None])], current_keys=[])
        return {"regs": {"rcx": this, "rdx": p, "r8": 0},
                "inputs": {"active_entry_resolver": "NULL twice (weak retry)"},
                "checks": [("allowed", 0, lambda a, c: al(a)),
                           ("resolver_calls", 2, lambda a, c: len(stub_calls_named(c, "0x1414ae5b0 reflect_resolve"))),
                           ("weak_calls", 1, lambda a, c: len(stub_calls_named(c, "0x1414d5a90 weak_resolve"))),
                           ("class_calls", 0, lambda a, c: len(stub_calls_named(c, "0x144d053b0 class_resolver")))]}
    out.append(make("gate_11_unresolved_entry", "active entry resolver NULL then weak retry NULL -> key NULL -> false", s11))

    # 12. class check failure -> false
    def s12(e):
        K = 0x60000001; e.label(K, "key_K1")
        this, p, L = gate_scene(e, exists=1, approval=0, idx274=0, threshold=0,
                                entries=[(True, [(K, False, "R_badclass")])], current_keys=[K])
        return {"regs": {"rcx": this, "rdx": p, "r8": 0},
                "inputs": {"entry_class_check": "fail"},
                "checks": [("allowed", 0, lambda a, c: al(a)),
                           ("resolver_calls", 1, lambda a, c: len(stub_calls_named(c, "0x1414ae5b0 reflect_resolve"))),
                           ("class_calls", 1, lambda a, c: len(stub_calls_named(c, "0x144d053b0 class_resolver")))]}
    out.append(make("gate_12_class_check_fails", "reflected class check mismatch -> treated as key NULL -> false", s12))

    # 13. resolved key pointer zero -> false
    def s13(e):
        this, p, L = gate_scene(e, exists=1, approval=0, idx274=0, threshold=0,
                                entries=[(True, [(0, True, "R_nullkey")])], current_keys=[])
        return {"regs": {"rcx": this, "rdx": p, "r8": 0},
                "inputs": {"entry_key": None},
                "checks": [("allowed", 0, lambda a, c: al(a)),
                           ("resolver_calls", 1, lambda a, c: len(stub_calls_named(c, "0x1414ae5b0 reflect_resolve")))]}
    out.append(make("gate_13_null_key", "resolved object key [R+0x2c]==0 -> key test fails -> false", s13))

    # 14. level passed to resolver is min(max_level, progress+0x19c)
    def s14(e):
        this, p, L = gate_scene(e, level=3, max_level=1, exists=1, approval=0, idx274=0, threshold=0)
        return {"regs": {"rcx": this, "rdx": p, "r8": 0},
                "inputs": {"progress_level_19c": 3, "max_level": 1},
                "checks": [("allowed", 1, lambda a, c: al(a)),
                           ("level_resolver_arg", 1, lambda a, c: stub_calls_named(c, "0x144e0aec0 level_data_resolver")[0]["level"])]}
    out.append(make("gate_14_level_min_clamp", "max_level=1, progress+0x19c=3 -> level resolver called with min=1, not 3", s14))
    return out


# ---------------------------------------------------------------------------
# Group 15: soul_TryAdvanceGameLevelOnRoundStart 0x144e35b20
# ---------------------------------------------------------------------------

def build_advance_vectors(emu: Emulator) -> list[dict]:
    entry = 0x144E35B20
    wrap = 0x144D2AA70
    fn = "soul_TryAdvanceGameLevelOnRoundStart"
    out = []
    bounds = [
        "0x144e2dc40 progress resolver -> synthetic PlayerProgress or NULL",
        "0x144e0b640 max-level resolver -> synthetic int",
        "0x144e2e820 advance gate -> stub (or real body in advance_08)",
        "0x144e12940 level setter -> mutates synthetic progress+0x19c or leaves unchanged",
        "0x144e0aec0 level-data resolver -> synthetic LevelData or NULL",
        "0x144e34710 real body executed; its 0x1414ae5b0/0x1414d5a90/0x144d053b0 resolver stubs feed entries",
        "0x1468f2448 memmove IAT slot -> real byte copy trampoline (via 0x1467d653b)",
        "0x142302eb0 delegate broadcast -> log only",
    ]

    def make(vid, desc, setup, b=None):
        return run_vector(emu, vid=vid, fn_name=fn, entry_va=entry, wrapper_va=wrap,
                          desc=desc, stub_boundaries=b or bounds, setup=setup)

    def install_max_stub(e, value):
        def h(uc, em):
            em.calls.append({"stub": "0x144e0b640 max_level", "returned": value})
            return value
        e.set_stub(0x144E0B640, h)

    def install_gate_stub(e, value):
        def h(uc, em):
            em.calls.append({
                "stub": "0x144e2e820 advance_gate",
                "this": em.label_of(em.reg(UC_X86_REG_RCX)),
                "progress": em.label_of(em.reg(UC_X86_REG_RDX)),
                "r8d": em.reg(UC_X86_REG_R8) & MASK32,
                "returned": value,
            })
            return value
        e.set_stub(0x144E2E820, h)

    def install_setter_stub(e, new_level):
        def h(uc, em):
            prog = em.reg(UC_X86_REG_RCX)
            lvl = s32(em.reg(UC_X86_REG_RDX) & MASK32)
            em.calls.append({
                "stub": "0x144e12940 level_setter", "va": "0x144e12940",
                "progress": em.label_of(prog), "new_level": lvl,
                "applied": new_level is not None,
            })
            if new_level is not None:
                em.w32(prog + 0x19C, new_level)
            return 0
        e.set_stub(0x144E12940, h)

    def install_level_stub(e, L):
        def h(uc, em):
            em.calls.append({
                "stub": "0x144e0aec0 level_data_resolver", "va": "0x144e0aec0",
                "progress": em.label_of(em.reg(UC_X86_REG_RCX)),
                "level": s32(em.reg(UC_X86_REG_RDX) & MASK32),
                "returned": em.label_of(L) if L else "NULL",
            })
            return L or 0
        e.set_stub(0x144E0AEC0, h)

    def advance_scene(e, *, flag319=0, flag31a=1, progress_null=False, old_level=1,
                      max_level=3, gate_result=1, set_new_level=None,
                      L_null=False, L_entries=None, L_exists=1, L_approval=0,
                      L_threshold=0, L_idx274=0, gate_stub=True,
                      current_keys=None):
        this = e.alloc(0x500); e.label(this, "soul_subsystem")
        e.label(this + 0x58, "delegate_this_plus_58")
        e.w8(this + 0x319, flag319)
        e.w8(this + 0x31A, flag31a)
        cur = current_keys or []
        arr = e.alloc(max(len(cur), 1) * 8 + 16)
        e.label(arr, "current_key_array")
        for i, k in enumerate(cur):
            e.w64(arr + i * 8, k)
        e.w64(this + 0xC8, arr)
        e.w32(this + 0xD0, len(cur))
        e.w32(this + 0xD4, len(cur))
        p, _ = make_progress(e, level=old_level)
        e.w32(p + 0x274, L_idx274)
        e.label(p, "progress")
        install_progress_stub(e, 0 if progress_null else p)
        install_max_stub(e, max_level)
        if gate_stub:
            install_gate_stub(e, gate_result)
        install_setter_stub(e, set_new_level)
        L = None
        mapping = {}
        if not L_null:
            L = e.alloc(0x120); e.label(L, "level_data")
            e.w8(L + 0x90, L_exists)
            e.w8(L + 0x91, L_approval)
            e.w32(L + 0xA8, L_threshold)
            c = make_class_object(e)
            ents = L_entries or []
            block, mapping = layout_entry_block(e, c, ents)
            e.w64(L + 0x70, block if ents else 0)
            e.w32(L + 0x78, len(ents))
            e.w64(L + 0x98, 0)
            e.w32(L + 0xA0, 0)
            install_entry_resolver(e, mapping, class_obj=c)
        install_level_stub(e, L)
        patch_memmove(e)
        install_broadcast_stub(e)
        return this, p, L

    # 1. flag 0x319 set -> false, clears 0x31a, no resolver call
    def s1(e):
        this, p, L = advance_scene(e, flag319=1, flag31a=1)
        return {"regs": {"rcx": this}, "inputs": {"this_319": 1, "this_31a": 1},
                "checks": [("advanced", 0, lambda a, c: al(a)),
                           ("this_31a_after", 0, lambda a, c: emu.r8(this + 0x31A)),
                           ("progress_resolver_not_called", 0, lambda a, c: len(stub_calls_named(c, "0x144e2dc40 progress_resolver")))]}
    out.append(make("advance_01_flag_319_blocks", "byte [this+0x319]==1 -> return false and clear [this+0x31a]; no calls", s1))

    # 2. progress NULL -> false, clears 31a
    def s2(e):
        this, p, L = advance_scene(e, progress_null=True, flag31a=1)
        return {"regs": {"rcx": this}, "inputs": {"progress": None},
                "checks": [("advanced", 0, lambda a, c: al(a)),
                           ("this_31a_after", 0, lambda a, c: emu.r8(this + 0x31A)),
                           ("max_not_called", 0, lambda a, c: len(stub_calls_named(c, "0x144e0b640 max_level")))]}
    out.append(make("advance_02_progress_null", "progress resolver NULL -> false, clear 0x31a", s2))

    # 3. old level >= max level -> false
    def s3(e):
        this, p, L = advance_scene(e, old_level=3, max_level=3, flag31a=1)
        return {"regs": {"rcx": this}, "inputs": {"old_level": 3, "max_level": 3},
                "checks": [("advanced", 0, lambda a, c: al(a)),
                           ("this_31a_after", 0, lambda a, c: emu.r8(this + 0x31A)),
                           ("gate_not_called", 0, lambda a, c: len(stub_calls_named(c, "0x144e2e820 advance_gate")))]}
    out.append(make("advance_03_at_max_level", "old level 3 >= max 3 -> false before gate", s3))

    # 4. gate false -> false, setter not called
    def s4(e):
        this, p, L = advance_scene(e, old_level=1, max_level=3, gate_result=0, flag31a=1)
        return {"regs": {"rcx": this}, "inputs": {"old_level": 1, "max_level": 3, "gate": 0},
                "checks": [("advanced", 0, lambda a, c: al(a)),
                           ("this_31a_after", 0, lambda a, c: emu.r8(this + 0x31A)),
                           ("gate_calls", 1, lambda a, c: len(stub_calls_named(c, "0x144e2e820 advance_gate"))),
                           ("gate_args", ["soul_subsystem", "progress", 0],
                            lambda a, c: [stub_calls_named(c, "0x144e2e820 advance_gate")[0][k] for k in ("this", "progress", "r8d")]),
                           ("setter_not_called", 0, lambda a, c: len(stub_calls_named(c, "0x144e12940 level_setter")))]}
    out.append(make("advance_04_gate_false", "gate(this,progress,0) false -> false, clear 0x31a, setter not called", s4))

    # 5. setter leaves level unchanged -> false
    def s5(e):
        this, p, L = advance_scene(e, old_level=1, max_level=3, gate_result=1, set_new_level=None, flag31a=1)
        return {"regs": {"rcx": this}, "inputs": {"gate": 1, "setter_effect": "none"},
                "checks": [("advanced", 0, lambda a, c: al(a)),
                           ("this_31a_after", 0, lambda a, c: emu.r8(this + 0x31A)),
                           ("setter_calls", 1, lambda a, c: len(stub_calls_named(c, "0x144e12940 level_setter"))),
                           ("setter_arg_new_level", 2, lambda a, c: stub_calls_named(c, "0x144e12940 level_setter")[0]["new_level"]),
                           ("level_resolver_not_called", 0, lambda a, c: len(stub_calls_named(c, "0x144e0aec0 level_data_resolver")))]}
    out.append(make("advance_05_level_not_changed", "setter called with old+1 but progress+0x19c unchanged -> false, no level-data resolve", s5))

    # 6. success with level data NULL -> true, clears 31a
    def s6(e):
        this, p, L = advance_scene(e, old_level=1, max_level=3, gate_result=1,
                                   set_new_level=2, L_null=True, flag31a=1)
        return {"regs": {"rcx": this}, "inputs": {"old_level": 1, "new_level": 2, "level_data": None},
                "checks": [("advanced", 1, lambda a, c: al(a)),
                           ("this_31a_after", 0, lambda a, c: emu.r8(this + 0x31A)),
                           ("progress_after", 2, lambda a, c: emu.r32(p + 0x19C)),
                           ("setter_args", ["progress", 2],
                            lambda a, c: [stub_calls_named(c, "0x144e12940 level_setter")[0][k] for k in ("progress", "new_level")]),
                           ("level_resolver_calls", 1, lambda a, c: len(stub_calls_named(c, "0x144e0aec0 level_data_resolver"))),
                           ("level_resolver_args", ["progress", 2],
                            lambda a, c: [stub_calls_named(c, "0x144e0aec0 level_data_resolver")[0][k] for k in ("progress", "level")]),
                           ("broadcast_not_called", 0, lambda a, c: len(stub_calls_named(c, "0x142302eb0 broadcast")))]}
    out.append(make("advance_06_success_no_leveldata", "gate true, setter moves 1->2, new level data NULL -> returns true, clears 0x31a, no key loop", s6))

    # 7. success with entries: real 0x144e34710 + key filter/memmove + broadcasts
    def s7(e):
        K1, K2, K3 = 0x60000001, 0x60000002, 0x60000003
        e.label(K1, "key_K1"); e.label(K2, "key_K2"); e.label(K3, "key_K3")
        this, p, L = advance_scene(
            e, old_level=1, max_level=3, gate_result=1, set_new_level=2, flag31a=1,
            current_keys=[K1, K2, K1],
            L_entries=[(False, []),
                       (True, [(K1, True, "R_K1")]),
                       (True, [(K2, True, "R_K2")]),
                       (True, [None, None]),
                       (True, [(K3, True, "R_K3")])])
        return {"regs": {"rcx": this},
                "inputs": {"old_level": 1, "new_level": 2, "current_keys": ["key_K1", "key_K2", "key_K1"],
                           "level70_entries": ["inactive", "key_K1", "key_K2", "unresolved", "key_K3"]},
                "checks": [("advanced", 1, lambda a, c: al(a)),
                           ("this_31a_after", 0, lambda a, c: emu.r8(this + 0x31A)),
                           ("current_count_after", 0, lambda a, c: emu.r32(this + 0xD0)),
                           ("resolver_calls", 5, lambda a, c: len(stub_calls_named(c, "0x1414ae5b0 reflect_resolve"))),
                           ("weak_calls", 1, lambda a, c: len(stub_calls_named(c, "0x1414d5a90 weak_resolve"))),
                           ("class_calls", 3, lambda a, c: len(stub_calls_named(c, "0x144d053b0 class_resolver"))),
                           ("broadcast_calls", 2, lambda a, c: len(stub_calls_named(c, "0x142302eb0 broadcast"))),
                           ("broadcast_delegates", ["delegate_this_plus_58", "delegate_this_plus_58"],
                            lambda a, c: [x["delegate"] for x in stub_calls_named(c, "0x142302eb0 broadcast")]),
                           ("level_resolver_calls", 1, lambda a, c: len(stub_calls_named(c, "0x144e0aec0 level_data_resolver"))),
                           ("level_resolver_arg", 2, lambda a, c: stub_calls_named(c, "0x144e0aec0 level_data_resolver")[0]["level"])]}
    out.append(make("advance_07_entries_key_removal", "real 0x144e34710 per entry; remove K1 (broadcast), remove K2 (broadcast), unresolved skipped, K3 absent -> count 0, 2 broadcasts, true", s7))

    # 8. integration: real gate 0x144e2e820 plus TryAdvance and 0x144e34710
    def s8(e):
        K1 = 0x60000001; e.label(K1, "key_K1")
        this, p, L = advance_scene(
            e, old_level=1, max_level=3, gate_stub=False, set_new_level=2, flag31a=1,
            L_exists=1, L_approval=0, L_threshold=0, L_idx274=0,
            current_keys=[K1, K1],
            L_entries=[(True, [(K1, True, "R_K1")])])
        return {"regs": {"rcx": this},
                "inputs": {"old_level": 1, "new_level": 2, "gate": "real 0x144e2e820 body",
                           "gate_leveldata": {"exists_90": 1, "approval_91": 0, "threshold_a8": 0, "entries_98": 0},
                           "current_keys": ["key_K1", "key_K1"]},
                "checks": [("advanced", 1, lambda a, c: al(a)),
                           ("this_31a_after", 0, lambda a, c: emu.r8(this + 0x31A)),
                           ("current_count_after", 0, lambda a, c: emu.r32(this + 0xD0)),
                           ("max_calls", 2, lambda a, c: len(stub_calls_named(c, "0x144e0b640 max_level"))),
                           ("level_resolver_calls", 2, lambda a, c: len(stub_calls_named(c, "0x144e0aec0 level_data_resolver"))),
                           ("level_resolver_args", [1, 2],
                            lambda a, c: [x["level"] for x in stub_calls_named(c, "0x144e0aec0 level_data_resolver")]),
                           ("broadcast_calls", 1, lambda a, c: len(stub_calls_named(c, "0x142302eb0 broadcast"))),
                           ("resolver_calls", 1, lambda a, c: len(stub_calls_named(c, "0x1414ae5b0 reflect_resolve")))]}
    out.append(make("advance_08_integration_real_gate", "real gate (level 1: exists=1, approval=0, 0+0>=0, no 98 entries) passes; setter -> 2; level resolver called at 1 then 2; key K1 removed from [K1,K1]", s8))
    return out


# ---------------------------------------------------------------------------
# Group 16: searchmode_OnUpdateAlcohol 0x144e1b430 (jmp 0x144e20da0)
# ---------------------------------------------------------------------------

def build_alcohol_vectors(emu: Emulator) -> list[dict]:
    entry = 0x144E1B430
    wrap = 0x144D25A00
    fn = "searchmode_OnUpdateAlcohol"
    out = []
    bounds = [
        "0x141505fd0 component validity check -> synthetic bool",
        "0x141504aa0 component owner getter -> synthetic owner (reads [owner+0x340] cfg)",
        "0x144e03a70 alcohol stat getter -> synthetic stat G (+0x204 max, +0x208 divisor)",
        "0x142302eb0 delegate broadcast -> log only",
        "global byte 0x1489189c0 mapped zero by PE mapper, so 0x14141a2a0 refresh path is skipped",
    ]

    def make(vid, desc, setup):
        return run_vector(emu, vid=vid, fn_name=fn, entry_va=entry, wrapper_va=wrap,
                          desc=desc, stub_boundaries=bounds, setup=setup)

    def alc_scene(e, *, b1f2=0, b213=0, component_ok=1, owner_cfg=0, g_max=10,
                  g_div=30, G_null=False, old74=0, old78=0, cfg_124=0):
        this = e.alloc(0x500); e.label(this, "searchmode")
        e.label(this + 0x68, "component_plus_68")
        e.label(this + 0x90, "delegate_plus_90")
        e.label(this + 0x80, "delegate_plus_80")
        e.w8(this + 0x1F2, b1f2)
        e.w8(this + 0x213, b213)
        e.w32(this + 0x74, old74)
        e.w32(this + 0x78, old78)
        owner = e.alloc(0x400); e.label(owner, "owner")
        cfg = None
        if owner_cfg:
            cfg = e.alloc(0x200); e.label(cfg, "cfg")
            e.w32(cfg + 0x124, cfg_124)
            e.w64(owner + 0x340, cfg)
        G = None
        if not G_null:
            G = e.alloc(0x300); e.label(G, "stat_G")
            e.w32(G + 0x204, g_max)
            e.w32(G + 0x208, g_div)

        def comp_h(uc, em):
            em.calls.append({"stub": "0x141505fd0 component_valid", "va": "0x141505fd0",
                             "arg": em.label_of(em.reg(UC_X86_REG_RCX)), "returned": component_ok})
            return component_ok
        e.set_stub(0x141505FD0, comp_h)

        def owner_h(uc, em):
            em.calls.append({"stub": "0x141504aa0 owner_getter", "va": "0x141504aa0",
                             "arg": em.label_of(em.reg(UC_X86_REG_RCX)), "returned": "owner"})
            return owner
        e.set_stub(0x141504AA0, owner_h)

        def G_h(uc, em):
            em.calls.append({"stub": "0x144e03a70 stat_getter", "va": "0x144e03a70",
                             "returned": em.label_of(G) if G else "NULL"})
            return G or 0
        e.set_stub(0x144E03A70, G_h)
        install_broadcast_stub(e)
        return this, owner, cfg, G

    # 1. guard this+0x1f2 != 0
    def s1(e):
        this, owner, cfg, G = alc_scene(e, b1f2=1, component_ok=1, owner_cfg=1, cfg_124=100, old74=5, old78=5)
        return {"regs": {"rcx": this}, "inputs": {"this_1f2": 1},
                "checks": [("calls", 0, lambda a, c: len(c)),
                           ("this_74_unchanged", 5, lambda a, c: emu.r32(this + 0x74)),
                           ("this_78_unchanged", 5, lambda a, c: emu.r32(this + 0x78))]}
    out.append(make("alcohol_01_guard_1f2", "byte [this+0x1f2]!=0 -> immediate return, no stubs called", s1))

    # 2. guard this+0x213 != 0
    def s2(e):
        this, owner, cfg, G = alc_scene(e, b213=1, component_ok=1, owner_cfg=1, cfg_124=100, old74=5, old78=5)
        return {"regs": {"rcx": this}, "inputs": {"this_213": 1},
                "checks": [("calls", 0, lambda a, c: len(c)),
                           ("this_74_unchanged", 5, lambda a, c: emu.r32(this + 0x74))]}
    out.append(make("alcohol_02_guard_213", "byte [this+0x213]!=0 -> immediate return, no stubs called", s2))

    # 3. component invalid -> return after component check
    def s3(e):
        this, owner, cfg, G = alc_scene(e, component_ok=0, owner_cfg=1)
        return {"regs": {"rcx": this}, "inputs": {"component_valid": 0},
                "checks": [("component_calls", 1, lambda a, c: len(stub_calls_named(c, "0x141505fd0 component_valid"))),
                           ("component_arg", "component_plus_68", lambda a, c: stub_calls_named(c, "0x141505fd0 component_valid")[0]["arg"]),
                           ("owner_not_called", 0, lambda a, c: len(stub_calls_named(c, "0x141504aa0 owner_getter"))),
                           ("broadcast_not_called", 0, lambda a, c: len(stub_calls_named(c, "0x142302eb0 broadcast")))]}
    out.append(make("alcohol_03_component_invalid", "0x141505fd0(this+0x68)==0 -> return before owner getter", s3))

    # 4. cfg null -> return
    def s4(e):
        this, owner, cfg, G = alc_scene(e, component_ok=1, owner_cfg=0)
        return {"regs": {"rcx": this}, "inputs": {"owner_340_cfg": None},
                "checks": [("owner_calls", 1, lambda a, c: len(stub_calls_named(c, "0x141504aa0 owner_getter"))),
                           ("owner_arg", "component_plus_68", lambda a, c: stub_calls_named(c, "0x141504aa0 owner_getter")[0]["arg"]),
                           ("G_not_called", 0, lambda a, c: len(stub_calls_named(c, "0x144e03a70 stat_getter"))),
                           ("broadcast_not_called", 0, lambda a, c: len(stub_calls_named(c, "0x142302eb0 broadcast")))]}
    out.append(make("alcohol_04_cfg_null", "owner [owner+0x340] cfg NULL -> return before 0x144e03a70", s4))

    # 5. stat G null -> return
    def s5(e):
        this, owner, cfg, G = alc_scene(e, component_ok=1, owner_cfg=1, cfg_124=100, G_null=True, old74=3, old78=4)
        return {"regs": {"rcx": this}, "inputs": {"stat_G": None, "old_74": 3, "old_78": 4},
                "checks": [("G_calls", 1, lambda a, c: len(stub_calls_named(c, "0x144e03a70 stat_getter"))),
                           ("broadcast_not_called", 0, lambda a, c: len(stub_calls_named(c, "0x142302eb0 broadcast"))),
                           ("this_74_unchanged", 3, lambda a, c: emu.r32(this + 0x74)),
                           ("this_78_unchanged", 4, lambda a, c: emu.r32(this + 0x78))]}
    out.append(make("alcohol_05_stat_null", "0x144e03a70 returns NULL -> return before divide/write/broadcast", s5))

    # 6. basic compute: 100/30+1 = 4; both 74 and 78 change from 5 -> 4; two broadcasts
    def s6(e):
        this, owner, cfg, G = alc_scene(e, component_ok=1, owner_cfg=1, cfg_124=100,
                                        g_max=10, g_div=30, old74=5, old78=5)
        return {"regs": {"rcx": this}, "inputs": {"cfg_124": 100, "stat_max_204": 10, "stat_div_208": 30,
                                                   "old_74": 5, "old_78": 5},
                "checks": [("this_74", 4, lambda a, c: emu.r32(this + 0x74)),
                           ("this_78", 4, lambda a, c: emu.r32(this + 0x78)),
                           ("broadcast_calls", 2, lambda a, c: len(stub_calls_named(c, "0x142302eb0 broadcast"))),
                           ("broadcast_delegates", ["delegate_plus_90", "delegate_plus_80"],
                            lambda a, c: [x["delegate"] for x in stub_calls_named(c, "0x142302eb0 broadcast")]),
                           ("broadcast_payloads", [[5, 4], [5, 4]],
                            lambda a, c: [x["payload_i32"] for x in stub_calls_named(c, "0x142302eb0 broadcast")]),
                           ("component_calls", 1, lambda a, c: len(stub_calls_named(c, "0x141505fd0 component_valid"))),
                           ("G_calls", 1, lambda a, c: len(stub_calls_named(c, "0x144e03a70 stat_getter")))]}
    out.append(make("alcohol_06_basic_compute", "new=(100/30)+1=4 clamped min(4,10) max(1)=4; old 5/5 -> 4/4; broadcast +0x90 {5,4} then +0x80 {5,4}", s6))

    # 7. clamped to stat max; 90 unchanged, 80 changes
    def s7(e):
        this, owner, cfg, G = alc_scene(e, component_ok=1, owner_cfg=1, cfg_124=200,
                                        g_max=5, g_div=10, old74=5, old78=2)
        return {"regs": {"rcx": this}, "inputs": {"cfg_124": 200, "stat_max_204": 5, "stat_div_208": 10,
                                                   "old_74": 5, "old_78": 2},
                "checks": [("this_74", 5, lambda a, c: emu.r32(this + 0x74)),
                           ("this_78", 5, lambda a, c: emu.r32(this + 0x78)),
                           ("broadcast_calls", 1, lambda a, c: len(stub_calls_named(c, "0x142302eb0 broadcast"))),
                           ("broadcast_delegate", "delegate_plus_80", lambda a, c: stub_calls_named(c, "0x142302eb0 broadcast")[0]["delegate"]),
                           ("broadcast_payload", [2, 5], lambda a, c: stub_calls_named(c, "0x142302eb0 broadcast")[0]["payload_i32"])]}
    out.append(make("alcohol_07_clamp_to_stat_max", "new=200/10+1=21 clamped to stat+0x204=5; old74 already 5 (no +0x90), old78 2 -> +0x80 {2,5}", s7))

    # 8. lower clamp min 1 even when stat max is 0
    def s8(e):
        this, owner, cfg, G = alc_scene(e, component_ok=1, owner_cfg=1, cfg_124=0,
                                        g_max=0, g_div=10, old74=1, old78=3)
        return {"regs": {"rcx": this}, "inputs": {"cfg_124": 0, "stat_max_204": 0, "stat_div_208": 10,
                                                   "old_74": 1, "old_78": 3},
                "checks": [("this_74", 1, lambda a, c: emu.r32(this + 0x74)),
                           ("this_78", 1, lambda a, c: emu.r32(this + 0x78)),
                           ("broadcast_calls", 1, lambda a, c: len(stub_calls_named(c, "0x142302eb0 broadcast"))),
                           ("broadcast_delegate", "delegate_plus_80", lambda a, c: stub_calls_named(c, "0x142302eb0 broadcast")[0]["delegate"]),
                           ("broadcast_payload", [3, 1], lambda a, c: stub_calls_named(c, "0x142302eb0 broadcast")[0]["payload_i32"])]}
    out.append(make("alcohol_08_lower_clamp_one", "new=0/10+1=1, min(1,max=0)=0, max(1,0)=1; old74 already 1 (no +0x90), old78 3 -> +0x80 {3,1}", s8))

    # 9. negative cfg: truncation toward zero (-100/30 = -3), +1 = -2 -> clamp to 1
    def s9(e):
        this, owner, cfg, G = alc_scene(e, component_ok=1, owner_cfg=1, cfg_124=-100,
                                        g_max=10, g_div=30, old74=0, old78=0)
        return {"regs": {"rcx": this}, "inputs": {"cfg_124": -100, "stat_max_204": 10, "stat_div_208": 30,
                                                   "old_74": 0, "old_78": 0},
                "checks": [("this_74", 1, lambda a, c: emu.r32(this + 0x74)),
                           ("this_78", 1, lambda a, c: emu.r32(this + 0x78)),
                           ("broadcast_calls", 2, lambda a, c: len(stub_calls_named(c, "0x142302eb0 broadcast"))),
                           ("broadcast_delegates", ["delegate_plus_90", "delegate_plus_80"],
                            lambda a, c: [x["delegate"] for x in stub_calls_named(c, "0x142302eb0 broadcast")]),
                           ("broadcast_payloads", [[0, 1], [0, 1]],
                            lambda a, c: [x["payload_i32"] for x in stub_calls_named(c, "0x142302eb0 broadcast")])]}
    out.append(make("alcohol_09_negative_trunc_clamp", "idiv -100/30 truncates to -3; +1=-2; clamp to [1,10] gives 1; old 0/0 -> two broadcasts {0,1}", s9))
    return out


# ---------------------------------------------------------------------------
# Group 17: searchmode_ReduceSearchCount 0x144e1b8d0
# ---------------------------------------------------------------------------

def build_reduce_vectors(emu: Emulator) -> list[dict]:
    entry = 0x144E1B8D0
    wrap = 0x144D264F0
    fn = "searchmode_ReduceSearchCount"
    out = []
    bounds = [
        "0x142302eb0 delegate broadcast -> log only",
        "0x144e1a2a0 search component getter -> synthetic object or NULL",
        "0x144e06500 post-decrement handler (tail jump) -> log only, returns synthetic value",
    ]

    def make(vid, desc, setup):
        return run_vector(emu, vid=vid, fn_name=fn, entry_va=entry, wrapper_va=wrap,
                          desc=desc, stub_boundaries=bounds, setup=setup)

    def reduce_scene(e, *, flag159=0, old78=0, getter_ptr=0, handler_ret=0x42):
        this = e.alloc(0x500); e.label(this, "searchmode")
        e.label(this + 0x80, "delegate_plus_80")
        e.w8(this + 0x159, flag159)
        e.w32(this + 0x78, old78)
        install_broadcast_stub(e)

        def getter_h(uc, em):
            em.calls.append({"stub": "0x144e1a2a0 search_getter", "va": "0x144e1a2a0",
                             "this": em.label_of(em.reg(UC_X86_REG_RCX)),
                             "returned": em.label_of(getter_ptr) if getter_ptr else "NULL"})
            return getter_ptr
        e.set_stub(0x144E1A2A0, getter_h)

        def handler_h(uc, em):
            em.calls.append({"stub": "0x144e06500 post_handler", "va": "0x144e06500",
                             "arg": em.label_of(em.reg(UC_X86_REG_RCX)),
                             "returned": f"0x{handler_ret:x}"})
            return handler_ret
        e.set_stub(0x144E06500, handler_h)
        return this

    # 1. skip flag 0x159 set -> cleared, return, no decrement/broadcast
    def s1(e):
        this = reduce_scene(e, flag159=1, old78=7)
        return {"regs": {"rcx": this}, "inputs": {"this_159": 1, "this_78": 7},
                "checks": [("this_159_after", 0, lambda a, c: emu.r8(this + 0x159)),
                           ("this_78_unchanged", 7, lambda a, c: emu.r32(this + 0x78)),
                           ("calls", 0, lambda a, c: len(c))]}
    out.append(make("reduce_01_skip_flag_set", "byte [this+0x159]!=0 -> clear it and return; no decrement, no broadcast/getter", s1))

    # 2. normal: 5 -> 4; broadcast; getter returns object; handler tail-called
    def s2(e):
        obj = e.alloc(0x80); e.label(obj, "search_component")
        this = reduce_scene(e, flag159=0, old78=5, getter_ptr=obj, handler_ret=0x42)
        return {"regs": {"rcx": this}, "inputs": {"this_159": 0, "this_78": 5},
                "checks": [("return_value", 0x42, lambda a, c: a & MASK64),
                           ("this_78_after", 4, lambda a, c: emu.r32(this + 0x78)),
                           ("broadcast_calls", 1, lambda a, c: len(stub_calls_named(c, "0x142302eb0 broadcast"))),
                           ("broadcast_delegate", "delegate_plus_80", lambda a, c: stub_calls_named(c, "0x142302eb0 broadcast")[0]["delegate"]),
                           ("broadcast_payload", [5, 4], lambda a, c: stub_calls_named(c, "0x142302eb0 broadcast")[0]["payload_i32"]),
                           ("getter_calls", 1, lambda a, c: len(stub_calls_named(c, "0x144e1a2a0 search_getter"))),
                           ("getter_arg", "searchmode", lambda a, c: stub_calls_named(c, "0x144e1a2a0 search_getter")[0]["this"]),
                           ("handler_calls", 1, lambda a, c: len(stub_calls_named(c, "0x144e06500 post_handler"))),
                           ("handler_arg", "search_component", lambda a, c: stub_calls_named(c, "0x144e06500 post_handler")[0]["arg"])]}
    out.append(make("reduce_02_normal_decrement", "5 -> 4; broadcast +0x80 {5,4}; getter(this) -> object -> tail handler(object) return 0x42", s2))

    # 3. getter NULL -> no handler call, return value 0
    def s3(e):
        this = reduce_scene(e, flag159=0, old78=1, getter_ptr=0)
        return {"regs": {"rcx": this}, "inputs": {"this_159": 0, "this_78": 1, "getter": None},
                "checks": [("return_value", 0, lambda a, c: a & MASK64),
                           ("this_78_after", 0, lambda a, c: emu.r32(this + 0x78)),
                           ("broadcast_calls", 1, lambda a, c: len(stub_calls_named(c, "0x142302eb0 broadcast"))),
                           ("broadcast_payload", [1, 0], lambda a, c: stub_calls_named(c, "0x142302eb0 broadcast")[0]["payload_i32"]),
                           ("getter_calls", 1, lambda a, c: len(stub_calls_named(c, "0x144e1a2a0 search_getter"))),
                           ("handler_not_called", 0, lambda a, c: len(stub_calls_named(c, "0x144e06500 post_handler")))]}
    out.append(make("reduce_03_getter_null", "1 -> 0; broadcast {1,0}; getter NULL -> handler not called, returns 0", s3))

    # 4. old 0 -> -1 stored, broadcast {0,-1}
    def s4(e):
        obj = e.alloc(0x80); e.label(obj, "search_component")
        this = reduce_scene(e, flag159=0, old78=0, getter_ptr=obj, handler_ret=0)
        return {"regs": {"rcx": this}, "inputs": {"this_78": 0},
                "checks": [("this_78_after", -1, lambda a, c: s32(emu.r32(this + 0x78))),
                           ("broadcast_payload", [0, -1], lambda a, c: stub_calls_named(c, "0x142302eb0 broadcast")[0]["payload_i32"]),
                           ("handler_calls", 1, lambda a, c: len(stub_calls_named(c, "0x144e06500 post_handler")))]}
    out.append(make("reduce_04_old_zero_negative", "old 0 -> new -1 (no lower clamp); broadcast {0,-1}", s4))
    return out


# ---------------------------------------------------------------------------
# Harness driver
# ---------------------------------------------------------------------------

VECTOR_GROUPS = [
    ("coin", "soul_GetEffectiveRequiredCoin", build_coin_vectors),
    ("can_acquire", "soul_CanAcquireSoul", build_canacquire_vectors),
    ("acquire_earlyout", "soul_AcquireSoul", build_acquire_vectors),
    ("rate_multiplier", "soul_GetSpecialDrinkRateMultiplier", build_ratemult_vectors),
    ("is_soul_acquired", "soul_IsSoulAcquired", build_isacquired_vectors),
    ("has_key_item", "soul_HasKeyItem + soul_HasEverAcquiredKeyItem", build_haskey_vectors),
    ("final_level_cleared", "soul_IsFinalLevelCleared", build_finalcleared_vectors),
    ("assigned_soul", "soul_GetAssignedSoul", build_assigned_vectors),
    ("recent_acquired_souls", "soul_GetRecentAcquiredSouls", build_recent_vectors),
    ("grant_key_item", "soul_GrantKeyItem", build_grant_vectors),
    ("remove_key_item", "soul_RemoveKeyItem", build_removekey_vectors),
    ("gather_return_keys", "helper_soul_GatherReturnKeys", build_gather_vectors),
    ("return_key_on_win", "soul_ReturnKeyItemOnCurrentWin", build_returnkey_vectors),
    ("advance_gate", "helper_soul_CanAdvanceLevelGate", build_gate_vectors),
    ("try_advance_level", "soul_TryAdvanceGameLevelOnRoundStart", build_advance_vectors),
    ("searchmode_on_update_alcohol", "searchmode_OnUpdateAlcohol", build_alcohol_vectors),
    ("searchmode_reduce_search_count", "searchmode_ReduceSearchCount", build_reduce_vectors),
]


def evaluate_static_checks(facts: dict) -> dict:
    c = facts["constants"]
    fn = facts["functions"]
    checks = {
        "exe_identity_size_sha256_base": bool(facts["identity_ok"]),
        "all_impl_in_text": all(f["in_text"] for f in fn.values()),
        "default_multiplier_f32_is_1_0": (
            c["default_multiplier_f32"]["value"] == 1.0
            and c["default_multiplier_f32"]["raw"] == "0000803f"
        ),
        "max_required_double_is_2147483647": c["max_required_double"]["value"] == 2147483647.0,
        "demo_build_stub_xor_al_ret": c["demo_build_stub"]["matches"],
        "key_literals_silver_gold_goddess_fragment": (
            set(facts["key_literals"]) == {"KEY_SILVER", "KEY_GOLD", "KEY_GODDESS_FRAGMENT"}
            and all(v["matches_name"] for v in facts["key_literals"].values())
        ),
        "onupdatealcohol_thunk_jmp_rel32_to_body": bool(
            fn["searchmode_OnUpdateAlcohol"].get("thunk_is_jmp_rel32")
            and fn["searchmode_OnUpdateAlcohol"].get("thunk_targets_body")
        ),
        "acquire_earlyout_function_present": "soul_AcquireSoul" in fn,
        "read_write_save_wrappers_present": (
            fn["soul_ReadFromSaveData"]["wrapper_va"] == "0x144d26460"
            and fn["soul_WriteToSaveData"]["wrapper_va"] == "0x144d2ad20"
        ),
    }
    return checks


def run_all_vectors(pe: PEImage) -> tuple[list[dict], list[dict]]:
    emu = Emulator(pe)
    groups_meta = []
    all_vectors = []
    for gname, gdesc, builder in VECTOR_GROUPS:
        vecs = builder(emu)
        groups_meta.append({
            "group": gname,
            "description": gdesc,
            "vectors": len(vecs),
            "assertions": sum(v["assertions_total"] for v in vecs),
            "assertions_pass": sum(v["assertions_pass"] for v in vecs),
            "pass": all(v["pass"] for v in vecs),
            "vector_ids": [v["id"] for v in vecs],
        })
        all_vectors.extend(vecs)
    return groups_meta, all_vectors


def summarize(all_vectors: list[dict], groups_meta: list[dict]) -> dict:
    per_fn = {}
    for name in FUNCS:
        per_fn[name] = {
            "impl_va": f"0x{FUNCS[name]['impl']:x}",
            "wrapper_va": f"0x{FUNCS[name]['wrapper']:x}" if FUNCS[name].get("wrapper") else None,
            "vectors": 0,
            "assertions": 0,
            "assertions_pass": 0,
            "pass": None,
            "embedded_executed": name in EMBEDDED_HELPERS,
        }
    for v in all_vectors:
        fn = v["function"]
        rec = per_fn.setdefault(fn, {"impl_va": None, "wrapper_va": None, "vectors": 0, "assertions": 0,
                                     "assertions_pass": 0, "pass": None, "embedded_executed": False})
        rec["vectors"] += 1
        rec["assertions"] += v["assertions_total"]
        rec["assertions_pass"] += v["assertions_pass"]
    for rec in per_fn.values():
        rec["pass"] = (rec["assertions_pass"] == rec["assertions"]) if rec["vectors"] else None
    return {
        "vector_groups": len(groups_meta),
        "vectors_total": len(all_vectors),
        "vectors_pass": sum(1 for v in all_vectors if v["pass"]),
        "assertions_total": sum(v["assertions_total"] for v in all_vectors),
        "assertions_pass": sum(v["assertions_pass"] for v in all_vectors),
        "all_vectors_pass": bool(all_vectors) and all(v["pass"] for v in all_vectors),
        "functions_with_vectors": sum(1 for r in per_fn.values() if r["vectors"]),
        "functions_registered": len(FUNCS),
        "per_function": per_fn,
        "groups": groups_meta,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="p41 agent-30: Unicorn emulation vectors for SoulSubsystem/SearchModeSubsystem bodies"
    )
    parser.add_argument("--exe", default=str(DEFAULT_EXE), help="path to shipping Windows exe")
    parser.add_argument("--check", action="store_true", help="verify static facts and run all vectors")
    parser.add_argument("--emit", action="store_true", help="write vectors JSON to --out or analysis/rev/p41_agent30_emu_vectors.json")
    parser.add_argument("--out", default=None, help="output JSON path (implies --emit)")
    parser.add_argument("--quiet", action="store_true", help="only print final status line")
    args = parser.parse_args(argv)
    do_emit = args.emit or args.out is not None
    if not args.check and not do_emit:
        args.check = True

    exe_path = Path(args.exe)
    if not exe_path.exists():
        print(f"ERROR: exe not found: {exe_path}", file=sys.stderr)
        print("Run: python bin/ps4-fetch.py ensure", file=sys.stderr)
        return 2

    pe = PEImage(exe_path)
    facts = static_facts(pe)
    static_checks = evaluate_static_checks(facts)
    static_ok = all(static_checks.values())

    groups_meta, all_vectors = run_all_vectors(pe)
    summary = summarize(all_vectors, groups_meta)
    static_ok = static_ok and all(v["function"] in FUNCS for v in all_vectors)
    all_ok = static_ok and summary["all_vectors_pass"]

    if not args.quiet:
        print(f"EXE: {pe.path}")
        print(f"SIZE: {pe.size}  SHA256: {pe.sha256}  IMAGE_BASE: 0x{pe.image_base:x}")
        print("STATIC CHECKS: " + ", ".join(f"{k}={'PASS' if v else 'FAIL'}" for k, v in static_checks.items()))
        print(f"GROUPS: {summary['vector_groups']}  VECTORS: {summary['vectors_pass']}/{summary['vectors_total']} pass  "
              f"ASSERTIONS: {summary['assertions_pass']}/{summary['assertions_total']} pass")
        for name, rec in summary["per_function"].items():
            if rec["vectors"]:
                status = "PASS" if rec["pass"] else "FAIL"
                print(f"  {status} {name:40s} vectors={rec['vectors']:2d} assertions={rec['assertions_pass']}/{rec['assertions']}  impl={rec['impl_va']}")
            elif rec.get("embedded_executed"):
                print(f"  EMB  {name:40s} vectors= 0 (executed real inside caller vectors; see docs/rev/p41_agent30_emulation.md)")
            else:
                print(f"  N/A  {name:40s} vectors= 0 (not emulated in this harness; see docs/rev/p41_agent30_emulation.md)")
        for v in all_vectors:
            if not v["pass"]:
                print(f"  FAILED VECTOR {v['id']}: " + "; ".join(
                    f"{a['name']} expected={a['expected']!r} actual={a['actual']!r}"
                    for a in v["assertions"] if not a["pass"]
                ))

    if do_emit:
        out_path = Path(args.out) if args.out else DEFAULT_OUT
        if not out_path.is_absolute():
            out_path = REPO_ROOT / out_path
        out_path.parent.mkdir(parents=True, exist_ok=True)
        payload = {
            "schema": SCHEMA,
            "task": TASK,
            "agent": AGENT,
            "tool": "tools/rev/p41_agent30_emu.py",
            "generated_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
            "tool_versions": {
                "python": platform.python_version(),
                "unicorn": getattr(unicorn, "__version__", None),
                "pefile": getattr(pefile, "__version__", None),
                "capstone": getattr(capstone, "__version__", None),
            },
            "source_of_truth": {
                "exe_path": str(pe.path),
                "exe_size": pe.size,
                "exe_sha256": pe.sha256,
                "image_base": f"0x{pe.image_base:x}",
            },
            "static_checks": static_checks,
            "static_checks_all_pass": static_ok,
            "static_facts": facts,
            "summary": summary,
            "all_pass": all_ok,
            "stub_boundaries": sorted({s for v in all_vectors for s in v.get("stub_boundaries", [])}),
            "vectors": all_vectors,
        }
        out_path.write_text(json.dumps(payload, indent=1), encoding="utf-8")
        if not args.quiet:
            print(f"WROTE: {out_path} ({out_path.stat().st_size} bytes)")

    print(f"RESULT: {'PASS' if all_ok else 'FAIL'} "
          f"(static_checks={sum(static_checks.values())}/{len(static_checks)}, "
          f"vectors={summary['vectors_pass']}/{summary['vectors_total']}, "
          f"assertions={summary['assertions_pass']}/{summary['assertions_total']})")
    return 0 if all_ok else 1


if __name__ == "__main__":
    sys.exit(main())
