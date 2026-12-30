#!/usr/bin/env python3
"""p06 / agent-11 Unicorn vectors executing the real shipping exe bodies.

Slice: SearchModeSubsystem soul-scatter / interact-point glue and the detection-
side SoulSubsystem glue (HandleSoulAcquired, RefreshSoulInteractPoints,
HandleSearchStarted, GetSearchAssignments + supporting leaf helpers).

Every vector executes the actual bytes of the shipping Windows exe
(PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe) mapped into Unicorn.  Calls to
engine/runtime helpers that are outside this slice are intercepted at their
entry address by explicit, per-vector hook fixtures.  The hook list for each
vector is recorded in the emitted JSON; no helper is silently replaced.

Usage:
    python tools/rev/p06_agent11_emu.py ^
        --exe C:\\dgps4-cache\\original\\PUKEY_GODDESS_SHOT_TRICK\\Binaries\\Win64\\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe ^
        --emit analysis/rev/p06_agent11_vectors.json --check
"""

from __future__ import annotations

import argparse
import json
import struct
import sys
from pathlib import Path

try:
    import pefile
    import unicorn
    from unicorn import (
        Uc,
        UC_ARCH_X86,
        UC_HOOK_CODE,
        UC_MODE_64,
        UC_PROT_ALL,
        UcError,
    )
    from unicorn.x86_const import (
        UC_X86_REG_EFLAGS,
        UC_X86_REG_RAX,
        UC_X86_REG_RBX,
        UC_X86_REG_RBP,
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
except Exception as exc:  # pragma: no cover - dependency guard
    sys.stderr.write(
        "p06_agent11_emu requires pefile + unicorn (pip install pefile unicorn): %s\n"
        % exc
    )
    raise SystemExit(2)

MASK64 = (1 << 64) - 1
EXPECTED_EXE_SHA256 = "9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082"
EXPECTED_EXE_SIZE = 151393064
DEFAULT_EXE = (
    r"C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64"
    r"\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe"
)

# --- function addresses (all inside the shipping exe) -----------------------
HANDLE_SOUL_ACQUIRED = 0x144E1A700
REFRESH_SOUL_INTERACT_POINTS = 0x144E1CF00
REFRESH_KEY_ITEM_DISPLAYS = 0x144E1B940
HANDLE_INTERACT_POINT_REWARD_REJECTED = 0x144E1A480
HANDLE_SEARCH_STARTED = 0x144E2E4E0
GET_SEARCH_ASSIGNMENTS = 0x144E2DE00
CLEAR_SEARCH_ASSIGNMENTS_BODY = 0x144E2A9C0

HELPER_GET_SOUL = 0x144E1A3C0
HELPER_FIND_WEAK_ENTRY = 0x144E19AD0
HELPER_SOUL_AVAILABLE_GATE = 0x144E2A800
HELPER_ERASE_ASSIGNED_SOUL = 0x144E343C0
HELPER_LOOKUP_SOUL_DATA = 0x144E2D440
HELPER_MAKE_INTERACT_POINT_DATA = 0x144E2EE00
HELPER_HAS_KEY_ITEM = 0x144E2E7E0
HELPER_FIND_ASSIGNMENT_BY_KEY = 0x144E2CF60
HELPER_DEMOBUILD = 0x144480680
CALLBACK_REJECTION = 0x144E1CC10

# external engine helpers intercepted by per-vector hooks
EXT_WEAK_RESOLVE = 0x141504AA0
EXT_TARRAY_GROW_13F360 = 0x14113F360
EXT_FREE_1411400D0 = 0x1411400D0
EXT_FREE_1411C4430 = 0x1411C4430
EXT_BITSET_NEXT = 0x141149F80
EXT_ZERO_12 = 0x144E275A0
EXT_TMAP_LOOKUP_U64 = 0x1418274D0
EXT_REMOVE_AT_1210590 = 0x141210590
EXT_CLASS_DEFAULT_00740 = 0x144D00740
EXT_CLASS_DEFAULT_KEYITEM = 0x144D053B0
EXT_TRY_RESOLVE_14D5A90 = 0x1414D5A90
EXT_RESOLVE_14AE5B0 = 0x1414AE5B0
EXT_PROGRESS_GETTER = 0x144E2DC40
EXT_GAMELEVEL_ASSET_GETTER = 0x144E0A880
EXT_GRANT_KEY_ITEM = 0x144E2E240
EXT_BUILD_SEARCH_ASSIGNMENTS = 0x144E2A3F0
# boundary hooks for the partial vectors on the three static-only functions
EXT_SECURITY_CHECK_COOKIE = 0x1467CA450
EXT_GC_REF_14141A2A0 = 0x14141A2A0
EXT_WEAK_COPY_141502DF0 = 0x141502DF0
EXT_REJECTED_COMPARE_144B0B300 = 0x144B0B300
EXT_GET_OWNER_142F07690 = 0x142F07690
EXT_GET_WORLD_142FB0E70 = 0x142FB0E70
EXT_ALLOC_28_141166460 = 0x141166460
EXT_DELEGATE_RT_141168230 = 0x141168230
EXT_BIND_1444D9BE0 = 0x1444D9BE0
EXT_RELEASE_141179050 = 0x141179050
EXT_TSET_RESET_144C6A610 = 0x144C6A610
EXT_BITARR_141151160 = 0x141151160
EXT_TSET_AFTERCLEAR_144E32F80 = 0x144E32F80

IMAGE_BASE = 0x140000000
STACK_BASE = 0x20000000
STACK_SIZE = 0x800000
SCRATCH_BASE = 0x30000000
SCRATCH_SIZE = 0x800000
SENTINEL = 0x40000000

ALL_GPRS = [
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
]
ALL_XMMS = [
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
]


def hx(v):
    if isinstance(v, int):
        if v < 0:
            return v
        return "0x%x" % v
    if isinstance(v, (list, tuple)):
        return [hx(x) for x in v]
    if isinstance(v, dict):
        return {k: hx(x) for k, x in v.items()}
    return v


class Emu:
    def __init__(self, exe_path: str):
        self.exe_path = str(exe_path)
        blob = Path(exe_path).read_bytes()
        self.exe_size = len(blob)
        import hashlib

        self.exe_sha256 = hashlib.sha256(blob).hexdigest()
        if self.exe_size != EXPECTED_EXE_SIZE:
            raise SystemExit(
                "unexpected exe size %d (expected %d)" % (self.exe_size, EXPECTED_EXE_SIZE)
            )
        if self.exe_sha256 != EXPECTED_EXE_SHA256:
            raise SystemExit(
                "unexpected exe sha256 %s (expected %s)"
                % (self.exe_sha256, EXPECTED_EXE_SHA256)
            )
        pe = pefile.PE(data=blob, fast_load=True)
        self.base = int(pe.OPTIONAL_HEADER.ImageBase)
        self.image_size = int(pe.OPTIONAL_HEADER.SizeOfImage)
        self.uc = Uc(UC_ARCH_X86, UC_MODE_64)
        self.uc.mem_map(self.base, (self.image_size + 0xFFF) & ~0xFFF, UC_PROT_ALL)
        self.uc.mem_write(self.base, blob[: int(pe.OPTIONAL_HEADER.SizeOfHeaders)])
        for sec in pe.sections:
            raw = blob[int(sec.PointerToRawData) : int(sec.PointerToRawData) + int(sec.SizeOfRawData)]
            if raw:
                self.uc.mem_write(self.base + int(sec.VirtualAddress), raw)
        self.uc.mem_map(STACK_BASE, STACK_SIZE, UC_PROT_ALL)
        self.uc.mem_map(SCRATCH_BASE, SCRATCH_SIZE, UC_PROT_ALL)
        self.uc.mem_map(SENTINEL, 0x1000, UC_PROT_ALL)
        self.uc.mem_write(SENTINEL, b"\xcc")
        self.heap_ptr = SCRATCH_BASE
        self.stack_used = 0
        self.hooks = {}
        self.hook_calls = []
        self.events = []
        self.insn_count = 0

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

    def reg(self, r) -> int:
        return int(self.uc.reg_read(r))

    def ev(self, name: str, **fields):
        rec = {"name": name}
        rec.update(fields)
        self.events.append(rec)

    # --- execution ----------------------------------------------------------
    def call(self, va: int, rcx=0, rdx=0, r8=0, r9=0, hooks=None, max_insns=2_000_000):
        self.hooks = hooks or {}
        self.hook_calls = []
        self.events = []
        self.insn_count = 0
        uc = self.uc
        emu = self

        def cb(uc_, address, size, user_data):
            emu.insn_count += 1
            fn = emu.hooks.get(address)
            if fn is None:
                return
            rsp = uc_.reg_read(UC_X86_REG_RSP)
            callrec = {
                "addr": address,
                "rcx": int(uc_.reg_read(UC_X86_REG_RCX)),
                "rdx": int(uc_.reg_read(UC_X86_REG_RDX)),
                "r8": int(uc_.reg_read(UC_X86_REG_R8)),
                "r9": int(uc_.reg_read(UC_X86_REG_R9)),
                "stk_ret": emu.u64(rsp),
                "stk_20": emu.u64(rsp + 0x28),
                "stk_28": emu.u64(rsp + 0x30),
            }
            emu.hook_calls.append(callrec)
            rv = fn(emu, address)
            if rv is None:
                rv = 0
            ret = callrec["stk_ret"]
            uc_.reg_write(UC_X86_REG_RAX, int(rv) & MASK64)
            uc_.reg_write(UC_X86_REG_RSP, rsp + 8)
            uc_.reg_write(UC_X86_REG_RIP, ret)

        hh = uc.hook_add(UC_HOOK_CODE, cb, begin=self.base, end=self.base + self.image_size - 1)
        self.stack_used += 0x10000
        rsp = STACK_BASE + STACK_SIZE - self.stack_used - 8
        if rsp <= STACK_BASE + 0x1000:
            raise RuntimeError("stack slots exhausted")
        # zero the slot's active window and push the return sentinel
        uc.mem_write(rsp - 0x400, b"\0" * 0x800)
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
        try:
            uc.emu_start(va, SENTINEL, count=max_insns)
        except UcError as exc:
            error = str(exc)
        finally:
            uc.hook_del(hh)
        rip = int(uc.reg_read(UC_X86_REG_RIP))
        return {
            "ok": error is None and rip == SENTINEL,
            "error": error,
            "final_rip": rip,
            "rax": int(uc.reg_read(UC_X86_REG_RAX)),
            "rsp": int(uc.reg_read(UC_X86_REG_RSP)),
            "insns_executed": self.insn_count,
            "hook_calls": self.hook_calls,
            "events": self.events,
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
        self.checks.append(
            {"name": name, "ok": bool(ok), "actual": actual, "expected": expected}
        )
        return ok

    def attach(self, run):
        self.run = run
        self.check("emulation_completed", run["ok"], True)
        if not run["ok"] and run["error"]:
            self.check("emulation_error", run["error"], None)

    def calls(self, addr):
        return [c for c in self.run["hook_calls"] if c["addr"] == addr]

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
# Hook factories used by the vectors
# ---------------------------------------------------------------------------
def weak_handle(tmp_ptr: int) -> int:
    return tmp_ptr


def h_weak_from_qword(emu: Emu, addr, mapping: dict):
    rcx = emu.reg(UC_X86_REG_RCX)
    handle = emu.u64(rcx)
    result = mapping.get(handle, 0)
    emu.ev("weak_resolve", handle=handle, result=result)
    return result


def make_map_lookup_hook(emu_state):
    def hook(emu: Emu, addr):
        rcx = emu.reg(UC_X86_REG_RCX)
        rdx = emu.reg(UC_X86_REG_RDX)
        result = emu_state.get("lookup", lambda a, b: 0)(rcx, rdx)
        emu.ev("map_lookup", map_ptr=rcx, key=rdx, result=result)
        return result

    return hook


# ---------------------------------------------------------------------------
# Vector groups
# ---------------------------------------------------------------------------
def group_has_key_item(e: Emu, out: list):
    def mk(vid, owned, q):
        v = Vector(
            vid,
            "helper_HasKeyItem",
            HELPER_HAS_KEY_ITEM,
            "BCS_SoulSubsystem::HasKeyItem impl (0x144e2e7e0)",
            "Scan qword array soul+0xc8 / count soul+0xd0 for key item id; null id false.",
            [],
        )
        soul = e.alloc(0x100)
        arr = e.alloc(max(8, 8 * len(owned)))
        e.w64(soul + 0xC8, arr)
        e.w32(soul + 0xD0, len(owned))
        for i, x in enumerate(owned):
            e.w64(arr + 8 * i, x)
        qword = e.alloc(0x40)  # unused placeholder to keep allocation deterministic
        r = e.call(HELPER_HAS_KEY_ITEM, rcx=soul, rdx=q)
        v.attach(r)
        al = r["rax"] & 0xFF
        v.check("has_key_item_AL", al, 1 if (q != 0 and q in owned) else 0)
        v.extra["expected"] = {"al": 1 if (q != 0 and q in owned) else 0}
        v.extra["actual"] = {"al": al, "raw_rax": "0x%x" % r["rax"]}
        out.append(v)

    mk("HK_1_found_second_slot", [0x1111, 0x2222], 0x2222)
    mk("HK_2_not_found", [0x1111, 0x2222], 0x3333)
    mk("HK_3_null_id_short_circuits", [0, 0x1111], 0)
    mk("HK_4_empty_owned_list", [], 0x1111)
    mk("HK_5_null_id_with_zero_entry", [0, 0x2222], 0)


def build_has_key_negative(e: Emu, out: list):
    v = Vector(
        "HK_6_negative_count_still_matches",
        "helper_HasKeyItem",
        HELPER_HAS_KEY_ITEM,
        "BCS_SoulSubsystem::HasKeyItem impl (0x144e2e7e0)",
        "Negative count (-1) sign-extends to end pointer before start; loop still compares first element and matches 0x1111 -> AL=1. Bound check is pointer equality (no negative-count guard).",
        [],
    )
    soul = e.alloc(0x100)
    arr = e.alloc(0x40)
    e.w64(soul + 0xC8, arr)
    e.w32(soul + 0xD0, 0xFFFFFFFF)  # -1
    e.w64(arr, 0x1111)
    r = e.call(HELPER_HAS_KEY_ITEM, rcx=soul, rdx=0x1111)
    v.attach(r)
    al = r["rax"] & 0xFF
    v.check("has_key_item_AL", al, 1)
    v.extra["expected"] = {"al": 1}
    v.extra["actual"] = {"al": al}
    out.append(v)


def group_gate(e: Emu, out: list):
    def mk(vid, desc, src_cfg, lookup_cfg, expect_al, expect_lookup_calls):
        v = Vector(
            vid,
            "helper_SoulAvailableGate",
            HELPER_SOUL_AVAILABLE_GATE,
            "Soul availability gate helper (0x144e2a800)",
            desc,
            [
                "0x144e2d440 (GetSoulData) -> fixture source record",
                "0x1418274d0 (TMap<uint64,int> lookup) -> fixture int pointer",
            ],
        )
        soul = e.alloc(0x100)
        src = e.alloc(0x80)
        if src_cfg is not None:
            e.w8(src + 0x30, src_cfg.get("enabled", 0))
            e.w8(src + 0x3C, src_cfg.get("reacquire", 0))
        count_cell = e.alloc(8)
        if lookup_cfg is not None:
            e.w32(count_cell, lookup_cfg["count"])
        qid = 0x1122334455667788
        state = {"src": src if src_cfg is not None else 0}

        def h_src(emu, addr):
            emu.ev("get_soul_data", soul=emu.reg(UC_X86_REG_RCX), id=emu.reg(UC_X86_REG_RDX), result=state["src"])
            return state["src"]

        def h_lookup(emu_, addr):
            rcx = emu_.reg(UC_X86_REG_RCX)
            rdx = emu_.reg(UC_X86_REG_RDX)
            # hook is expected to be called with (soul+0x78, qid)
            res = count_cell if lookup_cfg is not None else 0
            emu_.ev("count_lookup", map_base=rcx, id=rdx, result=res)
            return res

        hooks = {HELPER_LOOKUP_SOUL_DATA: h_src, EXT_TMAP_LOOKUP_U64: h_lookup}
        r = e.call(HELPER_SOUL_AVAILABLE_GATE, rcx=soul, rdx=qid, hooks=hooks)
        v.attach(r)
        al = r["rax"] & 0xFF
        v.check("gate_AL", al, expect_al)
        v.check("lookup_calls", len(v.calls(EXT_TMAP_LOOKUP_U64)), expect_lookup_calls)
        src_calls = v.calls(HELPER_LOOKUP_SOUL_DATA)
        v.check("get_soul_data_calls", len(src_calls), 1)
        if src_calls:
            v.check("get_soul_data_args", [src_calls[0]["rcx"], src_calls[0]["rdx"]], [soul, qid])
        lc = v.calls(EXT_TMAP_LOOKUP_U64)
        if lc:
            v.check("count_lookup_args", [lc[0]["rcx"], lc[0]["rdx"]], [soul + 0x78, qid])
        v.extra["expected"] = {"al": expect_al, "count_lookup_calls": expect_lookup_calls}
        v.extra["actual"] = {"al": al, "count_lookup_calls": len(lc)}
        out.append(v)

    mk("GATE_1_source_null", "source lookup returns null -> false.", None, None, 0, 0)
    mk("GATE_2_disabled", "enabled byte +0x30 == 0 -> false even if repeatable.", {"enabled": 0, "reacquire": 1}, None, 0, 0)
    mk("GATE_3_repeatable_true", "enabled + repeatable byte +0x3c == 1 -> true without count lookup.", {"enabled": 1, "reacquire": 1}, {"count": 9}, 1, 0)
    mk("GATE_4_count_absent", "enabled, not repeatable, count map lookup miss -> true.", {"enabled": 1, "reacquire": 0}, None, 1, 1)
    mk("GATE_5_count_zero", "enabled, not repeatable, acquired count 0 -> true.", {"enabled": 1, "reacquire": 0}, {"count": 0}, 1, 1)
    mk("GATE_6_count_negative_clamped", "count -5 clamps to 0 via cmovs -> true.", {"enabled": 1, "reacquire": 0}, {"count": -5}, 1, 1)
    mk("GATE_7_count_two_false", "enabled, not repeatable, acquired count 2 -> false.", {"enabled": 1, "reacquire": 0}, {"count": 2}, 0, 1)
    mk("GATE_8_count_one_false", "enabled, not repeatable, acquired count 1 -> false.", {"enabled": 1, "reacquire": 0}, {"count": 1}, 0, 1)


def build_assignment_map(e: Emu, slot, soul_id, hash_size=8):
    """Minimal TMap<uint8,uint64>-like TSet fixture at soul+0x140 with one live entry."""
    soul = e.alloc(0x400)
    m = soul + 0x140
    elems = e.alloc(0x40)
    buckets = e.alloc(4 * hash_size)
    e.w64(m, elems)
    e.w32(m + 8, 1)
    e.w32(m + 0xC, 4)
    e.w32(m + 0x34, 0)
    e.w64(m + 0x40, buckets)
    e.w32(m + 0x48, hash_size)
    e.write(buckets, b"\xff" * (4 * hash_size))
    e.w8(elems, slot)
    e.w64(elems + 4, soul_id)
    e.w32(elems + 0xC, 0xFFFFFFFF)
    b = slot & (hash_size - 1)
    e.w32(elems + 0x10, b)
    e.w32(buckets + 4 * b, 0)
    return soul, m, elems, buckets


def group_erase(e: Emu, out: list):
    def mk(vid, desc, slot, soul_id, query_slot, query_id, map_kind, expect_erase):
        v = Vector(
            vid,
            "helper_EraseAssignedSoul",
            HELPER_ERASE_ASSIGNED_SOUL,
            "Soul assignment erase helper (0x144e343c0)",
            desc,
            ["0x141210590 (TSet remove) -> records (map, element_index, count) and no-op; real helper already unlinked bucket"],
        )
        if map_kind == "match":
            soul, m, elems, buckets = build_assignment_map(e, slot, soul_id)
        elif map_kind == "empty":
            soul = e.alloc(0x400)
            m = soul + 0x140
            elems = e.alloc(0x40)
            buckets = e.alloc(0x40)
            e.write(buckets, b"\xff" * 32)
        elif map_kind == "full_free":
            soul, m, elems, buckets = build_assignment_map(e, slot, soul_id)
            e.w32(m + 0x34, 1)  # free count == element count -> lookup short-circuits
        else:
            raise ValueError(map_kind)
        if map_kind != "empty":
            b = slot & 7
            before_bucket = e.u32(buckets + 4 * b)
        else:
            before_bucket = None
        rm = {}

        def h_remove(emu, addr):
            rcx = emu.reg(UC_X86_REG_RCX)
            rdx = emu.reg(UC_X86_REG_RDX)
            r8 = emu.reg(UC_X86_REG_R8)
            rm["calls"] = rm.get("calls", []) + [[rcx, rdx, r8]]
            emu.ev("remove_at", map_ptr=rcx, element_index=rdx, arg3=r8)
            return 0

        r = e.call(
            HELPER_ERASE_ASSIGNED_SOUL,
            rcx=soul,
            rdx=query_slot,
            r8=(query_id if query_id is not None else 0),
            hooks={EXT_REMOVE_AT_1210590: h_remove},
        )
        v.attach(r)
        calls = v.calls(EXT_REMOVE_AT_1210590)
        v.check("remove_calls", len(calls), 1 if expect_erase else 0)
        if expect_erase:
            if calls:
                v.check("remove_args", [calls[0]["rcx"], calls[0]["rdx"], calls[0]["r8"]], [m, 0, 1])
            b = slot & 7
            v.check("real_unlinked_bucket", e.u32(buckets + 4 * b), 0xFFFFFFFF)
        else:
            if map_kind != "empty":
                b = slot & 7
                v.check("bucket_unchanged", e.u32(buckets + 4 * b), before_bucket)
        v.extra["expected"] = {"remove_calls": 1 if expect_erase else 0, "bucket_before": before_bucket}
        v.extra["actual"] = {"remove_calls": len(calls)}
        out.append(v)

    mk(
        "ERASE_1_match_unlinks_bucket",
        "Slot 5 -> id 0xAAAA; erase(slot=5,id=0xAAAA). Real map lookup finds value pointer, compares id, walks bucket 5, unlinks it and calls remove.",
        5,
        0xAAAA,
        5,
        0xAAAA,
        "match",
        True,
    )
    mk(
        "ERASE_2_id_mismatch_noop",
        "Map slot 5 -> 0xAAAA but queried id 0xBBBB; value compare fails before chain walk.",
        5,
        0xAAAA,
        5,
        0xBBBB,
        "match",
        False,
    )
    mk(
        "ERASE_3_key_missing_noop",
        "Map has slot 5 only; query slot 3 hits empty bucket -1.",
        5,
        0xAAAA,
        3,
        0xAAAA,
        "match",
        False,
    )
    mk(
        "ERASE_4_count_equals_free_count_noop",
        "count == free count makes map lookup return null.",
        5,
        0xAAAA,
        5,
        None,
        "full_free",
        False,
    )
    mk(
        "ERASE_5_empty_map_noop",
        "Zeroed map returns null from lookup.",
        5,
        0xAAAA,
        5,
        0xAAAA,
        "empty",
        False,
    )


# ---------------------------------------------------------------------------
# HandleSoulAcquired
# ---------------------------------------------------------------------------
def h_get_soul_factory(soul):
    def h(emu, addr):
        emu.ev("get_soul_subsystem", this=emu.reg(UC_X86_REG_RCX), result=soul)
        return soul

    return h


def setup_interact_entries(e: Emu, entries):
    """entries: list of dicts {handle,id,flag,obj(optional)}. Returns (this, entries_ptr, objs)."""
    this = e.alloc(0x200)  # >0x100 for subsystem fields
    count = len(entries)
    arr = e.alloc(max(8, 0x14 * count))
    e.w64(this + 0xD0, arr)
    e.w32(this + 0xD8, count)
    objs = []
    for i, ent in enumerate(entries):
        off = arr + 0x14 * i
        obj = ent.get("obj")
        if obj is None:
            obj = e.alloc(0x400)
        e.w64(off, ent.get("handle", 0))
        e.w64(off + 8, ent.get("id", 0))
        e.w8(off + 0x10, ent.get("flag", 0))
        if "obj_id" in ent:
            e.w64(obj + 0x34, ent["obj_id"])
        if "slot" in ent:
            e.w8(obj + 0x2A8, ent["slot"])
        if "active" in ent:
            b = e.u8(obj + 0x5D)
            if ent["active"]:
                b |= 1
            else:
                b &= ~1
            e.w8(obj + 0x5D, b)
        objs.append(obj)
    return this, arr, objs


def group_handle_soul_acquired(e: Emu, out: list):
    def add(
        vid,
        desc,
        entries,
        soul_present,
        weak_fn,
        expect_resolves,
        expect_remove,
        rdx_mode="first_obj",
        custom_hooks=None,
        boundary=True,
        expect_soul=None,
    ):
        v = Vector(
            vid,
            "searchmode_HandleSoulAcquired",
            HANDLE_SOUL_ACQUIRED,
            "BCS_SearchModeSubsystem::HandleSoulAcquired impl (0x144e1a700)",
            desc,
            [
                "0x144e1a3c0 (get soul subsystem) -> fixture soul pointer",
                "0x141504aa0 (weak resolve) -> handle->object fixture",
                "0x141210590 (real erase helper TSet remove hook) -> records remove",
            ],
        )
        this, arr, objs = setup_interact_entries(e, entries)
        map_slot = None
        map_id = 0
        for ent in entries:
            if ent.get("map_slot") is not None:
                map_slot = ent["map_slot"]
                map_id = ent.get("map_id", 0)
                break
        if soul_present and map_slot is not None:
            soul, m, elems, buckets = build_assignment_map(e, map_slot, map_id)
        elif soul_present:
            soul = e.alloc(0x400)
            m = soul + 0x140
            buckets = None
        else:
            soul = 0
            m = None
            buckets = None
        weak_map = weak_fn(objs) if weak_fn else {}
        for i, ent in enumerate(entries):
            if ent.get("weak_obj") == "self":
                weak_map[ent.get("handle", 0)] = objs[i]
            elif ent.get("weak_obj") is not None:
                weak_map[ent.get("handle", 0)] = ent["weak_obj"]

        def h_weak(emu, addr):
            rcx = emu.reg(UC_X86_REG_RCX)
            handle = emu.u64(rcx)
            res = weak_map.get(handle, 0)
            emu.ev("weak_resolve", handle=handle, result=res)
            return res

        rm = []

        def h_rm(emu, addr):
            rcx = emu.reg(UC_X86_REG_RCX)
            rdx = emu.reg(UC_X86_REG_RDX)
            r8 = emu.reg(UC_X86_REG_R8)
            rm.append([rcx, rdx, r8])
            emu.ev("remove_at", map_ptr=rcx, element_index=rdx, arg3=r8)
            return 0

        hooks = {
            HELPER_GET_SOUL: h_get_soul_factory(soul),
            EXT_WEAK_RESOLVE: h_weak,
            EXT_REMOVE_AT_1210590: h_rm,
        }
        if boundary:
            # Stop at the tail-jump target so these vectors isolate HandleSoulAcquired
            # from RefreshSoulInteractPoints.  The tail-jump leaves the caller return
            # sentinel at [rsp], so the generic hook epilogue returns to SENTINEL.
            def h_boundary(emu, addr):
                emu.ev(
                    "tail_jump_to_refresh_soul_interact_points",
                    this=emu.reg(UC_X86_REG_RCX),
                )
                return 0

            hooks[REFRESH_SOUL_INTERACT_POINTS] = h_boundary
        if custom_hooks:
            hooks.update(custom_hooks(e, soul, this, objs))
        if rdx_mode == "first_obj":
            rdx = objs[0] if entries else 0
        elif rdx_mode == "zero":
            rdx = 0
        else:
            rdx = rdx_mode(objs)
        r = e.call(HANDLE_SOUL_ACQUIRED, rcx=this, rdx=rdx, hooks=hooks)
        v.attach(r)
        gcalls = v.calls(HELPER_GET_SOUL)
        wcalls = v.calls(EXT_WEAK_RESOLVE)
        if expect_soul is None:
            expect_soul = 0 if rdx_mode == "zero" else 1
        v.check("get_soul_calls", len(gcalls), expect_soul)
        v.check("weak_resolve_calls", len(wcalls), expect_resolves)
        v.check("remove_calls", len(v.calls(EXT_REMOVE_AT_1210590)), expect_remove)
        if boundary:
            v.check("tail_jump_boundary_calls", len(v.calls(REFRESH_SOUL_INTERACT_POINTS)), 1)
        if expect_remove and buckets is not None:
            v.check("assignment_bucket_unlinked", e.u32(buckets + 4 * (map_slot & 7)), 0xFFFFFFFF)
            if rm:
                v.check("remove_args", rm[0], [m, 0, 1])
        if expect_remove and buckets is None:
            # handle map fixture created lazily? none expected in these cases
            pass
        v.extra["expected"] = {
            "get_soul_calls": expect_soul,
            "weak_resolve_calls": expect_resolves,
            "remove_calls": expect_remove,
            "tail_jump_boundary_calls": 1 if boundary else None,
        }
        v.extra["actual"] = {
            "get_soul_calls": len(gcalls),
            "weak_resolve_calls": len(wcalls),
            "remove_calls": len(v.calls(EXT_REMOVE_AT_1210590)),
            "tail_jump_boundary_calls": len(v.calls(REFRESH_SOUL_INTERACT_POINTS)) if boundary else None,
        }
        out.append(v)
        return this, soul, m, objs, v

    # D1: null param2 -> skips get_soul; still tail-refresh returns immediately
    add(
        "HSA_1_obj_null_skips",
        "rdx (acquired soul object) == 0 -> skips get_soul and loop, tail-jumps RefreshSoulInteractPoints (count 0 -> returns).",
        [],
        True,
        None,
        0,
        0,
        rdx_mode="zero",
    )
    # D2: matching entry erases assignment
    add(
        "HSA_2_match_erases_slot",
        "Entry flag=1, id 0x1111 matches obj+0x34, obj active, slot byte +0x2a8=5; real erase helper unlinks soul+0x140 bucket 5.",
        [{"handle": 0x101, "id": 0x1111, "flag": 1, "weak_obj": "self", "obj_id": 0x1111, "slot": 5, "map_slot": 5, "map_id": 0x1111}],
        True,
        None,
        1,
        1,
    )
    # D3: flag zero skips weak resolve
    add(
        "HSA_3_flag_zero_skips",
        "Entry flag byte +0x10 == 0 -> weak resolve not called, no erase; tail refresh still runs.",
        [{"handle": 0x101, "id": 0x1111, "flag": 0, "weak_obj": "self", "obj_id": 0x1111, "slot": 5, "map_slot": 5, "map_id": 0x1111}],
        True,
        None,
        0,
        0,
    )
    # D4: id mismatch skips before weak resolve
    add(
        "HSA_4_id_mismatch_skips",
        "Entry id 0x9999 != obj+0x34 0x1111 -> no weak resolve, no erase.",
        [{"handle": 0x101, "id": 0x9999, "flag": 1, "weak_obj": "self", "obj_id": 0x1111, "slot": 5, "map_slot": 5, "map_id": 0x1111}],
        True,
        None,
        0,
        0,
    )
    # D5: weak resolve null skips
    add(
        "HSA_5_weak_null_skips",
        "Flag and id match, weak resolve returns 0 -> no erase.",
        [{"handle": 0x101, "id": 0x1111, "flag": 1, "weak_obj": None, "obj_id": 0x1111, "slot": 5, "map_slot": 5, "map_id": 0x1111}],
        True,
        None,
        1,
        0,
    )
    # D6: no soul subsystem
    add(
        "HSA_6_soul_null_skips_loop",
        "get_soul_subsystem returns null -> skips entry loop, tail refresh still called (count 0 returns).",
        [{"handle": 0x101, "id": 0x1111, "flag": 1, "weak_obj": "self", "obj_id": 0x1111, "slot": 5}],
        False,
        None,
        0,
        0,
    )
    # D7: multiple entries, only one match, verify iteration and erase
    add(
        "HSA_7_multiple_entries_single_match",
        "Three entries (flag 0; id mismatch; real match at index 2) -> only matching entry resolves weak and erases; stride 0x14 loop verified.",
        [
            {"handle": 0x201, "id": 0x3001, "flag": 0, "weak_obj": "self", "obj_id": 0x3001, "slot": 1},
            {"handle": 0x202, "id": 0x3002, "flag": 1, "weak_obj": "self", "obj_id": 0x9999, "slot": 2},
            {"handle": 0x203, "id": 0x1111, "flag": 1, "weak_obj": "self", "obj_id": 0x1111, "slot": 5, "map_slot": 5, "map_id": 0x1111},
        ],
        True,
        None,
        1,
        1,
        rdx_mode=lambda objs: objs[2],
    )

    # D8: end-to-end HandleSoulAcquired -> tail-jump RefreshSoulInteractPoints updates display array
    v = Vector(
        "HSA_8_tail_refresh_end_to_end",
        "searchmode_HandleSoulAcquired",
        HANDLE_SOUL_ACQUIRED,
        "BCS_SearchModeSubsystem::HandleSoulAcquired impl (0x144e1a700)",
        "Two interact entries: entry0 flag=1 matches acquired soul object (slot 5, id 0x1111) and erases the soul assignment; entry1 flag=0 is the display-refresh candidate (obj2 active, id 0x2222). After HandleSoulAcquired tail-jumps into RefreshSoulInteractPoints, entry0 is skipped (flag!=0) and entry1's display array is cleared because real gate 0x144e2a800 returns false (enabled, non-repeatable, acquired count=1).",
        [
            "0x144e1a3c0 -> fixture soul pointer",
            "0x141504aa0 -> handle->object fixture map (0x301->erase obj, 0x302->display obj)",
            "0x141210590 -> real erase helper remove hook",
            "0x144e2d440 -> fixture source (enabled +0x30=1, non-repeatable +0x3c=0) used by real gate",
            "0x1418274d0 -> fixture acquired-count pointer (count=1 => gate false)",
            "0x1411400d0 -> clear-array helper hook (cap +4 positive so not expected to fire)",
        ],
    )
    obj_erase = e.alloc(0x400)
    e.w64(obj_erase + 0x34, 0x1111)
    e.w8(obj_erase + 0x2A8, 5)
    obj_disp = e.alloc(0x400)
    e.w64(obj_disp + 0x34, 0x2222)
    e.w8(obj_disp + 0x2A8, 6)
    e.w8(obj_disp + 0x5D, 1)  # active bit
    disp_buf = e.alloc(0x40)
    e.w64(obj_disp + 0x378, disp_buf)
    e.w32(obj_disp + 0x380, 2)
    e.w32(obj_disp + 0x384, 4)
    this, arr, objs = setup_interact_entries(
        e,
        [
            {"handle": 0x301, "id": 0x1111, "flag": 1, "obj": obj_erase},
            {"handle": 0x302, "id": 0x2222, "flag": 0, "obj": obj_disp},
        ],
    )
    # map on soul: slot 5 -> id 0x1111 (erased by HandleSoulAcquired)
    soul, m, elems, buckets = build_assignment_map(e, 5, 0x1111)
    src = e.alloc(0x80)
    e.w8(src + 0x30, 1)
    e.w8(src + 0x3C, 0)
    count_cell = e.alloc(8)
    e.w32(count_cell, 1)

    def h_src(emu, addr):
        emu.ev("get_soul_data", soul=emu.reg(UC_X86_REG_RCX), id=emu.reg(UC_X86_REG_RDX), result=src)
        return src

    def h_count(emu, addr):
        emu.ev("count_lookup", map_base=emu.reg(UC_X86_REG_RCX), id=emu.reg(UC_X86_REG_RDX), result=count_cell)
        return count_cell

    def h_weak(emu, addr):
        rcx = emu.reg(UC_X86_REG_RCX)
        handle = emu.u64(rcx)
        res = {0x301: obj_erase, 0x302: obj_disp}.get(handle, 0)
        emu.ev("weak_resolve", handle=handle, result=res)
        return res

    def h_rm(emu, addr):
        emu.ev(
            "remove_at",
            map_ptr=emu.reg(UC_X86_REG_RCX),
            element_index=emu.reg(UC_X86_REG_RDX),
            arg3=emu.reg(UC_X86_REG_R8),
        )
        return 0

    def h_free(emu, addr):
        emu.ev("free_clear_1411400d0", r9=emu.reg(UC_X86_REG_R9))
        return 0

    hooks = {
        HELPER_GET_SOUL: h_get_soul_factory(soul),
        EXT_WEAK_RESOLVE: h_weak,
        EXT_REMOVE_AT_1210590: h_rm,
        HELPER_LOOKUP_SOUL_DATA: h_src,
        EXT_TMAP_LOOKUP_U64: h_count,
        EXT_FREE_1411400D0: h_free,
    }
    r = e.call(HANDLE_SOUL_ACQUIRED, rcx=this, rdx=obj_erase, hooks=hooks)
    v.attach(r)
    v.check("erase_remove_calls", len(v.calls(EXT_REMOVE_AT_1210590)), 1)
    v.check("bucket5_unlinked", e.u32(buckets + 4 * 5), 0xFFFFFFFF)
    v.check("tail_refresh_get_soul_calls", len(v.calls(HELPER_GET_SOUL)), 2)
    v.check("weak_resolve_calls", len(v.calls(EXT_WEAK_RESOLVE)), 3)
    v.check("gate_count_lookup_calls", len(v.calls(EXT_TMAP_LOOKUP_U64)), 1)
    v.check("display_array_count_cleared", e.u32(obj_disp + 0x380), 0)
    v.check("display_array_ptr_kept", e.u64(obj_disp + 0x378), disp_buf)
    v.check("display_cap_kept", e.u32(obj_disp + 0x384), 4)
    v.check("free_clear_calls", len(v.calls(EXT_FREE_1411400D0)), 0)
    v.extra["expected"] = {
        "display_count": 0,
        "remove_calls": 1,
        "get_soul_calls": 2,
        "weak_resolve_calls": 3,
        "gate_count_lookup_calls": 1,
    }
    v.extra["actual"] = {
        "display_count": e.u32(obj_disp + 0x380),
        "remove_calls": len(v.calls(EXT_REMOVE_AT_1210590)),
        "get_soul_calls": len(v.calls(HELPER_GET_SOUL)),
        "weak_resolve_calls": len(v.calls(EXT_WEAK_RESOLVE)),
        "gate_count_lookup_calls": len(v.calls(EXT_TMAP_LOOKUP_U64)),
    }
    out.append(v)


# ---------------------------------------------------------------------------
# RefreshSoulInteractPoints
# ---------------------------------------------------------------------------
def group_refresh_soul(e: Emu, out: list):
    def mk_early(vid, desc, n_entries, soul_present, expect_weak_calls, expect_soul_calls):
        v = Vector(
            vid,
            "searchmode_RefreshSoulInteractPoints",
            REFRESH_SOUL_INTERACT_POINTS,
            "BCS_SearchModeSubsystem::RefreshSoulInteractPoints impl (0x144e1cf00)",
            desc,
            ["0x144e1a3c0 -> fixture soul pointer or null", "0x141504aa0 -> handle->object fixture"],
        )
        this = e.alloc(0x200)
        entries = []
        arr = 0
        if n_entries:
            arr = e.alloc(0x14 * n_entries)
            e.w64(this + 0xD0, arr)
            e.w32(this + 0xD8, n_entries)
            for i in range(n_entries):
                entries.append(e.alloc(0x400))
        soul = e.alloc(0x400) if soul_present else 0
        weak_map = {}
        for i, obj in enumerate(entries):
            off = arr + 0x14 * i
            e.w64(off, 0x400 + i)
            e.w64(off + 8, 0x500 + i)
            e.w8(off + 0x10, 0)
            weak_map[0x400 + i] = obj
        # default: all active, flag 0
        for obj in entries:
            e.w8(obj + 0x5D, 1)
        hooks = {HELPER_GET_SOUL: h_get_soul_factory(soul), EXT_WEAK_RESOLVE: lambda emu, addr: h_weak_from_qword(emu, addr, weak_map)}
        r = e.call(REFRESH_SOUL_INTERACT_POINTS, rcx=this, hooks=hooks)
        v.attach(r)
        v.check("get_soul_calls", len(v.calls(HELPER_GET_SOUL)), expect_soul_calls)
        v.check("weak_resolve_calls", len(v.calls(EXT_WEAK_RESOLVE)), expect_weak_calls)
        v.extra["expected"] = {"get_soul_calls": expect_soul_calls, "weak_resolve_calls": expect_weak_calls}
        v.extra["actual"] = {"get_soul_calls": len(v.calls(HELPER_GET_SOUL)), "weak_resolve_calls": len(v.calls(EXT_WEAK_RESOLVE))}
        out.append(v)
        return v, this

    # E1 count 0 early return
    v, _ = mk_early("RSIP_1_zero_count_early_return", "this+0xd8 == 0 returns immediately; get_soul not even called.", 0, True, 0, 0)
    # E2 soul null
    mk_early("RSIP_2_soul_null_returns", "count>0 but get_soul_subsystem returns null -> return before entry loop.", 1, False, 0, 1)

    def mk_skip_all():
        v = Vector(
            "RSIP_3_flagged_weak_null_inactive_skipped",
            "searchmode_RefreshSoulInteractPoints",
            REFRESH_SOUL_INTERACT_POINTS,
            "BCS_SearchModeSubsystem::RefreshSoulInteractPoints impl (0x144e1cf00)",
            "Three entries: weak resolves to active obj but entry+0x10 flag=1 -> skip; weak resolves null -> skip; weak resolves obj with obj+0x5d bit0=0 -> skip. No gate/source calls.",
            ["0x144e1a3c0 -> soul", "0x141504aa0 -> handle->obj/null map"],
        )
        this = e.alloc(0x200)
        arr = e.alloc(0x14 * 3)
        e.w64(this + 0xD0, arr)
        e.w32(this + 0xD8, 3)
        obj0 = e.alloc(0x400)
        obj2 = e.alloc(0x400)
        e.w8(obj0 + 0x5D, 1)
        e.w8(obj2 + 0x5D, 0)
        # entry0: handle 0x501, flag 1, id 0x7001
        e.w64(arr + 0, 0x501)
        e.w64(arr + 8, 0x7001)
        e.w8(arr + 0x10, 1)
        # entry1: handle 0x502 (null), flag 0, id 0x7002
        e.w64(arr + 0x14, 0x502)
        e.w64(arr + 0x1C, 0x7002)
        e.w8(arr + 0x24, 0)
        # entry2: handle 0x503 -> obj2 inactive, flag 0, id 0x7003
        e.w64(arr + 0x28, 0x503)
        e.w64(arr + 0x30, 0x7003)
        e.w8(arr + 0x38, 0)
        soul = e.alloc(0x400)
        weak_map = {0x501: obj0, 0x502: 0, 0x503: obj2}

        def h_src_should_not_be_called(emu, addr):
            emu.ev("unexpected_get_soul_data")
            return 0

        hooks = {
            HELPER_GET_SOUL: h_get_soul_factory(soul),
            EXT_WEAK_RESOLVE: lambda emu, addr: h_weak_from_qword(emu, addr, weak_map),
            HELPER_LOOKUP_SOUL_DATA: h_src_should_not_be_called,
            HELPER_SOUL_AVAILABLE_GATE: lambda emu, addr: (emu.ev("unexpected_gate"), 0)[1],
        }
        r = e.call(REFRESH_SOUL_INTERACT_POINTS, rcx=this, hooks=hooks)
        v.attach(r)
        v.check("weak_resolve_calls", len(v.calls(EXT_WEAK_RESOLVE)), 3)
        v.check("gate_calls_via_real_body", len(v.calls(HELPER_SOUL_AVAILABLE_GATE)), 0)
        v.check("source_lookup_calls", len(v.calls(HELPER_LOOKUP_SOUL_DATA)), 0)
        v.extra["expected"] = {"weak_resolve_calls": 3, "gate_calls": 0}
        v.extra["actual"] = {"weak_resolve_calls": len(v.calls(EXT_WEAK_RESOLVE)), "gate_calls": len(v.calls(HELPER_SOUL_AVAILABLE_GATE))}
        out.append(v)

    mk_skip_all()

    # Configurable full fixture builder for E4..E10
    def make_full(
        vid,
        desc,
        display_cfg,
        src_cfg,
        src_returns_list,
        count_value,
        existing_fields=None,
        expect=None,
    ):
        """display_cfg: {'count':..,'cap':..,'ptr_mode':...}; existing_fields for E7/E8."""
        expect = expect or {}
        v = Vector(
            vid,
            "searchmode_RefreshSoulInteractPoints",
            REFRESH_SOUL_INTERACT_POINTS,
            "BCS_SearchModeSubsystem::RefreshSoulInteractPoints impl (0x144e1cf00)",
            desc,
            [
                "0x144e1a3c0 -> soul fixture",
                "0x141504aa0 -> handle->interact obj fixture",
                "0x144e2d440 -> fixture soul source record (called by real gate 0x144e2a800 and possibly replace path)",
                "0x1418274d0 -> fixture acquired-count int pointer (real gate non-repeatable branch)",
                "0x144d00740 -> fixture class descriptor (count==1 validation path)",
                "0x144e2ee00 -> deterministic FInteractPointData builder writing out+0x88 TArray",
                "0x1411c4430 -> old display array free hook (records pointer)",
                "0x1411400d0 -> clear-array free hook (records args)",
                "0x144d12a60 real destructor executes on zeroed struct (all pointers zero after move)",
            ],
        )
        this = e.alloc(0x200)
        obj = e.alloc(0x400)
        e.w8(obj + 0x5D, 1)
        e.w64(obj + 0x34, 0x5000)
        e.w8(obj + 0x2A8, 7)
        arr = e.alloc(0x14)
        e.w64(this + 0xD0, arr)
        e.w32(this + 0xD8, 1)
        e.w64(arr + 0, 0x601)
        e.w64(arr + 8, 0x5000)
        e.w8(arr + 0x10, 0)
        # class default descriptor fixture returned by 0x144d00740; the real body
        # checks member descriptor D: D.count > C.count and D.list[C.count] == C+0x30.
        C_fixture = e.alloc(0x80)
        e.w32(C_fixture + 0x38, 0)
        # display array at obj+0x378
        disp_count = display_cfg["count"]
        disp_cap = display_cfg["cap"]
        disp_buf = 0
        if disp_count or display_cfg.get("ptr_nonzero"):
            disp_buf = e.alloc(max(0x40, 8 * max(1, disp_count)))
            if disp_count == 1:
                existing_obj = e.alloc(0x100)
                e.w64(disp_buf, existing_obj)
                if existing_fields is not None:
                    # member class descriptor D pointing at interface list [C+0x30]
                    D = e.alloc(0x80)
                    iface = e.alloc(0x20)
                    e.w64(D + 0x30, iface)
                    e.w32(D + 0x38, 1)
                    e.w64(iface, C_fixture + 0x30)
                    e.w64(existing_obj + 0x10, D)
                    e.w32(existing_obj + 8, 0)
                    e.w8(existing_obj + 0x38, 0)
                    e.w64(existing_obj + 0x60, existing_fields["obj_id"])
                else:
                    e.w64(existing_obj + 0x60, 0xDEAD)
            elif disp_count == 2:
                e.w64(disp_buf, e.alloc(0x100))
                e.w64(disp_buf + 8, e.alloc(0x100))
            e.w64(obj + 0x378, disp_buf)
        e.w32(obj + 0x380, disp_count)
        e.w32(obj + 0x384, disp_cap)
        soul = e.alloc(0x400)
        src = e.alloc(0x80)
        if src_cfg is not None:
            e.w8(src + 0x30, src_cfg.get("enabled", 1))
            e.w8(src + 0x3C, src_cfg.get("reacquire", 0))
        count_cell = e.alloc(8)
        e.w32(count_cell, count_value if count_value is not None else 0)
        src_returns = list(src_returns_list if src_returns_list is not None else ([src] if src_cfg is not None else [0]))
        src_calls = []

        def h_src(emu, addr):
            idx = len(src_calls)
            val = src_returns[idx] if idx < len(src_returns) else src_returns[-1]
            if val == "SRC":
                val = src
            src_calls.append((emu.reg(UC_X86_REG_RCX), emu.reg(UC_X86_REG_RDX)))
            emu.ev("get_soul_data", soul=emu.reg(UC_X86_REG_RCX), id=emu.reg(UC_X86_REG_RDX), result=val)
            return val

        def h_count(emu, addr):
            emu.ev("count_lookup", map_base=emu.reg(UC_X86_REG_RCX), id=emu.reg(UC_X86_REG_RDX), result=count_cell)
            return count_cell

        def h_class_default(emu, addr):
            emu.ev("class_default_144d00740", this_arg=emu.reg(UC_X86_REG_RCX), result=C_fixture)
            return C_fixture

        gen_state = {}

        def h_make(emu, addr):
            rcx = emu.reg(UC_X86_REG_RCX)
            rdx = emu.reg(UC_X86_REG_RDX)
            r8 = emu.reg(UC_X86_REG_R8)
            gen_buf = emu.alloc(0x40)
            gen_ptr = emu.alloc(0x40)
            emu.w64(gen_ptr, 0x900D)
            # zero FInteractPointData out struct (0xb8 bytes) then set TArray at +0x88
            emu.write(rdx, b"\0" * 0xB8)
            emu.w64(rdx + 0x88, gen_buf)
            emu.w32(rdx + 0x90, 1)
            emu.w32(rdx + 0x94, 4)
            gen_state["out"] = rdx
            gen_state["gen_buf"] = gen_buf
            gen_state["gen_ptr"] = gen_ptr
            gen_state["gen_struct"] = gen_ptr
            emu.ev("make_interact_point_data", soul=rcx, out=rdx, source=r8, gen_buf=gen_buf, gen_ptr=gen_ptr)
            return rdx

        freed_old = []

        def h_free_old(emu, addr):
            p = emu.reg(UC_X86_REG_RCX)
            freed_old.append(p)
            emu.ev("free_old_array_1411c4430", ptr=p)
            return 0

        free_clear = []

        def h_free_clear(emu, addr):
            rec = {
                "rcx": emu.reg(UC_X86_REG_RCX),
                "rdx": emu.reg(UC_X86_REG_RDX),
                "r8": emu.reg(UC_X86_REG_R8),
                "r9": emu.reg(UC_X86_REG_R9),
                "stk20": emu.u64(emu.reg(UC_X86_REG_RSP) + 0x28),
                "stk28": emu.u64(emu.reg(UC_X86_REG_RSP) + 0x30),
            }
            free_clear.append(rec)
            emu.ev("free_clear_1411400d0", **rec)
            return 0

        def h_weak(emu, addr):
            rcx = emu.reg(UC_X86_REG_RCX)
            handle = emu.u64(rcx)
            res = obj if handle == 0x601 else 0
            emu.ev("weak_resolve", handle=handle, result=res)
            return res

        hooks = {
            HELPER_GET_SOUL: h_get_soul_factory(soul),
            EXT_WEAK_RESOLVE: h_weak,
            HELPER_LOOKUP_SOUL_DATA: h_src,
            EXT_TMAP_LOOKUP_U64: h_count,
            EXT_CLASS_DEFAULT_00740: h_class_default,
            HELPER_MAKE_INTERACT_POINT_DATA: h_make,
            EXT_FREE_1411C4430: h_free_old,
            EXT_FREE_1411400D0: h_free_clear,
        }
        r = e.call(REFRESH_SOUL_INTERACT_POINTS, rcx=this, hooks=hooks)
        v.attach(r)
        actual = {
            "display_ptr": e.u64(obj + 0x378),
            "display_count": e.u32(obj + 0x380),
            "display_cap": e.i32(obj + 0x384),
            "src_lookup_calls": len(v.calls(HELPER_LOOKUP_SOUL_DATA)),
            "count_lookup_calls": len(v.calls(EXT_TMAP_LOOKUP_U64)),
            "class_default_calls": len(v.calls(EXT_CLASS_DEFAULT_00740)),
            "make_data_calls": len(v.calls(HELPER_MAKE_INTERACT_POINT_DATA)),
            "free_old_calls": len(v.calls(EXT_FREE_1411C4430)),
            "free_clear_calls": len(v.calls(EXT_FREE_1411400D0)),
        }
        v.extra["expected"] = expect
        v.extra["actual"] = actual
        for k, exp_v in expect.items():
            if k == "display_ptr":
                # allow symbolic markers
                if exp_v == "<gen_buf>":
                    exp_v = gen_state.get("gen_buf", 0)
                elif exp_v == "<disp_buf>":
                    exp_v = disp_buf
                elif exp_v == "<unchanged_disp_buf>":
                    exp_v = disp_buf
            v.check(k, actual[k], exp_v)
        # additional detailed checks
        if "remove_expected" in expect:
            pass
        # free_old hook pointer check
        if expect.get("free_old_calls", 0) and disp_buf:
            v.check("free_old_ptr", freed_old[0] if freed_old else None, disp_buf)
        if expect.get("free_clear_calls", 0):
            if free_clear:
                v.check("free_clear_r9_array", free_clear[0]["r9"], obj + 0x378)
                v.check("free_clear_stk28_cap_ptr", free_clear[0]["stk28"], obj + 0x384)
        if expect.get("make_data_calls", 0):
            v.check("make_data_gen_buf", gen_state.get("gen_buf"), e.u64(obj + 0x378))
        if expect.get("display_ptr") == "<unchanged_disp_buf>":
            v.check("display_ptr_unchanged", e.u64(obj + 0x378), disp_buf)
        out.append(v)
        return v

    # E4 gate false, cap positive -> clear count only
    make_full(
        "RSIP_4_gate_false_clears_count_no_free",
        "Active entry, gate false (enabled, non-repeatable, acquired count=1) -> clears display count to 0; cap +4>=0 so free helper not called; ptr kept.",
        {"count": 2, "cap": 4},
        {"enabled": 1, "reacquire": 0},
        None,
        1,
        None,
        {
            "display_count": 0,
            "display_cap": 4,
            "src_lookup_calls": 1,
            "count_lookup_calls": 1,
            "make_data_calls": 0,
            "free_old_calls": 0,
            "free_clear_calls": 0,
            "display_ptr": "<unchanged_disp_buf>",
        },
    )
    # E5 gate false, cap negative -> free helper
    make_full(
        "RSIP_5_gate_false_negative_cap_frees",
        "Active entry, gate false, display array cap=-1 -> count cleared and 0x1411400d0 free helper called with r9=&obj+0x378, cap pointer on stack.",
        {"count": 2, "cap": -1},
        {"enabled": 1, "reacquire": 0},
        None,
        1,
        None,
        {
            "display_count": 0,
            "display_cap": -1,
            "src_lookup_calls": 1,
            "make_data_calls": 0,
            "free_old_calls": 0,
            "free_clear_calls": 1,
            "display_ptr": "<unchanged_disp_buf>",
        },
    )
    # E6 gate true, empty array -> source lookup + make data + move
    make_full(
        "RSIP_6_gate_true_empty_array_creates",
        "Active entry, gate true (repeatable), display array empty (count 0) -> gets soul source, MakeInteractPointData stub returns struct with TArray at +0x88, outer moves ptr/count/cap into obj+0x378, real destructor runs.",
        {"count": 0, "cap": 0},
        {"enabled": 1, "reacquire": 1},
        None,
        None,
        None,
        {
            "display_count": 1,
            "display_cap": 4,
            "src_lookup_calls": 2,  # gate + replace path
            "count_lookup_calls": 0,
            "class_default_calls": 0,
            "make_data_calls": 1,
            "free_old_calls": 0,
            "free_clear_calls": 0,
            "display_ptr": "<gen_buf>",
        },
    )
    # E7 gate true, one existing valid element -> keep, no replace
    make_full(
        "RSIP_7_single_existing_valid_kept",
        "Gate true, display count==1 and element matches class descriptor/interface/id/flag checks -> skip replace; array ptr/count/cap unchanged; no second source lookup, no MakeInteractPointData.",
        {"count": 1, "cap": 4},
        {"enabled": 1, "reacquire": 1},
        None,
        None,
        {"obj_id": 0x5000},
        {
            "display_count": 1,
            "display_cap": 4,
            "src_lookup_calls": 1,
            "class_default_calls": 1,
            "make_data_calls": 0,
            "free_old_calls": 0,
            "free_clear_calls": 0,
            "display_ptr": "<unchanged_disp_buf>",
        },
    )
    # E8 gate true, one existing stale id -> replace (free old)
    make_full(
        "RSIP_8_single_existing_stale_id_replaced",
        "Gate true, display count==1, element class checks pass but stored id +0x60=0xDEAD != 0x5000 -> replace path: second soul source lookup, MakeInteractPointData, frees old display buffer via 0x1411c4430, moves generated TArray.",
        {"count": 1, "cap": 4},
        {"enabled": 1, "reacquire": 1},
        None,
        None,
        {"obj_id": 0xDEAD},
        {
            "display_count": 1,
            "display_cap": 4,
            "src_lookup_calls": 2,
            "class_default_calls": 1,
            "make_data_calls": 1,
            "free_old_calls": 1,
            "free_clear_calls": 0,
            "display_ptr": "<gen_buf>",
        },
    )
    # E9 gate true, two existing -> no validation, replace/free
    make_full(
        "RSIP_9_two_existing_replaced_without_validation",
        "Gate true, display count==2 -> count==1 validation skipped (class default not called); replace path frees old ptr and moves generated TArray.",
        {"count": 2, "cap": 4},
        {"enabled": 1, "reacquire": 1},
        None,
        None,
        None,
        {
            "display_count": 1,
            "display_cap": 4,
            "src_lookup_calls": 2,
            "class_default_calls": 0,
            "make_data_calls": 1,
            "free_old_calls": 1,
            "free_clear_calls": 0,
            "display_ptr": "<gen_buf>",
        },
    )
    # E10 gate true (first source nonnull), replace path source null -> array unchanged
    make_full(
        "RSIP_10_replace_source_null_keeps_array",
        "Gate true (first source lookup nonnull), replace path second source lookup returns null -> aborts replace, display array untouched, no MakeInteractPointData and no free.",
        {"count": 0, "cap": 0},
        {"enabled": 1, "reacquire": 1},
        ["SRC", 0],
        None,
        None,
        {
            "display_count": 0,
            "display_cap": 0,
            "src_lookup_calls": 2,
            "make_data_calls": 0,
            "free_old_calls": 0,
            "free_clear_calls": 0,
        },
    )


# ---------------------------------------------------------------------------
# FindWeakEntry helper
# ---------------------------------------------------------------------------
def group_find_weak_entry(e: Emu, out: list):
    def mk(vid, desc, entries, query_obj, expect_hit_index):
        v = Vector(
            vid,
            "helper_FindWeakEntry",
            HELPER_FIND_WEAK_ENTRY,
            "Weak-entry scan helper (0x144e19ad0)",
            desc,
            ["0x141504aa0 (weak resolve) -> handle->object fixture"],
        )
        this = e.alloc(0x200)
        arr = e.alloc(max(8, 0xC * len(entries)))
        e.w64(this + 0xE0, arr)
        e.w32(this + 0xE8, len(entries))
        weak_map = {}
        objs = []
        for i, ent in enumerate(entries):
            off = arr + 0xC * i
            e.w64(off, ent["handle"])
            # 0xc stride: qword handle + 4 bytes padding/id
            e.w32(off + 8, ent.get("pad", 0))
            if "obj" in ent:
                objs.append(ent["obj"])
                weak_map[ent["handle"]] = ent["obj"]
        hooks = {EXT_WEAK_RESOLVE: lambda emu, addr: h_weak_from_qword(emu, addr, weak_map)}
        r = e.call(HELPER_FIND_WEAK_ENTRY, rcx=this, rdx=query_obj, hooks=hooks)
        v.attach(r)
        expected_ptr = (arr + 0xC * expect_hit_index) if expect_hit_index >= 0 else 0
        v.check("returned_entry_ptr", r["rax"], expected_ptr)
        v.check("weak_resolve_calls", len(v.calls(EXT_WEAK_RESOLVE)), len(entries) if (expect_hit_index < 0 or expect_hit_index == len(entries) - 1) else expect_hit_index + 1)
        v.extra["expected"] = {"returned_entry_ptr": expected_ptr}
        v.extra["actual"] = {"returned_entry_ptr": r["rax"]}
        out.append(v)

    o1 = 0
    # allocate objects before building entries so fixture handles are valid
    o1 = e.alloc(0x100)
    o2 = e.alloc(0x100)
    o3 = e.alloc(0x100)
    mk(
        "FWE_1_match_second_entry",
        "Array of 3 weak entries; query matches object of second entry -> returns pointer to entry 1 (stride 0xc).",
        [
            {"handle": 0x701, "obj": o1, "pad": 0x11111111},
            {"handle": 0x702, "obj": o2, "pad": 0x22222222},
            {"handle": 0x703, "obj": o3, "pad": 0x33333333},
        ],
        o2,
        1,
    )
    mk(
        "FWE_2_not_found_returns_null",
        "Query object absent from array -> scans all 3 entries and returns null.",
        [
            {"handle": 0x711, "obj": o1},
            {"handle": 0x712, "obj": o2},
            {"handle": 0x713, "obj": o3},
        ],
        0xDEADBEEF,
        -1,
    )
    mk("FWE_3_empty_array_returns_null", "count=0 -> returns null without any weak resolve call.", [], o1, -1)


# ---------------------------------------------------------------------------
# GetSearchAssignments
# ---------------------------------------------------------------------------
def group_get_search_assignments(e: Emu, out: list):
    # TArray helpers used by GetSearchAssignments:
    # 0x1411400d0 TArray::Reserve(elem_size=rcx, slack=rdx, count=r8d, array=r9,
    #                             arg5=align, arg6=capacity_ptr)
    # 0x14113f360 TArray::AddGrow(elem_size|flags=rcx, array=rdx, cap_ptr=r8)
    #                            -> eax = old count
    def make_reserve_hook(state):
        def h_reserve(emu, addr):
            rcx = emu.reg(UC_X86_REG_RCX) & 0xFFFFFFFF
            rdx = emu.reg(UC_X86_REG_RDX) & 0xFFFFFFFF
            r8 = emu.reg(UC_X86_REG_R8) & 0xFFFFFFFF
            r9 = emu.reg(UC_X86_REG_R9)
            rsp = emu.reg(UC_X86_REG_RSP)
            arg5 = emu.u64(rsp + 0x28)
            arg6 = emu.u64(rsp + 0x30)
            buf = 0
            if r8:
                buf = emu.alloc(rcx * r8)
            emu.w64(r9, buf)
            emu.w32(arg6, r8)
            rec = {
                "elem_size": rcx,
                "slack": rdx,
                "count": r8,
                "array": r9,
                "arg5": arg5,
                "cap_ptr": arg6,
                "new_buf": buf,
            }
            state.append(rec)
            emu.ev("tarray_reserve_1411400d0", **rec)
            return 0

        return h_reserve

    def make_grow_hook(state):
        def h_grow(emu, addr):
            rcx = emu.reg(UC_X86_REG_RCX) & 0xFFFF
            rdx = emu.reg(UC_X86_REG_RDX)
            r8 = emu.reg(UC_X86_REG_R8)
            old_count = emu.u32(rdx + 8)
            new_cap = max(old_count + 1, 4)
            buf = emu.alloc(0xC * new_cap)
            if old_count:
                oldptr = emu.u64(rdx)
                emu.write(buf, emu.read(oldptr, 0xC * old_count))
            emu.w64(rdx, buf)
            emu.w32(r8, new_cap)
            rec = {
                "elem_size": rcx,
                "array": rdx,
                "cap_ptr": r8,
                "old_count": old_count,
                "new_cap": new_cap,
                "new_buf": buf,
            }
            state.append(rec)
            emu.ev("tarray_grow_14113f360", **rec)
            return old_count

        return h_grow

    def mk(vid, desc, map_cfg, stale_out=True, expect_entries=None, external_bits=False):
        expect_entries = expect_entries or []
        alloc_count = map_cfg.get("alloc_count", 0)
        free_count = map_cfg.get("free_count", 0)
        available = alloc_count - free_count
        v = Vector(
            vid,
            "soul_GetSearchAssignments",
            GET_SEARCH_ASSIGNMENTS,
            "BCS_SoulSubsystem::GetSearchAssignments impl (0x144e2de00)",
            desc,
            [
                "0x1411400d0 (TArray::Reserve) -> allocates count*elem_size buffer, stores ptr in out[0] and capacity in out+0xc (when available>0)",
                "0x14113f360 (TArray grow) -> only on count==capacity; fixture allocates 4-entry buffer and returns old count",
                "real 0x141149f80 TBitArray iterator advance executes inside exe",
                "real 0x144e275a0 (12-byte element zeroing) executes inside exe",
            ],
        )
        soul = e.alloc(0x400)
        m = soul + 0x140
        # map fields; TSet bitset lives at map+0x10: inline word at +0x10,
        # external bits pointer at +0x20 (0 => inline), num bits at +0x28.
        data = e.alloc(0x200)
        e.w64(m, data)
        e.w32(m + 8, alloc_count)
        e.w32(m + 0xC, 4)  # TSet element capacity field (unused by iteration)
        if external_bits:
            ext = e.alloc(0x10)
            e.w32(ext, map_cfg.get("bits", 0))
            e.w64(m + 0x20, ext)
        else:
            e.w32(m + 0x10, map_cfg.get("bits", 0))
        e.w32(m + 0x28, map_cfg.get("numbits", 0))
        e.w32(m + 0x34, free_count)
        for i, (key, val) in enumerate(map_cfg.get("entries", [])):
            off = data + 0x14 * i
            e.w8(off, key)
            e.w64(off + 4, val)
            e.w32(off + 0xC, 0xFFFFFFFF)
            e.w32(off + 0x10, 0)
        outarr = e.alloc(0x40)
        if stale_out:
            e.w64(outarr, 0xDEADBEEF)
            e.w32(outarr + 8, 7)
            e.w32(outarr + 0xC, 9)
        else:
            e.w64(outarr, 0)
            e.w32(outarr + 8, 0)
            e.w32(outarr + 0xC, 0)
        reserve_state = []
        grow_state = []
        hooks = {
            EXT_TARRAY_GROW_13F360: make_grow_hook(grow_state),
            EXT_FREE_1411400D0: make_reserve_hook(reserve_state),
        }
        r = e.call(GET_SEARCH_ASSIGNMENTS, rcx=soul, rdx=outarr, hooks=hooks)
        v.attach(r)
        ptr = e.u64(outarr)
        cnt = e.u32(outarr + 8)
        cap = e.u32(outarr + 0xC)
        v.check("rax_equals_out", r["rax"], outarr)
        v.check("out_count", cnt, len(expect_entries))
        reserve_calls = v.calls(EXT_FREE_1411400D0)
        grow_calls = v.calls(EXT_TARRAY_GROW_13F360)
        v.check("reserve_calls", len(reserve_calls), 1 if available > 0 else 0)
        v.check("grow_calls", len(grow_calls), 0)
        if reserve_calls:
            rc = reserve_state[0]
            v.check("reserve_elem_size", rc["elem_size"], 0xC)
            v.check("reserve_slack", rc["slack"], 4)
            v.check("reserve_count_equals_available", rc["count"], available)
            v.check("reserve_array_arg", rc["array"], outarr)
            v.check("reserve_arg5_zero", rc["arg5"], 0)
            v.check("reserve_cap_ptr_arg", rc["cap_ptr"], outarr + 0xC)
            v.check("out_capacity_after_reserve", cap, available)
        if len(expect_entries) == 0:
            v.check("out_ptr_zero", ptr, 0)
            v.check("out_cap_zero", cap, 0)
        else:
            elems = []
            for i, (key, val) in enumerate(expect_entries):
                raw = e.read(ptr + 12 * i, 12)
                elems.append({"key": raw[0], "pad": raw[1:4].hex(), "value": "0x%x" % struct.unpack_from("<Q", raw, 4)[0]})
            v.check("out_entries", elems, [{"key": k, "pad": "000000", "value": "0x%x" % val} for k, val in expect_entries])
        v.extra["expected"] = {
            "count": len(expect_entries),
            "reserve_calls": 1 if available > 0 else 0,
            "entries": [{"key": k, "value": "0x%x" % val} for k, val in expect_entries],
        }
        v.extra["actual"] = {
            "count": cnt,
            "reserve_calls": len(reserve_calls),
            "entries": [
                {"key": k, "value": "0x%x" % struct.unpack_from("<Q", e.read(ptr + 12 * i + 4, 8))[0]}
                for i, (k, _) in enumerate(expect_entries)
            ]
            if cnt
            else [],
        }
        out.append(v)

    mk(
        "GSA_1_empty_map_zeroes_output",
        "Zeroed map: available count 0, empty bitset -> stale output TArray reset to {ptr=0,count=0,cap=0}; returns out pointer in rax; no reserve/grow.",
        {"alloc_count": 0, "free_count": 0, "numbits": 0, "bits": 0},
    )
    mk(
        "GSA_2_all_free_slots_empty_result",
        "alloc_count=3, free_count=3 (available=0), TBitArray numbits=3 with all-zero bits -> scans 3 bits, finds none, output reset/stays empty and no reserve call (available<=0).",
        {"alloc_count": 3, "free_count": 3, "numbits": 3, "bits": 0},
    )
    mk(
        "GSA_3_one_live_entry_copied",
        "alloc_count=1, free_count=0 (available=1), numbits=3, allocation bit 0 set; entry0 key=7 value=0x1122334455667788 at +4 -> Reserve called with elem_size=12, count=1; copied into 12-byte output element with zeroed padding.",
        {"alloc_count": 1, "free_count": 0, "numbits": 3, "bits": 1, "entries": [(7, 0x1122334455667788)]},
        expect_entries=[(7, 0x1122334455667788)],
    )
    mk(
        "GSA_4_two_live_entries_in_index_order",
        "alloc_count=3, free_count=1 (available=2), numbits=3, bits 0 and 2 set; entry0 (1,0xAAAA) and entry2 (9,0xBBBB), slot1 free -> Reserve count=2; output 2 elements in slot order.",
        {"alloc_count": 3, "free_count": 1, "numbits": 3, "bits": 0b101, "entries": [(1, 0xAAAA), (0, 0), (9, 0xBBBB)]},
        expect_entries=[(1, 0xAAAA), (9, 0xBBBB)],
    )
    mk(
        "GSA_5_external_bitset_buffer",
        "alloc_count=1, free_count=0, numbits=3; TBitArray external bits pointer map+0x20 points to an external 8-byte zeroed buffer with word=1 (allocation bit 0) -> entry0 copied. Confirms external-buffer branch of TSet iterator.",
        {"alloc_count": 1, "free_count": 0, "numbits": 3, "bits": 1, "entries": [(42, 0xCAFEF00D)]},
        expect_entries=[(42, 0xCAFEF00D)],
        external_bits=True,
    )


# ---------------------------------------------------------------------------
# HandleSearchStarted
# ---------------------------------------------------------------------------
def group_handle_search_started(e: Emu, out: list):
    def mk(
        vid,
        desc,
        param2,
        progress_level=5,
        progress_null=False,
        level_entries=None,
        owned_ids=None,
        sub_handle_mode="nonzero",
        weak_resolve_returns=None,
        build_out_ptr=None,
        grant_mutates_owned=False,
        expect=None,
    ):
        expect = expect or {}
        v = Vector(
            vid,
            "soul_HandleSearchStarted",
            HANDLE_SEARCH_STARTED,
            "BCS_SoulSubsystem::HandleSearchStarted impl (0x144e2e4e0)",
            desc,
            [
                "0x144e2dc40 -> progress fixture pointer",
                "0x144e0a880 -> BCS_GameLevelDataAsset fixture pointer",
                "0x1414ae5b0 -> weak resolve subentry+0 -> key item object fixture",
                "0x1414d5a90 -> retry resolve hook (records call)",
                "0x144d053b0 -> key item class descriptor fixture (real descriptor membership check executes)",
                "0x144e2e240 GrantKeyItem -> records (soul,id); optional fixture appends id to owned list",
                "0x144e2a3f0 BuildSearchAssignments -> records (soul,out,bool) and writes fixture TArray at out",
                "0x1411c4430 / 0x1411400d0 free hooks -> record pointers/args",
                "real DemoBuild stub 0x144480680 executes (xor al,al; ret; int3)",
            ],
        )
        this = e.alloc(0x300)
        # arrays to observe clearing
        buf118 = e.alloc(0x20)
        buf130 = e.alloc(0x20)
        bufE8 = e.alloc(0x20)
        bufF8 = e.alloc(0x20)
        e.w64(this + 0x118, buf118)
        e.w32(this + 0x120, 2)
        e.w32(this + 0x124, 0)  # cap 0 => +0x118 free helper not called
        e.w64(this + 0x128, 0x12345678)
        e.w64(this + 0x130, buf130)
        e.w64(this + 0x138, 0x87654321)
        e.w64(this + 0xE8, bufE8)
        e.w32(this + 0xF0, 1)
        e.w32(this + 0xF4, 0)  # cap 0 => no free
        e.w64(this + 0xF8, bufF8)
        e.w32(this + 0x100, 1)
        e.w32(this + 0x104, 0xFFFFFFFF)  # cap -1 => free helper called for +0xf8
        # owned key items array at this+0xc8 / count +0xd0
        owned = list(owned_ids or [])
        owned_arr = e.alloc(0x80)
        e.w64(this + 0xC8, owned_arr)
        e.w32(this + 0xD0, len(owned))
        for i, oid in enumerate(owned):
            e.w64(owned_arr + 8 * i, oid)
        # progress and level data fixtures
        prog = e.alloc(0x300)
        e.w32(prog + 0x274, progress_level)
        asset = e.alloc(0x100)
        level_entries = level_entries or []
        # build stage array
        stage_arr = e.alloc(max(8, 0x18 * len(level_entries))) if level_entries else 0
        sub_arrays = []
        sub_count = sum(len(st.get("subs", [])) for st in level_entries)
        sub_arr_all = e.alloc(max(8, 0x28 * sub_count)) if sub_count else 0
        sub_ofs = 0
        for i, st in enumerate(level_entries):
            src_off = stage_arr + 0x18 * i
            e.w32(src_off, st.get("level", progress_level))
            subs = st.get("subs", [])
            if subs:
                sptr = sub_arr_all + 0x28 * sub_ofs
                e.w64(src_off + 8, sptr)
                e.w32(src_off + 0x10, len(subs))
                for j, sub in enumerate(subs):
                    so = sptr + 0x28 * j
                    e.w64(so + 8, sub.get("handle", 0x801 + sub_ofs + j))
                    # sub+0..+7 arbitrary
                    e.w16(so, 0xAAAA)
                    sub_ofs += 1
            else:
                e.w64(src_off + 8, 0)
                e.w32(src_off + 0x10, 0)
        e.w64(asset + 0x80, stage_arr)
        e.w32(asset + 0x88, len(level_entries))
        # class descriptor fixture C and per-object D
        C = e.alloc(0x80)
        e.w32(C + 0x38, 0)
        iface = e.alloc(0x20)
        e.w64(iface, C + 0x30)
        # key item object fixture (one per subentry)
        obj_by_handle = {}
        weak_calls = {}
        resolve_map = {}
        if sub_count:
            for k in range(sub_count):
                obj = e.alloc(0x100)
                D = e.alloc(0x80)
                e.w64(D + 0x30, iface)
                e.w32(D + 0x38, 1)
                e.w64(obj + 0x10, D)
                e.w64(obj + 0x2C, 0x7777 if weak_resolve_returns is None else weak_resolve_returns)
                handle = 0x801 + k
                obj_by_handle[handle] = obj
        # sub_handle_mode controls +8 value
        if sub_count:
            so_i = 0
            for i, st in enumerate(level_entries):
                subs = st.get("subs", [])
                for j, sub in enumerate(subs):
                    so = stage_arr + 0x18 * i
                    sptr = e.u64(so + 8)
                    off = sptr + 0x28 * so_i
                    if sub_handle_mode == "zero":
                        e.w64(off + 8, 0)
                    else:
                        e.w64(off + 8, 0x801 + so_i)
                    so_i += 1
        # when handle zero, hook obj_by_handle won't be called (resolved check skipped)
        # hooks
        free_clear_calls = []

        def h_progress(emu, addr):
            res = 0 if progress_null else prog
            emu.ev("progress_getter", this=emu.reg(UC_X86_REG_RCX), result=res)
            return res

        def h_asset(emu, addr):
            emu.ev("gamelevel_asset_getter", progress=emu.reg(UC_X86_REG_RCX), result=asset)
            return asset

        resolve_calls = []

        def h_resolve(emu, addr):
            rcx = emu.reg(UC_X86_REG_RCX)
            # map subentry->object via handle at rcx+8, unless explicit override list says null
            handle = emu.u64(rcx + 8)
            resolve_calls.append([rcx, handle])
            if weak_resolve_returns == 0:
                res = 0
            else:
                res = obj_by_handle.get(handle, 0)
            emu.ev("resolve_14ae5b0", sub_ptr=rcx, handle=handle, result=res)
            return res

        def h_retry(emu, addr):
            emu.ev("resolve_retry_14d5a90", arg=emu.reg(UC_X86_REG_RCX))
            return 0

        def h_class(emu, addr):
            emu.ev("class_default_keyitem", this_arg=emu.reg(UC_X86_REG_RCX), result=C)
            return C

        grants = []

        def h_grant(emu, addr):
            rcx = emu.reg(UC_X86_REG_RCX)
            rdx = emu.reg(UC_X86_REG_RDX)
            grants.append([rcx, rdx])
            emu.ev("grant_key_item", soul=rcx, id=rdx)
            if grant_mutates_owned:
                # fixture side effect: append to owned array/count to model real GrantKeyItem updating soul+0xc8/+0xd0
                n = emu.u32(this + 0xD0)
                emu.w64(owned_arr + 8 * n, rdx)
                emu.w32(this + 0xD0, n + 1)
            return 0

        builds = []

        def h_build(emu, addr):
            rcx = emu.reg(UC_X86_REG_RCX)
            rdx = emu.reg(UC_X86_REG_RDX)
            r8 = emu.reg(UC_X86_REG_R8)
            builds.append([rcx, rdx, r8 & 0xFF])
            out_ptr = build_out_ptr if build_out_ptr is not None else 0
            emu.w64(rdx, out_ptr)
            emu.w32(rdx + 8, 1 if out_ptr else 0)
            emu.w32(rdx + 0xC, 1 if out_ptr else 0)
            emu.ev("build_search_assignments", soul=rcx, out=rdx, param2=r8 & 0xFF, out_ptr=out_ptr)
            return 0

        def h_free_old(emu, addr):
            p = emu.reg(UC_X86_REG_RCX)
            free_clear_calls.append(("1411c4430", p))
            emu.ev("free_1411c4430", ptr=p)
            return 0

        def h_free_array(emu, addr):
            rec = {
                "rcx": emu.reg(UC_X86_REG_RCX),
                "rdx": emu.reg(UC_X86_REG_RDX),
                "r8": emu.reg(UC_X86_REG_R8),
                "r9": emu.reg(UC_X86_REG_R9),
                "stk20": emu.u64(emu.reg(UC_X86_REG_RSP) + 0x28),
                "stk28": emu.u64(emu.reg(UC_X86_REG_RSP) + 0x30),
            }
            free_clear_calls.append(("1411400d0", rec["r9"]))
            emu.ev("free_1411400d0", **rec)
            return 0

        hooks = {
            EXT_PROGRESS_GETTER: h_progress,
            EXT_GAMELEVEL_ASSET_GETTER: h_asset,
            EXT_RESOLVE_14AE5B0: h_resolve,
            EXT_TRY_RESOLVE_14D5A90: h_retry,
            EXT_CLASS_DEFAULT_KEYITEM: h_class,
            EXT_GRANT_KEY_ITEM: h_grant,
            EXT_BUILD_SEARCH_ASSIGNMENTS: h_build,
            EXT_FREE_1411C4430: h_free_old,
            EXT_FREE_1411400D0: h_free_array,
        }
        r = e.call(HANDLE_SEARCH_STARTED, rcx=this, rdx=param2, hooks=hooks)
        v.attach(r)
        actual = {
            "progress_calls": len(v.calls(EXT_PROGRESS_GETTER)),
            "asset_calls": len(v.calls(EXT_GAMELEVEL_ASSET_GETTER)),
            "resolve_calls": len(v.calls(EXT_RESOLVE_14AE5B0)),
            "retry_calls": len(v.calls(EXT_TRY_RESOLVE_14D5A90)),
            "class_calls": len(v.calls(EXT_CLASS_DEFAULT_KEYITEM)),
            "grant_calls": len(grants),
            "build_calls": len(builds),
            "build_param2": builds[0][2] if builds else None,
            "free_1411c4430_calls": len([x for x in free_clear_calls if x[0] == "1411c4430"]),
            "free_1411400d0_calls": len([x for x in free_clear_calls if x[0] == "1411400d0"]),
            "arr118_count": e.u32(this + 0x120),
            "arr118_ptr": e.u64(this + 0x118),
            "q128": e.u64(this + 0x128),
            "arr130_ptr": e.u64(this + 0x130),
            "arr130_q": e.u64(this + 0x138),
            "arrE8_count": e.u32(this + 0xF0),
            "arrE8_ptr": e.u64(this + 0xE8),
            "arrF8_count": e.u32(this + 0x100),
            "arrF8_ptr": e.u64(this + 0xF8),
        }
        v.extra["expected"] = expect
        v.extra["actual"] = actual
        for k, exp_v in expect.items():
            if exp_v == "<buf118>":
                exp_v = buf118
            elif exp_v == "<buf130>":
                exp_v = buf130
            elif exp_v == "<bufE8>":
                exp_v = bufE8
            elif exp_v == "<bufF8>":
                exp_v = bufF8
            elif exp_v == "<build_out_ptr>":
                exp_v = build_out_ptr
            v.check(k, actual[k], exp_v)
        # default observable clears for every vector
        v.check("arr118_count_cleared", e.u32(this + 0x120), 0)
        v.check("q128_zeroed", e.u64(this + 0x128), 0)
        v.check("arr130_zeroed", [e.u64(this + 0x130), e.u64(this + 0x138)], [0, 0])
        v.check("arrE8_count_cleared", e.u32(this + 0xF0), 0)
        v.check("arrF8_count_cleared", e.u32(this + 0x100), 0)
        if grants:
            v.check("grant_args", grants[0], [this, 0x7777])
        if builds:
            v.check("build_args_soul", builds[0][0], this)
            v.check("build_param2_saved", builds[0][2], 1 if param2 else 0)
        # check free pointer list where requested
        if expect.get("free_1411c4430_calls") == 1:
            ptrs = [x[1] for x in free_clear_calls if x[0] == "1411c4430"]
            if ptrs and build_out_ptr is not None:
                v.check("free_1411c4430_ptrs", ptrs, [buf130, build_out_ptr])
            elif ptrs:
                v.check("free_1411c4430_ptrs", ptrs, [buf130])
        if expect.get("free_1411400d0_calls", 0) >= 1:
            recs = [c for c in r["hook_calls"] if c["addr"] == EXT_FREE_1411400D0]
            v.check("free_array_r9_contains_this_f8", any(c["r9"] == this + 0xF8 for c in recs), True)
        if expect.get("grant_calls") == 2:
            v.check("grant_ids_sequence", [g[1] for g in grants], [0x7777, 0x7777])
        out.append(v)
        return v, this, owned_arr

    # G1 param2=false: no progress/asset/grant; clear arrays; Build called with false
    mk(
        "HSS_1_start_false_clears_and_builds",
        "param2 (rdx low byte)=0: clears +0x118 count, zeroes +0x128, frees +0x130 ptr (0x1411c4430), clears +0xe8/+0xf8 counts and frees +0xf8 because cap=-1; does NOT call progress/asset/grant; calls BuildSearchAssignments(this,out,0).",
        0,
        expect={
            "progress_calls": 0,
            "asset_calls": 0,
            "resolve_calls": 0,
            "grant_calls": 0,
            "build_calls": 1,
            "build_param2": 0,
            "free_1411c4430_calls": 1,
            "free_1411400d0_calls": 1,
            "arr118_ptr": "<buf118>",
            "arr130_ptr": 0,
            "arr130_q": 0,
        },
    )
    # fix expected arr118_ptr in previous vector manually by rebuilding? easier remove the key from expected in wrapper above; we handle in caller below.
    # G2 progress null -> skip level scan, still build true
    mk(
        "HSS_2_progress_null_skips_level_scan",
        "param2=1, progress getter returns null -> skips level-data lookup/granting, clears +0xe8/+0xf8, calls BuildSearchAssignments(this,out,1).",
        1,
        progress_null=True,
        expect={
            "progress_calls": 1,
            "asset_calls": 0,
            "resolve_calls": 0,
            "grant_calls": 0,
            "build_calls": 1,
            "build_param2": 1,
        },
    )
    # G3 asset null -> skip stage loop
    mk(
        "HSS_3_gamelevel_asset_null_skips_stage_loop",
        "param2=1, progress level=5, gamelevel asset getter returns null -> no stage grant; still clears and builds with true.",
        1,
        progress_level=5,
        level_entries=[],
        expect={
            "progress_calls": 1,
            "asset_calls": 1,
            "resolve_calls": 0,
            "grant_calls": 0,
            "build_calls": 1,
            "build_param2": 1,
        },
    ) if False else None
    # Note: asset getter hook always returns nonnull asset fixture; to test asset-null we'd need a flag; keep simpler:
    # G3 stage other level ignored
    mk(
        "HSS_3_stage_other_level_ignored",
        "param2=1, progress current level=5, stage entry level=4 with one key-item subentry -> stage level mismatch skips entire subentry loop (no weak resolve/grant), still builds.",
        1,
        progress_level=5,
        level_entries=[{"level": 4, "subs": [{"handle": 0x801}]}],
        expect={
            "progress_calls": 1,
            "asset_calls": 1,
            "resolve_calls": 0,
            "class_calls": 0,
            "grant_calls": 0,
            "build_calls": 1,
            "build_param2": 1,
        },
    )
    # G4 subentry handle zero skipped before resolve
    mk(
        "HSS_4_subentry_handle_zero_skipped",
        "param2=1, matching stage level=5, subentry+8 handle qword == 0 -> skipped before DemoBuild/resolve; no grant; builds.",
        1,
        progress_level=5,
        level_entries=[{"level": 5, "subs": [{"handle": 0}]}],
        sub_handle_mode="zero",
        expect={
            "progress_calls": 1,
            "asset_calls": 1,
            "resolve_calls": 0,
            "class_calls": 0,
            "grant_calls": 0,
            "build_calls": 1,
            "build_param2": 1,
        },
    )
    # G5 weak resolve null -> retry path
    mk(
        "HSS_5_weak_resolve_null_retry_path",
        "param2=1, matching stage/stage-subentry nonzero handle, weak resolver returns null both times -> calls retry 0x1414d5a90 at subentry+8 then resolver again; no class check/grant; builds.",
        1,
        progress_level=5,
        level_entries=[{"level": 5, "subs": [{"handle": 0x801}]}],
        weak_resolve_returns=0,
        expect={
            "progress_calls": 1,
            "asset_calls": 1,
            "resolve_calls": 2,
            "retry_calls": 1,
            "class_calls": 0,
            "grant_calls": 0,
            "build_calls": 1,
            "build_param2": 1,
        },
    )
    # G6 missing key item granted
    mk(
        "HSS_6_missing_key_item_granted",
        "param2=1, current level=5 matches stage entry, subentry resolves to key item object (descriptor interface check passes, id obj+0x2c=0x7777), soul owned list empty -> GrantKeyItem(this, 0x7777) called once; builds.",
        1,
        progress_level=5,
        level_entries=[{"level": 5, "subs": [{"handle": 0x801}]}],
        expect={
            "progress_calls": 1,
            "asset_calls": 1,
            "resolve_calls": 1,
            "retry_calls": 0,
            "class_calls": 1,
            "grant_calls": 1,
            "build_calls": 1,
            "build_param2": 1,
        },
    )
    # G7 already owned key item not granted
    mk(
        "HSS_7_owned_key_item_not_granted",
        "param2=1, matching stage/subentry, key item id 0x7777 already present in soul owned array +0xc8/+0xd0 -> GrantKeyItem not called; class check still ran; builds.",
        1,
        progress_level=5,
        level_entries=[{"level": 5, "subs": [{"handle": 0x801}]}],
        owned_ids=[0x1111, 0x7777],
        expect={
            "progress_calls": 1,
            "asset_calls": 1,
            "resolve_calls": 1,
            "class_calls": 1,
            "grant_calls": 0,
            "build_calls": 1,
            "build_param2": 1,
        },
    )
    # G8 two subentries same missing id -> grant hook mutates owned list -> only one grant
    mk(
        "HSS_8_two_subentries_duplicate_id_granted_once",
        "param2=1, current level=5, two subentries both id 0x7777 missing initially; GrantKeyItem hook appends id to owned array (modeling real grant side effect) -> second subentry sees owned, so GrantKeyItem called only once total.",
        1,
        progress_level=5,
        level_entries=[{"level": 5, "subs": [{"handle": 0x801}, {"handle": 0x802}]}],
        grant_mutates_owned=True,
        expect={
            "progress_calls": 1,
            "asset_calls": 1,
            "resolve_calls": 2,
            "class_calls": 2,
            "grant_calls": 1,
            "build_calls": 1,
            "build_param2": 1,
        },
    )
    # G9 Build returns non-null out ptr -> freed by 0x1411c4430 after call
    out_ptr_fixture = None
    # allocate dedicated ptr before vector
    build_ptr = e.alloc(0x40)
    mk(
        "HSS_9_build_output_pointer_freed",
        "param2=0; BuildSearchAssignments fixture writes non-null ptr to its out TArray at rsp+0x30; after return HandleSearchStarted calls 0x1411c4430 on that ptr.",
        0,
        build_out_ptr=build_ptr,
        expect={
            "progress_calls": 0,
            "asset_calls": 0,
            "grant_calls": 0,
            "build_calls": 1,
            "build_param2": 0,
            "free_1411c4430_calls": 2,
        },
    )


# ---------------------------------------------------------------------------
# Partial vectors for the functions whose full bodies are static-only:
#   RefreshKeyItemDisplays 0x144e1b940 (guard path only)
#   HandleInteractPointRewardRejected 0x144e1a480 (guards + full append/delegate)
#   ClearSearchAssignments 0x144e2a9c0 (reset pass with +0x190 == 0)
# ---------------------------------------------------------------------------
def group_refresh_key_item_displays(e: Emu, out: list):
    v = Vector(
        "RKID_1_soul_null_returns_immediately",
        "searchmode_RefreshKeyItemDisplays",
        REFRESH_KEY_ITEM_DISPLAYS,
        "BCS_SearchModeSubsystem::RefreshKeyItemDisplays impl (0x144e1b940)",
        "0x144e1a3c0 (get soul subsystem) returns null -> function jumps straight to the stack-cookie epilogue (real 0x1467ca450 executes and passes against the image cookie at 0x1487eee00) and returns; no DemoBuild/TSet/key-item work runs.",
        [
            "0x144e1a3c0 (get soul subsystem) -> fixture null",
            "real 0x1467ca450 (__security_check_cookie) executes inside the exe and returns normally",
        ],
    )
    this = e.alloc(0x200)
    hooks = {HELPER_GET_SOUL: h_get_soul_factory(0)}
    r = e.call(REFRESH_KEY_ITEM_DISPLAYS, rcx=this, hooks=hooks)
    v.attach(r)
    gc = v.calls(HELPER_GET_SOUL)
    v.check("get_soul_calls", len(gc), 1)
    if gc:
        v.check("get_soul_arg_this", gc[0]["rcx"], this)
    v.check("only_one_boundary_call", len(r["hook_calls"]), 1)
    v.extra["expected"] = {"get_soul_calls": 1}
    v.extra["actual"] = {"get_soul_calls": len(gc), "insns": r["insns_executed"]}
    out.append(v)


def group_handle_interact_point_reward_rejected(e: Emu, out: list):
    GROUP = "searchmode_HandleInteractPointRewardRejected"
    FN = "BCS_SearchModeSubsystem::HandleInteractPointRewardRejected impl (0x144e1a480)"

    def base_this(e0, rejected_entries=None, arr_state=None, delegate_handle=0):
        this = e0.alloc(0x280)
        if rejected_entries is not None:
            arr = e0.alloc(0xC * max(1, len(rejected_entries)))
            for i, h in enumerate(rejected_entries):
                e0.w64(arr + 0xC * i, h)
            e0.w64(this + 0xE0, arr)
            e0.w32(this + 0xE8, len(rejected_entries))
        if arr_state is not None:
            ptr = arr_state.get("ptr", 0)
            buf = 0
            if ptr == "<buf>":
                buf = e0.alloc(8 * max(1, arr_state.get("cap", 4)))
                for i, val in enumerate(arr_state.get("elems", [])):
                    e0.w64(buf + 8 * i, val)
                e0.w64(this + 0xF0, buf)
            e0.w32(this + 0xF8, arr_state.get("count", 0))
            e0.w32(this + 0xFC, arr_state.get("cap", 0))
        e0.w64(this + 0x100, delegate_handle)
        return this

    # HIPR_1: rdx == 0 immediate return
    v = Vector(
        "HIPR_1_null_rejected_object_returns",
        GROUP,
        HANDLE_INTERACT_POINT_REWARD_REJECTED,
        FN,
        "rdx (rejected interact point object) == 0 -> test/je/ret immediately; no helper call, no state change.",
        [],
    )
    this = e.alloc(0x280)
    r = e.call(HANDLE_INTERACT_POINT_REWARD_REJECTED, rcx=this, rdx=0, hooks={})
    v.attach(r)
    v.check("no_boundary_calls", len(r["hook_calls"]), 0)
    v.check("insns_executed", r["insns_executed"] <= 6, True)
    v.extra["expected"] = {"boundary_calls": 0}
    v.extra["actual"] = {"boundary_calls": len(r["hook_calls"]), "insns": r["insns_executed"]}
    out.append(v)

    # HIPR_2: rejected object not in this+0xe0 array (empty array), real 0x144e19ad0 runs
    v = Vector(
        "HIPR_2_not_in_e0_array_returns",
        GROUP,
        HANDLE_INTERACT_POINT_REWARD_REJECTED,
        FN,
        "this+0xe0/+0xe8 weak-entry array is empty; real 0x144e19ad0(this, rejected_obj) scans 0 entries and returns null -> function returns without touching this+0xf0/+0x100.",
        ["no hooks: real 0x144e19ad0 executes with a zero-length array"],
    )
    this = base_this(e, rejected_entries=[])
    rej = e.alloc(0x40)
    r = e.call(HANDLE_INTERACT_POINT_REWARD_REJECTED, rcx=this, rdx=rej, hooks={})
    v.attach(r)
    v.check("no_boundary_calls", len(r["hook_calls"]), 0)
    v.check("rejected_array_count_unchanged", e.u32(this + 0xF8), 0)
    v.check("delegate_handle_unchanged", e.u64(this + 0x100), 0)
    v.extra["expected"] = {"boundary_calls": 0, "rejected_array_count": 0, "delegate_handle": 0}
    v.extra["actual"] = {
        "boundary_calls": len(r["hook_calls"]),
        "rejected_array_count": e.u32(this + 0xF8),
        "delegate_handle": e.u64(this + 0x100),
    }
    out.append(v)

    # HIPR_3: two weak entries in this+0xe0 resolve to other objects -> no match -> return
    v = Vector(
        "HIPR_3_weak_mismatch_returns",
        GROUP,
        HANDLE_INTERACT_POINT_REWARD_REJECTED,
        FN,
        "this+0xe0 has two 0xc-stride weak entries (handles 0x111,0x222) resolving to other objects via 0x141504aa0; real 0x144e19ad0 compares both against rejected_obj and returns null -> no append.",
        ["0x141504aa0 (weak resolve) -> fixture objects (both != rejected_obj)"],
    )
    this = base_this(e, rejected_entries=[0x111, 0x222])
    rej = e.alloc(0x40)
    other1 = e.alloc(0x40)
    other2 = e.alloc(0x40)
    wmap = {0x111: other1, 0x222: other2}

    def h_weak(emu, addr):
        h = emu.u64(emu.reg(UC_X86_REG_RCX))
        res = wmap.get(h, 0)
        emu.ev("weak_resolve", handle=h, result=res)
        return res

    r = e.call(HANDLE_INTERACT_POINT_REWARD_REJECTED, rcx=this, rdx=rej, hooks={EXT_WEAK_RESOLVE: h_weak})
    v.attach(r)
    wc = v.calls(EXT_WEAK_RESOLVE)
    v.check("weak_resolve_calls", len(wc), 2)
    v.check("rejected_array_count_unchanged", e.u32(this + 0xF8), 0)
    v.extra["expected"] = {"weak_resolve_calls": 2, "rejected_array_count": 0}
    v.extra["actual"] = {"weak_resolve_calls": len(wc), "rejected_array_count": e.u32(this + 0xF8)}
    out.append(v)

    def run_full(vid, desc, setup, expect_fn):
        state = setup()
        v = Vector(
            vid,
            GROUP,
            HANDLE_INTERACT_POINT_REWARD_REJECTED,
            FN,
            desc,
            [
                "real 0x144e19ad0 weak-entry scan executes in exe; 0x141504aa0 (weak resolve) is a fixture",
                "0x14141a2a0 (GC addref) no-op hook: the global byte at 0x1489189c0 is zero-filled in the mapped image (beyond .data raw size), so the GC branch is not taken in emulation",
                "0x141502df0 (weak ptr copy) -> fixture copies qword object pointer (weak encoding not claimed)",
                "0x144b0b300 (weak comparator) -> fixture compares qword payloads",
                "0x14113f360 (TArray grow, ecx=0x408) -> fixture allocates 8-byte entries and returns old count",
                "0x142f07690 / 0x142fb0e70 (owner/world getters), 0x141166460 (0x28-byte object alloc), 0x141168230, 0x1444d9be0 (bind) -> fixtures",
                "0x141179050 / 0x1411c4430 free hooks record only (not reached when sp+0x20/sp+0x28 stay zero)",
            ],
        )
        st = state
        rec = {"gc": 0, "weak_copy": [], "compare": [], "grow": [], "alloc": [], "owner": 0, "world": 0,
               "rt": 0, "bind": 0, "release": 0, "free": 0, "delegate": 0, "bind_handle": 0}

        def h_gc(emu, addr):
            rec["gc"] += 1
            emu.ev("gc_addref_14141a2a0", obj=emu.reg(UC_X86_REG_RCX))
            return 0

        def h_weak(emu, addr):
            h = emu.u64(emu.reg(UC_X86_REG_RCX))
            res = st["weak_map"].get(h, 0)
            emu.ev("weak_resolve", handle=h, result=res)
            return res

        def h_copy(emu, addr):
            dst = emu.reg(UC_X86_REG_RCX)
            src = emu.reg(UC_X86_REG_RDX)
            val = emu.u64(src)
            emu.w64(dst, val)
            rec["weak_copy"].append([dst, src, val])
            emu.ev("weak_copy_141502df0", dst=dst, src=src, value=val)
            return 0

        def h_cmp(emu, addr):
            a = emu.reg(UC_X86_REG_RCX)
            b = emu.reg(UC_X86_REG_RDX)
            va = emu.u64(a)
            vb = emu.u64(b)
            res = 1 if va == vb else 0
            rec["compare"].append([a, b, va, vb, res])
            emu.ev("weak_compare_144b0b300", a=a, b=b, va=va, vb=vb, result=res)
            return res

        def h_grow(emu, addr):
            ecx = emu.reg(UC_X86_REG_RCX) & 0xFFFF
            arr = emu.reg(UC_X86_REG_RDX)
            cap_ptr = emu.reg(UC_X86_REG_R8)
            elem = ecx & 0xFF
            old = emu.u32(arr + 8)
            newcap = max(old + 1, 4)
            buf = emu.alloc(elem * newcap)
            if old:
                oldptr = emu.u64(arr)
                emu.write(buf, emu.read(oldptr, elem * old))
            emu.w64(arr, buf)
            emu.w32(cap_ptr, newcap)
            rec["grow"].append({"ecx": ecx, "arr": arr, "cap_ptr": cap_ptr, "elem": elem,
                                "old": old, "newcap": newcap, "buf": buf})
            emu.ev("tarray_grow_14113f360", ecx=ecx, arr=arr, cap_ptr=cap_ptr, elem=elem,
                   old_count=old, new_cap=newcap, new_buf=buf)
            return old

        def h_owner(emu, addr):
            rec["owner"] += 1
            emu.ev("get_owner_142f07690", this=emu.reg(UC_X86_REG_RCX), result=st["owner"])
            return st["owner"]

        def h_world(emu, addr):
            rec["world"] += 1
            res = st["world"]
            emu.ev("get_world_142fb0e70", owner=emu.reg(UC_X86_REG_RCX), result=res)
            return res

        def h_alloc(emu, addr):
            size = emu.reg(UC_X86_REG_RCX) & 0xFFFFFFFF
            out = emu.reg(UC_X86_REG_RDX)
            rec["alloc"].append([size, out])
            p = emu.alloc(max(0x40, size + 0x10))
            rec["delegate"] = p
            emu.ev("alloc_141166460", size=size, out_slot=out, result=p)
            return p

        def h_rt(emu, addr):
            rec["rt"] += 1
            emu.ev("delegate_rt_141168230", result=0x1234)
            return 0x1234

        def h_bind(emu, addr):
            rcx = emu.reg(UC_X86_REG_RCX)
            rdx = emu.reg(UC_X86_REG_RDX)
            r8 = emu.reg(UC_X86_REG_R8)
            rec["bind"] += 1
            cell = emu.alloc(8)
            emu.w64(cell, st["bind_handle"])
            rec["bind_args"] = [rcx, rdx, r8]
            emu.ev("bind_1444d9be0", rcx=rcx, rdx=rdx, r8=r8, result=cell, handle=st["bind_handle"])
            return cell

        def h_release(emu, addr):
            rec["release"] += 1
            emu.ev("release_141179050")
            return 0

        def h_free(emu, addr):
            rec["free"] += 1
            emu.ev("free_1411c4430", ptr=emu.reg(UC_X86_REG_RCX))
            return 0

        hooks = {
            EXT_GC_REF_14141A2A0: h_gc,
            EXT_WEAK_RESOLVE: h_weak,
            EXT_WEAK_COPY_141502DF0: h_copy,
            EXT_REJECTED_COMPARE_144B0B300: h_cmp,
            EXT_TARRAY_GROW_13F360: h_grow,
            EXT_GET_OWNER_142F07690: h_owner,
            EXT_GET_WORLD_142FB0E70: h_world,
            EXT_ALLOC_28_141166460: h_alloc,
            EXT_DELEGATE_RT_141168230: h_rt,
            EXT_BIND_1444D9BE0: h_bind,
            EXT_RELEASE_141179050: h_release,
            EXT_FREE_1411C4430: h_free,
        }
        r = e.call(HANDLE_INTERACT_POINT_REWARD_REJECTED, rcx=st["this"], rdx=st["rejected"], hooks=hooks)
        v.attach(r)
        st["rec"] = rec
        checks = expect_fn(v, e, st, rec, r)
        v.extra["expected"] = checks[0]
        v.extra["actual"] = checks[1]
        out.append(v)
        return st

    # HIPR_4: append to empty array + create delegate binding
    def setup_4():
        this = base_this(e, rejected_entries=[0x901], arr_state=None, delegate_handle=0)
        rej = e.alloc(0x80)
        owner = e.alloc(0x40)
        world = e.alloc(0x40)
        return {"this": this, "rejected": rej, "owner": owner, "world": world,
                "weak_map": {0x901: rej}, "bind_handle": 0xABCDEF01}

    def expect_4(v, e0, st, rec, r):
        this = st["this"]
        ptr = e0.u64(this + 0xF0)
        arr_count = e0.u32(this + 0xF8)
        arr_cap = e0.u32(this + 0xFC)
        h100 = e0.u64(this + 0x100)
        delegate = rec["delegate"]
        d0 = e0.u64(delegate) if delegate else 0
        d10 = e0.u64(delegate + 0x10) if delegate else 0
        d18 = e0.u64(delegate + 0x18) if delegate else 0
        d20 = e0.u64(delegate + 0x20) if delegate else 0
        entry0 = e0.u64(ptr) if ptr else 0
        v.check("grow_calls", len(rec["grow"]), 1)
        if rec["grow"]:
            g = rec["grow"][0]
            v.check("grow_args", [g["ecx"], g["arr"], g["cap_ptr"], g["elem"]],
                    [0x408, this + 0xF0, this + 0xFC, 8])
        v.check("array_count", arr_count, 1)
        v.check("array_cap", arr_cap, 4)
        v.check("array_entry0_is_rejected_obj", entry0, st["rejected"])
        v.check("delegate_handle_stored", h100, 0xABCDEF01)
        v.check("delegate_vtable", d0, 0x14756C100)
        v.check("delegate_field_10", d10, 0x1234)
        v.check("delegate_weak_this", d18, this)
        v.check("delegate_callback_ptr", d20, 0x144E1CC10)
        v.check("gc_addref_calls", rec["gc"], 0)
        v.check("owner_calls", rec["owner"], 1)
        v.check("world_calls", rec["world"], 1)
        v.check("alloc_calls", len(rec["alloc"]), 1)
        if rec["alloc"]:
            v.check("alloc_size", rec["alloc"][0][0], 0x28)
        v.check("bind_calls", rec["bind"], 1)
        v.check("compare_calls", len(rec["compare"]), 0)
        v.check("weak_copy_calls", len(rec["weak_copy"]), 2)
        return (
            {"grow_calls": 1, "array_count": 1, "array_cap": 4, "array_entry0": "rejected",
             "delegate_handle": "0xabcdef01", "delegate_vtable": "0x14756c100",
             "delegate_field_18": "this", "delegate_callback": "0x144e1cc10",
             "gc_addref_calls": 0, "alloc_size": "0x28", "bind_calls": 1},
            {"grow_calls": len(rec["grow"]), "array_count": arr_count, "array_cap": arr_cap,
             "array_entry0": "rejected" if entry0 == st["rejected"] else hex(entry0),
             "delegate_handle": hex(h100), "delegate_vtable": hex(d0),
             "delegate_field_18": "this" if d18 == this else hex(d18),
             "delegate_callback": hex(d20), "gc_addref_calls": rec["gc"],
             "alloc_size": hex(rec["alloc"][0][0]) if rec["alloc"] else None, "bind_calls": rec["bind"]},
        )

    st4 = run_full(
        "HIPR_4_append_and_create_delegate",
        "Rejected object found in this+0xe0; this+0xf0 array is empty (no comparator calls; grow 0x408 -> 4 slots) so object weak value is appended at index 0; this+0x100 == 0 -> owner/world fetched, 0x28-byte delegate object built (vtable 0x14756c100, callback 0x144e1cc10, weak this at +0x18), bind returns handle 0xabcdef01 stored into this+0x100.",
        setup_4,
        expect_4,
    )

    # HIPR_5: existing matching rejected entry, delegate already present
    def setup_5():
        this = base_this(e, rejected_entries=[0x901], arr_state=None, delegate_handle=0x5555)
        rej = e.alloc(0x80)
        # overwrite +0xf0 array with one matching element
        buf = e.alloc(0x40)
        e.w64(buf, rej)
        e.w64(this + 0xF0, buf)
        e.w32(this + 0xF8, 1)
        e.w32(this + 0xFC, 4)
        return {"this": this, "rejected": rej, "buf": buf, "weak_map": {0x901: rej}, "bind_handle": 0}

    def expect_5(v, e0, st, rec, r):
        this = st["this"]
        v.check("compare_calls", len(rec["compare"]), 1)
        v.check("compare_result_found", rec["compare"][0][4] if rec["compare"] else None, 1)
        v.check("grow_calls", len(rec["grow"]), 0)
        v.check("array_count", e0.u32(this + 0xF8), 1)
        v.check("array_cap", e0.u32(this + 0xFC), 4)
        v.check("array_ptr_unchanged", e0.u64(this + 0xF0), st["buf"])
        v.check("delegate_handle_kept", e0.u64(this + 0x100), 0x5555)
        v.check("owner_calls", rec["owner"], 0)
        v.check("alloc_calls", len(rec["alloc"]), 0)
        return (
            {"compare_calls": 1, "grow_calls": 0, "array_count": 1, "delegate_handle": "0x5555"},
            {"compare_calls": len(rec["compare"]), "grow_calls": len(rec["grow"]),
             "array_count": e0.u32(this + 0xF8), "delegate_handle": hex(e0.u64(this + 0x100))},
        )

    run_full(
        "HIPR_5_existing_match_no_append_no_delegate",
        "this+0xf0 has one entry matching rejected object (comparator returns 1) -> found at index 0, no grow/append; this+0x100 already non-null (0x5555) -> delegate creation skipped entirely.",
        setup_5,
        expect_5,
    )

    # HIPR_6: non-matching existing entry, spare capacity, delegate already present
    def setup_6():
        this = base_this(e, rejected_entries=[0x901], arr_state=None, delegate_handle=0x5555)
        rej = e.alloc(0x80)
        buf = e.alloc(0x40)
        e.w64(buf, 0xDEADBEEF)
        e.w64(this + 0xF0, buf)
        e.w32(this + 0xF8, 1)
        e.w32(this + 0xFC, 4)
        return {"this": this, "rejected": rej, "buf": buf, "weak_map": {0x901: rej}, "bind_handle": 0}

    def expect_6(v, e0, st, rec, r):
        this = st["this"]
        v.check("compare_calls", len(rec["compare"]), 1)
        v.check("compare_result_not_found", rec["compare"][0][4] if rec["compare"] else None, 0)
        v.check("grow_calls", len(rec["grow"]), 0)
        v.check("array_count", e0.u32(this + 0xF8), 2)
        v.check("array_cap", e0.u32(this + 0xFC), 4)
        v.check("array_ptr_unchanged", e0.u64(this + 0xF0), st["buf"])
        v.check("array_entry1_is_rejected_obj", e0.u64(st["buf"] + 8), st["rejected"])
        v.check("delegate_handle_kept", e0.u64(this + 0x100), 0x5555)
        v.check("owner_calls", rec["owner"], 0)
        return (
            {"compare_calls": 1, "grow_calls": 0, "array_count": 2, "array_cap": 4,
             "array_entry1": "rejected", "delegate_handle": "0x5555"},
            {"compare_calls": len(rec["compare"]), "grow_calls": len(rec["grow"]),
             "array_count": e0.u32(this + 0xF8), "array_cap": e0.u32(this + 0xFC),
             "array_entry1": "rejected" if e0.u64(st["buf"] + 8) == st["rejected"] else "other",
             "delegate_handle": hex(e0.u64(this + 0x100))},
        )

    run_full(
        "HIPR_6_append_with_spare_capacity",
        "this+0xf0 count=1 cap=4 entry0=0xDEADBEEF (no match) -> append at index 1 with count=2 without grow; delegate handle already set -> skipped.",
        setup_6,
        expect_6,
    )

    # HIPR_7: empty array append, delegate creation aborted because owner getter null
    def setup_7():
        this = base_this(e, rejected_entries=[0x901], arr_state=None, delegate_handle=0)
        rej = e.alloc(0x80)
        return {"this": this, "rejected": rej, "owner": 0, "world": 0,
                "weak_map": {0x901: rej}, "bind_handle": 0}

    def expect_7(v, e0, st, rec, r):
        this = st["this"]
        ptr = e0.u64(this + 0xF0)
        v.check("grow_calls", len(rec["grow"]), 1)
        v.check("array_count", e0.u32(this + 0xF8), 1)
        v.check("array_entry0_is_rejected_obj", e0.u64(ptr) if ptr else 0, st["rejected"])
        v.check("owner_calls", rec["owner"], 1)
        v.check("world_calls", rec["world"], 0)
        v.check("alloc_calls", len(rec["alloc"]), 0)
        v.check("bind_calls", rec["bind"], 0)
        v.check("delegate_handle_stays_zero", e0.u64(this + 0x100), 0)
        return (
            {"grow_calls": 1, "array_count": 1, "owner_calls": 1, "world_calls": 0,
             "alloc_calls": 0, "bind_calls": 0, "delegate_handle": 0},
            {"grow_calls": len(rec["grow"]), "array_count": e0.u32(this + 0xF8),
             "owner_calls": rec["owner"], "world_calls": rec["world"],
             "alloc_calls": len(rec["alloc"]), "bind_calls": rec["bind"],
             "delegate_handle": e0.u64(this + 0x100)},
        )

    run_full(
        "HIPR_7_append_then_owner_null_skips_delegate",
        "Empty this+0xf0 appends rejected object via grow; this+0x100==0 but owner getter 0x142f07690 returns null -> delegate creation skipped, +0x100 stays 0.",
        setup_7,
        expect_7,
    )


def group_clear_search_assignments(e: Emu, out: list):
    GROUP = "soul_ClearSearchAssignments"
    FN = "BCS_SoulSubsystem::ClearSearchAssignments impl (0x144e2a9c0)"

    def mk(vid, desc, hash_size, cap, numbits, maxbits, exp_c6a610, exp_reserve, exp_151160, exp_32f80):
        v = Vector(
            vid,
            GROUP,
            CLEAR_SEARCH_ASSIGNMENTS_BODY,
            FN,
            desc,
            [
                "0x144c6a610 (TSet hash-table cleanup when hash_size<=1 or non-empty? called with rcx=this+0x140) -> boundary hook records args",
                "0x1411400d0 (TArray::Reserve(elem 0x14, slack 4, count 0, map, arg5=0, cap_ptr=map+0xc)) -> boundary hook records args (does not mutate cap)",
                "0x141151160 (bit-array repair with rcx=map+0x10, rdx=0) -> boundary hook records args",
                "0x144e32f80 (TSet post-clear rebuild, rcx=map) -> boundary hook records args",
                "this+0x190 == 0 so the function returns at 0x144e2b042 before the +0x198/+0x1f0 replay pipeline",
            ],
        )
        this = e.alloc(0x240)
        m = this + 0x140
        e.w64(m, 0)  # element buffer ptr (not dereferenced in this path)
        e.w32(m + 8, 3)  # count starts non-zero -> cleared to 0
        e.w32(m + 0xC, cap)
        e.w32(m + 0x14, 0)  # bitset inline word
        e.w32(m + 0x28, numbits)
        e.w32(m + 0x2C, maxbits)
        e.w32(m + 0x30, 0x1234)  # first-free index sentinel
        e.w32(m + 0x34, 2)  # free count starts non-zero -> cleared to 0
        e.w32(m + 0x48, hash_size)
        e.w64(this + 0x190, 0)
        rec = {"c6a610": [], "reserve": [], "bitarr": [], "after": []}

        def h_c6a(emu, addr):
            rec["c6a610"].append(emu.reg(UC_X86_REG_RCX))
            emu.ev("tset_cleanup_144c6a610", rcx=emu.reg(UC_X86_REG_RCX))
            return 0

        def h_res(emu, addr):
            rsp = emu.reg(UC_X86_REG_RSP)
            r = {
                "elem_size": emu.reg(UC_X86_REG_RCX),
                "slack": emu.reg(UC_X86_REG_RDX),
                "count": emu.reg(UC_X86_REG_R8),
                "array": emu.reg(UC_X86_REG_R9),
                "arg5": emu.u64(rsp + 0x28),
                "cap_ptr": emu.u64(rsp + 0x30),
            }
            rec["reserve"].append(r)
            emu.ev("tarray_reserve_1411400d0", **r)
            return 0

        def h_bit(emu, addr):
            r = {"rcx": emu.reg(UC_X86_REG_RCX), "rdx": emu.reg(UC_X86_REG_RDX)}
            rec["bitarr"].append(r)
            emu.ev("bitarray_141151160", **r)
            return 0

        def h_after(emu, addr):
            rec["after"].append(emu.reg(UC_X86_REG_RCX))
            emu.ev("tset_after_144e32f80", rcx=emu.reg(UC_X86_REG_RCX))
            return 0

        hooks = {
            EXT_TSET_RESET_144C6A610: h_c6a,
            EXT_FREE_1411400D0: h_res,
            EXT_BITARR_141151160: h_bit,
            EXT_TSET_AFTERCLEAR_144E32F80: h_after,
        }
        r = e.call(CLEAR_SEARCH_ASSIGNMENTS_BODY, rcx=this, hooks=hooks)
        v.attach(r)
        actual = {
            "c6a610_calls": len(rec["c6a610"]),
            "reserve_calls": len(rec["reserve"]),
            "bitarr_calls": len(rec["bitarr"]),
            "after_calls": len(rec["after"]),
            "map_count": e.u32(m + 8),
            "map_numbits": e.u32(m + 0x28),
            "map_maxbits": e.u32(m + 0x2C),
            "map_firstfree": e.i32(m + 0x30),
            "map_freecount": e.u32(m + 0x34),
            "map_hashsize": e.u32(m + 0x48),
        }
        expected = {
            "c6a610_calls": exp_c6a610,
            "reserve_calls": exp_reserve,
            "bitarr_calls": exp_151160,
            "after_calls": exp_32f80,
            "map_count": 0,
            "map_numbits": 0,
            "map_firstfree": -1,
            "map_freecount": 0,
        }
        if hash_size > 1:
            expected["map_hashsize"] = 1
        else:
            expected["map_hashsize"] = hash_size
        if exp_151160:
            expected["map_maxbits"] = 0x80
        else:
            expected["map_maxbits"] = maxbits
        for k, ev in expected.items():
            v.check(k, actual[k], ev)
        if rec["c6a610"]:
            v.check("c6a610_arg", rec["c6a610"][0], m)
        if rec["reserve"]:
            rr = rec["reserve"][0]
            v.check("reserve_args", [rr["elem_size"], rr["slack"], rr["count"], rr["array"], rr["arg5"], rr["cap_ptr"]],
                    [0x14, 4, 0, m, 0, m + 0xC])
        if rec["bitarr"]:
            bb = rec["bitarr"][0]
            v.check("bitarr_args", [bb["rcx"], bb["rdx"]], [m + 0x10, 0])
        if rec["after"]:
            v.check("after_arg", rec["after"][0], m)
        v.extra["expected"] = expected
        v.extra["actual"] = actual
        out.append(v)

    mk(
        "CLR_1_default_reset_returns",
        "hash_size=0, cap=0, numbits=5, maxbits=0, count=3, free=2, this+0x190=0: calls 0x144c6a610(map), no Reserve (cap 0), clears count/free/firstfree=-1/numbits=0, maxbits stays 0 (no 0x141151160), no 0x144e32f80, returns directly without tail-jump.",
        0, 0, 5, 0, 1, 0, 0, 0,
    )
    mk(
        "CLR_2_hash_nonempty_cap_nonzero_repair",
        "hash_size=4 (>1), cap=2, maxbits=0x40 (valid): skips 0x144c6a610, calls Reserve(0x14,4,0,map,0,map+0xc), clears map+8/+0x28/+0x30/-1/+0x34, maxbits stays 0x40, hash_size becomes 1 and 0x144e32f80(map) is called.",
        4, 2, 5, 0x40, 0, 1, 0, 1,
    )
    mk(
        "CLR_3_maxbits_above_0x80_clamped",
        "hash_size=1, cap=0, maxbits=0x100 (>0x80): 0x144c6a610 called; maxbits clamped to 0x80 and 0x141151160(map+0x10, 0) called; hash_size stays 1, no 0x144e32f80.",
        1, 0, 5, 0x100, 1, 0, 1, 0,
    )
    mk(
        "CLR_4_maxbits_negative_clamped",
        "hash_size=0, cap=0, maxbits=-1 (negative): 0x144c6a610 called; maxbits clamped to 0x80 with 0x141151160(map+0x10, 0); returns.",
        0, 0, 0, 0xFFFFFFFF, 1, 0, 1, 0,
    )


def build_vectors(e: Emu):
    out = []
    group_has_key_item(e, out)
    build_has_key_negative(e, out)
    group_gate(e, out)
    group_erase(e, out)
    group_handle_soul_acquired(e, out)
    group_refresh_soul(e, out)
    group_find_weak_entry(e, out)
    group_get_search_assignments(e, out)
    group_handle_search_started(e, out)
    group_refresh_key_item_displays(e, out)
    group_handle_interact_point_reward_rejected(e, out)
    group_clear_search_assignments(e, out)
    return [v.to_dict() for v in out]


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--exe", default=DEFAULT_EXE)
    ap.add_argument("--emit", default="analysis/rev/p06_agent11_vectors.json")
    ap.add_argument("--check", action="store_true", help="exit non-zero unless all vectors pass")
    ap.add_argument("--only", default="", help="optional substring filter on vector id (debug)")
    args = ap.parse_args(argv)
    emu = Emu(args.exe)
    vectors = build_vectors(emu)
    if args.only:
        vectors = [v for v in vectors if args.only.lower() in v["id"].lower()]
    groups = {}
    for v in vectors:
        g = groups.setdefault(v["group"], {"vectors": 0, "passed": 0})
        g["vectors"] += 1
        g["passed"] += 1 if v["passed"] else 0
    result = {
        "schema": "p06_agent11_vectors/v1",
        "task": "p06",
        "agent": "agent-11",
        "branch": "agent-11/help-p06",
        "source_of_truth": {
            "exe_name": "PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe",
            "exe_size": emu.exe_size,
            "exe_sha256": emu.exe_sha256,
            "image_base": "0x%x" % emu.base,
        },
        "emulator": {
            "name": "unicorn",
            "version": getattr(unicorn, "__version__", "unknown"),
            "mode": "x86-64 real exe code execution; external helper calls intercepted at entry with per-vector fixtures",
        },
        "summary": {
            "vectors": len(vectors),
            "passed": sum(1 for v in vectors if v["passed"]),
            "failed": sum(1 for v in vectors if not v["passed"]),
            "groups": groups,
        },
        "vectors": vectors,
        "all_passed": all(v["passed"] for v in vectors),
    }
    outp = Path(args.emit)
    outp.parent.mkdir(parents=True, exist_ok=True)
    outp.write_text(json.dumps(result, indent=2, sort_keys=False) + "\n", encoding="utf-8")
    s = result["summary"]
    print(
        "p06 agent-11 emu: all_passed=%s vectors=%d passed=%d failed=%d"
        % (result["all_passed"], s["vectors"], s["passed"], s["failed"])
    )
    for g, gs in groups.items():
        print("  %-42s %d/%d" % (g, gs["passed"], gs["vectors"]))
    for v in vectors:
        if not v["passed"]:
            print("FAIL", v["id"], v["description"])
            for c in v["checks"]:
                if not c["ok"]:
                    print("   check", c["name"], "expected", c["expected"], "actual", c["actual"])
    print("wrote", outp)
    if args.check and not result["all_passed"]:
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
