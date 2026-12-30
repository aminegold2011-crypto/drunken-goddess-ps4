#!/usr/bin/env python3
"""p16 agent-32: real-exe probe + Unicorn vectors for recovered FAM primitives.

Task p16 (helper slice agent-32): independent conformance of the p08 recovered
Fam runtime (`src/gameplay/fam_skill_runtime.cpp`) against the original
shipping Windows executable.

The probe pins the original executable (never committed), extracts the exact
bytes/SHA-256 of six native functions, and emulates their real x86-64 bodies
with Unicorn to produce deterministic expected-result vectors:

  0x144df0df0  GetCurrentFamAlcoholMax       full body, engine lookup helpers
                                             stubbed (documented ABI)
  0x144decd20  CostScaler                     full body, only CRT `_finite`
                                             import stubbed with real semantics
  0x144ded240  weight scaling (mode byte)     full body
  0x144d61630  ECBS_CompareOp comparator 64   full body
  0x14448d300  ECBS_CompareOp comparator 32   full body
  0x144dce340  cut-in category combiner       full body over fake TArray

Usage (from repo root, original exe in the cache):
  python tools/rev/p16_agent32_fam_exe_probe.py --check
  python tools/rev/p16_agent32_fam_exe_probe.py --write
  python tools/rev/p16_agent32_fam_exe_probe.py --disasm

`--check` regenerates everything and requires byte-identical JSON to
`analysis/gameplay/p16_agent32_fam_exe_vectors.json`. Exit code 0 on match.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import struct
import sys
from pathlib import Path

try:
    import pefile
    import capstone
    from unicorn import Uc, UC_ARCH_X86, UC_MODE_64, UC_HOOK_CODE, UC_PROT_ALL
    from unicorn.x86_const import (
        UC_X86_REG_RAX,
        UC_X86_REG_RBX,
        UC_X86_REG_RCX,
        UC_X86_REG_RDX,
        UC_X86_REG_RSI,
        UC_X86_REG_RDI,
        UC_X86_REG_RBP,
        UC_X86_REG_RSP,
        UC_X86_REG_R8,
        UC_X86_REG_RIP,
        UC_X86_REG_XMM0,
        UC_X86_REG_XMM1,
        UC_X86_REG_XMM2,
    )
except Exception as exc:  # pragma: no cover - dependency error path
    print(
        "p16_agent32_fam_exe_probe: missing dependency "
        f"({exc}); install pefile capstone unicorn",
        file=sys.stderr,
    )
    raise SystemExit(2)

REPO_ROOT = Path(__file__).resolve().parents[2]
OUT_REL = Path("analysis/gameplay/p16_agent32_fam_exe_vectors.json")

EXE_SHA256 = "9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082"
EXE_SIZE = 151393064
DEFAULT_EXE = (
    r"C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64"
    r"\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe"
)

IMAGE_BASE = 0x140000000
PAGE = 0x1000

# Native function entry points and exact pinned byte windows.
FN_ALCOHOL_MAX = 0x144DF0DF0
FN_COST_SCALER = 0x144DECD20
FN_WEIGHT_SCALING = 0x144DED240
FN_COMPARE64 = 0x144D61630
FN_COMPARE32 = 0x14448D300
FN_COMBINE = 0x144DCE340

FUNC_PINS = {
    "GetCurrentFamAlcoholMax": (FN_ALCOHOL_MAX, 0xDB),
    "CostScaler": (FN_COST_SCALER, 0xB1),
    "WeightScaling": (FN_WEIGHT_SCALING, 0x6B),
    "CompareOp64": (FN_COMPARE64, 0x49),
    "CompareOp32": (FN_COMPARE32, 0x49),
    "CombineCutinCategories": (FN_COMBINE, 0x10F),
}

# Helpers called by GetCurrentFamAlcoholMax (stubbed in emulation).
FN_GET_SUBSYSTEM = 0x144DF17E0
FN_GET_SKILL_CONTEXT = 0x144E0A880
FN_GET_DIFFICULTY = 0x144E0AB30
FN_GET_ROUND = 0x144DE6B00

IAT_FINITE = 0x1468F2910
CONST_F32_ONE = 0x146926338
CONST_F64_HALF = 0x146926380
CONST_F64_INT_MAX = 0x14695A190
CONST_F32_TWO = 0x146952DF8

# Emulation scratch layout.
STACK_BASE = 0x100000
STACK_SIZE = 0x80000
STACK_TOP = 0x16FFF8  # rsp % 16 == 8 at function entry
DATA_BASE = 0x300000
DATA_SIZE = 0x4000
STUB_PAGE = 0x400000
SENTINEL = 0x400100
FINITE_STUB = STUB_PAGE

SUBSYSTEM_PTR = 0x300100
SKILL_CONTEXT_PTR = 0x300200
DIFFICULTY_PTR = 0x300300
ROUND_PTR = 0x300400
SUBSYSTEM_ROUND_INDEX_OFFSET = 0x274
DIFFICULTY_MULTIPLIER_OFFSET = 0x48
ROUND_ALCOHOL_MAX_OFFSET = 0x8


def sha256_hex(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def bits_f32(value: float) -> int:
    return struct.unpack("<I", struct.pack("<f", value))[0]


def f32_from_bits(bits: int) -> float:
    return struct.unpack("<f", struct.pack("<I", bits & 0xFFFFFFFF))[0]


def i32(value: int) -> int:
    return struct.unpack("<i", struct.pack("<I", value & 0xFFFFFFFF))[0]


def u32(value: int) -> int:
    return value & 0xFFFFFFFF


class ExeImage:
    """Minimal lazy page loader over the pinned original PE."""

    def __init__(self, path: Path):
        self.path = path
        self.pe = pefile.PE(str(path), fast_load=True)
        self.base = self.pe.OPTIONAL_HEADER.ImageBase
        self.pages: dict[int, bytes] = {}

    def page_bytes(self, page_va: int) -> bytes:
        page_va &= ~(PAGE - 1)
        cached = self.pages.get(page_va)
        if cached is not None:
            return cached
        rva = page_va - self.base
        try:
            data = bytes(self.pe.get_data(rva, PAGE))
        except Exception:
            data = b""
        if len(data) < PAGE:
            data = data + b"\x00" * (PAGE - len(data))
        self.pages[page_va] = data
        return data

    def read(self, va: int, size: int) -> bytes:
        out = bytearray()
        cur = va
        remaining = size
        while remaining > 0:
            page = cur & ~(PAGE - 1)
            off = cur - page
            chunk = self.page_bytes(page)[off : off + remaining]
            out += chunk
            cur += len(chunk)
            remaining -= len(chunk)
        return bytes(out)


class FamEmu:
    """Unicorn harness for the six pure / arithmetic-tail FAM functions."""

    def __init__(self, image: ExeImage):
        self.image = image
        self.uc = Uc(UC_ARCH_X86, UC_MODE_64)
        self.mapped: set[int] = set()
        self.hooks: dict[int, object] = {}
        self.round_lookup_calls: list[tuple[int, int]] = []
        self.map_range(STACK_BASE, STACK_SIZE)
        self.map_range(DATA_BASE, DATA_SIZE)
        self.map_range(STUB_PAGE, PAGE)
        self.uc.mem_write(FINITE_STUB, b"\xc3")
        self.uc.mem_write(SENTINEL, b"\xc3")
        self.uc.hook_add(UC_HOOK_CODE, self._code_hook)

    # -- memory -----------------------------------------------------------
    def map_va(self, va: int, size: int = PAGE) -> None:
        page = va & ~(PAGE - 1)
        end = ((va + size - 1) & ~(PAGE - 1)) + PAGE
        for p in range(page, end, PAGE):
            if p not in self.mapped:
                self.uc.mem_map(p, PAGE, UC_PROT_ALL)
                self.mapped.add(p)
                data = self.image.page_bytes(p)
                self.uc.mem_write(p, data)

    def map_range(self, base: int, size: int) -> None:
        for p in range(base, base + size, PAGE):
            if p not in self.mapped:
                self.uc.mem_map(p, PAGE, UC_PROT_ALL)
                self.mapped.add(p)

    def w32(self, va: int, value: int) -> None:
        self.uc.mem_write(va, struct.pack("<i", value))

    # -- hooks ------------------------------------------------------------
    def _code_hook(self, uc, address, size, user_data) -> None:
        if address == SENTINEL:
            uc.emu_stop()
            return
        if address == FINITE_STUB:
            bits = uc.reg_read(UC_X86_REG_XMM0) & ((1 << 64) - 1)
            value = struct.unpack("<d", bits.to_bytes(8, "little"))[0]
            uc.reg_write(UC_X86_REG_RAX, 1 if math.isfinite(value) else 0)
            return
        hook = self.hooks.get(address)
        if hook is not None:
            hook(uc)

    def _do_ret(self, uc, rax: int) -> None:
        uc.reg_write(UC_X86_REG_RAX, rax & ((1 << 64) - 1))
        rsp = uc.reg_read(UC_X86_REG_RSP)
        ret = struct.unpack("<Q", bytes(uc.mem_read(rsp, 8)))[0]
        uc.reg_write(UC_X86_REG_RSP, rsp + 8)
        uc.reg_write(UC_X86_REG_RIP, ret)

    def _start(self, entry: int):
        self.uc.mem_write(STACK_TOP, struct.pack("<Q", SENTINEL))
        self.uc.reg_write(UC_X86_REG_RSP, STACK_TOP)
        self.uc.reg_write(UC_X86_REG_RIP, entry)
        self.uc.emu_start(entry, 0, count=50000)
        return self.uc

    # -- function emulations ---------------------------------------------
    def alcohol_max(
        self,
        *,
        subsystem: bool,
        skill_context: bool,
        round_index: int,
        base: int,
        mult_bits: int,
    ) -> tuple[int, int | None]:
        self.map_va(FN_ALCOHOL_MAX)
        self.map_va(FN_GET_SUBSYSTEM)
        self.map_va(FN_GET_SKILL_CONTEXT)
        self.map_va(FN_GET_DIFFICULTY)
        self.map_va(FN_GET_ROUND)
        self.map_va(IAT_FINITE)
        self.map_va(CONST_F32_ONE)
        self.map_va(CONST_F64_HALF)
        self.uc.mem_write(IAT_FINITE, struct.pack("<Q", FINITE_STUB))
        self.w32(SUBSYSTEM_PTR + SUBSYSTEM_ROUND_INDEX_OFFSET, round_index)
        self.uc.mem_write(
            DIFFICULTY_PTR + DIFFICULTY_MULTIPLIER_OFFSET,
            struct.pack("<I", mult_bits & 0xFFFFFFFF),
        )
        self.w32(ROUND_PTR + ROUND_ALCOHOL_MAX_OFFSET, base)
        sub_ptr = SUBSYSTEM_PTR if subsystem else 0
        ctx_ptr = SKILL_CONTEXT_PTR if skill_context else 0
        self.round_lookup_calls = []

        def get_subsystem(uc):
            self._do_ret(uc, sub_ptr)

        def get_skill_context(uc):
            self._do_ret(uc, ctx_ptr)

        def get_difficulty(uc):
            self._do_ret(uc, DIFFICULTY_PTR)

        def get_round(uc):
            self.round_lookup_calls.append(
                (
                    uc.reg_read(UC_X86_REG_RCX),
                    uc.reg_read(UC_X86_REG_RDX),
                )
            )
            self._do_ret(uc, ROUND_PTR)

        self.hooks = {
            FN_GET_SUBSYSTEM: get_subsystem,
            FN_GET_SKILL_CONTEXT: get_skill_context,
            FN_GET_DIFFICULTY: get_difficulty,
            FN_GET_ROUND: get_round,
        }
        self.uc.reg_write(UC_X86_REG_RCX, SUBSYSTEM_PTR)
        self.uc.reg_write(UC_X86_REG_RBX, 0)
        self.uc.reg_write(UC_X86_REG_RBP, 0)
        self.uc.reg_write(UC_X86_REG_RSI, 0)
        self.uc.reg_write(UC_X86_REG_RDI, 0)
        uc = self._start(FN_ALCOHOL_MAX)
        result = i32(uc.reg_read(UC_X86_REG_RAX))
        lookup_round_index = (
            self.round_lookup_calls[0][1] if self.round_lookup_calls else None
        )
        return result, lookup_round_index

    def cost_scaler(self, value: float, b_bits: int, c_bits: int) -> int:
        self.map_va(FN_COST_SCALER)
        self.map_va(IAT_FINITE)
        self.map_va(CONST_F32_ONE)
        self.map_va(CONST_F64_INT_MAX)
        self.uc.mem_write(IAT_FINITE, struct.pack("<Q", FINITE_STUB))
        self.hooks = {}
        self.uc.reg_write(
            UC_X86_REG_XMM0,
            struct.unpack("<Q", struct.pack("<d", float(value)))[0],
        )
        # Native ABI: xmm1 = float b (priceScale), xmm2 = float c (multiplier).
        self.uc.reg_write(UC_X86_REG_XMM1, b_bits & 0xFFFFFFFF)
        self.uc.reg_write(UC_X86_REG_XMM2, c_bits & 0xFFFFFFFF)
        uc = self._start(FN_COST_SCALER)
        return i32(uc.reg_read(UC_X86_REG_RAX))

    def weight_scaling(self, mode: int, alcohol: int, alcohol_max: int) -> int:
        self.map_va(FN_WEIGHT_SCALING)
        self.map_va(CONST_F32_ONE)
        self.map_va(CONST_F32_TWO)
        self.hooks = {}
        self.uc.reg_write(UC_X86_REG_RCX, mode & 0xFF)
        self.uc.reg_write(UC_X86_REG_RDX, alcohol & 0xFFFFFFFF)
        self.uc.reg_write(UC_X86_REG_R8, alcohol_max & 0xFFFFFFFF)
        uc = self._start(FN_WEIGHT_SCALING)
        return u32(uc.reg_read(UC_X86_REG_XMM0))

    def compare64(self, op: int, lhs: int, rhs: int) -> int:
        self.map_va(FN_COMPARE64)
        self.hooks = {}
        self.uc.reg_write(UC_X86_REG_RCX, op & 0xFF)
        self.uc.reg_write(UC_X86_REG_RDX, lhs & ((1 << 64) - 1))
        self.uc.reg_write(UC_X86_REG_R8, rhs & ((1 << 64) - 1))
        uc = self._start(FN_COMPARE64)
        return uc.reg_read(UC_X86_REG_RAX) & 0xFF

    def compare32(self, op: int, lhs: int, rhs: int) -> int:
        self.map_va(FN_COMPARE32)
        self.hooks = {}
        self.uc.reg_write(UC_X86_REG_RCX, op & 0xFF)
        self.uc.reg_write(UC_X86_REG_RDX, lhs & 0xFFFFFFFF)
        self.uc.reg_write(UC_X86_REG_R8, rhs & 0xFFFFFFFF)
        uc = self._start(FN_COMPARE32)
        return uc.reg_read(UC_X86_REG_RAX) & 0xFF

    def combine_cutin_categories(self, categories: list[int | None]) -> int:
        self.map_va(FN_COMBINE)
        arr = DATA_BASE
        data = DATA_BASE + 0x100
        self.w32(arr + 8, len(categories))
        self.uc.mem_write(arr, struct.pack("<Q", data))
        for i, cat in enumerate(categories):
            if cat is None:
                ptr = 0
            else:
                ptr = DATA_BASE + 0x500 + i * 0x200
                self.uc.mem_write(ptr + 0x154, bytes([cat & 0xFF]))
            self.uc.mem_write(data + i * 8, struct.pack("<Q", ptr))
        self.hooks = {}
        self.uc.reg_write(UC_X86_REG_RCX, arr)
        uc = self._start(FN_COMBINE)
        return uc.reg_read(UC_X86_REG_RAX) & 0xFF


# ---------------------------------------------------------------------------
# Static evidence extraction
# ---------------------------------------------------------------------------
def disassemble(image: ExeImage, va: int, size: int) -> list[str]:
    md = capstone.Cs(capstone.CS_ARCH_X86, capstone.CS_MODE_64)
    out = []
    for ins in md.disasm(image.read(va, size), va):
        out.append(f"{ins.address:09x}: {ins.mnemonic} {ins.op_str}".strip())
    return out


def find_callers(image: ExeImage, target: int) -> list[int]:
    md = capstone.Cs(capstone.CS_ARCH_X86, capstone.CS_MODE_64)
    hits: list[int] = []
    for section in image.pe.sections:
        name = section.Name.rstrip(b"\x00")
        if name != b".text":
            continue
        data = image.read(image.base + section.VirtualAddress, section.Misc_VirtualSize)
        for i in range(0, len(data) - 5):
            if data[i] != 0xE8:
                continue
            rel = struct.unpack_from("<i", data, i + 1)[0]
            dest = (
                image.base + section.VirtualAddress + i + 5 + rel
            ) & 0xFFFFFFFFFFFFFFFF
            if dest == target:
                hits.append(image.base + section.VirtualAddress + i)
    return hits


def find_import_name(image: ExeImage, iat_va: int) -> str | None:
    image.pe.parse_data_directories(
        directories=[pefile.DIRECTORY_ENTRY["IMAGE_DIRECTORY_ENTRY_IMPORT"]]
    )
    for entry in image.pe.DIRECTORY_ENTRY_IMPORT:
        for imp in entry.imports:
            if imp.address == iat_va and imp.name:
                return f"{entry.dll.decode(errors='replace')}!{imp.name.decode(errors='replace')}"
    return None


def build_static_evidence(image: ExeImage) -> dict:
    functions = {}
    for name, (va, size) in FUNC_PINS.items():
        data = image.read(va, size)
        functions[name] = {
            "va": f"0x{va:x}",
            "size": size,
            "sha256": sha256_hex(data),
            "first_bytes": data[:16].hex(),
            "last_bytes": data[-8:].hex(),
        }
    constants = {}
    for key, va, fmt in [
        ("f32_one", CONST_F32_ONE, "<f"),
        ("f64_half", CONST_F64_HALF, "<d"),
        ("f64_int_max", CONST_F64_INT_MAX, "<d"),
        ("f32_two", CONST_F32_TWO, "<f"),
    ]:
        raw = image.read(va, struct.calcsize(fmt))
        constants[key] = {
            "va": f"0x{va:x}",
            "bytes": raw.hex(),
            "value": struct.unpack(fmt, raw)[0],
        }
    return {
        "exe_sha256": EXE_SHA256,
        "exe_size": EXE_SIZE,
        "image_base": f"0x{image.base:x}",
        "functions": functions,
        "constants": constants,
        "imports": {
            "0x1468f2910": find_import_name(image, IAT_FINITE),
        },
        "cost_scaler_callers": [
            f"0x{va:x}" for va in find_callers(image, FN_COST_SCALER)
        ],
        "alcohol_max_helpers": {
            "0x144df17e0_subsystem": f"0x{FN_GET_SUBSYSTEM:x}",
            "0x144e0a880_skill_context": f"0x{FN_GET_SKILL_CONTEXT:x}",
            "0x144e0ab30_difficulty": f"0x{FN_GET_DIFFICULTY:x}",
            "0x144de6b00_round_lookup": f"0x{FN_GET_ROUND:x}",
            "subsystem_round_index_offset": f"0x{SUBSYSTEM_ROUND_INDEX_OFFSET:x}",
            "difficulty_multiplier_offset": f"0x{DIFFICULTY_MULTIPLIER_OFFSET:x}",
            "round_alcohol_max_offset": f"0x{ROUND_ALCOHOL_MAX_OFFSET:x}",
        },
    }


# ---------------------------------------------------------------------------
# Vector corpus (deterministic)
# ---------------------------------------------------------------------------
def build_vectors(image: ExeImage) -> dict:
    emu_factory = lambda: FamEmu(image)

    alcohol_cases = [
        # Engine-lookup fallbacks (missing subsystem / skill context => 12).
        ("missing_subsystem", dict(subsystem=False, skill_context=True, round_index=0, base=10, mult_bits=bits_f32(1.0))),
        ("missing_skill_context", dict(subsystem=True, skill_context=False, round_index=0, base=10, mult_bits=bits_f32(1.0))),
        ("round_index_0", dict(subsystem=True, skill_context=True, round_index=0, base=10, mult_bits=bits_f32(1.0))),
        ("round_index_6_passthrough", dict(subsystem=True, skill_context=True, round_index=6, base=12345, mult_bits=bits_f32(1.5))),
    ]
    bases = [-2147483648, -5, 0, 1, 2, 3, 4, 5, 7, 10, 100, 12345, 2147483647]
    mult_values = [
        ("0.0", bits_f32(0.0)),
        ("0.25", bits_f32(0.25)),
        ("0.3f", bits_f32(0.3)),
        ("0.5", bits_f32(0.5)),
        ("0.75", bits_f32(0.75)),
        ("1.0", bits_f32(1.0)),
        ("1.15f", bits_f32(1.15)),
        ("1.5", bits_f32(1.5)),
        ("1.9", bits_f32(1.9)),
        ("2.0", bits_f32(2.0)),
        ("3.0", bits_f32(3.0)),
        ("-0.5", bits_f32(-0.5)),
        ("neg_zero", 0x80000000),
        ("nan", 0x7FC00000),
        ("pos_inf", 0x7F800000),
        ("neg_inf", 0xFF800000),
        ("max_f32", 0x7F7FFFFF),
        ("min_subnormal_f32", 0x00000001),
    ]
    alcohol_grid = []
    for base in bases:
        for label, mbits in mult_values:
            alcohol_grid.append(
                dict(
                    base=base,
                    mult_label=label,
                    mult_bits=f"{mbits:08x}",
                )
            )

    def run_alcohol(case: dict) -> dict:
        emu = emu_factory()
        mult_bits = case["mult_bits"]
        if isinstance(mult_bits, str):
            mult_bits = int(mult_bits, 16)
        result, lookup = emu.alcohol_max(
            subsystem=case.get("subsystem", True),
            skill_context=case.get("skill_context", True),
            round_index=case.get("round_index", 0),
            base=case["base"],
            mult_bits=mult_bits,
        )
        return result, lookup

    alcohol_max_vectors = []
    for name, case in alcohol_cases:
        result, lookup = run_alcohol(case)
        alcohol_max_vectors.append(
            {
                "name": name,
                **case,
                "mult_bits": f"{case['mult_bits']:08x}",
                "expected": result,
                "expected_lookup_round_index": lookup,
            }
        )
    for case in alcohol_grid:
        result, lookup = run_alcohol(case)
        alcohol_max_vectors.append(
            {
                **case,
                "expected": result,
                "expected_lookup_round_index": lookup,
            }
        )

    # CostScaler: native ABI value=double, b=float32, c=float32.
    cost_values = [0, 1, 3, 7, 10, 100, 1000, 123456789, 600000000, 1000000000, 2147483647, 3000000000, -5]
    cost_pairs = [
        ("1,1", bits_f32(1.0), bits_f32(1.0)),
        ("0.5,1", bits_f32(0.5), bits_f32(1.0)),
        ("1,0.9f", bits_f32(1.0), bits_f32(0.9)),
        ("1,0.333f", bits_f32(1.0), bits_f32(0.333)),
        ("1.5,1", bits_f32(1.5), bits_f32(1.0)),
        ("1.25,0.8f", bits_f32(1.25), bits_f32(0.8)),
        ("2.5,0.9f", bits_f32(2.5), bits_f32(0.9)),
        ("0,1", bits_f32(0.0), bits_f32(1.0)),
        ("1,0", bits_f32(1.0), bits_f32(0.0)),
        ("-1,1", bits_f32(-1.0), bits_f32(1.0)),
        ("1,-1", bits_f32(1.0), bits_f32(-1.0)),
        ("nan,1", 0x7FC00000, bits_f32(1.0)),
        ("1,nan", bits_f32(1.0), 0x7FC00000),
        ("nan,nan", 0x7FC00000, 0x7FC00000),
        ("inf,1", 0x7F800000, bits_f32(1.0)),
        ("1,inf", bits_f32(1.0), 0x7F800000),
        ("1,1e-45f", bits_f32(1.0), 0x00000001),
        ("1,0.33333334f", bits_f32(1.0), bits_f32(1.0 / 3.0)),
    ]
    cost_scaler_vectors = []
    for value in cost_values:
        for label, b_bits, c_bits in cost_pairs:
            emu = emu_factory()
            expected = emu.cost_scaler(float(value), b_bits, c_bits)
            cost_scaler_vectors.append(
                {
                    "value": value,
                    "pair": label,
                    "b_bits": f"{b_bits:08x}",
                    "c_bits": f"{c_bits:08x}",
                    "expected": expected,
                }
            )

    weight_modes = [0, 1, 2, 3, 4, 255, 256, 257, 258, 0x7FFFFFFF]
    weight_pairs = [
        (0, 0),
        (0, 10),
        (5, 10),
        (10, 10),
        (15, 10),
        (-5, 10),
        (5, 0),
        (5, -1),
        (2147483647, 2147483647),
        (-2147483648, -2147483648),
        (1, 3),
        (2, 3),
        (3, 3),
        (-2147483648, 10),
        (2147483647, 10),
    ]
    weight_scaling_vectors = []
    for mode in weight_modes:
        for alcohol, alcohol_max in weight_pairs:
            emu = emu_factory()
            bits = emu.weight_scaling(mode, alcohol, alcohol_max)
            weight_scaling_vectors.append(
                {
                    "mode": mode,
                    "fam_alcohol": alcohol,
                    "fam_alcohol_max": alcohol_max,
                    "expected_bits": f"{bits:08x}",
                }
            )

    cmp64_pairs = [
        (0, 0),
        (1, 0),
        (0, 1),
        (5, 5),
        (5, -5),
        (-5, 5),
        (-5, -5),
        (9223372036854775807, -9223372036854775808),
        (-9223372036854775808, 9223372036854775807),
        (-9223372036854775808, -9223372036854775808),
        (9223372036854775807, 9223372036854775807),
        (-1, 1),
        (1, -1),
    ]
    compare_ops = [0, 1, 2, 3, 4, 5, 6, 255]
    compare64_vectors = []
    for op in compare_ops:
        for lhs, rhs in cmp64_pairs:
            emu = emu_factory()
            expected = bool(emu.compare64(op, lhs, rhs))
            compare64_vectors.append(
                {
                    "op": op,
                    "lhs": str(lhs),
                    "rhs": str(rhs),
                    "expected": expected,
                }
            )

    cmp32_pairs = [
        (0, 0),
        (1, 0),
        (0, 1),
        (5, 5),
        (5, -5),
        (-5, 5),
        (-5, -5),
        (2147483647, -2147483648),
        (-2147483648, 2147483647),
        (-2147483648, -2147483648),
        (2147483647, 2147483647),
        (-1, 1),
        (1, -1),
    ]
    compare32_vectors = []
    for op in compare_ops:
        for lhs, rhs in cmp32_pairs:
            emu = emu_factory()
            expected = bool(emu.compare32(op, lhs, rhs))
            compare32_vectors.append(
                {
                    "op": op,
                    "lhs": lhs,
                    "rhs": rhs,
                    "expected": expected,
                }
            )

    combine_inputs = [
        [],
        [None],
        [0],
        [1],
        [2],
        [3],
        [0, 0],
        [0, 1],
        [1, 0],
        [0, 2],
        [2, 0],
        [0, 3],
        [3, 0],
        [1, 1],
        [1, 2],
        [1, 3],
        [2, 2],
        [2, 3],
        [3, 3],
        [None, None],
        [None, 1],
        [1, None],
        [1, 2, 3],
        [3, 2, 1],
        [1, None, 2],
        [2, None, 1],
        [0, 1, 2],
        [1, 2, None, None, 3],
        [255],
        [1, 255],
        [2, 255],
        [3, 255],
        [0, 0, 0],
        [2, 2, 2],
        [3, 3, 3],
        [0, 0, 1],
        [1, 0, 0],
    ]
    combine_vectors = []
    for cats in combine_inputs:
        emu = emu_factory()
        expected = emu.combine_cutin_categories(cats)
        combine_vectors.append({"categories": cats, "expected": expected})

    return {
        "alcohol_max": alcohol_max_vectors,
        "cost_scaler": cost_scaler_vectors,
        "weight_scaling": weight_scaling_vectors,
        "compare_op64": compare64_vectors,
        "compare_op32": compare32_vectors,
        "combine_categories": combine_vectors,
    }


def build_document(image: ExeImage) -> dict:
    vectors = build_vectors(image)
    counts = {k: len(v) for k, v in vectors.items()}
    return {
        "schema": "dgps4.p16-agent32-fam-exe-vectors.v1",
        "task": "p16",
        "agent": 32,
        "description": (
            "Real-body Unicorn vectors for recovered FAM native functions, "
            "emitted from the original shipping exe by "
            "tools/rev/p16_agent32_fam_exe_probe.py"
        ),
        "exe": {
            "path_hint": (
                "C:/dgps4-cache/original/PUKEY_GODDESS_SHOT_TRICK/Binaries/"
                "Win64/PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe"
            ),
            "sha256": EXE_SHA256,
            "size": EXE_SIZE,
            "committed": False,
        },
        "tool_versions": {
            "python": "3.12.10",
            "pefile": "2024.8.26",
            "capstone": "5.0.7",
            "unicorn": "2.1.4",
        },
        "static_evidence": build_static_evidence(image),
        "counts": counts,
        "total": sum(counts.values()),
        "vectors": vectors,
    }


def render_json(doc: dict) -> str:
    text = json.dumps(doc, indent=1, ensure_ascii=True)
    return text + "\n"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--exe", type=Path, default=None)
    parser.add_argument(
        "--out",
        type=Path,
        default=REPO_ROOT / OUT_REL,
        help="vector JSON path (default: analysis/gameplay/p16_agent32_fam_exe_vectors.json)",
    )
    parser.add_argument("--write", action="store_true", help="write JSON to --out")
    parser.add_argument(
        "--check",
        action="store_true",
        help="require existing --out to match byte-for-byte",
    )
    parser.add_argument("--disasm", action="store_true", help="print function disassembly")
    parser.add_argument("--quiet", action="store_true")
    args = parser.parse_args()

    exe_path = args.exe
    if exe_path is None:
        import os

        exe_path = Path(os.environ.get("DG_ORIGINAL_EXE", DEFAULT_EXE))
    if not exe_path.exists():
        print(f"p16_agent32_fam_exe_probe: original exe not found: {exe_path}", file=sys.stderr)
        return 2

    raw = exe_path.read_bytes()
    digest = sha256_hex(raw)
    if len(raw) != EXE_SIZE or digest != EXE_SHA256:
        print(
            "p16_agent32_fam_exe_probe: exe pin mismatch "
            f"size={len(raw)} sha256={digest}",
            file=sys.stderr,
        )
        return 2

    image = ExeImage(exe_path)
    if args.disasm:
        for name, (va, size) in FUNC_PINS.items():
            print(f"==== {name} 0x{va:x} ({size} bytes)")
            for line in disassemble(image, va, size):
                print(line)
    doc = build_document(image)
    rendered = render_json(doc)

    if args.write:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(rendered, encoding="utf-8", newline="\n")
    if args.check:
        if not args.out.exists():
            print(f"p16_agent32_fam_exe_probe: missing committed vectors: {args.out}", file=sys.stderr)
            return 1
        existing = args.out.read_text(encoding="utf-8")
        if existing.replace("\r\n", "\n") != rendered:
            print("p16_agent32_fam_exe_probe: committed vectors are stale", file=sys.stderr)
            return 1
    if not args.quiet:
        counts = doc["counts"]
        print(
            "p16_agent32_fam_exe_probe: "
            + " ".join(f"{k}={v}" for k, v in counts.items())
            + f" total={doc['total']}"
        )
        print(f"vectors_sha256={sha256_hex(rendered.encode('utf-8'))}")
        if args.check:
            print("CHECK OK")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
