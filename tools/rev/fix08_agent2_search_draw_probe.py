#!/usr/bin/env python3
"""fix08 agent-2 (H2 round 2): independent original-exe probe of search soul draw.

Verifies, with a fresh Unicorn (x86-64) execution of windows of the original
shipping Win64 exe (never reusing the owner's p16/p06 probe code), that

  1. BCS_GameLevelDataAsset CDO ctor (0x144de6870) writes the draw defaults:
       +0x50 RerollCostBase=10, +0x54=2, +0x58 SoulDropCount=3,
       +0x5c UniqueSoulDrawRate=80
     and builds SoulSpotCandidates TArray = {8,7,3,9} from the immediate
     0x09030708 copied through the real ctor call sequence (alloc/memcpy
     stubbed only at the two external call targets).
  2. DrawSearchAssignments (0x144e2c080) clamps:
       limit   = max(0, min(requested, [asset+0x58]))   window 0x144e2c717
       w_cap   = max(0, min(100, [asset+0x5c]))         window 0x144e2c74e
  3. The native LCG index window 0x144e2c9a8 (roll over 100) and the
     Fisher-Yates window 0x144e2c472 (roll over bound) match an independent
     Python model of  state*0x0bb38435+0x3619636b; frac=((state>>9)|1.0)-1.0;
     trunc(frac*bound).
  4. The native weighted-pick window 0x144e2c9eb..0x144e2cad9 (pool B, flat
     weight at UObject+0xf4) over the cooked DA_Soul_* weights selects the
     same indices and advances the RNG to the same final state as the model.

The independent draw model reads ONLY cooked original assets:
  analysis/gameplay/extracted/data/souls.json            (sha pin below)
  analysis/gameplay/extracted/data/game_levels.json      (sha pin below)
For the fresh L1/R1 Win context (level=1, phase=0, no acquired souls, no
unlocked special drinks, no read tips), the eligible weighted Unique pool is
derived from the cooked AppearCondition fields:
  [CHARITY01 w10, DAREKA01 w10, GLUTTONY01 w10, GREED01 w15, PRIDE01 w15,
   SLOTH01 w10, WRATH01 w20]  (export order, total 90)

Seed low32 0x31380001 (AssignmentPolicy::soul_seed default 0x5245475231380001,
search_runtime.cpp make_recovered_draw_context). The model shuffles {8,7,3,9}
forward with bounds 4,3,2 -> [7,8,9,3], then for slots 0..2 draws roll100
(66,55,63; all < cap 80, pool A empty -> pool B fallback) and a weighted
pick -> bytes 7,8,9 => GREED01, PRIDE01, CHARITY01, final state 0x10808c88.
This equals the freshly saved candidate GameData.sav SearchState.SoulAssignments
(3 entries; sha256 7d65aa32...) after the CDO SoulDropCount went 12 -> 3.

Usage:
  python tools/rev/fix08_agent2_search_draw_probe.py [--exe PATH] [--out PATH]
       [--save PATH]
Exit 0 iff all native windows and the independent model agree.
"""
import argparse
import hashlib
import json
import os
import struct
import sys
from pathlib import Path

from unicorn import Uc, UC_ARCH_X86, UC_MODE_64, UC_HOOK_CODE, UC_PROT_ALL
import unicorn.x86_const as xc

EXE_SHA256 = "9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082"
DEFAULT_EXE = (r"C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64"
               r"\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe")
SOULS_SHA256 = "2def7b5edf0fa03bafd4a7f20f8527a10cc2db496df7e483d0405d596d79ab25"
LEVELS_SHA256 = "d832d43a6ab688ceb538ecfe373c031c0de91a09dcf0be8ca9e6f120937bb705"
SAVE_SHA256 = "7d65aa3294a208b114342350c57565373368253fcd4cdf74525b248445e5d851"

IMAGE_BASE = 0x140000000
STACK_BASE = 0x10000000
STACK_SIZE = 0x200000
SCRATCH_BASE = 0x20000000
SCRATCH_SIZE = 0x200000
STUB_BASE = 0x14A000000  # inside rel32 reach of .text (image ends 0x1493DE000)
STUB_SIZE = 0x4000
SENTINEL = STUB_BASE + 0x1000
ALLOC_STUB = STUB_BASE + 0x200
MEMCPY_STUB = STUB_BASE + 0x240

# code addresses in the original shipping exe
VA_CTOR_FIELDS_START = 0x144DE68A8
VA_CTOR_FIELDS_STOP = 0x144DE6941
VA_CTOR_CAND_START = 0x144DE6A61
VA_CTOR_CAND_STOP = 0x144DE6A94
VA_CTOR_ALLOC_CALL = 0x14115D520
VA_CTOR_MEMCPY_CALL = 0x1467D6535
VA_LIMIT_START = 0x144E2C717
VA_LIMIT_STOP = 0x144E2C74E
VA_WEIGHTCAP_START = 0x144E2C74E
VA_WEIGHTCAP_STOP = 0x144E2C780
VA_SHUFFLE_START = 0x144E2C472
VA_SHUFFLE_STOP = 0x144E2C4A5
VA_LCG100_START = 0x144E2C9A8
VA_LCG100_STOP = 0x144E2C9D8
VA_PICK_START = 0x144E2C9EB
VA_PICK_STOP = 0x144E2CAD9
VA_CONST_100F = 0x1469263F0
VA_CONST_1F = 0x146926338

EXPECTED_CTOR = {0x50: 10, 0x54: 2, 0x58: 3, 0x5C: 80}
SPOT_BY_BYTE = {7: "PaintingRight", 8: "PaintingLeft", 9: "Armor"}
# Fresh candidate GameData.sav (candidate a520f1f1/fix08 trace run1) decoded
# SearchState.SoulAssignments in save order.
OBSERVED_SAVE = [
    {"SpotName": "PaintingRight", "SoulID": "SOULS_UNIQUE_GREED01"},
    {"SpotName": "PaintingLeft", "SoulID": "SOULS_UNIQUE_PRIDE01"},
    {"SpotName": "Armor", "SoulID": "SOULS_UNIQUE_CHARITY01"},
]
EXPECTED_FINAL_STATE = 0x10808C88


def f32(x):
    return struct.unpack("<f", struct.pack("<f", x))[0]


def f32_bits(x):
    return struct.unpack("<I", struct.pack("<f", x))[0]


def u32(b):
    return struct.unpack("<I", b)[0]


def round_up(x, a):
    return (x + a - 1) & ~(a - 1)


def rva_to_off(pe, va):
    rva = va - IMAGE_BASE
    for s in pe.sections:
        if s.VirtualAddress <= rva < s.VirtualAddress + max(s.Misc_VirtualSize, s.SizeOfRawData):
            return s.PointerToRawData + (rva - s.VirtualAddress)
    raise ValueError("VA not in a section: %#x" % va)


class Probe:
    def __init__(self, exe_path):
        import pefile
        data = open(exe_path, "rb").read()
        self.exe_sha = hashlib.sha256(data).hexdigest()
        if self.exe_sha != EXE_SHA256:
            raise RuntimeError("unexpected exe sha256 %s" % self.exe_sha)
        self.data = data
        self.pe = pe = pefile.PE(data=data, fast_load=True)
        self.image_size = round_up(pe.OPTIONAL_HEADER.SizeOfImage, 0x1000)
        self.uc = uc = Uc(UC_ARCH_X86, UC_MODE_64)
        uc.mem_map(IMAGE_BASE, self.image_size, UC_PROT_ALL)
        uc.mem_write(IMAGE_BASE, data[:pe.OPTIONAL_HEADER.SizeOfHeaders])
        for s in pe.sections:
            if s.SizeOfRawData:
                raw = data[s.PointerToRawData:s.PointerToRawData + s.SizeOfRawData]
                uc.mem_write(IMAGE_BASE + s.VirtualAddress, raw)
        uc.mem_map(STACK_BASE, STACK_SIZE, UC_PROT_ALL)
        uc.mem_map(SCRATCH_BASE, SCRATCH_SIZE, UC_PROT_ALL)
        uc.mem_map(STUB_BASE, STUB_SIZE, UC_PROT_ALL)
        uc.mem_write(SENTINEL, b"\xf4")
        self._scratch_off = 0
        self.rbp = STACK_BASE + 0x100000
        self.rsp = STACK_BASE + STACK_SIZE - 0x200
        self.checks = 0
        self.failures = []

    # -- low level ---------------------------------------------------------
    def check(self, ok, label, detail=None):
        self.checks += 1
        if not ok:
            self.failures.append({"label": label, "detail": detail})
        return ok

    def scratch_alloc(self, size, align=16):
        self._scratch_off = (self._scratch_off + align - 1) & ~(align - 1)
        addr = SCRATCH_BASE + self._scratch_off
        self._scratch_off += size
        if self._scratch_off > SCRATCH_SIZE:
            raise RuntimeError("scratch exhausted")
        self.uc.mem_write(addr, b"\x00" * size)
        return addr

    def set_xmm_f32(self, reg, value):
        self.uc.reg_write(reg, f32_bits(value))

    def bytes_at(self, va, n):
        return bytes(self.uc.mem_read(va, n))

    def patch_jmp(self, src, dst):
        rel = (dst - (src + 5)) & 0xFFFFFFFF
        self.uc.mem_write(src, b"\xe9" + struct.pack("<I", rel))

    def run_window(self, start, stop, regs, xmm=None):
        uc = self.uc
        uc.reg_write(xc.UC_X86_REG_RSP, regs.pop("rsp", self.rsp))
        uc.reg_write(xc.UC_X86_REG_RBP, regs.pop("rbp", self.rbp))
        for name, value in regs.items():
            uc.reg_write(getattr(xc, "UC_X86_REG_" + name), value)
        for name, value in (xmm or {}).items():
            self.set_xmm_f32(getattr(xc, "UC_X86_REG_" + name), value)
        uc.reg_write(xc.UC_X86_REG_MXCSR, 0x1F80)
        hit = {"stop": False}

        def on_stop(u, addr, size, ud):
            hit["stop"] = True
            u.emu_stop()

        h = uc.hook_add(UC_HOOK_CODE, on_stop, begin=stop, end=stop)
        try:
            uc.emu_start(start, 0, timeout=2_000_000, count=100_000)
        finally:
            uc.hook_del(h)
        if not hit["stop"]:
            raise RuntimeError("window %#x did not reach stop %#x (rip=%#x)" %
                               (start, stop, uc.reg_read(xc.UC_X86_REG_RIP)))
        return uc

    # -- static image checks ------------------------------------------------
    def static_checks(self):
        def raw(va, n):
            off = rva_to_off(self.pe, va)
            return self.data[off:off + n]
        enc = {
            "ctor +0x58=3": (0x144DE68BD, "c7435803000000"),
            "ctor +0x5c=80": (0x144DE693A, "c7435c50000000"),
            "ctor candidates imm 0x09030708": (0x144DE6A61, "c744246008070309"),
            "limit cmp [r13+0x58],r10d": (0x144E2C717, "45395558"),
            "weightcap cmp [r13+0x5c],ecx": (0x144E2C74E, "41394d5c"),
            "shuffle movd xmm0,r9d": (0x144E2C472, "66410f6ec1"),
            "lcg imul ebx,[rdi+4],0xbb38435": (0x144E2C9A8, "695f043584b30b"),
        }
        out = {}
        for label, (va, hexbytes) in enc.items():
            got = raw(va, len(bytes.fromhex(hexbytes))).hex()
            out[label] = {"va": hex(va), "bytes": got}
            self.check(got == hexbytes, "static:" + label, got)
        c100 = struct.unpack("<f", raw(VA_CONST_100F, 4))[0]
        c1 = struct.unpack("<f", raw(VA_CONST_1F, 4))[0]
        out["const_100f"] = {"va": hex(VA_CONST_100F), "value": c100}
        out["const_1f"] = {"va": hex(VA_CONST_1F), "value": c1}
        self.check(c100 == 100.0, "static:const_100f", c100)
        self.check(c1 == 1.0, "static:const_1f", c1)
        # identify the two external ctor call targets by their import stubs
        self.check(raw(VA_CTOR_MEMCPY_CALL, 6).hex() == "ff256dbf1100",
                   "static:memcpy thunk encoding", raw(VA_CTOR_MEMCPY_CALL, 6).hex())
        return out

    # -- windows -----------------------------------------------------------
    def ctor_fields(self):
        obj = self.scratch_alloc(0x200)
        before = {off: struct.unpack("<i", self.bytes_at(obj + off, 4))[0]
                  for off in EXPECTED_CTOR}
        self.run_window(VA_CTOR_FIELDS_START, VA_CTOR_FIELDS_STOP,
                        {"RBX": obj, "RSI": obj + 0x60, "RBP": 0, "R12": 0})
        after = {off: struct.unpack("<i", self.bytes_at(obj + off, 4))[0]
                 for off in EXPECTED_CTOR}
        for off, want in EXPECTED_CTOR.items():
            self.check(before[off] == 0 and after[off] == want,
                       "ctor_field_%#x" % off, {"before": before[off], "after": after[off]})
        return {"before": {hex(k): v for k, v in before.items()},
                "after": {hex(k): v for k, v in after.items()}}

    def ctor_candidates(self):
        obj = self.scratch_alloc(0x200)
        dest = self.scratch_alloc(64)
        clean = self.scratch_alloc(64)
        # alloc stub: mov rax, dest; mov [rsi], rax; mov rax, rsi; ret
        alloc_code = b"\x48\xb8" + struct.pack("<Q", dest) + b"\x48\x89\x06\x48\x89\xf0\xc3"
        self.uc.mem_write(ALLOC_STUB, alloc_code)
        # memcpy stub: mov rax,rcx; mov rsi,rdx; mov rdi,rcx; mov rcx,r8; rep movsb; ret
        memcpy_code = b"\x48\x89\xc8\x48\x89\xd6\x48\x89\xcf\x4c\x89\xc1\xf3\xa4\xc3"
        self.uc.mem_write(MEMCPY_STUB, memcpy_code)
        self.patch_jmp(VA_CTOR_ALLOC_CALL, ALLOC_STUB)
        self.patch_jmp(VA_CTOR_MEMCPY_CALL, MEMCPY_STUB)
        tarray = obj + 0x60
        self.uc.mem_write(obj + 0x6C, struct.pack("<I", 4))  # capacity ([r14])
        self.run_window(VA_CTOR_CAND_START, VA_CTOR_CAND_STOP,
                        {"RBX": obj, "RSI": tarray, "R14": obj + 0x6C, "RDI": 4,
                         "RCX": clean, "RDX": 0, "RAX": 0,
                         "RSP": self.rsp - 0x80})
        count = struct.unpack("<I", self.bytes_at(tarray + 8, 4))[0]
        ptr = struct.unpack("<Q", self.bytes_at(tarray, 8))[0]
        stack_tmp = self.bytes_at(self.rsp - 0x80 + 0x60, 4)
        copied = self.bytes_at(ptr, count) if ptr == dest and count <= 64 else b""
        want = bytes([8, 7, 3, 9])
        self.check(stack_tmp == want, "ctor_cand_stack_imm", stack_tmp.hex())
        self.check(ptr == dest, "ctor_cand_allocated_ptr", hex(ptr))
        self.check(count == 4, "ctor_cand_count", count)
        self.check(copied == want, "ctor_cand_copied", copied.hex())
        return {"stack_imm": stack_tmp.hex(), "tarray_count": count,
                "tarray_bytes": copied.hex(), "tarray_ptr_is_stub_alloc": ptr == dest}

    def limit_window(self, drop, requested):
        asset = self.scratch_alloc(0x80)
        self.uc.mem_write(asset + 0x58, struct.pack("<i", drop))
        self.uc.mem_write(self.rbp - 0x50, struct.pack("<Q", 0))
        self.run_window(VA_LIMIT_START, VA_LIMIT_STOP,
                        {"R13": asset, "R10D": requested, "R12D": 0})
        return self.uc.reg_read(xc.UC_X86_REG_ESI)

    def weightcap_window(self, rate):
        asset = self.scratch_alloc(0x80)
        self.uc.mem_write(asset + 0x5C, struct.pack("<i", rate))
        self.run_window(VA_WEIGHTCAP_START, VA_WEIGHTCAP_STOP,
                        {"R13": asset, "ECX": 100, "R12D": 0})
        return self.uc.reg_read(xc.UC_X86_REG_R13D)

    def shuffle_window(self, state, bound):
        st = self.scratch_alloc(16)
        self.uc.mem_write(st + 4, struct.pack("<I", state))
        self.run_window(VA_SHUFFLE_START, VA_SHUFFLE_STOP,
                        {"RCX": st, "R9D": bound}, xmm={"XMM7": 1.0})
        out = self.uc.reg_read(xc.UC_X86_REG_EDI) & 0xFFFFFFFF
        new_state = struct.unpack("<I", self.bytes_at(st + 4, 4))[0]
        return new_state, out

    def lcg100_window(self, state, cap):
        st = self.scratch_alloc(16)
        self.uc.mem_write(st + 4, struct.pack("<I", state))
        self.run_window(VA_LCG100_START, VA_LCG100_STOP,
                        {"RDI": st, "R13D": cap}, xmm={"XMM6": 100.0, "XMM7": 1.0})
        raw_roll = self.uc.reg_read(xc.UC_X86_REG_EAX) & 0xFFFFFFFF
        cl = self.uc.reg_read(xc.UC_X86_REG_ECX) & 1
        new_state = struct.unpack("<I", self.bytes_at(st + 4, 4))[0]
        return new_state, raw_roll, cl

    def pick_window(self, state, weights, cap):
        st = self.scratch_alloc(16)
        self.uc.mem_write(st + 4, struct.pack("<I", state))
        n = len(weights)
        objs = self.scratch_alloc(0x100 * n)
        for i, w in enumerate(weights):
            self.uc.mem_write(objs + 0x100 * i + 0xF4, struct.pack("<i", w))
        data = self.scratch_alloc(8 * n)
        for i in range(n):
            self.uc.mem_write(data + 8 * i, struct.pack("<Q", objs + 0x100 * i))
        tarray = self.scratch_alloc(16)
        self.uc.mem_write(tarray, struct.pack("<Q", data))
        self.uc.mem_write(tarray + 8, struct.pack("<I", n))
        self.uc.mem_write(self.rbp - 0x60, struct.pack("<i", cap))
        self.run_window(VA_PICK_START, VA_PICK_STOP,
                        {"RSI": tarray, "R10D": 0, "RDI": st, "EBX": state},
                        xmm={"XMM7": 1.0})
        chosen = self.uc.reg_read(xc.UC_X86_REG_EDI)
        chosen = struct.unpack("<i", struct.pack("<I", chosen & 0xFFFFFFFF))[0]
        new_state = struct.unpack("<I", self.bytes_at(st + 4, 4))[0]
        return new_state, chosen


# -- independent Python model (from disassembly semantics) -----------------
def lcg_next(state):
    return (state * 0x0BB38435 + 0x3619636B) & 0xFFFFFFFF


def lcg_index(state, bound):
    state = lcg_next(state)
    bits = (state >> 9) | 0x3F800000
    unit = struct.unpack("<f", struct.pack("<I", bits))[0]
    frac = f32(unit - 1.0)
    scaled = f32(frac * f32(bound))
    if not (scaled > 0.0):
        return state, 0
    return state, int(scaled)


def model_weighted_pick(state, weights):
    total = sum(max(0, w) for w in weights)
    if total <= 0:
        return state, -1
    state, roll = lcg_index(state, total)
    acc = 0
    for i, w in enumerate(weights):
        acc += max(0, w)
        if roll < acc:
            return state, i
    return state, len(weights) - 1


def cooked_eligibility(cond, ctx):
    """Evaluate cooked AppearCondition fields against the fresh L1/R1 Win context."""
    if not cond:
        return True
    if "MinGameLevel" in cond and ctx["level"] < cond["MinGameLevel"]:
        return False
    allowed = cond.get("AllowedGameLevels")
    if allowed and ctx["level"] not in allowed:
        return False
    if "RequiredLevelWinCount" in cond and ctx["phase"] < cond["RequiredLevelWinCount"]:
        return False
    for req in cond.get("RequiredSoulIDs", []):
        if req not in ctx["acquired"]:
            return False
    if cond.get("RequiredTipID") and cond["RequiredTipID"] not in ctx["tips"]:
        return False
    if cond.get("RequiredFlag") and not ctx["flag_satisfied"]:
        return False
    if cond.get("FinalLevelGate") and not ctx["final_level_flag"]:
        return False
    need_drinks = cond.get("RequiredUnlockedSpecialDrinkCount", 0)
    if need_drinks > ctx["unlocked_special_drinks"]:
        return False
    return True


def load_cooked(repo_root):
    data_dir = repo_root / "analysis" / "gameplay" / "extracted" / "data"
    souls_raw = (data_dir / "souls.json").read_bytes()
    levels_raw = (data_dir / "game_levels.json").read_bytes()
    souls_sha = hashlib.sha256(souls_raw).hexdigest()
    levels_sha = hashlib.sha256(levels_raw).hexdigest()
    if souls_sha != SOULS_SHA256:
        raise RuntimeError("souls.json sha mismatch %s" % souls_sha)
    if levels_sha != LEVELS_SHA256:
        raise RuntimeError("game_levels.json sha mismatch %s" % levels_sha)
    return json.loads(souls_raw), json.loads(levels_raw), souls_sha, levels_sha


def independent_draw(souls_doc, ctx, seed=0x31380001, level_bytes=(8, 7, 3, 9),
                     candidate_override=None, trace=None):
    """Reproduce DrawSearchAssignments pass 2 for the fresh Win context.

    candidate_override: optional list to test order sensitivity (negative control).
    """
    state = seed
    bytes_list = list(candidate_override if candidate_override is not None else level_bytes)
    n = len(bytes_list)
    if trace is not None:
        trace.append({"event": "seed", "state": hex(state), "bytes": list(bytes_list)})
    for i in range(n - 1):
        bound = n - i
        state, off = lcg_index(state, bound)
        j = i + off
        bytes_list[i], bytes_list[j] = bytes_list[j], bytes_list[i]
        if trace is not None:
            trace.append({"event": "shuffle", "i": i, "bound": bound, "offset": off,
                          "state": hex(state), "bytes": list(bytes_list)})
    # Pool A = weighted category byte +0x3c == 0 with +0x140 == 0; pool B = byte == 1.
    pool_a, pool_b = [], []
    for index, asset in enumerate(souls_doc["assets"]):
        p = asset["properties"]
        weight = p.get("DrawWeight") or 0
        if weight <= 0:
            continue
        if p.get("AppearOn"):
            continue
        if not cooked_eligibility(p.get("AppearCondition"), ctx):
            continue
        cat = str(p.get("Category", ""))
        if cat.endswith("::Unique"):
            pool_b.append({"index": index, "id": p["SoulID"], "weight": weight,
                           "series": p.get("DrawSeriesID")})
        else:
            pool_a.append({"index": index, "id": p["SoulID"], "weight": weight,
                           "series": p.get("DrawSeriesID")})
    if trace is not None:
        trace.append({"event": "pools", "a": [s["id"] for s in pool_a],
                      "b": [[s["id"], s["weight"]] for s in pool_b]})
    cap = max(0, min(100, 80))  # CDO UniqueSoulDrawRate=80 (probe ctor_fields)
    limit = max(0, min(3, n))   # CDO SoulDropCount=3 (probe ctor_fields)
    records = []
    for slot in range(limit):
        if not pool_a and not pool_b:
            break
        state, roll100 = lcg_index(state, 100)
        if trace is not None:
            trace.append({"event": "roll100", "slot": slot, "roll": roll100,
                          "cap": cap, "state": hex(state)})
        want_a = roll100 < cap
        if pool_a and pool_b:
            choose_a = want_a
        else:
            choose_a = bool(pool_a)
        if choose_a:
            # grouped by DrawSeriesID, group weight = max member weight
            groups, order = {}, []
            for s in pool_a:
                key = s["series"] or ("__single_%d" % s["index"])
                if key not in groups:
                    groups[key] = []
                    order.append(key)
                groups[key].append(s)
            gweights = [max(m["weight"] for m in groups[k]) for k in order]
            state, gi = model_weighted_pick(state, gweights)
            if gi < 0:
                gi = len(order) - 1
            members = groups[order[gi]]
            state, mi = lcg_index(state, len(members))
            chosen = members[mi % len(members)]
            pool_a.remove(chosen)
        else:
            weights = [s["weight"] for s in pool_b]
            state, ci = model_weighted_pick(state, weights)
            if ci < 0:
                ci = len(pool_b) - 1
            chosen = pool_b[ci]
            # record the native weighted pick window roll details
            if trace is not None:
                trace.append({"event": "weighted_pick", "slot": slot, "index": ci,
                              "total": sum(weights), "chosen": chosen["id"],
                              "state": hex(state)})
            pool_b = [s for k, s in enumerate(pool_b) if k != ci]
        records.append({"slot": slot, "byte": bytes_list[slot],
                        "soul_id": chosen["id"], "weight": chosen["weight"],
                        "spot_short": SPOT_BY_BYTE.get(bytes_list[slot])})
        if trace is not None:
            trace.append({"event": "record", "slot": slot,
                          "byte": bytes_list[slot], "soul_id": chosen["id"]})
    return {"records": records, "final_state": state, "shuffled_bytes": bytes_list}


def decode_save_search_assignments(save_path, repo_root):
    sys.path.insert(0, str(repo_root / "tools" / "gameplay"))
    import bcs_save_codec as codec
    raw = Path(save_path).read_bytes()
    doc = codec.load_typed(raw)
    st = doc.values["SearchState"].values
    out = []
    for item in st["SoulAssignments"]:
        out.append({"SpotName": item.values["SpotName"], "SoulID": item.values["SoulID"]})
    return out, hashlib.sha256(raw).hexdigest(), len(raw)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--exe", default=DEFAULT_EXE)
    ap.add_argument("--out", default="")
    ap.add_argument("--save", default="")
    args = ap.parse_args()
    repo_root = Path(__file__).resolve().parents[2]
    probe = Probe(args.exe)
    evidence = {
        "schema": "fix08-agent2-search-draw-probe/1",
        "exe_sha256": probe.exe_sha,
        "exe_bytes": len(probe.data),
        "static": probe.static_checks(),
    }

    # 1. CDO ctor defaults (SoulDropCount=3, UniqueSoulDrawRate=80, candidates)
    evidence["ctor_fields"] = probe.ctor_fields()
    evidence["ctor_candidates"] = probe.ctor_candidates()

    # 2. clamp windows
    limit_vectors = []
    for drop in (3, 0, 1, 5, 12):
        for req in (0, 1, 2, 3, 4, 10, 12, -1):
            got = probe.limit_window(drop, req)
            want = max(0, min(req, drop))
            probe.check(got == want, "limit_window", {"drop": drop, "req": req,
                                                      "got": got, "want": want})
            limit_vectors.append({"drop": drop, "requested": req, "native": got, "want": want})
    evidence["limit_window"] = limit_vectors
    cap_vectors = []
    for rate in (80, 0, -5, 100, 150, 50):
        got = probe.weightcap_window(rate)
        want = max(0, min(100, rate))
        probe.check(got == want, "weightcap_window", {"rate": rate, "got": got, "want": want})
        cap_vectors.append({"rate": rate, "native": got, "want": want})
    evidence["weightcap_window"] = cap_vectors

    # 3. shuffle window (bounds 4,3,2 from 0x31380001) vs model
    shuffle_vectors = []
    state = 0x31380001
    bytes_model = [8, 7, 3, 9]
    for i in range(3):
        bound = 4 - i
        n_state, off = probe.shuffle_window(state, bound)
        m_state, m_off = lcg_index(state, bound)
        probe.check(n_state == m_state and off == m_off, "shuffle_window",
                    {"i": i, "bound": bound, "native": [hex(n_state), off],
                     "model": [hex(m_state), m_off]})
        shuffle_vectors.append({"i": i, "bound": bound, "in": hex(state),
                                "native_out": hex(n_state), "native_off": off,
                                "model_out": hex(m_state), "model_off": m_off})
        state = n_state
        j = i + off
        bytes_model[i], bytes_model[j] = bytes_model[j], bytes_model[i]
    probe.check(bytes_model == [7, 8, 9, 3], "shuffle_bytes_result", bytes_model)
    evidence["shuffle_window"] = {"vectors": shuffle_vectors, "result_bytes": bytes_model}

    # 4. main roll-100 LCG window across the 3 slot states + extra states
    lcg_vectors = []
    for s in (0xE521AF32, 0x7E8B5034, 0x75044F26, 0x31380001, 0xFFFFFFFF):
        n_state, raw_roll, cl = probe.lcg100_window(s, 100)
        m_state, m_roll = lcg_index(s, 100)
        probe.check(n_state == m_state and raw_roll == m_roll and cl == (1 if raw_roll < 100 else 0),
                    "lcg100_window", {"state": hex(s), "native": [hex(n_state), raw_roll, cl],
                                      "model": [hex(m_state), m_roll]})
        lcg_vectors.append({"in": hex(s), "native_out": hex(n_state), "native_roll": raw_roll,
                            "native_lt_100": cl, "model_out": hex(m_state), "model_roll": m_roll})
    evidence["lcg100_window"] = lcg_vectors

    # 5. independent cooked draw
    souls_doc, levels_doc, souls_sha, levels_sha = load_cooked(repo_root)
    evidence["cooked_pins"] = {"souls_json_sha256": souls_sha, "game_levels_json_sha256": levels_sha}
    omitted = {"SoulDropCount", "UniqueSoulDrawRate", "SoulSpotCandidates"}
    present = sorted({k for a in levels_doc["assets"]
                      for k in a["properties"].keys() if k in omitted})
    probe.check(present == [], "level_assets_omit_draw_fields", present)
    evidence["level_assets_serialize_draw_fields"] = present
    ctx = {"level": 1, "phase": 0, "acquired": set(), "tips": set(),
           "flag_satisfied": False, "final_level_flag": False,
           "unlocked_special_drinks": 0}
    trace = []
    draw = independent_draw(souls_doc, ctx, trace=trace)
    evidence["independent_draw"] = {"context": {k: (sorted(v) if isinstance(v, set) else v)
                                                for k, v in ctx.items()},
                                    "seed": "0x31380001",
                                    "trace": trace,
                                    "records": draw["records"],
                                    "final_state": hex(draw["final_state"])}
    expected_ids = ["SOULS_UNIQUE_GREED01", "SOULS_UNIQUE_PRIDE01", "SOULS_UNIQUE_CHARITY01"]
    probe.check([r["soul_id"] for r in draw["records"]] == expected_ids,
                "independent_draw_ids", draw["records"])
    probe.check([r["byte"] for r in draw["records"]] == [7, 8, 9],
                "independent_draw_bytes", draw["records"])
    probe.check(draw["final_state"] == EXPECTED_FINAL_STATE,
                "independent_final_state", hex(draw["final_state"]))

    # 6. native weighted-pick window for each slot pool
    pick_vectors = []
    # rebuild pool from cooked independent of trace structure
    pool = []
    for asset in souls_doc["assets"]:
        p = asset["properties"]
        w = p.get("DrawWeight") or 0
        if w <= 0 or p.get("AppearOn") or not cooked_eligibility(p.get("AppearCondition"), ctx):
            continue
        if str(p.get("Category", "")).endswith("::Unique"):
            pool.append([p["SoulID"], w])
    state = 0xE521AF32
    for slot in range(3):
        state, roll = lcg_index(state, 100)
        probe.check(roll in (66, 55, 63), "slot_roll100", {"slot": slot, "roll": roll})
        weights = [w for _, w in pool]
        n_state, chosen = probe.pick_window(state, weights, 80)
        m_state, m_chosen = model_weighted_pick(state, weights)
        probe.check(n_state == m_state and chosen == m_chosen, "pick_window",
                    {"slot": slot, "weights": weights, "native": [hex(n_state), chosen],
                     "model": [hex(m_state), m_chosen]})
        pick_vectors.append({"slot": slot, "state_in": hex(state), "weights": weights,
                             "native_index": chosen, "native_out": hex(n_state),
                             "model_index": m_chosen, "model_out": hex(m_state),
                             "picked": pool[chosen][0]})
        state = n_state
        pool.pop(chosen)
    probe.check(state == EXPECTED_FINAL_STATE, "pick_final_state", hex(state))
    evidence["pick_window"] = pick_vectors

    # extra pick-window edge vectors (zero weights, all-equal, last-index fallback)
    edge_vectors = []
    for weights, s in (([0, 5, 0], 0x12345678), ([1, 1, 1], 0xABCDEF01), ([7, 0, 0], 7),
                       ([3, 9, 4, 11], 0x0BADF00D)):
        n_state, chosen = probe.pick_window(s, weights, 80)
        m_state, m_chosen = model_weighted_pick(s, weights)
        probe.check(n_state == m_state and chosen == m_chosen, "pick_window_edge",
                    {"weights": weights, "seed": s, "native": [hex(n_state), chosen],
                     "model": [hex(m_state), m_chosen]})
        edge_vectors.append({"weights": weights, "seed": hex(s), "native_index": chosen,
                             "native_out": hex(n_state)})
    evidence["pick_window_edges"] = edge_vectors

    # 7. order-sensitivity negative control (changing cooked order changes picks)
    rev = []
    # reverse the eligible unique soul order by feeding a reversed view
    souls_rev = {"assets": list(reversed(souls_doc["assets"]))}
    draw_rev = independent_draw(souls_rev, ctx)
    probe.check([r["soul_id"] for r in draw_rev["records"]] != expected_ids,
                "order_negative_control", [r["soul_id"] for r in draw_rev["records"]])
    evidence["order_negative_control"] = {
        "reversed_assets_ids": [r["soul_id"] for r in draw_rev["records"]],
        "final_state": hex(draw_rev["final_state"])}

    # 8. compare with fresh candidate save (embedded + optional --save decode)
    model_save_rows = [{"SpotName": r["spot_short"], "SoulID": r["soul_id"]}
                       for r in draw["records"]]
    probe.check(model_save_rows == OBSERVED_SAVE, "model_matches_observed_save",
                {"model": model_save_rows, "observed": OBSERVED_SAVE})
    evidence["save_comparison"] = {
        "observed_save_sha256": SAVE_SHA256,
        "observed_entries": OBSERVED_SAVE,
        "model_entries": model_save_rows,
        "count": len(model_save_rows),
    }
    if args.save:
        rows, sha, size = decode_save_search_assignments(args.save, repo_root)
        probe.check(rows == model_save_rows, "decoded_save_matches_model", rows)
        probe.check(sha == SAVE_SHA256 and size == 4623, "save_pin",
                    {"sha256": sha, "bytes": size})
        evidence["save_decode"] = {"path_bytes": size, "sha256": sha, "entries": rows}

    evidence["checks_total"] = probe.checks
    evidence["failures"] = probe.failures
    evidence["verdict"] = "PASS" if not probe.failures else "FAIL"
    text = json.dumps(evidence, indent=1)
    if args.out:
        Path(args.out).write_text(text + "\n", encoding="utf-8")
    print("checks=%d failures=%d verdict=%s" % (probe.checks, len(probe.failures), evidence["verdict"]))
    print("model_records=" + json.dumps(model_save_rows))
    print("final_state=" + hex(draw["final_state"]))
    if probe.failures:
        for f in probe.failures[:10]:
            print("FAIL", json.dumps(f), file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
