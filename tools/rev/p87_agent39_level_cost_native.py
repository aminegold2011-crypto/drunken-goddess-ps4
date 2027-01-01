#!/usr/bin/env python3
"""p87 agent-39: native Unicorn real-body verification of FAM level/round/cost code.

Task p87 (helper slice agent-39, owner agent-50): independent native execution
of the recovered level/round/cost functions in the original Windows shipping
executable, producing deterministic vectors checked against a separate Python
oracle.  No game file is committed; the executable is pinned by SHA-256.

Real x86-64 function bodies executed with Unicorn (not re-implemented):

  0x144de6ab0  GetRoundCostBase
  0x144de6b00  GetRoundData
  0x144df0f90  GetRerollBaseCost
  0x144df0c30  GetRerollCost
  0x144df0df0  GetCurrentFamAlcoholMax
  0x144df1400  GetFamRuleChangeCost

Supporting real bodies also executed: CostScaler 0x144decd20,
FreeRerollAccessor 0x144e2da80, GetCurrentGameLevel 0x144e0a880,
GetCurrentFamTableLevel 0x144e0add0, GetActiveDifficultyModifiers
0x144e0ab30, ShippingDemoFlag 0x144480680, ResolveGameLevelByIndex
0x144e0aec0, SingleRuleCostLookup 0x144df0840, ComboRuleCostLookup 0x144df0940.

Only engine/CRT boundaries are hooked (address-scoped Python callbacks; the
original first byte at each hook VA is replaced with `ret` inside Unicorn
memory only, never on disk).  Hook contract per call-site disassembly:
  * CRT `_finite` (IAT 0x1468f2910) -> in-memory stub returning isfinite(xmm0).
  * 0x144df17e0 / 0x144df1a10 subsystem getters -> configured fake pointers.
  * 0x144de61c0 default difficulty getter -> configured fake object pointer.
  * 0x1414ae5b0 soft-object resolver -> address-keyed fake object map.
  * 0x144cfc2d0 / 0x144d0c0f0 class default object -> one fake CDO.
  * 0x1414c51d0 soft-object compare -> 0 (scratch handles never match, so
    callers always take the soft-object resolve path).
  * 0x1414d3910 soft-object scratch init -> no-op (scratch stays zeroed).
  * 0x1411c4430 soft-object scratch release -> no-op (scratch always empty).
  * 0x1414d5a90 pending soft-object async load -> returns 0 (result ignored by
    ResolveGameLevelByIndex; branch not reached with empty entries).
  * 0x141504aa0 combo-container get -> returns 0.
  * 0x141502df0 combo-container set -> no-op (caller records byte[+0x6c0]=1).
  * 0x14141a2a0 object addref -> no-op (branch gated by BSS global
    0x1489189c0, which loads as 0).

Hit counts for every hook are recorded in `hook_hit_counts` so unexercised
boundary paths are visible rather than silently assumed.

Usage (from repo root; original exe expected in the cache):
  python tools\\rev\\p87_agent39_level_cost_native.py --write
  python tools\\rev\\p87_agent39_level_cost_native.py          # byte-exact check
  python tools\\rev\\p87_agent39_level_cost_native.py --exe <path>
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
    from unicorn import (
        UC_ARCH_X86,
        UC_HOOK_CODE,
        UC_HOOK_MEM_INVALID,
        UC_MODE_64,
        UC_PROT_ALL,
        Uc,
        UcError,
    )
    from unicorn.x86_const import (
        UC_X86_REG_R8,
        UC_X86_REG_R9,
        UC_X86_REG_RAX,
        UC_X86_REG_RCX,
        UC_X86_REG_RDX,
        UC_X86_REG_RIP,
        UC_X86_REG_RSP,
        UC_X86_REG_XMM0,
        UC_X86_REG_XMM1,
        UC_X86_REG_XMM2,
        UC_X86_REG_MXCSR,
    )
except ImportError as exc:  # pragma: no cover - environment guard
    sys.stderr.write(
        "missing dependency: %s\ninstall with: python -m pip install "
        "unicorn==2.1.4 pefile==2024.8.26\n" % exc
    )
    raise SystemExit(2)

REPO_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_EXE = Path(
    r"C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64"
    r"\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe"
)
RAW_LEVELS_PATH = (
    REPO_ROOT / "analysis" / "gameplay" / "extracted" / "data" / "game_levels.json"
)
DOSSIER_PATH = REPO_ROOT / "analysis" / "gameplay" / "fam_runtime_recovered.json"
OUT_PATH = (
    REPO_ROOT / "analysis" / "gameplay" / "p87_agent39_level_cost_native.json"
)

EXE_SHA256 = "9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082"
EXE_SIZE = 151393064
IMAGE_BASE = 0x140000000
IMAGE_SIZE = 0x93DE000
DEFAULT_ROW_VA = 0x14793B880
DEFAULT_ROW_BYTES = bytes.fromhex("00000000000000000a00000000000000")
DEFAULT_ROW_SHA256 = (
    "4ab5e45571b9db4e2d397a37fe9ef3b436ccd6f764544c306518f679774e5f37"
)
IAT_FINITE = 0x1468F2910
CONST_F32_ONE = 0x146926338
CONST_F64_HALF = 0x146926380
CONST_F64_INT32_MAX = 0x14695A190
GLOBAL_COMBO_INIT_BYTE = 0x1489189C0

# name: (va, size, sha256 of exact body bytes in the shipping exe)
FUNC_PINS = {
    "GetRoundCostBase": (
        0x144DE6AB0, 0x43,
        "3c45e71f058e660b12fbab1c0223b5f4b0688d13d3c1db2cf93a1ae2a701f857",
    ),
    "GetRoundData": (
        0x144DE6B00, 0x37,
        "6bef5a41fd3a4cbd8c887c45a7df6913202e0755a0639d245ee9243b82795215",
    ),
    "GetRerollCost": (
        0x144DF0C30, 0xF4,
        "fa6dda156d306c360b5c5b04379c98ce466903913d411e071be4947a041ec940",
    ),
    "GetCurrentFamAlcoholMax": (
        0x144DF0DF0, 0xDB,
        "0fc794b9f083c1e243d1eb7d238ab2680596d9bda508e674151bf5c4f6808360",
    ),
    "GetFamRuleChangeCost": (
        0x144DF1400, 0x242,
        "9b5d62f6cbfb989bf353c58940127cee772263691ef3718466ef6a6599339687",
    ),
    "GetRerollBaseCost": (
        0x144DF0F90, 0x73,
        "4665f70f7d46cf8574f2d65378e3085266149bdbabb3963235887bad2b21cf78",
    ),
    "CostScaler": (
        0x144DECD20, 0xB1,
        "bed11e5281e0d05db06994ae29d670d5f64c950e9599363577071b8718126636",
    ),
    "FreeRerollAccessor": (
        0x144E2DA80, 0x0D,
        "f394c29ad132d825ea17edbbc14857616d0d61b9680faf814bced369615bc973",
    ),
    "GetCurrentGameLevel": (
        0x144E0A880, 0x0B,
        "a4a4f023dba0bbb7d3bc24dcb4ecf809742a02e56d3dcc668df67d5413d53836",
    ),
    "GetCurrentFamTableLevel": (
        0x144E0ADD0, 0xE6,
        "211df909bf558e4697bf6b793141be36d67495be720aa75f4c23e7af91a93fc8",
    ),
    "GetActiveDifficultyModifiers": (
        0x144E0AB30, 0x74,
        "909afb2999b34de370c949181048aaf6771b894fbed5a01efdacda78465fddd5",
    ),
    "ShippingDemoFlag": (
        0x144480680, 0x04,
        "149b18cb33e877e776f05c98821e649edc2e0933a9af7c6a2a528d7bd3c760f2",
    ),
    "ResolveGameLevelByIndex": (
        0x144E0AEC0, 0xBB,
        "3231489b3237979f0d98a74e2f5f387bc7a57a21a79be8d7178f28e9ddbed384",
    ),
    "SingleRuleCostLookup": (
        0x144DF0840, 0xFB,
        "be298a015e75420c64fd62d6605099c37890f3ea46598028fe053d3896907987",
    ),
    "ComboRuleCostLookup": (
        0x144DF0940, 0x19C,
        "8b5c0912a1c63c9ed5e197f22e6b4151ed67d2fc560cf0e961cc9456dcd7324b",
    ),
}

# Boundary hook VAs (patched to `ret` in Unicorn memory; Python hook sets RAX).
HOOK_PROGRESS = 0x144DF17E0
HOOK_FREE_HOLDER = 0x144DF1A10
HOOK_DEFAULT_DIFF = 0x144DE61C0
HOOK_SOFT_OBJ = 0x1414AE5B0
HOOK_CLASS_CDO_RULE = 0x144CFC2D0
HOOK_CLASS_CDO_LEVEL = 0x144D0C0F0
HOOK_SOFT_CMP = 0x1414C51D0
HOOK_SOFT_INIT = 0x1414D3910
HOOK_SOFT_RELEASE = 0x1411C4430
HOOK_SOFT_ASYNC = 0x1414D5A90
HOOK_COMBO_GET = 0x141504AA0
HOOK_OBJ_ADDREF = 0x14141A2A0
HOOK_COMBO_SET = 0x141502DF0
TRACE_REROLL_STORE = 0x144DF0C79  # first cache store (epoch); 0xc81 stores max

MASK64 = (1 << 64) - 1
INT32_MAX = 2147483647
INT32_MIN = -2147483648


def u32(x: int) -> int:
    return x & 0xFFFFFFFF


def i32(x: int) -> int:
    x &= 0xFFFFFFFF
    return x - 0x100000000 if x & 0x80000000 else x


def f32_bits(x: float) -> int:
    return struct.unpack("<I", struct.pack("<f", x))[0]


def f64_bits(x: float) -> int:
    return struct.unpack("<Q", struct.pack("<d", x))[0]


def f32_from_bits(bits: int) -> float:
    return struct.unpack("<f", struct.pack("<I", bits & 0xFFFFFFFF))[0]


def f64_from_bits(bits: int) -> float:
    return struct.unpack("<d", struct.pack("<Q", bits & MASK64))[0]


F32_ONE = f32_bits(1.0)


def clamp_round_index(count: int, round_index: int) -> int:
    """Exact clamp sequence of 0x144de6ab0/0x144de6b00 (int32 wrapping)."""
    if count == 0:
        return -1
    rm1 = i32(round_index - 1)
    cm1 = i32(count - 1)
    if rm1 < cm1:
        r9 = round_index
    else:
        r9 = count
    ecx = i32(r9 - 1)
    idx = ecx if ecx > 0 else 0
    return idx


def round_row_oracle(rows: list[tuple[int, int, int, int]], round_index: int):
    idx = clamp_round_index(len(rows), round_index)
    if idx < 0:
        return DEFAULT_ROW_BYTES, "static_default_row"
    internal, fam_table, fam_max, override = rows[idx]
    raw = struct.pack("<iiii", internal, fam_table, fam_max, override)
    return raw, f"rows[{idx}]"


def round_cost_base_oracle(rows, base: int, round_index: int) -> int:
    idx = clamp_round_index(len(rows), round_index)
    override = 0 if idx < 0 else rows[idx][3]
    return override if override > 0 else i32(base)


def scaler_oracle(amount: float, price_bits: int, diff_bits: int) -> int:
    price = f32_from_bits(price_bits)
    diff = f32_from_bits(diff_bits)
    if not math.isfinite(price) or price < 0.0:
        price = 1.0
    if not math.isfinite(diff) or diff < 0.0:
        diff = 1.0
    # Native: cvtps2pd price; cvtps2pd diff; mulsd price*amount; mulsd *diff
    value = (float(price) * float(amount)) * float(diff)
    if math.isnan(value):
        value = float(INT32_MAX)  # minsd dst=NaN, src=2147483647.0 -> src
    elif value > float(INT32_MAX):
        value = float(INT32_MAX)
    elif value < 0.0:
        value = 0.0
    return int(math.floor(value))


def cvtsd2si_rne_oracle(value: float) -> int:
    if (
        math.isnan(value)
        or value >= 9223372036854775808.0
        or value < -9223372036854775808.0
    ):
        return -9223372036854775808
    return int(round(value))  # Python round() is round-half-to-even


def row_tuple_or_default(level: dict, round_index: int) -> tuple[int, int, int, int]:
    rows = level["rows"]
    idx = clamp_round_index(len(rows), round_index)
    if idx < 0:
        return (0, 0, 10, 0)  # static default row 0x14793b880
    return rows[idx]


def resolve_level_oracle(spec: dict, level_index: int):
    if spec.get("manager_null", False):
        return None
    entries = spec.get("level_entries", [])
    idx = i32(level_index)
    if 1 <= idx <= len(entries):
        return entries[idx - 1]
    return None


def active_diff_oracle(spec: dict, key: str) -> int:
    if not spec.get("manager_null", False):
        entries = spec.get("level_entries", [])
        count = len(entries)
        if count > 1 and i32(spec.get("level_index", 1)) == count:
            return spec["manager_diff"][key]
        if spec.get("flag254", 0) == 1:
            return spec["manager_diff"][key]
    return spec["default_diff"][key]


def fam_table_level_oracle(spec: dict) -> int:
    level_index = i32(spec.get("level_index", 1))
    round_index = i32(spec.get("round_index", 0))
    if not spec.get("manager_null", False):
        entries = spec.get("level_entries", [])
        count = len(entries)
        if count > 1 and level_index == count:
            if i32(round_index + 1) == i32(spec.get("f1dc", 0)) and (
                spec.get("f1e0", 0) & 0xFF
            ) != 0:
                return 4
    level = resolve_level_oracle(spec, level_index)
    if level is not None:
        row = row_tuple_or_default(level, i32(round_index + 1))
        if row[1] > 0:
            return i32(row[1])
    return level_index


def reroll_base_oracle(spec: dict) -> int:
    if not spec.get("progress", True):
        return 10
    level = resolve_level_oracle(spec, spec.get("level_index", 1))
    round_index = i32(spec.get("round_index", 0) + 1)
    if level is None:
        base = 10
    else:
        base = round_cost_base_oracle(level["rows"], level["base"], round_index)
    return base if base >= 0 else 0


def reroll_cost_oracle(spec: dict, fam: dict, count_arg: int):
    base = reroll_base_oracle(spec)
    epoch = i32(fam.get("epoch", 0))
    cache_epoch = i32(fam.get("cache_epoch_field_66c", 0))
    cached_max = i32(fam.get("cached_max", 0))
    ebx = max(i32(count_arg), 0)
    if cache_epoch == epoch and ebx >= cached_max:
        store = False
        delta = i32(ebx - cached_max)
        new_cache_epoch = cache_epoch
        new_cached_max = cached_max
    else:
        store = True
        delta = 0
        new_cache_epoch = epoch
        new_cached_max = ebx
    if spec.get("progress", True):
        diff_bits = active_diff_oracle(spec, "reroll")
    else:
        diff_bits = F32_ONE
    price_bits = fam.get("price_bits", F32_ONE)
    holder = spec.get("holder")
    if holder is None:
        free = 0
    else:
        add, sub = holder
        free = max(i32(i32(add) + i32(sub)), 0)
    effective = max(i32(delta - free), 0)
    base = max(base, 0)
    amount = float(effective) * float(base)
    cost = scaler_oracle(amount, price_bits, diff_bits)
    return {
        "cost": cost,
        "store": store,
        "new_cache_epoch": new_cache_epoch,
        "new_cached_max": new_cached_max,
    }


def alcohol_max_oracle(spec: dict) -> int:
    if not spec.get("progress", True):
        return 12
    round_index = i32(spec.get("round_index", 0) + 1)
    level = resolve_level_oracle(spec, spec.get("level_index", 1))
    if level is None:
        return 12
    diff_bits = active_diff_oracle(spec, "alcohol")
    row = row_tuple_or_default(level, round_index)
    fam_max = i32(row[2])
    mult = f32_from_bits(diff_bits)
    if not math.isfinite(mult) or mult < 0.0:
        mult = 1.0
    # Native: 2*mult (double) * double(famMax) - 0.5; cvtsd2si RNE; sar 1.
    value = (float(mult) + float(mult)) * float(fam_max) - 0.5
    shifted = cvtsd2si_rne_oracle(value) >> 1
    if shifted < 1:
        return 1
    return i32(shifted & 0xFFFFFFFF)


def single_lookup_oracle(level, target) -> int:
    if level is None or target is None:
        return -1
    for resolved, cost in level.get("single", []):
        if resolved is not None and resolved == target:
            return i32(cost)
    return -1


def combo_lookup_oracle(level, target, partner) -> int:
    if level is None or target is None:
        return -1
    for entry in level.get("combo", []):
        disabled, primary, partner_obj, partner_soft_nonzero, cost = entry
        if disabled != 0:
            continue
        if primary is None or primary != target:
            continue
        if partner is not None:
            if partner_obj is not None and partner_obj == partner:
                return i32(cost)
        else:
            if not partner_soft_nonzero:
                return i32(cost)
    return -1


def rule_change_cost_oracle(spec: dict, fam: dict):
    epoch = i32(fam.get("epoch", 0))
    field674 = i32(fam.get("field674", epoch))
    change_count = i32(fam.get("change_count_678", 0))
    epoch_reset = field674 != epoch
    if epoch_reset:
        change_count = 0
    target = fam.get("target")
    partner = fam.get("partner")
    progress = spec.get("progress", True)
    if progress:
        level = resolve_level_oracle(spec, fam_table_level_oracle(spec))
    else:
        level = None
    selected = bool(fam.get("selected_690", 0) != 0 or partner is not None)
    combo_count = len(level.get("combo", [])) if level is not None else 0
    if selected and level is not None and combo_count != 0:
        cached = i32(fam.get("combo_cached_694", -1))
        if cached == -1:
            esi = combo_lookup_oracle(level, target, partner)
        else:
            esi = cached
    else:
        esi = single_lookup_oracle(level, target)
    if progress:
        diff_bits = active_diff_oracle(spec, "change")
    else:
        diff_bits = F32_ONE
    price_bits = fam.get("price_bits", F32_ONE)
    container_set = False
    combo_get_calls = 0
    if esi != -1:
        amount = float(max(i32(esi), 0))
        cost = scaler_oracle(amount, price_bits, diff_bits)
    else:
        had_container = (fam.get("field6c0", 0) & 0xFF) != 0
        if had_container:
            # Hook 0x141504aa0 returns 0; compared with rbp=target pointer.
            combo_get_calls = 1
            container_set = target is not None
        else:
            container_set = True
        if progress:
            level2 = resolve_level_oracle(spec, spec.get("level_index", 1))
            round2 = i32(spec.get("round_index", 0) + 1)
        else:
            level2 = None
            round2 = 1
        if level2 is None:
            base = 10
        else:
            base = round_cost_base_oracle(level2["rows"], level2["base"], round2)
        count = max(i32(change_count + 1), 0)
        base = max(i32(base), 0)
        amount = float(count) * float(base)
        cost = scaler_oracle(amount, price_bits, diff_bits)
    return {
        "cost": cost,
        "esi": esi,
        "epoch_reset": epoch_reset,
        "container_set": container_set,
        "combo_get_calls": combo_get_calls,
        "state": {
            "change_count_678": change_count,
            "field674": epoch,
            "field698": 0 if epoch_reset else i32(fam.get("field698", 0)),
            "field6a0": 0 if epoch_reset else i32(fam.get("field6a0", 0)),
            "field6b0": 0 if epoch_reset else (fam.get("field6b0", 0) & 0xFF),
            "field6a8": 0 if epoch_reset else (fam.get("field6a8", 0) & 0xFF),
            "field6ac": -1 if epoch_reset else i32(fam.get("field6ac", 0)),
            "field6b4": -1 if epoch_reset else i32(fam.get("field6b4", 0)),
        },
    }


# ---------------------------------------------------------------------------
# Unicorn real-body emulator
# ---------------------------------------------------------------------------
STACK_BASE = 0x100000
STACK_SIZE = 0x80000
STACK_TOP = 0x16FFF8
DATA_BASE = 0x300000
DATA_SIZE = 0x1000000
STUB_BASE = 0x2000000
STUB_SIZE = 0x1000
FINITE_STUB = STUB_BASE
SENTINEL = STUB_BASE + 0x100

BOUNDARY_HOOKS = {
    HOOK_PROGRESS: "progress_getter_0x144df17e0 -> fake progress ptr",
    HOOK_FREE_HOLDER: "free_holder_getter_0x144df1a10 -> fake holder ptr",
    HOOK_DEFAULT_DIFF: "default_difficulty_getter_0x144de61c0 -> fake diff ptr",
    HOOK_SOFT_OBJ: "soft_object_resolver_0x1414ae5b0 -> fake map lookup",
    HOOK_CLASS_CDO_RULE: "class_cdo_0x144cfc2d0 -> fake CDO",
    HOOK_CLASS_CDO_LEVEL: "class_cdo_0x144d0c0f0 -> fake CDO",
    HOOK_SOFT_CMP: "soft_object_compare_0x1414c51d0 -> 0",
    HOOK_SOFT_INIT: "soft_object_scratch_init_0x1414d3910 -> noop",
    HOOK_SOFT_RELEASE: "soft_object_scratch_release_0x1411c4430 -> noop",
    HOOK_SOFT_ASYNC: "soft_object_async_load_0x1414d5a90 -> 0",
    HOOK_COMBO_GET: "combo_container_get_0x141504aa0 -> 0",
    HOOK_OBJ_ADDREF: "object_addref_0x14141a2a0 -> noop",
    HOOK_COMBO_SET: "combo_container_set_0x141502df0 -> noop",
}


class NativeEmu:
    def __init__(self, exe_path: Path):
        self.exe_path = Path(exe_path)
        raw = self.exe_path.read_bytes()
        if len(raw) != EXE_SIZE:
            raise RuntimeError(
                f"exe size {len(raw)} != pinned {EXE_SIZE}: {self.exe_path}"
            )
        self.exe_sha256 = hashlib.sha256(raw).hexdigest()
        if self.exe_sha256 != EXE_SHA256:
            raise RuntimeError(
                f"exe sha256 {self.exe_sha256} != pinned {EXE_SHA256}"
            )
        self.pe = pefile.PE(data=raw, fast_load=False)
        if self.pe.OPTIONAL_HEADER.ImageBase != IMAGE_BASE:
            raise RuntimeError("unexpected image base")
        if self.pe.OPTIONAL_HEADER.SizeOfImage != IMAGE_SIZE:
            raise RuntimeError("unexpected SizeOfImage")
        # Pin exact function bodies.
        self.function_pins = {}
        for name, (va, size, expected) in FUNC_PINS.items():
            body = bytes(self.pe.get_data(va - IMAGE_BASE, size))
            if len(body) != size:
                raise RuntimeError(f"short read pinning {name}")
            digest = hashlib.sha256(body).hexdigest()
            if digest != expected:
                raise RuntimeError(
                    f"function pin mismatch {name}@0x{va:x}: {digest} != {expected}"
                )
            self.function_pins[name] = {
                "va": f"0x{va:x}",
                "size": size,
                "sha256": digest,
            }
        default_row = bytes(self.pe.get_data(DEFAULT_ROW_VA - IMAGE_BASE, 16))
        if default_row != DEFAULT_ROW_BYTES:
            raise RuntimeError("static default round row mismatch")
        # Verify IAT slot imports _finite.
        iat_ok = False
        for entry in self.pe.DIRECTORY_ENTRY_IMPORT:
            for imp in entry.imports:
                if imp.address == IAT_FINITE:
                    iat_ok = (imp.name == b"_finite")
        if not iat_ok:
            raise RuntimeError("IAT 0x1468f2910 is not _finite")
        # Verify constants used by CostScaler / AlcoholMax.
        if struct.unpack("<f", bytes(self.pe.get_data(CONST_F32_ONE - IMAGE_BASE, 4)))[0] != 1.0:
            raise RuntimeError("constant 0x146926338 != 1.0f")
        if struct.unpack("<d", bytes(self.pe.get_data(CONST_F64_HALF - IMAGE_BASE, 8)))[0] != 0.5:
            raise RuntimeError("constant 0x146926380 != 0.5")
        if struct.unpack("<d", bytes(self.pe.get_data(CONST_F64_INT32_MAX - IMAGE_BASE, 8)))[0] != 2147483647.0:
            raise RuntimeError("constant 0x14695a190 != 2147483647.0")
        # 0x1489189c0 lives in uninitialized .data (virtual size beyond raw
        # data), so the PE loader supplies zero; the addref branch at
        # 0x144df155b is therefore not taken.
        self.raw = None  # release 151 MB file buffer
        del raw

        self.uc = Uc(UC_ARCH_X86, UC_MODE_64)
        self.uc.mem_map(STACK_BASE, STACK_SIZE, UC_PROT_ALL)
        self.uc.mem_map(DATA_BASE, DATA_SIZE, UC_PROT_ALL)
        self.uc.mem_map(STUB_BASE, STUB_SIZE, UC_PROT_ALL)
        self.mapped_pages: set[int] = set()
        self.uc.hook_add(UC_HOOK_MEM_INVALID, self._hook_invalid_mem)
        # Stubs: _finite and sentinel are `ret` instructions.
        self.uc.mem_write(FINITE_STUB, b"\xc3")
        self.uc.mem_write(SENTINEL, b"\xc3")
        # Patch IAT slot to the in-memory _finite stub.
        self.map_page(IAT_FINITE)
        self.uc.mem_write(IAT_FINITE, struct.pack("<Q", FINITE_STUB))
        # Patch boundary hooks to `ret` and register address-scoped callbacks.
        for addr in BOUNDARY_HOOKS:
            self.map_page(addr)
            self.uc.mem_write(addr, b"\xc3")
        self.uc.hook_add(UC_HOOK_CODE, self._cb_finite, begin=FINITE_STUB, end=FINITE_STUB)
        self.uc.hook_add(UC_HOOK_CODE, self._cb_sentinel, begin=SENTINEL, end=SENTINEL)
        self.uc.hook_add(UC_HOOK_CODE, self._cb_progress, begin=HOOK_PROGRESS, end=HOOK_PROGRESS)
        self.uc.hook_add(UC_HOOK_CODE, self._cb_holder, begin=HOOK_FREE_HOLDER, end=HOOK_FREE_HOLDER)
        self.uc.hook_add(UC_HOOK_CODE, self._cb_default_diff, begin=HOOK_DEFAULT_DIFF, end=HOOK_DEFAULT_DIFF)
        self.uc.hook_add(UC_HOOK_CODE, self._cb_soft_obj, begin=HOOK_SOFT_OBJ, end=HOOK_SOFT_OBJ)
        self.uc.hook_add(UC_HOOK_CODE, self._cb_cdo, begin=HOOK_CLASS_CDO_RULE, end=HOOK_CLASS_CDO_RULE)
        self.uc.hook_add(UC_HOOK_CODE, self._cb_cdo, begin=HOOK_CLASS_CDO_LEVEL, end=HOOK_CLASS_CDO_LEVEL)
        self.uc.hook_add(UC_HOOK_CODE, self._cb_zero, begin=HOOK_SOFT_CMP, end=HOOK_SOFT_CMP)
        self.uc.hook_add(UC_HOOK_CODE, self._cb_noop, begin=HOOK_SOFT_INIT, end=HOOK_SOFT_INIT)
        self.uc.hook_add(UC_HOOK_CODE, self._cb_noop, begin=HOOK_SOFT_RELEASE, end=HOOK_SOFT_RELEASE)
        self.uc.hook_add(UC_HOOK_CODE, self._cb_zero, begin=HOOK_SOFT_ASYNC, end=HOOK_SOFT_ASYNC)
        self.uc.hook_add(UC_HOOK_CODE, self._cb_combo_get, begin=HOOK_COMBO_GET, end=HOOK_COMBO_GET)
        self.uc.hook_add(UC_HOOK_CODE, self._cb_noop, begin=HOOK_OBJ_ADDREF, end=HOOK_OBJ_ADDREF)
        self.uc.hook_add(UC_HOOK_CODE, self._cb_combo_set, begin=HOOK_COMBO_SET, end=HOOK_COMBO_SET)
        self.uc.hook_add(UC_HOOK_CODE, self._cb_trace_store, begin=TRACE_REROLL_STORE, end=TRACE_REROLL_STORE)

        self.alloc_ptr = DATA_BASE + 0x1000
        self.progress_by_this: dict[int, int] = {}
        self.holder_by_this: dict[int, int] = {}
        self.soft_obj_map: dict[int, int] = {}
        self.default_diff_ptr = 0
        self.cdo_ptr = 0
        self.cache_store_hits = 0
        self.combo_set_calls = 0
        self.combo_get_calls = 0
        self.hook_hit_counts = {
            f"0x{addr:x}": 0 for addr in sorted(BOUNDARY_HOOKS)
        }
        self.finite_hits = 0
        self.trace_store_total = 0
        self.call_count = 0

    # -- memory helpers --------------------------------------------------
    def map_page(self, va: int) -> None:
        page = va & ~0xFFF
        if page in self.mapped_pages:
            return
        if not (IMAGE_BASE <= page < IMAGE_BASE + IMAGE_SIZE):
            raise RuntimeError(f"address outside image: 0x{va:x}")
        self.uc.mem_map(page, 0x1000, UC_PROT_ALL)
        rva = page - IMAGE_BASE
        data = bytes(self.pe.get_data(rva, 0x1000))
        if len(data) < 0x1000:
            data += b"\x00" * (0x1000 - len(data))
        self.uc.mem_write(page, data)
        self.mapped_pages.add(page)

    def _hook_invalid_mem(self, uc, access, address, size, value, user_data):
        try:
            if IMAGE_BASE <= address < IMAGE_BASE + IMAGE_SIZE:
                self.map_page(address)
                if (address + size - 1) & ~0xFFF != address & ~0xFFF:
                    self.map_page(address + size - 1)
                return True
        except Exception as exc:  # pragma: no cover
            sys.stderr.write(f"invalid-memory handler failed at 0x{address:x}: {exc}\n")
        return False

    def alloc(self, size: int, align: int = 16) -> int:
        addr = (self.alloc_ptr + align - 1) & ~(align - 1)
        self.alloc_ptr = addr + max(size, 1)
        if self.alloc_ptr >= DATA_BASE + DATA_SIZE:
            raise RuntimeError("fake data arena exhausted")
        return addr

    def w8(self, addr: int, val: int) -> None:
        self.uc.mem_write(addr, bytes([val & 0xFF]))

    def w32(self, addr: int, val: int) -> None:
        self.uc.mem_write(addr, struct.pack("<I", val & 0xFFFFFFFF))

    def w64(self, addr: int, val: int) -> None:
        self.uc.mem_write(addr, struct.pack("<Q", val & MASK64))

    def wf32(self, addr: int, bits: int) -> None:
        self.w32(addr, bits)

    def r8(self, addr: int) -> int:
        return bytes(self.uc.mem_read(addr, 1))[0]

    def r32(self, addr: int) -> int:
        return struct.unpack("<I", bytes(self.uc.mem_read(addr, 4)))[0]

    def ri32(self, addr: int) -> int:
        return i32(self.r32(addr))

    def r64(self, addr: int) -> int:
        return struct.unpack("<Q", bytes(self.uc.mem_read(addr, 8)))[0]

    def read(self, addr: int, size: int) -> bytes:
        return bytes(self.uc.mem_read(addr, size))

    # -- hook callbacks --------------------------------------------------
    def _hit(self, address: int) -> None:
        self.hook_hit_counts[f"0x{address:x}"] += 1

    def _cb_finite(self, uc, address, size, user_data):
        self.finite_hits += 1
        bits = uc.reg_read(UC_X86_REG_XMM0) & MASK64
        uc.reg_write(UC_X86_REG_RAX, 1 if math.isfinite(f64_from_bits(bits)) else 0)

    def _cb_sentinel(self, uc, address, size, user_data):
        uc.emu_stop()

    def _cb_progress(self, uc, address, size, user_data):
        self._hit(address)
        rcx = uc.reg_read(UC_X86_REG_RCX)
        uc.reg_write(UC_X86_REG_RAX, self.progress_by_this.get(rcx, 0))

    def _cb_holder(self, uc, address, size, user_data):
        self._hit(address)
        rcx = uc.reg_read(UC_X86_REG_RCX)
        uc.reg_write(UC_X86_REG_RAX, self.holder_by_this.get(rcx, 0))

    def _cb_default_diff(self, uc, address, size, user_data):
        self._hit(address)
        uc.reg_write(UC_X86_REG_RAX, self.default_diff_ptr)

    def _cb_soft_obj(self, uc, address, size, user_data):
        self._hit(address)
        rcx = uc.reg_read(UC_X86_REG_RCX)
        uc.reg_write(UC_X86_REG_RAX, self.soft_obj_map.get(rcx, 0))

    def _cb_cdo(self, uc, address, size, user_data):
        self._hit(address)
        uc.reg_write(UC_X86_REG_RAX, self.cdo_ptr)

    def _cb_zero(self, uc, address, size, user_data):
        self._hit(address)
        uc.reg_write(UC_X86_REG_RAX, 0)

    def _cb_noop(self, uc, address, size, user_data):
        self._hit(address)

    def _cb_combo_get(self, uc, address, size, user_data):
        self._hit(address)
        self.combo_get_calls += 1
        uc.reg_write(UC_X86_REG_RAX, 0)

    def _cb_combo_set(self, uc, address, size, user_data):
        self._hit(address)
        self.combo_set_calls += 1

    def _cb_trace_store(self, uc, address, size, user_data):
        self.cache_store_hits += 1
        self.trace_store_total += 1

    # -- function invocation --------------------------------------------
    def call(
        self,
        va: int,
        *,
        rcx: int = 0,
        rdx: int = 0,
        r8: int = 0,
        r9: int = 0,
        xmm0: int = 0,
        xmm1: int = 0,
        xmm2: int = 0,
    ) -> int:
        uc = self.uc
        uc.mem_write(STACK_TOP, struct.pack("<Q", SENTINEL))
        uc.reg_write(UC_X86_REG_RSP, STACK_TOP)
        uc.reg_write(UC_X86_REG_RCX, rcx & MASK64)
        uc.reg_write(UC_X86_REG_RDX, rdx & MASK64)
        uc.reg_write(UC_X86_REG_R8, r8 & MASK64)
        uc.reg_write(UC_X86_REG_R9, r9 & MASK64)
        uc.reg_write(UC_X86_REG_XMM0, xmm0 & ((1 << 128) - 1))
        uc.reg_write(UC_X86_REG_XMM1, xmm1 & ((1 << 128) - 1))
        uc.reg_write(UC_X86_REG_XMM2, xmm2 & ((1 << 128) - 1))
        uc.reg_write(UC_X86_REG_MXCSR, 0x1F80)
        self.cache_store_hits = 0
        self.combo_set_calls = 0
        self.combo_get_calls = 0
        self.call_count += 1
        try:
            uc.emu_start(va, SENTINEL, count=2_000_000)
        except UcError as exc:
            rip = uc.reg_read(UC_X86_REG_RIP)
            rsp = uc.reg_read(UC_X86_REG_RSP)
            raise RuntimeError(
                f"unicorn error at 0x{rip:x} (entry 0x{va:x}, rsp 0x{rsp:x}): {exc}"
            ) from exc
        if uc.reg_read(UC_X86_REG_RIP) != SENTINEL:
            raise RuntimeError(
                f"emulation stopped early at 0x{uc.reg_read(UC_X86_REG_RIP):x}"
            )
        return uc.reg_read(UC_X86_REG_RAX)

    def call_i32(self, va: int, **kwargs) -> int:
        return i32(self.call(va, **kwargs))


# ---------------------------------------------------------------------------
# Fake world builder (mirrors the abstract spec used by the Python oracle)
# ---------------------------------------------------------------------------
class FakeWorld:
    def __init__(self, emu: NativeEmu, spec: dict):
        self.emu = emu
        self.spec = spec
        self.token_addrs: dict = {}
        self.level_meta: dict[int, dict] = {}
        self.manager_levels: dict[int, int] = {}
        emu.progress_by_this = {}
        emu.holder_by_this = {}
        emu.soft_obj_map = {}
        # Fake CDO / class descriptor: all fake objects pass the class check.
        self.cdo = emu.alloc(0x100)
        self.class_arr = emu.alloc(0x40)
        self.class_desc = emu.alloc(0x60)
        emu.w64(self.class_desc + 0x30, self.class_arr)
        emu.w32(self.class_desc + 0x38, 1)
        emu.w64(self.class_arr, self.cdo + 0x30)
        emu.w32(self.cdo + 0x38, 0)
        emu.w64(self.cdo + 0x10, self.class_desc)
        emu.cdo_ptr = self.cdo
        # Default difficulty modifiers object (returned by hooked 0x144de61c0).
        self.default_diff = emu.alloc(0x80)
        self._write_diff(self.default_diff, spec["default_diff"])
        emu.default_diff_ptr = self.default_diff
        # Manager with 1-based level entries and embedded modifiers at +0x40.
        self.manager = 0
        if not spec.get("manager_null", False):
            entries_spec = spec.get("level_entries", [])
            manager = emu.alloc(0x200)
            entries_addr = 0
            if entries_spec:
                entries_addr = emu.alloc(0x28 * len(entries_spec))
                for i, level_spec in enumerate(entries_spec):
                    if level_spec is not None:
                        entry = entries_addr + i * 0x28
                        level_addr = self._build_level(level_spec)
                        emu.w64(entry, 1)
                        emu.soft_obj_map[entry] = level_addr
                        self.manager_levels[i + 1] = level_addr
            emu.w64(manager + 0x118, entries_addr)
            emu.w32(manager + 0x120, len(entries_spec))
            self._write_diff(manager + 0x40, spec["manager_diff"])
            self.manager = manager
        # Progress subsystem context.
        self.ctx = 0
        if spec.get("progress", True):
            ctx = emu.alloc(0x300)
            emu.w64(ctx + 0x2D0, self.manager)
            emu.w32(ctx + 0x19C, i32(spec.get("level_index", 1)))
            emu.w32(ctx + 0x274, i32(spec.get("round_index", 0)))
            emu.w8(ctx + 0x254, spec.get("flag254", 0))
            emu.w32(ctx + 0x1DC, i32(spec.get("f1dc", 0)))
            emu.w8(ctx + 0x1E0, spec.get("f1e0", 0))
            self.ctx = ctx
        # Free-reroll holder object.
        self.holder = 0
        holder_spec = spec.get("holder")
        if holder_spec is not None:
            add, sub = holder_spec
            holder = emu.alloc(0x300)
            emu.w32(holder + 0x2B4, i32(add))
            emu.w32(holder + 0x24C, i32(sub))
            self.holder = holder
        # Fam rule object (the `this` argument).
        self.fam = 0
        fam = spec.get("fam")
        if fam is not None:
            fam_addr = emu.alloc(0x700)
            epoch = i32(fam.get("epoch", 0))
            emu.w32(fam_addr + 0x37C, epoch)
            emu.w32(fam_addr + 0x674, i32(fam.get("field674", epoch)))
            emu.w32(fam_addr + 0x678, i32(fam.get("change_count_678", 0)))
            emu.w32(fam_addr + 0x66C, i32(fam.get("cache_epoch_field_66c", 0)))
            emu.w32(fam_addr + 0x670, i32(fam.get("cached_max", 0)))
            emu.wf32(fam_addr + 0x39C, fam.get("price_bits", F32_ONE))
            target = fam.get("target")
            emu.w64(fam_addr + 0x680, self._token_addr(target) if target is not None else 0)
            partner = fam.get("partner")
            emu.w64(fam_addr + 0x688, self._token_addr(partner) if partner is not None else 0)
            emu.w8(fam_addr + 0x690, fam.get("selected_690", 0))
            emu.w32(fam_addr + 0x694, i32(fam.get("combo_cached_694", -1)))
            emu.w64(fam_addr + 0x698, fam.get("field698", 0))
            emu.w64(fam_addr + 0x6A0, fam.get("field6a0", 0))
            emu.w8(fam_addr + 0x6A8, fam.get("field6a8", 0))
            emu.w32(fam_addr + 0x6AC, i32(fam.get("field6ac", 0)))
            emu.w8(fam_addr + 0x6B0, fam.get("field6b0", 0))
            emu.w32(fam_addr + 0x6B4, i32(fam.get("field6b4", 0)))
            emu.w64(fam_addr + 0x6B8, fam.get("field6b8", 0))
            emu.w8(fam_addr + 0x6C0, fam.get("field6c0", 0))
            emu.progress_by_this[fam_addr] = self.ctx
            emu.holder_by_this[fam_addr] = self.holder
            self.fam = fam_addr

    def _write_diff(self, addr: int, diff: dict) -> None:
        self.emu.wf32(addr + 0x34, diff["reroll"])
        self.emu.wf32(addr + 0x38, diff["change"])
        self.emu.wf32(addr + 0x48, diff["alcohol"])

    def _token_addr(self, token) -> int:
        if token in self.token_addrs:
            return self.token_addrs[token]
        addr = self.emu.alloc(0x20)
        self.emu.w64(addr + 0x10, self.class_desc)
        self.token_addrs[token] = addr
        return addr

    def _build_level(self, level_spec: dict) -> int:
        emu = self.emu
        rows = level_spec["rows"]
        rows_addr = 0
        if rows:
            rows_addr = emu.alloc(16 * len(rows))
            for i, (internal, fam_table, fam_max, override) in enumerate(rows):
                emu.uc.mem_write(
                    rows_addr + i * 16,
                    struct.pack("<iiii", internal, fam_table, fam_max, override),
                )
        single = level_spec.get("single", [])
        single_addr = 0
        if single:
            single_addr = emu.alloc(0x38 * len(single))
            for i, (resolved_token, cost) in enumerate(single):
                elem = single_addr + i * 0x38
                emu.w32(elem + 0x30, i32(cost))
                if resolved_token is not None:
                    # Real 0x144df0840 resolves the soft pointer at elem+0
                    # (mov rcx, rbx at 0x144df08b3).
                    emu.soft_obj_map[elem] = self._token_addr(resolved_token)
        combo = level_spec.get("combo", [])
        combo_addr = 0
        if combo:
            combo_addr = emu.alloc(0x68 * len(combo))
            for i, entry in enumerate(combo):
                disabled, primary, partner_obj, partner_soft_nonzero, cost = entry
                elem = combo_addr + i * 0x68
                emu.w8(elem, disabled)
                if primary is not None:
                    emu.soft_obj_map[elem + 8] = self._token_addr(primary)
                if partner_obj is not None:
                    emu.soft_obj_map[elem + 0x30] = self._token_addr(partner_obj)
                emu.w64(elem + 0x38, 1 if partner_soft_nonzero else 0)
                emu.w32(elem + 0x60, i32(cost))
        level_addr = emu.alloc(0x200)
        emu.w64(level_addr + 0x10, self.class_desc)
        emu.w64(level_addr + 0x30, rows_addr)
        emu.w32(level_addr + 0x38, len(rows))
        emu.w32(level_addr + 0x50, i32(level_spec["base"]))
        emu.w64(level_addr + 0x138, single_addr)
        emu.w32(level_addr + 0x140, len(single))
        emu.w64(level_addr + 0x150, combo_addr)
        emu.w32(level_addr + 0x158, len(combo))
        self.level_meta[level_addr] = {
            "rows_addr": rows_addr,
            "rows": rows,
            "base": i32(level_spec["base"]),
        }
        return level_addr


# ---------------------------------------------------------------------------
# Vector collection
# ---------------------------------------------------------------------------
def diff_spec(reroll: int = F32_ONE, change: int = F32_ONE, alcohol: int = F32_ONE) -> dict:
    return {"reroll": reroll, "change": change, "alcohol": alcohol}


def base_spec(level_entries=None, **over) -> dict:
    spec = {
        "progress": True,
        "manager_null": False,
        "level_entries": level_entries if level_entries is not None else [],
        "manager_diff": diff_spec(),
        "default_diff": diff_spec(),
        "level_index": 1,
        "round_index": 0,
        "flag254": 0,
        "f1dc": 0,
        "f1e0": 0,
        "holder": None,
    }
    spec.update(over)
    return spec


class Collector:
    def __init__(self):
        self.groups: dict[str, list] = {}
        self.mismatches: list[dict] = []
        self.checks = 0

    def add(self, group: str, inputs: dict, native, oracle) -> None:
        self.checks += 1
        record = {"inputs": inputs, "native": native, "oracle": oracle}
        ok = native == oracle
        record["match"] = ok
        if not ok:
            self.mismatches.append({"group": group, "record": record})
        self.groups.setdefault(group, []).append(record)


def load_cooked_levels():
    raw = json.loads(RAW_LEVELS_PATH.read_text(encoding="utf-8"))
    dossier = json.loads(DOSSIER_PATH.read_text(encoding="utf-8"))
    dossier_by_name = {
        x["name"]: x for x in dossier["data_evidence"]["game_levels"]
    }
    levels = []
    for asset in raw["assets"]:
        name = asset["name"]
        props = asset["properties"]
        d = dossier_by_name[name]
        rows = []
        for r in props["Rounds"]:
            rows.append(
                (
                    int(r["InternalLevel"]),
                    int(r["FamTableLevel"]),
                    int(r["FamAlcoholMax"]),
                    int(r["RerollCostBaseOverride"]),
                )
            )
        base = props.get("RerollCostBase")
        base_source = "raw"
        if base is None:
            base = d["reroll_cost_base"]
            base_source = "dossier"
        elif int(base) != int(d["reroll_cost_base"]):
            raise RuntimeError(f"{name}: raw base {base} != dossier {d['reroll_cost_base']}")
        level_index = props.get("LevelIndex")
        if level_index is None:
            level_index = d["level_index"]
        if int(level_index) != int(d["level_index"]):
            raise RuntimeError(f"{name}: raw level index mismatch")
        levels.append(
            {
                "name": name,
                "level_index": int(level_index),
                "base": int(base),
                "base_source": base_source,
                "rows": rows,
            }
        )
    levels.sort(key=lambda x: x["level_index"])
    if [len(lv["rows"]) for lv in levels] != [3, 3, 3, 3, 99]:
        raise RuntimeError("unexpected cooked round counts")
    return levels


def single_level_entries(level_index: int, level_spec: dict, count: int | None = None):
    n = count if count is not None else level_index
    entries = [None] * n
    if 1 <= level_index <= n:
        entries[level_index - 1] = level_spec
    return entries


def gen_round_vectors(emu: NativeEmu, levels: list[dict], col: Collector) -> None:
    for lv in levels:
        spec = base_spec(manager_null=True, progress=False)
        world = FakeWorld(emu, spec)
        level_spec = {"rows": lv["rows"], "base": lv["base"]}
        level_addr = world._build_level(level_spec)
        meta = world.level_meta[level_addr]
        count = len(lv["rows"])
        rounds = list(range(1, count + 1))
        rounds += [0, -5, INT32_MIN, INT32_MAX, count, count + 1]
        for ri in rounds:
            kind = "cooked" if 1 <= ri <= count else "edge"
            native_cost = emu.call_i32(0x144DE6AB0, rcx=level_addr, rdx=ri)
            oracle_cost = round_cost_base_oracle(lv["rows"], lv["base"], ri)
            col.add(
                "get_round_cost_base",
                {"level": lv["level_index"], "round": ri, "kind": kind,
                 "base": lv["base"], "base_source": lv["base_source"]},
                native_cost,
                oracle_cost,
            )
            native_ptr = emu.call(0x144DE6B00, rcx=level_addr, rdx=ri)
            idx = clamp_round_index(count, ri)
            if idx < 0:
                expected_ptr = DEFAULT_ROW_VA
                expected_raw = DEFAULT_ROW_BYTES
                row_kind = "static_default_row"
            else:
                expected_ptr = meta["rows_addr"] + idx * 16
                expected_raw = struct.pack("<iiii", *lv["rows"][idx])
                row_kind = f"rows[{idx}]"
            native_raw = emu.read(native_ptr, 16)
            native_rec = {
                "ptr": f"0x{native_ptr:x}",
                "row": list(struct.unpack("<iiii", native_raw)),
            }
            oracle_rec = {
                "ptr": f"0x{expected_ptr:x}",
                "row": list(struct.unpack("<iiii", expected_raw)),
            }
            col.add(
                "get_round_data",
                {"level": lv["level_index"], "round": ri, "kind": kind,
                 "expected_row": row_kind},
                native_rec,
                oracle_rec,
            )
    # Synthetic levels: count==0 default row, negative base, overrides.
    synthetic = [
        ("count0_base37", [], 37, [1, 0, -1, INT32_MIN, INT32_MAX]),
        ("neg_base_no_override", [(0, 0, 5, 0), (1, 2, 7, -5), (2, 3, 9, 0)], -7,
         [1, 2, 3, 4, 0, INT32_MIN]),
        ("overrides_pos", [(0, 0, 5, 42), (1, 2, 7, 7), (2, 3, 9, 0)], 33,
         [1, 2, 3, 4, 0, INT32_MIN]),
    ]
    for label, rows, base, test_rounds in synthetic:
        spec = base_spec(manager_null=True, progress=False)
        world = FakeWorld(emu, spec)
        level_addr = world._build_level({"rows": rows, "base": base})
        meta = world.level_meta[level_addr]
        for ri in test_rounds:
            native_cost = emu.call_i32(0x144DE6AB0, rcx=level_addr, rdx=ri)
            oracle_cost = round_cost_base_oracle(rows, base, ri)
            col.add(
                "get_round_cost_base",
                {"synthetic": label, "round": ri, "base": base, "count": len(rows)},
                native_cost,
                oracle_cost,
            )
            native_ptr = emu.call(0x144DE6B00, rcx=level_addr, rdx=ri)
            idx = clamp_round_index(len(rows), ri)
            if idx < 0:
                expected_ptr = DEFAULT_ROW_VA
                expected_raw = DEFAULT_ROW_BYTES
            else:
                expected_ptr = meta["rows_addr"] + idx * 16
                expected_raw = struct.pack("<iiii", *rows[idx])
            native_raw = emu.read(native_ptr, 16)
            col.add(
                "get_round_data",
                {"synthetic": label, "round": ri, "count": len(rows)},
                {"ptr": f"0x{native_ptr:x}", "row": list(struct.unpack("<iiii", native_raw))},
                {"ptr": f"0x{expected_ptr:x}", "row": list(struct.unpack("<iiii", expected_raw))},
            )


def gen_reroll_base_vectors(emu: NativeEmu, levels: list[dict], col: Collector) -> None:
    for lv in levels:
        level_spec = {"rows": lv["rows"], "base": lv["base"]}
        spec = base_spec(
            level_entries=single_level_entries(lv["level_index"], level_spec),
            level_index=lv["level_index"],
            round_index=0,
            fam={},
        )
        world = FakeWorld(emu, spec)
        count = len(lv["rows"])
        round_indices = [ri - 1 for ri in range(1, count + 1)]
        round_indices += [-1, -5, INT32_MAX, INT32_MIN, count, count + 1]
        for ridx in round_indices:
            emu.w32(world.ctx + 0x274, i32(ridx))
            spec["round_index"] = ridx
            native = emu.call_i32(0x144DF0F90, rcx=world.fam)
            oracle = reroll_base_oracle(spec)
            col.add(
                "get_reroll_base_cost",
                {"level": lv["level_index"], "round_index_0based": ridx},
                native,
                oracle,
            )
    # Special resolver/fallback/negative-base cases.
    neg_level = {"rows": [(0, 0, 5, 0), (1, 1, 6, 0)], "base": -7}
    cases = [
        ("progress_null", base_spec(progress=False, fam={})),
        ("manager_null", base_spec(manager_null=True, level_entries=[None], fam={})),
        ("level_index_out_of_range",
         base_spec(level_entries=single_level_entries(5, {"rows": [(0, 0, 5, 0)], "base": 50}, count=5),
                   level_index=9, fam={})),
        ("negative_base_clamped",
         base_spec(level_entries=single_level_entries(1, neg_level), level_index=1,
                   round_index=0, fam={})),
        ("negative_base_override_positive",
         base_spec(level_entries=single_level_entries(1, {"rows": [(0, 0, 5, 25)], "base": -7}),
                   level_index=1, round_index=0, fam={})),
    ]
    for label, spec in cases:
        world = FakeWorld(emu, spec)
        native = emu.call_i32(0x144DF0F90, rcx=world.fam)
        oracle = reroll_base_oracle(spec)
        col.add("get_reroll_base_cost", {"case": label}, native, oracle)


def make_wspec_builder(levels: list[dict]):
    level_specs = {
        lv["level_index"]: {"rows": lv["rows"], "base": lv["base"]} for lv in levels
    }

    def wspec(level_index=1, round_index=0, entries_count=None,
              manager_diff=None, default_diff=None, level_override=None, **over):
        n = entries_count if entries_count is not None else max(1, level_index)
        entries = [None] * n
        if 1 <= level_index <= n:
            entries[level_index - 1] = (
                level_override if level_override is not None
                else level_specs[level_index]
            )
        md = manager_diff if manager_diff is not None else (
            default_diff if default_diff is not None else diff_spec()
        )
        dd = default_diff if default_diff is not None else diff_spec()
        return base_spec(
            level_entries=entries, level_index=level_index,
            round_index=round_index, manager_diff=md, default_diff=dd, **over,
        )

    return wspec


def run_reroll_case(emu: NativeEmu, col: Collector, label: str, spec: dict,
                    fam: dict, count_arg: int) -> None:
    spec = dict(spec)
    spec["fam"] = fam
    world = FakeWorld(emu, spec)
    rax = emu.call(0x144DF0C30, rcx=world.fam, rdx=count_arg)
    native = {
        "cost": i32(rax),
        "store": emu.cache_store_hits > 0,
        "cache_epoch_66c": emu.ri32(world.fam + 0x66C),
        "cached_max_670": emu.ri32(world.fam + 0x670),
    }
    o = reroll_cost_oracle(spec, fam, count_arg)
    oracle = {
        "cost": o["cost"],
        "store": o["store"],
        "cache_epoch_66c": o["new_cache_epoch"],
        "cached_max_670": o["new_cached_max"],
    }
    inputs = {
        "case": label,
        "count_arg": count_arg,
        "epoch_37c": i32(fam.get("epoch", 0)),
        "cache_epoch_field_66c": i32(fam.get("cache_epoch_field_66c", 0)),
        "cached_max_670": i32(fam.get("cached_max", 0)),
        "level_index": spec.get("level_index", 1),
        "round_index_0based": spec.get("round_index", 0),
        "price_bits": f"0x{fam.get('price_bits', F32_ONE):08x}",
        "manager_reroll_bits": f"0x{spec['manager_diff']['reroll']:08x}",
        "default_reroll_bits": f"0x{spec['default_diff']['reroll']:08x}",
        "entries_count": 0 if spec.get("manager_null") else len(spec.get("level_entries", [])),
    }
    if spec.get("holder") is not None:
        inputs["free_holder_add_sub"] = [i32(spec["holder"][0]), i32(spec["holder"][1])]
    if spec.get("progress") is False:
        inputs["progress_null"] = True
    if spec.get("manager_null", False):
        inputs["manager_null"] = True
    if spec.get("flag254", 0):
        inputs["flag254"] = spec["flag254"]
    col.add("get_reroll_cost", inputs, native, oracle)


def gen_reroll_cost_vectors(emu: NativeEmu, levels: list[dict], col: Collector) -> None:
    wspec = make_wspec_builder(levels)
    P125 = f32_bits(1.25)
    P15 = f32_bits(1.5)
    P25 = f32_bits(2.5)
    P05 = f32_bits(0.5)
    P2 = f32_bits(2.0)
    P3 = f32_bits(3.0)
    P100 = f32_bits(100.0)
    P_TINY = f32_bits(0.0999)
    NAN = f32_bits(float("nan"))
    INF = f32_bits(float("inf"))
    NEG_INF = f32_bits(float("-inf"))
    NEG1 = f32_bits(-1.0)
    NEG2 = f32_bits(-2.0)
    NEG_ZERO = f32_bits(-0.0)
    ZERO = f32_bits(0.0)

    def f(epoch=0, cache_epoch_field_66c=0, cached_max=0, price_bits=F32_ONE, **over):
        d = {
            "epoch": epoch,
            "cache_epoch_field_66c": cache_epoch_field_66c,
            "cached_max": cached_max,
            "price_bits": price_bits,
        }
        d.update(over)
        return d

    cases = [
        ("epoch_mismatch_store",
         wspec(1, 0), f(2, 1, 3), 5),
        ("same_epoch_count_lt_cached",
         wspec(1, 0), f(2, 2, 5), 3),
        ("same_epoch_count_eq_cached_D1_no_store",
         wspec(1, 0), f(2, 2, 5), 5),
        ("same_epoch_count_gt_cached_D1_no_store",
         wspec(1, 0), f(2, 2, 5), 7),
        ("same_epoch_gt_cached_base60_L5R11",
         wspec(5, 10, entries_count=5), f(1, 1, 5), 7),
        ("epoch_mismatch_count_gt_cached",
         wspec(1, 0), f(2, 1, 5), 7),
        ("negative_count_lt_cached",
         wspec(1, 0), f(1, 1, 2), -3),
        ("negative_count_eq_cached0",
         wspec(1, 0), f(1, 1, 0), -3),
        ("zero_count_eq_cached0",
         wspec(1, 0), f(0, 0, 0), 0),
        ("intmin_count",
         wspec(1, 0), f(1, 1, 0), INT32_MIN),
        ("free_rerolls_3",
         wspec(1, 0, holder=(2, 1)), f(1, 1, 4), 10),
        ("free_rerolls_3_base60",
         wspec(5, 10, entries_count=5, holder=(2, 1)), f(1, 1, 4), 10),
        ("free_exceeds_delta",
         wspec(1, 0, holder=(2, 3)), f(1, 1, 4), 6),
        ("free_negative_sum_clamped",
         wspec(1, 0, holder=(-2, -3)), f(1, 1, 4), 6),
        ("free_overflow_wrap_negative",
         wspec(1, 0, holder=(0x7FFFFFFF, 1)), f(1, 1, 4), 6),
        ("holder_null",
         wspec(1, 0), f(1, 1, 4), 6),
        ("progress_null_epoch_mismatch",
         wspec(1, 0, progress=False), f(1, 0, 0), 2),
        ("progress_null_delta1",
         wspec(1, 0, progress=False), f(1, 1, 0), 1),
        ("progress_null_price2_default3_uses_1",
         wspec(1, 0, progress=False,
               manager_diff=diff_spec(reroll=P3),
               default_diff=diff_spec(reroll=P3)),
         f(1, 1, 0, price_bits=P2), 2),
        ("resolver_null_level9",
         wspec(9, 0, entries_count=5), f(1, 1, 0), 1),
        ("manager_null",
         wspec(1, 0, manager_null=True), f(1, 1, 0), 3),
        ("negative_base_clamped",
         wspec(1, 0, entries_count=1,
               level_override={"rows": [(0, 0, 5, 0)], "base": -7}),
         f(1, 1, 0), 3),
        ("price_1_25_floor",
         wspec(1, 0), f(1, 1, 0, price_bits=P125), 1),
        ("price_0_5_diff_0_5_floor",
         wspec(1, 0, default_diff=diff_spec(reroll=P05)),
         f(1, 1, 0, price_bits=P05), 3),
        ("price_2_5_diff_1_5_base20",
         wspec(2, 0, entries_count=2, manager_diff=diff_spec(reroll=P15),
               default_diff=diff_spec(reroll=P15)),
         f(1, 1, 0, price_bits=P25), 2),
        ("price_negative_fallback",
         wspec(1, 0, default_diff=diff_spec(reroll=P15)),
         f(1, 1, 0, price_bits=NEG2), 2),
        ("price_nan_fallback",
         wspec(1, 0, default_diff=diff_spec(reroll=P2)),
         f(1, 1, 0, price_bits=NAN), 2),
        ("price_inf_fallback",
         wspec(1, 0), f(1, 1, 0, price_bits=INF), 2),
        ("diff_negative_fallback",
         wspec(1, 0, default_diff=diff_spec(reroll=NEG1)),
         f(1, 1, 0, price_bits=P15), 2),
        ("diff_nan_fallback",
         wspec(1, 0, default_diff=diff_spec(reroll=NAN)),
         f(1, 1, 0), 2),
        ("diff_inf_fallback",
         wspec(1, 0, default_diff=diff_spec(reroll=INF)),
         f(1, 1, 0), 2),
        ("diff_neg_inf_fallback",
         wspec(1, 0, default_diff=diff_spec(reroll=NEG_INF)),
         f(1, 1, 0), 2),
        ("diff_zero",
         wspec(1, 0, default_diff=diff_spec(reroll=ZERO)),
         f(1, 1, 0), 2),
        ("price_neg_zero",
         wspec(1, 0), f(1, 1, 0, price_bits=NEG_ZERO), 2),
        ("tiny_product_floor_zero",
         wspec(1, 0), f(1, 1, 0, price_bits=P_TINY), 1),
        ("clamp_int32_max",
         wspec(5, 10, entries_count=5),
         f(1, 1, 0, price_bits=P100), 1000000),
        ("active_manager_diff_last_level",
         wspec(5, 0, entries_count=5, manager_diff=diff_spec(reroll=P2),
               default_diff=diff_spec(reroll=P3)),
         f(1, 1, 0), 2),
        ("flag254_manager_diff",
         wspec(2, 0, entries_count=5, flag254=1,
               manager_diff=diff_spec(reroll=P05),
               default_diff=diff_spec(reroll=P3)),
         f(1, 1, 0), 2),
        ("default_diff_branch",
         wspec(2, 0, entries_count=5,
               manager_diff=diff_spec(reroll=P05),
               default_diff=diff_spec(reroll=P3)),
         f(1, 1, 0), 2),
        ("manager_null_flag254_default",
         wspec(1, 0, manager_null=True, flag254=1,
               default_diff=diff_spec(reroll=P3)),
         f(1, 1, 0), 2),
        ("same_epoch_cached_max_negative",
         wspec(1, 0), f(1, 1, -2), 0),
        ("store_path_count_zero",
         wspec(1, 0), f(5, 4, 9), 0),
        ("base_override60_eq_cached",
         wspec(5, 10, entries_count=5), f(3, 3, 5), 5),
        ("delta_sub_overflow_wraps_negative",
         wspec(1, 0), f(1, 1, INT32_MIN), INT32_MAX),
    ]
    for label, spec, fam, count_arg in cases:
        run_reroll_case(emu, col, label, spec, fam, count_arg)


def gen_alcohol_vectors(emu: NativeEmu, levels: list[dict], col: Collector) -> None:
    wspec = make_wspec_builder(levels)
    for lv in levels:
        for ri0 in range(len(lv["rows"])):
            for mult_label, mult in (("1.0", 1.0), ("1.5", 1.5)):
                bits = f32_bits(mult)
                spec = wspec(
                    lv["level_index"], ri0,
                    manager_diff=diff_spec(alcohol=bits),
                    default_diff=diff_spec(alcohol=bits),
                    fam={},
                )
                world = FakeWorld(emu, spec)
                native = emu.call_i32(0x144DF0DF0, rcx=world.fam)
                oracle = alcohol_max_oracle(spec)
                col.add(
                    "get_current_fam_alcohol_max",
                    {
                        "level": lv["level_index"],
                        "round": ri0 + 1,
                        "fam_max": lv["rows"][ri0][2],
                        "mult": mult_label,
                        "mult_bits": f"0x{bits:08x}",
                    },
                    native,
                    oracle,
                )
    P2 = f32_bits(2.0)
    P3 = f32_bits(3.0)
    NAN = f32_bits(float("nan"))
    INF = f32_bits(float("inf"))
    NEG_INF = f32_bits(float("-inf"))
    NEG_ZERO = f32_bits(-0.0)
    ZERO = f32_bits(0.0)
    NEG1 = f32_bits(-1.0)

    def run_special(label, spec):
        world = FakeWorld(emu, spec)
        native = emu.call_i32(0x144DF0DF0, rcx=world.fam)
        oracle = alcohol_max_oracle(spec)
        inputs = {
            "case": label,
            "level_index": spec.get("level_index", 1),
            "round_index_0based": spec.get("round_index", 0),
            "manager_alcohol_bits": f"0x{spec['manager_diff']['alcohol']:08x}",
            "default_alcohol_bits": f"0x{spec['default_diff']['alcohol']:08x}",
            "entries_count": 0 if spec.get("manager_null") else len(spec.get("level_entries", [])),
        }
        if spec.get("flag254", 0):
            inputs["flag254"] = spec["flag254"]
        if spec.get("manager_null", False):
            inputs["manager_null"] = True
        if spec.get("progress") is False:
            inputs["progress_null"] = True
        col.add("get_current_fam_alcohol_max", inputs, native, oracle)

    # Active difficulty modifier selection branches.
    run_special(
        "manager_diff_last_level",
        wspec(5, 0, entries_count=5,
              manager_diff=diff_spec(alcohol=P2), default_diff=diff_spec(alcohol=P3),
              fam={}),
    )
    run_special(
        "default_diff_mid_level",
        wspec(4, 0, entries_count=5,
              manager_diff=diff_spec(alcohol=P2), default_diff=diff_spec(alcohol=P3),
              fam={}),
    )
    run_special(
        "flag254_manager_diff",
        wspec(4, 0, entries_count=5, flag254=1,
              manager_diff=diff_spec(alcohol=P2), default_diff=diff_spec(alcohol=P3),
              fam={}),
    )
    run_special(
        "manager_null_returns_12",
        wspec(1, 0, entries_count=1, manager_null=True, flag254=1,
              default_diff=diff_spec(alcohol=P3), fam={}),
    )
    run_special(
        "flag254_manager_diff_single_level",
        wspec(1, 0, entries_count=5, flag254=1,
              manager_diff=diff_spec(alcohol=P2), default_diff=diff_spec(alcohol=P3),
              fam={}),
    )
    run_special(
        "single_entry_manager_default",
        wspec(1, 0, entries_count=1,
              manager_diff=diff_spec(alcohol=P2), default_diff=diff_spec(alcohol=P3),
              fam={}),
    )
    # Multiplier special values on L1R1 (FamAlcoholMax=6).
    for label, bits in (
        ("mult_1_25", f32_bits(1.25)),
        ("mult_2_0", P2),
        ("mult_0_1", f32_bits(0.1)),
        ("mult_0_99", f32_bits(0.99)),
        ("mult_zero", ZERO),
        ("mult_neg_zero", NEG_ZERO),
        ("mult_negative", NEG1),
        ("mult_nan", NAN),
        ("mult_inf", INF),
        ("mult_neg_inf", NEG_INF),
    ):
        run_special(
            label,
            wspec(1, 0, entries_count=1,
                  manager_diff=diff_spec(alcohol=bits),
                  default_diff=diff_spec(alcohol=bits), fam={}),
        )
    # Null progress / null resolver / out-of-range.
    run_special("progress_null", wspec(1, 0, progress=False, fam={}))
    run_special("manager_null", wspec(1, 0, entries_count=1, manager_null=True, fam={}))
    run_special("level_index_out_of_range", wspec(9, 0, entries_count=5, fam={}))
    # Synthetic half-rounding and clamp/wrap rows.
    P15 = f32_bits(1.5)
    half_rows = [(0, 0, 7, 0), (0, 0, 9, 0), (0, 0, 1, 0), (0, 0, 3, 0),
                 (0, 0, 5, 0), (0, 0, 11, 0), (0, 0, 0, 0), (0, 0, -4, 0),
                 (0, 0, INT32_MAX, 0)]
    for mult_label, bits in (("1.5", P15), ("1.0", F32_ONE), ("2.0", P2), ("3.0", P3)):
        for ri0 in range(len(half_rows)):
            run_special(
                f"half_row{ri0}_fam{half_rows[ri0][2]}_mult{mult_label}",
                wspec(1, ri0, entries_count=1,
                      level_override={"rows": half_rows, "base": 10},
                      manager_diff=diff_spec(alcohol=bits),
                      default_diff=diff_spec(alcohol=bits), fam={}),
            )
    # count==0 synthetic level -> static default row FamAlcoholMax=10.
    for mult_label, bits in (("1.0", F32_ONE), ("1.5", P15)):
        run_special(
            f"default_row_count0_mult{mult_label}",
            wspec(1, 0, entries_count=1,
                  level_override={"rows": [], "base": 10},
                  manager_diff=diff_spec(alcohol=bits),
                  default_diff=diff_spec(alcohol=bits), fam={}),
        )


def run_rule_case(emu: NativeEmu, col: Collector, label: str, spec: dict,
                  fam: dict) -> None:
    spec = dict(spec)
    spec["fam"] = fam
    world = FakeWorld(emu, spec)
    rax = emu.call(0x144DF1400, rcx=world.fam)
    native_state = {
        "change_count_678": emu.ri32(world.fam + 0x678),
        "field674": emu.ri32(world.fam + 0x674),
        "field698": emu.ri32(world.fam + 0x698),
        "field6a0": emu.ri32(world.fam + 0x6A0),
        "field6b0": emu.r8(world.fam + 0x6B0),
        "field6a8": emu.r8(world.fam + 0x6A8),
        "field6ac": emu.ri32(world.fam + 0x6AC),
        "field6b4": emu.ri32(world.fam + 0x6B4),
        "byte6c0": emu.r8(world.fam + 0x6C0),
    }
    native = {
        "cost": i32(rax),
        "state": native_state,
        "combo_set_calls": emu.combo_set_calls,
        "combo_get_calls": emu.combo_get_calls,
    }
    o = rule_change_cost_oracle(spec, fam)
    oracle_state = dict(o["state"])
    oracle_state["byte6c0"] = (
        1 if o["container_set"] else (fam.get("field6c0", 0) & 0xFF)
    )
    oracle = {
        "cost": o["cost"],
        "state": oracle_state,
        "combo_set_calls": 1 if o["container_set"] else 0,
        "combo_get_calls": o["combo_get_calls"],
    }
    inputs = {
        "case": label,
        "epoch_37c": i32(fam.get("epoch", 0)),
        "field674": i32(fam.get("field674", fam.get("epoch", 0))),
        "change_count_678": i32(fam.get("change_count_678", 0)),
        "target": fam.get("target"),
        "partner": fam.get("partner"),
        "selected_690": fam.get("selected_690", 0),
        "combo_cached_694": i32(fam.get("combo_cached_694", -1)),
        "price_bits": f"0x{fam.get('price_bits', F32_ONE):08x}",
        "level_index": spec.get("level_index", 1),
        "round_index_0based": spec.get("round_index", 0),
        "entries_count": 0 if spec.get("manager_null") else len(spec.get("level_entries", [])),
        "manager_change_bits": f"0x{spec['manager_diff']['change']:08x}",
        "default_change_bits": f"0x{spec['default_diff']['change']:08x}",
    }
    if spec.get("progress") is False:
        inputs["progress_null"] = True
    if spec.get("manager_null", False):
        inputs["manager_null"] = True
    col.add("get_fam_rule_change_cost", inputs, native, oracle)


def gen_rule_change_vectors(emu: NativeEmu, levels: list[dict], col: Collector) -> None:
    wspec = make_wspec_builder(levels)
    P15 = f32_bits(1.5)
    P125 = f32_bits(1.25)
    P2 = f32_bits(2.0)
    P3 = f32_bits(3.0)
    P05 = f32_bits(0.5)
    NAN = f32_bits(float("nan"))
    NEG2 = f32_bits(-2.0)
    lvl1_rows = [(0, 0, 6, 0), (0, 0, 12, 0), (0, 0, 18, 0)]
    lvl1_plain = {"rows": lvl1_rows, "base": 10}
    lvl1_single = {"rows": lvl1_rows, "base": 10,
                   "single": [("O1", 11), ("T", 25)]}
    lvl1_single_neg = {"rows": lvl1_rows, "base": 10, "single": [("T", -5)]}
    lvl1_single_none = {"rows": lvl1_rows, "base": 10,
                        "single": [(None, 99), ("T", 25)]}
    lvl1_combo = {"rows": lvl1_rows, "base": 10,
                  "combo": [(0, "T", "P", True, 55)]}
    lvl1_combo_single = {"rows": lvl1_rows, "base": 10,
                         "combo": [(0, "T", "P", True, 55)],
                         "single": [("T", 25)]}
    lvl1_combo_nullp = {"rows": lvl1_rows, "base": 10,
                        "combo": [(0, "T", None, False, 33)]}
    lvl1_combo_nonzero = {"rows": lvl1_rows, "base": 10,
                          "combo": [(0, "T", "P", True, 33)]}
    lvl1_combo_disabled = {"rows": lvl1_rows, "base": 10,
                           "combo": [(1, "T", "P", True, 99),
                                     (0, "T", "P", True, 77)]}
    lvl1_combo_two = {"rows": lvl1_rows, "base": 10,
                      "combo": [(0, "O1", "P", True, 11),
                                (0, "T", "P", True, 55)]}
    lvl1_combo_nullp_primary = {"rows": lvl1_rows, "base": 10,
                                "combo": [(0, None, "P", True, 99),
                                          (0, "T", "P", True, 44)]}
    lvl1_single_T21 = {"rows": lvl1_rows, "base": 10, "single": [("T", 21)]}
    lvl2_single_T22 = {"rows": [(0, 0, 36, 0), (0, 0, 42, 0), (0, 0, 48, 0)],
                       "base": 20, "single": [("T", 22)]}
    lvl4_single_T44 = {"rows": [(0, 0, 108, 0), (0, 0, 138, 0), (0, 0, 168, 0)],
                       "base": 40, "single": [("T", 44)]}
    lvl5_cooked = {"rows": levels[4]["rows"], "base": levels[4]["base"]}
    neg_level = {"rows": [(0, 0, 5, 0)], "base": -7}

    def rf(epoch=1, field674=None, change_count=0, price_bits=F32_ONE,
           target=None, partner=None, selected_690=0, combo_cached_694=-1, **over):
        d = {
            "epoch": epoch,
            "field674": epoch if field674 is None else field674,
            "change_count_678": change_count,
            "price_bits": price_bits,
            "target": target,
            "partner": partner,
            "selected_690": selected_690,
            "combo_cached_694": combo_cached_694,
        }
        d.update(over)
        return d

    def w1(level, **over):
        return wspec(1, 0, entries_count=1, level_override=level, **over)

    cases = [
        # Epoch reset and non-reset.
        ("epoch_reset_fallback", w1(lvl1_plain),
         rf(epoch=5, field674=4, change_count=5, field698=0x11223344,
            field6a0=0x55667788, field6b0=0x7F, field6a8=0x7E,
            field6ac=123, field6b4=456)),
        ("epoch_reset_single_found", w1(lvl1_single),
         rf(epoch=5, field674=4, change_count=5, target="T",
            field698=0x11223344, field6a0=0x55667788, field6b0=0x7F,
            field6a8=0x7E, field6ac=123, field6b4=456)),
        ("same_epoch_no_reset", w1(lvl1_plain),
         rf(epoch=5, field674=5, change_count=7, field6ac=3, field6b4=4)),
        ("same_epoch_change_count_neg", w1(lvl1_plain),
         rf(epoch=1, change_count=-5)),
        ("change_count_intmax_wrap", w1(lvl1_plain),
         rf(epoch=1, change_count=INT32_MAX)),
        ("change_count_2_base10", w1(lvl1_plain), rf(change_count=2)),
        ("change_count_1_base60_L5R11",
         wspec(5, 10, entries_count=5), rf(change_count=1)),
        ("null_progress_fallback",
         wspec(1, 0, progress=False), rf(change_count=2)),
        ("manager_null_fallback",
         wspec(1, 0, manager_null=True), rf(change_count=2)),
        ("level_index_out_of_range",
         wspec(9, 0, entries_count=5), rf(change_count=2)),
        ("negative_base_clamped",
         w1(neg_level), rf(change_count=2)),
        # Single-rule lookup path (target object found in level single array).
        ("single_found", w1(lvl1_single), rf(change_count=3, target="T")),
        ("single_found_scaled",
         w1(lvl1_single, manager_diff=diff_spec(change=P2),
            default_diff=diff_spec(change=P2)),
         rf(change_count=3, target="T", price_bits=P15)),
        ("single_found_negative_cost",
         w1(lvl1_single_neg), rf(change_count=3, target="T")),
        ("single_found_negative_change_count",
         w1(lvl1_single), rf(change_count=-5, target="T")),
        ("single_null_resolve_skipped",
         w1(lvl1_single_none), rf(target="T")),
        ("single_target_null_fallback",
         w1(lvl1_single), rf(change_count=2, target=None)),
        ("single_no_match_fallback",
         w1(lvl1_single), rf(change_count=2, target="MISSING")),
        # Combo path: cached value.
        ("combo_cached_40", w1(lvl1_combo),
         rf(change_count=3, target="T", selected_690=1, combo_cached_694=40)),
        ("combo_cached_scaled", w1(lvl1_combo),
         rf(change_count=3, target="T", selected_690=1, combo_cached_694=40,
            price_bits=P2)),
        ("combo_cached_negative_clamped", w1(lvl1_combo),
         rf(change_count=3, target="T", selected_690=1, combo_cached_694=-3)),
        ("combo_flag688_only_cached", w1(lvl1_combo),
         rf(change_count=3, target="T", partner="P", selected_690=0,
            combo_cached_694=40)),
        ("combo_cached_price_nan", w1(lvl1_combo),
         rf(change_count=3, target="T", selected_690=1, combo_cached_694=40,
            price_bits=NAN)),
        ("combo_cached_diff_negative",
         w1(lvl1_combo, manager_diff=diff_spec(change=NEG2),
            default_diff=diff_spec(change=NEG2)),
         rf(change_count=3, target="T", selected_690=1, combo_cached_694=40)),
        ("rule_clamp_overflow", w1(lvl1_combo),
         rf(change_count=3, target="T", selected_690=1,
            combo_cached_694=INT32_MAX, price_bits=P2)),
        # Combo path: lookup 0x144df0940.
        ("combo_lookup_partner_match",
         w1(lvl1_combo_two),
         rf(target="T", partner="P", selected_690=1, combo_cached_694=-1)),
        ("combo_lookup_partner_match_scaled",
         w1(lvl1_combo_two, manager_diff=diff_spec(change=P15),
            default_diff=diff_spec(change=P15)),
         rf(target="T", partner="P", selected_690=1, combo_cached_694=-1,
            price_bits=P05)),
        ("combo_lookup_partner_null_soft",
         w1(lvl1_combo_nullp),
         rf(target="T", partner=None, selected_690=1, combo_cached_694=-1)),
        ("combo_lookup_partner_null_nonzero_skip",
         w1(lvl1_combo_nonzero),
         rf(target="T", partner=None, selected_690=1, combo_cached_694=-1)),
        ("combo_disabled_skipped",
         w1(lvl1_combo_disabled),
         rf(target="T", partner="P", selected_690=1, combo_cached_694=-1)),
        ("combo_primary_null_skipped",
         w1(lvl1_combo_nullp_primary),
         rf(target="T", partner="P", selected_690=1, combo_cached_694=-1)),
        ("combo_partner_mismatch_fallback",
         w1(lvl1_combo),
         rf(change_count=2, target="T", partner="Q", selected_690=1,
            combo_cached_694=-1)),
        ("combo_branch_matches_with_single_present",
         w1(lvl1_combo_single),
         rf(target="T", partner="P", selected_690=1, combo_cached_694=-1)),
        ("combo_level_no_combo_falls_single",
         w1(lvl1_single),
         rf(target="T", partner="P", selected_690=1, combo_cached_694=-1)),
        ("no_selection_combo_level_uses_single",
         w1(lvl1_combo_single),
         rf(target="T", partner=None, selected_690=0, combo_cached_694=-1)),
        # Combo fallback base path and scaling.
        ("combo_fallback_scaled",
         w1(lvl1_combo, manager_diff=diff_spec(change=P15),
            default_diff=diff_spec(change=P15)),
         rf(change_count=2, target="T", partner="Q", selected_690=1,
            combo_cached_694=-1, price_bits=P125)),
        ("combo_fallback_level5_base60",
         wspec(5, 10, entries_count=5),
         rf(change_count=1, target="T", partner="P", selected_690=1,
            combo_cached_694=-1)),
        ("combo_fallback_null_progress",
         wspec(1, 0, progress=False),
         rf(change_count=1, target="T", partner="P", selected_690=1,
            combo_cached_694=-1)),
        ("combo_fallback_null_progress_price2_default3_uses_1",
         wspec(1, 0, progress=False,
               manager_diff=diff_spec(change=P3),
               default_diff=diff_spec(change=P3)),
         rf(change_count=1, target="T", partner="P", selected_690=1,
            combo_cached_694=-1, price_bits=P2)),
        ("single_found_null_progress_price2_default3",
         wspec(1, 0, progress=False,
               manager_diff=diff_spec(change=P3),
               default_diff=diff_spec(change=P3)),
         rf(target="T", price_bits=P2)),
        ("combo_fallback_negative_change_count",
         w1(lvl1_combo),
         rf(change_count=-5, target="T", partner="Q", selected_690=1,
            combo_cached_694=-1)),
        ("container_existing_target_nonzero",
         w1(lvl1_combo),
         rf(change_count=2, target="T", partner="Q", selected_690=1,
            combo_cached_694=-1, field6c0=1)),
        ("container_existing_target_null",
         w1(lvl1_plain),
         rf(change_count=2, target=None, field6c0=1)),
        # Table-level resolution inside GetFamRuleChangeCost.
        ("table_level_special_4",
         base_spec(level_entries=[None, None, None, lvl4_single_T44, lvl5_cooked],
                   level_index=5, round_index=9, f1dc=10, f1e0=1,
                   manager_diff=diff_spec(), default_diff=diff_spec()),
         rf(target="T", change_count=3)),
        ("table_level_special_missing_flag",
         base_spec(level_entries=[None, None, None, lvl4_single_T44, lvl5_cooked],
                   level_index=5, round_index=9, f1dc=10, f1e0=0,
                   manager_diff=diff_spec(), default_diff=diff_spec()),
         rf(target="T", change_count=3)),
        ("table_level_row_override_to_level1",
         base_spec(level_entries=[lvl1_single_T21, None, None, None, lvl5_cooked],
                   level_index=5, round_index=0,
                   manager_diff=diff_spec(), default_diff=diff_spec()),
         rf(target="T", change_count=3)),
        ("table_level_zero_uses_level_index",
         base_spec(level_entries=[None, lvl2_single_T22, None, None, lvl5_cooked],
                   level_index=2, round_index=0,
                   manager_diff=diff_spec(), default_diff=diff_spec()),
         rf(target="T", change_count=3)),
    ]
    for label, spec, fam in cases:
        run_rule_case(emu, col, label, spec, fam)


def gen_direct_vectors(emu: NativeEmu, levels: list[dict], col: Collector) -> None:
    wspec = make_wspec_builder(levels)
    # CostScaler 0x144decd20 direct vectors.
    P15 = f32_bits(1.5)
    P2 = f32_bits(2.0)
    P25 = f32_bits(2.5)
    P05 = f32_bits(0.5)
    P01 = f32_bits(0.1)
    P03 = f32_bits(0.3)
    P0333 = f32_bits(0.33333334)
    NAN = f32_bits(float("nan"))
    INF = f32_bits(float("inf"))
    NEG1 = f32_bits(-1.0)
    NEG2 = f32_bits(-2.0)
    NEG_ZERO = f32_bits(-0.0)
    ZERO = f32_bits(0.0)
    scaler_cases = [
        ("10_x_1_x_1", 10.0, F32_ONE, F32_ONE),
        ("12_5_floor_12", 12.5, F32_ONE, F32_ONE),
        ("0_999_floor_0", 0.999, F32_ONE, F32_ONE),
        ("3_x_2_5_floor_7", 3.0, P25, F32_ONE),
        ("negative_amount", -5.0, F32_ONE, F32_ONE),
        ("negative_price_fallback", 10.0, NEG2, F32_ONE),
        ("nan_price_fallback", 10.0, NAN, F32_ONE),
        ("inf_price_fallback", 10.0, INF, F32_ONE),
        ("nan_diff_fallback", 10.0, F32_ONE, NAN),
        ("negative_diff_fallback", 10.0, F32_ONE, NEG1),
        ("inf_diff_fallback", 10.0, F32_ONE, INF),
        ("huge_amount_clamp", 1e18, F32_ONE, F32_ONE),
        ("huge_all_clamp", 1e30, P2, P15),
        ("zero_amount", 0.0, F32_ONE, F32_ONE),
        ("neg_zero_price", 10.0, NEG_ZERO, F32_ONE),
        ("zero_diff", 10.0, F32_ONE, ZERO),
        ("3_999_floor_3", 3.999, F32_ONE, F32_ONE),
        ("int32max_exact", float(INT32_MAX), F32_ONE, F32_ONE),
        ("int32max_frac_clamp", 2147483647.9, F32_ONE, F32_ONE),
        ("int32max_plus1_clamp", 2147483648.0, F32_ONE, F32_ONE),
        ("neg_half_clamp_0", -0.5, F32_ONE, F32_ONE),
        ("float32_0_1_x_0_3", 100.0, P01, P03),
        ("nan_amount_minsd_semantics", float("nan"), F32_ONE, F32_ONE),
        ("pos_inf_amount", float("inf"), F32_ONE, F32_ONE),
        ("neg_inf_amount", float("-inf"), F32_ONE, F32_ONE),
        ("float32_third_rounding", 1.0, P0333, f32_bits(3.0)),
    ]
    for label, amount, price_bits, diff_bits in scaler_cases:
        native = i32(emu.call(0x144DECD20, xmm0=f64_bits(amount),
                              xmm1=price_bits, xmm2=diff_bits))
        oracle = scaler_oracle(amount, price_bits, diff_bits)
        col.add(
            "cost_scaler",
            {"case": label, "amount": repr(amount),
             "price_bits": f"0x{price_bits:08x}",
             "diff_bits": f"0x{diff_bits:08x}"},
            native, oracle,
        )
    # FreeRerollAccessor 0x144e2da80 direct vectors.
    for label, add, sub in (
        ("2_plus_1", 2, 1),
        ("neg2_plus_neg3", -2, -3),
        ("intmax_plus_1_wrap", 0x7FFFFFFF, 1),
        ("0x40000000_x2_wrap", 0x40000000, 0x40000000),
        ("intmax_plus_intmax", 0x7FFFFFFF, 0x7FFFFFFF),
        ("intmin_plus_neg1_wrap", INT32_MIN, -1),
    ):
        spec = base_spec(manager_null=True, progress=False, holder=(add, sub))
        world = FakeWorld(emu, spec)
        native = i32(emu.call(0x144E2DA80, rcx=world.holder))
        oracle = i32(i32(add) + i32(sub))
        col.add(
            "free_reroll_accessor",
            {"case": label, "add_2b4": i32(add), "sub_24c": i32(sub)},
            native, oracle,
        )
    # GetCurrentFamTableLevel 0x144e0add0 direct vectors.
    table_cases = [
        ("level1_round1", wspec(1, 0, entries_count=1)),
        ("level2_round1", wspec(2, 0, entries_count=2)),
        ("level5_round1_table1", wspec(5, 0, entries_count=5)),
        ("level5_round27_table2", wspec(5, 26, entries_count=5)),
        ("level5_round99_table3", wspec(5, 98, entries_count=5)),
        ("special_4", wspec(5, 9, entries_count=5, f1dc=10, f1e0=1)),
        ("special_missing_f1e0", wspec(5, 9, entries_count=5, f1dc=10, f1e0=0)),
        ("special_missing_f1dc", wspec(5, 9, entries_count=5, f1dc=11, f1e0=1)),
        ("manager_null_returns_index",
         wspec(5, 0, entries_count=5, manager_null=True)),
        ("out_of_range_returns_index",
         wspec(9, 0, entries_count=5)),
        ("count0_default_row_returns_index",
         wspec(1, 0, entries_count=1,
               level_override={"rows": [], "base": 10})),
    ]
    for label, spec in table_cases:
        world = FakeWorld(emu, spec)
        native = i32(emu.call(0x144E0ADD0, rcx=world.ctx))
        oracle = fam_table_level_oracle(spec)
        col.add("get_current_fam_table_level", {"case": label}, native, oracle)


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def build_payload(emu: NativeEmu, levels: list[dict], col: Collector) -> dict:
    import importlib.metadata as importlib_metadata
    import platform

    raw_bytes = RAW_LEVELS_PATH.read_bytes()
    dossier_bytes = DOSSIER_PATH.read_bytes()
    level_summaries = []
    for lv in levels:
        rows_packed = b"".join(struct.pack("<iiii", *r) for r in lv["rows"])
        level_summaries.append(
            {
                "name": lv["name"],
                "level_index": lv["level_index"],
                "reroll_cost_base": lv["base"],
                "base_source": lv["base_source"],
                "round_count": len(lv["rows"]),
                "rows_sha256": sha256_bytes(rows_packed),
            }
        )
    payload = {
        "schema": "p87.agent39.level_cost_native.v1",
        "task": "p87",
        "agent": "agent-39",
        "role": "helper",
        "generator": "tools/rev/p87_agent39_level_cost_native.py",
        "source_exe": {
            "path_hint": (
                "C:\\dgps4-cache\\original\\PUKEY_GODDESS_SHOT_TRICK\\Binaries"
                "\\Win64\\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe"
            ),
            "size": EXE_SIZE,
            "sha256": EXE_SHA256,
            "image_base": f"0x{IMAGE_BASE:x}",
            "image_size": f"0x{IMAGE_SIZE:x}",
        },
        "source_files": {
            "raw_game_levels": {
                "path": "analysis/gameplay/extracted/data/game_levels.json",
                "size": len(raw_bytes),
                "sha256": sha256_bytes(raw_bytes),
            },
            "fam_runtime_recovered": {
                "path": "analysis/gameplay/fam_runtime_recovered.json",
                "size": len(dossier_bytes),
                "sha256": sha256_bytes(dossier_bytes),
            },
        },
        "tool_versions": {
            "python": platform.python_version(),
            "unicorn": importlib_metadata.version("unicorn"),
            "pefile": importlib_metadata.version("pefile"),
        },
        "method": (
            "Unicorn x86-64 maps PE image pages on demand, pins exact function "
            "body SHA-256 values, executes the real bodies, and hooks only "
            "engine/CRT boundaries (listed in hook_boundaries). Every native "
            "result is compared to an independent Python oracle; any mismatch "
            "fails generation."
        ),
        "function_pins": emu.function_pins,
        "static_constants": {
            "default_round_row_va": f"0x{DEFAULT_ROW_VA:x}",
            "default_round_row_bytes": DEFAULT_ROW_BYTES.hex(),
            "default_round_row_sha256": DEFAULT_ROW_SHA256,
            "iat_finite": f"0x{IAT_FINITE:x}",
            "const_f32_one": f"0x{CONST_F32_ONE:x}",
            "const_f64_half": f"0x{CONST_F64_HALF:x}",
            "const_f64_int32_max": f"0x{CONST_F64_INT32_MAX:x}",
            "combo_init_global_byte": f"0x{GLOBAL_COMBO_INIT_BYTE:x}",
            "combo_init_global_byte_note": (
                "RVA 0x89189c0 in .data virtual size beyond raw data; loaded "
                "image value is 0 (BSS), so the addref branch is skipped"
            ),
        },
        "crt_finite_stub": {
            "iat": f"0x{IAT_FINITE:x}",
            "stub_va": f"0x{FINITE_STUB:x}",
            "note": "Unicorn stub page mapped at 0x2000000 (outside PE image)",
            "semantics": "return 1 if double in xmm0 is finite else 0",
        },
        "trace_hooks": {
            f"0x{TRACE_REROLL_STORE:x}": (
                "GetRerollCost cache epoch store instruction; presence/absence "
                "of execution distinguishes D1 no-store path"
            )
        },
        "hook_boundaries": {
            f"0x{addr:x}": desc for addr, desc in sorted(BOUNDARY_HOOKS.items())
        },
        "hook_hit_counts": {
            "crt_finite_stub": emu.finite_hits,
            "boundary_hooks": emu.hook_hit_counts,
            "trace_reroll_store_total": emu.trace_store_total,
            "emulated_calls": emu.call_count,
        },
        "levels": level_summaries,
        "fake_arena_bytes_used": emu.alloc_ptr - DATA_BASE,
        "fake_arena_size": DATA_SIZE,
        "group_counts": {k: len(v) for k, v in sorted(col.groups.items())},
        "total_vectors": col.checks,
        "mismatch_count": len(col.mismatches),
        "mismatches": col.mismatches,
        "vector_groups": {k: col.groups[k] for k in sorted(col.groups)},
    }
    return payload


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write", action="store_true", help="write output JSON")
    parser.add_argument("--exe", type=Path, default=DEFAULT_EXE, help="original exe path")
    args = parser.parse_args(argv)

    emu = NativeEmu(args.exe)
    levels = load_cooked_levels()
    col = Collector()
    gen_round_vectors(emu, levels, col)
    gen_reroll_base_vectors(emu, levels, col)
    gen_reroll_cost_vectors(emu, levels, col)
    gen_alcohol_vectors(emu, levels, col)
    gen_rule_change_vectors(emu, levels, col)
    gen_direct_vectors(emu, levels, col)
    payload = build_payload(emu, levels, col)
    text = json.dumps(payload, indent=1, sort_keys=True) + "\n"
    out_bytes = text.encode("utf-8")
    digest = sha256_bytes(out_bytes)
    counts = " ".join(f"{k}={len(v)}" for k, v in sorted(col.groups.items()))
    summary = (
        f"levels={len(levels)} rounds={sum(len(lv['rows']) for lv in levels)} "
        f"vectors={col.checks} mismatches={len(col.mismatches)} {counts} "
        f"sha256={digest} bytes={len(out_bytes)}"
    )
    if col.mismatches:
        sys.stderr.write("ORACLE MISMATCHES:\n")
        for item in col.mismatches[:20]:
            sys.stderr.write(json.dumps(item, sort_keys=True) + "\n")
        return 1
    if args.write:
        OUT_PATH.parent.mkdir(parents=True, exist_ok=True)
        OUT_PATH.write_bytes(out_bytes)
        print(f"wrote {OUT_PATH.relative_to(REPO_ROOT)}: {summary}")
        return 0
    if not OUT_PATH.exists():
        sys.stderr.write(f"CHECK FAILED: missing {OUT_PATH}\n")
        return 1
    existing = OUT_PATH.read_bytes()
    if existing != out_bytes:
        sys.stderr.write(
            "CHECK FAILED: output JSON differs from regenerated bytes "
            f"(existing sha256={sha256_bytes(existing)} bytes={len(existing)}; "
            f"generated sha256={digest} bytes={len(out_bytes)})\n"
        )
        return 1
    print(f"CHECK OK {OUT_PATH.relative_to(REPO_ROOT)}: {summary}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
