#!/usr/bin/env python3
"""p16 agent-29: full-body Unicorn vectors for C02 and related search rules.

Targets (shipping exe PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe):
  * BCS_SoulSubsystem::SoulEligibility predicate 0x144e2f600
    (including the obj+0x124 "RequiredUnlockedSpecialDrinkCount" branch that
    p06 caveat C02 left stubbed/unproven)
  * Unlocked-special-drink counter 0x144dcdac0 (called by 0x144e2f600 and by
    BCS_FamSkillItem eligibility 0x144dce0f0)
  * GetEffectiveRequiredCoin 0x144e2d9e0

What executes for real in every vector:
  * 0x144e2f600 whole body, including real TMap::Find call sites
    (0x1418274d0 is a leaf container fixture driven by an exact key->int32 map),
    real HasFinalLevelFlag 0x144e0c540, real keyed-flag lookup 0x144e0bdb0,
    real TArray-copy helper 0x14115d520, real 0x144dcdac0 with its real TSet
    code (0x141265780 / 0x141278800 / 0x1412900a0 / 0x1411c4430),
    real DemoBuild 0x144480680 and real __security_check_cookie 0x1467ca450.
  * 0x144dcdac0 whole body (direct vectors).
  * 0x144e2d9e0 whole body with real SSE2 double floor/clamp path; the IAT
    slot 0x1468f2910 (_finite, api-ms-win-crt-math-l1-1-0.dll) is redirected
    to a stub because the PE image is mapped without a Windows loader.

Fixtures / stubs (all leaf or external subsystem getters):
  * 0x144e2dc40 progress getter -> fixture progress pointer (or null)
  * 0x1418274d0 TMap::Find -> exact (map, key) -> int32* fixture
  * 0x144e0ab30 GetEffectiveRate -> fixture rate struct pointer ([+0x40] f32)
  * 0x1411cfb60 / 0x1411790a0 / 0x1411c4430 / 0x1467d6535 / 0x1467d653b
    leaf FMemory quantize/realloc/free/memcpy fixtures so real containers run

Usage:
  python tools/rev/p16_agent29_search_probe.py --check
  python tools/rev/p16_agent29_search_probe.py --out analysis/rev/p16_agent29_search_vectors.json --check
"""

import argparse
import hashlib
import importlib.util
import json
import math
import struct
import sys
from pathlib import Path

import pefile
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
SCRATCH_SIZE = 0x2000000
STUB_BASE = 0x40000000
STUB_SIZE = 0x10000
SENTINEL = 0x50000000

VA_ELIGIBILITY = 0x144E2F600
VA_COUNT_DRINKS = 0x144DCDAC0
VA_REQUIRED_COIN = 0x144E2D9E0
VA_PROGRESS_GETTER = 0x144E2DC40
VA_FINAL_LEVEL_FLAG = 0x144E0C540
VA_FLAG_LOOKUP = 0x144E0BDB0
VA_EFFECTIVE_RATE = 0x144E0AB30
VA_MAP_FIND = 0x1418274D0
VA_TARRAY_ALLOC = 0x14115D520
VA_DEMO_BUILD = 0x144480680
VA_TSET_ADD = 0x141265780
VA_HASH_KEY = 0x141278800
VA_REHASH = 0x1412900A0
VA_QUANTIZE = 0x1411CFB60
VA_REALLOC = 0x1411790A0
VA_FREE = 0x1411C4430
VA_MEMCPY_A = 0x1467D6535
VA_MEMCPY_B = 0x1467D653B
VA_FINITE_SLOT = 0x1468F2910
VA_RATE_FALLBACK_F32 = 0x146926338
VA_COIN_CLAMP_F64 = 0x14695A190

FINITE_STUB = STUB_BASE + 0x300

MASK64 = (1 << 64) - 1
INT_MIN = -(1 << 31)
INT_MAX = (1 << 31) - 1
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

KEY_ALIASES = {
    VA_PROGRESS_GETTER: "progress_getter",
    VA_MAP_FIND: "map_find",
    VA_EFFECTIVE_RATE: "effective_rate",
    VA_QUANTIZE: "leaf_quantize",
    VA_REALLOC: "leaf_realloc",
    VA_FREE: "leaf_free",
    VA_MEMCPY_A: "leaf_memcpy_a",
    VA_MEMCPY_B: "leaf_memcpy_b",
    FINITE_STUB: "finite_stub",
}

STATIC_ANCHORS = [
    (0x144E2F639, "cmp byte ptr [rdx + 0x30], sil"),
    (0x144E2F643, "cmp byte ptr [rdx + 0x3c], 1"),
    (0x144E2F649, "mov rdx, qword ptr [rdx + 0x34]"),
    (0x144E2F651, "call 0x1418274d0"),
    (0x144E2F66A, "call 0x144e2dc40"),
    (0x144E2F680, "cmp dword ptr [rdi + 0x198], esi"),
    (0x144E2F68E, "xor r15b, r15b"),
    (0x144E2F691, "cmp dword ptr [rdi + 0x108], ebx"),
    (0x144E2F699, "movsxd rax, dword ptr [rdi + 0x118]"),
    (0x144E2F6DC, "cmp dword ptr [rdi + 0x120], ebp"),
    (0x144E2F6E4, "cmp dword ptr [rdi + 0x124], esi"),
    (0x144E2F748, "call 0x14115d520"),
    (0x144E2F771, "call 0x144dcdac0"),
    (0x144E2F778, "jl 0x144e2f77e"),
    (0x144E2F79D, "mov rbx, qword ptr [rdi + 0x128]"),
    (0x144E2F7BB, "call 0x1418274d0"),
    (0x144E2F7E2, "test r15b, r15b"),
    (0x144E2F80B, "call 0x144e0bdb0"),
    (0x144E2F818, "mov al, 1"),
    (0x144DCDB3C, "cmp byte ptr [r8 + 0x30], dil"),
    (0x144DCDB42, "cmp byte ptr [r8 + 0x48], dil"),
    (0x144DCDB48, "cmp byte ptr [r8 + 0x49], dil"),
    (0x144DCDB5D, "call 0x141265780"),
    (0x144DCDBFB, "sub edi, r14d"),
    (0x144E2D9E9, "test rdx, rdx"),
    (0x144E2D9FB, "call 0x144e2dc40"),
    (0x144E2DA08, "call 0x144e0ab30"),
    (0x144E2DA14, "movss xmm6, dword ptr [rip + 0x1af891c]"),
    (0x144E2DA24, "cvtps2pd xmm0, xmm6"),
    (0x144E2DA2C, "call qword ptr [rip + 0x1ac4ede]"),
    (0x144E2DA5C, "roundpd xmm3, xmm2, 1"),
    (0x144E2DA62, "minsd xmm3, qword ptr [rip + 0x1b2c726]"),
    (0x144E2DA6E, "cvttsd2si eax, xmm3"),
    (0x144E0C549, "call 0x144480680"),
    (0x144E0C55E, "mov ecx, dword ptr [rax + 0x120]"),
    (0x144E0C569, "cmp dword ptr [rbx + 0x19c], ecx"),
    (0x144E0BDB0, "mov r10, qword ptr [rcx + 0x3e0]"),
    (0x144E0BDDE, "movsxd eax, dword ptr [rdx + 0x188]"),
    (0x144E0BDF0, "cmp qword ptr [rcx], rdx"),
    (0x144480680, "xor al, al"),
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


def f32_from_bits(bits: int) -> float:
    return struct.unpack("<f", struct.pack("<I", bits & 0xFFFFFFFF))[0]


def f32_bits(value: float) -> int:
    return struct.unpack("<I", struct.pack("<f", value))[0]


class Emu:
    """Minimal Unicorn PE mapper with hook-aware interception."""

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
        self.pe = pefile.PE(data=blob, fast_load=False)
        pe = self.pe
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
        self._hooks = {}
        self._recording = False
        self.hook_calls = []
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
            "stk_20": self.u64(rsp + 0x20),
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

    def call(self, va: int, rcx=0, rdx=0, r8=0, r9=0, hooks=None, max_insns=5_000_000):
        self._hooks = hooks or {}
        self.hook_calls = []
        self.insn_count = 0
        uc = self.uc
        rsp = STACK_BASE + STACK_SIZE - 0x10000
        uc.mem_write(rsp - 0x4000, b"\0" * 0x8000)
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
            "insns_executed": self.insn_count,
            "hook_calls": list(self.hook_calls),
        }


def make_low_level_hooks(st):
    """Leaf memory fixtures so real Unreal containers execute."""

    def h_quantize(emu, addr, c):
        return c["rcx"]

    def h_realloc(emu, addr, c):
        slot = c["rcx"]
        old = emu.u64(slot)
        old_bytes = st.get("slot_sizes", {}).get(slot, 0)
        new_count = c["r8"] & 0xFFFFFFFF
        elem = c["r9"] & 0xFFFFFFFF
        new_bytes = new_count * elem
        newp = emu.alloc(new_bytes) if new_bytes else 0
        if old and newp and old_bytes:
            n = min(old_bytes, new_bytes)
            if n:
                emu.write(newp, emu.read(old, n))
        emu.w64(slot, newp)
        st.setdefault("slot_sizes", {})[slot] = new_bytes
        return newp

    def h_free(emu, addr, c):
        return 0

    def h_memcpy(emu, addr, c):
        dst, src, n = c["rcx"], c["rdx"], c["r8"] & 0xFFFFFFFF
        if n:
            emu.write(dst, emu.read(src, n))
        return dst

    return {
        VA_QUANTIZE: h_quantize,
        VA_REALLOC: h_realloc,
        VA_FREE: h_free,
        VA_MEMCPY_A: h_memcpy,
        VA_MEMCPY_B: h_memcpy,
    }


def call_counts(run):
    raw = {}
    for h in run["hook_calls"]:
        key = KEY_ALIASES.get(h["addr"], "0x%x" % h["addr"])
        raw[key] = raw.get(key, 0) + 1
    return raw


class Vector:
    def __init__(self, vid, group, fn_va, fn_name, desc, inputs, expected):
        self.id = vid
        self.group = group
        self.fn_va = fn_va
        self.fn_name = fn_name
        self.desc = desc
        self.inputs = inputs
        self.expected = expected
        self.observed = {}
        self.checks = []
        self.extra = {}

    def check(self, name, actual, expected):
        ok = actual == expected
        self.checks.append({"name": name, "ok": bool(ok),
                            "actual": hx(actual), "expected": hx(expected)})
        return ok

    def record_run(self, run, counts, observed):
        self.observed = observed
        self.check("emulation_ok", run["ok"], True)
        self.check("final_rip", "0x%x" % run["final_rip"], "0x%x" % SENTINEL)
        if not run["ok"]:
            self.check("emulation_error", run["error"], None)
        self.extra["hook_call_counts"] = counts
        self.extra["insns_executed"] = run["insns_executed"]

    def passed(self):
        return all(c["ok"] for c in self.checks)

    def to_dict(self):
        d = {
            "id": self.id,
            "group": self.group,
            "function_va": "0x%x" % self.fn_va,
            "function_name": self.fn_name,
            "description": self.desc,
            "inputs": hx(self.inputs),
            "expected": hx(self.expected),
            "observed": hx(self.observed),
            "checks": self.checks,
            "passed": self.passed(),
            "insns_executed": self.extra.get("insns_executed", 0),
            "hook_call_counts": self.extra.get("hook_call_counts", {}),
        }
        if "p06_oracle" in self.extra:
            d["p06_oracle"] = hx(self.extra["p06_oracle"])
        return d


# ---------------------------------------------------------------------------
# Independent Python expectations (pure integer/f32 models)
# ---------------------------------------------------------------------------
def expected_count_drinks(entries):
    seen = set()
    for d in entries:
        if d is None:
            continue
        if int(d.get("enabled", 1)) & 0xFF == 0:
            continue
        if int(d.get("special", 1)) & 0xFF == 0:
            continue
        if int(d.get("draw_only", 0)) & 0xFF != 0:
            continue
        # Native TSet::Add (0x141265780) copies only dword [keyptr] (+0x34).
        seen.add(int(d.get("id_lo", 0)) & 0xFFFFFFFF)
    return len(seen)


def expected_eligibility(inp):
    soul = inp["soul"]
    if not soul["enabled"]:
        return False
    acq = inp.get("acquired_self")
    if soul["category"] != 1 and acq is not None and max(0, int(acq)) > 0:
        return False
    progress_present = bool(inp["progress_present"])
    # HasFinalLevelFlag 0x144e0c540: DemoBuild false (shipping); gm = [p+0x2d0];
    # flag = gm != null && gm[0x120] > 1 && p[0x19c] == gm[0x120].
    has_final = (
        progress_present
        and inp.get("gm_ptr_present", True)
        and inp["final_level_current"] > 1
        and inp["final_level_index"] == inp["final_level_current"]
    )

    def required_ok():
        counts = inp.get("required_soul_counts", {})
        for rid in soul.get("required_soul_ids", []):
            val = counts.get(str(int(rid)))
            count = 0 if val is None else max(0, int(val))
            if count < 1:
                return False
        return True

    if has_final:
        if soul["final_level_gate"] != 0:
            return False
        return required_ok()
    if inp["level"] < soul["min_level"]:
        return False
    allowed = soul.get("allowed_levels") or []
    if allowed and inp["level"] not in allowed:
        return False
    if inp["phase"] < soul["min_phase"]:
        return False
    gate = soul["required_unlocked_special_drink_count"]
    if gate > 0:
        if not progress_present:
            return False
        if expected_count_drinks(inp.get("unlocked_drinks", [])) < gate:
            return False
    if not required_ok():
        return False
    if soul["required_flag_key"] != 0:
        if not progress_present:
            return False
        if soul["required_flag_key"] not in inp.get("saved_flags", []):
            return False
    return True


def effective_multiplier_from_bits(bits, progress_present):
    if not progress_present:
        return 1.0
    mult = f32_from_bits(bits)
    if not math.isfinite(mult) or mult < 0.0:
        return 1.0
    return mult


def expected_required_coin(inp):
    if inp.get("soul_present", True) is False:
        return 0
    base = max(0, int(inp["base"]))
    mult = effective_multiplier_from_bits(inp["multiplier_bits"], inp["progress_present"])
    prod = float(base) * float(mult)
    if math.isnan(prod):
        return 0
    if prod == math.inf:
        return INT_MAX
    val = math.floor(prod)
    return int(max(0, min(val, INT_MAX)))


# ---------------------------------------------------------------------------
# Fixture construction
# ---------------------------------------------------------------------------
KEY_SOUL = 0x1001
REQ_A = 0x2001
REQ_B = 0x2002


def build_drink_objects(e: Emu, entries):
    n = len(entries)
    if n == 0:
        return 0, 0
    buf = e.alloc(8 * n)
    for i, d in enumerate(entries):
        if d is None:
            e.w64(buf + 8 * i, 0)
            continue
        o = e.alloc(0x80)
        e.w8(o + 0x30, int(d.get("enabled", 1)) & 0xFF)
        e.w32(o + 0x34, int(d.get("id_lo", 0)) & 0xFFFFFFFF)
        e.w32(o + 0x38, int(d.get("id_hi", 0)) & 0xFFFFFFFF)
        e.w8(o + 0x48, int(d.get("special", 1)) & 0xFF)
        e.w8(o + 0x49, int(d.get("draw_only", 0)) & 0xFF)
        e.w64(buf + 8 * i, o)
    return buf, n


def run_count_vector(e: Emu, vid, desc, entries):
    arr = e.alloc(0x20)
    buf, n = build_drink_objects(e, entries)
    if n:
        e.w64(arr, buf)
        e.w32(arr + 8, n)
        e.w32(arr + 12, n)
    st = {}
    hooks = make_low_level_hooks(st)
    run = e.call(VA_COUNT_DRINKS, rcx=arr, hooks=hooks, max_insns=2_000_000)
    exp = expected_count_drinks(entries)
    counts = call_counts(run)
    qualifying = sum(
        1 for d in entries
        if d is not None
        and (int(d.get("enabled", 1)) & 0xFF) != 0
        and (int(d.get("special", 1)) & 0xFF) != 0
        and (int(d.get("draw_only", 0)) & 0xFF) == 0
    )
    v = Vector(vid, "count_unlocked_special_drinks", VA_COUNT_DRINKS,
               "CountUnlockedSpecialDrinks 0x144dcdac0", desc,
               {"entries": entries, "array_count": n}, {"return_eax": exp})
    v.record_run(run, counts, {
        "return_eax": run["rax"] & 0xFFFFFFFF,
        "emulation_ok": run["ok"],
    })
    v.check("return_matches_expected", run["rax"] & 0xFFFFFFFF, exp)
    if qualifying:
        v.check("real_tset_alloc_path_used", counts.get("leaf_realloc", 0) >= 1, True)
    else:
        v.check("real_tset_alloc_path_not_needed", counts.get("leaf_realloc", 0), 0)
    return v


def run_eligibility_vector(e: Emu, vid, desc, **kw):
    enabled = kw.get("enabled", 1)
    category = kw.get("category", 0)
    acquired_value = kw.get("acquired_value", None)
    required_counts = dict(kw.get("required_counts", {}))
    level = kw.get("level", 2)
    phase = kw.get("phase", 3)
    min_level = kw.get("min_level", 0)
    allowed = list(kw.get("allowed_levels", []))
    min_phase = kw.get("min_phase", 0)
    gate = kw.get("gate", 0)
    required_ids = list(kw.get("required_soul_ids", []))
    flag_key = kw.get("flag_key", 0)
    final_gate = kw.get("final_gate", 0)
    progress_present = kw.get("progress_present", True)
    drinks = list(kw.get("unlocked_drinks", []))
    # Non-final fixture by default: gm+0x120=4, progress+0x19c=0, so
    # HasFinalLevelFlag (gm+0x120 > 1 && progress+0x19c == gm+0x120) is false.
    final_current = kw.get("final_level_current", kw.get("final_flag", False) and 5 or 4)
    final_index = kw.get("final_level_index", kw.get("final_flag", False) and 5 or 0)
    gm_ptr_present = kw.get("gm_ptr_present", True)
    saved_flags = list(kw.get("saved_flags", []))

    # Progress fixture
    prog = e.alloc(0x420)
    gm = e.alloc(0x140) if gm_ptr_present else 0
    if gm:
        e.w64(prog + 0x2d0, gm)
        e.w32(gm + 0x120, final_current)
    e.w32(prog + 0x19c, final_index)
    save = e.alloc(0x1a0)
    e.w64(prog + 0x3e0, save)
    if saved_flags:
        qarr = e.alloc(8 * len(saved_flags))
        for i, f in enumerate(saved_flags):
            e.w64(qarr + 8 * i, int(f))
        e.w64(save + 0x180, qarr)
        e.w32(save + 0x188, len(saved_flags))
    e.w8(save + 0x17d, 0)
    dbuf, dn = build_drink_objects(e, drinks)
    if dn:
        e.w64(prog + 0x2e0, dbuf)
        e.w32(prog + 0x2e8, dn)
        e.w32(prog + 0x2ec, dn)

    # this + soul fixtures
    this = e.alloc(0x100)
    soul = e.alloc(0x240)
    e.w8(soul + 0x30, enabled)
    e.w64(soul + 0x34, KEY_SOUL)
    e.w8(soul + 0x3c, category)
    e.w32(soul + 0x108, min_level)
    if allowed:
        ap = e.alloc(4 * len(allowed))
        for i, val in enumerate(allowed):
            e.w32(ap + 4 * i, int(val))
        e.w64(soul + 0x110, ap)
        e.w32(soul + 0x118, len(allowed))
    e.w32(soul + 0x120, min_phase)
    e.w32(soul + 0x124, gate)
    if required_ids:
        rp = e.alloc(8 * len(required_ids))
        for i, rid in enumerate(required_ids):
            e.w64(rp + 8 * i, int(rid))
        e.w64(soul + 0x128, rp)
        e.w32(soul + 0x130, len(required_ids))
    e.w64(soul + 0x138, int(flag_key))
    e.w32(soul + 0x198, final_gate)

    mapvals = {}
    if acquired_value is not None:
        p = e.alloc(8)
        e.w32(p, int(acquired_value) & 0xFFFFFFFF)
        mapvals[(this + 0x78, KEY_SOUL)] = p
    for rid, val in required_counts.items():
        if val is None:
            continue
        p = e.alloc(8)
        e.w32(p, int(val) & 0xFFFFFFFF)
        mapvals[(this + 0x78, int(rid))] = p

    calls = {"progress_getter": 0, "map_find": 0, "map_keys": []}

    def h_progress(emu, addr, c):
        calls["progress_getter"] += 1
        return prog if progress_present else 0

    def h_map(emu, addr, c):
        calls["map_find"] += 1
        calls["map_keys"].append(c["rdx"])
        return mapvals.get((c["rcx"], c["rdx"]), 0)

    st = {}
    hooks = make_low_level_hooks(st)
    hooks[VA_PROGRESS_GETTER] = h_progress
    hooks[VA_MAP_FIND] = h_map
    run = e.call(VA_ELIGIBILITY, rcx=this, rdx=soul, r8=level, r9=phase,
                 hooks=hooks, max_insns=5_000_000)
    counts = call_counts(run)

    inputs = {
        "level": level,
        "phase": phase,
        "soul": {
            "enabled": enabled,
            "category": category,
            "id": KEY_SOUL,
            "min_level": min_level,
            "allowed_levels": allowed,
            "min_phase": min_phase,
            "required_unlocked_special_drink_count": gate,
            "required_soul_ids": required_ids,
            "required_flag_key": flag_key,
            "final_level_gate": final_gate,
        },
        "acquired_self": acquired_value,
        "required_soul_counts": {str(k): v for k, v in required_counts.items()},
        "progress_present": progress_present,
        "gm_ptr_present": gm_ptr_present,
        "final_level_current": final_current,
        "final_level_index": final_index,
        "unlocked_drinks": drinks,
        "saved_flags": saved_flags,
    }
    exp_bool = expected_eligibility(inputs)
    v = Vector(vid, "soul_eligibility", VA_ELIGIBILITY,
               "SoulEligibility 0x144e2f600", desc, inputs,
               {"return_al": 1 if exp_bool else 0})
    got = run["rax"] & 0xFF
    v.record_run(run, counts, {
        "return_al": got,
        "emulation_ok": run["ok"],
        "progress_getter_calls": calls["progress_getter"],
        "map_find_calls": calls["map_find"],
        "leaf_realloc_calls": counts.get("leaf_realloc", 0),
        "leaf_memcpy_calls": counts.get("leaf_memcpy_a", 0) + counts.get("leaf_memcpy_b", 0),
    })
    v.check("return_matches_expected", got, 1 if exp_bool else 0)
    if progress_present and not (
        (not enabled) or (category != 1 and acquired_value is not None and max(0, acquired_value) > 0)
    ):
        v.check("progress_getter_called", calls["progress_getter"] >= 1, True)
    has_final = (
        progress_present and gm_ptr_present and final_current > 1
        and final_index == final_current
    )
    if gate > 0 and progress_present and enabled and not has_final and not (
        category != 1 and acquired_value is not None and max(0, acquired_value) > 0
    ):
        v.check("challenge_branch_calls_progress_twice", calls["progress_getter"], 2)
        n_valid = sum(
            1 for d in drinks
            if d is not None
            and (int(d.get("enabled", 1)) & 0xFF) != 0
            and (int(d.get("special", 1)) & 0xFF) != 0
            and (int(d.get("draw_only", 0)) & 0xFF) == 0
        )
        if n_valid:
            v.check("challenge_counter_real_tset_path", counts.get("leaf_realloc", 0) >= 1, True)
            v.check(
                "challenge_counter_tarray_copy_memcpy",
                counts.get("leaf_memcpy_a", 0) + counts.get("leaf_memcpy_b", 0) >= 1,
                True,
            )
    return v, calls, counts, inputs, exp_bool


def run_required_coin_vector(e: Emu, vid, desc, *, base=50, multiplier_bits=0x3FC00000,
                             progress_present=True, soul_present=True):
    prog = e.alloc(0x420)
    rate = e.alloc(0x80)
    e.w32(rate + 0x40, multiplier_bits & 0xFFFFFFFF)
    calls = {"progress_getter": 0, "effective_rate": 0, "finite": 0}

    def h_progress(emu, addr, c):
        calls["progress_getter"] += 1
        return prog if progress_present else 0

    def h_rate(emu, addr, c):
        calls["effective_rate"] += 1
        return rate

    def h_finite(emu, addr, c):
        calls["finite"] += 1
        raw = emu.uc.reg_read(UC_X86_REG_XMM0)
        d = struct.unpack("<d", struct.pack("<Q", raw & MASK64))[0]
        return 1 if math.isfinite(d) else 0

    st = {}
    hooks = make_low_level_hooks(st)
    hooks[VA_PROGRESS_GETTER] = h_progress
    hooks[VA_EFFECTIVE_RATE] = h_rate
    hooks[FINITE_STUB] = h_finite
    e.w64(VA_FINITE_SLOT, FINITE_STUB)
    this = e.alloc(0x100)
    soul = e.alloc(0x120) if soul_present else 0
    if soul:
        e.w32(soul + 0xF0, int(base) & 0xFFFFFFFF)
    run = e.call(VA_REQUIRED_COIN, rcx=this, rdx=soul, hooks=hooks, max_insns=200_000)
    counts = call_counts(run)
    inp = {
        "base": base,
        "multiplier_bits": "0x%08x" % (multiplier_bits & 0xFFFFFFFF),
        "multiplier_f32": repr(f32_from_bits(multiplier_bits)),
        "progress_present": progress_present,
        "soul_present": soul_present,
    }
    exp = expected_required_coin({
        "base": base,
        "multiplier_bits": multiplier_bits,
        "progress_present": progress_present,
        "soul_present": soul_present,
    })
    v = Vector(vid, "required_coin", VA_REQUIRED_COIN,
               "GetEffectiveRequiredCoin 0x144e2d9e0", desc, inp,
               {"return_eax": exp})
    got = run["rax"] & 0xFFFFFFFF
    v.record_run(run, counts, {
        "return_eax": got,
        "emulation_ok": run["ok"],
        "progress_getter_calls": calls["progress_getter"],
        "effective_rate_calls": calls["effective_rate"],
        "finite_calls": calls["finite"],
    })
    v.check("return_matches_expected", got, exp)
    if not soul_present:
        v.check("null_soul_early_out", calls["progress_getter"], 0)
        v.check("null_soul_no_finite_check", calls["finite"], 0)
    else:
        v.check("progress_getter_called_once", calls["progress_getter"], 1)
        if progress_present:
            v.check("effective_rate_called_once", calls["effective_rate"], 1)
        else:
            v.check("progress_null_skips_effective_rate", calls["effective_rate"], 0)
        v.check("finite_check_called_once", calls["finite"], 1)
    return v, inp, exp


# ---------------------------------------------------------------------------
# p06 oracle comparison
# ---------------------------------------------------------------------------
def load_p06_oracle():
    root = Path(__file__).resolve().parents[2]
    path = root / "tools" / "gameplay" / "p06_search_rules_oracle.py"
    if not path.exists():
        return None
    spec = importlib.util.spec_from_file_location("p06_search_rules_oracle_agent29", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def compare_eligibility_oracle(oracle, inputs, real_result):
    if oracle is None:
        return None
    soul = inputs["soul"]
    acquired = {}
    if inputs["acquired_self"] is not None:
        acquired[KEY_SOUL] = inputs["acquired_self"]
    for k, val in inputs["required_soul_counts"].items():
        if val is not None:
            acquired[int(k)] = val
    has_final = (
        inputs["progress_present"]
        and inputs.get("gm_ptr_present", True)
        and inputs["final_level_current"] > 1
        and inputs["final_level_index"] == inputs["final_level_current"]
    )
    flag_satisfied = (
        inputs["progress_present"]
        and soul["required_flag_key"] != 0
        and soul["required_flag_key"] in inputs.get("saved_flags", [])
    )
    soul_dict = {
        "enabled": bool(soul["enabled"]),
        "unique": soul["category"] == 1,
        "id": KEY_SOUL,
        "min_level": soul["min_level"],
        "allowed_levels": soul["allowed_levels"],
        "min_phase": soul["min_phase"],
        "required_souls": soul["required_soul_ids"],
        "required_flag": soul["required_flag_key"] != 0,
        "final_level_flag": soul["final_level_gate"],
    }
    ctx = {
        "acquired": acquired,
        "level": inputs["level"],
        "phase": inputs["phase"],
        "has_final_level_flag": has_final,
        "final_flag": flag_satisfied,
    }
    res = bool(oracle.soul_eligibility(soul_dict, ctx))
    gate = soul["required_unlocked_special_drink_count"]
    match = (res == bool(real_result))
    reasons = []
    if not match:
        if gate > 0 and not has_final:
            reasons.append("challenge_gate_unmodeled")
        if has_final:
            if soul["required_flag_key"] != 0 and not flag_satisfied:
                reasons.append("final_level_skip_required_flag")
            if (
                inputs["level"] < soul["min_level"]
                or (soul["allowed_levels"] and inputs["level"] not in soul["allowed_levels"])
                or inputs["phase"] < soul["min_phase"]
                or any(
                    (inputs["required_soul_counts"].get(str(int(rid))) or 0) < 1
                    for rid in soul["required_soul_ids"]
                )
            ):
                reasons.append("final_level_skip_normal_gates")
            if gate > 0:
                reasons.append("final_level_skip_challenge_gate")
            if not reasons:
                reasons.append("final_level_semantics")
        if not reasons and not has_final:
            reasons.append("model_mismatch")
    reason = reasons[0] if reasons else None
    return {
        "result": res,
        "match": match,
        "challenge_gate_unmodeled": gate > 0,
        "divergence_reasons": reasons,
        "divergence_reason": reason,
    }


def compare_coin_oracle(oracle, inp, base, bits, progress_present):
    if oracle is None:
        return None
    mult = effective_multiplier_from_bits(bits, progress_present)
    res = int(oracle.required_coin(base, mult))
    return {"result": res, "match": res == expected_required_coin({
        "base": base,
        "multiplier_bits": bits,
        "progress_present": progress_present,
        "soul_present": True,
    })}


# ---------------------------------------------------------------------------
# Static evidence
# ---------------------------------------------------------------------------
def build_static_facts(e: Emu):
    import capstone

    pe = e.pe
    md = capstone.Cs(capstone.CS_ARCH_X86, capstone.CS_MODE_64)
    img = int(pe.OPTIONAL_HEADER.ImageBase)
    mm = pe.get_memory_mapped_image()

    def read(va, n):
        return mm[va - img: va - img + n]

    def func_meta(name, va, note=""):
        b32 = read(va, 32)
        first = next(md.disasm(read(va, 16), va))
        return {
            "name": name,
            "va": "0x%x" % va,
            "entry16_hex": read(va, 16).hex(),
            "entry32_sha256": hashlib.sha256(b32).hexdigest(),
            "first_instruction": ("%s %s" % (first.mnemonic, first.op_str)).strip(),
            "note": note,
        }

    anchors = []
    for va, expected in STATIC_ANCHORS:
        ins = next(md.disasm(read(va, 16), va))
        text = ("%s %s" % (ins.mnemonic, ins.op_str)).strip()
        anchors.append({"va": "0x%x" % va, "text": text, "expected": expected,
                        "ok": text == expected})

    # Resolve _finite import at 0x1468f2910.
    pe.parse_data_directories(
        directories=[pefile.DIRECTORY_ENTRY["IMAGE_DIRECTORY_ENTRY_IMPORT"]])
    finite_import = None
    for entry in pe.DIRECTORY_ENTRY_IMPORT:
        for imp in entry.imports:
            if int(imp.address) == VA_FINITE_SLOT:
                finite_import = {
                    "slot": "0x%x" % imp.address,
                    "dll": entry.dll.decode("ascii", "replace"),
                    "symbol": imp.name.decode("ascii", "replace") if imp.name else None,
                    "ordinal": imp.ordinal,
                }

    rate_const = struct.unpack("<f", read(VA_RATE_FALLBACK_F32, 4))[0]
    clamp_bits = read(VA_COIN_CLAMP_F64, 8).hex()
    clamp_val = struct.unpack("<d", read(VA_COIN_CLAMP_F64, 8))[0]
    return {
        "exe": {
            "basename": Path(e.exe_path).name,
            "size": e.exe_size,
            "sha256": e.exe_sha256,
            "image_base": "0x%x" % img,
        },
        "functions": [
            func_meta("CountUnlockedSpecialDrinks", VA_COUNT_DRINKS,
                      "real body; counts distinct dword[id+0x34]"),
            func_meta("SoulEligibility", VA_ELIGIBILITY,
                      "real body incl. obj+0x124 branch"),
            func_meta("GetEffectiveRequiredCoin", VA_REQUIRED_COIN,
                      "real body incl. SSE2 floor/clamp"),
            func_meta("GetProgress (external getter)", VA_PROGRESS_GETTER,
                      "stubbed in fixtures"),
            func_meta("HasFinalLevelFlag", VA_FINAL_LEVEL_FLAG, "real body"),
            func_meta("KeyedSaveFlagLookup", VA_FLAG_LOOKUP, "real body"),
            func_meta("GetEffectiveRate (external getter)", VA_EFFECTIVE_RATE,
                      "stubbed in fixtures"),
            func_meta("TMap::Find", VA_MAP_FIND, "leaf map fixture"),
            func_meta("TSet::Add key", VA_TSET_ADD, "real body"),
            func_meta("DemoBuild", VA_DEMO_BUILD, "real body (always false)"),
        ],
        "anchors": anchors,
        "constants": {
            "rate_fallback_f32_at_0x%x" % VA_RATE_FALLBACK_F32: {
                "value": rate_const,
                "bits": read(VA_RATE_FALLBACK_F32, 4).hex(),
            },
            "coin_clamp_f64_at_0x%x" % VA_COIN_CLAMP_F64: {
                "value": clamp_val,
                "bits": clamp_bits,
            },
            "demo_build_bytes_at_0x%x" % VA_DEMO_BUILD: read(VA_DEMO_BUILD, 4).hex(),
        },
        "finite_import": finite_import,
    }


# ---------------------------------------------------------------------------
# Vector groups
# ---------------------------------------------------------------------------
def build_count_vectors(e: Emu):
    cases = [
        ("count_01_empty_array", "empty TArray -> 0", []),
        ("count_02_all_null_entries", "null object pointers skipped -> 0",
         [None, None, None]),
        ("count_03_single_special", "one enabled special drink -> 1",
         [{"id_lo": 101}]),
        ("count_04_duplicate_same_key", "two entries with same dword id -> 1",
         [{"id_lo": 101}, {"id_lo": 101}]),
        ("count_05_distinct_three", "three distinct special drinks -> 3",
         [{"id_lo": 10}, {"id_lo": 20}, {"id_lo": 30}]),
        ("count_06_duplicate_mixed_order", "order 30,10,30,20,10 -> 2 distinct",
         [{"id_lo": 30}, {"id_lo": 10}, {"id_lo": 30}, {"id_lo": 20}, {"id_lo": 10}]),
        ("count_07_disabled_excluded", "enabled byte 0 excluded -> 1",
         [{"id_lo": 1, "enabled": 0}, {"id_lo": 2}]),
        ("count_08_non_special_excluded", "bIsSpecial byte 0 excluded -> 1",
         [{"id_lo": 1, "special": 0}, {"id_lo": 2}]),
        ("count_09_draw_only_excluded", "bDrawOnlyByTransform byte 1 excluded -> 1",
         [{"id_lo": 1, "draw_only": 1}, {"id_lo": 2}]),
        ("count_10_nonzero_byte_values", "nonzero enabled/special count; nonzero draw_only excluded; draw_only 0 counts -> 3",
         [{"id_lo": 1, "enabled": 2}, {"id_lo": 2, "special": 7},
          {"id_lo": 3, "draw_only": 2}, {"id_lo": 4, "draw_only": 0}]),
        ("count_11_key_uses_low_dword_only",
         "same id_lo with different id_hi collapses to 1 (TSet copies dword [keyptr] only)",
         [{"id_lo": 7, "id_hi": 0}, {"id_lo": 7, "id_hi": 1}, {"id_lo": 7, "id_hi": 2}]),
        ("count_12_null_interleaved", "nulls interleaved with duplicates -> 2",
         [None, {"id_lo": 5}, None, {"id_lo": 5}, {"id_lo": 6}]),
        ("count_13_zero_and_max_dword_keys", "0 and 0xffffffff are distinct dword keys -> 2",
         [{"id_lo": 0}, {"id_lo": 0xFFFFFFFF}]),
        ("count_14_four_special_drinks", "four distinct enabled special drinks -> 4",
         [{"id_lo": 101}, {"id_lo": 102}, {"id_lo": 103}, {"id_lo": 104}]),
        ("count_15_draw_only_zero_and_hi_bits",
         "id_hi ignored; draw_only=0 counts -> 2",
         [{"id_lo": 0xDEAD, "id_hi": 0x1234}, {"id_lo": 0xBEEF, "id_hi": 0x5678}]),
    ]
    return [run_count_vector(e, vid, desc, entries) for vid, desc, entries in cases]


def build_eligibility_vectors(e: Emu, oracle):
    four = [{"id_lo": i} for i in (101, 102, 103, 104)]
    cases = [
        # Basic + acquired-map ownership
        ("elig_01_baseline_pass", "enabled, all gates pass -> 1", dict()),
        ("elig_02_disabled_fail", "enabled byte 0 -> 0", dict(enabled=0)),
        ("elig_03_nonunique_acquired_positive_fail",
         "category 0, acquired map count 1 -> 0", dict(acquired_value=1)),
        ("elig_04_nonunique_acquired_zero_pass",
         "category 0, acquired map count 0 -> 1", dict(acquired_value=0)),
        ("elig_05_nonunique_acquired_negative_pass",
         "category 0, acquired map count -3 clamps to 0 -> 1", dict(acquired_value=-3)),
        ("elig_06_unique_acquired_positive_pass",
         "category 1 skips acquired-count rejection even with count 5 -> 1",
         dict(category=1, acquired_value=5)),
        ("elig_07_unique_acquired_negative_pass",
         "category 1 skips acquired-map lookup entirely; count -7 -> 1",
         dict(category=1, acquired_value=-7)),
        # Level / allowed-levels / phase
        ("elig_08_min_level_fail", "level 2 < min_level 3 -> 0", dict(min_level=3)),
        ("elig_09_min_level_equal_pass", "level 2 == min_level 2 -> 1", dict(min_level=2)),
        ("elig_10_allowed_levels_miss", "allowed [1,3] excludes level 2 -> 0",
         dict(allowed_levels=[1, 3])),
        ("elig_11_allowed_levels_hit", "allowed [1,2] contains level 2 -> 1",
         dict(allowed_levels=[1, 2])),
        ("elig_12_allowed_levels_duplicate_hit", "allowed [2,2,9] contains level 2 -> 1",
         dict(allowed_levels=[2, 2, 9])),
        ("elig_13_min_phase_fail", "phase 3 < min_phase 4 -> 0", dict(min_phase=4)),
        ("elig_14_min_phase_equal_pass", "phase 3 == min_phase 3 -> 1", dict(min_phase=3)),
        ("elig_15_level_zero_allowed_negative",
         "allowed [-1,0], level 0 passes membership and min_level default 0 -> 1",
         dict(level=0, phase=0, allowed_levels=[-1, 0], min_level=0)),
        # C02: obj+0x124 RequiredUnlockedSpecialDrinkCount branch
        ("elig_16_gate_zero_skips_drink_counter",
         "gate 0 -> challenge branch skipped, progress getter called once, no TSet alloc",
         dict(gate=0, unlocked_drinks=[])),
        ("elig_17_gate_four_distinct_pass",
         "gate 4, four distinct enabled special non-draw-only unlocked drinks -> 1",
         dict(gate=4, unlocked_drinks=four)),
        ("elig_18_gate_four_three_distinct_fail",
         "gate 4, only three distinct special drinks -> 0",
         dict(gate=4, unlocked_drinks=[{"id_lo": 101}, {"id_lo": 102}, {"id_lo": 103}])),
        ("elig_19_gate_four_duplicate_keys_fail",
         "gate 4, four entries with 3 distinct dword keys -> 0",
         dict(gate=4, unlocked_drinks=[{"id_lo": 101}, {"id_lo": 102},
                                       {"id_lo": 103}, {"id_lo": 103}])),
        ("elig_20_gate_two_mixed_flags_pass",
         "gate 2, entries [valid1, non-special2, draw-only3, disabled4, valid5] count 2 -> 1",
         dict(gate=2, unlocked_drinks=[
             {"id_lo": 1}, {"id_lo": 2, "special": 0}, {"id_lo": 3, "draw_only": 1},
             {"id_lo": 4, "enabled": 0}, {"id_lo": 5}])),
        ("elig_21_gate_three_mixed_flags_fail",
         "gate 3, same filtered entries count 2 -> 0",
         dict(gate=3, unlocked_drinks=[
             {"id_lo": 1}, {"id_lo": 2, "special": 0}, {"id_lo": 3, "draw_only": 1},
             {"id_lo": 4, "enabled": 0}, {"id_lo": 5}])),
        ("elig_22_gate_two_null_entries_ignored_pass",
         "gate 2, [null, valid1, null, valid2] count 2 -> 1",
         dict(gate=2, unlocked_drinks=[None, {"id_lo": 1}, None, {"id_lo": 2}])),
        ("elig_23_gate_negative_skips_branch",
         "gate -1 <= 0 -> challenge branch skipped -> 1", dict(gate=-1)),
        ("elig_24_gate_positive_progress_null_fail",
         "gate 1, progress getter returns null -> 0",
         dict(gate=1, progress_present=False, unlocked_drinks=[{"id_lo": 1}])),
        ("elig_25_gate_key_hi_ignored_dedupe_fail",
         "gate 2, two entries same id_lo with different id_hi collapse to 1 -> 0",
         dict(gate=2, unlocked_drinks=[
             {"id_lo": 7, "id_hi": 0}, {"id_lo": 7, "id_hi": 1}])),
        ("elig_26_gate_one_distinct_pass",
         "gate 1 == count 1 boundary -> 1", dict(gate=1, unlocked_drinks=[{"id_lo": 55}])),
        # RequiredSoulIDs
        ("elig_27_required_soul_missing_map_fail",
         "required soul 0x2001 absent from map -> 0",
         dict(required_soul_ids=[REQ_A], required_counts={})),
        ("elig_28_required_soul_zero_fail",
         "required soul count 0 -> 0",
         dict(required_soul_ids=[REQ_A], required_counts={REQ_A: 0})),
        ("elig_29_required_soul_negative_fail",
         "required soul count -2 clamps to 0 -> 0",
         dict(required_soul_ids=[REQ_A], required_counts={REQ_A: -2})),
        ("elig_30_required_soul_all_present_pass",
         "required souls 0x2001=1, 0x2002=2 -> 1",
         dict(required_soul_ids=[REQ_A, REQ_B], required_counts={REQ_A: 1, REQ_B: 2})),
        ("elig_31_required_soul_one_missing_fail",
         "required souls 0x2001=1, 0x2002 missing -> 0",
         dict(required_soul_ids=[REQ_A, REQ_B], required_counts={REQ_A: 1})),
        ("elig_32_required_soul_after_gate_pass_then_missing_fail",
         "gate 1 passes via 1 drink, then required 0x2002 missing -> 0",
         dict(gate=1, unlocked_drinks=[{"id_lo": 1}],
              required_soul_ids=[REQ_B], required_counts={})),
        # Required keyed flag 0x138
        ("elig_33_flag_key_zero_skips_lookup_pass",
         "flag key 0 -> no keyed lookup -> 1", dict(flag_key=0, saved_flags=[])),
        ("elig_34_flag_present_pass",
         "flag key 0x555 present in save+0x180 list -> 1",
         dict(flag_key=0x555, saved_flags=[0x555])),
        ("elig_35_flag_absent_fail",
         "flag key 0x555 absent from [0x777] -> 0",
         dict(flag_key=0x555, saved_flags=[0x777])),
        ("elig_36_flag_progress_null_fail",
         "flag key 0x555, progress getter null -> 0 even if list fixture has key",
         dict(flag_key=0x555, saved_flags=[0x555], progress_present=False)),
        ("elig_37_flag_signed_negative_key_pass",
         "flag key -1 (0xffffffffffffffff) present -> 1",
         dict(flag_key=-1, saved_flags=[-1])),
        # Final-level flag semantics (HasFinalLevelFlag 0x144e0c540)
        ("elig_38_final_flag_skips_min_level_stage_phase_challenge",
         "final_level_flag true, gate 0, min_level 99/stage [42]/min_phase 99/gate 99 ignored -> 1",
         dict(final_level_current=5, final_level_index=5, min_level=99,
              allowed_levels=[42], min_phase=99, gate=99, unlocked_drinks=[])),
        ("elig_39_final_flag_skips_required_flag_lookup",
         "final_level_flag true, gate 0, required flag 0x555 absent -> 1 (lookup skipped)",
         dict(final_level_current=5, final_level_index=5, flag_key=0x555,
              saved_flags=[])),
        ("elig_40_final_flag_still_checks_required_souls_fail",
         "final_level_flag true, gate 0, required soul 0x2001 missing -> 0",
         dict(final_level_current=5, final_level_index=5,
              required_soul_ids=[REQ_A], required_counts={})),
        ("elig_41_final_flag_still_checks_required_souls_pass",
         "final_level_flag true, gate 0, required soul 0x2001=1 -> 1",
         dict(final_level_current=5, final_level_index=5,
              required_soul_ids=[REQ_A], required_counts={REQ_A: 1})),
        ("elig_42_final_flag_gate_nonzero_fail",
         "final_level_flag true, soul+0x198=1 -> 0",
         dict(final_level_current=5, final_level_index=5, final_gate=1)),
        ("elig_43_final_flag_gate_nonzero_before_required_souls",
         "final_level_flag true, soul+0x198=7 -> 0 without required-soul map lookups",
         dict(final_level_current=5, final_level_index=5, final_gate=7,
              required_soul_ids=[REQ_A], required_counts={})),
        ("elig_44_final_flag_boundary_current_one_is_false",
         "gm+0x120=1 and level=1 -> HasFinalLevelFlag false; min_level 99 then fails -> 0",
         dict(final_level_current=1, final_level_index=1, min_level=99)),
        ("elig_45_final_flag_boundary_current_two_is_true",
         "gm+0x120=2 and level=2 -> HasFinalLevelFlag true; min_level 99 ignored -> 1",
         dict(final_level_current=2, final_level_index=2, min_level=99)),
        ("elig_46_final_flag_index_mismatch_is_false",
         "gm+0x120=5, progress+0x19c=4 -> false; min_level 99 fails -> 0",
         dict(final_level_current=5, final_level_index=4, min_level=99)),
        ("elig_47_final_flag_progress_null_falls_back_to_normal_fail",
         "final-level requested but progress null + min_level 99 -> 0",
         dict(final_level_current=5, final_level_index=5, min_level=99,
              progress_present=False)),
        ("elig_48_final_flag_progress_null_normal_pass",
         "final-level requested, progress null, no progress-dependent gates -> 1",
         dict(final_level_current=5, final_level_index=5, min_level=0, phase=0,
              progress_present=False)),
        ("elig_49_final_flag_gm_null_is_false",
         "gm ptr [progress+0x2d0] null -> HasFinalLevelFlag false; min_level 99 fails -> 0",
         dict(final_level_current=5, final_level_index=5, gm_ptr_present=False,
              min_level=99)),
    ]
    vectors = []
    for vid, desc, kw in cases:
        v, calls, counts, inputs, exp_bool = run_eligibility_vector(e, vid, desc, **kw)
        if vid == "elig_43_final_flag_gate_nonzero_before_required_souls":
            v.check("early_deny_no_required_soul_map_lookup",
                    REQ_A in calls["map_keys"], False)
        if vid == "elig_07_unique_acquired_negative_pass":
            v.check("unique_skips_acquired_map_lookup", calls["map_find"], 0)
        if vid == "elig_16_gate_zero_skips_drink_counter":
            v.check("no_tset_alloc_when_gate_zero", counts.get("leaf_realloc", 0), 0)
        if oracle is not None:
            v.extra["p06_oracle"] = compare_eligibility_oracle(oracle, inputs, exp_bool)
        vectors.append(v)
    return vectors


def build_required_coin_vectors(e: Emu, oracle):
    cases = [
        ("coin_01_50_times_1_5", "base 50 * 1.5 -> 75", 50, f32_bits(1.5), True),
        ("coin_02_33_times_1_5_floor", "floor(33*1.5=49.5) -> 49", 33, f32_bits(1.5), True),
        ("coin_03_5_times_1_5_floor", "floor(5*1.5=7.5) -> 7", 5, f32_bits(1.5), True),
        ("coin_04_7_times_1_5_floor", "floor(7*1.5=10.5) -> 10", 7, f32_bits(1.5), True),
        ("coin_05_1_times_0_9999999", "floor(1*0.9999999) -> 0", 1, f32_bits(0.9999999), True),
        ("coin_06_1_times_1_exact", "1*1 -> 1", 1, f32_bits(1.0), True),
        ("coin_07_negative_base_clamped_zero", "base -5 clamps to 0 -> 0", -5, f32_bits(2.0), True),
        ("coin_08_intmin_base_clamped_zero", "base INT_MIN clamps to 0 -> 0",
         INT_MIN, f32_bits(2.0), True),
        ("coin_09_intmax_times_2_clamped", "base INT_MAX * 2.0 clamps to INT_MAX",
         INT_MAX, f32_bits(2.0), True),
        ("coin_10_intmax_times_1_0000001_clamped", "base INT_MAX * 1.0000001f clamps to INT_MAX",
         INT_MAX, f32_bits(1.0000001), True),
        ("coin_11_nan_fallback_one", "multiplier NaN falls back to 1.0 -> 100",
         100, 0x7FC00000, True),
        ("coin_12_pos_inf_fallback_one", "multiplier +Inf falls back to 1.0 -> 100",
         100, 0x7F800000, True),
        ("coin_13_neg_inf_fallback_one", "multiplier -Inf falls back to 1.0 -> 100",
         100, 0xFF800000, True),
        ("coin_14_negative_finite_fallback_one", "multiplier -1.0 falls back to 1.0 -> 100",
         100, f32_bits(-1.0), True),
        ("coin_15_negative_zero_accepted", "multiplier -0.0 passes >=0 check -> 0",
         50, 0x80000000, True),
        ("coin_16_smallest_subnormal", "multiplier min f32 subnormal -> floor -> 0",
         50, 0x00000001, True),
        ("coin_17_half_exact", "base 50 * 0.5 -> 25", 50, f32_bits(0.5), True),
        ("coin_18_odd_half_floor", "floor(3*0.5=1.5) -> 1", 3, f32_bits(0.5), True),
        ("coin_19_zero_multiplier", "base 50 * 0.0 -> 0", 50, f32_bits(0.0), True),
        ("coin_20_zero_base_nan_fallback", "base 0, NaN fallback 1.0 -> 0",
         0, 0x7FC00000, True),
        ("coin_21_null_soul_returns_zero", "null soul rdx -> 0 without GetProgress",
         50, f32_bits(2.0), True),
        ("coin_22_progress_null_uses_static_one", "progress getter null -> static 1.0f -> 100",
         100, f32_bits(2.0), False),
        ("coin_23_float32_precision_reference", "base 100 * 1.15f (f32) floor -> 114",
         100, f32_bits(1.15), True),
        ("coin_24_large_times_fraction", "base 1000000 * 1.5 -> 1500000",
         1000000, f32_bits(1.5), True),
    ]
    vectors = []
    for vid, desc, base, bits, progress_present in cases:
        kw = {"base": base, "multiplier_bits": bits,
              "progress_present": progress_present}
        if vid == "coin_21_null_soul_returns_zero":
            kw["soul_present"] = False
        v, inp, exp = run_required_coin_vector(e, vid, desc, **kw)
        if oracle is not None:
            v.extra["p06_oracle"] = compare_coin_oracle(
                oracle, inp, base, bits, progress_present)
        vectors.append(v)
    return vectors


SCRIPT_DOC_FIXTURES = [
    {"address": "0x144e2dc40", "role": "GetProgress external subsystem getter",
     "fixture": "returns fixture progress pointer or null and counts calls"},
    {"address": "0x1418274d0", "role": "TMap::Find leaf container lookup",
     "fixture": "returns pointer to fixture int32 for (map,key) or null"},
    {"address": "0x144e0ab30", "role": "GetEffectiveRate external getter",
     "fixture": "returns fixture rate struct with f32 multiplier at +0x40"},
    {"address": "0x1468f2910", "role": "IAT _finite",
     "fixture": "redirected to 0x40000300 hook implementing finite(double) on xmm0"},
    {"address": "0x1411cfb60", "role": "FMemory::QuantizeSize",
     "fixture": "returns Size unchanged"},
    {"address": "0x1411790a0", "role": "FMemory::Realloc",
     "fixture": "bump alloc/copy/free no-op"},
    {"address": "0x1411c4430", "role": "FMemory::Free", "fixture": "no-op"},
    {"address": "0x1467d6535", "role": "memcpy variant", "fixture": "real copy"},
    {"address": "0x1467d653b", "role": "memcpy variant", "fixture": "real copy"},
]


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--exe", default=DEFAULT_EXE)
    ap.add_argument("--out", default=None)
    ap.add_argument("--check", action="store_true")
    args = ap.parse_args(argv)

    e = Emu(args.exe)
    static = build_static_facts(e)
    oracle = load_p06_oracle()

    count_vectors = build_count_vectors(e)
    eligibility_vectors = build_eligibility_vectors(e, oracle)
    coin_vectors = build_required_coin_vectors(e, oracle)
    all_vectors = count_vectors + eligibility_vectors + coin_vectors

    failures = []
    for a in static["anchors"]:
        if not a["ok"]:
            failures.append("anchor mismatch at %s: got %r expected %r" %
                            (a["va"], a["text"], a["expected"]))
    if static["finite_import"] is None or static["finite_import"]["symbol"] != "_finite":
        failures.append("unexpected finite import: %r" % (static["finite_import"],))
    if static["constants"]["rate_fallback_f32_at_0x%x" % VA_RATE_FALLBACK_F32]["value"] != 1.0:
        failures.append("rate fallback constant is not 1.0f")
    if static["constants"]["coin_clamp_f64_at_0x%x" % VA_COIN_CLAMP_F64]["value"] != 2147483647.0:
        failures.append("coin clamp constant is not 2147483647.0")

    for v in all_vectors:
        if not v.passed():
            bad = [c for c in v.checks if not c["ok"]]
            failures.append("%s failed checks: %r" % (v.id, bad))

    oracle_divs = []
    oracle_matches = 0
    oracle_compared = 0
    for v in eligibility_vectors + coin_vectors:
        o = v.extra.get("p06_oracle")
        if o is None:
            continue
        oracle_compared += 1
        if o["match"]:
            oracle_matches += 1
        else:
            oracle_divs.append({
                "id": v.id,
                "real": v.observed.get("return_al", v.observed.get("return_eax")),
                "oracle": o["result"],
                "reason": o.get("divergence_reason", "model_mismatch"),
            })
    for d in oracle_divs:
        if d["reason"] == "model_mismatch":
            failures.append("unexpected p06 oracle divergence: %r" % d)
    unmodeled_gate = [v.id for v in eligibility_vectors
                      if v.extra.get("p06_oracle", {}).get("challenge_gate_unmodeled")]

    counts_by_group = {}
    for v in all_vectors:
        counts_by_group[v.group] = counts_by_group.get(v.group, 0) + 1

    document = {
        "schema": "p16_agent29_search_vectors_v1",
        "task": "p16",
        "agent": 29,
        "description": "Full-body Unicorn vectors for C02 (0x144dcdac0 + 0x144e2f600), "
                       "eligibility final-level ordering, and GetEffectiveRequiredCoin 0x144e2d9e0",
        "generated_by": "tools/rev/p16_agent29_search_probe.py",
        "static_facts": static,
        "fixtures": SCRIPT_DOC_FIXTURES,
        "summary": {
            "vector_counts": counts_by_group,
            "total_vectors": len(all_vectors),
            "vectors_passed": sum(1 for v in all_vectors if v.passed()),
            "all_vectors_passed": all(v.passed() for v in all_vectors),
            "static_anchors_ok": all(a["ok"] for a in static["anchors"]),
            "p06_oracle": {
                "compared": oracle_compared,
                "matches": oracle_matches,
                "divergences": len(oracle_divs),
                "divergence_ids": [d["id"] for d in oracle_divs],
                "divergences_detail": oracle_divs,
                "challenge_gate_unmodeled_vectors": unmodeled_gate,
            },
            "failures": failures,
        },
        "vectors": [v.to_dict() for v in all_vectors],
    }

    if args.out:
        Path(args.out).parent.mkdir(parents=True, exist_ok=True)
        Path(args.out).write_text(json.dumps(document, indent=2, sort_keys=True) + "\n",
                                  encoding="utf-8", newline="\n")

    s = document["summary"]
    print("[static] anchors=%d/%d finite_import=%s rate_fallback=%s coin_clamp=%s" % (
        sum(1 for a in static["anchors"] if a["ok"]), len(static["anchors"]),
        static["finite_import"]["symbol"] if static["finite_import"] else None,
        static["constants"]["rate_fallback_f32_at_0x%x" % VA_RATE_FALLBACK_F32]["value"],
        static["constants"]["coin_clamp_f64_at_0x%x" % VA_COIN_CLAMP_F64]["value"]))
    print("[vectors] %d/%d passed %s" % (s["vectors_passed"], s["total_vectors"], counts_by_group))
    print("[p06_oracle] compared=%d matches=%d divergences=%d unmodeled_challenge_gate=%d" % (
        oracle_compared, oracle_matches, len(oracle_divs), len(unmodeled_gate)))
    for d in oracle_divs:
        print("  [oracle-divergence] %s real=%s oracle=%s reason=%s" % (
            d["id"], d["real"], d["oracle"], d["reason"]))
    for v in all_vectors:
        if not v.passed():
            print("  [FAIL] %s: %s" % (v.id, json.dumps(v.checks, ensure_ascii=False)))
    for f in failures:
        print("[FAIL] %s" % f)
    print("[summary] total=%d passed=%d failures=%d oracle_divergences=%d" % (
        len(all_vectors), s["vectors_passed"], len(failures), len(oracle_divs)))
    if args.check and failures:
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
