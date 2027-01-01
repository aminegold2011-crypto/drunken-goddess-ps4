#!/usr/bin/env python3
"""p87 agent-57: real-exe native Unicorn vectors for Fam level/round/cost paths.

Independent helper slice for task p87 (owner agent-50).  The pinned original
shipping Windows executable is read (never committed), the exact native
function bodies are checked against pinned SHA-256 hashes, and the real x86-64
bodies are executed under Unicorn with only documented engine resolvers
stubbed at their ABI boundaries:

  0x144de6ab0 GetRoundCostBase        full real body (67 bytes)
  0x144de6b00 GetRoundData            full real body (55 bytes)
  0x144df0df0 GetCurrentFamAlcoholMax full real body (219 bytes)
  0x144df0f90 GetRerollBaseCost       full real body (115 bytes)
  0x144df0c30 GetRerollCost           full real body (244 bytes)
  0x144df1400 GetFamRuleChangeCost    full real body (578 bytes)
  0x144decd20 CostScaler              full real body (177 bytes; CRT _finite
                                      import stubbed with real semantics)
  0x144e2da80 free reroll count sum   full real body (13 bytes)

Stubbed helpers (documented in the emitted JSON `stub_contracts`):
  0x144df17e0 progress/subsystem getter, 0x144e0a880 GetCurrentGameLevel,
  0x144e0ab30 GetDifficulty, 0x144e0add0 GetCurrentFamTableLevel,
  0x144e0aec0 ResolveGameLevelByIndex, 0x144df1a10 free-reroll source getter,
  0x144df0840 GetSingleChangeCost, 0x144df0940 GetComboChangeCost,
  0x141504aa0 selector cache get, 0x141502df0 selector cache set,
  0x14141a2a0 possible addref.

Each stub entry is patched to a single x86 `ret` byte (0xc3) and observed via
a Unicorn code hook that writes the stub return value; the native `ret` then
executes normally.  Real target bodies are never patched.

Usage (from repo root, original exe in the cache):
  python tools/rev/p87_agent57_level_cost_native.py --write
  python tools/rev/p87_agent57_level_cost_native.py --check
  python tools/rev/p87_agent57_level_cost_native.py --cpp-check
  python tools/rev/p87_agent57_level_cost_native.py --disasm

`--check` regenerates all vectors in memory and requires byte-identical JSON to
analysis/gameplay/p87_agent57_level_cost_native.json.  `--cpp-check` compiles a
throwaway C++ harness in the system temp directory against
src/gameplay/fam_skill_runtime.cpp and reports native-vs-C++ parity, including
the known API-shape divergences.  No temporary file is committed or left behind.
"""

from __future__ import annotations

import argparse
import copy
import hashlib
import json
import math
import os
import platform
import shutil
import struct
import subprocess
import sys
import tempfile
from pathlib import Path

try:
    import capstone
    import pefile
    import unicorn
    from unicorn import (
        UC_ARCH_X86,
        UC_HOOK_CODE,
        UC_HOOK_MEM_FETCH_UNMAPPED,
        UC_HOOK_MEM_READ_UNMAPPED,
        UC_HOOK_MEM_WRITE_UNMAPPED,
        UC_MODE_64,
        UC_PROT_ALL,
        Uc,
    )
    from unicorn.x86_const import (
        UC_X86_REG_EFLAGS,
        UC_X86_REG_R10,
        UC_X86_REG_R11,
        UC_X86_REG_R12,
        UC_X86_REG_R13,
        UC_X86_REG_R14,
        UC_X86_REG_R15,
        UC_X86_REG_R8,
        UC_X86_REG_R9,
        UC_X86_REG_RAX,
        UC_X86_REG_RBP,
        UC_X86_REG_RBX,
        UC_X86_REG_RCX,
        UC_X86_REG_RDI,
        UC_X86_REG_RDX,
        UC_X86_REG_RIP,
        UC_X86_REG_RSI,
        UC_X86_REG_RSP,
        UC_X86_REG_XMM0,
        UC_X86_REG_XMM1,
        UC_X86_REG_XMM2,
        UC_X86_REG_XMM3,
        UC_X86_REG_XMM4,
        UC_X86_REG_XMM5,
        UC_X86_REG_XMM6,
        UC_X86_REG_XMM7,
        UC_X86_REG_XMM8,
        UC_X86_REG_XMM9,
        UC_X86_REG_XMM10,
        UC_X86_REG_XMM11,
        UC_X86_REG_XMM12,
        UC_X86_REG_XMM13,
        UC_X86_REG_XMM14,
        UC_X86_REG_XMM15,
    )
except Exception as exc:  # pragma: no cover - dependency error path
    print(
        "p87_agent57_level_cost_native: missing dependency "
        f"({exc}); run: pip install unicorn==2.1.4 pefile==2024.8.26 capstone==5.0.7",
        file=sys.stderr,
    )
    raise SystemExit(2)

REPO_ROOT = Path(__file__).resolve().parents[2]
OUT_REL = Path("analysis/gameplay/p87_agent57_level_cost_native.json")
RAW_LEVELS_REL = Path("analysis/gameplay/extracted/data/game_levels.json")
NORMALIZED_LEVELS_REL = Path("data/gameplay/levels.json")
CPP_RUNTIME_REL = Path("src/gameplay/fam_skill_runtime.cpp")
CPP_HEADER_REL = Path("src/gameplay/fam_skill_runtime.h")

EXE_SHA256 = "9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082"
EXE_SIZE = 151393064
DEFAULT_EXE = (
    r"C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64"
    r"\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe"
)

RAW_LEVELS_SHA256 = "d832d43a6ab688ceb538ecfe373c031c0de91a09dcf0be8ca9e6f120937bb705"
NORMALIZED_LEVELS_SHA256 = "a5c8bc3e6fb672ba6434ef4bc20efdaa4a59e3b43028192cad366db1f4f0c72c"
CPP_RUNTIME_SHA256 = "7250f83098609a5bb3d7a7050c66dbadef8b63c9b3e2a6b6441ff5e9bc6b2f3b"
CPP_HEADER_SHA256 = "309e3f65a1d7d22427feeb88dfe6bc4c125c38490a0d41c2bbc176599f902d51"

IMAGE_BASE = 0x140000000
PAGE = 0x1000

FN_ROUND_COST_BASE = 0x144DE6AB0
FN_ROUND_DATA = 0x144DE6B00
FN_ALCOHOL_MAX = 0x144DF0DF0
FN_REROLL_BASE = 0x144DF0F90
FN_REROLL = 0x144DF0C30
FN_RULE_CHANGE = 0x144DF1400
FN_COST_SCALER = 0x144DECD20
FN_FREE_SUM = 0x144E2DA80
FN_CDO_CTOR = 0x144DE6870
FN_DEMO_FLAG = 0x144480680
FN_GET_DIFFICULTY = 0x144E0AB30

IAT_FINITE = 0x1468F2910
CONST_F32_ONE = 0x146926338
CONST_F64_HALF = 0x146926380
CONST_F64_INT_MAX = 0x14695A190
CONST_F32_TWO = 0x146952DF8
STATIC_DEFAULT_ROUND_ROW = 0x14793B880
CDO_DEFAULT_BASE_BYTES_VA = 0x144DE68A8  # mov dword [rbx+0x50], 0xa
GLOBAL_SELECTOR_ADDREF_FLAG = 0x14808A9C0

STUB_GET_SUBSYSTEM = 0x144DF17E0
STUB_GET_CURRENT_LEVEL = 0x144E0A880
STUB_GET_DIFFICULTY = 0x144E0AB30
STUB_GET_FAM_TABLE_LEVEL_INDEX = 0x144E0ADD0
STUB_RESOLVE_TABLE_LEVEL = 0x144E0AEC0
STUB_GET_FREE_SOURCE = 0x144DF1A10
STUB_GET_SINGLE_COST = 0x144DF0840
STUB_GET_COMBO_COST = 0x144DF0940
STUB_SELECTOR_CACHE_GET = 0x141504AA0
STUB_SELECTOR_CACHE_SET = 0x141502DF0
STUB_ADDREF_IF_GLOBAL = 0x14141A2A0

PATCHED_STUBS = {
    STUB_GET_SUBSYSTEM: "GetProgressSubsystem",
    STUB_GET_CURRENT_LEVEL: "GetCurrentGameLevel",
    STUB_GET_DIFFICULTY: "GetDifficulty",
    STUB_GET_FAM_TABLE_LEVEL_INDEX: "GetCurrentFamTableLevelIndex",
    STUB_RESOLVE_TABLE_LEVEL: "ResolveGameLevelByIndex",
    STUB_GET_FREE_SOURCE: "GetFreeRerollSource",
    STUB_GET_SINGLE_COST: "GetSingleChangeCost",
    STUB_GET_COMBO_COST: "GetComboChangeCost",
    STUB_SELECTOR_CACHE_GET: "SelectorCacheGet",
    STUB_SELECTOR_CACHE_SET: "SelectorCacheSet",
    STUB_ADDREF_IF_GLOBAL: "SelectorCachePossibleAddRef",
}

FUNC_PINS = {
    "GetRoundCostBase": (
        FN_ROUND_COST_BASE,
        67,
        "3c45e71f058e660b12fbab1c0223b5f4b0688d13d3c1db2cf93a1ae2a701f857",
        "real_body",
    ),
    "GetRoundData": (
        FN_ROUND_DATA,
        55,
        "6bef5a41fd3a4cbd8c887c45a7df6913202e0755a0639d245ee9243b82795215",
        "real_body",
    ),
    "GetCurrentFamAlcoholMax": (
        FN_ALCOHOL_MAX,
        0xDB,
        "0fc794b9f083c1e243d1eb7d238ab2680596d9bda508e674151bf5c4f6808360",
        "real_body",
    ),
    "GetRerollBaseCost": (
        FN_REROLL_BASE,
        0x73,
        "4665f70f7d46cf8574f2d65378e3085266149bdbabb3963235887bad2b21cf78",
        "real_body",
    ),
    "GetRerollCost": (
        FN_REROLL,
        0xF4,
        "fa6dda156d306c360b5c5b04379c98ce466903913d411e071be4947a041ec940",
        "real_body",
    ),
    "GetFamRuleChangeCost": (
        FN_RULE_CHANGE,
        0x242,
        "9b5d62f6cbfb989bf353c58940127cee772263691ef3718466ef6a6599339687",
        "real_body",
    ),
    "CostScaler": (
        FN_COST_SCALER,
        0xB1,
        "bed11e5281e0d05db06994ae29d670d5f64c950e9599363577071b8718126636",
        "real_body",
    ),
    "FreeRerollCountSum": (
        FN_FREE_SUM,
        13,
        "f394c29ad132d825ea17edbbc14857616d0d61b9680faf814bced369615bc973",
        "real_body",
    ),
    "GameLevelDataAssetCtor": (
        FN_CDO_CTOR,
        0x240,
        "656a7c44aa4f66874383a7be18c6f2937c863d18f9c7331d0f5ec60b4e18ddce",
        "static_reference",
    ),
    "DemoFlagHelper": (
        FN_DEMO_FLAG,
        3,
        "01cb47d078b4841b8408ec4fe278efa83115c6f6e101972987507d2b2b57dcf0",
        "static_reference",
    ),
}

F32_ONE_BITS = 0x3F800000
F32_ONE_HALF_BITS = 0x3FC00000
F32_TWO_BITS = 0x40000000
F32_TWO_POINT_FIVE_BITS = 0x40200000
F32_HALF_BITS = 0x3F000000
F32_QUARTER_BITS = 0x3E800000
F32_075_BITS = 0x3F400000
F32_NEG_ONE_BITS = 0xBF800000
F32_NAN_BITS = 0x7FC00000
F32_POS_INF_BITS = 0x7F800000
F32_NEG_INF_BITS = 0xFF800000
F32_FLT_MAX_BITS = 0x7F7FFFFF

# Emulation scratch layout (all deterministic low VAs; no ASLR).
STACK_BASE = 0x100000
STACK_SIZE = 0x80000
STACK_TOP = 0x16FFF8
DATA_BASE = 0x300000
DATA_SIZE = 0x20000
STUB_PAGE = 0x400000
FINITE_STUB = 0x400000
SENTINEL = 0x400008

SUBSYSTEM_PTR = 0x300100
SUBSYSTEM_ROUND_INDEX_OFFSET = 0x274
DIFFICULTY_PTR = 0x300400
DIFFICULTY_PRICE_OR_REROLL_OFFSET = 0x34
DIFFICULTY_RULE_OFFSET = 0x38
DIFFICULTY_ALCOHOL_OFFSET = 0x48
CTX_PTR = 0x300800
CTX_SIZE = 0x800
FREE_PTR = 0x301100
FREE_OFF_A = 0x2B4
FREE_OFF_B = 0x24C
COOKED_LEVEL_BASE = 0x302000
COOKED_LEVEL_STRIDE = 0x200
COOKED_ROUNDS_BASE = 0x304000
COOKED_ROUNDS_STRIDE = 0x800
SYNTH_LEVEL_1 = 0x30C000
SYNTH_LEVEL_2 = 0x30C200
SYNTH_LEVEL_STRIDE = 0x200
SYNTH_ROWS_1 = 0x30D000
SYNTH_ROWS_2 = 0x30E000
SYNTH_ROWS_SIZE = 0x1000
ITEM_SELECTED = 0x310000
ITEM_PARTNER = 0x310100
ITEM_OTHER = 0x310200

# Context offsets read/written by GetRerollCost and GetFamRuleChangeCost.
CTX_CURRENT_EPOCH = 0x37C
CTX_PRICE = 0x39C
CTX_REROLL_CACHE_EPOCH = 0x66C
CTX_REROLL_CACHED_MAX = 0x670
CTX_RULE_EPOCH = 0x674
CTX_RULE_CHANGE_COUNT = 0x678
CTX_SELECTED_ITEM = 0x680
CTX_PARTNER_ITEM = 0x688
CTX_HAS_PARTNER_BYTE = 0x690
CTX_CACHED_COMBO_COST = 0x694
CTX_CLEARED_Q1 = 0x698
CTX_CLEARED_Q2 = 0x6A0
CTX_CLEARED_B1 = 0x6A8
CTX_CLEARED_D1 = 0x6AC
CTX_CLEARED_B2 = 0x6B0
CTX_CLEARED_D2 = 0x6B4
CTX_SELECTOR_CACHE = 0x6B8
CTX_SELECTOR_CACHE_PRESENT = 0x6C0

CLEARED_SENTINEL_BYTE = 0xA5
CLEARED_SENTINEL_DWORD = 0x13572468
CLEARED_SENTINEL_QWORD = 0x1122334455667788


def sha256_hex(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def i32(value: int) -> int:
    return struct.unpack("<i", struct.pack("<I", value & 0xFFFFFFFF))[0]


def u32(value: int) -> int:
    return value & 0xFFFFFFFF


def i64(value: int) -> int:
    return struct.unpack("<q", struct.pack("<Q", value & 0xFFFFFFFFFFFFFFFF))[0]


def u64(value: int) -> int:
    return value & 0xFFFFFFFFFFFFFFFF


def f32_from_bits(bits: int) -> float:
    return struct.unpack("<f", struct.pack("<I", bits & 0xFFFFFFFF))[0]


def bits_from_f32(value: float) -> int:
    return struct.unpack("<I", struct.pack("<f", value))[0]


def f64_from_bits(bits: int) -> float:
    return struct.unpack("<d", struct.pack("<Q", bits & 0xFFFFFFFFFFFFFFFF))[0]


def hex32(value: int) -> str:
    return f"0x{u32(value):08x}"


def hex64(value: int) -> str:
    return f"0x{u64(value):016x}"


def json_float_from_f32_bits(bits: int):
    value = f32_from_bits(bits)
    if math.isfinite(value):
        return value
    if math.isnan(value):
        return "nan"
    return "inf" if value > 0 else "-inf"


def bits_label(bits: int, width: int = 32) -> str:
    if width == 32:
        value = f32_from_bits(bits)
        if math.isnan(value):
            return "f32_nan"
        if math.isinf(value):
            return "f32_pos_inf" if value > 0 else "f32_neg_inf"
        return f"f32_{value:g}"
    return f"u{width}_{bits:x}"


class ExeImage:
    """Lazy page reader over the pinned original PE (never commits bytes)."""

    def __init__(self, path: Path):
        self.path = path
        self.size = path.stat().st_size
        self.pe = pefile.PE(str(path), fast_load=True)
        self.base = int(self.pe.OPTIONAL_HEADER.ImageBase)
        self.size_of_image = int(self.pe.OPTIONAL_HEADER.SizeOfImage)
        self.pages: dict[int, bytes] = {}
        self._sha256: str | None = None

    def file_sha256(self) -> str:
        if self._sha256 is None:
            h = hashlib.sha256()
            with self.path.open("rb") as fh:
                while True:
                    chunk = fh.read(4 * 1024 * 1024)
                    if not chunk:
                        break
                    h.update(chunk)
            self._sha256 = h.hexdigest()
        return self._sha256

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
            if not chunk:
                raise RuntimeError(f"short image read at 0x{cur:x}")
            out += chunk
            cur += len(chunk)
            remaining -= len(chunk)
        return bytes(out)

    def import_name(self, iat_va: int) -> str | None:
        self.pe.parse_data_directories(
            directories=[pefile.DIRECTORY_ENTRY["IMAGE_DIRECTORY_ENTRY_IMPORT"]]
        )
        for entry in self.pe.DIRECTORY_ENTRY_IMPORT:
            for imp in entry.imports:
                if imp.address == iat_va and imp.name:
                    return (
                        f"{entry.dll.decode(errors='replace')}!"
                        f"{imp.name.decode(errors='replace')}"
                    )
        return None


class NativeFamEmu:
    """Unicorn harness executing the real pinned x86-64 function bodies."""

    def __init__(self, image: ExeImage):
        self.image = image
        self.uc = Uc(UC_ARCH_X86, UC_MODE_64)
        self.mapped: set[int] = set()
        self.handlers: dict[int, object] = {}
        self.obs: dict = {}
        self.map_range(STACK_BASE, STACK_SIZE)
        self.map_range(DATA_BASE, DATA_SIZE)
        self.map_range(STUB_PAGE, PAGE)
        self.uc.mem_write(FINITE_STUB, b"\xc3")
        self.uc.mem_write(SENTINEL, b"\xc3")
        # Map and stub the documented engine resolvers at their real VAs.
        for va in PATCHED_STUBS:
            self.map_va(va)
            self.uc.mem_write(va, b"\xc3")
        # _finite IAT slot points at our arithmetic-accurate stub.
        self.map_va(IAT_FINITE)
        self.uc.mem_write(IAT_FINITE, struct.pack("<Q", FINITE_STUB))
        self._init_stub_handlers()
        self._init_observers()
        self.handlers[SENTINEL] = self._h_sentinel
        for addr in sorted(self.handlers):
            self.uc.hook_add(
                UC_HOOK_CODE,
                self._code_hook,
                begin=addr,
                end=addr,
            )
        unmapped_flags = (
            UC_HOOK_MEM_READ_UNMAPPED
            | UC_HOOK_MEM_WRITE_UNMAPPED
            | UC_HOOK_MEM_FETCH_UNMAPPED
        )
        self.uc.hook_add(unmapped_flags, self._unmapped_hook)
        self._init_defaults()
        self._reset_cpu()

    # -- memory -----------------------------------------------------------
    def map_va(self, va: int, size: int = PAGE) -> None:
        page = va & ~(PAGE - 1)
        end = ((va + size - 1) & ~(PAGE - 1)) + PAGE
        for p in range(page, end, PAGE):
            if p not in self.mapped:
                self.uc.mem_map(p, PAGE, UC_PROT_ALL)
                self.mapped.add(p)
                self.uc.mem_write(p, self.image.page_bytes(p))

    def map_range(self, base: int, size: int) -> None:
        page = base & ~(PAGE - 1)
        end = ((base + size - 1) & ~(PAGE - 1)) + PAGE
        for p in range(page, end, PAGE):
            if p not in self.mapped:
                self.uc.mem_map(p, PAGE, UC_PROT_ALL)
                self.mapped.add(p)

    def _unmapped_hook(self, uc, access, address, size, value, user_data) -> bool:
        if self.image.base <= address < self.image.base + self.image.size_of_image:
            page = address & ~(PAGE - 1)
            if page in self.mapped:
                return False
            self.uc.mem_map(page, PAGE, UC_PROT_ALL)
            self.mapped.add(page)
            self.uc.mem_write(page, self.image.page_bytes(page))
            return True
        return False

    def w32(self, va: int, value: int) -> None:
        self.uc.mem_write(va, struct.pack("<i", i32(value)))

    def w64(self, va: int, value: int) -> None:
        self.uc.mem_write(va, struct.pack("<Q", u64(value)))

    def wbytes(self, va: int, value: bytes) -> None:
        self.uc.mem_write(va, value)

    def r32(self, va: int) -> int:
        return struct.unpack("<i", bytes(self.uc.mem_read(va, 4)))[0]

    def r64(self, va: int) -> int:
        return struct.unpack("<Q", bytes(self.uc.mem_read(va, 8)))[0]

    def wf32_bits(self, va: int, bits: int) -> None:
        self.wbytes(va, struct.pack("<I", u32(bits)))

    def zero_mem(self, va: int, size: int) -> None:
        self.uc.mem_write(va, b"\x00" * size)

    # -- hooks / reset ----------------------------------------------------
    def _init_defaults(self) -> None:
        self.subsystem_ptr = 0
        self.difficulty_ptr = DIFFICULTY_PTR
        self.current_level_ptr = 0
        self.free_ptr = 0
        self.fam_level_index = 0
        self.table_level_ptr = 0
        self.single_cost_lookup = -1
        self.combo_cost_lookup = -1
        self.selector_cache_get_result = 0

    def _new_obs(self) -> dict:
        return {
            "subsystem_getter_calls": 0,
            "difficulty_getter_calls": 0,
            "current_level_getter_calls": [],
            "fam_table_level_index_calls": [],
            "table_level_resolver_calls": [],
            "free_source_getter_calls": [],
            "single_cost_lookup_calls": [],
            "combo_cost_lookup_calls": [],
            "selector_cache_get_calls": [],
            "selector_cache_set_calls": [],
            "addref_calls": [],
            "round_cost_base_calls": [],
            "round_data_calls": [],
            "round_cost_base_returns": [],
            "free_sum_returns": [],
            "reroll_base_return": None,
            "free_sum_raw": None,
            "alcohol_round_row": None,
            "rule_base_return_raw": None,
            "cost_scaler_calls": [],
        }

    def _reset_cpu(self) -> None:
        for reg in (
            UC_X86_REG_RAX,
            UC_X86_REG_RBX,
            UC_X86_REG_RCX,
            UC_X86_REG_RDX,
            UC_X86_REG_RSI,
            UC_X86_REG_RDI,
            UC_X86_REG_RBP,
            UC_X86_REG_R8,
            UC_X86_REG_R9,
            UC_X86_REG_R10,
            UC_X86_REG_R11,
            UC_X86_REG_R12,
            UC_X86_REG_R13,
            UC_X86_REG_R14,
            UC_X86_REG_R15,
        ):
            self.uc.reg_write(reg, 0)
        for reg in (
            UC_X86_REG_XMM0,
            UC_X86_REG_XMM1,
            UC_X86_REG_XMM2,
            UC_X86_REG_XMM3,
            UC_X86_REG_XMM4,
            UC_X86_REG_XMM5,
            UC_X86_REG_XMM6,
            UC_X86_REG_XMM7,
            UC_X86_REG_XMM8,
            UC_X86_REG_XMM9,
            UC_X86_REG_XMM10,
            UC_X86_REG_XMM11,
            UC_X86_REG_XMM12,
            UC_X86_REG_XMM13,
            UC_X86_REG_XMM14,
            UC_X86_REG_XMM15,
        ):
            self.uc.reg_write(reg, 0)
        self.uc.reg_write(UC_X86_REG_EFLAGS, 0x202)
        self.uc.reg_write(UC_X86_REG_RSP, STACK_TOP)
        self.w64(STACK_TOP, SENTINEL)
        self.obs = self._new_obs()
        self._init_defaults()

    def _clear_case_memory(self) -> None:
        self.zero_mem(SUBSYSTEM_PTR, 0x300)
        self.zero_mem(DIFFICULTY_PTR, 0x80)
        self.zero_mem(CTX_PTR, CTX_SIZE)
        self.zero_mem(FREE_PTR, 0x300)

    def _begin(self, clear_data: bool = True) -> None:
        self._reset_cpu()
        if clear_data:
            self._clear_case_memory()

    def _execute(self, entry: int) -> None:
        try:
            self.uc.emu_start(entry, 0, count=200000, timeout=3000000)
        except Exception as exc:
            raise RuntimeError(
                f"Unicorn failed at entry 0x{entry:x}: {exc}; obs={self.obs}"
            ) from exc
        if self.uc.reg_read(UC_X86_REG_RIP) != SENTINEL:
            raise RuntimeError(
                f"entry 0x{entry:x} did not return to sentinel; "
                f"rip=0x{self.uc.reg_read(UC_X86_REG_RIP):x} obs={self.obs}"
            )

    def _obs_snapshot(self) -> dict:
        return copy.deepcopy(self.obs)

    # -- stub handlers (entry patched to `ret`) ---------------------------
    def _h_sentinel(self, uc) -> None:
        uc.emu_stop()

    def _init_stub_handlers(self) -> None:
        self.handlers[FINITE_STUB] = self._h_finite
        self.handlers[STUB_GET_SUBSYSTEM] = self._h_get_subsystem
        self.handlers[STUB_GET_DIFFICULTY] = self._h_get_difficulty
        self.handlers[STUB_GET_CURRENT_LEVEL] = self._h_get_current_level
        self.handlers[STUB_GET_FAM_TABLE_LEVEL_INDEX] = (
            self._h_get_fam_table_level_index
        )
        self.handlers[STUB_RESOLVE_TABLE_LEVEL] = self._h_resolve_table_level
        self.handlers[STUB_GET_FREE_SOURCE] = self._h_get_free_source
        self.handlers[STUB_GET_SINGLE_COST] = self._h_get_single_cost
        self.handlers[STUB_GET_COMBO_COST] = self._h_get_combo_cost
        self.handlers[STUB_SELECTOR_CACHE_GET] = self._h_selector_cache_get
        self.handlers[STUB_SELECTOR_CACHE_SET] = self._h_selector_cache_set
        self.handlers[STUB_ADDREF_IF_GLOBAL] = self._h_addref

    def _h_finite(self, uc) -> None:
        bits = uc.reg_read(UC_X86_REG_XMM0) & ((1 << 64) - 1)
        value = f64_from_bits(bits)
        uc.reg_write(UC_X86_REG_RAX, 1 if math.isfinite(value) else 0)

    def _h_get_subsystem(self, uc) -> None:
        self.obs["subsystem_getter_calls"] += 1
        uc.reg_write(UC_X86_REG_RAX, self.subsystem_ptr)

    def _h_get_difficulty(self, uc) -> None:
        self.obs["difficulty_getter_calls"] += 1
        uc.reg_write(UC_X86_REG_RAX, self.difficulty_ptr)

    def _h_get_current_level(self, uc) -> None:
        arg = uc.reg_read(UC_X86_REG_RCX)
        ret = self.current_level_ptr
        self.obs["current_level_getter_calls"].append(
            {"arg": hex64(arg), "ret": hex64(ret)}
        )
        uc.reg_write(UC_X86_REG_RAX, ret)

    def _h_get_fam_table_level_index(self, uc) -> None:
        arg = uc.reg_read(UC_X86_REG_RCX)
        ret = self.fam_level_index
        self.obs["fam_table_level_index_calls"].append(
            {"arg": hex64(arg), "ret": i32(ret)}
        )
        uc.reg_write(UC_X86_REG_RAX, u32(ret))

    def _h_resolve_table_level(self, uc) -> None:
        subsystem = uc.reg_read(UC_X86_REG_RCX)
        index = i32(uc.reg_read(UC_X86_REG_RDX))
        ret = self.table_level_ptr
        self.obs["table_level_resolver_calls"].append(
            {"subsystem": hex64(subsystem), "index": index, "ret": hex64(ret)}
        )
        uc.reg_write(UC_X86_REG_RAX, ret)

    def _h_get_free_source(self, uc) -> None:
        arg = uc.reg_read(UC_X86_REG_RCX)
        ret = self.free_ptr
        self.obs["free_source_getter_calls"].append(
            {"arg": hex64(arg), "ret": hex64(ret)}
        )
        uc.reg_write(UC_X86_REG_RAX, ret)

    def _h_get_single_cost(self, uc) -> None:
        level = uc.reg_read(UC_X86_REG_RCX)
        selected = uc.reg_read(UC_X86_REG_RDX)
        ret = i32(self.single_cost_lookup)
        self.obs["single_cost_lookup_calls"].append(
            {"level": hex64(level), "selected": hex64(selected), "ret": ret}
        )
        uc.reg_write(UC_X86_REG_RAX, u32(ret))

    def _h_get_combo_cost(self, uc) -> None:
        level = uc.reg_read(UC_X86_REG_RCX)
        selected = uc.reg_read(UC_X86_REG_RDX)
        partner = uc.reg_read(UC_X86_REG_R8)
        ret = i32(self.combo_cost_lookup)
        self.obs["combo_cost_lookup_calls"].append(
            {
                "level": hex64(level),
                "selected": hex64(selected),
                "partner": hex64(partner),
                "ret": ret,
            }
        )
        uc.reg_write(UC_X86_REG_RAX, u32(ret))

    def _h_selector_cache_get(self, uc) -> None:
        arg = uc.reg_read(UC_X86_REG_RCX)
        ret = self.selector_cache_get_result
        self.obs["selector_cache_get_calls"].append(
            {"arg": hex64(arg), "ret": hex64(ret)}
        )
        uc.reg_write(UC_X86_REG_RAX, ret)

    def _h_selector_cache_set(self, uc) -> None:
        cache = uc.reg_read(UC_X86_REG_RCX)
        value_ptr = uc.reg_read(UC_X86_REG_RDX)
        selected = 0
        try:
            selected = self.r64(value_ptr)
        except Exception:
            selected = 0
        self.obs["selector_cache_set_calls"].append(
            {
                "cache": hex64(cache),
                "value_ptr": hex64(value_ptr),
                "selected": hex64(selected),
            }
        )
        # Stub contract: records the call only; does not emulate cache memory.

    def _h_addref(self, uc) -> None:
        arg = uc.reg_read(UC_X86_REG_RCX)
        self.obs["addref_calls"].append({"arg": hex64(arg)})

    # -- observers on real bodies / internal return points ----------------
    def _init_observers(self) -> None:
        self.handlers[FN_ROUND_COST_BASE] = self._o_round_cost_base_entry
        self.handlers[FN_ROUND_DATA] = self._o_round_data_entry
        self.handlers[FN_COST_SCALER] = self._o_cost_scaler_entry
        self.handlers[0x144DF0E5C] = self._o_alcohol_round_return
        self.handlers[0x144DF0FE7] = self._o_round_base_return_in_reroll_base
        self.handlers[0x144DF15E0] = self._o_round_base_return_in_rule
        self.handlers[0x144DF0C58] = self._o_reroll_base_return
        self.handlers[0x144DF0CCA] = self._o_free_sum_return

    def _code_hook(self, uc, address, size, user_data) -> None:
        handler = self.handlers.get(address)
        if handler is not None:
            handler(uc)

    def _o_round_cost_base_entry(self, uc) -> None:
        self.obs["round_cost_base_calls"].append(
            {
                "level": hex64(uc.reg_read(UC_X86_REG_RCX)),
                "round_arg": i32(uc.reg_read(UC_X86_REG_RDX)),
            }
        )

    def _o_round_data_entry(self, uc) -> None:
        self.obs["round_data_calls"].append(
            {
                "level": hex64(uc.reg_read(UC_X86_REG_RCX)),
                "round_arg": i32(uc.reg_read(UC_X86_REG_RDX)),
            }
        )

    def _o_cost_scaler_entry(self, uc) -> None:
        xmm0_bits = uc.reg_read(UC_X86_REG_XMM0) & 0xFFFFFFFFFFFFFFFF
        b_bits = uc.reg_read(UC_X86_REG_XMM1) & 0xFFFFFFFF
        c_bits = uc.reg_read(UC_X86_REG_XMM2) & 0xFFFFFFFF
        value = f64_from_bits(xmm0_bits)
        entry = {
            "xmm0_f64_bits": hex64(xmm0_bits),
            "b_f32_bits": hex32(b_bits),
            "c_f32_bits": hex32(c_bits),
        }
        if (
            math.isfinite(value)
            and value.is_integer()
            and -(1 << 63) <= value < (1 << 63)
        ):
            entry["value_int"] = int(value)
        self.obs["cost_scaler_calls"].append(entry)

    def _o_alcohol_round_return(self, uc) -> None:
        row_va = uc.reg_read(UC_X86_REG_RAX)
        if row_va == 0:
            self.obs["alcohol_round_row"] = {"row": "0x0"}
            return
        entry = {"row": hex64(row_va)}
        entry.update(self.read_row_fields(row_va))
        self.obs["alcohol_round_row"] = entry

    def _o_round_base_return_in_reroll_base(self, uc) -> None:
        self.obs["round_cost_base_returns"].append(
            {
                "return_va": "0x144df0fe7",
                "raw_value": i32(uc.reg_read(UC_X86_REG_RAX)),
            }
        )

    def _o_round_base_return_in_rule(self, uc) -> None:
        raw = i32(uc.reg_read(UC_X86_REG_RAX))
        self.obs["rule_base_return_raw"] = raw
        self.obs["round_cost_base_returns"].append(
            {"return_va": "0x144df15e0", "raw_value": raw}
        )

    def _o_reroll_base_return(self, uc) -> None:
        self.obs["reroll_base_return"] = i32(uc.reg_read(UC_X86_REG_RAX))

    def _o_free_sum_return(self, uc) -> None:
        raw = i32(uc.reg_read(UC_X86_REG_RAX))
        self.obs["free_sum_raw"] = raw
        self.obs["free_sum_returns"].append(raw)

    # -- object helpers ---------------------------------------------------
    def read_row_fields(self, row_va: int) -> dict:
        return {
            "internal_level": self.r32(row_va + 0),
            "fam_table_level": self.r32(row_va + 4),
            "alcohol_max": self.r32(row_va + 8),
            "reroll_cost_base_override": self.r32(row_va + 12),
        }

    def write_level(
        self,
        level_va: int,
        rows: list[dict],
        *,
        base_cost: int,
        combo_count: int = 0,
        rows_va: int | None = None,
    ) -> int:
        """Build a 0x200-byte level object (rows at rows_va or inline pool)."""
        if rows_va is None:
            rows_va = level_va + 0x80
        self.zero_mem(level_va, 0x200)
        if len(rows) > 8 and rows_va == level_va + 0x80:
            raise ValueError("inline row pool only fits 8 rows")
        self.w64(level_va + 0x30, rows_va)
        self.w32(level_va + 0x38, len(rows))
        self.w32(level_va + 0x50, base_cost)
        self.w32(level_va + 0x158, combo_count)
        for i, row in enumerate(rows):
            va = rows_va + i * 0x10
            self.w32(va + 0, int(row["internal_level"]))
            self.w32(va + 4, int(row["fam_table_level"]))
            self.w32(va + 8, int(row["alcohol_max"]))
            self.w32(va + 12, int(row["reroll_cost_base_override"]))
        return rows_va

    def read_rule_ctx(self) -> dict:
        return {
            "current_epoch": self.r32(CTX_PTR + CTX_CURRENT_EPOCH),
            "rule_epoch": self.r32(CTX_PTR + CTX_RULE_EPOCH),
            "change_count": self.r32(CTX_PTR + CTX_RULE_CHANGE_COUNT),
            "selected_item": hex64(self.r64(CTX_PTR + CTX_SELECTED_ITEM)),
            "partner_item": hex64(self.r64(CTX_PTR + CTX_PARTNER_ITEM)),
            "has_partner_byte": self.uc.mem_read(
                CTX_PTR + CTX_HAS_PARTNER_BYTE, 1
            )[0],
            "cached_combo_cost": self.r32(CTX_PTR + CTX_CACHED_COMBO_COST),
            "cleared_q1": hex64(self.r64(CTX_PTR + CTX_CLEARED_Q1)),
            "cleared_q2": hex64(self.r64(CTX_PTR + CTX_CLEARED_Q2)),
            "cleared_b1": self.uc.mem_read(CTX_PTR + CTX_CLEARED_B1, 1)[0],
            "cleared_d1": self.r32(CTX_PTR + CTX_CLEARED_D1),
            "cleared_b2": self.uc.mem_read(CTX_PTR + CTX_CLEARED_B2, 1)[0],
            "cleared_d2": self.r32(CTX_PTR + CTX_CLEARED_D2),
            "selector_cache_qword": hex64(self.r64(CTX_PTR + CTX_SELECTOR_CACHE)),
            "selector_cache_present": self.uc.mem_read(
                CTX_PTR + CTX_SELECTOR_CACHE_PRESENT, 1
            )[0],
            "price_bits": hex32(self.r32(CTX_PTR + CTX_PRICE)),
        }

    def read_reroll_post(self) -> dict:
        return {
            "cached_epoch": self.r32(CTX_PTR + CTX_REROLL_CACHE_EPOCH),
            "cached_max": self.r32(CTX_PTR + CTX_REROLL_CACHED_MAX),
            "current_epoch": self.r32(CTX_PTR + CTX_CURRENT_EPOCH),
            "price_bits": hex32(self.r32(CTX_PTR + CTX_PRICE)),
        }

    # -- public emulation entry points ------------------------------------
    def emu_cost_scaler(self, value: int, b_bits: int, c_bits: int):
        self._begin()
        xmm0 = struct.unpack("<Q", struct.pack("<d", float(value)))[0]
        self.uc.reg_write(UC_X86_REG_XMM0, xmm0)
        self.uc.reg_write(UC_X86_REG_XMM1, b_bits & 0xFFFFFFFF)
        self.uc.reg_write(UC_X86_REG_XMM2, c_bits & 0xFFFFFFFF)
        self._execute(FN_COST_SCALER)
        return i32(self.uc.reg_read(UC_X86_REG_RAX)), self._obs_snapshot()

    def emu_round_cost_base(self, level_ptr: int, round_arg: int):
        self._begin()
        self.uc.reg_write(UC_X86_REG_RCX, level_ptr)
        self.uc.reg_write(UC_X86_REG_RDX, u32(round_arg))
        self._execute(FN_ROUND_COST_BASE)
        return i32(self.uc.reg_read(UC_X86_REG_RAX)), self._obs_snapshot()

    def emu_round_data(self, level_ptr: int, round_arg: int):
        self._begin()
        self.uc.reg_write(UC_X86_REG_RCX, level_ptr)
        self.uc.reg_write(UC_X86_REG_RDX, u32(round_arg))
        self._execute(FN_ROUND_DATA)
        return u64(self.uc.reg_read(UC_X86_REG_RAX)), self._obs_snapshot()

    def _setup_subsystem(self, subsystem_present: bool, round_index: int) -> None:
        self.subsystem_ptr = SUBSYSTEM_PTR if subsystem_present else 0
        self.difficulty_ptr = DIFFICULTY_PTR
        self.w32(SUBSYSTEM_PTR + SUBSYSTEM_ROUND_INDEX_OFFSET, round_index)

    def emu_alcohol_max(
        self,
        *,
        subsystem_present: bool,
        level_ptr: int,
        subsystem_round_index: int,
        diff_mult_bits: int,
    ):
        self._begin()
        self._setup_subsystem(subsystem_present, subsystem_round_index)
        self.current_level_ptr = level_ptr
        self.wf32_bits(
            DIFFICULTY_PTR + DIFFICULTY_ALCOHOL_OFFSET, diff_mult_bits
        )
        self.uc.reg_write(UC_X86_REG_RCX, CTX_PTR)
        self._execute(FN_ALCOHOL_MAX)
        return i32(self.uc.reg_read(UC_X86_REG_RAX)), self._obs_snapshot()

    def emu_reroll_base_cost(
        self,
        *,
        subsystem_present: bool,
        level_ptr: int,
        subsystem_round_index: int,
    ):
        self._begin()
        self._setup_subsystem(subsystem_present, subsystem_round_index)
        self.current_level_ptr = level_ptr
        self.uc.reg_write(UC_X86_REG_RCX, CTX_PTR)
        self._execute(FN_REROLL_BASE)
        return i32(self.uc.reg_read(UC_X86_REG_RAX)), self._obs_snapshot()

    def _write_reroll_env(
        self,
        *,
        subsystem_present: bool,
        level_ptr: int,
        subsystem_round_index: int,
        diff_mult_bits: int,
        free_source: dict | None,
    ) -> None:
        self._setup_subsystem(subsystem_present, subsystem_round_index)
        self.current_level_ptr = level_ptr
        self.wf32_bits(DIFFICULTY_PTR + DIFFICULTY_PRICE_OR_REROLL_OFFSET, diff_mult_bits)
        if free_source is not None:
            self.free_ptr = FREE_PTR
            self.w32(FREE_PTR + FREE_OFF_A, int(free_source["a"]))
            self.w32(FREE_PTR + FREE_OFF_B, int(free_source["b"]))
        else:
            self.free_ptr = 0

    def _apply_reroll_stub_attrs(
        self, *, subsystem_present: bool, level_ptr: int, free_ptr: int
    ) -> None:
        self.subsystem_ptr = SUBSYSTEM_PTR if subsystem_present else 0
        self.difficulty_ptr = DIFFICULTY_PTR
        self.current_level_ptr = level_ptr
        self.free_ptr = free_ptr

    def emu_reroll_cost(
        self,
        *,
        subsystem_present: bool,
        level_ptr: int,
        subsystem_round_index: int,
        diff_mult_bits: int,
        current_epoch: int,
        cache_epoch: int,
        cached_max: int,
        price_bits: int,
        change_count_arg: int,
        free_source: dict | None,
    ):
        self._begin()
        self._write_reroll_env(
            subsystem_present=subsystem_present,
            level_ptr=level_ptr,
            subsystem_round_index=subsystem_round_index,
            diff_mult_bits=diff_mult_bits,
            free_source=free_source,
        )
        self.w32(CTX_PTR + CTX_CURRENT_EPOCH, current_epoch)
        self.w32(CTX_PTR + CTX_REROLL_CACHE_EPOCH, cache_epoch)
        self.w32(CTX_PTR + CTX_REROLL_CACHED_MAX, cached_max)
        self.wf32_bits(CTX_PTR + CTX_PRICE, price_bits)
        self.uc.reg_write(UC_X86_REG_RCX, CTX_PTR)
        self.uc.reg_write(UC_X86_REG_RDX, u32(change_count_arg))
        self._execute(FN_REROLL)
        return (
            i32(self.uc.reg_read(UC_X86_REG_RAX)),
            self.read_reroll_post(),
            self._obs_snapshot(),
        )

    def emu_reroll_sequence(self, scenario: dict):
        """Run consecutive GetRerollCost calls reusing ctx cache fields."""
        self._begin()
        self._write_reroll_env(
            subsystem_present=scenario["subsystem_present"],
            level_ptr=scenario["level_ptr"],
            subsystem_round_index=scenario["subsystem_round_index"],
            diff_mult_bits=scenario["diff_mult_bits"],
            free_source=scenario.get("free_source"),
        )
        self.w32(
            CTX_PTR + CTX_REROLL_CACHE_EPOCH, scenario["initial_cache_epoch"]
        )
        self.w32(CTX_PTR + CTX_REROLL_CACHED_MAX, scenario["initial_cached_max"])
        self.wf32_bits(CTX_PTR + CTX_PRICE, scenario["price_bits"])
        free_ptr = self.free_ptr
        out = []
        for i, step in enumerate(scenario["steps"]):
            if i > 0:
                self._reset_cpu()
                self._apply_reroll_stub_attrs(
                    subsystem_present=scenario["subsystem_present"],
                    level_ptr=scenario["level_ptr"],
                    free_ptr=free_ptr,
                )
            self.w32(CTX_PTR + CTX_CURRENT_EPOCH, step["current_epoch"])
            self.uc.reg_write(UC_X86_REG_RCX, CTX_PTR)
            self.uc.reg_write(
                UC_X86_REG_RDX, u32(step["change_count_arg"])
            )
            self._execute(FN_REROLL)
            out.append(
                {
                    "step_index": i,
                    "current_epoch": i32(step["current_epoch"]),
                    "change_count_arg": i32(step["change_count_arg"]),
                    "cost": i32(
                        self.uc.reg_read(UC_X86_REG_RAX)
                    ),
                    "post_ctx": self.read_reroll_post(),
                    "observations": self._obs_snapshot(),
                }
            )
        return out

    def emu_rule_change_cost(
        self,
        *,
        subsystem_present: bool,
        fam_level_index: int,
        table_level_ptr: int,
        current_level_ptr: int,
        subsystem_round_index: int,
        diff_mult_bits: int,
        current_epoch: int,
        rule_epoch: int,
        change_count: int,
        selected_item_ptr: int,
        partner_ptr: int,
        has_partner_byte: int,
        cached_combo_cost: int,
        price_bits: int,
        single_cost_lookup: int,
        combo_cost_lookup: int,
        selector_cache_present: int,
        selector_cache_qword: int,
        selector_cache_get_result: int,
    ):
        self._begin()
        self._setup_subsystem(subsystem_present, subsystem_round_index)
        self.current_level_ptr = current_level_ptr
        self.fam_level_index = fam_level_index
        self.table_level_ptr = (
            table_level_ptr if subsystem_present else 0
        )
        self.single_cost_lookup = single_cost_lookup
        self.combo_cost_lookup = combo_cost_lookup
        self.selector_cache_get_result = selector_cache_get_result
        self.wf32_bits(DIFFICULTY_PTR + DIFFICULTY_RULE_OFFSET, diff_mult_bits)
        self.w32(CTX_PTR + CTX_CURRENT_EPOCH, current_epoch)
        self.wf32_bits(CTX_PTR + CTX_PRICE, price_bits)
        self.w32(CTX_PTR + CTX_RULE_EPOCH, rule_epoch)
        self.w32(CTX_PTR + CTX_RULE_CHANGE_COUNT, change_count)
        self.w64(CTX_PTR + CTX_SELECTED_ITEM, selected_item_ptr)
        self.w64(CTX_PTR + CTX_PARTNER_ITEM, partner_ptr)
        self.wbytes(
            CTX_PTR + CTX_HAS_PARTNER_BYTE,
            bytes([has_partner_byte & 0xFF]),
        )
        self.w32(CTX_PTR + CTX_CACHED_COMBO_COST, cached_combo_cost)
        self.w64(CTX_PTR + CTX_CLEARED_Q1, CLEARED_SENTINEL_QWORD)
        self.w64(CTX_PTR + CTX_CLEARED_Q2, 0x8877665544332211)
        self.wbytes(CTX_PTR + CTX_CLEARED_B1, bytes([CLEARED_SENTINEL_BYTE]))
        self.w32(CTX_PTR + CTX_CLEARED_D1, 0x13572468)
        self.wbytes(CTX_PTR + CTX_CLEARED_B2, bytes([0x5A]))
        self.w32(CTX_PTR + CTX_CLEARED_D2, 0x24681357)
        self.w64(CTX_PTR + CTX_SELECTOR_CACHE, selector_cache_qword)
        self.wbytes(
            CTX_PTR + CTX_SELECTOR_CACHE_PRESENT,
            bytes([selector_cache_present & 0xFF]),
        )
        self.uc.reg_write(UC_X86_REG_RCX, CTX_PTR)
        self._execute(FN_RULE_CHANGE)
        return (
            i32(self.uc.reg_read(UC_X86_REG_RAX)),
            self.read_rule_ctx(),
            self._obs_snapshot(),
        )

def verify_source_pins() -> dict:
    raw_path = REPO_ROOT / RAW_LEVELS_REL
    norm_path = REPO_ROOT / NORMALIZED_LEVELS_REL
    cpp_path = REPO_ROOT / CPP_RUNTIME_REL
    hdr_path = REPO_ROOT / CPP_HEADER_REL
    for path, expected, label in [
        (raw_path, RAW_LEVELS_SHA256, "raw game_levels.json"),
        (norm_path, NORMALIZED_LEVELS_SHA256, "normalized levels.json"),
        (cpp_path, CPP_RUNTIME_SHA256, "fam_skill_runtime.cpp"),
        (hdr_path, CPP_HEADER_SHA256, "fam_skill_runtime.h"),
    ]:
        if not path.exists():
            raise SystemExit(f"missing pinned input {path}")
        actual = sha256_hex(path.read_bytes())
        if actual != expected:
            raise SystemExit(
                f"pinned input changed: {label} {path}: {actual} != {expected}"
            )
    return {
        "raw_game_levels_json": {
            "path": RAW_LEVELS_REL.as_posix(),
            "sha256": RAW_LEVELS_SHA256,
            "size": raw_path.stat().st_size,
        },
        "normalized_levels_json": {
            "path": NORMALIZED_LEVELS_REL.as_posix(),
            "sha256": NORMALIZED_LEVELS_SHA256,
            "size": norm_path.stat().st_size,
        },
        "cpp_runtime": {
            "path": CPP_RUNTIME_REL.as_posix(),
            "sha256": CPP_RUNTIME_SHA256,
            "size": cpp_path.stat().st_size,
        },
        "cpp_header": {
            "path": CPP_HEADER_REL.as_posix(),
            "sha256": CPP_HEADER_SHA256,
            "size": hdr_path.stat().st_size,
        },
    }


def load_cooked_levels() -> list[dict]:
    raw_path = REPO_ROOT / RAW_LEVELS_REL
    data = json.loads(raw_path.read_text(encoding="utf-8"))
    assets = data.get("assets", [])
    if len(assets) != 5:
        raise RuntimeError(f"expected 5 level assets, got {len(assets)}")
    by_index: dict[int, dict] = {}
    for asset in assets:
        name = asset["name"]
        suffix = name.rsplit("_", 1)[-1]
        idx = int(suffix)
        props = asset["properties"]
        if "RerollCostBase" in props:
            base_cost = int(props["RerollCostBase"])
            source = "asset property RerollCostBase"
        else:
            base_cost = 10
            source = (
                "CDO default 10: asset omits RerollCostBase; ctor 0x144de6870 "
                "writes [rbx+0x50]=0xa at 0x144de68a8"
            )
        rounds = []
        for i, row in enumerate(props["Rounds"]):
            rounds.append(
                {
                    "index": i,
                    "internal_level": int(row["InternalLevel"]),
                    "fam_table_level": int(row["FamTableLevel"]),
                    "alcohol_max": int(row["FamAlcoholMax"]),
                    "reroll_cost_base_override": int(
                        row["RerollCostBaseOverride"]
                    ),
                }
            )
        combos = props.get("FamSkillCombos", [])
        items = props.get("FamSkillItems", [])
        by_index[idx] = {
            "level_index": idx,
            "asset": asset.get("asset"),
            "asset_name": name,
            "base_cost": base_cost,
            "base_cost_source": source,
            "round_count": len(rounds),
            "fam_skill_combos": len(combos),
            "fam_skill_items": len(items),
            "rounds": rounds,
        }
    if sorted(by_index) != [1, 2, 3, 4, 5]:
        raise RuntimeError(f"unexpected level indices: {sorted(by_index)}")
    levels = [by_index[i] for i in range(1, 6)]
    if sum(lv["round_count"] for lv in levels) != 111:
        raise RuntimeError("cooked round count is not 111")
    return levels


def install_cooked_levels(emu: NativeFamEmu, levels: list[dict]) -> dict[int, int]:
    level_vas: dict[int, int] = {}
    for i, lv in enumerate(levels):
        level_va = COOKED_LEVEL_BASE + i * COOKED_LEVEL_STRIDE
        rows_va = COOKED_ROUNDS_BASE + i * COOKED_ROUNDS_STRIDE
        rows = [
            {
                "internal_level": r["internal_level"],
                "fam_table_level": r["fam_table_level"],
                "alcohol_max": r["alcohol_max"],
                "reroll_cost_base_override": r["reroll_cost_base_override"],
            }
            for r in lv["rounds"]
        ]
        emu.write_level(
            level_va,
            rows,
            base_cost=lv["base_cost"],
            combo_count=lv["fam_skill_combos"],
            rows_va=rows_va,
        )
        level_vas[lv["level_index"]] = level_va
        lv["_level_va"] = level_va
        lv["_rows_va"] = rows_va
    return level_vas


def cooked_level_copy(levels: list[dict], level_index: int) -> dict:
    for lv in levels:
        if lv["level_index"] == level_index:
            return lv
    raise KeyError(level_index)


def level_va_for(levels: list[dict], level_index: int) -> int:
    return cooked_level_copy(levels, level_index)["_level_va"]


def rows_va_for(levels: list[dict], level_index: int) -> int:
    return cooked_level_copy(levels, level_index)["_rows_va"]


def build_synth_level(
    emu: NativeFamEmu,
    slot: int,
    rows: list[dict],
    *,
    base_cost: int,
    combo_count: int = 0,
) -> tuple[int, int]:
    if slot == 1:
        level_va, rows_va = SYNTH_LEVEL_1, SYNTH_ROWS_1
    elif slot == 2:
        level_va, rows_va = SYNTH_LEVEL_2, SYNTH_ROWS_2
    else:
        raise KeyError(slot)
    emu.zero_mem(level_va, SYNTH_LEVEL_STRIDE)
    emu.zero_mem(rows_va, SYNTH_ROWS_SIZE)
    emu.write_level(
        level_va,
        rows,
        base_cost=base_cost,
        combo_count=combo_count,
        rows_va=rows_va,
    )
    return level_va, rows_va


def mk_row(
    internal_level: int = 0,
    fam_table_level: int = 0,
    alcohol_max: int = 0,
    override: int = 0,
) -> dict:
    return {
        "internal_level": internal_level,
        "fam_table_level": fam_table_level,
        "alcohol_max": alcohol_max,
        "reroll_cost_base_override": override,
    }


# ---------------------------------------------------------------------------
# Independent Python arithmetic model (sanity check of native emulation)
# ---------------------------------------------------------------------------
def model_round_clamp(count: int, arg: int) -> int | None:
    """Native signed 32-bit clamp index; None == static default row (count 0)."""
    r9 = i32(count)
    if r9 == 0:
        return None
    edx = i32(arg)
    ecx = i32(r9 - 1)
    eax = i32(edx - 1)
    if eax < ecx:
        r9 = edx
    ecx = i32(r9 - 1)
    idx = ecx if ecx > 0 else 0
    return idx


def model_round_fields(
    count: int, rows: list[dict], arg: int
) -> tuple[int | None, list[int]]:
    idx = model_round_clamp(count, arg)
    if idx is None:
        return None, [0, 0, 10, 0]
    row = rows[idx]
    return idx, [
        int(row["internal_level"]),
        int(row["fam_table_level"]),
        int(row["alcohol_max"]),
        int(row["reroll_cost_base_override"]),
    ]


def model_round_cost_base(
    count: int, rows: list[dict], base_cost: int, arg: int
) -> int:
    idx, fields = model_round_fields(count, rows, arg)
    override = fields[3] if idx is not None else 0
    return override if override > 0 else i32(base_cost)


def model_cvtsd2si_rne_i64(value: float) -> int:
    if not (value >= -9223372036854775808.0 and value < 9223372036854775808.0):
        return -(1 << 63)
    # Python round() on a float uses round-half-to-even like MXCSR default.
    return int(round(value))


def model_alcohol_max(base: int | None, mult_bits: int) -> int:
    if base is None:
        return 12
    mult = f32_from_bits(mult_bits)
    if not math.isfinite(mult) or mult < 0.0:
        mult = 1.0
    doubled = mult + mult
    product = doubled * float(i32(base))
    shifted = product - 0.5
    rounded = model_cvtsd2si_rne_i64(shifted)
    rounded >>= 1
    if rounded < 1:
        return 1
    return i32(rounded & 0xFFFFFFFF)


def model_cost_scaler_double(
    value_double: float, b_bits: int, c_bits: int
) -> int:
    b = f32_from_bits(b_bits)
    c = f32_from_bits(c_bits)
    if not math.isfinite(b) or b < 0.0:
        b = 1.0
    if not math.isfinite(c) or c < 0.0:
        c = 1.0
    product = (float(b) * float(value_double)) * float(c)
    if math.isnan(product):
        result = math.nan
    elif math.isinf(product):
        result = product
    else:
        result = float(math.floor(product))
    # minsd(result, INT32_MAX.0): NaN/not-less -> second operand.
    if math.isnan(result) or not (result < 2147483647.0):
        result = 2147483647.0
    # maxsd(result, 0.0).
    if not (result > 0.0):
        result = 0.0
    return int(result)


def model_cost_scaler(value: int, b_bits: int, c_bits: int) -> int:
    return model_cost_scaler_double(float(value), b_bits, c_bits)


def model_reroll(
    *,
    base_cost: int,
    change_count_arg: int,
    cache_epoch: int,
    current_epoch: int,
    cached_max: int,
    free_raw: int,
    price_bits: int,
    mult_bits: int,
) -> tuple[int, int, int, dict]:
    base = max(i32(base_cost), 0)
    count = max(i32(change_count_arg), 0)
    cache_epoch = i32(cache_epoch)
    current_epoch = i32(current_epoch)
    cached_max = i32(cached_max)
    if cache_epoch == current_epoch and count >= cached_max:
        eax = cached_max
        post_epoch = cache_epoch
        post_max = cached_max
        path = "same_epoch_count_ge_cached_no_writeback"
    else:
        eax = count
        post_epoch = current_epoch
        post_max = count
        path = "epoch_mismatch_or_count_lt_cached_store"
    delta = i32(count - eax)
    if delta < 0:
        delta = 0
    free = max(i32(free_raw), 0)
    effective = i32(delta - free)
    if effective < 0:
        effective = 0
    base = max(base, 0)
    cost = model_cost_scaler_double(
        float(effective) * float(base), price_bits, mult_bits
    )
    return cost, post_epoch, post_max, {
        "path": path,
        "delta_before_clamp": i32(count - eax),
        "delta_clamped": delta,
        "free_clamped": free,
        "effective_count": effective,
        "base_clamped": base,
    }


def model_rule_change(
    *,
    has_combo_or_partner: bool,
    cached_combo_cost: int,
    level_has_combos: bool,
    combo_lookup: int,
    single_lookup: int,
    change_count_after_reset: int,
    base_raw: int,
    price_bits: int,
    mult_bits: int,
) -> tuple[int, dict]:
    cached = i32(cached_combo_cost)
    combo_lookup = i32(combo_lookup)
    single_lookup = i32(single_lookup)
    if has_combo_or_partner and level_has_combos:
        cost = cached if cached != -1 else combo_lookup
        branch = "combo_cached" if cached != -1 else "combo_lookup"
    else:
        cost = single_lookup
        branch = "single_lookup"
    if cost != -1:
        cost_clamped = max(i32(cost), 0)
        result = model_cost_scaler_double(
            float(cost_clamped), price_bits, mult_bits
        )
        return result, {
            "branch": branch + "_direct",
            "cost_lookup": i32(cost),
            "cost_clamped": cost_clamped,
            "base_raw": i32(base_raw),
            "count_plus_one": None,
        }
    base = max(i32(base_raw), 0)
    count_plus_one = i32(i32(change_count_after_reset) + 1)
    if count_plus_one < 0:
        count_plus_one = 0
    if base < 0:
        base = 0
    result = model_cost_scaler_double(
        float(count_plus_one) * float(base), price_bits, mult_bits
    )
    return result, {
        "branch": branch + "_fallback_generic",
        "cost_lookup": -1,
        "cost_clamped": None,
        "base_raw": i32(base_raw),
        "base_clamped": base,
        "count_plus_one": count_plus_one,
    }


def model_diff_mult_bits(subsystem_present: bool, uploaded_bits: int) -> int:
    return uploaded_bits if subsystem_present else F32_ONE_BITS


def trim_obs(obs: dict) -> dict:
    """Drop empty/None/zero observation entries (nested payloads intact)."""
    out = {}
    for key in sorted(obs):
        value = obs[key]
        if value is None:
            continue
        if isinstance(value, (list, dict)) and not value:
            continue
        if isinstance(value, int) and not isinstance(value, bool) and value == 0:
            continue
        out[key] = value
    return out


def load_pinned_image(path: Path | None = None) -> ExeImage:
    exe_path = path or Path(os.environ.get("DGPS4_ORIGINAL_EXE", DEFAULT_EXE))
    if not exe_path.exists():
        raise SystemExit(
            "pinned original exe not found: "
            f"{exe_path} (set DGPS4_ORIGINAL_EXE or restore cache)"
        )
    image = ExeImage(exe_path)
    actual_sha = image.file_sha256()
    if image.size != EXE_SIZE or actual_sha != EXE_SHA256:
        raise SystemExit(
            f"exe pin mismatch: size={image.size} sha256={actual_sha}"
        )
    if image.base != IMAGE_BASE:
        raise SystemExit(f"unexpected image base 0x{image.base:x}")
    for name, (va, size, expected_sha, _role) in FUNC_PINS.items():
        data = image.read(va, size)
        actual = sha256_hex(data)
        if actual != expected_sha:
            raise SystemExit(
                f"function pin mismatch {name} 0x{va:x}+0x{size:x}: "
                f"{actual} != {expected_sha}"
            )
    return image


def build_static_evidence(image: ExeImage, levels: list[dict]) -> dict:
    functions = []
    for name, (va, size, expected_sha, role) in FUNC_PINS.items():
        data = image.read(va, size)
        functions.append(
            {
                "name": name,
                "va": f"0x{va:x}",
                "size": size,
                "sha256": expected_sha,
                "role": role,
                "pin_verified": True,
                "first_bytes": data[:16].hex(),
                "last_bytes": data[-8:].hex(),
            }
        )
    constants = {}
    for key, va, fmt, expected in [
        ("f32_one", CONST_F32_ONE, "<f", 1.0),
        ("f64_half", CONST_F64_HALF, "<d", 0.5),
        ("f64_int_max", CONST_F64_INT_MAX, "<d", 2147483647.0),
        ("f32_two", CONST_F32_TWO, "<f", 2.0),
    ]:
        raw = image.read(va, struct.calcsize(fmt))
        value = struct.unpack(fmt, raw)[0]
        if value != expected:
            raise RuntimeError(f"constant mismatch {key}: {value!r}")
        constants[key] = {
            "va": f"0x{va:x}",
            "bytes": raw.hex(),
            "sha256": sha256_hex(raw),
            "value": value,
        }
    cdo_bytes = image.read(CDO_DEFAULT_BASE_BYTES_VA, 7)
    if cdo_bytes.hex() != "c743500a000000":
        raise RuntimeError(f"CDO default bytes changed: {cdo_bytes.hex()}")
    default_row = image.read(STATIC_DEFAULT_ROUND_ROW, 16)
    default_row_ints = list(struct.unpack("<iiii", default_row))
    if default_row_ints != [0, 0, 10, 0]:
        raise RuntimeError(f"default round row changed: {default_row_ints}")
    demo_bytes = image.read(FN_DEMO_FLAG, 3)
    if demo_bytes.hex() != "32c0c3":
        raise RuntimeError(f"DemoFlag bytes changed: {demo_bytes.hex()}")
    global_selector = image.read(GLOBAL_SELECTOR_ADDREF_FLAG, 1)
    if global_selector != b"\x00":
        raise RuntimeError(
            f"selector addref global at 0x{GLOBAL_SELECTOR_ADDREF_FLAG:x} "
            f"is {global_selector.hex()}, expected 00"
        )
    iat_raw = image.read(IAT_FINITE, 8)
    finite_import = image.import_name(IAT_FINITE)
    if finite_import is None or not finite_import.endswith("!_finite"):
        raise RuntimeError(f"unexpected 0x{IAT_FINITE:x} import: {finite_import}")
    from importlib.metadata import version as pkg_version

    return {
        "exe": {
            "cache_path_reference": "C:\\dgps4-cache\\original\\"
            "PUKEY_GODDESS_SHOT_TRICK\\Binaries\\Win64\\"
            "PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe",
            "size": EXE_SIZE,
            "sha256": EXE_SHA256,
            "image_base": f"0x{IMAGE_BASE:x}",
            "size_of_image": f"0x{image.size_of_image:x}",
            "committed_in_repo": False,
        },
        "functions": functions,
        "constants": constants,
        "cdo_default_reroll_base_cost": {
            "ctor_va": f"0x{FN_CDO_CTOR:x}",
            "ctor_size": 0x240,
            "ctor_sha256": FUNC_PINS["GameLevelDataAssetCtor"][2],
            "bytes_va": f"0x{CDO_DEFAULT_BASE_BYTES_VA:x}",
            "bytes_hex": cdo_bytes.hex(),
            "bytes_sha256": sha256_hex(cdo_bytes),
            "disassembly": "c7 43 50 0a 00 00 00 = mov dword ptr [rbx+0x50], 0xa",
            "value": 10,
            "note": "DA_GameLevel_01 omits RerollCostBase; ctor default "
            "[this+0x50]=10 is the level-1 base",
        },
        "static_default_round_row": {
            "va": f"0x{STATIC_DEFAULT_ROUND_ROW:x}",
            "size": 16,
            "bytes_hex": default_row.hex(),
            "sha256": sha256_hex(default_row),
            "ints_int_internal_fam_alcohol_override": default_row_ints,
            "note": "returned by GetRoundData when level+0x38 count==0; "
            "GetRoundCostBase reads +0xc=0 -> falls back to level+0x50",
        },
        "demo_flag_helper": {
            "va": f"0x{FN_DEMO_FLAG:x}",
            "bytes_hex": demo_bytes.hex(),
            "sha256": sha256_hex(demo_bytes),
            "disassembly": "32 c0 c3 = xor al, al; ret (false)",
        },
        "selector_cache_addref_global": {
            "va": f"0x{GLOBAL_SELECTOR_ADDREF_FLAG:x}",
            "bytes_hex": global_selector.hex(),
            "sha256": sha256_hex(global_selector),
            "value": 0,
            "note": "tested before 0x14141a2a0 call in generic rule-change "
            "selector cache path; zero in this shipping image",
        },
        "crt_finite_import": {
            "iat_va": f"0x{IAT_FINITE:x}",
            "import": finite_import,
            "on_disk_slot_bytes_hex": iat_raw.hex(),
            "on_disk_slot_sha256": sha256_hex(iat_raw),
            "emulation": "IAT slot patched in memory only to stub 0x400000 "
            "which computes math.isfinite(xmm0 double) -> eax",
        },
        "source_files": verify_source_pins(),
        "cooked_data_summary": {
            "level_count": len(levels),
            "round_count": sum(lv["round_count"] for lv in levels),
            "levels": [
                {
                    "level_index": lv["level_index"],
                    "asset_name": lv["asset_name"],
                    "base_cost": lv["base_cost"],
                    "base_cost_source": lv["base_cost_source"],
                    "round_count": lv["round_count"],
                    "fam_skill_combo_count": lv["fam_skill_combos"],
                    "fam_skill_item_count": lv["fam_skill_items"],
                    "positive_override_rows": sum(
                        1
                        for r in lv["rounds"]
                        if r["reroll_cost_base_override"] > 0
                    ),
                }
                for lv in levels
            ],
        },
        "tool_versions": {
            "python": platform.python_version(),
            "unicorn": pkg_version("unicorn"),
            "pefile": pkg_version("pefile"),
            "capstone": pkg_version("capstone"),
        },
    }


def build_stub_contracts() -> dict:
    return {
        "emulation_rule": "Each stub entry VA is patched to 0xc3 (ret) in the "
        "Unicorn memory copy only; a code hook writes the stub return value and "
        "records args, then the real ret executes. Target real-body pins are "
        "checked against the untouched image before the harness is created.",
        "stubs": [
            {
                "name": "GetProgressSubsystem",
                "va": f"0x{STUB_GET_SUBSYSTEM:x}",
                "signature": "void* f(void* ctx)",
                "behavior": "returns SUBSYSTEM_PTR (0x300100) if scenario has "
                "subsystem, else NULL; ignores ctx",
            },
            {
                "name": "GetCurrentGameLevel",
                "va": f"0x{STUB_GET_CURRENT_LEVEL:x}",
                "signature": "void* f(void* subsystem)",
                "behavior": "returns configured current-game-level object VA "
                "or NULL",
            },
            {
                "name": "GetDifficulty",
                "va": f"0x{STUB_GET_DIFFICULTY:x}",
                "signature": "void* f(void* subsystem)",
                "behavior": "returns DIFFICULTY_PTR (0x300400); offsets +0x34 "
                "(reroll mult), +0x38 (rule-change mult), +0x48 (alcohol mult) "
                "are float32 bits written by the scenario",
            },
            {
                "name": "GetCurrentFamTableLevelIndex",
                "va": f"0x{STUB_GET_FAM_TABLE_LEVEL_INDEX:x}",
                "signature": "int f(void* subsystem)",
                "behavior": "returns configured signed int index (default 0)",
            },
            {
                "name": "ResolveGameLevelByIndex",
                "va": f"0x{STUB_RESOLVE_TABLE_LEVEL:x}",
                "signature": "void* f(void* subsystem, int index)",
                "behavior": "returns configured fam-table-level object VA or "
                "NULL",
            },
            {
                "name": "GetFreeRerollSource",
                "va": f"0x{STUB_GET_FREE_SOURCE:x}",
                "signature": "void* f(void* ctx)",
                "behavior": "returns FREE_PTR (0x301100) when free_source is "
                "configured, else NULL; FREE memory holds int32 at +0x2b4 and "
                "+0x24c consumed by the REAL 0x144e2da80 body",
            },
            {
                "name": "GetSingleChangeCost",
                "va": f"0x{STUB_GET_SINGLE_COST:x}",
                "signature": "int f(void* famTableLevel, void* selectedItem)",
                "behavior": "returns configured signed int single cost (-1 = "
                "not found); args recorded",
            },
            {
                "name": "GetComboChangeCost",
                "va": f"0x{STUB_GET_COMBO_COST:x}",
                "signature": "int f(void* famTableLevel, void* selectedItem, "
                "void* partnerItem)",
                "behavior": "returns configured signed int combo cost (-1 = "
                "not found); args recorded",
            },
            {
                "name": "SelectorCacheGet",
                "va": f"0x{STUB_SELECTOR_CACHE_GET:x}",
                "signature": "void* f(void* cacheFieldAtCtxPlus6b8)",
                "behavior": "returns configured cached selector pointer; args "
                "recorded",
            },
            {
                "name": "SelectorCacheSet",
                "va": f"0x{STUB_SELECTOR_CACHE_SET:x}",
                "signature": "void f(void* cacheField, void** valueSlot)",
                "behavior": "records cache field VA and selected pointer read "
                "from *valueSlot; does NOT mutate emulated ctx memory (native "
                "ctx byte +0x6c0=1 after the call is real execution)",
            },
            {
                "name": "SelectorCachePossibleAddRef",
                "va": f"0x{STUB_ADDREF_IF_GLOBAL:x}",
                "signature": "void f(void* selectedItem)",
                "behavior": "recorded if reached; shipping global byte "
                "0x14808a9c0 is 0 so expected call count is zero",
            },
        ],
        "crt_stub": {
            "name": "_finite",
            "iat_va": f"0x{IAT_FINITE:x}",
            "stub_va": f"0x{FINITE_STUB:x}",
            "behavior": "reads xmm0 as double, writes eax=1 if finite else 0, "
            "then ret; matches CRT _finite used by CostScaler and "
            "GetCurrentFamAlcoholMax",
        },
        "sentinel": {
            "va": f"0x{SENTINEL:x}",
            "stack_top": f"0x{STACK_TOP:x}",
            "note": "return address at [rsp]; code hook stops emulation at "
            "sentinel and asserts rip==sentinel",
        },
        "limitations": [
            "Engine resolvers are stubs at their ABI boundaries; this harness "
            "validates the eight real target bodies, not the resolver bodies.",
            "SelectorCacheSet does not emulate cache-storage side effects; only "
            "one GetFamRuleChangeCost call per ctx is exercised for cache paths.",
            "Real GetSingleChangeCost / GetComboChangeCost list iteration is "
            "not executed; lookup return values are scenario inputs.",
            "Only the pinned original executable bytes are loaded; no original "
            "game file bytes are written to the repository.",
        ],
    }


def build_cost_scaler_vectors(emu: NativeFamEmu) -> list[dict]:
    cases = [
        ("zero", 0, F32_ONE_BITS, F32_ONE_BITS),
        ("one", 1, F32_ONE_BITS, F32_ONE_BITS),
        ("five", 5, F32_ONE_BITS, F32_ONE_BITS),
        ("seven_frac_1p5x1p5", 7, F32_ONE_HALF_BITS, F32_ONE_HALF_BITS),
        ("hundred_0p75x1p5", 100, F32_075_BITS, F32_ONE_HALF_BITS),
        ("seven_0p5x0p5", 7, F32_HALF_BITS, F32_HALF_BITS),
        ("seven_1p5x0p75", 7, F32_ONE_HALF_BITS, F32_075_BITS),
        ("seven_0p25x2", 7, F32_QUARTER_BITS, F32_TWO_BITS),
        ("int32max", 2147483647, F32_ONE_BITS, F32_ONE_BITS),
        ("int32max_plus1_cap", 2147483648, F32_ONE_BITS, F32_ONE_BITS),
        ("int32max_x2_cap", 2147483647, F32_TWO_BITS, F32_ONE_BITS),
        ("big_1e12_cap", 1000000000000, F32_ONE_BITS, F32_ONE_BITS),
        ("int64max_cap", (1 << 63) - 1, F32_ONE_BITS, F32_ONE_BITS),
        ("neg_one_zero", -1, F32_ONE_BITS, F32_ONE_BITS),
        ("neg_five_1p5", -5, F32_ONE_HALF_BITS, F32_ONE_BITS),
        ("neg_int32min", -2147483648, F32_ONE_BITS, F32_ONE_BITS),
        ("neg_int64min_cap", -(1 << 63), F32_ONE_BITS, F32_ONE_BITS),
        ("b_zero", 100, 0x00000000, F32_ONE_BITS),
        ("c_zero", 100, F32_ONE_BITS, 0x00000000),
        ("both_zero", 100, 0x00000000, 0x00000000),
        ("b_neg_fallback", 100, F32_NEG_ONE_BITS, F32_HALF_BITS),
        ("c_neg_fallback", 100, F32_HALF_BITS, F32_NEG_ONE_BITS),
        ("both_neg_fallback", 100, F32_NEG_ONE_BITS, F32_NEG_ONE_BITS),
        ("b_nan_fallback", 100, F32_NAN_BITS, F32_HALF_BITS),
        ("c_nan_fallback", 100, F32_HALF_BITS, F32_NAN_BITS),
        ("b_posinf_fallback", 100, F32_POS_INF_BITS, F32_HALF_BITS),
        ("c_neginf_fallback", 100, F32_HALF_BITS, F32_NEG_INF_BITS),
        ("subnormal_b", 2147483647, 0x00000001, F32_ONE_BITS),
        ("fltmax_cap", 10, F32_FLT_MAX_BITS, F32_FLT_MAX_BITS),
        ("fltmax_negative_value", -10, F32_FLT_MAX_BITS, F32_FLT_MAX_BITS),
        ("third_0p75", 9, 0x3EAAAAAB, 0x3F400000),
        ("one_minus_eps", 1000, 0x3F7FFFFF, F32_ONE_BITS),
        ("one_plus_eps", 1000, 0x3F800001, F32_ONE_BITS),
        ("neg_zero_bc", 1000, 0x80000000, 0x80000000),
    ]
    out = []
    for name, value, b_bits, c_bits in cases:
        native, obs = emu.emu_cost_scaler(value, b_bits, c_bits)
        expected = model_cost_scaler(value, b_bits, c_bits)
        if native != expected:
            raise RuntimeError(
                f"cost_scaler model mismatch {name}: native={native} "
                f"model={expected}"
            )
        out.append(
            {
                "id": f"cost_scaler/{name}",
                "inputs": {
                    "value": i64(value),
                    "value_hex": hex64(value),
                    "b_f32_bits": hex32(b_bits),
                    "c_f32_bits": hex32(c_bits),
                    "b_value": json_float_from_f32_bits(b_bits),
                    "c_value": json_float_from_f32_bits(c_bits),
                },
                "expected": native,
                "expected_hex": hex32(native),
                "observations": trim_obs(obs),
            }
        )
    return out


def build_round_cost_base_vectors(
    emu: NativeFamEmu, levels: list[dict]
) -> list[dict]:
    out = []
    for lv in levels:
        li = lv["level_index"]
        level_va = lv["_level_va"]
        rows = lv["rounds"]
        for r in rows:
            ri = r["index"]
            arg = ri + 1
            native, obs = emu.emu_round_cost_base(level_va, arg)
            expected = model_round_cost_base(
                len(rows), rows, lv["base_cost"], arg
            )
            if native != expected:
                raise RuntimeError(
                    f"round_cost_base cooked mismatch L{li}R{ri}: "
                    f"native={native} model={expected}"
                )
            out.append(
                {
                    "id": f"round_cost_base/cooked/L{li:02d}/R{ri:02d}",
                    "source": "cooked",
                    "level_index": li,
                    "round_index": ri,
                    "round_arg": arg,
                    "level_round_count": len(rows),
                    "level_base_cost": lv["base_cost"],
                    "row_override": r["reroll_cost_base_override"],
                    "expected": native,
                    "expected_hex": hex32(native),
                    "observations": trim_obs(obs),
                }
            )
    # Synthetic edge cases.
    base_rows = [
        mk_row(1, 10, 11, 0),
        mk_row(1, 10, 12, 25),
        mk_row(1, 10, 13, -4),
        mk_row(1, 10, 14, 0),
        mk_row(1, 10, 15, 0),
        mk_row(1, 10, 16, 9),
    ]
    edge_specs = [
        ("empty_count_base77_arg1", [], 77, 1),
        ("empty_count_base_neg5_arg1", [], -5, 1),
        ("empty_count_base77_arg_intmin", [], 77, -2147483648),
        ("base77_rows_arg1", base_rows, 77, 1),
        ("base77_rows_arg2_override25", base_rows, 77, 2),
        ("base77_rows_arg3_neg_override", base_rows, 77, 3),
        ("base77_rows_arg4_zero_override", base_rows, 77, 4),
        ("base77_rows_arg5_zero_override", base_rows, 77, 5),
        ("base77_rows_arg6_override9", base_rows, 77, 6),
        ("base77_rows_arg0_clamp_row0", base_rows, 77, 0),
        ("base77_rows_arg_neg5_clamp_row0", base_rows, 77, -5),
        ("base77_rows_arg7_clamp_last", base_rows, 77, 7),
        ("base77_rows_arg_intmax_clamp_last", base_rows, 77, 2147483647),
        ("base77_rows_arg_intmin_clamp_last", base_rows, 77, -2147483648),
        ("base_neg7_override0", [mk_row(0, 0, 5, 0)], -7, 1),
        ("base_neg7_override3", [mk_row(0, 0, 5, 3)], -7, 1),
        ("base0_override0", [mk_row(0, 0, 5, 0)], 0, 1),
        ("base0_override_neg1", [mk_row(0, 0, 5, -1)], 0, 1),
        ("base_intmax_override0", [mk_row(0, 0, 5, 0)], 2147483647, 1),
        ("base_intmin_override0", [mk_row(0, 0, 5, 0)], -2147483648, 1),
        ("override_intmax", [mk_row(0, 0, 5, 2147483647)], 12, 1),
        ("override_intmin_fallback", [mk_row(0, 0, 5, -2147483648)], 12, 1),
    ]
    for name, rows, base_cost, arg in edge_specs:
        level_va, _ = build_synth_level(
            emu, 1, rows, base_cost=base_cost, combo_count=0
        )
        native, obs = emu.emu_round_cost_base(level_va, arg)
        expected = model_round_cost_base(len(rows), rows, base_cost, arg)
        if native != expected:
            raise RuntimeError(
                f"round_cost_base edge mismatch {name}: native={native} "
                f"model={expected}"
            )
        out.append(
            {
                "id": f"round_cost_base/edge/{name}",
                "source": "edge",
                "level_round_count": len(rows),
                "level_base_cost": base_cost,
                "rows": rows,
                "round_arg": arg,
                "expected": native,
                "expected_hex": hex32(native),
                "observations": trim_obs(obs),
            }
        )
    return out


def _row_fields_keyed(fields: list[int]) -> dict:
    return {
        "internal_level": fields[0],
        "fam_table_level": fields[1],
        "alcohol_max": fields[2],
        "reroll_cost_base_override": fields[3],
    }


def build_round_data_vectors(
    emu: NativeFamEmu, levels: list[dict]
) -> list[dict]:
    out = []
    for lv in levels:
        li = lv["level_index"]
        level_va = lv["_level_va"]
        rows_va = lv["_rows_va"]
        rows = lv["rounds"]
        for r in rows:
            ri = r["index"]
            arg = ri + 1
            native_ptr, obs = emu.emu_round_data(level_va, arg)
            idx, fields = model_round_fields(len(rows), rows, arg)
            expected_ptr = rows_va + ri * 0x10
            if native_ptr != expected_ptr or fields != [
                r["internal_level"],
                r["fam_table_level"],
                r["alcohol_max"],
                r["reroll_cost_base_override"],
            ]:
                raise RuntimeError(
                    f"round_data cooked mismatch L{li}R{ri}: ptr="
                    f"0x{native_ptr:x} expected=0x{expected_ptr:x}"
                )
            out.append(
                {
                    "id": f"round_data/cooked/L{li:02d}/R{ri:02d}",
                    "source": "cooked",
                    "level_index": li,
                    "round_index": ri,
                    "round_arg": arg,
                    "expected_row_index": idx,
                    "expected_row_va": hex64(native_ptr),
                    "expected_fields": _row_fields_keyed(fields),
                    "is_static_default_row": False,
                    "observations": trim_obs(obs),
                }
            )
    # Synthetic edge cases.
    clamp_rows = [
        mk_row(101, 11, 21, 31),
        mk_row(102, 12, 22, 32),
        mk_row(103, 13, 23, 33),
        mk_row(104, 14, 24, 34),
        mk_row(105, 15, 25, 35),
        mk_row(106, 16, 26, 36),
    ]
    edge_specs = [
        ("empty_count_arg1", [], 77, 1),
        ("empty_count_arg0", [], 77, 0),
        ("empty_count_arg_neg5", [], 77, -5),
        ("empty_count_arg_intmax", [], 77, 2147483647),
        ("empty_count_arg_intmin", [], 77, -2147483648),
    ]
    for name, rows, base_cost, arg in edge_specs:
        level_va, rows_va = build_synth_level(emu, 1, rows, base_cost=base_cost)
        native_ptr, obs = emu.emu_round_data(level_va, arg)
        if native_ptr != STATIC_DEFAULT_ROUND_ROW:
            raise RuntimeError(
                f"round_data edge {name} ptr=0x{native_ptr:x}, expected "
                f"static 0x{STATIC_DEFAULT_ROUND_ROW:x}"
            )
        out.append(
            {
                "id": f"round_data/edge/{name}",
                "source": "edge",
                "level_round_count": 0,
                "level_base_cost": base_cost,
                "rows": [],
                "round_arg": arg,
                "expected_row_index": None,
                "expected_row_va": hex64(native_ptr),
                "expected_fields": _row_fields_keyed([0, 0, 10, 0]),
                "is_static_default_row": True,
                "observations": trim_obs(obs),
            }
        )
    for arg in [1, 2, 3, 6, 0, -5, 7, 2147483647, -2147483648]:
        level_va, rows_va = build_synth_level(
            emu, 1, clamp_rows, base_cost=50
        )
        native_ptr, obs = emu.emu_round_data(level_va, arg)
        idx, fields = model_round_fields(len(clamp_rows), clamp_rows, arg)
        assert idx is not None
        expected_ptr = rows_va + idx * 0x10
        if native_ptr != expected_ptr:
            raise RuntimeError(
                f"round_data clamp arg={arg} ptr=0x{native_ptr:x} "
                f"expected=0x{expected_ptr:x} idx={idx}"
            )
        out.append(
            {
                "id": f"round_data/edge/clamp_rows_arg_{arg}",
                "source": "edge",
                "level_round_count": len(clamp_rows),
                "level_base_cost": 50,
                "rows": clamp_rows,
                "round_arg": arg,
                "expected_row_index": idx,
                "expected_row_va": hex64(native_ptr),
                "expected_fields": _row_fields_keyed(fields),
                "is_static_default_row": False,
                "observations": trim_obs(obs),
            }
        )
    return out


def _alcohol_vector(
    emu: NativeFamEmu,
    vector_id: str,
    *,
    mult_bits: int,
    subsystem_present: bool,
    level_present: bool,
    level_ptr: int,
    round_index: int,
    context: dict,
    expect_base_from_model: int | None | str = "skip",
    rows_for_model: list[dict] | None = None,
    level_base_cost: int | None = None,
    round_arg_model: int | None = None,
) -> dict:
    native, obs = emu.emu_alcohol_max(
        subsystem_present=subsystem_present,
        level_ptr=level_ptr,
        subsystem_round_index=round_index,
        diff_mult_bits=mult_bits,
    )
    row = obs.get("alcohol_round_row")
    resolved_base = None
    if isinstance(row, dict) and "alcohol_max" in row:
        resolved_base = int(row["alcohol_max"])
    if subsystem_present and level_present:
        assert row is not None, f"{vector_id}: native did not observe row"
        obs_round_args = [c["round_arg"] for c in obs["round_data_calls"]]
        expected_arg = i32(i32(round_index) + 1)
        if obs_round_args != [expected_arg]:
            raise RuntimeError(
                f"{vector_id}: round data args {obs_round_args} != "
                f"{[expected_arg]}"
            )
        if expect_base_from_model != "skip":
            if resolved_base != expect_base_from_model:
                raise RuntimeError(
                    f"{vector_id}: resolved base {resolved_base} != "
                    f"{expect_base_from_model}"
                )
    else:
        if row is not None:
            raise RuntimeError(f"{vector_id}: unexpected row in fallback path")
    expected = model_alcohol_max(resolved_base, mult_bits)
    if native != expected:
        raise RuntimeError(
            f"{vector_id}: native={native} model={expected} "
            f"resolved_base={resolved_base}"
        )
    vector = {
        "id": vector_id,
        "source": context.pop("source"),
        "kind": context.pop("kind"),
        "subsystem_present": subsystem_present,
        "current_level_present": level_present,
        "round_index_arg_to_function": i32(round_index),
        "mult_bits": hex32(mult_bits),
        "mult_value": json_float_from_f32_bits(mult_bits),
        "resolved_base": resolved_base,
        "inputs": {
            "round_fam_alcohol_max": resolved_base,
            "difficulty_multiplier_f32_bits": hex32(mult_bits),
            "difficulty_multiplier_value": json_float_from_f32_bits(mult_bits),
        },
        "expected": native,
        "expected_hex": hex32(native),
    }
    vector.update(context)
    vector["observations"] = trim_obs(obs)
    return vector


def build_alcohol_max_vectors(
    emu: NativeFamEmu, levels: list[dict]
) -> list[dict]:
    out = []
    # 111 cooked rounds x {1.0, 1.5}.
    for lv in levels:
        li = lv["level_index"]
        level_va = lv["_level_va"]
        rows = lv["rounds"]
        for r in rows:
            ri = r["index"]
            for mult_name, mult_bits in [
                ("1.0", F32_ONE_BITS),
                ("1.5", F32_ONE_HALF_BITS),
            ]:
                out.append(
                    _alcohol_vector(
                        emu,
                        f"alcohol_max/cooked/L{li:02d}/R{ri:02d}/mult{mult_name}",
                        mult_bits=mult_bits,
                        subsystem_present=True,
                        level_present=True,
                        level_ptr=level_va,
                        round_index=ri,
                        context={
                            "source": "cooked",
                            "kind": "cooked_round",
                            "level_index": li,
                            "round_index": ri,
                            "round_arg": ri + 1,
                        },
                        expect_base_from_model=r["alcohol_max"],
                    )
                )
    # Missing subsystem: both subsystem getter calls return NULL -> 12.
    for mult_name, mult_bits in [
        ("1.0", F32_ONE_BITS),
        ("1.5", F32_ONE_HALF_BITS),
        ("nan", F32_NAN_BITS),
        ("neg1", F32_NEG_ONE_BITS),
    ]:
        v = _alcohol_vector(
            emu,
            f"alcohol_max/edge/missing_subsystem/mult{mult_name}",
            mult_bits=mult_bits,
            subsystem_present=False,
            level_present=False,
            level_ptr=0,
            round_index=3,
            context={
                "source": "edge",
                "kind": "missing_subsystem",
                "round_arg_uploaded": 4,
            },
        )
        assert v["expected"] == 12
        assert v["observations"].get("subsystem_getter_calls") == 2
        assert "round_data_calls" not in v["observations"]
        out.append(v)
    # Subsystem present but current level NULL -> 12.
    for mult_name, mult_bits in [
        ("1.5", F32_ONE_HALF_BITS),
        ("2.0", F32_TWO_BITS),
    ]:
        v = _alcohol_vector(
            emu,
            f"alcohol_max/edge/missing_current_level/mult{mult_name}",
            mult_bits=mult_bits,
            subsystem_present=True,
            level_present=False,
            level_ptr=0,
            round_index=3,
            context={
                "source": "edge",
                "kind": "missing_current_level",
                "round_arg_uploaded": 4,
            },
        )
        assert v["expected"] == 12
        assert v["observations"].get("subsystem_getter_calls") == 2
        assert len(v["observations"].get("current_level_getter_calls", [])) == 1
        assert "round_data_calls" not in v["observations"]
        out.append(v)
    # Empty level: GetRoundData returns static default row (0,0,10,0).
    for round_index in [0, -1, 500, 2147483647]:
        level_va, _ = build_synth_level(emu, 1, [], base_cost=77)
        v = _alcohol_vector(
            emu,
            f"alcohol_max/edge/empty_level_round_index_{round_index}/mult1.5",
            mult_bits=F32_ONE_HALF_BITS,
            subsystem_present=True,
            level_present=True,
            level_ptr=level_va,
            round_index=round_index,
            context={
                "source": "edge",
                "kind": "empty_level_static_default_row",
                "synthetic_rows": [],
                "level_round_count": 0,
                "level_base_cost": 77,
            },
            expect_base_from_model=10,
        )
        assert v["resolved_base"] == 10
        assert v["observations"]["alcohol_round_row"]["row"] == hex64(
            STATIC_DEFAULT_ROUND_ROW
        )
        out.append(v)
    # Clamp vectors on a 6-row synthetic level with distinct alcohol maxima.
    clamp_rows = [
        mk_row(101, 11, 10, 31),
        mk_row(102, 12, 21, 32),
        mk_row(103, 13, 32, 33),
        mk_row(104, 14, 43, 34),
        mk_row(105, 15, 54, 35),
        mk_row(106, 16, 65, 36),
    ]
    for arg in [1, 2, 6, 0, -5, 7, 2147483647, -2147483648]:
        level_va, _ = build_synth_level(
            emu, 1, clamp_rows, base_cost=50
        )
        idx, fields = model_round_fields(len(clamp_rows), clamp_rows, arg)
        assert idx is not None
        round_index = i32(arg - 1)
        v = _alcohol_vector(
            emu,
            f"alcohol_max/edge/round_clamp_arg_{arg}/mult1.5",
            mult_bits=F32_ONE_HALF_BITS,
            subsystem_present=True,
            level_present=True,
            level_ptr=level_va,
            round_index=round_index,
            context={
                "source": "edge",
                "kind": "round_arg_clamp",
                "synthetic_rows": clamp_rows,
                "level_round_count": len(clamp_rows),
                "level_base_cost": 50,
                "requested_round_arg": arg,
                "expected_row_index": idx,
            },
            expect_base_from_model=fields[2],
        )
        out.append(v)
    # Varied int32 bases x {1.0, 1.5}.
    for base in [
        0,
        1,
        2,
        3,
        4,
        5,
        7,
        258,
        -1,
        -2147483648,
        2147483647,
    ]:
        row = mk_row(9, 8, base, 7)
        for mult_name, mult_bits in [
            ("1.0", F32_ONE_BITS),
            ("1.5", F32_ONE_HALF_BITS),
        ]:
            level_va, _ = build_synth_level(emu, 1, [row], base_cost=30)
            out.append(
                _alcohol_vector(
                    emu,
                    f"alcohol_max/edge/base_{base}/mult{mult_name}",
                    mult_bits=mult_bits,
                    subsystem_present=True,
                    level_present=True,
                    level_ptr=level_va,
                    round_index=0,
                    context={
                        "source": "edge",
                        "kind": "varied_row_base",
                        "synthetic_rows": [row],
                        "level_round_count": 1,
                        "level_base_cost": 30,
                    },
                    expect_base_from_model=base,
                )
            )
    # Float32 multiplier edge categories on base 7.
    mult_edge_bits = [
        ("0.0", 0x00000000),
        ("neg0.0", 0x80000000),
        ("smallest_subnormal", 0x00000001),
        ("0.25", F32_QUARTER_BITS),
        ("0.5", F32_HALF_BITS),
        ("0.99999994", 0x3F7FFFFF),
        ("1.00000012", 0x3F800001),
        ("2.0", F32_TWO_BITS),
        ("2.5", F32_TWO_POINT_FIVE_BITS),
        ("100.0", 0x42C80000),
        ("-1.0", F32_NEG_ONE_BITS),
        ("-0.5", 0xBF000000),
        ("pos_inf", F32_POS_INF_BITS),
        ("neg_inf", F32_NEG_INF_BITS),
        ("nan", F32_NAN_BITS),
        ("nan_payload", 0x7FC12345),
        ("flt_max", F32_FLT_MAX_BITS),
    ]
    row7 = mk_row(1, 2, 7, 3)
    for label, bits in mult_edge_bits:
        level_va, _ = build_synth_level(emu, 1, [row7], base_cost=30)
        out.append(
            _alcohol_vector(
                emu,
                f"alcohol_max/edge/mult_{label}_base7",
                mult_bits=bits,
                subsystem_present=True,
                level_present=True,
                level_ptr=level_va,
                round_index=0,
                context={
                    "source": "edge",
                    "kind": "multiplier_category",
                    "synthetic_rows": [row7],
                    "level_round_count": 1,
                    "level_base_cost": 30,
                },
                expect_base_from_model=7,
            )
        )
    # INT_MAX base with mult 2.5 and FLT_MAX (low32 wrap / int64 overflow).
    for label, bits in [
        ("2.5", F32_TWO_POINT_FIVE_BITS),
        ("flt_max", F32_FLT_MAX_BITS),
    ]:
        row = mk_row(0, 0, 2147483647, 0)
        level_va, _ = build_synth_level(emu, 1, [row], base_cost=30)
        out.append(
            _alcohol_vector(
                emu,
                f"alcohol_max/edge/base_intmax/mult_{label}",
                mult_bits=bits,
                subsystem_present=True,
                level_present=True,
                level_ptr=level_va,
                round_index=0,
                context={
                    "source": "edge",
                    "kind": "intmax_low32_or_int64_range",
                    "synthetic_rows": [row],
                    "level_round_count": 1,
                    "level_base_cost": 30,
                },
                expect_base_from_model=2147483647,
            )
        )
    return out


def build_reroll_base_cost_vectors(
    emu: NativeFamEmu, levels: list[dict]
) -> list[dict]:
    out = []
    for lv in levels:
        li = lv["level_index"]
        level_va = lv["_level_va"]
        rows = lv["rounds"]
        for r in rows:
            ri = r["index"]
            native, obs = emu.emu_reroll_base_cost(
                subsystem_present=True,
                level_ptr=level_va,
                subsystem_round_index=ri,
            )
            raw_base = model_round_cost_base(
                len(rows), rows, lv["base_cost"], ri + 1
            )
            expected = max(raw_base, 0)
            if native != expected:
                raise RuntimeError(
                    f"reroll_base_cost cooked mismatch L{li}R{ri}: "
                    f"native={native} model={expected}"
                )
            out.append(
                {
                    "id": f"reroll_base_cost/cooked/L{li:02d}/R{ri:02d}",
                    "source": "cooked",
                    "level_index": li,
                    "round_index": ri,
                    "subsystem_present": True,
                    "round_arg": ri + 1,
                    "expected": native,
                    "expected_hex": hex32(native),
                    "observations": trim_obs(obs),
                }
            )
    # Edge cases.
    edge_specs = [
        ("missing_subsystem_with_levelptr", False, "cooked", 1, 0, None, None, None, 10),
        ("missing_subsystem_levelptr_null", False, "none", None, 3, None, None, None, 10),
        ("subsystem_level_null_round3", True, "none", None, 3, None, None, None, 10),
        ("empty_level_base77_roundidx0", True, "synth", None, 0, [], 77, 0, 77),
        ("empty_level_base_neg5_roundidx0", True, "synth", None, 0, [], -5, 0, 0),
        (
            "base_neg7_override0",
            True,
            "synth",
            None,
            0,
            [mk_row(0, 0, 5, 0)],
            -7,
            0,
            0,
        ),
        (
            "base0_override0",
            True,
            "synth",
            None,
            0,
            [mk_row(0, 0, 5, 0)],
            0,
            0,
            0,
        ),
        (
            "base_neg7_override25",
            True,
            "synth",
            None,
            0,
            [mk_row(0, 0, 5, 25)],
            -7,
            0,
            25,
        ),
        (
            "base30_override_neg4_fallback",
            True,
            "synth",
            None,
            0,
            [mk_row(0, 0, 5, -4)],
            30,
            0,
            30,
        ),
        (
            "base_intmax_override0",
            True,
            "synth",
            None,
            0,
            [mk_row(0, 0, 5, 0)],
            2147483647,
            0,
            2147483647,
        ),
        (
            "base_intmin_override0_clamped",
            True,
            "synth",
            None,
            0,
            [mk_row(0, 0, 5, 0)],
            -2147483648,
            0,
            0,
        ),
        (
            "override_intmax",
            True,
            "synth",
            None,
            0,
            [mk_row(0, 0, 5, 2147483647)],
            10,
            0,
            2147483647,
        ),
        (
            "override_intmin_fallback_base25",
            True,
            "synth",
            None,
            0,
            [mk_row(0, 0, 5, -2147483648)],
            25,
            0,
            25,
        ),
    ]
    clamp_rows = [
        mk_row(1, 1, 11, 0),
        mk_row(2, 2, 22, 7),
        mk_row(3, 3, 33, -4),
        mk_row(4, 4, 44, 0),
        mk_row(5, 5, 55, 0),
        mk_row(6, 6, 66, 9),
    ]
    for name, subs, kind, li, round_index, rows, base, _unused_slot, expected_model in edge_specs:
        if kind == "cooked":
            level_ptr = level_va_for(levels, li)
            level_rows = cooked_level_copy(levels, li)["rounds"]
            level_base = cooked_level_copy(levels, li)["base_cost"]
            expected = max(
                model_round_cost_base(
                    len(level_rows), level_rows, level_base, round_index + 1
                ),
                0,
            )
            assert expected == expected_model
            native, obs = emu.emu_reroll_base_cost(
                subsystem_present=subs,
                level_ptr=level_ptr,
                subsystem_round_index=round_index,
            )
            out.append(
                {
                    "id": f"reroll_base_cost/edge/{name}",
                    "source": "edge",
                    "kind": name,
                    "subsystem_present": subs,
                    "current_level_present": False,
                    "level_index": li,
                    "round_index": round_index,
                    "expected": native,
                    "expected_hex": hex32(native),
                    "observations": trim_obs(obs),
                }
            )
        elif kind == "none":
            native, obs = emu.emu_reroll_base_cost(
                subsystem_present=subs,
                level_ptr=0,
                subsystem_round_index=round_index,
            )
            assert native == expected_model
            out.append(
                {
                    "id": f"reroll_base_cost/edge/{name}",
                    "source": "edge",
                    "kind": name,
                    "subsystem_present": subs,
                    "current_level_present": False,
                    "round_index": round_index,
                    "expected": native,
                    "expected_hex": hex32(native),
                    "observations": trim_obs(obs),
                }
            )
        else:
            level_va, _ = build_synth_level(
                emu, 1, rows, base_cost=base
            )
            expected = max(
                model_round_cost_base(len(rows), rows, base, round_index + 1),
                0,
            )
            assert expected == expected_model, (name, expected, expected_model)
            native, obs = emu.emu_reroll_base_cost(
                subsystem_present=subs,
                level_ptr=level_va,
                subsystem_round_index=round_index,
            )
            if native != expected:
                raise RuntimeError(
                    f"reroll_base_cost edge {name}: native={native} "
                    f"model={expected}"
                )
            out.append(
                {
                    "id": f"reroll_base_cost/edge/{name}",
                    "source": "edge",
                    "kind": name,
                    "subsystem_present": subs,
                    "current_level_present": True,
                    "round_index": round_index,
                    "synthetic_rows": rows,
                    "level_base_cost": base,
                    "expected": native,
                    "expected_hex": hex32(native),
                    "observations": trim_obs(obs),
                }
            )
    for arg in [1, 2, 6, 0, -5, 7, 2147483647, -2147483648]:
        ridx = i32(arg - 1)
        level_va, _ = build_synth_level(emu, 1, clamp_rows, base_cost=50)
        native, obs = emu.emu_reroll_base_cost(
            subsystem_present=True,
            level_ptr=level_va,
            subsystem_round_index=ridx,
        )
        raw = model_round_cost_base(
            len(clamp_rows), clamp_rows, 50, i32(ridx + 1)
        )
        expected = max(raw, 0)
        if native != expected:
            raise RuntimeError(
                f"reroll_base_cost clamp arg={arg}: native={native} "
                f"model={expected}"
            )
        out.append(
            {
                "id": f"reroll_base_cost/edge/round_clamp_arg_{arg}",
                "source": "edge",
                "kind": "round_arg_clamp",
                "subsystem_present": True,
                "current_level_present": True,
                "round_index": ridx,
                "requested_round_arg": arg,
                "synthetic_rows": clamp_rows,
                "level_base_cost": 50,
                "expected": native,
                "expected_hex": hex32(native),
                "observations": trim_obs(obs),
            }
        )
    return out


def _reroll_vector(
    emu: NativeFamEmu,
    vector_id: str,
    *,
    source: str,
    kind: str,
    subsystem_present: bool,
    level_ptr: int,
    round_index: int,
    diff_mult_bits: int,
    current_epoch: int,
    cache_epoch: int,
    cached_max: int,
    price_bits: int,
    change_count_arg: int,
    free_source: dict | None,
    synthetic_rows: list[dict] | None = None,
    synthetic_base: int | None = None,
    synthetic_combo_count: int = 0,
    level_index: int | None = None,
    extra_context: dict | None = None,
) -> dict:
    if synthetic_rows is not None:
        assert synthetic_base is not None
        level_ptr = build_synth_level(
            emu,
            1,
            synthetic_rows,
            base_cost=synthetic_base,
            combo_count=synthetic_combo_count,
        )[0]
    level_pointer_nonzero = level_ptr != 0
    native_cost, post, obs = emu.emu_reroll_cost(
        subsystem_present=subsystem_present,
        level_ptr=level_ptr,
        subsystem_round_index=round_index,
        diff_mult_bits=diff_mult_bits,
        current_epoch=current_epoch,
        cache_epoch=cache_epoch,
        cached_max=cached_max,
        price_bits=price_bits,
        change_count_arg=change_count_arg,
        free_source=free_source,
    )
    base_resolved = obs.get("reroll_base_return")
    if base_resolved is None:
        raise RuntimeError(f"{vector_id}: no reroll base return observed")
    if free_source is not None:
        free_raw = obs.get("free_sum_raw")
        expected_sum = i32(int(free_source["a"]) + int(free_source["b"]))
        if free_raw is None or free_raw != expected_sum:
            raise RuntimeError(
                f"{vector_id}: free sum {free_raw} != expected int32 sum "
                f"{expected_sum}"
            )
    else:
        if obs.get("free_sum_raw") is not None:
            raise RuntimeError(f"{vector_id}: unexpected free sum call")
        free_raw = 0
    effective_mult = model_diff_mult_bits(subsystem_present, diff_mult_bits)
    model_cost, model_post_epoch, model_post_max, info = model_reroll(
        base_cost=base_resolved,
        change_count_arg=change_count_arg,
        cache_epoch=cache_epoch,
        current_epoch=current_epoch,
        cached_max=cached_max,
        free_raw=free_raw,
        price_bits=price_bits,
        mult_bits=effective_mult,
    )
    if native_cost != model_cost:
        raise RuntimeError(
            f"{vector_id}: native cost {native_cost} != model {model_cost}"
        )
    if post["cached_epoch"] != model_post_epoch or post["cached_max"] != model_post_max:
        raise RuntimeError(
            f"{vector_id}: native post {post} != model "
            f"({model_post_epoch},{model_post_max})"
        )
    if post["current_epoch"] != i32(current_epoch):
        raise RuntimeError(f"{vector_id}: current epoch not preserved")
    if post["price_bits"] != hex32(price_bits):
        raise RuntimeError(f"{vector_id}: price bits not preserved")
    if post["cached_epoch"] != i32(cache_epoch) and post["cached_epoch"] != i32(current_epoch):
        raise RuntimeError(f"{vector_id}: unexpected cached epoch")
    round_calls = obs.get("round_cost_base_calls", [])
    round_arg_observed = round_calls[0]["round_arg"] if round_calls else None
    native_context = {
        "kind": kind,
        "subsystem_present": subsystem_present,
        "level_pointer_nonzero": level_pointer_nonzero,
        "current_level_present": bool(subsystem_present and level_ptr),
        "level_index": level_index,
        "round_index": i32(round_index),
        "round_arg_observed": round_arg_observed,
        "base_cost_resolved": base_resolved,
        "difficulty_mult_uploaded_bits": hex32(diff_mult_bits),
        "difficulty_mult_uploaded_value": json_float_from_f32_bits(
            diff_mult_bits
        ),
        "effective_reroll_mult_f32_bits": hex32(effective_mult),
        "free_source": free_source,
        "free_sum_raw": obs.get("free_sum_raw"),
        "cache_path": info["path"],
        "delta_clamped": info["delta_clamped"],
        "free_clamped": info["free_clamped"],
        "effective_count": info["effective_count"],
        "base_clamped": info["base_clamped"],
    }
    if synthetic_rows is not None:
        native_context["synthetic_level"] = {
            "base_cost": synthetic_base,
            "round_count": len(synthetic_rows),
            "fam_skill_combos": synthetic_combo_count,
            "rows": synthetic_rows,
        }
    if extra_context:
        native_context.update(extra_context)
    return {
        "id": vector_id,
        "source": source,
        "kind": kind,
        "inputs": {
            "base_cost": base_resolved,
            "change_count": i32(change_count_arg),
            "cache_epoch": i32(cache_epoch),
            "current_epoch": i32(current_epoch),
            "cached_max": i32(cached_max),
            "free_count": i32(free_raw),
            "price_scale_f32_bits": hex32(price_bits),
            "price_scale_value": json_float_from_f32_bits(price_bits),
            "reroll_mult_f32_bits": hex32(effective_mult),
            "reroll_mult_value": json_float_from_f32_bits(effective_mult),
        },
        "expected": {
            "cost": native_cost,
            "cached_epoch": post["cached_epoch"],
            "cached_max": post["cached_max"],
        },
        "post_ctx": post,
        "native_context": native_context,
        "observations": trim_obs(obs),
    }


def build_reroll_cost_vectors(
    emu: NativeFamEmu, levels: list[dict]
) -> tuple[list[dict], list[dict]]:
    out = []
    # All 111 cooked rounds, D1 baseline: same epoch cache hit with
    # count(2)>=cached_max(0); native leaves cached_max=0 (no write-back).
    for lv in levels:
        li = lv["level_index"]
        level_va = lv["_level_va"]
        rows = lv["rounds"]
        for r in rows:
            ri = r["index"]
            out.append(
                _reroll_vector(
                    emu,
                    f"reroll_cost/cooked/L{li:02d}/R{ri:02d}/d1_baseline",
                    source="cooked",
                    kind="cooked_d1_baseline_price1_mult1",
                    subsystem_present=True,
                    level_ptr=level_va,
                    round_index=ri,
                    diff_mult_bits=F32_ONE_BITS,
                    current_epoch=1,
                    cache_epoch=1,
                    cached_max=0,
                    price_bits=F32_ONE_BITS,
                    change_count_arg=2,
                    free_source=None,
                    level_index=li,
                )
            )
    # Selected cooked rows with fractional price and 1.5 multiplier.
    for lv in levels:
        li = lv["level_index"]
        level_va = lv["_level_va"]
        rows = lv["rounds"]
        for ri in sorted({0, len(rows) - 1}):
            out.append(
                _reroll_vector(
                    emu,
                    f"reroll_cost/cooked/L{li:02d}/R{ri:02d}/price0.75_mult1.5",
                    source="cooked",
                    kind="cooked_scaled_price0.75_mult1.5",
                    subsystem_present=True,
                    level_ptr=level_va,
                    round_index=ri,
                    diff_mult_bits=F32_ONE_HALF_BITS,
                    current_epoch=7,
                    cache_epoch=7,
                    cached_max=1,
                    price_bits=F32_075_BITS,
                    change_count_arg=4,
                    free_source=None,
                    level_index=li,
                )
            )
    row13 = [mk_row(0, 0, 13, 0)]
    # Core cache / D1 write-back scenarios.
    out.append(
        _reroll_vector(
            emu,
            "reroll_cost/scenario/d1_count_gt_cached_max_no_writeback",
            source="synthetic",
            kind="d1_count_gt_cached_max_no_writeback",
            subsystem_present=True,
            level_ptr=0,
            round_index=0,
            diff_mult_bits=F32_ONE_BITS,
            current_epoch=1,
            cache_epoch=1,
            cached_max=3,
            price_bits=F32_ONE_BITS,
            change_count_arg=5,
            free_source=None,
            synthetic_rows=row13,
            synthetic_base=13,
        )
    )
    out.append(
        _reroll_vector(
            emu,
            "reroll_cost/scenario/count_eq_cached_max_no_writeback",
            source="synthetic",
            kind="count_eq_cached_max_no_writeback",
            subsystem_present=True,
            level_ptr=0,
            round_index=0,
            diff_mult_bits=F32_ONE_BITS,
            current_epoch=1,
            cache_epoch=1,
            cached_max=3,
            price_bits=F32_ONE_BITS,
            change_count_arg=3,
            free_source=None,
            synthetic_rows=row13,
            synthetic_base=13,
        )
    )
    out.append(
        _reroll_vector(
            emu,
            "reroll_cost/scenario/count_lt_cached_store_downward",
            source="synthetic",
            kind="count_lt_cached_store_downward",
            subsystem_present=True,
            level_ptr=0,
            round_index=0,
            diff_mult_bits=F32_ONE_BITS,
            current_epoch=1,
            cache_epoch=1,
            cached_max=5,
            price_bits=F32_ONE_BITS,
            change_count_arg=2,
            free_source=None,
            synthetic_rows=row13,
            synthetic_base=13,
        )
    )
    out.append(
        _reroll_vector(
            emu,
            "reroll_cost/scenario/epoch_mismatch_store",
            source="synthetic",
            kind="epoch_mismatch_store",
            subsystem_present=True,
            level_ptr=0,
            round_index=0,
            diff_mult_bits=F32_ONE_BITS,
            current_epoch=2,
            cache_epoch=0,
            cached_max=10,
            price_bits=F32_ONE_BITS,
            change_count_arg=4,
            free_source=None,
            synthetic_rows=row13,
            synthetic_base=13,
        )
    )
    out.append(
        _reroll_vector(
            emu,
            "reroll_cost/scenario/epoch_mismatch_high_count_store",
            source="synthetic",
            kind="epoch_mismatch_high_count_store",
            subsystem_present=True,
            level_ptr=0,
            round_index=0,
            diff_mult_bits=F32_ONE_BITS,
            current_epoch=2,
            cache_epoch=5,
            cached_max=2,
            price_bits=F32_ONE_BITS,
            change_count_arg=7,
            free_source=None,
            synthetic_rows=row13,
            synthetic_base=13,
        )
    )
    out.append(
        _reroll_vector(
            emu,
            "reroll_cost/scenario/counted_zero_cached_max_negative_ge",
            source="synthetic",
            kind="count0_cached_max_negative_ge",
            subsystem_present=True,
            level_ptr=0,
            round_index=0,
            diff_mult_bits=F32_ONE_BITS,
            current_epoch=1,
            cache_epoch=1,
            cached_max=-3,
            price_bits=F32_ONE_BITS,
            change_count_arg=0,
            free_source=None,
            synthetic_rows=row13,
            synthetic_base=13,
        )
    )
    out.append(
        _reroll_vector(
            emu,
            "reroll_cost/scenario/negative_count_arg_clamped_zero_cached_neg3",
            source="synthetic",
            kind="negative_count_arg_clamped_zero_cached_neg3",
            subsystem_present=True,
            level_ptr=0,
            round_index=0,
            diff_mult_bits=F32_ONE_BITS,
            current_epoch=1,
            cache_epoch=1,
            cached_max=-3,
            price_bits=F32_ONE_BITS,
            change_count_arg=-5,
            free_source=None,
            synthetic_rows=row13,
            synthetic_base=13,
        )
    )
    out.append(
        _reroll_vector(
            emu,
            "reroll_cost/scenario/negative_count_arg_cached0",
            source="synthetic",
            kind="negative_count_arg_clamped_zero_cached0",
            subsystem_present=True,
            level_ptr=0,
            round_index=0,
            diff_mult_bits=F32_ONE_BITS,
            current_epoch=1,
            cache_epoch=1,
            cached_max=0,
            price_bits=F32_ONE_BITS,
            change_count_arg=-5,
            free_source=None,
            synthetic_rows=row13,
            synthetic_base=13,
        )
    )
    out.append(
        _reroll_vector(
            emu,
            "reroll_cost/scenario/negative_count_arg_cached5_store_zero",
            source="synthetic",
            kind="negative_count_arg_clamped_zero_cached5_store",
            subsystem_present=True,
            level_ptr=0,
            round_index=0,
            diff_mult_bits=F32_ONE_BITS,
            current_epoch=1,
            cache_epoch=1,
            cached_max=5,
            price_bits=F32_ONE_BITS,
            change_count_arg=-5,
            free_source=None,
            synthetic_rows=row13,
            synthetic_base=13,
        )
    )
    int_min = -2147483648
    int_max = 2147483647
    for name, count_arg, cached_max in [
        ("intmin_cached_intmax_count_delta_wrap", int_max, int_min),
        ("intmin_cached_count0_delta_wrap", 0, int_min),
        ("intmax_cached_intmax_count_eq", int_max, int_max),
        ("intmax_cached_count0_store_down", 0, int_max),
    ]:
        out.append(
            _reroll_vector(
                emu,
                f"reroll_cost/scenario/{name}",
                source="synthetic",
                kind=name,
                subsystem_present=True,
                level_ptr=0,
                round_index=0,
                diff_mult_bits=F32_ONE_BITS,
                current_epoch=1,
                cache_epoch=1,
                cached_max=cached_max,
                price_bits=F32_ONE_BITS,
                change_count_arg=count_arg,
                free_source=None,
                synthetic_rows=row13,
                synthetic_base=13,
            )
        )
    out.append(
        _reroll_vector(
            emu,
            "reroll_cost/scenario/epoch_mismatch_cached_intmin_store",
            source="synthetic",
            kind="epoch_mismatch_cached_intmin_store",
            subsystem_present=True,
            level_ptr=0,
            round_index=0,
            diff_mult_bits=F32_ONE_BITS,
            current_epoch=3,
            cache_epoch=1,
            cached_max=int_min,
            price_bits=F32_ONE_BITS,
            change_count_arg=4,
            free_source=None,
            synthetic_rows=row13,
            synthetic_base=13,
        )
    )
    # Free reroll source scenarios (real 0x144e2da80 body; sum wraps int32).
    for name, free_source in [
        ("free2", {"a": 2, "b": 0}),
        ("free_partial_sum3", {"a": 1, "b": 2}),
        ("free_eq_delta5", {"a": 5, "b": 0}),
        ("free_gt_delta9", {"a": 4, "b": 5}),
        ("free_raw_negative_clamped", {"a": -3, "b": 0}),
        ("free_raw_intmax_plus_intmax_wrap_neg2", {"a": int_max, "b": int_max}),
        ("free_raw_intmin_plus_intmin_wrap0", {"a": int_min, "b": int_min}),
        (
            "free_raw_neg2e9_neg2e9_wrap_positive",
            {"a": -2000000000, "b": -2000000000},
        ),
        ("free_raw_zeros", {"a": 0, "b": 0}),
    ]:
        out.append(
            _reroll_vector(
                emu,
                f"reroll_cost/scenario/{name}",
                source="synthetic",
                kind=name,
                subsystem_present=True,
                level_ptr=0,
                round_index=0,
                diff_mult_bits=F32_ONE_BITS,
                current_epoch=1,
                cache_epoch=1,
                cached_max=0,
                price_bits=F32_ONE_BITS,
                change_count_arg=5,
                free_source=free_source,
                synthetic_rows=row13,
                synthetic_base=13,
            )
        )
    # Base resolution / fallback scenarios.
    out.append(
        _reroll_vector(
            emu,
            "reroll_cost/scenario/missing_subsystem_base10_diff1fallback",
            source="edge",
            kind="missing_subsystem_base10_diff1fallback",
            subsystem_present=False,
            level_ptr=0,
            round_index=0,
            diff_mult_bits=F32_TWO_POINT_FIVE_BITS,
            current_epoch=1,
            cache_epoch=1,
            cached_max=0,
            price_bits=F32_ONE_BITS,
            change_count_arg=2,
            free_source=None,
        )
    )
    out.append(
        _reroll_vector(
            emu,
            "reroll_cost/scenario/subsystem_missing_level_base10",
            source="edge",
            kind="subsystem_missing_level_base10",
            subsystem_present=True,
            level_ptr=0,
            round_index=0,
            diff_mult_bits=F32_ONE_HALF_BITS,
            current_epoch=1,
            cache_epoch=1,
            cached_max=0,
            price_bits=F32_ONE_BITS,
            change_count_arg=2,
            free_source=None,
        )
    )
    out.append(
        _reroll_vector(
            emu,
            "reroll_cost/scenario/synth_base_neg7_override0_clamped_zero",
            source="synthetic",
            kind="base_neg7_override0_clamped_zero",
            subsystem_present=True,
            level_ptr=0,
            round_index=0,
            diff_mult_bits=F32_ONE_BITS,
            current_epoch=1,
            cache_epoch=1,
            cached_max=0,
            price_bits=F32_ONE_BITS,
            change_count_arg=2,
            free_source=None,
            synthetic_rows=[mk_row(0, 0, 5, 0)],
            synthetic_base=-7,
        )
    )
    out.append(
        _reroll_vector(
            emu,
            "reroll_cost/scenario/synth_base0",
            source="synthetic",
            kind="base0",
            subsystem_present=True,
            level_ptr=0,
            round_index=0,
            diff_mult_bits=F32_ONE_BITS,
            current_epoch=1,
            cache_epoch=1,
            cached_max=0,
            price_bits=F32_ONE_BITS,
            change_count_arg=2,
            free_source=None,
            synthetic_rows=[mk_row(0, 0, 5, 0)],
            synthetic_base=0,
        )
    )
    out.append(
        _reroll_vector(
            emu,
            "reroll_cost/scenario/synth_base5_delta3_free1_frac_scale",
            source="synthetic",
            kind="base5_delta3_free1_frac_scale",
            subsystem_present=True,
            level_ptr=0,
            round_index=0,
            diff_mult_bits=F32_ONE_HALF_BITS,
            current_epoch=1,
            cache_epoch=1,
            cached_max=0,
            price_bits=F32_075_BITS,
            change_count_arg=3,
            free_source={"a": 1, "b": 0},
            synthetic_rows=[mk_row(0, 0, 5, 0)],
            synthetic_base=5,
        )
    )
    out.append(
        _reroll_vector(
            emu,
            "reroll_cost/scenario/synth_override25",
            source="synthetic",
            kind="override25",
            subsystem_present=True,
            level_ptr=0,
            round_index=0,
            diff_mult_bits=F32_ONE_BITS,
            current_epoch=1,
            cache_epoch=1,
            cached_max=0,
            price_bits=F32_ONE_BITS,
            change_count_arg=3,
            free_source=None,
            synthetic_rows=[mk_row(0, 0, 5, 25)],
            synthetic_base=10,
        )
    )
    out.append(
        _reroll_vector(
            emu,
            "reroll_cost/scenario/synth_override_neg4_fallback_base12",
            source="synthetic",
            kind="override_neg4_fallback_base12",
            subsystem_present=True,
            level_ptr=0,
            round_index=0,
            diff_mult_bits=F32_ONE_BITS,
            current_epoch=1,
            cache_epoch=1,
            cached_max=0,
            price_bits=F32_ONE_BITS,
            change_count_arg=3,
            free_source=None,
            synthetic_rows=[mk_row(0, 0, 5, -4)],
            synthetic_base=12,
        )
    )
    out.append(
        _reroll_vector(
            emu,
            "reroll_cost/scenario/synth_override_intmax_cap",
            source="synthetic",
            kind="override_intmax_cap",
            subsystem_present=True,
            level_ptr=0,
            round_index=0,
            diff_mult_bits=F32_ONE_BITS,
            current_epoch=1,
            cache_epoch=1,
            cached_max=0,
            price_bits=F32_ONE_BITS,
            change_count_arg=2,
            free_source=None,
            synthetic_rows=[mk_row(0, 0, 5, int_max)],
            synthetic_base=50,
        )
    )
    out.append(
        _reroll_vector(
            emu,
            "reroll_cost/scenario/synth_base_intmin_clamped_zero",
            source="synthetic",
            kind="base_intmin_clamped_zero",
            subsystem_present=True,
            level_ptr=0,
            round_index=0,
            diff_mult_bits=F32_ONE_BITS,
            current_epoch=1,
            cache_epoch=1,
            cached_max=0,
            price_bits=F32_ONE_BITS,
            change_count_arg=2,
            free_source=None,
            synthetic_rows=[mk_row(0, 0, 5, 0)],
            synthetic_base=int_min,
        )
    )
    out.append(
        _reroll_vector(
            emu,
            "reroll_cost/scenario/synth_base_intmax_cap",
            source="synthetic",
            kind="base_intmax_cap",
            subsystem_present=True,
            level_ptr=0,
            round_index=0,
            diff_mult_bits=F32_ONE_BITS,
            current_epoch=1,
            cache_epoch=1,
            cached_max=0,
            price_bits=F32_ONE_BITS,
            change_count_arg=2,
            free_source=None,
            synthetic_rows=[mk_row(0, 0, 5, 0)],
            synthetic_base=int_max,
        )
    )
    out.append(
        _reroll_vector(
            emu,
            "reroll_cost/scenario/empty_level_base77_roundidx0",
            source="synthetic",
            kind="empty_level_base77",
            subsystem_present=True,
            level_ptr=0,
            round_index=0,
            diff_mult_bits=F32_ONE_BITS,
            current_epoch=1,
            cache_epoch=1,
            cached_max=0,
            price_bits=F32_ONE_BITS,
            change_count_arg=2,
            free_source=None,
            synthetic_rows=[],
            synthetic_base=77,
        )
    )
    clamp_rows = [
        mk_row(1, 1, 11, 0),
        mk_row(2, 2, 22, 5),
        mk_row(3, 3, 33, -4),
        mk_row(4, 4, 44, 0),
        mk_row(5, 5, 55, 0),
        mk_row(6, 6, 66, 9),
    ]
    for ridx in [0, 1, 2, 5, -1, 6, 500, 2147483647, -2]:
        out.append(
            _reroll_vector(
                emu,
                f"reroll_cost/scenario/round_clamp_index_{ridx}",
                source="synthetic",
                kind="round_clamp",
                subsystem_present=True,
                level_ptr=0,
                round_index=ridx,
                diff_mult_bits=F32_ONE_BITS,
                current_epoch=1,
                cache_epoch=1,
                cached_max=0,
                price_bits=F32_ONE_BITS,
                change_count_arg=3,
                free_source=None,
                synthetic_rows=clamp_rows,
                synthetic_base=20,
                extra_context={
                    "requested_round_arg": i32(i32(ridx) + 1),
                },
            )
        )
    # Price / multiplier category grid: base 10, delta 3, free 1 => value 20.
    price_grid = [
        ("1.0", F32_ONE_BITS),
        ("0.75", F32_075_BITS),
        ("0.5", F32_HALF_BITS),
        ("1.25", 0x3FA00000),
        ("1.5", F32_ONE_HALF_BITS),
        ("2.0", F32_TWO_BITS),
        ("0.0", 0x00000000),
        ("-1.0", F32_NEG_ONE_BITS),
        ("nan", F32_NAN_BITS),
        ("pos_inf", F32_POS_INF_BITS),
        ("neg_inf", F32_NEG_INF_BITS),
    ]
    mult_grid = [
        ("1.0", F32_ONE_BITS),
        ("1.5", F32_ONE_HALF_BITS),
        ("2.5", F32_TWO_POINT_FIVE_BITS),
        ("0.5", F32_HALF_BITS),
        ("0.0", 0x00000000),
        ("-1.5", 0xBFC00000),
        ("nan", F32_NAN_BITS),
        ("pos_inf", F32_POS_INF_BITS),
        ("neg_inf", F32_NEG_INF_BITS),
    ]
    row10 = [mk_row(0, 0, 10, 0)]
    for p_name, p_bits in price_grid:
        for m_name, m_bits in mult_grid:
            out.append(
                _reroll_vector(
                    emu,
                    f"reroll_cost/grid/price_{p_name}/mult_{m_name}",
                    source="synthetic",
                    kind="price_mult_grid",
                    subsystem_present=True,
                    level_ptr=0,
                    round_index=0,
                    diff_mult_bits=m_bits,
                    current_epoch=1,
                    cache_epoch=1,
                    cached_max=0,
                    price_bits=p_bits,
                    change_count_arg=3,
                    free_source={"a": 1, "b": 0},
                    synthetic_rows=row10,
                    synthetic_base=10,
                )
            )
    sequences = build_reroll_sequences(emu)
    return out, sequences


def _reroll_sequence_vector(
    emu: NativeFamEmu,
    seq_id: str,
    *,
    kind: str,
    synthetic_rows: list[dict],
    synthetic_base: int,
    round_index: int,
    diff_mult_bits: int,
    price_bits: int,
    free_source: dict | None,
    initial_cache_epoch: int,
    initial_cached_max: int,
    steps: list[tuple[int, int]],
) -> dict:
    level_va, _ = build_synth_level(
        emu, 1, synthetic_rows, base_cost=synthetic_base
    )
    scenario = {
        "subsystem_present": True,
        "level_ptr": level_va,
        "subsystem_round_index": round_index,
        "diff_mult_bits": diff_mult_bits,
        "free_source": free_source,
        "initial_cache_epoch": initial_cache_epoch,
        "initial_cached_max": initial_cached_max,
        "price_bits": price_bits,
        "steps": [
            {"current_epoch": epoch, "change_count_arg": count}
            for epoch, count in steps
        ],
    }
    native_steps = emu.emu_reroll_sequence(scenario)
    if len(native_steps) != len(steps):
        raise RuntimeError(f"{seq_id}: native step count mismatch")
    effective_mult = model_diff_mult_bits(True, diff_mult_bits)
    base_resolved = native_steps[0]["observations"].get("reroll_base_return")
    if base_resolved is None:
        raise RuntimeError(f"{seq_id}: no base return in step 0")
    if free_source is not None:
        free_raw_expected = i32(int(free_source["a"]) + int(free_source["b"]))
    else:
        free_raw_expected = 0
    model_cache_epoch = i32(initial_cache_epoch)
    model_cache_max = i32(initial_cached_max)
    out_steps = []
    for i, (native_step, (epoch, count)) in enumerate(zip(native_steps, steps)):
        obs = native_step["observations"]
        if obs.get("reroll_base_return") != base_resolved:
            raise RuntimeError(f"{seq_id} step {i}: base changed")
        if free_source is not None:
            free_raw = obs.get("free_sum_raw")
            if free_raw != free_raw_expected:
                raise RuntimeError(
                    f"{seq_id} step {i}: free raw {free_raw} != "
                    f"{free_raw_expected}"
                )
        else:
            if obs.get("free_sum_raw") is not None:
                raise RuntimeError(f"{seq_id} step {i}: unexpected free call")
            free_raw = 0
        model_cost, model_post_epoch, model_post_max, info = model_reroll(
            base_cost=base_resolved,
            change_count_arg=count,
            cache_epoch=model_cache_epoch,
            current_epoch=epoch,
            cached_max=model_cache_max,
            free_raw=free_raw,
            price_bits=price_bits,
            mult_bits=effective_mult,
        )
        native_expected = {
            "cost": native_step["cost"],
            "cached_epoch": native_step["post_ctx"]["cached_epoch"],
            "cached_max": native_step["post_ctx"]["cached_max"],
        }
        model_expected = {
            "cost": model_cost,
            "cached_epoch": model_post_epoch,
            "cached_max": model_post_max,
        }
        if native_expected != model_expected:
            raise RuntimeError(
                f"{seq_id} step {i}: native {native_expected} != model "
                f"{model_expected}"
            )
        out_steps.append(
            {
                "step_index": i,
                "inputs": {
                    "base_cost": base_resolved,
                    "change_count": i32(count),
                    "cache_epoch": model_cache_epoch,
                    "current_epoch": i32(epoch),
                    "cached_max": model_cache_max,
                    "free_count": i32(free_raw),
                    "price_scale_f32_bits": hex32(price_bits),
                    "price_scale_value": json_float_from_f32_bits(price_bits),
                    "reroll_mult_f32_bits": hex32(effective_mult),
                    "reroll_mult_value": json_float_from_f32_bits(
                        effective_mult
                    ),
                },
                "expected": native_expected,
                "post_ctx": native_step["post_ctx"],
                "native_cache_path": info["path"],
                "delta_clamped": info["delta_clamped"],
                "free_clamped": info["free_clamped"],
                "effective_count": info["effective_count"],
                "observations": trim_obs(obs),
            }
        )
        model_cache_epoch = model_post_epoch
        model_cache_max = model_post_max
    return {
        "id": seq_id,
        "source": "synthetic",
        "kind": kind,
        "initial_cache": {
            "cache_epoch": i32(initial_cache_epoch),
            "cached_max": i32(initial_cached_max),
        },
        "inputs_fixed": {
            "base_cost": base_resolved,
            "free_count": i32(free_raw_expected),
            "price_scale_f32_bits": hex32(price_bits),
            "price_scale_value": json_float_from_f32_bits(price_bits),
            "reroll_mult_f32_bits": hex32(effective_mult),
            "reroll_mult_value": json_float_from_f32_bits(effective_mult),
        },
        "native_context": {
            "kind": kind,
            "level_synthetic": {
                "base_cost": synthetic_base,
                "round_count": len(synthetic_rows),
                "rows": synthetic_rows,
            },
            "round_index": i32(round_index),
            "diff_mult_uploaded_bits": hex32(diff_mult_bits),
            "free_source": free_source,
        },
        "steps": out_steps,
    }


def build_reroll_sequences(emu: NativeFamEmu) -> list[dict]:
    row13 = [mk_row(0, 0, 13, 0)]
    int_min = -2147483648
    int_max = 2147483647
    out = []
    out.append(
        _reroll_sequence_vector(
            emu,
            "reroll_cost/sequence/d1_no_writeback_repeated",
            kind="sequence_d1_repeated_no_writeback",
            synthetic_rows=row13,
            synthetic_base=13,
            round_index=0,
            diff_mult_bits=F32_ONE_BITS,
            price_bits=F32_ONE_BITS,
            free_source=None,
            initial_cache_epoch=1,
            initial_cached_max=0,
            steps=[(1, 2), (1, 4), (1, 4), (1, 0)],
        )
    )
    out.append(
        _reroll_sequence_vector(
            emu,
            "reroll_cost/sequence/downward_epoch_mixed",
            kind="sequence_downward_epoch_mixed",
            synthetic_rows=row13,
            synthetic_base=13,
            round_index=0,
            diff_mult_bits=F32_ONE_BITS,
            price_bits=F32_ONE_BITS,
            free_source=None,
            initial_cache_epoch=1,
            initial_cached_max=5,
            steps=[(1, 2), (1, 4), (1, 1), (1, 3), (2, 3), (2, 5)],
        )
    )
    out.append(
        _reroll_sequence_vector(
            emu,
            "reroll_cost/sequence/cache_overflow_intmin",
            kind="sequence_cache_overflow_intmin",
            synthetic_rows=row13,
            synthetic_base=13,
            round_index=0,
            diff_mult_bits=F32_ONE_BITS,
            price_bits=F32_ONE_BITS,
            free_source=None,
            initial_cache_epoch=1,
            initial_cached_max=int_min,
            steps=[(1, int_max), (1, 0), (2, 5), (2, 8)],
        )
    )
    out.append(
        _reroll_sequence_vector(
            emu,
            "reroll_cost/sequence/free_and_fractional_scaling",
            kind="sequence_free_fractional_scaling",
            synthetic_rows=row13,
            synthetic_base=13,
            round_index=0,
            diff_mult_bits=F32_ONE_HALF_BITS,
            price_bits=F32_075_BITS,
            free_source={"a": 1, "b": 1},
            initial_cache_epoch=1,
            initial_cached_max=0,
            steps=[(1, 4), (1, 6), (2, 3), (2, 6)],
        )
    )
    return out


def _rule_change_vector(
    emu: NativeFamEmu,
    levels: list[dict],
    vector_id: str,
    *,
    source: str,
    kind: str,
    subsystem_present: bool = True,
    fam_level_index: int = 0,
    table_level_kind: str = "none",
    table_level_index: int | None = None,
    table_level_synthetic: dict | None = None,
    current_level_kind: str = "none",
    current_level_index: int | None = None,
    current_level_synthetic: dict | None = None,
    current_level_round_index: int = 0,
    diff_mult_bits: int = F32_ONE_BITS,
    current_epoch: int = 1,
    rule_epoch: int = 1,
    change_count: int = 2,
    selected_item_ptr: int = ITEM_SELECTED,
    partner_ptr: int = 0,
    has_partner_byte: int = 0,
    cached_combo_cost: int = -1,
    price_bits: int = F32_ONE_BITS,
    single_lookup: int = -1,
    combo_lookup: int = -1,
    selector_cache_present: int = 0,
    selector_cache_qword: int = 0,
    selector_cache_get_result: int = 0,
    extra_native_context: dict | None = None,
) -> dict:
    table_level_ptr = 0
    synth_table_info = None
    table_context: dict = {"kind": table_level_kind}
    if table_level_kind == "cooked":
        assert table_level_index is not None
        table_level_ptr = level_va_for(levels, table_level_index)
        table_context.update(
            {"level_index": table_level_index, "emulated_va": hex64(table_level_ptr)}
        )
    elif table_level_kind == "synth":
        assert table_level_synthetic is not None
        rows = table_level_synthetic["rows"]
        base = table_level_synthetic["base_cost"]
        combo_count = table_level_synthetic.get("combo_count", 0)
        table_level_ptr, _ = build_synth_level(
            emu, 2, rows, base_cost=base, combo_count=combo_count
        )
        synth_table_info = {
            "emulated_va": hex64(table_level_ptr),
            "base_cost": base,
            "round_count": len(rows),
            "fam_skill_combos": combo_count,
            "rows": rows,
        }
        table_context.update(
            {"level_index": None, "emulated_va": hex64(table_level_ptr)}
        )
    elif table_level_kind == "none":
        table_level_ptr = 0
    else:
        raise KeyError(table_level_kind)

    current_level_ptr = 0
    synth_current_info = None
    current_context: dict = {"kind": current_level_kind}
    if not subsystem_present:
        # GetCurrentGameLevel is behind the subsystem getter; with no
        # subsystem the native code sees a NULL level and uses base 10.
        current_level_ptr = 0
        current_context = {
            "kind": "ignored_no_subsystem",
            "configured_kind": current_level_kind,
            "fallback_base": 10,
        }
        base_raw = 10
    elif current_level_kind == "cooked":
        assert current_level_index is not None
        lv = cooked_level_copy(levels, current_level_index)
        current_level_ptr = lv["_level_va"]
        base_raw = model_round_cost_base(
            len(lv["rounds"]),
            lv["rounds"],
            lv["base_cost"],
            i32(current_level_round_index) + 1,
        )
        current_context.update(
            {
                "level_index": current_level_index,
                "emulated_va": hex64(current_level_ptr),
                "round_index": i32(current_level_round_index),
                "round_arg": i32(i32(current_level_round_index) + 1),
                "base_cost_resolved_raw": i32(base_raw),
            }
        )
    elif current_level_kind == "synth":
        assert current_level_synthetic is not None
        rows = current_level_synthetic["rows"]
        base = current_level_synthetic["base_cost"]
        combo_count = current_level_synthetic.get("combo_count", 0)
        current_level_ptr, _ = build_synth_level(
            emu, 1, rows, base_cost=base, combo_count=combo_count
        )
        base_raw = model_round_cost_base(
            len(rows),
            rows,
            base,
            i32(current_level_round_index) + 1,
        )
        synth_current_info = {
            "emulated_va": hex64(current_level_ptr),
            "base_cost": base,
            "round_count": len(rows),
            "fam_skill_combos": combo_count,
            "rows": rows,
        }
        current_context.update(
            {
                "level_index": None,
                "emulated_va": hex64(current_level_ptr),
                "round_index": i32(current_level_round_index),
                "round_arg": i32(i32(current_level_round_index) + 1),
                "base_cost_resolved_raw": i32(base_raw),
            }
        )
    elif current_level_kind == "none":
        current_level_ptr = 0
        base_raw = 10
        current_context.update({"fallback_base": 10})
    else:
        raise KeyError(current_level_kind)

    effective_table_ptr = table_level_ptr if subsystem_present else 0
    table_has_combos = bool(
        subsystem_present
        and table_level_ptr != 0
        and emu.r32(table_level_ptr + 0x158) != 0
    )
    has_combo_or_partner = bool(
        (has_partner_byte & 0xFF) != 0 or partner_ptr != 0
    )
    reset = i32(rule_epoch) != i32(current_epoch)
    effective_change_count = 0 if reset else i32(change_count)
    effective_mult = model_diff_mult_bits(subsystem_present, diff_mult_bits)

    native, post, obs = emu.emu_rule_change_cost(
        subsystem_present=subsystem_present,
        fam_level_index=fam_level_index,
        table_level_ptr=table_level_ptr,
        current_level_ptr=current_level_ptr,
        subsystem_round_index=current_level_round_index,
        diff_mult_bits=diff_mult_bits,
        current_epoch=current_epoch,
        rule_epoch=rule_epoch,
        change_count=change_count,
        selected_item_ptr=selected_item_ptr,
        partner_ptr=partner_ptr,
        has_partner_byte=has_partner_byte,
        cached_combo_cost=cached_combo_cost,
        price_bits=price_bits,
        single_cost_lookup=single_lookup,
        combo_cost_lookup=combo_lookup,
        selector_cache_present=selector_cache_present,
        selector_cache_qword=selector_cache_qword,
        selector_cache_get_result=selector_cache_get_result,
    )
    model_result, info = model_rule_change(
        has_combo_or_partner=has_combo_or_partner,
        cached_combo_cost=cached_combo_cost,
        level_has_combos=table_has_combos,
        combo_lookup=combo_lookup,
        single_lookup=single_lookup,
        change_count_after_reset=effective_change_count,
        base_raw=base_raw,
        price_bits=price_bits,
        mult_bits=effective_mult,
    )
    if native != model_result:
        raise RuntimeError(
            f"{vector_id}: native={native} model={model_result} "
            f"info={info} post={post} obs={obs}"
        )
    generic = info["branch"].endswith("_fallback_generic")
    # Validate resolver/lookup call observations against the native branches.
    if subsystem_present:
        if len(obs["fam_table_level_index_calls"]) != 1:
            raise RuntimeError(f"{vector_id}: fam table index call count")
        idx_call = obs["fam_table_level_index_calls"][0]
        if (
            idx_call["arg"] != hex64(SUBSYSTEM_PTR)
            or idx_call["ret"] != i32(fam_level_index)
        ):
            raise RuntimeError(f"{vector_id}: fam table index call {idx_call}")
        if len(obs["table_level_resolver_calls"]) != 1:
            raise RuntimeError(f"{vector_id}: table level resolver call count")
        res_call = obs["table_level_resolver_calls"][0]
        if (
            res_call["subsystem"] != hex64(SUBSYSTEM_PTR)
            or res_call["index"] != i32(fam_level_index)
            or res_call["ret"] != hex64(effective_table_ptr)
        ):
            raise RuntimeError(f"{vector_id}: table resolver call {res_call}")
        if obs.get("difficulty_getter_calls") != 1:
            raise RuntimeError(f"{vector_id}: difficulty getter count")
    else:
        if obs["fam_table_level_index_calls"] or obs["table_level_resolver_calls"]:
            raise RuntimeError(f"{vector_id}: table resolver called without sub")
        if obs.get("difficulty_getter_calls") not in (None, 0):
            raise RuntimeError(f"{vector_id}: difficulty called without sub")
    if has_combo_or_partner and table_has_combos:
        if i32(cached_combo_cost) == -1:
            if len(obs["combo_cost_lookup_calls"]) != 1:
                raise RuntimeError(f"{vector_id}: expected one combo lookup")
            call = obs["combo_cost_lookup_calls"][0]
            if (
                call["level"] != hex64(table_level_ptr)
                or call["selected"] != hex64(selected_item_ptr)
                or call["partner"] != hex64(partner_ptr)
                or call["ret"] != i32(combo_lookup)
            ):
                raise RuntimeError(f"{vector_id}: combo lookup args/ret {call}")
        else:
            if obs["combo_cost_lookup_calls"]:
                raise RuntimeError(f"{vector_id}: cached combo unexpectedly looked up")
        if obs["single_cost_lookup_calls"]:
            raise RuntimeError(f"{vector_id}: single lookup in combo branch")
    else:
        if len(obs["single_cost_lookup_calls"]) != 1:
            raise RuntimeError(f"{vector_id}: expected one single lookup")
        call = obs["single_cost_lookup_calls"][0]
        if (
            call["level"] != hex64(effective_table_ptr)
            or call["selected"] != hex64(selected_item_ptr)
            or call["ret"] != i32(single_lookup)
        ):
            raise RuntimeError(f"{vector_id}: single lookup args/ret {call}")
        if obs["combo_cost_lookup_calls"]:
            raise RuntimeError(f"{vector_id}: combo lookup in non-combo branch")
    # Base return observation in generic path.
    if generic:
        if current_level_ptr != 0:
            if obs.get("rule_base_return_raw") != i32(base_raw):
                raise RuntimeError(
                    f"{vector_id}: rule base return "
                    f"{obs.get('rule_base_return_raw')} != {i32(base_raw)}"
                )
            if len(obs["round_cost_base_calls"]) != 1:
                raise RuntimeError(f"{vector_id}: round cost base call count")
            rb_call = obs["round_cost_base_calls"][0]
            expected_arg = i32(i32(current_level_round_index) + 1)
            if (
                rb_call["level"] != hex64(current_level_ptr)
                or rb_call["round_arg"] != expected_arg
            ):
                raise RuntimeError(
                    f"{vector_id}: round base call {rb_call} arg {expected_arg}"
                )
            if (
                not obs["current_level_getter_calls"]
                or obs["current_level_getter_calls"][-1]["arg"]
                != hex64(SUBSYSTEM_PTR)
                or obs["current_level_getter_calls"][-1]["ret"]
                != hex64(current_level_ptr)
            ):
                raise RuntimeError(f"{vector_id}: current level getter")
        else:
            if obs.get("rule_base_return_raw") is not None:
                raise RuntimeError(f"{vector_id}: unexpected base return")
            if obs["round_cost_base_calls"]:
                raise RuntimeError(f"{vector_id}: unexpected base call")
    else:
        if obs.get("rule_base_return_raw") is not None:
            raise RuntimeError(f"{vector_id}: base return on direct branch")
        if obs["round_cost_base_calls"]:
            raise RuntimeError(f"{vector_id}: base call on direct branch")
        if obs["current_level_getter_calls"]:
            raise RuntimeError(f"{vector_id}: level getter on direct branch")
    # Selector cache path and epoch-reset post-state evidence.
    if generic:
        if selector_cache_present:
            if len(obs["selector_cache_get_calls"]) != 1:
                raise RuntimeError(f"{vector_id}: selector cache get count")
            get_call = obs["selector_cache_get_calls"][0]
            if (
                get_call["arg"] != hex64(CTX_PTR + CTX_SELECTOR_CACHE)
                or get_call["ret"] != hex64(selector_cache_get_result)
            ):
                raise RuntimeError(f"{vector_id}: selector get call {get_call}")
            expect_set = selector_cache_get_result != selected_item_ptr
        else:
            if obs["selector_cache_get_calls"]:
                raise RuntimeError(f"{vector_id}: selector get called when absent")
            expect_set = True
        if expect_set:
            if len(obs["selector_cache_set_calls"]) != 1:
                raise RuntimeError(f"{vector_id}: selector set count")
            set_call = obs["selector_cache_set_calls"][0]
            if (
                set_call["cache"] != hex64(CTX_PTR + CTX_SELECTOR_CACHE)
                or set_call["selected"] != hex64(selected_item_ptr)
            ):
                raise RuntimeError(f"{vector_id}: selector set call {set_call}")
        else:
            if obs["selector_cache_set_calls"]:
                raise RuntimeError(f"{vector_id}: selector set unexpectedly called")
        if obs.get("addref_calls"):
            raise RuntimeError(f"{vector_id}: addref called")
    else:
        if obs["selector_cache_get_calls"] or obs["selector_cache_set_calls"]:
            raise RuntimeError(f"{vector_id}: selector cache call on direct branch")
        if obs.get("addref_calls"):
            raise RuntimeError(f"{vector_id}: addref called")
    if post["selector_cache_present"] != (
        1 if generic else (selector_cache_present & 0xFF)
    ):
        raise RuntimeError(
            f"{vector_id}: post selector cache present "
            f"{post['selector_cache_present']}"
        )
    if post["selector_cache_qword"] != hex64(selector_cache_qword):
        raise RuntimeError(f"{vector_id}: selector cache qword mutated")
    if reset:
        expected_post = {
            "rule_epoch": i32(current_epoch),
            "change_count": 0,
            "cleared_q1": "0x0000000000000000",
            "cleared_q2": "0x0000000000000000",
            "cleared_b1": 0,
            "cleared_d1": -1,
            "cleared_b2": 0,
            "cleared_d2": -1,
        }
        for key, val in expected_post.items():
            if post[key] != val:
                raise RuntimeError(
                    f"{vector_id}: reset post {key}={post[key]} expected {val}"
                )
    else:
        expected_post = {
            "rule_epoch": i32(rule_epoch),
            "change_count": i32(change_count),
            "cleared_q1": hex64(CLEARED_SENTINEL_QWORD),
            "cleared_q2": "0x8877665544332211",
            "cleared_b1": CLEARED_SENTINEL_BYTE,
            "cleared_d1": 0x13572468,
            "cleared_b2": 0x5A,
            "cleared_d2": 0x24681357,
        }
        for key, val in expected_post.items():
            if post[key] != val:
                raise RuntimeError(
                    f"{vector_id}: same-epoch post {key}={post[key]} "
                    f"expected {val}"
                )
    if (
        post["selected_item"] != hex64(selected_item_ptr)
        or post["partner_item"] != hex64(partner_ptr)
        or post["has_partner_byte"] != (has_partner_byte & 0xFF)
        or post["cached_combo_cost"] != i32(cached_combo_cost)
        or post["price_bits"] != hex32(price_bits)
        or post["current_epoch"] != i32(current_epoch)
    ):
        raise RuntimeError(f"{vector_id}: ctx fields changed unexpectedly")
    native_context = {
        "kind": kind,
        "subsystem_present": subsystem_present,
        "fam_level_index_stub": i32(fam_level_index),
        "table_level": table_context,
        "current_level": current_context,
        "table_level_has_combos": table_has_combos,
        "has_combo_or_partner": has_combo_or_partner,
        "has_partner_byte_input": has_partner_byte & 0xFF,
        "partner_ptr_input": hex64(partner_ptr),
        "selected_item_ptr_input": hex64(selected_item_ptr),
        "cached_combo_cost_input": i32(cached_combo_cost),
        "single_cost_lookup_stub_ret": i32(single_lookup),
        "combo_cost_lookup_stub_ret": i32(combo_lookup),
        "rule_epoch_input": i32(rule_epoch),
        "current_epoch_input": i32(current_epoch),
        "rule_epoch_reset": reset,
        "change_count_before_reset": i32(change_count),
        "change_count_effective_after_reset": i32(effective_change_count),
        "base_change_cost_resolved_raw": i32(base_raw),
        "difficulty_mult_uploaded_bits": hex32(diff_mult_bits),
        "effective_rule_mult_f32_bits": hex32(effective_mult),
        "selector_cache_inputs": {
            "present_byte": selector_cache_present & 0xFF,
            "qword": hex64(selector_cache_qword),
            "get_stub_result": hex64(selector_cache_get_result),
        },
        "branch_model": info,
    }
    if synth_table_info is not None:
        native_context["synthetic_table_level"] = synth_table_info
    if synth_current_info is not None:
        native_context["synthetic_current_level"] = synth_current_info
    if extra_native_context:
        native_context.update(extra_native_context)
    return {
        "id": vector_id,
        "source": source,
        "kind": kind,
        "inputs": {
            "has_combo_or_partner": has_combo_or_partner,
            "combo_cost_cached": i32(cached_combo_cost),
            "level_has_combos": table_has_combos,
            "combo_cost_lookup": i32(combo_lookup),
            "change_count": i32(effective_change_count),
            "base_change_cost": i32(base_raw),
            "price_scale_f32_bits": hex32(price_bits),
            "price_scale_value": json_float_from_f32_bits(price_bits),
            "fam_rule_change_mult_f32_bits": hex32(effective_mult),
            "fam_rule_change_mult_value": json_float_from_f32_bits(
                effective_mult
            ),
        },
        "single_cost_lookup_native_only": i32(single_lookup),
        "expected": native,
        "expected_hex": hex32(native),
        "post_ctx": post,
        "native_context": native_context,
        "observations": trim_obs(obs),
    }


def build_rule_change_vectors(
    emu: NativeFamEmu, levels: list[dict]
) -> list[dict]:
    out: list[dict] = []
    int_min = -2147483648
    int_max = 2147483647

    def add(vector_id: str, **kwargs) -> dict:
        vec = _rule_change_vector(emu, levels, vector_id, **kwargs)
        out.append(vec)
        return vec

    # ------------------------------------------------------------------
    # 111 cooked rounds: generic single-lookup-not-found fallback.
    # single_cost_lookup == -1 -> native generic count+1 * round base;
    # this is the shape expressible by FamRuleChangeCostInput.
    # ------------------------------------------------------------------
    for lv in levels:
        li = lv["level_index"]
        rows = lv["rounds"]
        for r in rows:
            ri = r["index"]
            add(
                f"rule_change_cost/cooked/L{li:02d}/R{ri:02d}/generic_single_minus1",
                source="cooked",
                kind="cooked_generic_single_lookup_minus1",
                fam_level_index=li - 1,
                table_level_kind="cooked",
                table_level_index=li,
                current_level_kind="cooked",
                current_level_index=li,
                current_level_round_index=ri,
                current_epoch=1,
                rule_epoch=1,
                change_count=2,
                cached_combo_cost=-1,
                single_lookup=-1,
                combo_lookup=-1,
                price_bits=F32_ONE_BITS,
                diff_mult_bits=F32_ONE_BITS,
                extra_native_context={
                    "level_index": li,
                    "round_index": ri,
                    "round_arg": ri + 1,
                },
            )

    # Cooked combo levels (L2-L4 have FamSkillCombos; L1/L5 do not).
    for li in (2, 3, 4):
        lv = levels[li - 1]
        if lv["fam_skill_combos"] == 0:
            raise RuntimeError(f"cooked L{li} unexpectedly has zero combos")
        rows = lv["rounds"]
        for ri in sorted({0, len(rows) - 1}):
            common = dict(
                source="cooked",
                fam_level_index=li - 1,
                table_level_kind="cooked",
                table_level_index=li,
                current_level_kind="cooked",
                current_level_index=li,
                current_level_round_index=ri,
                current_epoch=1,
                rule_epoch=1,
                price_bits=F32_ONE_BITS,
                diff_mult_bits=F32_ONE_BITS,
                extra_native_context={
                    "level_index": li,
                    "round_index": ri,
                    "round_arg": ri + 1,
                },
            )
            v = add(
                f"rule_change_cost/cooked/L{li:02d}/R{ri:02d}/combo_cached_37",
                kind="cooked_combo_cached_valid",
                change_count=2,
                has_partner_byte=1,
                partner_ptr=ITEM_PARTNER,
                cached_combo_cost=37,
                single_lookup=-1,
                combo_lookup=-1,
                **common,
            )
            if v["expected"] != 37:
                raise RuntimeError(f"unexpected combo cached cost {v['expected']}")
            v = add(
                f"rule_change_cost/cooked/L{li:02d}/R{ri:02d}/combo_lookup_41",
                kind="cooked_combo_lookup_valid",
                change_count=2,
                has_partner_byte=0,
                partner_ptr=ITEM_PARTNER,
                cached_combo_cost=-1,
                single_lookup=-1,
                combo_lookup=41,
                **common,
            )
            if v["expected"] != 41:
                raise RuntimeError(f"unexpected combo lookup cost {v['expected']}")
            add(
                f"rule_change_cost/cooked/L{li:02d}/R{ri:02d}/combo_lookup_minus1_fallback",
                kind="cooked_combo_lookup_minus1_fallback_generic",
                change_count=2,
                has_partner_byte=1,
                partner_ptr=0,
                cached_combo_cost=-1,
                single_lookup=-1,
                combo_lookup=-1,
                **common,
            )
            v = add(
                f"rule_change_cost/cooked/L{li:02d}/R{ri:02d}/combo_cached_neg5",
                kind="cooked_combo_cached_negative_clamped0",
                change_count=2,
                has_partner_byte=1,
                partner_ptr=0,
                cached_combo_cost=-5,
                single_lookup=-1,
                combo_lookup=-1,
                **common,
            )
            if v["expected"] != 0:
                raise RuntimeError(f"unexpected negative combo cost {v['expected']}")

    # Cooked levels without combos: combo/partner flag still routes to the
    # single lookup (which may return -1 -> generic or a valid direct cost).
    for li in (1, 5):
        lv = levels[li - 1]
        if lv["fam_skill_combos"] != 0:
            raise RuntimeError(f"cooked L{li} unexpectedly has combos")
        for ri in (0, len(lv["rounds"]) - 1):
            common = dict(
                source="cooked",
                fam_level_index=li - 1,
                table_level_kind="cooked",
                table_level_index=li,
                current_level_kind="cooked",
                current_level_index=li,
                current_level_round_index=ri,
                current_epoch=1,
                rule_epoch=1,
                change_count=2,
                price_bits=F32_ONE_BITS,
                diff_mult_bits=F32_ONE_BITS,
                extra_native_context={
                    "level_index": li,
                    "round_index": ri,
                    "round_arg": ri + 1,
                },
            )
            add(
                f"rule_change_cost/cooked/L{li:02d}/R{ri:02d}/no_combos_flag_on_single_minus1",
                kind="cooked_no_combos_single_lookup_minus1_generic",
                has_partner_byte=1,
                partner_ptr=0,
                cached_combo_cost=-1,
                single_lookup=-1,
                combo_lookup=-1,
                **common,
            )
            v = add(
                f"rule_change_cost/cooked/L{li:02d}/R{ri:02d}/no_combos_flag_on_single_12",
                kind="cooked_no_combos_single_lookup_valid",
                has_partner_byte=1,
                partner_ptr=0,
                cached_combo_cost=-1,
                single_lookup=12,
                combo_lookup=-1,
                **common,
            )
            if v["expected"] != 12:
                raise RuntimeError(f"unexpected single lookup cost {v['expected']}")

    # ------------------------------------------------------------------
    # Synthetic helper defaults: table level has combos; current level
    # resolves round-0 base cost 17 (row override 0, level base 17).
    # ------------------------------------------------------------------
    def synth_table(combo_count: int = 1) -> dict:
        return {
            "rows": [mk_row(0, 0, 30, 0)],
            "base_cost": 25,
            "combo_count": combo_count,
        }

    def synth_current(
        rows: list[dict] | None = None, base_cost: int = 17
    ) -> dict:
        if rows is None:
            rows = [mk_row(0, 0, 5, 0)]
        return {"rows": rows, "base_cost": base_cost, "combo_count": 0}

    def add_synth(
        vector_id: str,
        *,
        kind: str,
        table_level_kind: str = "none",
        table_level_synthetic: dict | None = None,
        current_level_kind: str = "synth",
        current_level_synthetic: dict | None = None,
        current_level_round_index: int = 0,
        source: str = "synthetic",
        **kwargs,
    ) -> dict:
        if current_level_kind == "synth" and current_level_synthetic is None:
            current_level_synthetic = synth_current()
        if (
            table_level_kind == "synth"
            and table_level_synthetic is None
        ):
            table_level_synthetic = synth_table(1)
        return add(
            vector_id,
            source=source,
            kind=kind,
            table_level_kind=table_level_kind,
            table_level_synthetic=table_level_synthetic,
            current_level_kind=current_level_kind,
            current_level_synthetic=current_level_synthetic,
            current_level_round_index=current_level_round_index,
            **kwargs,
        )

    # ------------------------------------------------------------------
    # Synthetic combo branch (table has combos, has_combo_or_partner true).
    # ------------------------------------------------------------------
    tbl_combo = synth_table(1)
    combo_common = dict(
        table_level_kind="synth",
        table_level_synthetic=tbl_combo,
        has_partner_byte=1,
        partner_ptr=0,
        cached_combo_cost=-1,
        single_lookup=-1,
        combo_lookup=-1,
        price_bits=F32_ONE_BITS,
        diff_mult_bits=F32_ONE_BITS,
        current_epoch=1,
        rule_epoch=1,
        change_count=2,
    )

    def add_combo(vector_id: str, kind: str, **overrides) -> dict:
        kw = dict(combo_common)
        kw.update(overrides)
        return add_synth(vector_id, kind=kind, **kw)

    v = add_combo(
        "rule_change_cost/synth/combo/cached_37",
        "combo_cached_valid",
        cached_combo_cost=37,
    )
    assert v["expected"] == 37
    v = add_combo(
        "rule_change_cost/synth/combo/cached_0",
        "combo_cached_zero",
        cached_combo_cost=0,
    )
    assert v["expected"] == 0
    v = add_combo(
        "rule_change_cost/synth/combo/cached_neg2_direct_clamp0",
        "combo_cached_negative_not_minus1_clamped0",
        cached_combo_cost=-2,
    )
    assert v["expected"] == 0
    v = add_combo(
        "rule_change_cost/synth/combo/cached_intmax_mult2_cap",
        "combo_cached_intmax_cap",
        cached_combo_cost=int_max,
        diff_mult_bits=F32_TWO_BITS,
    )
    assert v["expected"] == int_max
    v = add_combo(
        "rule_change_cost/synth/combo/cached_intmin_direct_clamp0",
        "combo_cached_intmin_clamped0",
        cached_combo_cost=int_min,
    )
    assert v["expected"] == 0
    v = add_combo(
        "rule_change_cost/synth/combo/lookup_0_byte_trigger",
        "combo_lookup_valid_zero_byte_trigger",
        cached_combo_cost=-1,
        combo_lookup=0,
        has_partner_byte=1,
        partner_ptr=0,
    )
    assert v["expected"] == 0
    v = add_combo(
        "rule_change_cost/synth/combo/lookup_41_partner_ptr_trigger",
        "combo_lookup_valid_41_partner_ptr_trigger",
        cached_combo_cost=-1,
        combo_lookup=41,
        has_partner_byte=0,
        partner_ptr=ITEM_PARTNER,
    )
    assert v["expected"] == 41
    v = add_combo(
        "rule_change_cost/synth/combo/lookup_neg2_direct_clamp0",
        "combo_lookup_negative_not_minus1_clamped0",
        cached_combo_cost=-1,
        combo_lookup=-2,
    )
    assert v["expected"] == 0
    v = add_combo(
        "rule_change_cost/synth/combo/lookup_minus1_fallback_generic",
        "combo_lookup_minus1_fallback_generic",
        cached_combo_cost=-1,
        combo_lookup=-1,
    )
    assert v["expected"] == 51
    v = add_combo(
        "rule_change_cost/synth/combo/lookup_minus1_fallback_price0.75_mult1.5",
        "combo_lookup_minus1_fallback_generic_scaled",
        cached_combo_cost=-1,
        combo_lookup=-1,
        has_partner_byte=0,
        partner_ptr=ITEM_PARTNER,
        change_count=4,
        price_bits=F32_075_BITS,
        diff_mult_bits=F32_ONE_HALF_BITS,
    )
    assert v["expected"] == 95, v["expected"]
    v = add_combo(
        "rule_change_cost/synth/combo/lookup_minus1_fallback_change_intmax",
        "combo_lookup_minus1_fallback_generic_count_wrap",
        cached_combo_cost=-1,
        combo_lookup=-1,
        change_count=int_max,
    )
    assert v["expected"] == 0
    v = add_combo(
        "rule_change_cost/synth/combo/lookup_minus1_fallback_epoch_reset",
        "combo_lookup_minus1_fallback_generic_epoch_reset",
        cached_combo_cost=-1,
        combo_lookup=-1,
        change_count=5,
        rule_epoch=1,
        current_epoch=2,
    )
    assert v["expected"] == 17
    v = add_combo(
        "rule_change_cost/synth/combo/cached_37_change_intmax_ignored",
        "combo_cached_ignores_change_count_intmax",
        cached_combo_cost=37,
        change_count=int_max,
    )
    assert v["expected"] == 37
    v = add_combo(
        "rule_change_cost/synth/combo/cached_37_change_neg100_ignored",
        "combo_cached_ignores_change_count_neg",
        cached_combo_cost=37,
        change_count=-100,
    )
    assert v["expected"] == 37
    v = add_combo(
        "rule_change_cost/synth/combo/cached_37_epoch_reset_preserves_cached_combo",
        "combo_cached_epoch_reset",
        cached_combo_cost=37,
        change_count=5,
        rule_epoch=1,
        current_epoch=2,
    )
    assert v["expected"] == 37
    assert v["post_ctx"]["cached_combo_cost"] == 37
    v = add_combo(
        "rule_change_cost/synth/combo/cached_37_current_level_null",
        "combo_cached_current_level_null",
        cached_combo_cost=37,
        current_level_kind="none",
    )
    assert v["expected"] == 37
    v = add_combo(
        "rule_change_cost/synth/combo/cached_37_price0.75_mult1.5",
        "combo_cached_scaled",
        cached_combo_cost=37,
        price_bits=F32_075_BITS,
        diff_mult_bits=F32_ONE_HALF_BITS,
    )
    assert v["expected"] == 41, v["expected"]
    v = add_combo(
        "rule_change_cost/synth/combo/cached_37_price_neg1_mult1.5",
        "combo_cached_price_fallback",
        cached_combo_cost=37,
        price_bits=F32_NEG_ONE_BITS,
        diff_mult_bits=F32_ONE_HALF_BITS,
    )
    assert v["expected"] == 55
    v = add_combo(
        "rule_change_cost/synth/combo/cached_37_price_nan_mult0.5",
        "combo_cached_price_nan_fallback",
        cached_combo_cost=37,
        price_bits=F32_NAN_BITS,
        diff_mult_bits=F32_HALF_BITS,
    )
    assert v["expected"] == 18
    v = add_combo(
        "rule_change_cost/synth/combo/cached_37_mult0",
        "combo_cached_mult_zero",
        cached_combo_cost=37,
        diff_mult_bits=0x00000000,
    )
    assert v["expected"] == 0
    v = add_combo(
        "rule_change_cost/synth/combo/cached_37_mult_neg2_fallback",
        "combo_cached_mult_negative_fallback",
        cached_combo_cost=37,
        diff_mult_bits=0xC0000000,
    )
    assert v["expected"] == 37
    v = add_combo(
        "rule_change_cost/synth/combo/cached_37_mult_nan_fallback",
        "combo_cached_mult_nan_fallback",
        cached_combo_cost=37,
        diff_mult_bits=F32_NAN_BITS,
    )
    assert v["expected"] == 37
    v = add_combo(
        "rule_change_cost/synth/combo/cached_37_mult_posinf_fallback",
        "combo_cached_mult_inf_fallback",
        cached_combo_cost=37,
        diff_mult_bits=F32_POS_INF_BITS,
    )
    assert v["expected"] == 37
    v = add_combo(
        "rule_change_cost/synth/combo/cached_37_price2_mult2",
        "combo_cached_price2_mult2",
        cached_combo_cost=37,
        price_bits=F32_TWO_BITS,
        diff_mult_bits=F32_TWO_BITS,
    )
    assert v["expected"] == 148
    v = add_combo(
        "rule_change_cost/synth/combo/lookup_12_fam_index_99",
        "combo_lookup_fam_table_index_99",
        fam_level_index=99,
        cached_combo_cost=-1,
        combo_lookup=12,
    )
    assert v["expected"] == 12
    v = add_combo(
        "rule_change_cost/synth/combo/lookup_41_change_intmin_ignored",
        "combo_lookup_ignores_change_count_intmin",
        cached_combo_cost=-1,
        combo_lookup=41,
        change_count=int_min,
    )
    assert v["expected"] == 41
    # Table has combos but the combo/partner trigger is false -> single path.
    v = add_combo(
        "rule_change_cost/synth/table_has_combos_flag_off_single_minus1",
        "table_has_combos_trigger_false_single_minus1_generic",
        has_partner_byte=0,
        partner_ptr=0,
        cached_combo_cost=-1,
        combo_lookup=-1,
        single_lookup=-1,
    )
    assert v["expected"] == 51
    v = add_combo(
        "rule_change_cost/synth/table_has_combos_flag_off_single_7",
        "table_has_combos_trigger_false_single_lookup_valid",
        has_partner_byte=0,
        partner_ptr=0,
        cached_combo_cost=-1,
        combo_lookup=-1,
        single_lookup=7,
    )
    assert v["expected"] == 7
    # Table has no combos, flag on, single lookup -1 -> generic (C++ parity)
    v = add_synth(
        "rule_change_cost/synth/table_no_combos_flag_on_single_minus1",
        kind="table_no_combos_flag_on_single_minus1_generic",
        table_level_kind="synth",
        table_level_synthetic=synth_table(0),
        has_partner_byte=1,
        cached_combo_cost=37,
        combo_lookup=37,
        single_lookup=-1,
    )
    assert v["expected"] == 51
    # Table none with flag on -> single lookup called with NULL level; -1 ->
    # generic, 23 -> direct single cost.
    v = add_synth(
        "rule_change_cost/synth/table_null_flag_on_single_minus1",
        kind="table_null_flag_on_single_minus1_generic",
        table_level_kind="none",
        has_partner_byte=1,
        partner_ptr=0,
        cached_combo_cost=37,
        single_lookup=-1,
    )
    assert v["expected"] == 51
    v = add_synth(
        "rule_change_cost/synth/table_null_flag_on_single_23",
        kind="table_null_flag_on_single_lookup_valid",
        table_level_kind="none",
        has_partner_byte=1,
        partner_ptr=0,
        cached_combo_cost=37,
        single_lookup=23,
    )
    assert v["expected"] == 23

    # ------------------------------------------------------------------
    # Synthetic single-lookup path (no combo trigger).
    # ------------------------------------------------------------------
    def add_single(vector_id: str, kind: str, **overrides) -> dict:
        kw = dict(
            table_level_kind="none",
            has_partner_byte=0,
            partner_ptr=0,
            cached_combo_cost=-1,
            combo_lookup=-1,
            single_lookup=-1,
            price_bits=F32_ONE_BITS,
            diff_mult_bits=F32_ONE_BITS,
            current_epoch=1,
            rule_epoch=1,
            change_count=2,
        )
        kw.update(overrides)
        return add_synth(vector_id, kind=kind, **kw)

    single_cases = [
        ("zero", 0, "1.0", F32_ONE_BITS, "1.0", F32_ONE_BITS, 0),
        ("seven", 7, "1.0", F32_ONE_BITS, "1.0", F32_ONE_BITS, 7),
        (
            "seven_price0.75_mult1.5",
            7,
            "0.75",
            F32_075_BITS,
            "1.5",
            F32_ONE_HALF_BITS,
            7,
        ),
        ("neg2_clamped0", -2, "1.0", F32_ONE_BITS, "1.0", F32_ONE_BITS, 0),
        (
            "intmax",
            int_max,
            "1.0",
            F32_ONE_BITS,
            "1.0",
            F32_ONE_BITS,
            int_max,
        ),
        ("intmin_clamped0", int_min, "1.0", F32_ONE_BITS, "1.0", F32_ONE_BITS, 0),
        (
            "seven_mult_neg2_fallback",
            7,
            "1.0",
            F32_ONE_BITS,
            "-2.0",
            0xC0000000,
            7,
        ),
    ]
    for name, single, p_name, p_bits, m_name, m_bits, expected in single_cases:
        v = add_single(
            f"rule_change_cost/synth/single/{name}",
            "single_lookup_direct",
            single_lookup=single,
            price_bits=p_bits,
            diff_mult_bits=m_bits,
        )
        if v["expected"] != expected:
            raise RuntimeError(
                f"single {name}: expected {expected}, got {v['expected']}"
            )
    # single lookup -1 falls through generic; C++ generic can express it.
    v = add_single(
        "rule_change_cost/synth/single/minus1_generic_scaled",
        "single_lookup_minus1_fallback_generic",
        single_lookup=-1,
        price_bits=F32_075_BITS,
        diff_mult_bits=F32_ONE_HALF_BITS,
    )
    assert v["expected"] == 57, v["expected"]
    # Nonzero table pointer without combos: single lookup receives table ptr.
    v = add_single(
        "rule_change_cost/synth/single/table_no_combos_ptr_passed",
        "single_lookup_table_without_combos_ptr_passed",
        table_level_kind="synth",
        table_level_synthetic=synth_table(0),
        single_lookup=7,
    )
    assert v["expected"] == 7

    # ------------------------------------------------------------------
    # Synthetic generic base resolution / overflow / cap edges.
    # ------------------------------------------------------------------
    def add_generic(vector_id: str, kind: str, **overrides) -> dict:
        kw = dict(
            table_level_kind="none",
            current_level_kind="synth",
            current_level_synthetic=synth_current(),
            current_level_round_index=0,
            has_partner_byte=0,
            partner_ptr=0,
            cached_combo_cost=-1,
            combo_lookup=-1,
            single_lookup=-1,
            price_bits=F32_ONE_BITS,
            diff_mult_bits=F32_ONE_BITS,
            current_epoch=1,
            rule_epoch=1,
            change_count=2,
        )
        kw.update(overrides)
        return add_synth(vector_id, kind=kind, **kw)

    generic_cases = [
        ("base17_count2", synth_current(), 2, 51),
        ("base17_count0", synth_current(), 0, 17),
        ("base17_count_neg1", synth_current(), -1, 0),
        ("base17_count_intmax_wrap", synth_current(), int_max, 0),
        ("base17_count_intmin", synth_current(), int_min, 0),
        ("base17_count_intmax_minus1_cap", synth_current(), int_max - 1, int_max),
        (
            "base_neg7_override0_clamped0",
            synth_current([mk_row(0, 0, 5, 0)], base_cost=-7),
            2,
            0,
        ),
        ("base0_override0", synth_current([mk_row(0, 0, 5, 0)], base_cost=0), 2, 0),
        (
            "base_intmin_clamped0",
            synth_current([mk_row(0, 0, 5, 0)], base_cost=int_min),
            2,
            0,
        ),
        (
            "base_intmax_count2_cap",
            synth_current([mk_row(0, 0, 5, 0)], base_cost=int_max),
            2,
            int_max,
        ),
        (
            "override25_base12",
            synth_current([mk_row(0, 0, 5, 25)], base_cost=12),
            2,
            75,
        ),
        (
            "override_neg4_fallback_base12",
            synth_current([mk_row(0, 0, 5, -4)], base_cost=12),
            2,
            36,
        ),
        (
            "empty_level_base77",
            synth_current([], base_cost=77),
            2,
            231,
        ),
        (
            "empty_level_base_neg9",
            synth_current([], base_cost=-9),
            2,
            0,
        ),
    ]
    for name, current, count, expected in generic_cases:
        v = add_generic(
            f"rule_change_cost/synth/generic/{name}",
            "generic_base_or_count_edge",
            current_level_synthetic=current,
            change_count=count,
        )
        if v["expected"] != expected:
            raise RuntimeError(
                f"generic {name}: expected {expected}, got {v['expected']}"
            )

    # Round arg clamp through current_level_round_index + 1.
    clamp_rows = [
        mk_row(1, 1, 11, 0),
        mk_row(2, 2, 22, 7),
        mk_row(3, 3, 33, -4),
        mk_row(4, 4, 44, 0),
        mk_row(5, 5, 55, 0),
        mk_row(6, 6, 66, 9),
    ]
    clamp_current = synth_current(clamp_rows, base_cost=50)
    for ridx, expected in [
        (-1, 150),
        (0, 150),
        (1, 21),
        (5, 27),
        (500, 27),
        (int_max, 27),
        (-5, 150),
    ]:
        v = add_generic(
            f"rule_change_cost/synth/generic/round_index_{ridx}",
            "generic_round_arg_clamp",
            current_level_synthetic=clamp_current,
            current_level_round_index=ridx,
            change_count=2,
        )
        if v["expected"] != expected:
            raise RuntimeError(
                f"round clamp {ridx}: expected {expected}, got {v['expected']}"
            )

    # Epoch reset / same-epoch sentinel edges.
    epoch_cases = [
        ("reset_rule1_cur2_count5", 1, 2, 5, 17),
        ("reset_rule1_cur2_count_neg5", 1, 2, -5, 17),
        ("reset_rule1_cur2_count_intmax", 1, 2, int_max, 17),
        ("reset_rule_neg2_cur_neg1_count5", -2, -1, 5, 17),
        ("reset_rule_intmax_cur_intmin", int_max, int_min, 5, 17),
        ("same_epoch_neg1_count5_sentinels", -1, -1, 5, 102),
        ("same_epoch_0_count0_sentinels", 0, 0, 0, 17),
        ("same_epoch_1_count_intmax_wrap", 1, 1, int_max, 0),
        (
            "same_epoch_1_count_intmax_minus1_cap",
            1,
            1,
            int_max - 1,
            int_max,
        ),
    ]
    for name, rule_epoch, cur_epoch, count, expected in epoch_cases:
        v = add_generic(
            f"rule_change_cost/synth/generic/{name}",
            "generic_epoch_reset_or_same_epoch",
            rule_epoch=rule_epoch,
            current_epoch=cur_epoch,
            change_count=count,
        )
        if v["expected"] != expected:
            raise RuntimeError(
                f"epoch {name}: expected {expected}, got {v['expected']}"
            )

    # Missing subsystem / missing levels.
    v = add_generic(
        "rule_change_cost/synth/fallback/missing_subsystem_generic",
        "missing_subsystem_generic_base10_diff1_fallback",
        subsystem_present=False,
        current_level_kind="cooked",
        current_level_index=1,
        current_level_synthetic=None,
        current_level_round_index=0,
        has_partner_byte=1,
        partner_ptr=0,
        combo_lookup=37,
        single_lookup=-1,
        change_count=2,
        price_bits=F32_075_BITS,
        diff_mult_bits=F32_TWO_POINT_FIVE_BITS,
    )
    assert v["expected"] == 22, v["expected"]
    assert v["inputs"]["fam_rule_change_mult_f32_bits"] == hex32(F32_ONE_BITS)
    v = add_generic(
        "rule_change_cost/synth/fallback/missing_subsystem_single_8",
        "missing_subsystem_single_lookup_direct",
        subsystem_present=False,
        current_level_kind="none",
        current_level_synthetic=None,
        has_partner_byte=1,
        partner_ptr=0,
        single_lookup=8,
        change_count=2,
        price_bits=F32_075_BITS,
        diff_mult_bits=F32_TWO_POINT_FIVE_BITS,
    )
    assert v["expected"] == 6, v["expected"]
    v = add_generic(
        "rule_change_cost/synth/fallback/missing_subsystem_defaults_price1_mult1",
        "missing_subsystem_generic_defaults",
        subsystem_present=False,
        current_level_kind="none",
        current_level_synthetic=None,
    )
    assert v["expected"] == 30
    v = add_generic(
        "rule_change_cost/synth/fallback/subsystem_present_level_null_generic",
        "subsystem_level_null_generic_base10",
        current_level_kind="none",
        current_level_synthetic=None,
    )
    assert v["expected"] == 30

    # ------------------------------------------------------------------
    # Synthetic price/multiplier matrix on generic (base17, count2 ->51).
    # ------------------------------------------------------------------
    generic_scale_cases = [
        ("price0.75_mult1.5", F32_075_BITS, F32_ONE_HALF_BITS, 57),
        ("price0_mult1.5", 0x00000000, F32_ONE_HALF_BITS, 0),
        ("price_neg1_mult1.5_fallback", F32_NEG_ONE_BITS, F32_ONE_HALF_BITS, 76),
        ("price_nan_mult1.5_fallback", F32_NAN_BITS, F32_ONE_HALF_BITS, 76),
        ("price_posinf_mult1.5_fallback", F32_POS_INF_BITS, F32_ONE_HALF_BITS, 76),
        ("price1_mult0", F32_ONE_BITS, 0x00000000, 0),
        ("price1_mult_neg1.5_fallback", F32_ONE_BITS, 0xBFC00000, 51),
        ("price1_mult_nan_fallback", F32_ONE_BITS, F32_NAN_BITS, 51),
        ("price1_mult_posinf_fallback", F32_ONE_BITS, F32_POS_INF_BITS, 51),
        ("price1_mult2.5", F32_ONE_BITS, F32_TWO_POINT_FIVE_BITS, 127),
        ("price0.5_mult2.5", F32_HALF_BITS, F32_TWO_POINT_FIVE_BITS, 63),
        ("price0.75_mult0", F32_075_BITS, 0x00000000, 0),
    ]
    for name, p_bits, m_bits, expected in generic_scale_cases:
        v = add_generic(
            f"rule_change_cost/synth/generic/scale/{name}",
            "generic_price_mult_category",
            price_bits=p_bits,
            diff_mult_bits=m_bits,
        )
        if v["expected"] != expected:
            raise RuntimeError(
                f"generic scale {name}: expected {expected}, got {v['expected']}"
            )

    # ------------------------------------------------------------------
    # Selector cache paths in the generic branch.
    # ------------------------------------------------------------------
    v = add_generic(
        "rule_change_cost/synth/selector/absent_present0_qword0",
        "generic_selector_cache_absent_sets",
        selector_cache_present=0,
        selector_cache_qword=0,
        selector_cache_get_result=0,
    )
    assert v["expected"] == 51
    v = add_generic(
        "rule_change_cost/synth/selector/present_miss_sets",
        "generic_selector_cache_present_miss_sets",
        selector_cache_present=1,
        selector_cache_qword=0x1122334455667788,
        selector_cache_get_result=0,
    )
    assert v["expected"] == 51
    v = add_generic(
        "rule_change_cost/synth/selector/present_hit_no_set",
        "generic_selector_cache_present_hit_no_set",
        selector_cache_present=1,
        selector_cache_qword=0x1122334455667788,
        selector_cache_get_result=ITEM_SELECTED,
    )
    assert v["expected"] == 51
    v = add_generic(
        "rule_change_cost/synth/selector/present_other_miss_sets",
        "generic_selector_cache_present_other_miss_sets",
        selector_cache_present=1,
        selector_cache_qword=0x1122334455667788,
        selector_cache_get_result=ITEM_OTHER,
    )
    assert v["expected"] == 51
    v = add_generic(
        "rule_change_cost/synth/selector/absent_ignores_get_result",
        "generic_selector_cache_absent_ignores_get_result",
        selector_cache_present=0,
        selector_cache_qword=0,
        selector_cache_get_result=ITEM_SELECTED,
    )
    assert v["expected"] == 51
    v = add_generic(
        "rule_change_cost/synth/selector/present_selected_null_get0_hit",
        "generic_selector_cache_zero_selected_hit_no_set",
        selected_item_ptr=0,
        selector_cache_present=1,
        selector_cache_qword=0,
        selector_cache_get_result=0,
    )
    assert v["expected"] == 51
    v = add_generic(
        "rule_change_cost/synth/selector/present_deadbeef_miss_sets",
        "generic_selector_cache_present_miss_sets_second",
        selector_cache_present=1,
        selector_cache_qword=0xDEADBEEFCAFEBABE,
        selector_cache_get_result=0x123456789ABCDEF0,
    )
    assert v["expected"] == 51
    return out


def build_known_divergences() -> list[dict]:
    return [
        {
            "id": "reroll_int32_delta_wrap",
            "summary": "Same-epoch count>=cached_max with a count-"
            "cached_max difference that overflows int32: native subtracts "
            "in 32-bit (e.g. count=INT_MAX, cached_max=INT_MIN -> -1 -> "
            "clamped 0, cost 0); C++ subtracts in int64 and scales the huge "
            "positive difference (capped cost) while returning the unchanged "
            "cached_max (owner D1 fix present at 4f5336df).",
            "native": "0x144df0c8a sub ebx,eax (32-bit); subsequent cmovs "
            "clamps negative wrapped delta to 0.",
            "cpp": "int64 count/cached_max arithmetic in fam_reroll_cost.",
        },
        {
            "id": "rule_single_cost_lookup_missing_from_cpp_api",
            "summary": "GetFamRuleChangeCost non-combo path always calls "
            "0x144df0840 GetSingleChangeCost(tableLevel,selected) and uses "
            "any result != -1 as a direct cost (negative values clamp to 0); "
            "C++ FamRuleChangeCostInput has no single_cost_lookup field and "
            "always computes the generic base*(change_count+1) formula.",
            "native": "0x144df14cc call 0x144df0840; 0x144df1502 cmp esi,-1; "
            "0x144df151e..0x144df1533 CostScaler(max(esi,0), price, mult).",
            "cpp": "FamRuleChangeCostInput fields stop at combo_cost_lookup; "
            "non-combo branch unconditionally uses base_change_cost and "
            "change_count.",
        },
        {
            "id": "rule_combo_lookup_minus1_falls_back_generic",
            "summary": "Combo branch with cached_combo_cost==-1 and combo "
            "lookup result==-1 falls through to the generic base*"
            "(change_count+1) path in native; C++ treats combo_cost_lookup="
            "-1 as cost 0 (max(-1,0)) and returns scaler(0)=0.",
            "native": "0x144df14c5 call 0x144df0940; 0x144df1502 cmp esi,-1; "
            "je 0x144df153c generic branch.",
            "cpp": "fam_rule_change_cost::if (has_combo_or_partner && "
            "level_has_combos) returns fam_cost_scaler(max(cost,0),...) "
            "without the -1 fallback.",
        },
        {
            "id": "rule_generic_change_count_int32_overflow",
            "summary": "Generic change_count+1 wraps in 32 bits natively: "
            "change_count==INT_MAX -> INT_MIN -> clamped 0 -> cost 0. C++ "
            "adds in int64 so INT_MAX+1 is huge (capped scaled cost).",
            "native": "0x144df15e9..0x144df15fa add eax,1; cmovs eax,edi; "
            "test eax,eax; cmovs eax,edi.",
            "cpp": "int64_t count = static_cast<int64_t>(input.change_count) "
            "+ 1; if (count < 0) count = 0;",
        },
    ]


def build_document(image: ExeImage) -> dict:
    levels = load_cooked_levels()
    emu = NativeFamEmu(image)
    install_cooked_levels(emu, levels)
    cost_scaler = build_cost_scaler_vectors(emu)
    round_cost_base = build_round_cost_base_vectors(emu, levels)
    round_data = build_round_data_vectors(emu, levels)
    alcohol_max = build_alcohol_max_vectors(emu, levels)
    reroll_base_cost = build_reroll_base_cost_vectors(emu, levels)
    reroll_cost, reroll_sequences = build_reroll_cost_vectors(emu, levels)
    rule_change_cost = build_rule_change_vectors(emu, levels)
    vectors = {
        "cost_scaler": cost_scaler,
        "round_cost_base": round_cost_base,
        "round_data": round_data,
        "alcohol_max": alcohol_max,
        "reroll_base_cost": reroll_base_cost,
        "reroll_cost": reroll_cost,
        "reroll_cost_sequences": reroll_sequences,
        "rule_change_cost": rule_change_cost,
    }
    by_group = {name: len(items) for name, items in vectors.items()}
    seq_steps = sum(len(seq["steps"]) for seq in reroll_sequences)
    top_level_total = sum(by_group.values())
    counts = {
        "by_group": by_group,
        "cooked_levels": len(levels),
        "cooked_rounds": sum(lv["round_count"] for lv in levels),
        "total_top_level_vectors": top_level_total,
        "reroll_sequence_count": len(reroll_sequences),
        "reroll_sequence_step_count": seq_steps,
        "total_vector_checks_including_sequence_steps": top_level_total
        + seq_steps,
        "cooked_vector_counts": {
            "round_cost_base": sum(
                1 for v in round_cost_base if v["source"] == "cooked"
            ),
            "round_data": sum(
                1 for v in round_data if v["source"] == "cooked"
            ),
            "alcohol_max": sum(
                1 for v in alcohol_max if v["source"] == "cooked"
            ),
            "reroll_base_cost": sum(
                1 for v in reroll_base_cost if v["source"] == "cooked"
            ),
            "reroll_cost": sum(
                1 for v in reroll_cost if v["source"] == "cooked"
            ),
            "rule_change_cost": sum(
                1 for v in rule_change_cost if v["source"] == "cooked"
            ),
        },
    }
    public_levels = [
        {k: v for k, v in lv.items() if not k.startswith("_")}
        for lv in levels
    ]
    return {
        "schema": "dgps4.p87.agent57.level_cost_native.v1",
        "task": "p87",
        "agent": 57,
        "role": "helper",
        "source_of_truth": build_static_evidence(image, levels),
        "stub_contracts": build_stub_contracts(),
        "cooked_levels": public_levels,
        "vectors": vectors,
        "counts": counts,
        "known_native_vs_cpp_divergences": build_known_divergences(),
        "reproduce": {
            "write": "python tools/rev/p87_agent57_level_cost_native.py --write",
            "check": "python tools/rev/p87_agent57_level_cost_native.py --check",
            "cpp_check": "python tools/rev/p87_agent57_level_cost_native.py --cpp-check",
            "disasm": "python tools/rev/p87_agent57_level_cost_native.py --disasm",
            "exe_env_override": "DGPS4_ORIGINAL_EXE",
            "note": "The original executable is read from the local cache "
            "only; binaries and game data are never committed.",
        },
    }


# ---------------------------------------------------------------------------
# C++ cross-check harness (generated in a temporary directory, not committed)
# ---------------------------------------------------------------------------
def _cxx_i32(value: int) -> str:
    v = i32(value)
    if v == -2147483648:
        return "(-2147483647 - 1)"
    return str(v)


def _cxx_i64(value: int) -> str:
    v = i64(value)
    if v == -(1 << 63):
        return "(-9223372036854775807LL - 1)"
    return f"{v}LL"


def _cxx_u32(bits: int) -> str:
    return f"0x{u32(bits):08x}u"


def _cxx_str(text: str) -> str:
    value = json.dumps(text, ensure_ascii=True)
    if "\\u" in value:
        raise RuntimeError(f"non-ASCII C++ string literal: {text!r}")
    return value


def _bits_from_hex(value: str) -> int:
    return int(value, 16)


def build_cpp_harness_source(doc: dict) -> str:
    vectors = doc["vectors"]
    lines: list[str] = []
    add = lines.append
    add("// Generated throwaway p87 agent-57 C++ parity harness.")
    add("// Native expected values come from real-exe Unicorn vectors.")
    add("#include <cmath>")
    add("#include <cstdint>")
    add("#include <cstdio>")
    add("#include <cstring>")
    add("#include <optional>")
    add('#include "gameplay/fam_skill_runtime.h"')
    add("using namespace dg::gameplay::fam;")
    add("static float f32_from_bits(std::uint32_t bits) {")
    add("  float f;")
    add("  std::memcpy(&f, &bits, sizeof(f));")
    add("  return f;")
    add("}")
    add("struct ScalerVec { const char* id; std::int64_t value; "
        "std::uint32_t b; std::uint32_t c; int expected; };")
    add("struct AlcoholVec { const char* id; int has_base; int base; "
        "std::uint32_t mult; int expected; };")
    add("struct RerollVec { const char* id; int base_cost; int change_count; "
        "int cache_epoch; int current_epoch; int cached_max; int free_count; "
        "std::uint32_t price; std::uint32_t mult; int exp_cost; "
        "int exp_epoch; int exp_max; };")
    add("struct RerollSeq { const char* id; int base_cost; int free_count; "
        "std::uint32_t price; std::uint32_t mult; int init_epoch; "
        "int init_max; int first_step; int step_count; };")
    add("struct RerollStep { int change_count; int current_epoch; "
        "int exp_cost; int exp_epoch; int exp_max; };")
    add("struct RuleVec { const char* id; int has_combo; int cached_combo; "
        "int has_combos; int combo_lookup; int change_count; "
        "int base_cost; std::uint32_t price; std::uint32_t mult; "
        "int expected; };")

    # Cost scaler
    add("static const ScalerVec kScaler[] = {")
    for v in vectors["cost_scaler"]:
        inp = v["inputs"]
        add(
            "  {"
            f"{_cxx_str(v['id'])}, {_cxx_i64(inp['value'])}, "
            f"{_cxx_u32(_bits_from_hex(inp['b_f32_bits']))}, "
            f"{_cxx_u32(_bits_from_hex(inp['c_f32_bits']))}, "
            f"{_cxx_i32(v['expected'])}"
            "},"
        )
    add("};")

    # Alcohol max
    add("static const AlcoholVec kAlcohol[] = {")
    for v in vectors["alcohol_max"]:
        inp = v["inputs"]
        base = inp["round_fam_alcohol_max"]
        if base is None:
            has_base, base_lit = 0, "0"
        else:
            has_base, base_lit = 1, _cxx_i32(base)
        add(
            "  {"
            f"{_cxx_str(v['id'])}, {has_base}, {base_lit}, "
            f"{_cxx_u32(_bits_from_hex(inp['difficulty_multiplier_f32_bits']))}, "
            f"{_cxx_i32(v['expected'])}"
            "},"
        )
    add("};")

    # Reroll scalar
    add("static const RerollVec kReroll[] = {")
    for v in vectors["reroll_cost"]:
        inp = v["inputs"]
        exp = v["expected"]
        add(
            "  {"
            f"{_cxx_str(v['id'])}, {_cxx_i32(inp['base_cost'])}, "
            f"{_cxx_i32(inp['change_count'])}, "
            f"{_cxx_i32(inp['cache_epoch'])}, "
            f"{_cxx_i32(inp['current_epoch'])}, "
            f"{_cxx_i32(inp['cached_max'])}, "
            f"{_cxx_i32(inp['free_count'])}, "
            f"{_cxx_u32(_bits_from_hex(inp['price_scale_f32_bits']))}, "
            f"{_cxx_u32(_bits_from_hex(inp['reroll_mult_f32_bits']))}, "
            f"{_cxx_i32(exp['cost'])}, {_cxx_i32(exp['cached_epoch'])}, "
            f"{_cxx_i32(exp['cached_max'])}"
            "},"
        )
    add("};")

    # Reroll sequences (flattened steps).
    seq_steps: list[tuple[str, dict]] = []
    seq_meta: list[tuple[dict, int, int]] = []
    for seq in vectors["reroll_cost_sequences"]:
        first = len(seq_steps)
        for step in seq["steps"]:
            seq_steps.append((seq["id"], step))
        seq_meta.append((seq, first, len(seq["steps"])))
    add("static const RerollStep kRerollSteps[] = {")
    for _, step in seq_steps:
        inp = step["inputs"]
        exp = step["expected"]
        add(
            "  {"
            f"{_cxx_i32(inp['change_count'])}, "
            f"{_cxx_i32(inp['current_epoch'])}, "
            f"{_cxx_i32(exp['cost'])}, {_cxx_i32(exp['cached_epoch'])}, "
            f"{_cxx_i32(exp['cached_max'])}"
            "},"
        )
    add("};")
    add("static const RerollSeq kRerollSeqs[] = {")
    for seq, first, count in seq_meta:
        fixed = seq["inputs_fixed"]
        init = seq["initial_cache"]
        add(
            "  {"
            f"{_cxx_str(seq['id'])}, {_cxx_i32(fixed['base_cost'])}, "
            f"{_cxx_i32(fixed['free_count'])}, "
            f"{_cxx_u32(_bits_from_hex(fixed['price_scale_f32_bits']))}, "
            f"{_cxx_u32(_bits_from_hex(fixed['reroll_mult_f32_bits']))}, "
            f"{_cxx_i32(init['cache_epoch'])}, {_cxx_i32(init['cached_max'])}, "
            f"{first}, {count}"
            "},"
        )
    add("};")

    # Rule change
    add("static const RuleVec kRule[] = {")
    for v in vectors["rule_change_cost"]:
        inp = v["inputs"]
        add(
            "  {"
            f"{_cxx_str(v['id'])}, "
            f"{1 if inp['has_combo_or_partner'] else 0}, "
            f"{_cxx_i32(inp['combo_cost_cached'])}, "
            f"{1 if inp['level_has_combos'] else 0}, "
            f"{_cxx_i32(inp['combo_cost_lookup'])}, "
            f"{_cxx_i32(inp['change_count'])}, "
            f"{_cxx_i32(inp['base_change_cost'])}, "
            f"{_cxx_u32(_bits_from_hex(inp['price_scale_f32_bits']))}, "
            f"{_cxx_u32(_bits_from_hex(inp['fam_rule_change_mult_f32_bits']))}, "
            f"{_cxx_i32(v['expected'])}"
            "},"
        )
    add("};")

    add("int main() {")
    add("  int total = 0;")
    add("  // cost_scaler")
    add("  {")
    add("    const int n = static_cast<int>(sizeof(kScaler) / sizeof(kScaler[0]));")
    add("    int pass = 0;")
    add("    for (int i = 0; i < n; ++i) {")
    add("      const ScalerVec& v = kScaler[i];")
    add("      const int actual = fam_cost_scaler(")
    add("          v.value, static_cast<double>(f32_from_bits(v.b)),")
    add("          static_cast<double>(f32_from_bits(v.c)));")
    add("      if (actual == v.expected) { ++pass; }")
    add("      else { std::printf(\"MISMATCH\\tcost_scaler\\t%s\\t%d\\t%d\\n\",")
    add("                     v.id, actual, v.expected); }")
    add("    }")
    add("    total += n;")
    add("    std::printf(\"SUMMARY\\tcost_scaler\\t%d\\t%d\\t%d\\n\", n, pass, n - pass);")
    add("  }")
    add("  // alcohol_max")
    add("  {")
    add("    const int n = static_cast<int>(sizeof(kAlcohol) / sizeof(kAlcohol[0]));")
    add("    int pass = 0;")
    add("    for (int i = 0; i < n; ++i) {")
    add("      const AlcoholVec& v = kAlcohol[i];")
    add("      std::optional<int> base;")
    add("      if (v.has_base != 0) { base = v.base; }")
    add("      const int actual = fam_current_alcohol_max(")
    add("          base, f32_from_bits(v.mult));")
    add("      if (actual == v.expected) { ++pass; }")
    add("      else { std::printf(\"MISMATCH\\talcohol_max\\t%s\\t%d\\t%d\\n\",")
    add("                     v.id, actual, v.expected); }")
    add("    }")
    add("    total += n;")
    add("    std::printf(\"SUMMARY\\talcohol_max\\t%d\\t%d\\t%d\\n\", n, pass, n - pass);")
    add("  }")
    add("  // reroll_cost")
    add("  {")
    add("    const int n = static_cast<int>(sizeof(kReroll) / sizeof(kReroll[0]));")
    add("    int pass = 0;")
    add("    for (int i = 0; i < n; ++i) {")
    add("      const RerollVec& v = kReroll[i];")
    add("      FamRerollCostInput in{};")
    add("      in.base_cost = v.base_cost;")
    add("      in.change_count = v.change_count;")
    add("      in.cache_epoch = v.cache_epoch;")
    add("      in.current_epoch = v.current_epoch;")
    add("      in.cached_max = v.cached_max;")
    add("      in.free_count = v.free_count;")
    add("      in.price_scale = static_cast<double>(f32_from_bits(v.price));")
    add("      in.reroll_mult = static_cast<double>(f32_from_bits(v.mult));")
    add("      const FamRerollCostResult r = fam_reroll_cost(in);")
    add("      if (r.cost == v.exp_cost && r.cached_epoch == v.exp_epoch &&")
    add("          r.cached_max == v.exp_max) { ++pass; }")
    add("      else {")
    add("        std::printf(\"MISMATCH\\treroll_cost\\t%s\\t%d,%d,%d\\t%d,%d,%d\\n\",")
    add("                    v.id, r.cost, r.cached_epoch, r.cached_max,")
    add("                    v.exp_cost, v.exp_epoch, v.exp_max);")
    add("      }")
    add("    }")
    add("    total += n;")
    add("    std::printf(\"SUMMARY\\treroll_cost\\t%d\\t%d\\t%d\\n\", n, pass, n - pass);")
    add("  }")
    add("  // reroll_cost_sequences: C++ returned state feeds the next call.")
    add("  {")
    add("    const int nseq = static_cast<int>(sizeof(kRerollSeqs) / sizeof(kRerollSeqs[0]));")
    add("    int steps = 0;")
    add("    int pass = 0;")
    add("    for (int s = 0; s < nseq; ++s) {")
    add("      const RerollSeq& seq = kRerollSeqs[s];")
    add("      int cache_epoch = seq.init_epoch;")
    add("      int cached_max = seq.init_max;")
    add("      for (int j = 0; j < seq.step_count; ++j) {")
    add("        const RerollStep& step = kRerollSteps[seq.first_step + j];")
    add("        FamRerollCostInput in{};")
    add("        in.base_cost = seq.base_cost;")
    add("        in.free_count = seq.free_count;")
    add("        in.price_scale = static_cast<double>(f32_from_bits(seq.price));")
    add("        in.reroll_mult = static_cast<double>(f32_from_bits(seq.mult));")
    add("        in.change_count = step.change_count;")
    add("        in.current_epoch = step.current_epoch;")
    add("        in.cache_epoch = cache_epoch;")
    add("        in.cached_max = cached_max;")
    add("        const FamRerollCostResult r = fam_reroll_cost(in);")
    add("        ++steps;")
    add("        if (r.cost == step.exp_cost && r.cached_epoch == step.exp_epoch &&")
    add("            r.cached_max == step.exp_max) { ++pass; }")
    add("        else {")
    add("          std::printf(\"MISMATCH\\treroll_cost_sequences\\t%s#step%d\\t%d,%d,%d\\t%d,%d,%d\\n\",")
    add("                      seq.id, j, r.cost, r.cached_epoch, r.cached_max,")
    add("                      step.exp_cost, step.exp_epoch, step.exp_max);")
    add("        }")
    add("        cache_epoch = r.cached_epoch;")
    add("        cached_max = r.cached_max;")
    add("      }")
    add("    }")
    add("    total += steps;")
    add("    std::printf(\"SUMMARY\\treroll_cost_sequences\\t%d\\t%d\\t%d\\n\", steps, pass, steps - pass);")
    add("  }")
    add("  // rule_change_cost")
    add("  {")
    add("    const int n = static_cast<int>(sizeof(kRule) / sizeof(kRule[0]));")
    add("    int pass = 0;")
    add("    for (int i = 0; i < n; ++i) {")
    add("      const RuleVec& v = kRule[i];")
    add("      FamRuleChangeCostInput in{};")
    add("      in.has_combo_or_partner = v.has_combo != 0;")
    add("      in.combo_cost_cached = v.cached_combo;")
    add("      in.level_has_combos = v.has_combos != 0;")
    add("      in.combo_cost_lookup = v.combo_lookup;")
    add("      in.change_count = v.change_count;")
    add("      in.base_change_cost = v.base_cost;")
    add("      in.price_scale = static_cast<double>(f32_from_bits(v.price));")
    add("      in.fam_rule_change_mult = static_cast<double>(f32_from_bits(v.mult));")
    add("      const int actual = fam_rule_change_cost(in);")
    add("      if (actual == v.expected) { ++pass; }")
    add("      else { std::printf(\"MISMATCH\\trule_change_cost\\t%s\\t%d\\t%d\\n\",")
    add("                     v.id, actual, v.expected); }")
    add("    }")
    add("    total += n;")
    add("    std::printf(\"SUMMARY\\trule_change_cost\\t%d\\t%d\\t%d\\n\", n, pass, n - pass);")
    add("  }")
    add('  std::printf("TOTAL\\t%d\\n", total);')
    add("  return 0;")
    add("}")
    return "\n".join(lines) + "\n"


def classify_cpp_mismatch(
    doc_index: dict, group: str, vid: str, actual: str, expected: str
) -> tuple[str, str]:
    """Return (category, detail); category 'unexpected' means investigate."""
    if group == "cost_scaler":
        return "unexpected", f"cost_scaler native={expected} cpp={actual}"
    if group == "alcohol_max":
        return "unexpected", f"alcohol_max native={expected} cpp={actual}"
    if group == "reroll_cost":
        v = doc_index["reroll_cost"].get(vid)
        if v is None:
            return "unexpected", f"unknown reroll vector id {vid}"
        inp = v["inputs"]
        try:
            act = tuple(int(x) for x in actual.split(","))
            exp = tuple(int(x) for x in expected.split(","))
        except ValueError:
            return "unexpected", f"unparsable tuple {actual!r} {expected!r}"
        raw_count = inp["change_count"]
        count = max(raw_count, 0)
        cached = inp["cached_max"]
        same_epoch = inp["cache_epoch"] == inp["current_epoch"]
        if same_epoch and count >= cached:
            delta = i32(count - cached)
            if delta < 0:
                return (
                    "reroll_int32_delta_wrap",
                    f"count={count} raw_count={raw_count} "
                    f"cached_max={cached} i32_delta={delta} "
                    f"native={exp} cpp={act}",
                )
            if count > cached:
                if act[0] == exp[0] and act[1] == exp[1]:
                    return (
                        "reroll_d1_count_gt_cached_max_cached_max_only",
                        f"count={count} cached_max={cached} "
                        f"native_max={exp[2]} cpp_max={act[2]} cost_match={exp[0]}",
                    )
                return (
                    "unexpected",
                    f"D1 cached_max mismatch with cost/epoch mismatch "
                    f"count={count} cached={cached} native={exp} cpp={act}",
                )
        return (
            "unexpected",
            f"reroll native={exp} cpp={act} inputs={inp}",
        )
    if group == "reroll_cost_sequences":
        if not vid.endswith(tuple(f"#step{i}" for i in range(100))):
            # Fallback parse below still handles arbitrary step index.
            pass
        base_id, _, step_part = vid.rpartition("#step")
        try:
            step_idx = int(step_part)
        except ValueError:
            return "unexpected", f"bad sequence id {vid}"
        seq = doc_index["reroll_sequences"].get(base_id)
        if seq is None or step_idx >= len(seq["steps"]):
            return "unexpected", f"unknown sequence step {vid}"
        step = seq["steps"][step_idx]
        inp = step["inputs"]
        try:
            act = tuple(int(x) for x in actual.split(","))
            exp = tuple(int(x) for x in expected.split(","))
        except ValueError:
            return "unexpected", f"unparsable tuple {actual!r} {expected!r}"
        raw_count = inp["change_count"]
        count = max(raw_count, 0)
        cached = inp["cached_max"]
        same_epoch = inp["cache_epoch"] == inp["current_epoch"]
        if same_epoch and count >= cached:
            delta = i32(count - cached)
            if delta < 0:
                return (
                    "reroll_int32_delta_wrap",
                    f"seq={base_id} step={step_idx} count={count} "
                    f"raw_count={raw_count} cached_max={cached} "
                    f"i32_delta={delta} native={exp} cpp={act}",
                )
            if count > cached:
                return (
                    "reroll_d1_writeback_state_divergence",
                    f"seq={base_id} step={step_idx} count={count} "
                    f"native_cached_max={cached} native={exp} cpp={act}",
                )
        return (
            "unexpected",
            f"seq={base_id} step={step_idx} native={exp} cpp={act} "
            f"step_inputs={inp}",
        )
    if group == "rule_change_cost":
        v = doc_index["rule_change_cost"].get(vid)
        if v is None:
            return "unexpected", f"unknown rule vector id {vid}"
        branch = v["native_context"]["branch_model"]["branch"]
        inp = v["inputs"]
        if branch == "single_lookup_direct":
            return (
                "rule_single_cost_lookup_missing_from_cpp_api",
                f"branch={branch} single_lookup="
                f"{v['single_cost_lookup_native_only']} native={expected} "
                f"cpp={actual}",
            )
        if branch == "combo_lookup_fallback_generic":
            return (
                "rule_combo_lookup_minus1_falls_back_generic",
                f"branch={branch} change_count={inp['change_count']} "
                f"base={inp['base_change_cost']} native={expected} cpp={actual}",
            )
        if (
            branch in ("single_lookup_fallback_generic",)
            and inp["change_count"] == 2147483647
        ):
            return (
                "rule_generic_change_count_int32_overflow",
                f"branch={branch} change_count={inp['change_count']} "
                f"base={inp['base_change_cost']} native={expected} cpp={actual}",
            )
        return (
            "unexpected",
            f"branch={branch} inputs={inp} native={expected} cpp={actual}",
        )
    return "unexpected", f"unknown group {group}"


def run_cpp_check(doc: dict, image: ExeImage) -> int:
    source = build_cpp_harness_source(doc)
    compiler = os.environ.get("CXX")
    if not compiler:
        compiler = shutil.which("clang++")
        if not compiler:
            candidate = r"C:\Program Files\LLVM\bin\clang++.exe"
            compiler = candidate if Path(candidate).exists() else shutil.which("g++")
    if not compiler:
        print("no C++ compiler found (set CXX or install clang++)", file=sys.stderr)
        return 2
    runtime_cpp = REPO_ROOT / CPP_RUNTIME_REL
    include_dir = REPO_ROOT / "src"
    tmp_dir = Path(
        tempfile.mkdtemp(prefix="p87_agent57_cpp_", dir=tempfile.gettempdir())
    )
    try:
        harness_cpp = tmp_dir / "harness.cpp"
        harness_exe = tmp_dir / "harness.exe"
        harness_cpp.write_text(source, encoding="utf-8")
        ver = subprocess.run(
            [compiler, "--version"], capture_output=True, text=True, timeout=60
        )
        compiler_version = (
            ver.stdout.splitlines()[0].strip() if ver.stdout else compiler
        )
        print(f"compiler: {compiler}")
        print(f"compiler_version: {compiler_version}")
        print(f"harness_source_bytes: {len(source.encode('utf-8'))}")
        cmd = [
            compiler,
            "-std=c++20",
            "-O2",
            "-I",
            str(include_dir),
            str(harness_cpp),
            str(runtime_cpp),
            "-o",
            str(harness_exe),
        ]
        comp = subprocess.run(
            cmd, capture_output=True, text=True, timeout=180
        )
        if comp.returncode != 0:
            print("C++ compilation FAILED", file=sys.stderr)
            print(comp.stdout, file=sys.stderr)
            print(comp.stderr, file=sys.stderr)
            return 2
        run = subprocess.run(
            [str(harness_exe)], capture_output=True, text=True, timeout=120
        )
        if run.returncode != 0:
            print(
                f"harness execution FAILED rc={run.returncode}: {run.stderr}",
                file=sys.stderr,
            )
            return 2
        # Build lookup indexes for classification.
        vectors = doc["vectors"]
        doc_index = {
            "reroll_cost": {v["id"]: v for v in vectors["reroll_cost"]},
            "reroll_sequences": {
                v["id"]: v for v in vectors["reroll_cost_sequences"]
            },
            "rule_change_cost": {
                v["id"]: v for v in vectors["rule_change_cost"]
            },
        }
        summaries: dict[str, tuple[int, int, int]] = {}
        total_line = None
        mismatches: list[tuple[str, str, str, str]] = []
        for line in run.stdout.splitlines():
            parts = line.split("\t")
            if not parts:
                continue
            if parts[0] == "SUMMARY" and len(parts) == 5:
                summaries[parts[1]] = (
                    int(parts[2]),
                    int(parts[3]),
                    int(parts[4]),
                )
            elif parts[0] == "TOTAL" and len(parts) == 2:
                total_line = int(parts[1])
            elif parts[0] == "MISMATCH" and len(parts) == 5:
                mismatches.append(
                    (parts[1], parts[2], parts[3], parts[4])
                )
        if len(summaries) != 5 or total_line is None:
            print("unexpected harness output format", file=sys.stderr)
            print(run.stdout, file=sys.stderr)
            return 2
        print("")
        print("native-vs-C++ parity summary:")
        order = [
            "cost_scaler",
            "alcohol_max",
            "reroll_cost",
            "reroll_cost_sequences",
            "rule_change_cost",
        ]
        total_pass = 0
        total_fail = 0
        for group in order:
            total, passed, failed = summaries[group]
            total_pass += passed
            total_fail += failed
            print(
                f"  {group}: total={total} match={passed} mismatch={failed}"
            )
        print(
            f"  ALL: total={total_line} match={total_pass} "
            f"mismatch={total_fail}"
        )
        categories: dict[str, list[tuple[str, str, str]]] = {}
        unexpected: list[tuple[str, str, str, str]] = []
        for group, vid, actual, expected in mismatches:
            cat, detail = classify_cpp_mismatch(
                doc_index, group, vid, actual, expected
            )
            if cat == "unexpected":
                unexpected.append((group, vid, actual, expected))
                categories.setdefault("unexpected", []).append(
                    (f"{group}/{vid}", actual, expected)
                )
            else:
                categories.setdefault(cat, []).append(
                    (f"{group}/{vid}", actual, expected)
                )
        print("")
        print("mismatch classification:")
        if not categories:
            print("  (no mismatches)")
        for cat in sorted(categories):
            entries = categories[cat]
            print(f"  {cat}: count={len(entries)}")
            for vid, actual, expected in entries[:4]:
                print(
                    f"    sample {vid}: native={expected} cpp={actual}"
                )
            if len(entries) > 4:
                print(f"    ... {len(entries) - 4} more")
        if unexpected:
            print("")
            print("UNEXPECTED MISMATCHES:")
            for group, vid, actual, expected in unexpected:
                print(
                    f"  {group}/{vid}: native={expected} cpp={actual}"
                )
            return 1
        print("")
        print(
            "result: all mismatches are classified known native-vs-C++ "
            "divergences"
        )
        return 0
    finally:
        shutil.rmtree(tmp_dir, ignore_errors=True)


def print_disassembly(image: ExeImage) -> None:
    md = capstone.Cs(capstone.CS_ARCH_X86, capstone.CS_MODE_64)
    for name, (va, size, expected_sha, role) in FUNC_PINS.items():
        data = image.read(va, size)
        if sha256_hex(data) != expected_sha:
            raise RuntimeError(f"pin changed for {name}")
        print(f"===== {name} {name and hex(va)} size={size} role={role} "
              f"sha256={expected_sha}")
        for ins in md.disasm(data, va):
            print(
                f"{ins.address:012x}: {ins.mnemonic:<8} {ins.op_str}"
            )


def print_counts(doc: dict) -> None:
    counts = doc["counts"]
    print(
        f"cooked_levels={counts['cooked_levels']} "
        f"cooked_rounds={counts['cooked_rounds']} "
        f"total_top_level_vectors={counts['total_top_level_vectors']} "
        f"reroll_sequences={counts['reroll_sequence_count']} "
        f"reroll_sequence_steps={counts['reroll_sequence_step_count']} "
        f"total_checks={counts['total_vector_checks_including_sequence_steps']}"
    )
    for group, n in counts["by_group"].items():
        print(f"  {group}: {n}")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="p87 agent-57 real-exe native level/cost vectors"
    )
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--write", action="store_true", help="write JSON vectors")
    mode.add_argument(
        "--check", action="store_true", help="verify JSON is byte-identical"
    )
    mode.add_argument(
        "--cpp-check",
        action="store_true",
        help="compile/run throwaway C++ parity harness",
    )
    mode.add_argument(
        "--disasm", action="store_true", help="print pinned function disassembly"
    )
    args = parser.parse_args(argv)
    image = load_pinned_image()
    if args.disasm:
        print_disassembly(image)
        return 0
    doc = build_document(image)
    payload = (
        json.dumps(
            doc,
            sort_keys=True,
            indent=2,
            ensure_ascii=False,
            allow_nan=False,
        )
        + "\n"
    ).encode("utf-8")
    out_path = REPO_ROOT / OUT_REL
    if args.write:
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_bytes(payload)
        print(
            f"wrote {OUT_REL.as_posix()} size={len(payload)} "
            f"sha256={sha256_hex(payload)}"
        )
        print_counts(doc)
        return 0
    if args.check:
        if not out_path.exists():
            print(f"missing {OUT_REL.as_posix()}", file=sys.stderr)
            return 1
        existing = out_path.read_bytes()
        if existing == payload:
            print(
                f"OK {OUT_REL.as_posix()} byte-identical "
                f"size={len(payload)} sha256={sha256_hex(payload)}"
            )
            print_counts(doc)
            return 0
        print(
            f"MISMATCH {OUT_REL.as_posix()}: existing "
            f"size={len(existing)} sha256={sha256_hex(existing)} vs "
            f"regenerated size={len(payload)} sha256={sha256_hex(payload)}",
            file=sys.stderr,
        )
        return 1
    return run_cpp_check(doc, image)


if __name__ == "__main__":
    raise SystemExit(main())








