#!/usr/bin/env python3
"""p41 agent-2: Unicorn emulation vectors for soul eligibility and special-drink counting.

Executes the real shipping-exe instruction streams of:
  * 0x144e2f600  BCS_SoulSubsystem eligibility predicate
  * 0x144dcdac0  distinct unlocked special drink counter (called by 0x144e2f600)

Only external dependencies (map lookup, progress getter, challenge-mode query,
array allocation/memcpy, TSet insert, HasTipOrMemo) are replaced by Python
hooks that model the callee contract observed in the executable. The two
target functions and their internal control flow run natively under Unicorn.

This closes the p41 U02/U04 `obj+0x124` branch and pins the descriptor-correct
field names:
  soul+0x108 = AppearCondition.MinGameLevel (i32)
  soul+0x110/+0x118 = AppearCondition.AllowedGameLevels TArray<i32>
  soul+0x120 = AppearCondition.RequiredLevelWinCount (i32, compared to r9d =
               PlayerProgressSubsystem.CurrentLevelWinCount at progress+0x274)
  soul+0x124 = AppearCondition.RequiredUnlockedSpecialDrinkCount (i32)
  soul+0x128/+0x130 = AppearCondition.RequiredSoulIDs TArray<FName u64>
  soul+0x138 = AppearCondition.RequiredTipID (FName u64)
  soul+0x140 = bGuaranteedWhenAvailable (bool)
  soul+0x168 = AcquireEffect (BCS_SoulAcquireEffect), +0x198 = its
               GrantKeyItems TArray Num() (dword)
  progress+0x2e0/+0x2e8 = BCS_PlayerProgressSubsystem UnlockedDrinks
               TArray<BCS_DrinkDataAsset*> (source array copied by
               GetUnlockedDrinks 0x144d21cb0)
  drink+0x30 = bIsEnabled, +0x34 = DrinkID (u32), +0x48 = bIsSpecial,
               +0x49 = bDrawOnlyByTransform

Usage:
  python tools/rev/p41_agent2_eligibility.py --out analysis/rev/p41_agent2_eligibility.json
"""
from __future__ import annotations

import argparse
import hashlib
import json
import struct
import sys
from pathlib import Path

try:
    import pefile
except ImportError as exc:  # pragma: no cover
    sys.exit("pefile is required (pip install pefile): %s" % exc)

try:
    from unicorn import UC_HOOK_CODE, Uc
    from unicorn.x86_const import (
        UC_X86_REG_RAX, UC_X86_REG_RBX, UC_X86_REG_RCX, UC_X86_REG_RDX,
        UC_X86_REG_RDI, UC_X86_REG_RIP, UC_X86_REG_RSP,
        UC_X86_REG_R8, UC_X86_REG_R9, UC_X86_REG_R10, UC_X86_REG_R11,
        UC_X86_REG_R12, UC_X86_REG_R13, UC_X86_REG_R14, UC_X86_REG_R15,
    )
    import unicorn
except ImportError as exc:  # pragma: no cover
    sys.exit("unicorn is required (pip install unicorn): %s" % exc)

DEFAULT_EXE = (
    r"C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64"
    r"\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe"
)
REPO_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_OUT = REPO_ROOT / "analysis" / "rev" / "p41_agent2_eligibility.json"

ELIG_VA = 0x144E2F600
DEDUP_VA = 0x144DCDAC0

# External call targets inside the two emulated functions.
STUB_MAP_FIND = 0x1418274D0       # TMap<FName,i32> find (this+0x78, key u64) -> i32*
STUB_GET_PROGRESS = 0x144E2DC40   # soul subsystem -> PlayerProgressSubsystem*
STUB_IS_CHALLENGE = 0x144E0C540   # PlayerProgressSubsystem -> bool
STUB_HAS_TIP_MEMO = 0x144E0BDB0   # HasTipOrMemoImpl(progress, FName) -> bool
STUB_ARRAY_RESERVE = 0x14115D520  # TArray reserve/setnum helper (writes ptr + cap)
STUB_MEMCPY = 0x1467D6535         # memcpy
STUB_TSET_ADD = 0x141265780       # TSet::Add(set, tmp, keyptr, 0)
STUB_FREE = 0x1411C4430           # FMemory::Free
STUB_ARRAY_CLEANUP_A = 0x1411400D0
STUB_ARRAY_CLEANUP_B = 0x141151160
STUB_COOKIE_CHECK = 0x1467CA450   # __security_check_cookie (no-op with mapped cookie)

STUB_ADDRS = [
    STUB_MAP_FIND, STUB_GET_PROGRESS, STUB_IS_CHALLENGE,
    STUB_HAS_TIP_MEMO, STUB_ARRAY_RESERVE, STUB_MEMCPY, STUB_TSET_ADD,
    STUB_FREE, STUB_ARRAY_CLEANUP_A, STUB_ARRAY_CLEANUP_B, STUB_COOKIE_CHECK,
]

IMAGE_BASE = 0x140000000
HEAP_BASE = 0x20000000
HEAP_SIZE = 0x01000000
MAP_SLOT_BASE = 0x22000000
MAP_SLOT_SIZE = 0x00100000
STACK_BASE = 0x70000000
STACK_SIZE = 0x00200000
SENTINEL = 0x1FF00000

MASK32 = 0xFFFFFFFF
MASK64 = 0xFFFFFFFFFFFFFFFF


def s32(value: int) -> int:
    value &= MASK32
    return value - 0x100000000 if value & 0x80000000 else value


def p32(value: int) -> bytes:
    return struct.pack("<I", value & MASK32)


def p64(value: int) -> bytes:
    return struct.pack("<Q", value & MASK64)


class Harness:
    def __init__(self, exe_path: str):
        pe = pefile.PE(exe_path, fast_load=False)
        self.pe = pe
        self.base = pe.OPTIONAL_HEADER.ImageBase
        self.data = pe.__data__
        self.sha256 = hashlib.sha256(self.data).hexdigest()
        self.size = len(self.data)
        self.uc = Uc(unicorn.UC_ARCH_X86, unicorn.UC_MODE_64)
        image_size = (pe.OPTIONAL_HEADER.SizeOfImage + 0xFFF) & ~0xFFF
        self.uc.mem_map(self.base, image_size)
        headers = self.data[: pe.OPTIONAL_HEADER.SizeOfHeaders]
        self.uc.mem_write(self.base, bytes(headers))
        for sec in pe.sections:
            va = self.base + sec.VirtualAddress
            raw = self.data[sec.PointerToRawData: sec.PointerToRawData + sec.SizeOfRawData]
            if raw:
                self.uc.mem_write(va, bytes(raw))
        self.uc.mem_map(HEAP_BASE, HEAP_SIZE)
        self.uc.mem_map(MAP_SLOT_BASE, MAP_SLOT_SIZE)
        self.uc.mem_map(STACK_BASE, STACK_SIZE)
        self.uc.mem_map(SENTINEL, 0x1000)
        self.uc.mem_write(SENTINEL, b"\xC3")
        self.heap_ptr = HEAP_BASE
        self.map_slot_ptr = MAP_SLOT_BASE

        self.cfg = {}
        self.tset_keys = {}
        self._install_hooks()

    # ---- memory helpers -------------------------------------------------
    def alloc(self, size: int) -> int:
        size = max(8, (size + 15) & ~15)
        ptr = self.heap_ptr
        self.heap_ptr += size
        if self.heap_ptr >= HEAP_BASE + HEAP_SIZE:
            raise RuntimeError("emulated heap exhausted")
        self.uc.mem_write(ptr, b"\x00" * size)
        return ptr

    def w8(self, addr: int, value: int) -> None:
        self.uc.mem_write(addr, bytes([value & 0xFF]))

    def w32(self, addr: int, value: int) -> None:
        self.uc.mem_write(addr, p32(value))

    def w64(self, addr: int, value: int) -> None:
        self.uc.mem_write(addr, p64(value))

    def r32(self, addr: int) -> int:
        return struct.unpack("<I", bytes(self.uc.mem_read(addr, 4)))[0]

    def r64(self, addr: int) -> int:
        return struct.unpack("<Q", bytes(self.uc.mem_read(addr, 8)))[0]

    # ---- stubs ----------------------------------------------------------
    def _return(self, rax: int | None = None) -> None:
        uc = self.uc
        rsp = uc.reg_read(UC_X86_REG_RSP)
        ret = self.r64(rsp)
        if rax is not None:
            uc.reg_write(UC_X86_REG_RAX, rax & MASK64)
        uc.reg_write(UC_X86_REG_RSP, rsp + 8)
        uc.reg_write(UC_X86_REG_RIP, ret)

    def _on_stub(self, uc: Uc, address: int, size: int, user_data) -> None:
        if address == STUB_MAP_FIND:
            key = uc.reg_read(UC_X86_REG_RDX) & MASK64
            acq = self.cfg.get("acq", {})
            if key in acq:
                slot = self.map_slot_ptr
                self.map_slot_ptr += 8
                self.w32(slot, acq[key] & MASK32)
                self._return(slot)
            else:
                self._return(0)
        elif address == STUB_GET_PROGRESS:
            self._return(self.cfg.get("progress", 0))
        elif address == STUB_IS_CHALLENGE:
            self._return(1 if self.cfg.get("challenge", 0) else 0)
        elif address == STUB_HAS_TIP_MEMO:
            tip = uc.reg_read(UC_X86_REG_RDX) & MASK64
            self._return(1 if tip in self.cfg.get("memo", set()) else 0)
        elif address == STUB_ARRAY_RESERVE:
            count = uc.reg_read(UC_X86_REG_R8) & MASK32
            rsp = uc.reg_read(UC_X86_REG_RSP)
            out_struct = self.r64(rsp + 0x28)   # 5th arg: TArray* (ptr field at +0)
            cap_ptr = self.r64(rsp + 0x38)      # 7th arg: out cap dword*
            buf = self.alloc(max(1, count) * 8)
            self.w64(out_struct, buf)
            self.w32(out_struct + 8, count)
            self.w32(out_struct + 12, count)
            self.w32(cap_ptr, count)
            self._return(0)
        elif address == STUB_MEMCPY:
            dst = uc.reg_read(UC_X86_REG_RCX) & MASK64
            src = uc.reg_read(UC_X86_REG_RDX) & MASK64
            n = uc.reg_read(UC_X86_REG_R8) & MASK64
            if n:
                uc.mem_write(dst, bytes(uc.mem_read(src, n)))
            self._return(dst)
        elif address == STUB_TSET_ADD:
            set_ptr = uc.reg_read(UC_X86_REG_RCX) & MASK64
            key_ptr = uc.reg_read(UC_X86_REG_R8) & MASK64
            key = self.r32(key_ptr)
            seen = self.tset_keys.setdefault(set_ptr, set())
            if key not in seen:
                seen.add(key)
                num = self.r32(set_ptr + 8)
                self.w32(set_ptr + 8, num + 1)
            self._return(0)
        elif address in (
            STUB_FREE, STUB_ARRAY_CLEANUP_A, STUB_ARRAY_CLEANUP_B,
            STUB_COOKIE_CHECK,
        ):
            # Void helpers: preserve RAX (security-cookie check must not
            # clobber the caller's return value in EAX).
            self._return()
        else:
            raise RuntimeError("unhooked emulated address 0x%x" % address)

    def _install_hooks(self) -> None:
        for addr in STUB_ADDRS:
            self.uc.hook_add(UC_HOOK_CODE, self._on_stub, begin=addr, end=addr)

    # ---- invocation -----------------------------------------------------
    def _begin_call(self, cfg: dict, regs: dict) -> int:
        self.cfg = cfg
        self.tset_keys = {}
        self.map_slot_ptr = MAP_SLOT_BASE
        uc = self.uc
        for reg in (
            UC_X86_REG_RAX, UC_X86_REG_RBX, UC_X86_REG_RCX, UC_X86_REG_RDX,
            UC_X86_REG_RDI, UC_X86_REG_R8, UC_X86_REG_R9, UC_X86_REG_R10,
            UC_X86_REG_R11, UC_X86_REG_R12, UC_X86_REG_R13, UC_X86_REG_R14,
            UC_X86_REG_R15,
        ):
            uc.reg_write(reg, 0)
        rsp = (STACK_BASE + STACK_SIZE - 0x400) & ~0xF
        rsp -= 8
        uc.mem_write(rsp - 0x200, b"\x00" * 0x400)
        self.w64(rsp, SENTINEL)
        uc.reg_write(UC_X86_REG_RSP, rsp)
        for reg, value in regs.items():
            uc.reg_write(reg, value & MASK64)
        return rsp

    def run_eligibility(self, cfg: dict, regs: dict) -> int:
        self._begin_call(cfg, regs)
        self.uc.emu_start(ELIG_VA, SENTINEL, timeout=2_000_000, count=2_000_000)
        if self.uc.reg_read(UC_X86_REG_RIP) != SENTINEL:
            raise RuntimeError("eligibility emulation did not return to sentinel")
        return self.uc.reg_read(UC_X86_REG_RAX) & 0xFF

    def run_dedup(self, cfg: dict, regs: dict) -> int:
        self._begin_call(cfg, regs)
        self.uc.emu_start(DEDUP_VA, SENTINEL, timeout=2_000_000, count=2_000_000)
        if self.uc.reg_read(UC_X86_REG_RIP) != SENTINEL:
            raise RuntimeError("dedup emulation did not return to sentinel")
        return s32(self.uc.reg_read(UC_X86_REG_RAX))


# ---------------------------------------------------------------------------
# Object builders
# ---------------------------------------------------------------------------
class Soul:
    def __init__(self, h: Harness, **kw):
        self.addr = h.alloc(0x220)
        h.w8(self.addr + 0x30, kw.get("enabled", 1))
        h.w64(self.addr + 0x34, kw.get("soul_id", 0x1111222233334444))
        h.w8(self.addr + 0x3C, kw.get("category", 2))
        h.w8(self.addr + 0x100, kw.get("appear_on", 0))
        h.w32(self.addr + 0x108, kw.get("min_level", 1))
        allowed = kw.get("allowed_levels", [])
        if allowed:
            buf = h.alloc(len(allowed) * 4)
            for i, v in enumerate(allowed):
                h.w32(buf + i * 4, v)
            h.w64(self.addr + 0x110, buf)
            h.w32(self.addr + 0x118, len(allowed))
            h.w32(self.addr + 0x11C, len(allowed))
        h.w32(self.addr + 0x120, kw.get("req_win_count", 0))
        h.w32(self.addr + 0x124, kw.get("req_special_drinks", 0))
        req_souls = kw.get("required_soul_ids", [])
        if req_souls:
            buf = h.alloc(len(req_souls) * 8)
            for i, v in enumerate(req_souls):
                h.w64(buf + i * 8, v)
            h.w64(self.addr + 0x128, buf)
            h.w32(self.addr + 0x130, len(req_souls))
            h.w32(self.addr + 0x134, len(req_souls))
        h.w64(self.addr + 0x138, kw.get("tip_id", 0))
        h.w8(self.addr + 0x140, kw.get("guaranteed", 0))
        h.w32(self.addr + 0x198, kw.get("grant_key_items", 0))  # AcquireEffect+0x30


class Drink:
    def __init__(self, h: Harness, drink_id: int, enabled: int = 1,
                 special: int = 1, transform_only: int = 0):
        self.addr = h.alloc(0x60)
        h.w8(self.addr + 0x30, enabled)
        h.w32(self.addr + 0x34, drink_id)
        h.w8(self.addr + 0x48, special)
        h.w8(self.addr + 0x49, transform_only)


class Progress:
    def __init__(self, h: Harness, drinks: list[int] | None = None):
        self.addr = h.alloc(0x340)
        if drinks:
            buf = h.alloc(len(drinks) * 8)
            for i, d in enumerate(drinks):
                h.w64(buf + i * 8, d)
            h.w64(self.addr + 0x2E0, buf)
            h.w32(self.addr + 0x2E8, len(drinks))
            h.w32(self.addr + 0x2EC, len(drinks))


THIZ = 0x28000000  # fake subsystem pointer; only this+0x78 map key is passed to stub


def make_elig_case(h: Harness, soul_kw: dict | None = None, *,
                   progress: str = "valid", drinks=None, challenge: int = 0,
                   acq: dict | None = None, memo: set | None = None,
                   level: int = 1, win_count: int = 0,
                   null_soul: bool = False):
    soul_kw = dict(soul_kw or {})
    soul = None if null_soul else Soul(h, **soul_kw)
    prog_ptr = 0
    if progress == "valid":
        drink_addrs = [0 if d is None else d.addr for d in (drinks or [])]
        prog = Progress(h, drink_addrs)
        prog_ptr = prog.addr
    cfg = {
        "acq": dict(acq or {}),
        "progress": prog_ptr,
        "challenge": challenge,
        "memo": set(memo or set()),
    }
    regs = {
        UC_X86_REG_RCX: THIZ,
        UC_X86_REG_RDX: 0 if soul is None else soul.addr,
        UC_X86_REG_R8: level,
        UC_X86_REG_R9: win_count,
    }
    return cfg, regs


def D(drink_id, enabled=1, special=1, transform_only=0):
    return {
        "DrinkID": drink_id,
        "bIsEnabled": enabled,
        "bIsSpecial": special,
        "bDrawOnlyByTransform": transform_only,
    }


def build_eligibility_vectors(h: Harness):
    V = []

    def add(vid, desc, expected, soul_kw=None, **kw):
        V.append({
            "id": vid, "description": desc, "expected": expected,
            "kind": "eligibility", "_soul_kw": soul_kw, "_kw": kw,
        })

    SOUL = 0x1111222233334444
    add("elig_null_soul", "null soul rejects", False, null_soul=True)
    add("elig_disabled", "bIsEnabled(soul+0x30)==0 rejects", False,
        {"enabled": 0})
    add("elig_unique_category_acquired_rejects_other",
        "category 2 + acquired count 1 (map key = u64 FName at soul+0x34) rejects",
        False, {"category": 2}, acq={SOUL: 1})
    add("elig_unique_category1_bypasses_count",
        "category==1 skips uniqueness; count>0 still eligible", True,
        {"category": 1}, acq={SOUL: 1})
    add("elig_unique_category0_acquired_rejects",
        "category 0 + acquired count 1 rejects", False, {"category": 0},
        acq={SOUL: 1})
    add("elig_unique_category3_acquired_rejects",
        "only category==1 bypasses uniqueness; category 3 + count 1 rejects",
        False, {"category": 3}, acq={SOUL: 1})
    add("elig_unique_missing_map_entry_passes",
        "category 2 + no map entry passes", True, {"category": 2}, acq={})
    add("elig_unique_zero_count_passes",
        "category 2 + acquired count 0 passes", True, {"category": 2},
        acq={SOUL: 0})
    add("elig_unique_negative_count_clamped_passes",
        "category 2 + acquired count -1 is clamped to 0 and passes", True,
        {"category": 2}, acq={SOUL: -1})

    add("elig_min_level_greater_rejects",
        "MinGameLevel(+0x108)=3 > level 2 rejects", False,
        {"min_level": 3}, level=2)
    add("elig_min_level_equal_passes",
        "MinGameLevel(+0x108)=2 == level 2 passes", True, {"min_level": 2},
        level=2)
    add("elig_allowed_levels_missing_rejects",
        "AllowedGameLevels(+0x110/+0x118)=[1,3], level 2 rejects", False,
        {"allowed_levels": [1, 3]}, level=2)
    add("elig_allowed_levels_present_passes",
        "AllowedGameLevels=[1,2,3], level 2 passes", True,
        {"allowed_levels": [1, 2, 3]}, level=2)
    add("elig_allowed_levels_empty_passes",
        "AllowedGameLevels Num()==0 skips membership test", True,
        {"allowed_levels": []}, level=5)

    add("elig_required_win_count_rejects",
        "RequiredLevelWinCount(+0x120)=3 > CurrentLevelWinCount r9=2 rejects",
        False, {"req_win_count": 3}, win_count=2)
    add("elig_required_win_count_equal_passes",
        "RequiredLevelWinCount(+0x120)=3 == CurrentLevelWinCount r9=3 passes",
        True, {"req_win_count": 3}, win_count=3)
    add("elig_required_win_count_field_0x120_independent",
        "RequiredLevelWinCount(+0x120)=1 with r9=0 rejects while +0x124==0",
        False, {"req_win_count": 1}, win_count=0)

    add("elig_special_req0_progress_null_passes",
        "RequiredUnlockedSpecialDrinkCount(+0x124)==0 skips branch even with progress=null",
        True, {"req_special_drinks": 0}, progress="null")
    add("elig_special_req2_progress_null_rejects",
        "RequiredUnlockedSpecialDrinkCount(+0x124)=2 + progress=null rejects",
        False, {"req_special_drinks": 2}, progress="null")
    add("elig_special_req2_zero_drinks_rejects",
        "required 2, UnlockedDrinks empty -> distinct count 0 rejects", False,
        {"req_special_drinks": 2}, drinks=[])
    add("elig_special_req2_duplicate_and_null_rejects",
        "required 2, [valid id50, valid id50 duplicate, null] -> distinct 1 rejects",
        False, {"req_special_drinks": 2}, drinks=[
            D(50), D(50), None])
    add("elig_special_req2_two_distinct_passes",
        "required 2, [valid id50, valid id60] -> distinct 2 passes", True,
        {"req_special_drinks": 2}, drinks=[D(50), D(60)])
    add("elig_special_filter_disabled_rejects",
        "required 2, [valid id50, bIsEnabled=0 id60] -> only id50 counted rejects",
        False, {"req_special_drinks": 2},
        drinks=[D(50), D(60, enabled=0)])
    add("elig_special_filter_disabled_ignored_passes",
        "required 2, [valid id50, disabled id60, valid id70] -> distinct 2 passes",
        True, {"req_special_drinks": 2},
        drinks=[D(50), D(60, enabled=0), D(70)])
    add("elig_special_filter_non_special_rejects",
        "required 2, [special id50, enabled non-special id60] -> count 1 rejects",
        False, {"req_special_drinks": 2},
        drinks=[D(50), D(60, special=0)])
    add("elig_special_filter_transform_only_rejects",
        "required 2, [special id50, bDrawOnlyByTransform=1 id70] -> count 1 rejects",
        False, {"req_special_drinks": 2},
        drinks=[D(50), D(70, transform_only=1)])
    add("elig_special_req1_single_passes",
        "required 1, [valid id50] -> distinct 1 passes", True,
        {"req_special_drinks": 1}, drinks=[D(50)])
    add("elig_special_req3_two_rejects",
        "required 3, [valid id50, valid id60] -> distinct 2 rejects", False,
        {"req_special_drinks": 3}, drinks=[D(50), D(60)])

    add("elig_required_souls_all_present_passes",
        "RequiredSoulIDs=[1001,1002], map {1001:1,1002:5} passes", True,
        {"category": 2, "required_soul_ids": [1001, 1002]},
        acq={1001: 1, 1002: 5})
    add("elig_required_souls_missing_rejects",
        "RequiredSoulIDs=[1001,1002], map {1001:1} rejects", False,
        {"category": 2, "required_soul_ids": [1001, 1002]}, acq={1001: 1})
    add("elig_required_souls_zero_count_rejects",
        "RequiredSoulIDs=[1001], map {1001:0} rejects", False,
        {"category": 2, "required_soul_ids": [1001]}, acq={1001: 0})
    add("elig_required_souls_negative_count_rejects",
        "RequiredSoulIDs=[1001], map {1001:-3} rejects", False,
        {"category": 2, "required_soul_ids": [1001]}, acq={1001: -3})
    add("elig_required_souls_empty_passes",
        "RequiredSoulIDs Num()==0 passes", True,
        {"category": 2, "required_soul_ids": []}, acq={})

    TIP = 0x1122334455667788
    add("elig_tip_zero_progress_null_passes",
        "RequiredTipID(+0x138)==0 skips memo gate even with progress=null", True,
        {"tip_id": 0}, progress="null")
    add("elig_tip_present_nonchallenge_passes",
        "RequiredTipID present in memo set (HasTipOrMemo=1) passes", True,
        {"tip_id": TIP}, memo={TIP})
    add("elig_tip_missing_nonchallenge_rejects",
        "RequiredTipID not in memo set (HasTipOrMemo=0) rejects", False,
        {"tip_id": TIP}, memo=set())
    add("elig_tip_progress_null_nonchallenge_rejects",
        "RequiredTipID!=0 + progress=null rejects", False, {"tip_id": TIP},
        progress="null")

    add("elig_challenge_skips_normal_gates_passes",
        "challenge mode skips MinGameLevel/AllowedGameLevels/RequiredLevelWinCount/RequiredUnlockedSpecialDrinkCount/RequiredTipID; +0x198==0 passes",
        True,
        {"min_level": 99, "allowed_levels": [1], "req_win_count": 99,
         "req_special_drinks": 99, "tip_id": TIP, "grant_key_items": 0},
        challenge=1, level=5, win_count=0, memo=set())
    add("elig_challenge_required_souls_missing_rejects",
        "challenge mode still checks RequiredSoulIDs (missing rejects)", False,
        {"required_soul_ids": [1001], "grant_key_items": 0}, challenge=1,
        acq={})
    add("elig_challenge_required_souls_present_passes",
        "challenge mode with RequiredSoulIDs present and +0x198==0 passes",
        True, {"required_soul_ids": [1001], "grant_key_items": 0},
        challenge=1, acq={1001: 1})
    add("elig_challenge_grant_key_items_nonzero_rejects",
        "challenge mode rejects when AcquireEffect.GrantKeyItems.Num() (soul+0x198)==1",
        False, {"grant_key_items": 1}, challenge=1)
    add("elig_nonchallenge_grant_key_items_ignored",
        "non-challenge mode ignores soul+0x198 (GrantKeyItems Num()==1 passes)",
        True, {"grant_key_items": 1}, challenge=0)
    add("elig_challenge_uniqueness_still_applies",
        "challenge mode still enforces category!=1 uniqueness count", False,
        {"category": 2, "grant_key_items": 0}, challenge=1, acq={SOUL: 1})
    add("elig_challenge_enabled_still_applies",
        "challenge mode still requires bIsEnabled", False, {"enabled": 0},
        challenge=1)
    add("elig_null_progress_disables_challenge_path",
        "progress=null -> IsChallengeMode not called; normal MinGameLevel gate rejects",
        False, {"min_level": 5}, progress="null", challenge=1, level=1)
    return V


def build_dedup_vectors(h: Harness):
    V = []

    def add(vid, desc, expected, drink_specs):
        V.append({
            "id": vid, "description": desc, "expected": expected,
            "kind": "dedup", "_specs": drink_specs,
        })

    add("dedup_empty", "empty TArray returns 0", 0, [])
    add("dedup_null_elements", "[null, null] returns 0", 0,
        [None, None])
    add("dedup_single_valid", "[valid id50] returns 1", 1,
        [(50, 1, 1, 0)])
    add("dedup_two_distinct", "[valid id50, valid id60] returns 2", 2,
        [(50, 1, 1, 0), (60, 1, 1, 0)])
    add("dedup_duplicates", "[id50, id50, id60, id50] returns 2", 2,
        [(50, 1, 1, 0), (50, 1, 1, 0), (60, 1, 1, 0), (50, 1, 1, 0)])
    add("dedup_filters_all_predicates",
        "[valid id50, disabled id60, non-special id70, transform-only id80] returns 1",
        1, [(50, 1, 1, 0), (60, 0, 1, 0), (70, 1, 0, 0), (80, 1, 1, 1)])
    add("dedup_three_valid_distinct", "three distinct valid drinks returns 3",
        3, [(50, 1, 1, 0), (60, 1, 1, 0), (70, 1, 1, 0)])
    add("dedup_key_zero_valid", "valid drink with DrinkID 0 returns 1", 1,
        [(0, 1, 1, 0)])
    add("dedup_same_id_second_filtered",
        "valid id50 plus transform-only id50 returns 1", 1,
        [(50, 1, 1, 0), (50, 1, 1, 1)])
    add("dedup_empty_after_filter", "all elements filtered out returns 0", 0,
        [(60, 0, 1, 0), None, (80, 1, 1, 1)])
    return V


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--exe", default=DEFAULT_EXE)
    ap.add_argument("--out", default=str(DEFAULT_OUT))
    args = ap.parse_args()

    h = Harness(args.exe)
    results = []
    failures = []

    for vec in build_dedup_vectors(h):
        specs = vec["_specs"]
        drink_addrs = []
        for spec in specs:
            if spec is None:
                drink_addrs.append(0)
            else:
                did, en, sp, tr = spec
                drink_addrs.append(Drink(h, did, en, sp, tr).addr)
        arr = h.alloc(16)
        ptr = 0
        if drink_addrs:
            ptr = h.alloc(len(drink_addrs) * 8)
            for i, d in enumerate(drink_addrs):
                h.w64(ptr + i * 8, d)
        h.w64(arr, ptr)
        h.w32(arr + 8, len(drink_addrs))
        h.w32(arr + 12, len(drink_addrs))
        cfg = {"acq": {}, "progress": 0, "challenge": 0, "memo": set()}
        regs = {UC_X86_REG_RCX: arr}
        err = None
        try:
            actual = h.run_dedup(cfg, regs)
        except Exception as exc:  # noqa: BLE001
            actual = None
            err = "%s: %s" % (type(exc).__name__, exc)
        ok = (actual == vec["expected"]) and err is None
        rec = {
            "id": vec["id"],
            "function": "distinct_special_drinks_0x144dcdac0",
            "description": vec["description"],
            "inputs": {"drinks": [
                None if s is None else {
                    "DrinkID": s[0], "bIsEnabled": s[1],
                    "bIsSpecial": s[2], "bDrawOnlyByTransform": s[3],
                } for s in specs
            ]},
            "expected": vec["expected"],
            "actual": actual,
            "pass": ok,
        }
        if err:
            rec["error"] = err
        results.append(rec)
        if not ok:
            failures.append(vec["id"])

    for vec in build_eligibility_vectors(h):
        drink_specs = vec["_kw"].get("drinks")
        kw = dict(vec["_kw"])
        kw.pop("drinks", None)
        drink_objs = None
        if drink_specs is not None:
            drink_objs = [
                None if d is None else Drink(
                    h, d["DrinkID"], d["bIsEnabled"], d["bIsSpecial"],
                    d["bDrawOnlyByTransform"])
                for d in drink_specs
            ]
        cfg, regs = make_elig_case(
            h, vec["_soul_kw"], drinks=drink_objs, **kw)
        err = None
        try:
            actual_bool = h.run_eligibility(cfg, regs)
            actual = bool(actual_bool)
        except Exception as exc:  # noqa: BLE001
            actual = None
            err = "%s: %s" % (type(exc).__name__, exc)
        ok = (actual == vec["expected"]) and err is None
        rec = {
            "id": vec["id"],
            "function": "eligibility_0x144e2f600",
            "description": vec["description"],
            "inputs": summarize_elig_inputs(vec, drink_specs),
            "expected": vec["expected"],
            "actual": actual,
            "pass": ok,
        }
        if err:
            rec["error"] = err
        results.append(rec)
        if not ok:
            failures.append(vec["id"])

    elig = [r for r in results if r["function"].endswith("0x144e2f600")]
    dedup = [r for r in results if r["function"].endswith("0x144dcdac0")]
    doc = {
        "schema": "dgps4.rev.p41_agent2_eligibility/1",
        "tool": "tools/rev/p41_agent2_eligibility.py",
        "agent": "agent-2 (helper, p41)",
        "engine": {
            "unicorn": unicorn.__version__,
            "exe_size": h.size,
            "exe_sha256": h.sha256,
            "image_base": h.base,
        },
        "functions": {
            "eligibility_0x144e2f600": {
                "va": ELIG_VA,
                "vectors_total": len(elig),
                "vectors_passed": sum(1 for r in elig if r["pass"]),
                "failures": [r["id"] for r in elig if not r["pass"]],
            },
            "distinct_special_drinks_0x144dcdac0": {
                "va": DEDUP_VA,
                "vectors_total": len(dedup),
                "vectors_passed": sum(1 for r in dedup if r["pass"]),
                "failures": [r["id"] for r in dedup if not r["pass"]],
            },
        },
        "vectors": results,
        "result": "PASS" if not failures else "FAIL",
    }
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    # Write UTF-8 with LF line endings so artifact hashes are platform-stable.
    out.write_bytes((json.dumps(doc, indent=1, ensure_ascii=True) + "\n").encode("utf-8"))

    print("p41_agent2_eligibility")
    print("  exe sha256=%s size=%d base=0x%x" % (h.sha256, h.size, h.base))
    print("  unicorn=%s" % unicorn.__version__)
    for name, info in doc["functions"].items():
        print("  %s: %d/%d passed" % (
            name, info["vectors_passed"], info["vectors_total"]))
    print("  failures: %d %s" % (len(failures), failures))
    print("  result: %s" % doc["result"])
    return 0 if not failures else 1


def summarize_elig_inputs(vec, drink_specs):
    kw = dict(vec["_kw"])
    kw.pop("drinks", None)
    out = {
        "soul": None if vec.get("null_soul") else dict(vec.get("_soul_kw") or {}),
        "level": kw.get("level", 1),
        "win_count": kw.get("win_count", 0),
        "challenge_mode": kw.get("challenge", 0),
        "progress": kw.get("progress", "valid"),
        "acquired_counts": {hex(k): v for k, v in (kw.get("acq") or {}).items()},
        "memo_present": [hex(v) for v in sorted(kw.get("memo") or [])],
    }
    if drink_specs is not None:
        out["progress_unlocked_drinks"] = list(drink_specs)
    return out


if __name__ == "__main__":
    raise SystemExit(main())
