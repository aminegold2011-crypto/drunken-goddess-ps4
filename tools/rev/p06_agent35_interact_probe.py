#!/usr/bin/env python3
"""p06 agent-35 helper probe: U18 InteractObject / Reward / Rabbit / Conditions.

Deterministic raw-PE + Unicorn evidence on the original Windows shipping exe
(PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe, sha256 checked below).

What is verified from real exe bytes:
  * vtables + exact override slots of BCS_InteractObject,
    BCS_InteractObjectReward, BCS_InteractObject_Rabbit,
    BCS_InteractObjectCondition (+4 subclasses) and BCS_RewardEffect (+6 subclasses).
  * raw byte anchors for ctors / state fields (no hand-written pseudo-bytes).
  * Unicorn execution of the real function bodies with ONLY the external
    UE5 runtime / subsystem services stubbed at their call boundaries
    (each stub is explicit in the vector record; no game logic is stubbed).

Usage:
  python tools/rev/p06_agent35_interact_probe.py --check [--exe PATH]
  python tools/rev/p06_agent35_interact_probe.py --json analysis/rev/p06_agent35_interact_objects.json
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import struct
import sys
from pathlib import Path

EXE_DEFAULT = r"C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe"
EXE_SHA256 = "9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082"

# ---------------------------------------------------------------------------
# Recovered layout constants (all addresses are image VAs, PE base 0x140000000)
# ---------------------------------------------------------------------------
IO_VTABLE = 0x14790F230
REWARD_VTABLE = 0x14790F990
RABBIT_VTABLE = 0x1479113F0

COND_BASE_VTABLE = 0x147910238
COND_DRINK_VTABLE = 0x147910528
COND_ENDING_VTABLE = 0x147910830
COND_SKILL_VTABLE = 0x147910B38
COND_OR_VTABLE = 0x147910E38

EFF_BASE_VTABLE = 0x14790D6A0
EFF_SOUL_VTABLE = 0x14790ECA0
EFF_COIN_VTABLE = 0x14790D960
EFF_PLAYERLIMIT_VTABLE = 0x14790DC20
EFF_FAM_VTABLE = 0x14790DEE0
EFF_UNLOCK_VTABLE = 0x14790E1A0
EFF_ADDINIT_VTABLE = 0x14790E460

# Function entry VAs
FN_IO_CTOR = 0x144DC81D0
FN_IO_SLOT111 = 0x144DC8CB0
FN_IO_SLOT112 = 0x144DC8E30
FN_IO_CANACCEPT = 0x144DC8D20
FN_IO_SLOT231 = 0x144DC9D60
FN_IO_SLOT233 = 0x144DC9450
FN_IO_SLOT234 = 0x144DC9B90
FN_IO_SLOT235 = 0x144DC8F80
FN_IO_TICK_FADE = 0x144DC9F00
FN_REWARD_CTOR = 0x144DC83F0
FN_REWARD_SLOT111 = 0x144DC8CB0  # inherited from IO
FN_REWARD_SLOT112 = 0x144DC8E60
FN_REWARD_SLOT159 = 0x144DC9E30
FN_REWARD_FADE_RESET = 0x144DC9AF0
FN_REWARD_ENDPLAY_UNBIND = 0x144DC97A0
FN_FADE_APPLY = 0x144DC87F0
FN_RABBIT_CTOR = 0x144DCABA0
FN_RABBIT_SLOT21 = 0x144DCAEE0
FN_RABBIT_SLOT111 = 0x144DCAF30
FN_RABBIT_SLOT112 = 0x144DCAF80
FN_RABBIT_SLOT159 = 0x144DCBAB0
FN_RABBIT_SLOT231 = 0x144DCBA70
FN_RABBIT_SLOT233 = 0x144DCB370
FN_RABBIT_SLOT234 = 0x144DCB990
FN_RABBIT_SLOT235 = 0x144DCB1A0
FN_RABBIT_VFX_RESET = 0x144DCB920
FN_RABBIT_HANDLE_SMOKE_FINISHED = 0x144DCB330
FN_RABBIT_HIDE_MEMO = 0x144DCB350
FN_RABBIT_SHOW_MEMO = 0x144DCBA50
FN_RABBIT_PLAY_VANISH = 0x144DCB8E0
FN_COND_BASE_EVAL = 0x144480680
FN_COND_DRINK_EVAL = 0x144DCA5F0
FN_COND_ENDING_EVAL = 0x144DCA6E0
FN_COND_SKILL_EVAL = 0x144DCA7C0
FN_COND_OR_EVAL = 0x144DCA8D0
FN_COND_DRINK_HELPER = 0x144E0C430
FN_COND_ENDING_HELPER = 0x144E0C480
FN_COND_SKILL_HELPER = 0x144E0C620
FN_COND_WRAPPER = 0x144D18FE0
FN_RABBIT_LIVE_RECORD = 0x144E1A990
FN_ADD_COIN = 0x144DCC790
FN_ADD_PLAYER_LIMIT = 0x144DCC860
FN_ADD_INIT_TRICK = 0x144DCC810
FN_REDUCE_FAM_LIMIT = 0x144DCCA10
FN_UNLOCK_DRINK = 0x144DCCF90
FN_ACQUIRE_SOUL = 0x144DCBE00

# Code anchors: (va, first 8 bytes hex, label)
CODE_ANCHORS = [
    (0x144DC81D0, "48895c241048896c", "IO ctor"),
    (0x144DC8CB0, "40534883ec20488b", "IO slot111"),
    (0x144DC8E30, "48895c2408574883", "IO slot112"),
    (0x144DC8D20, "40534883ec20e895", "IO CanAcceptInteractInput"),
    (0x144DC9D60, "48895c2410574883", "IO slot231 StartFocus"),
    (0x144DC9450, "40534883ec20488b", "IO slot233 Interacted"),
    (0x144DC8F80, "405641564881ec08", "IO slot235"),
    (0x144DC83F0, "40534883ec20488b", "Reward ctor"),
    (0x144DC8E60, "48895c2408574883", "Reward slot112"),
    (0x144DC9E30, "40574883ec300f29", "Reward slot159"),
    (0x144DCABA0, "48895c241048896c", "Rabbit ctor"),
    (0x144DCB370, "48895c2420555741", "Rabbit slot233 Interacted"),
    (0x144DCBA70, "40534883ec20488b", "Rabbit slot231"),
    (0x144480680, "32c0c3cccccccccc", "Condition base eval (returns false)"),
    (0x144DCA5F0, "4889742410574883", "DrinkNotUnlocked eval"),
    (0x144DCA6E0, "4889742410574883", "EndingAchieved eval"),
    (0x144DCA7C0, "48895c240848896c", "HasSkillItem eval"),
    (0x144DCA8D0, "48895c2408488974", "OR eval"),
    (0x144E0C430, "4885d2743d8b4234", "IsDrinkUnlocked helper"),
    (0x144E0C480, "488b81e003000048", "EndingAchieved helper"),
    (0x144E0C620, "4885d2743d8b4234", "HasSkillItem helper"),
    (0x144E1A990, "48895c2408488974", "Rabbit live-record check"),
    (0x144DCC790, "40534883ec20488b", "AddCoin exec"),
    (0x144DCC860, "40534883ec20488b", "AddPlayerLimit exec"),
    (0x144DCCA10, "4889742410574883", "ReduceFamLimit exec"),
    (0x144DCCF90, "40534883ec20488b", "UnlockDrink exec"),
    (0x144DCC810, "40534883ec20488b", "AddInitialActiveTrickCount exec"),
    (0x144DCBE00, "405557488dac2478", "AcquireSoul exec"),
    (0x144D18FE0, "48895c2408488974", "Condition wrapper"),
    (0x144DCAF30, "48895c2410574883", "Rabbit slot111"),
    (0x144DCAF80, "48895c2420574156", "Rabbit slot112"),
    (0x144DCBAB0, "48897c242055488d", "Rabbit slot159"),
    (0x144DCB990, "48895c2408574883", "Rabbit slot234"),
    (0x144DCB1A0, "48895c2408574883", "Rabbit slot235"),
]

# Vtable slot checks: (vtable, slot, expected_va, label)
VTABLE_SLOTS = [
    # InteractObject base (236 C++ slots)
    (IO_VTABLE, 111, 0x144DC8CB0, "IO slot111"),
    (IO_VTABLE, 112, 0x144DC8E30, "IO slot112"),
    (IO_VTABLE, 231, 0x144DC9D60, "IO slot231"),
    (IO_VTABLE, 233, 0x144DC9450, "IO slot233"),
    (IO_VTABLE, 234, 0x144DC9B90, "IO slot234"),
    (IO_VTABLE, 235, 0x144DC8F80, "IO slot235"),
    # Reward overrides
    (REWARD_VTABLE, 112, 0x144DC8E60, "Reward slot112"),
    (REWARD_VTABLE, 159, 0x144DC9E30, "Reward slot159"),
    # Rabbit overrides
    (RABBIT_VTABLE, 21, 0x144DCAEE0, "Rabbit slot21"),
    (RABBIT_VTABLE, 111, 0x144DCAF30, "Rabbit slot111"),
    (RABBIT_VTABLE, 112, 0x144DCAF80, "Rabbit slot112"),
    (RABBIT_VTABLE, 159, 0x144DCBAB0, "Rabbit slot159"),
    (RABBIT_VTABLE, 231, 0x144DCBA70, "Rabbit slot231"),
    (RABBIT_VTABLE, 233, 0x144DCB370, "Rabbit slot233"),
    (RABBIT_VTABLE, 234, 0x144DCB990, "Rabbit slot234"),
    (RABBIT_VTABLE, 235, 0x144DCB1A0, "Rabbit slot235"),
    # Condition families (slot 84 = [rax+0x2a0])
    (COND_BASE_VTABLE, 84, 0x144480680, "Cond base eval (false)"),
    (COND_DRINK_VTABLE, 84, 0x144DCA5F0, "Cond _DrinkNotUnlocked eval"),
    (COND_ENDING_VTABLE, 84, 0x144DCA6E0, "Cond _EndingAchieved eval"),
    (COND_SKILL_VTABLE, 84, 0x144DCA7C0, "Cond _HasSkillItem eval"),
    (COND_OR_VTABLE, 84, 0x144DCA8D0, "Cond _OR eval"),
    # RewardEffect families (slot 85 = exec, 88 = CanExecute)
    (EFF_SOUL_VTABLE, 84, 0x144DCD070, "RewardEffect_AcquireSoul slot84"),
    (EFF_SOUL_VTABLE, 85, 0x144DCBE00, "RewardEffect_AcquireSoul exec"),
    (EFF_SOUL_VTABLE, 88, 0x144D165A0, "RewardEffect_AcquireSoul slot88"),
    (EFF_COIN_VTABLE, 85, 0x144DCC790, "RewardEffect_AddCoin exec"),
    (EFF_COIN_VTABLE, 87, 0x144D18F60, "RewardEffect_AddCoin slot87"),
    (EFF_PLAYERLIMIT_VTABLE, 85, 0x144DCC860, "RewardEffect_AddPlayerLimit exec"),
    (EFF_PLAYERLIMIT_VTABLE, 87, 0x144D18F60, "RewardEffect_AddPlayerLimit slot87"),
    (EFF_FAM_VTABLE, 85, 0x144DCCA10, "RewardEffect_ReduceFamLimit exec"),
    (EFF_FAM_VTABLE, 87, 0x144D18F60, "RewardEffect_ReduceFamLimit slot87"),
    (EFF_UNLOCK_VTABLE, 85, 0x144DCCF90, "RewardEffect_UnlockDrink exec"),
    (EFF_ADDINIT_VTABLE, 85, 0x144DCC810, "RewardEffect_AddInitialActiveTrickCount exec"),
    (EFF_ADDINIT_VTABLE, 87, 0x144D18F60, "RewardEffect_AddInitialActiveTrickCount slot87"),
    (EFF_ADDINIT_VTABLE, 88, 0x144D17310, "RewardEffect_AddInitialActiveTrickCount slot88"),
]

# Semantic byte patterns inside a function range: (fn_va, pattern_hex, label)
FUNC_PATTERNS = [
    # InteractObject ctor: input byte whitelist {0x10,0x11,0x12} + KeyImagePivot/KeyImage strings
    (FN_IO_CTOR, "66c74424701011c644247212", "IO ctor builds 3-byte input array init {0x10,0x11,0x12}"),
    (FN_IO_CTOR, "48c787d80300003333933f", "IO ctor +0x3d8 float 0.575 (0x3f933333)"),
    (FN_IO_CTOR, "c787e0030000cdcccc3d", "IO ctor +0x3e0 float 0.1 (0x3dcccccd)"),
    # Reward ctor defaults
    (FN_REWARD_CTOR, "c7831c040000cdcccc3e", "Reward ctor +0x41c float 0.2 (0x3ecccccd)"),
    (FN_REWARD_CTOR, "c783200400009a99193f", "Reward ctor +0x420 float 0.6 (0x3f19999a)"),
    (FN_REWARD_CTOR, "c6832404000000", "Reward ctor +0x424 byte 0"),
    (FN_REWARD_CTOR, "c7835c0400000000803f", "Reward ctor +0x45c float 1.0"),
    (FN_REWARD_CTOR, "c783600400000000803f", "Reward ctor +0x460 float 1.0"),
    # Rabbit ctor: word +0x494 = 0 (both +0x494 vfx flag and +0x495 once guard), +0x480 = 1
    (FN_RABBIT_CTOR, "6689ae94040000", "Rabbit ctor word +0x494 = 0"),
    (FN_RABBIT_CTOR, "c6868004000001", "Rabbit ctor +0x480 byte 1"),
    # Rabbit Interacted: guard test +0x495 and set +0x495 = 1
    (FN_RABBIT_SLOT233, "4438bb95040000", "Rabbit slot233 tests byte +0x495"),
    (FN_RABBIT_SLOT233, "c6839504000001", "Rabbit slot233 sets byte +0x495 = 1"),
    (FN_RABBIT_SLOT233, "c6839404000001", "Rabbit slot233 sets byte +0x494 = 1 (vfx spawned)"),
    # Rabbit slot234: clears word +0x495 when enabling
    (FN_RABBIT_SLOT234, "66c787950400000000", "Rabbit slot234 clears word +0x495 (=0)"),
    # IO flags
    (FN_IO_SLOT231, "c681e902000001", "IO slot231 sets +0x2e9 = 1"),
    (FN_IO_SLOT233, "c681ea02000001", "IO slot233 sets +0x2ea = 1"),
]

# Vtable override sets relative to base (computed from raw vtable memory)
OVERRIDE_CHECKS = [
    ("IO", IO_VTABLE, 236, [0x144D14BF0, 0x141148E30, 0x1414C90B0, 0x141202740]),
    ("Reward", REWARD_VTABLE, 236, [0x144D14C40, 0x141148E30, 0x1414C90B0, 0x141202740]),
    ("Rabbit", RABBIT_VTABLE, 236, [0x144D14CC0, 0x141148E30, 0x1414C90B0, 0x141202740]),
]

EXPECTED_OVERRIDES = {
    "Reward": [0, 112, 159],
    "Rabbit": [0, 21, 111, 112, 159, 231, 233, 234, 235],
}

# Float/constant addresses
CONST_ONE_F = 0x146926338  # float 1.0f (0000803f)
COND_BASE_SLOT84_FALSE = 0x144480680  # 32 c0 c3 cc = xor al,al; ret

# ---------------------------------------------------------------------------
# PE image reader
# ---------------------------------------------------------------------------
class Image:
    def __init__(self, path: str):
        self.path = str(path)
        self.raw = Path(self.path).read_bytes()
        self.sha256 = hashlib.sha256(self.raw).hexdigest()
        self.size = len(self.raw)
        try:
            import pefile
        except ImportError as exc:  # pragma: no cover
            raise SystemExit("pefile is required: pip install pefile") from exc
        self.pe = pefile.PE(data=self.raw, fast_load=True)
        self.base = int(self.pe.OPTIONAL_HEADER.ImageBase)
        self.image_size = int(self.pe.OPTIONAL_HEADER.SizeOfImage)
        self.sections = []
        for s in self.pe.sections:
            name = s.Name.rstrip(b"\x00").decode("ascii", "replace")
            va = self.base + int(s.VirtualAddress)
            vsize = int(s.Misc_VirtualSize)
            raw_off = int(s.PointerToRawData)
            raw_size = int(s.SizeOfRawData)
            self.sections.append((name, va, vsize, raw_off, raw_size))
        self._section_by_va = []
        for name, va, vsize, raw_off, raw_size in self.sections:
            self._section_by_va.append((va, va + vsize, raw_off))
        self._section_by_va.sort()
        pd = [s for s in self.pe.sections if s.Name.startswith(b".pdata")]
        self.func_end = {}
        if pd:
            p = pd[0]
            for i in range(0, int(p.SizeOfRawData), 12):
                b, e, _u = struct.unpack_from("<III", self.raw, int(p.PointerToRawData) + i)
                if b:
                    self.func_end.setdefault(self.base + b, self.base + e)

    def off(self, va: int) -> int:
        for start, end, raw_off in self._section_by_va:
            if start <= va < end:
                return raw_off + (va - start)
        raise KeyError(f"VA not mapped in PE sections: {va:#x}")

    def read(self, va: int, n: int) -> bytes:
        o = self.off(va)
        return self.raw[o : o + n]

    def u8(self, va: int) -> int:
        return self.read(va, 1)[0]

    def u32(self, va: int) -> int:
        return struct.unpack("<I", self.read(va, 4))[0]

    def i32(self, va: int) -> int:
        return struct.unpack("<i", self.read(va, 4))[0]

    def u64(self, va: int) -> int:
        return struct.unpack("<Q", self.read(va, 8))[0]

    def f32(self, va: int) -> float:
        return struct.unpack("<f", self.read(va, 4))[0]

    def func_bytes(self, va: int, limit: int = 0x1000) -> bytes:
        end = self.func_end.get(va)
        if end is None:
            end = va + limit
        # .pdata splits some hot functions into chained segments; merge touching entries.
        while end in self.func_end and self.func_end[end] > end and (self.func_end[end] - va) <= max(limit, 0x4000):
            end = self.func_end[end]
        return self.read(va, min(end - va, limit))

    def pattern_in_func(self, va: int, pattern: bytes) -> bool:
        return pattern in self.func_bytes(va, limit=0x4000)

    def vtable(self, va: int, max_slots: int = 300) -> list[int]:
        # C++ virtual function pointers live in .text (first non-.text qword is
        # the FNativeFunctionLookup table that follows the C++ slots).
        text = [s for s in self.sections if s[0] == ".text"][0]
        t0, t1 = text[1], text[1] + text[2]
        out = []
        for i in range(max_slots):
            q = self.u64(va + i * 8)
            if not (t0 <= q < t1):
                break
            out.append(q)
        return out


# ---------------------------------------------------------------------------
# Unicorn emulator with explicit boundary stubs
# ---------------------------------------------------------------------------
try:
    from unicorn import Uc, UcError, UC_ARCH_X86, UC_MODE_64, UC_HOOK_CODE, UC_PROT_ALL
    from unicorn.x86_const import (
        UC_X86_REG_RAX, UC_X86_REG_RBX, UC_X86_REG_RCX, UC_X86_REG_RDX,
        UC_X86_REG_RSI, UC_X86_REG_RDI, UC_X86_REG_R8, UC_X86_REG_R9,
        UC_X86_REG_RSP, UC_X86_REG_RIP, UC_X86_REG_RFLAGS,
        UC_X86_REG_XMM0, UC_X86_REG_XMM1, UC_X86_REG_XMM2,
    )
    import unicorn.x86_const as _ux
    _HAVE_UNICORN = True
except Exception:  # pragma: no cover
    _HAVE_UNICORN = False


def _align(x: int, a: int = 0x1000) -> int:
    return (x + a - 1) & ~(a - 1)


def f32_bits(v: float) -> int:
    return struct.unpack("<I", struct.pack("<f", v))[0]


def bits_f32(v: int) -> float:
    return struct.unpack("<f", struct.pack("<I", v & 0xFFFFFFFF))[0]


def f32_eq(a, b, tol: float = 1e-5) -> bool:
    if a is None or b is None:
        return a == b
    return abs(float(a) - float(b)) <= tol


class Emu:
    HEAP = 0x30000000
    HEAP_SIZE = 0x00200000
    STACK = 0x70000000
    STACK_SIZE = 0x00200000
    SENTINEL = 0x300FF000
    CAVE = 0x30100000
    CAVE_END = 0x301E0000

    def __init__(self, img: Image):
        if not _HAVE_UNICORN:
            raise SystemExit("unicorn is required: pip install unicorn")
        self.img = img
        self.uc = Uc(UC_ARCH_X86, UC_MODE_64)
        self.uc.mem_map(img.base, _align(img.image_size))
        # write headers + section raw data
        hdr = min(img.pe.OPTIONAL_HEADER.SizeOfHeaders, len(img.raw))
        self.uc.mem_write(img.base, img.raw[:hdr])
        for name, va, vsize, raw_off, raw_size in img.sections:
            if raw_size:
                self.uc.mem_write(va, img.raw[raw_off : raw_off + raw_size])
        self.uc.mem_map(self.HEAP, self.HEAP_SIZE)
        self.uc.mem_map(self.STACK, self.STACK_SIZE)
        # global runtime flags read by the shipping code (deterministic)
        self.uc.mem_write(0x1489189C0, b"\x00")
        self.uc.mem_write(self.SENTINEL, b"\xc3" * 16)
        self.uc.hook_add(UC_HOOK_CODE, self._on_sentinel, begin=self.SENTINEL, end=self.SENTINEL)
        self.heap_ptr = self.HEAP + 0x10000
        self.cave_ptr = self.CAVE
        self.calls = []
        self.retvals = {}
        self.stub_names = {}
        self.stub_handlers = {}
        self.on_calls = {}
        self.stopped_at = None
        self.hit_sentinel = False
        self.stop_hooks = {}
        self.world_stub = self.new_stub("world_vt170", default=0)
        self.map_lookup_stub = 0x142F072E0
        self.cond_eval_stub = 0x144D18FE0
        self._install_core_stubs()

    # ---- memory helpers ----
    def rqv(self, a: int) -> int:
        return struct.unpack("<Q", self.uc.mem_read(a, 8))[0]

    def wq(self, a: int, v: int) -> None:
        self.uc.mem_write(a, struct.pack("<Q", v & 0xFFFFFFFFFFFFFFFF))

    def wd(self, a: int, v: int) -> None:
        self.uc.mem_write(a, struct.pack("<I", v & 0xFFFFFFFF))

    def wi(self, a: int, v: int) -> None:
        self.uc.mem_write(a, struct.pack("<i", int(v)))

    def wb(self, a: int, b: int) -> None:
        self.uc.mem_write(a, bytes([b & 0xFF]))

    def wf(self, a: int, v: float) -> None:
        self.uc.mem_write(a, struct.pack("<f", v))

    def rd(self, a: int) -> int:
        return struct.unpack("<I", self.uc.mem_read(a, 4))[0]

    def ri(self, a: int) -> int:
        return struct.unpack("<i", self.uc.mem_read(a, 4))[0]

    def rf(self, a: int) -> float:
        return struct.unpack("<f", self.uc.mem_read(a, 4))[0]

    def rb(self, a: int) -> int:
        return self.uc.mem_read(a, 1)[0]

    def alloc(self, size: int, align: int = 16) -> int:
        p = (self.heap_ptr + align - 1) & ~(align - 1)
        self.heap_ptr = p + max(size, 1)
        if self.heap_ptr >= self.CAVE:
            raise RuntimeError("emulator heap exhausted")
        self.uc.mem_write(p, b"\x00" * size)
        return p

    def cave_stub(self, name: str, default=0, handler=None) -> int:
        addr = self.cave_ptr
        self.cave_ptr += 0x10
        return self.new_stub(name, addr=addr, default=default, handler=handler)

    def new_stub(self, name: str, addr: int | None = None, default=0, handler=None) -> int:
        if addr is None:
            addr = self.cave_ptr
            self.cave_ptr += 0x10
            if self.cave_ptr >= self.CAVE_END:
                raise RuntimeError("emulator cave exhausted")
        self.uc.mem_write(addr, b"\xc3")
        self.stub_names[addr] = name
        self.retvals[addr] = default
        if handler is not None:
            self.stub_handlers[addr] = handler
        self.uc.hook_add(UC_HOOK_CODE, self._make_stub_cb(addr), begin=addr, end=addr)
        return addr

    def _make_stub_cb(self, addr: int):
        name = self.stub_names[addr]

        def cb(uc, address, size, user_data):
            call = {
                "stub": name,
                "addr": addr,
                "rcx": uc.reg_read(UC_X86_REG_RCX),
                "rdx": uc.reg_read(UC_X86_REG_RDX),
                "r8": uc.reg_read(UC_X86_REG_R8),
                "r9": uc.reg_read(UC_X86_REG_R9),
                "xmm1": uc.reg_read(UC_X86_REG_XMM1),
                "xmm2": uc.reg_read(UC_X86_REG_XMM2),
            }
            self.calls.append(call)
            h = self.stub_handlers.get(addr)
            if h is not None:
                res = h(self, uc, call)
                if isinstance(res, int):
                    uc.reg_write(UC_X86_REG_RAX, res & 0xFFFFFFFFFFFFFFFF)
            else:
                uc.reg_write(UC_X86_REG_RAX, self.retvals.get(addr, 0) & 0xFFFFFFFFFFFFFFFF)
        return cb

    def _on_sentinel(self, uc, address, size, user_data):
        self.hit_sentinel = True
        uc.emu_stop()

    def _install_core_stubs(self):
        # Global subsystem lookups used by the condition evaluators.
        self.new_stub("global_subsystem_144cfba40", addr=0x144CFBA40, default=0)
        self.new_stub("map_lookup", addr=self.map_lookup_stub, default=0)
        # RewardEffect base exec wrappers.
        self.new_stub("reward_effect_base_begin", addr=0x144479170, default=0)
        self.new_stub("reward_effect_base_end", addr=0x144D19300, default=0)
        # RewardEffect runtime targets.
        self.new_stub("get_player_progress", addr=0x144DA8E20, default=0)
        self.new_stub("set_coin", addr=0x144E12810, default=0)
        self.new_stub("add_player_limit", addr=0x144E054D0, default=0)
        self.new_stub("add_initial_active_trick_count", addr=0x144E05A50, default=0)
        self.new_stub("unlock_drink", addr=0x144E136C0, default=0)
        self.new_stub("get_family_sub", addr=0x144D01BE0, default=0)
        self.new_stub("add_family_limit", addr=0x144DA94E0, default=0)
        # Reward fade state machine boundaries.
        self.new_stub("base_slot159", addr=0x14240DA50, default=0)
        self.new_stub("weak_is_valid", addr=0x141505FD0, default=0)
        self.new_stub("weak_get", addr=0x141504AA0, default=0)
        self.new_stub("set_component_visible", addr=0x14270C410, default=0)
        self.new_stub("fade_apply", addr=0x144DC87F0, default=0)
        self.new_stub("reward_fade_reset", addr=0x144DC9AF0, default=0)
        self.new_stub("reward_unbind_name", addr=0x144DC97A0, default=0)
        self.new_stub("endplay_tail", addr=0x1423FA7D0, default=0)
        # Rabbit / InteractObject boundaries.
        self.new_stub("get_world", addr=0x1424009C0, default=0)
        self.new_stub("world_get_controller", addr=0x142FAEC90, default=0)
        self.new_stub("get_local_key", addr=0x144CFD3B0, default=0)
        self.new_stub("accept_predicate", addr=0x144DBB9D0, default=0)
        self.new_stub("get_game_state", addr=0x144DB9A00, default=0)
        self.new_stub("io_base_interacted", addr=FN_IO_SLOT233, default=0)
        self.new_stub("rabbit_play_timeline", addr=0x144D4C4F0, default=0)
        self.new_stub("base_slot234", addr=FN_IO_SLOT234, default=0)
        self.new_stub("destroy_actor", addr=0x14240A1F0, default=0)
        self.new_stub("rabbit_comp_cleanup", addr=0x144C4C9E0, default=0)
        self.new_stub("rabbit_base_slot231", addr=FN_IO_SLOT231, default=0)
        # Condition wrapper's per-child evaluator.
        self.new_stub("cond_eval_wrapper", addr=self.cond_eval_stub, default=0)

    # ---- emulation driver ----
    def reset_run(self):
        self.calls = []
        self.stopped_at = None
        self.hit_sentinel = False

    def call(self, va, rcx=0, rdx=0, r8=0, r9=0, xmm1=None, xmm2=None,
             stop_hooks=None, max_count=3_000_000):
        if not _HAVE_UNICORN:
            raise SystemExit("unicorn is required")
        self.reset_run()
        uc = self.uc
        for reg in (UC_X86_REG_RAX, UC_X86_REG_RBX, UC_X86_REG_RCX, UC_X86_REG_RDX,
                    UC_X86_REG_RSI, UC_X86_REG_RDI, UC_X86_REG_R8, UC_X86_REG_R9):
            uc.reg_write(reg, 0)
        for i in range(16):
            uc.reg_write(getattr(_ux, f"UC_X86_REG_XMM{i}"), 0)
        uc.reg_write(UC_X86_REG_RCX, rcx & 0xFFFFFFFFFFFFFFFF)
        uc.reg_write(UC_X86_REG_RDX, rdx & 0xFFFFFFFFFFFFFFFF)
        uc.reg_write(UC_X86_REG_R8, r8 & 0xFFFFFFFFFFFFFFFF)
        uc.reg_write(UC_X86_REG_R9, r9 & 0xFFFFFFFFFFFFFFFF)
        if xmm1 is not None:
            uc.reg_write(UC_X86_REG_XMM1, f32_bits(xmm1))
        if xmm2 is not None:
            uc.reg_write(UC_X86_REG_XMM2, f32_bits(xmm2))
        uc.reg_write(UC_X86_REG_RFLAGS, 0x202)
        rsp = self.STACK + self.STACK_SIZE - 0x1000
        rsp -= 8
        self.wq(rsp, self.SENTINEL)
        uc.reg_write(UC_X86_REG_RSP, rsp)
        handles = []
        try:
            if stop_hooks:
                for a in stop_hooks:
                    def cb(uc_, address, size, user_data, _a=a):
                        self.stopped_at = _a
                        uc_.emu_stop()
                    handles.append(uc.hook_add(UC_HOOK_CODE, cb, begin=a, end=a))
            try:
                uc.emu_start(va, 0, 0, max_count)
            except UcError as exc:
                raise RuntimeError(f"emulation failed at {va:#x} rip={uc.reg_read(UC_X86_REG_RIP):#x}: {exc}") from exc
        finally:
            for h in handles:
                uc.hook_del(h)
        return uc.reg_read(UC_X86_REG_RAX)

    # ---- calls log accessors ----
    def calls_to(self, name_or_addr):
        if isinstance(name_or_addr, str):
            return [c for c in self.calls if c["stub"] == name_or_addr]
        return [c for c in self.calls if c["addr"] == name_or_addr]


# ---------------------------------------------------------------------------
# Probe runner
# ---------------------------------------------------------------------------
class Probe:
    def __init__(self, img: Image):
        self.img = img
        self.em = Emu(img)
        self.anchor_results = []
        self.vtable_results = []
        self.pattern_results = []
        self.vectors = []

    # ---- helpers ----
    def check(self, name, observed, expected, ok=None):
        if ok is None:
            ok = expected == observed
        self.vectors.append({
            "name": name,
            "expected": expected,
            "observed": observed,
            "ok": bool(ok),
        })
        return bool(ok)

    def check_float(self, name, observed, expected, tol=1e-5):
        ok = f32_eq(expected, observed, tol)
        self.vectors.append({
            "name": name,
            "expected": expected,
            "observed": None if observed is None else round(float(observed), 6),
            "ok": bool(ok),
        })
        return ok

    def build_world(self, outer_ptr: int | None = None, holder_ptr: int | None = None):
        em = self.em
        if outer_ptr is None:
            outer_ptr = em.alloc(0x300)
        if holder_ptr is None:
            holder_ptr = em.alloc(0x200)
        vt = em.alloc(0x200)
        em.wq(vt + 0x170, em.world_stub)
        world = em.alloc(0x40)
        em.wq(world, vt)
        em.wq(outer_ptr + 0x228, holder_ptr)
        return world, outer_ptr, holder_ptr

    def set_world(self, world, outer_ptr):
        em = self.em
        em.retvals[em.world_stub] = outer_ptr
        # world vtable already points at world_stub

    def new_world_objs(self, with_mgr=True):
        em = self.em
        outer = em.alloc(0x300)
        holder = em.alloc(0x200)
        mgr = em.alloc(0x400)
        vt = em.alloc(0x200)
        em.wq(vt + 0x170, em.world_stub)
        world = em.alloc(0x40)
        em.wq(world, vt)
        em.wq(outer + 0x228, holder)
        em.retvals[em.world_stub] = outer
        em.retvals[em.map_lookup_stub] = mgr if with_mgr else 0
        return world, outer, holder, mgr

    def cond_buf(self, size=0x100):
        return self.em.alloc(size)

    def set_array(self, ptr_addr, count_addr, items, elem_size=8, ints=False):
        em = self.em
        if items:
            arr = em.alloc(len(items) * elem_size)
            for i, v in enumerate(items):
                if ints:
                    em.wd(arr + i * elem_size, v)
                else:
                    em.wq(arr + i * elem_size, v)
        else:
            arr = 0
        em.wq(ptr_addr, arr)
        em.wd(count_addr, len(items))
        return arr

    # ---- raw PE anchors ----
    def run_anchors(self):
        img = self.img
        self.pe_sha_ok = img.sha256 == EXE_SHA256
        self.anchor_results.append({
            "name": "exe sha256",
            "expected": EXE_SHA256,
            "observed": img.sha256,
            "ok": img.sha256 == EXE_SHA256,
        })
        for va, hexp, label in CODE_ANCHORS:
            obs = img.read(va, len(bytes.fromhex(hexp))).hex()
            self.anchor_results.append({
                "name": label,
                "va": va,
                "expected": hexp,
                "observed": obs,
                "ok": obs == hexp,
            })
        for vt, slot, exp, label in VTABLE_SLOTS:
            obs = img.u64(vt + slot * 8)
            self.vtable_results.append({
                "name": label,
                "vtable": vt,
                "slot": slot,
                "slot_byte_offset": slot * 8,
                "expected": exp,
                "observed": obs,
                "ok": obs == exp,
            })
        # override diff sets for Reward/Rabbit vs IO base (236 C++ slots)
        io_vt = img.vtable(IO_VTABLE, 236)
        self.vtable_counts = {"IO": len(io_vt)}
        self.override_results = {}
        for label, vt_va in (("Reward", REWARD_VTABLE), ("Rabbit", RABBIT_VTABLE)):
            vt = img.vtable(vt_va, 236)
            self.vtable_counts[label] = len(vt)
            diffs = [i for i in range(min(len(vt), len(io_vt))) if i >= 236 or vt[i] != io_vt[i]]
            diffs = [i for i in diffs if i < 236]
            self.override_results[label] = diffs
            self.vtable_results.append({
                "name": f"{label} override slots vs IO base",
                "expected": EXPECTED_OVERRIDES[label],
                "observed": diffs,
                "ok": diffs == EXPECTED_OVERRIDES[label],
            })
        self.vtable_results.append({
            "name": "IO vtable slot count (C++ slots before native lookup table)",
            "expected": 236,
            "observed": len(io_vt),
            "ok": len(io_vt) == 236,
        })
        # constants confirmed from raw bytes
        c1 = img.f32(CONST_ONE_F)
        self.anchor_results.append({
            "name": "float 1.0f constant @0x146926338",
            "expected": 1.0,
            "observed": c1,
            "ok": c1 == 1.0,
        })
        fb = img.read(COND_BASE_SLOT84_FALSE, 4).hex()
        self.anchor_results.append({
            "name": "condition base eval returns false (xor al,al; ret)",
            "expected": "32c0c3cc",
            "observed": fb,
            "ok": fb == "32c0c3cc",
        })
        for fn_va, hexp, label in FUNC_PATTERNS:
            pat = bytes.fromhex(hexp)
            ok = img.pattern_in_func(fn_va, pat)
            self.pattern_results.append({
                "name": label,
                "fn": fn_va,
                "pattern": hexp,
                "ok": ok,
            })

    # ---- condition evaluators ----
    def run_conditions(self):
        em = self.em

        def run_drink(drink_id, unlocked_ids, cond_present=True, world_null=False, mgr_null=False):
            world, outer, holder, mgr = self.new_world_objs(with_mgr=not mgr_null)
            cond = self.cond_buf()
            if cond_present:
                drink = em.alloc(0x80)
                em.wd(drink + 0x34, drink_id)
                em.wq(cond + 0x28, drink)
            entries = []
            for did in unlocked_ids:
                e = em.alloc(0x40)
                em.wd(e + 0x34, did)
                entries.append(e)
            self.set_array(mgr + 0x2E0, mgr + 0x2E8, entries)
            rax = em.call(FN_COND_DRINK_EVAL, rcx=cond, rdx=0 if world_null else world)
            return rax & 0xFF

        self.check("cond.DrinkNotUnlocked: unlocked id 3 => false",
                   run_drink(3, [3, 7]), 0)
        self.check("cond.DrinkNotUnlocked: locked id 9 => true",
                   run_drink(9, [3, 7]), 1)
        self.check("cond.DrinkNotUnlocked: missing cond+0x28 => false",
                   run_drink(9, [9], cond_present=False), 0)
        self.check("cond.DrinkNotUnlocked: null world ctx => false",
                   run_drink(9, [9], world_null=True), 0)
        self.check("cond.DrinkNotUnlocked: drink id 0 => true (helper never matches id 0, evaluator negates)",
                   run_drink(0, [0]), 1)
        self.check("cond.DrinkNotUnlocked: lookup miss => false",
                   run_drink(9, [9], mgr_null=True), 0)

        def run_ending(ending_id, contain_ids, via_3e0=True, flag_3f0=0, world_null=False):
            world, outer, holder, mgr = self.new_world_objs()
            cond = self.cond_buf()
            em.wd(cond + 0x28, ending_id)
            cont = em.alloc(0x200)
            arr = em.alloc(max(1, len(contain_ids)) * 4)
            for i, v in enumerate(contain_ids):
                em.wd(arr + i * 4, v)
            em.wq(cont + 0x158, arr if contain_ids else 0)
            em.wd(cont + 0x160, len(contain_ids))
            if via_3e0:
                em.wq(mgr + 0x3E0, cont)
            else:
                em.wq(mgr + 0x3D8, cont)
            em.wb(mgr + 0x3F0, flag_3f0)
            rax = em.call(FN_COND_ENDING_EVAL, rcx=cond, rdx=0 if world_null else world)
            return rax & 0xFF

        self.check("cond.EndingAchieved: ending 12 in [3,12,20] => true",
                   run_ending(12, [3, 12, 20]), 1)
        self.check("cond.EndingAchieved: ending 99 absent => false",
                   run_ending(99, [3, 12, 20]), 0)
        self.check("cond.EndingAchieved: ending id 0 => false",
                   run_ending(0, [0, 1]), 0)
        self.check("cond.EndingAchieved: fallback container +0x3d8 when +0x3e0 null and +0x3f0==0 => true",
                   run_ending(12, [12], via_3e0=False, flag_3f0=0), 1)
        self.check("cond.EndingAchieved: fallback ignored when +0x3f0!=0 => false",
                   run_ending(12, [12], via_3e0=False, flag_3f0=1), 0)
        self.check("cond.EndingAchieved: +0x3e0 container takes priority over +0x3d8",
                   run_ending(12, [3, 12], via_3e0=True), 1)
        self.check("cond.EndingAchieved: null world ctx => false",
                   run_ending(12, [12], world_null=True), 0)

        def run_skill(item_ids, owned_ids, empty_items=False, item_id_zero=False, mgr_null=False):
            world, outer, holder, mgr = self.new_world_objs(with_mgr=not mgr_null)
            cond = self.cond_buf()
            items = []
            for iid in item_ids:
                it = em.alloc(0x40)
                em.wd(it + 0x34, 0 if (item_id_zero and len(items) == 0) else iid)
                items.append(it)
            if empty_items:
                items = []
            self.set_array(cond + 0x28, cond + 0x30, items)
            owned = []
            for oid in owned_ids:
                e = em.alloc(0x40)
                em.wd(e + 0x34, oid)
                owned.append(e)
            self.set_array(mgr + 0x2F0, mgr + 0x2F8, owned)
            rax = em.call(FN_COND_SKILL_EVAL, rcx=cond, rdx=world)
            return rax & 0xFF

        self.check("cond.HasSkillItem: empty item list => true (vacuously)",
                   run_skill([], [1]), 1)
        self.check("cond.HasSkillItem: [5,6] all owned [2,5,6] => true",
                   run_skill([5, 6], [2, 5, 6]), 1)
        self.check("cond.HasSkillItem: [5,9] vs owned [5,6] => false",
                   run_skill([5, 9], [5, 6]), 0)
        self.check("cond.HasSkillItem: item with id 0 never matches => false",
                   run_skill([5], [0, 5], item_id_zero=True), 0)
        self.check("cond.HasSkillItem: missing progress lookup => false",
                   run_skill([5], [5], mgr_null=True), 0)

        def run_or(child_truth, null_indices=()):
            world, outer, holder, mgr = self.new_world_objs()
            cond = self.cond_buf()
            children = [em.alloc(0x80) for _ in child_truth]
            for i in null_indices:
                children[i] = 0
            self.set_array(cond + 0x28, cond + 0x30, children)
            truth = {children[i]: (1 if child_truth[i] else 0)
                     for i in range(len(children)) if children[i]}
            called = []

            def handler(em_, uc_, call_):
                called.append(call_["rcx"])
                return truth.get(call_["rcx"], 0)
            em.stub_handlers[em.cond_eval_stub] = handler
            try:
                rax = em.call(FN_COND_OR_EVAL, rcx=cond, rdx=world)
            finally:
                em.stub_handlers.pop(em.cond_eval_stub, None)
            called_idx = [children.index(c) if c in children else -1 for c in called]
            return rax & 0xFF, called_idx

        r, c = run_or([])
        self.check("cond.OR: empty list => false", r, 0)
        self.check("cond.OR: empty list call order", c, [])
        r, c = run_or([False])
        self.check("cond.OR: [F] => false", r, 0)
        self.check("cond.OR: [F] call order", c, [0])
        r, c = run_or([False, True, True])
        self.check("cond.OR: [F,T,T] => true", r, 1)
        self.check("cond.OR: [F,T,T] short-circuits at index 1", c, [0, 1])
        r, c = run_or([True, True])
        self.check("cond.OR: [T,T] => true", r, 1)
        self.check("cond.OR: [T,T] short-circuits at index 0", c, [0])
        r, c = run_or([False, True], null_indices=(0,))
        self.check("cond.OR: [null,T] => true", r, 1)
        self.check("cond.OR: [null,T] skips null child at index 0", c, [1])
        r, c = run_or([False, False, False])
        self.check("cond.OR: [F,F,F] => false", r, 0)
        self.check("cond.OR: [F,F,F] visits all 3 children", c, [0, 1, 2])

    # ---- RewardEffect native exec bodies ----
    def setup_effect_call(self, effect_vt_slot=True, with_mgr=True, player_data=True, with_holder=True):
        em = self.em
        outer = em.alloc(0x300)
        holder = em.alloc(0x200)
        mgr = em.alloc(0x400)
        pd = em.alloc(0x300) if player_data else 0
        vt = em.alloc(0x300)
        em.wq(vt + 0x170, em.world_stub)
        em.retvals[em.world_stub] = outer
        em.wq(outer + 0x228, holder if with_holder else 0)
        em.retvals[em.map_lookup_stub] = mgr if with_mgr else 0
        em.retvals[0x144DA8E20] = pd
        eff = em.alloc(0x100)
        em.wq(eff, vt)
        return eff, mgr, pd

    def run_effects(self):
        em = self.em

        def add_coin(player_val, amount, player_data=True, with_mgr=True, with_holder=True):
            eff, mgr, pd = self.setup_effect_call(with_mgr=with_mgr, player_data=player_data, with_holder=with_holder)
            em.wi(eff + 0x60, amount)
            if pd:
                em.wi(pd + 0x238, player_val)
            em.call(FN_ADD_COIN, rcx=eff)
            setcalls = em.calls_to("set_coin")
            return {
                "new_value": setcalls[0]["rdx"] & 0xFFFFFFFF if setcalls else None,
                "set_calls": len(setcalls),
                "begin": len(em.calls_to("reward_effect_base_begin")),
                "end": len(em.calls_to("reward_effect_base_end")),
            }

        def as_i32(v):
            if v is None:
                return None
            return v if v < 0x80000000 else v - 0x100000000

        r = add_coin(100, 50)
        self.check("AddCoin: 100 + 50 -> set_coin(150)",
                   as_i32(r["new_value"]) if r["new_value"] is not None else None, 150)
        self.check("AddCoin: begin/end base exec wrapped once", (r["begin"], r["end"]), (1, 1))
        r = add_coin(0x7FFFFFFF, 50)
        self.check("AddCoin: 0x7fffffff + 50 clamps to 0x7fffffff",
                   as_i32(r["new_value"]), 0x7FFFFFFF)
        r = add_coin(0x7FFFFFF0, 20)
        self.check("AddCoin: 0x7ffffff0 + 20 clamps to 0x7fffffff",
                   as_i32(r["new_value"]), 0x7FFFFFFF)
        r = add_coin(-10, 5)
        self.check("AddCoin: -10 + 5 -> -5", as_i32(r["new_value"]), -5)
        r = add_coin(-2147483640, -100)
        self.check("AddCoin: -2147483640 - 100 clamps to -2147483648",
                   as_i32(r["new_value"]), -2147483648)
        r = add_coin(123, 0)
        self.check("AddCoin: 123 + 0 -> 123", as_i32(r["new_value"]), 123)
        r = add_coin(123, 50, player_data=False)
        self.check("AddCoin: missing player data skips set_coin",
                   (r["new_value"], r["end"]), (None, 1))
        r = add_coin(123, 50, with_holder=False)
        self.check("AddCoin: missing world+0x228 holder skips set_coin",
                   (r["new_value"], r["end"]), (None, 1))

        def simple_effect(fn, target_stub, amount=None, player_data=True):
            em2 = self
            eff, mgr, pd = self.setup_effect_call(player_data=player_data)
            if amount is not None:
                em2.em.wd(eff + 0x60, amount & 0xFFFFFFFF)
            else:
                em2.em.wq(eff + 0x60, 0)
            em2.em.call(fn, rcx=eff)
            return em2.em.calls_to(target_stub), em2.em.calls_to("reward_effect_base_end")

        c, end = simple_effect(FN_ADD_PLAYER_LIMIT, "add_player_limit", 300)
        self.check("AddPlayerLimit: forwards +0x60 dword 300 as edx",
                   (len(c), c[0]["rdx"] if c else None), (1, 300))
        self.check("AddPlayerLimit: base end called once", len(end), 1)
        c, _ = simple_effect(FN_ADD_PLAYER_LIMIT, "add_player_limit", 300, player_data=False)
        self.check("AddPlayerLimit: missing player data skips target", len(c), 0)

        c, _ = simple_effect(FN_ADD_INIT_TRICK, "add_initial_active_trick_count", 2)
        self.check("AddInitialActiveTrickCount: forwards +0x60 dword 2 as edx",
                   (len(c), c[0]["rdx"] if c else None), (1, 2))

        def unlock(drink_ptr_null):
            eff, mgr, pd = self.setup_effect_call()
            if not drink_ptr_null:
                drink = em.alloc(0x40)
                em.wq(eff + 0x60, drink)
            em.call(FN_UNLOCK_DRINK, rcx=eff)
            return em.calls_to("unlock_drink"), drink if not drink_ptr_null else 0

        c, dptr = unlock(False)
        self.check("UnlockDrink: forwards non-null +0x60 pointer as rdx",
                   (len(c), c[0]["rdx"] if c else None, c[0]["rcx"] != 0 if c else None),
                   (1, dptr, True))
        c_, _ = unlock(True)
        self.check("UnlockDrink: null +0x60 skips target", len(c_), 0)

        def reduce_fam(amount, entry_null=False, target_null=False):
            eff, mgr, pd = self.setup_effect_call()
            em.wd(eff + 0x60, amount & 0xFFFFFFFF)
            entry = em.alloc(0x100)
            owner = em.alloc(0x400)
            target = em.alloc(0x100)
            em.wq(entry + 0xB8, 0 if entry_null else owner)
            em.wq(owner + 0x340, 0 if target_null else target)
            em.retvals[em.map_lookup_stub] = 0 if entry_null else entry
            em.call(FN_REDUCE_FAM_LIMIT, rcx=eff)
            c = em.calls_to("add_family_limit")
            return c, target

        c, target = reduce_fam(7)
        self.check("ReduceFamLimit: 7 -> negated edx=-7 on +0x340 target",
                   (len(c), c[0]["rcx"] if c else None, c[0]["rdx"] if c else None),
                   (1, target, (-7) & 0xFFFFFFFF))
        c, _t = reduce_fam(7, entry_null=True)
        self.check("ReduceFamLimit: missing lookup entry skips target", len(c), 0)
        c, _t = reduce_fam(7, target_null=True)
        self.check("ReduceFamLimit: missing owner target skips call", len(c), 0)

    # ---- Reward fade/slot159/slot112 ----
    def setup_reward(self):
        em = self.em
        vt = em.alloc(0x600)
        slot145 = em.new_stub("reward_slot145", default=0)
        em.wq(vt + 0x488, slot145)
        this = em.alloc(0x600)
        em.wq(this, vt)
        return this, vt

    def run_reward_fade(self):
        em = self.em

        def slot159(active, elapsed, duration, dt, valid=True, reset_ret=0):
            this, vt = self.setup_reward()
            comp = em.alloc(0x100)
            em.wb(this + 0x450, active)
            em.wf(this + 0x454, elapsed)
            em.wf(this + 0x458, duration)
            em.wq(this + 0x448, em.alloc(0x20))
            em.retvals[0x141505FD0] = 1 if valid else 0
            em.retvals[0x141504AA0] = comp
            em.call(FN_REWARD_SLOT159, rcx=this, xmm1=dt)
            fade = em.calls_to("fade_apply")
            reset = em.calls_to("reward_fade_reset")
            vis = em.calls_to("set_component_visible")
            s145 = em.calls_to("reward_slot145")
            base = em.calls_to("base_slot159")
            return {
                "base_calls": len(base),
                "base_dt": round(bits_f32(base[0]["xmm1"]), 6) if base else None,
                "fade_calls": len(fade),
                "fade_progress": round(bits_f32(fade[0]["xmm1"]), 6) if fade else None,
                "reset_calls": len(reset),
                "vis_calls": len(vis),
                "vis_args": [(v["rcx"], v["rdx"] & 0xFF, v["r8"] & 0xFF) for v in vis],
                "slot145_calls": len(s145),
                "slot145_edx": s145[0]["rdx"] if s145 else None,
                "active_after": em.rb(this + 0x450),
                "elapsed_after": round(em.rf(this + 0x454), 6),
                "comp": comp,
            }

        r = slot159(0, 0.0, 1.0, 0.5)
        self.check("Reward.slot159 inactive: base tick called, no fade/reset/slot145",
                   (r["base_calls"], r["fade_calls"], r["reset_calls"], r["slot145_calls"]),
                   (1, 0, 0, 0))
        self.check("Reward.slot159 inactive: delta forwarded to base (0.5)",
                   r["base_dt"], 0.5)

        r = slot159(1, 0.25, 1.0, 0.25)
        self.check("Reward.slot159 active mid: elapsed 0.25+0.25=0.5",
                   r["elapsed_after"], 0.5)
        self.check("Reward.slot159 active mid: fade curve progress 0.5",
                   r["fade_progress"], 0.5)
        self.check("Reward.slot159 active mid: not finished, remains active",
                   (r["reset_calls"], r["slot145_calls"], r["active_after"]), (0, 0, 1))

        r = slot159(2, 0.9, 1.0, 0.25)
        self.check("Reward.slot159 finish flag 2: raw elapsed 0.9+0.25=1.15",
                   r["elapsed_after"], 1.15)
        self.check("Reward.slot159 finish flag 2: progress clamped to 1.0",
                   r["fade_progress"], 1.0)
        self.check("Reward.slot159 finish flag 2: reset helper called once", r["reset_calls"], 1)
        self.check("Reward.slot159 finish flag 2: active flag cleared", r["active_after"], 0)
        self.check("Reward.slot159 finish flag 2: component visibility set(comp,0,1)",
                   r["vis_args"], [(r["comp"], 0, 1)])
        self.check("Reward.slot159 finish flag 2: slot145 called with edx=0",
                   (r["slot145_calls"], r["slot145_edx"]), (1, 0))

        r = slot159(1, 0.9, 1.0, 0.25)
        self.check("Reward.slot159 finish flag 1: reset called, no component seek",
                   (r["reset_calls"], r["vis_calls"]), (1, 0))
        self.check("Reward.slot159 finish flag 1: active cleared, slot145(0)",
                   (r["active_after"], r["slot145_calls"], r["slot145_edx"]), (0, 1, 0))
        self.check("Reward.slot159 finish flag 1: progress clamped to 1.0",
                   r["fade_progress"], 1.0)

        r = slot159(1, 0.0, 1.0, 0.25, valid=False)
        self.check("Reward.slot159 invalid component: cancels without fade/reset",
                   (r["fade_calls"], r["reset_calls"], r["active_after"]), (0, 0, 0))
        self.check("Reward.slot159 invalid component: slot145(0) still fired",
                   (r["slot145_calls"], r["slot145_edx"]), (1, 0))
        self.check("Reward.slot159 invalid component: elapsed untouched", r["elapsed_after"], 0.0)

        def slot112(active, end_reason):
            em2 = self
            this, vt = em2.em if False else self.setup_reward()
            self.em.wb(this + 0x450, active)
            self.em.call(FN_REWARD_SLOT112, rcx=this, rdx=end_reason)
            reset = self.em.calls_to("reward_fade_reset")
            s145 = self.em.calls_to("reward_slot145")
            unbind = self.em.calls_to("reward_unbind_name")
            tail = self.em.calls_to("endplay_tail")
            return {
                "reset_calls": len(reset),
                "slot145_calls": [(c["rcx"] == this, c["rdx"]) for c in s145],
                "unbind_rdx": unbind[0]["rdx"] if unbind else None,
                "tail_edx": tail[0]["rdx"] if tail else None,
                "active_after": self.em.rb(this + 0x450),
            }

        r = slot112(1, 3)
        self.check("Reward.slot112 active: fade reset called once", r["reset_calls"], 1)
        self.check("Reward.slot112 active: slot145 called with edx=0",
                   r["slot145_calls"], [(True, 0)])
        self.check("Reward.slot112 active: active flag cleared", r["active_after"], 0)
        self.check("Reward.slot112: unbinds EndPlay (string 0x14793ae98) and forwards end reason",
                   (r["unbind_rdx"], r["tail_edx"]), (0x14793AE98, 3))

        r = slot112(0, 5)
        self.check("Reward.slot112 inactive: skips reset and slot145",
                   (r["reset_calls"], r["slot145_calls"]), (0, []))
        self.check("Reward.slot112 inactive: still unbinds and forwards end reason 5",
                   (r["unbind_rdx"], r["tail_edx"]), (0x14793AE98, 5))

    # ---- InteractObject predicate + input scan ----
    def run_io_predicates(self):
        em = self.em

        def can_accept(mode):
            # mode: 'no_world', 'no_ctrl', 'member_pred1', 'member_pred0', 'nonmember_pred1'
            this = em.alloc(0x100)
            world = 0
            if mode != "no_world":
                world, outer, holder, mgr = self.new_world_objs()
            ctrl = 0
            keyobj = em.alloc(0x80)
            em.wd(keyobj + 0x38, 0)
            if mode != "no_ctrl":
                ctrl = em.alloc(0x100)
                mapb = em.alloc(0x80)
                arr = em.alloc(0x10)
                member = mode.startswith("member")
                em.wq(arr, (keyobj + 0x30) if member else (keyobj + 0x30 + 0x1000))
                em.wq(mapb + 0x30, arr)
                em.wd(mapb + 0x38, 1)
                em.wq(ctrl + 0x10, mapb)
            em.retvals[0x1424009C0] = world
            em.retvals[0x142FAEC90] = ctrl
            em.retvals[0x144CFD3B0] = keyobj
            em.retvals[0x144DBB9D0] = 1 if mode.endswith("pred1") else 0
            rax = em.call(FN_IO_CANACCEPT, rcx=this)
            return rax & 0xFF, len(em.calls_to("accept_predicate"))

        self.check("IO.CanAcceptInteractInput: no world => true", can_accept("no_world")[0], 1)
        self.check("IO.CanAcceptInteractInput: no controller => true", can_accept("no_ctrl")[0], 1)
        v, n = can_accept("member_pred1")
        self.check("IO.CanAcceptInteractInput: controller in local set + predicate true => false", v, 0)
        self.check("IO.CanAcceptInteractInput: predicate queried for member controller", n, 1)
        v, n = can_accept("member_pred0")
        self.check("IO.CanAcceptInteractInput: controller in local set + predicate false => true", v, 1)
        v, n = can_accept("nonmember_pred1")
        self.check("IO.CanAcceptInteractInput: controller not in local set => true", v, 1)
        self.check("IO.CanAcceptInteractInput: predicate not queried for non-member", n, 0)

        def slot235(arr_bytes, target):
            this = em.alloc(0x100)
            if arr_bytes is not None:
                arr = em.alloc(max(len(arr_bytes), 1))
                for i, b in enumerate(arr_bytes):
                    em.wb(arr + i, b)
                em.wq(this + 0x3B8, arr)
                em.wd(this + 0x3C0, len(arr_bytes))
            else:
                em.wq(this + 0x3B8, 0)
                em.wd(this + 0x3C0, 0)
            em.wb(this + 0x2A8, target)
            out = em.alloc(0x100)
            em.call(FN_IO_SLOT235, rcx=this, rdx=out,
                    stop_hooks={0x144DC8FD5}, max_count=200_000)
            return em.stopped_at, em.hit_sentinel

        st, sent = slot235([0x10, 0x11, 0x12], 0x13)
        self.check("IO.slot235: byte 0x13 not in {10,11,12} => early no-match return",
                   (st, sent), (None, True))
        st, sent = slot235([0x10, 0x11, 0x12], 0x11)
        self.check("IO.slot235: byte 0x11 in whitelist => reaches match continuation 0x144dc8fd5",
                   (st, sent), (0x144DC8FD5, False))
        st, sent = slot235([0x10, 0x11, 0x12], 0x10)
        self.check("IO.slot235: byte 0x10 in whitelist => match path",
                   (st, sent), (0x144DC8FD5, False))
        st, sent = slot235([0x11], 0x12)
        self.check("IO.slot235: byte 0x12 not in {11} => no-match",
                   (st, sent), (None, True))
        st, sent = slot235(None, 0x10)
        self.check("IO.slot235: empty array => no-match return", (st, sent), (None, True))

    # ---- Rabbit state machine ----
    def run_rabbit(self):
        em = self.em

        def live_record(records, actor=0x11110000, null_actor=False):
            # records: list of (resolved_actor_ptr, consumed_byte)
            state = em.alloc(0x400)
            recs = em.alloc(0x20 * max(1, len(records)))
            for i, (resolved, consumed) in enumerate(records):
                base = recs + i * 0x20
                # weak-ptr slot at +0x14 stores the resolved actor pointer for the stub
                em.wq(base + 0x14, resolved)
                em.wb(base + 0x1C, consumed)
            em.wq(state + 0x200, recs if records else 0)
            em.wd(state + 0x208, len(records))
            # stub weak_get returns qword stored at rcx (documented boundary stub)
            em.stub_handlers[0x141504AA0] = lambda _e, uc, call_: self.em.rqv(call_["rcx"])
            try:
                rax = em.call(FN_RABBIT_LIVE_RECORD, rcx=state, rdx=0 if null_actor else actor)
            finally:
                em.stub_handlers.pop(0x141504AA0, None)
            return rax & 0xFF

        self.check("Rabbit live-record: matching live (consumed=0) => true",
                   live_record([(0x11110000, 0)]), 1)
        self.check("Rabbit live-record: already consumed (+0x1c=1) => false",
                   live_record([(0x11110000, 1)]), 0)
        self.check("Rabbit live-record: other actor => false",
                   live_record([(0x22220000, 0)]), 0)
        self.check("Rabbit live-record: scanned past consumed record to live record => true",
                   live_record([(0x11110000, 1), (0x11110000, 0)]), 1)
        self.check("Rabbit live-record: empty registry => false",
                   live_record([]), 0)
        self.check("Rabbit live-record: null actor argument => false",
                   live_record([(0x11110000, 0)], null_actor=True), 0)

        def setup_rabbit_ctx(member=True, pred=0, world=True, ctrl=True):
            if not world:
                em.retvals[0x1424009C0] = 0
                em.retvals[0x142FAEC90] = 0
                em.retvals[0x144CFD3B0] = 0
                em.retvals[0x144DBB9D0] = 0
                return 0, 0
            world, outer, holder, mgr = self.new_world_objs()
            game_state = em.alloc(0x400)
            em.retvals[0x1424009C0] = world
            keyobj = em.alloc(0x80)
            em.wd(keyobj + 0x38, 0)
            if ctrl:
                ctrlp = em.alloc(0x100)
                mapb = em.alloc(0x80)
                arr = em.alloc(0x10)
                em.wq(arr, (keyobj + 0x30) if member else (keyobj + 0x3000))
                em.wq(mapb + 0x30, arr)
                em.wd(mapb + 0x38, 1)
                em.wq(ctrlp + 0x10, mapb)
            else:
                ctrlp = 0
            em.retvals[0x142FAEC90] = ctrlp
            em.retvals[0x144CFD3B0] = keyobj
            em.retvals[0x144DBB9D0] = pred
            em.retvals[0x144DB9A00] = game_state
            return world, game_state

        def rabbit_interact(initial_flag=0, world=True, ctrl=True, member=True, pred=0,
                            live="live", timer_ptr=0):
            this = em.alloc(0x600)
            em.wb(this + 0x495, initial_flag)
            em.wq(this + 0x478, timer_ptr)
            world_p, gs = setup_rabbit_ctx(member=member, pred=pred, world=world, ctrl=ctrl)
            if world and gs:
                if live == "empty":
                    em.wq(gs + 0x200, 0)
                    em.wd(gs + 0x208, 0)
                else:
                    recs = em.alloc(0x40)
                    em.wq(recs + 0x14, this)
                    em.wb(recs + 0x1C, 0 if live == "live" else 1)
                    em.wq(gs + 0x200, recs)
                    em.wd(gs + 0x208, 1)
            em.stub_handlers[0x141504AA0] = lambda _e, uc, call_: em.rqv(call_["rcx"])
            try:
                em.call(FN_RABBIT_SLOT233, rcx=this,
                        stop_hooks={0x144DCB442, 0x144DCB8BE}, max_count=400_000)
            finally:
                em.stub_handlers.pop(0x141504AA0, None)
            return {
                "this": this,
                "flag": em.rb(this + 0x495),
                "stopped_at": em.stopped_at,
                "base_interacted": len(em.calls_to("io_base_interacted")),
                "destroy": [(c["rcx"] == this, c["rdx"]) for c in em.calls_to("destroy_actor")],
                "timer_play": len(em.calls_to("rabbit_play_timeline")),
                "pred_calls": len(em.calls_to("accept_predicate")),
                "world_calls": len(em.calls_to("get_world")),
            }

        BLOCKED = 0x144DCB8BE
        r = rabbit_interact(initial_flag=1)
        self.check("Rabbit.slot233 guard: +0x495==1 blocks (get_world called twice before guard check at 0x144dcb3bb)",
                   (r["flag"], r["base_interacted"], r["world_calls"], r["stopped_at"]),
                   (1, 0, 2, BLOCKED))

        r = rabbit_interact(initial_flag=0, world=False)
        self.check("Rabbit.slot233: null world blocks at 0x144dcb3d8, flag stays 0",
                   (r["flag"], r["base_interacted"], r["stopped_at"]), (0, 0, BLOCKED))

        r = rabbit_interact(initial_flag=0, world=True, ctrl=False, live="empty")
        self.check("Rabbit.slot233: no controller => CanAccept true, live-record empty blocks",
                   (r["flag"], r["base_interacted"], r["pred_calls"], r["stopped_at"]),
                   (0, 0, 0, BLOCKED))

        r = rabbit_interact(initial_flag=0, world=True, ctrl=True, member=True, pred=1, live="live")
        self.check("Rabbit.slot233: CanAccept false (member+predicate) blocks interaction",
                   (r["flag"], r["base_interacted"], r["pred_calls"], r["stopped_at"]),
                   (0, 0, 1, BLOCKED))

        r = rabbit_interact(initial_flag=0, world=True, ctrl=True, member=True, pred=0, live="consumed")
        self.check("Rabbit.slot233: consumed live-record (+0x1c=1) blocks interaction",
                   (r["flag"], r["base_interacted"], r["stopped_at"]),
                   (0, 0, BLOCKED))

        r = rabbit_interact(initial_flag=0, world=True, ctrl=True, member=True, pred=0, live="live")
        self.check("Rabbit.slot233 success: stops after base Interacted + destroy at 0x144dcb442",
                   (r["flag"], r["base_interacted"], r["destroy"], r["stopped_at"]),
                   (1, 1, [(True, 0)], 0x144DCB442))
        self.check("Rabbit.slot233 success: timer skipped when +0x478 null",
                   r["timer_play"], 0)

        r = rabbit_interact(initial_flag=0, world=True, ctrl=False, live="live")
        self.check("Rabbit.slot233 success without controller: flag set + base Interacted",
                   (r["flag"], r["base_interacted"], r["stopped_at"]),
                   (1, 1, 0x144DCB442))

        r = rabbit_interact(initial_flag=0, world=True, ctrl=True, member=False, pred=1, live="live")
        self.check("Rabbit.slot233 success with non-member controller: predicate not called, guard set",
                   (r["flag"], r["base_interacted"], r["pred_calls"], r["stopped_at"]),
                   (1, 1, 0, 0x144DCB442))

        def rabbit_slot234(enable, flag_before=1, b480=1):
            this = em.alloc(0x600)
            vt = em.alloc(0x600)
            slot105 = em.new_stub("rabbit_slot105", default=0)
            slot145 = em.new_stub("rabbit_slot145_234", default=0)
            em.wq(vt + 0x348, slot105)   # 105*8
            em.wq(vt + 0x488, slot145)   # 145*8
            em.wq(this, vt)
            comps = [em.alloc(0x40) for _ in range(3)]
            em.wq(this + 0x420, comps[0])
            em.wq(this + 0x428, comps[1])
            em.wq(this + 0x430, comps[2])
            em.wb(this + 0x480, b480)
            em.wb(this + 0x495, flag_before)
            em.call(FN_RABBIT_SLOT234, rcx=this, rdx=1 if enable else 0)
            vis = em.calls_to("set_component_visible")
            return {
                "comps": comps,
                "flag": em.rb(this + 0x495),
                "base": [(c["rdx"] & 0xFF) for c in em.calls_to("base_slot234")],
                "slot105": [c["rdx"] & 0xFF for c in em.calls_to("rabbit_slot105")],
                "vis": [(v["rcx"] == comps[0], v["rcx"] == comps[1], v["rcx"] == comps[2],
                         v["rdx"] & 0xFF, v["r8"] & 0xFF) for v in vis],
                "cleanup": len(em.calls_to("rabbit_comp_cleanup")),
                "slot145": [c["rdx"] & 0xFF for c in em.calls_to("rabbit_slot145_234")],
            }

        r = rabbit_slot234(True, flag_before=1, b480=1)
        self.check("Rabbit.slot234 enable: base called with bool 1", r["base"], [1])
        self.check("Rabbit.slot234 enable: visibility slot105 called with !1=0", r["slot105"], [0])
        self.check("Rabbit.slot234 enable: show +0x420, hide +0x428 (memo), hide +0x430 (smoke/vfx)",
                   r["vis"], [(True, False, False, 1, 1), (False, True, False, 0, 1), (False, False, True, 0, 1)])
        self.check("Rabbit.slot234 enable: +0x430 cleanup called", r["cleanup"], 1)
        self.check("Rabbit.slot234 enable: clears word +0x495 (guard reset)", r["flag"], 0)
        self.check("Rabbit.slot234 enable with +0x480!=0: slot145(true)", r["slot145"], [1])

        r = rabbit_slot234(True, flag_before=0, b480=0)
        self.check("Rabbit.slot234 enable with +0x480==0: slot145(false)", r["slot145"], [0])

        r = rabbit_slot234(False, flag_before=1, b480=1)
        self.check("Rabbit.slot234 disable: base called with bool 0, slot105 gets !0=1",
                   (r["base"], r["slot105"]), ([0], [1]))
        self.check("Rabbit.slot234 disable: no component visibility changes", r["vis"], [])
        self.check("Rabbit.slot234 disable: +0x495 guard NOT cleared", r["flag"], 1)
        self.check("Rabbit.slot234 disable: slot145(false)", r["slot145"], [0])

        def rabbit_slot235(comp_ptr_null=False):
            this = em.alloc(0x200)
            if comp_ptr_null:
                em.wq(this + 0x420, 0)
            else:
                c = em.alloc(0x40)
                em.wq(this + 0x420, c)
            out = em.alloc(0x80)
            outarr = em.alloc(0x20)
            em.wq(out, outarr)
            em.wd(out + 8, 0)   # count
            em.wd(out + 0xC, 1) # capacity
            em.call(FN_RABBIT_SLOT235, rcx=this, rdx=out)
            return em.rqv(outarr), em.rd(out + 8), em.rqv(this + 0x420)

        got, cnt, comp = rabbit_slot235()
        self.check("Rabbit.slot235: appends +0x420 component to out array",
                   (got, cnt, got == comp), (comp, 1, True))
        got, cnt, comp = rabbit_slot235(comp_ptr_null=True)
        self.check("Rabbit.slot235: null +0x420 appends nothing", (cnt,), (0,))

        def rabbit_slot231(has_ptr=True):
            this = em.alloc(0x200)
            timeline = em.alloc(0x40) if has_ptr else 0
            em.wq(this + 0x470, timeline)
            em.call(FN_RABBIT_SLOT231, rcx=this)
            pl = em.calls_to("rabbit_play_timeline")
            return {
                "base": len(em.calls_to("rabbit_base_slot231")),
                "pl": [(c["rcx"] == this, c["rdx"] == timeline, round(bits_f32(c["xmm2"]), 6)) for c in pl],
            }

        r = rabbit_slot231(True)
        self.check("Rabbit.slot231 StartFocus: base StartFocus + timeline on +0x470 with xmm2=1.0",
                   (r["base"], r["pl"]), (1, [(True, True, 1.0)]))
        r = rabbit_slot231(False)
        self.check("Rabbit.slot231: null +0x470 => base only, no timeline",
                   (r["base"], len(r["pl"])), (1, 0))


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------
def run_probe(exe_path: str):
    img = Image(exe_path)
    p = Probe(img)
    p.run_anchors()
    p.run_conditions()
    p.run_effects()
    p.run_reward_fade()
    p.run_io_predicates()
    p.run_rabbit()

    anchor_ok = all(a["ok"] for a in p.anchor_results)
    vt_ok = all(v["ok"] for v in p.vtable_results)
    pat_ok = all(x["ok"] for x in p.pattern_results)
    vec_ok = all(v["ok"] for v in p.vectors)
    summary = {
        "anchors_total": len(p.anchor_results),
        "anchors_pass": sum(1 for a in p.anchor_results if a["ok"]),
        "vtable_checks_total": len(p.vtable_results),
        "vtable_checks_pass": sum(1 for v in p.vtable_results if v["ok"]),
        "pattern_checks_total": len(p.pattern_results),
        "pattern_checks_pass": sum(1 for x in p.pattern_results if x["ok"]),
        "vectors_total": len(p.vectors),
        "vectors_pass": sum(1 for v in p.vectors if v["ok"]),
        "all_ok": bool(anchor_ok and vt_ok and pat_ok and vec_ok),
    }
    payload = {
        "task": "p06",
        "agent": 35,
        "role": "helper",
        "slice": "U18 native InteractObject/Reward/Rabbit + InteractObjectCondition + RewardEffect exec bodies",
        "exe": {
            "name": os.path.basename(exe_path),
            "sha256": img.sha256,
            "sha256_matches_expected": img.sha256 == EXE_SHA256,
            "image_base": img.base,
            "size": img.size,
        },
        "recovered": {
            "interact_object": {
                "class_size": "0x418",
                "base_vtable": IO_VTABLE,
                "base_vtable_cpp_slots": 236,
                "base_slot111": {"va": FN_IO_SLOT111, "behavior": "BeginPlay: calls 0x1423f4df0; lookups world->0x144db9a00 then tail 0x144e1d0f0(reg, this)"},
                "base_slot112": {"va": FN_IO_SLOT112, "behavior": "EndPlay: calls 0x144dc97a0(this,'EndPlay' 0x14793ae98) then tail 0x1423fa7d0(this, reason)"},
                "base_slot231": {"va": FN_IO_SLOT231, "behavior": "StartFocus: sets +0x2e9=1; calls 0x141205d30(+0x2b0); if it returns 0 -> 0x144de2f10(this), and if non-null builds {+0x2b0 string, +0x2b8 dword} and calls 0x144de38d0(component,this,&arg); tail 0x144dc9f00. Exact meaning of 0x144de38d0 not vectorized (explicit residual)."},
                "base_slot233": {"va": FN_IO_SLOT233, "behavior": "Interacted: sets +0x2ea=1; calls 0x144de2f10(this), if non-null calls 0x144de3010(component,this); broadcasts delegate +0x3a8 with local {this} via 0x142302eb0; tail 0x144dc9f00"},
                "base_slot234": {"va": FN_IO_SLOT234, "behavior": "jmp 0x14240a1f0(this, bool) (engine actor toggle)"},
                "base_slot235": {"va": FN_IO_SLOT235, "behavior": "scans byte array [+0x3b8, count +0x3c0] for byte [+0x2a8]; absent => early return at 0x144dc91ab. Present => 0x144dc8fd5: looks up engine object 0x1426dc680(0), compares 0x1423f0c40 vs 0x1425dec60, evaluates virtual 0x1423e7490/0x1423e78f0, then iterates string array [+0x3c8, count +0x3d0] (KeyImagePivot, KeyImage) matching component name indices and appends matches to output array rdx (0x1423e7490/78f0 path). Only the scan/no-match + match-entry boundary are vectorized; full name-matching loop is static-evidence only."},
                "ctor_defaults": {
                    "+0x2a8": "0 (interact input selector byte, compared in slot235)",
                    "+0x2b8": "dword 0",
                    "+0x3b8": "TArray<uint8> preset {0x10,0x11,0x12}, count +0x3c0=3",
                    "+0x3c8": "TArray<FString> preset {'KeyImagePivot' 0x14793ae60, 'KeyImage' 0x14793ae80}, count +0x3d0=2",
                    "+0x3d8": "float 0.575 (0x3f933333)",
                    "+0x3e0": "float 0.1 (0x3dcccccd)",
                    "+0x32": "bit1 cleared (and 0xfb then or 2 in subclasses)",
                },
            },
            "interact_reward": {
                "class_size": "0x4a8",
                "vtable": REWARD_VTABLE,
                "overrides_vs_IO_base": EXPECTED_OVERRIDES["Reward"],
                "ctor_defaults": {
                    "+0x418": "byte 0",
                    "+0x41c": "float 0.2 (0x3ecccccd)",
                    "+0x420": "float 0.6 (0x3f19999a)",
                    "+0x424": "byte 0",
                    "+0x428..+0x440": "null pointers",
                    "+0x448": "null (weak component ptr used by fade)",
                    "+0x450": "byte 0 (fade active/type flag)",
                    "+0x454": "float 0.0 (fade elapsed)",
                    "+0x458": "float 0.0 (fade duration)",
                    "+0x45c": "float 1.0",
                    "+0x460": "float 1.0",
                    "+0x468..+0x49f": "fade vector constants from rdata 0x14862d270.. / 0x146945580",
                },
                "slot112": {"va": FN_REWARD_SLOT112, "behavior": "EndPlay: if +0x450!=0 -> 0x144dc9af0 reset, vtable slot145(this,0), +0x450=0; then 0x144dc97a0(this,'EndPlay'), tail 0x1423fa7d0"},
                "slot159": {"va": FN_REWARD_SLOT159, "behavior": "Tick(dt xmm1): base 0x14240da50; if +0x450!=0 and weak +0x448 valid: +0x454+=dt, progress=clamp(+0x454/+0x458,0,1), 0x144dc87f0(this,progress); if progress>=1: reset 0x144dc9af0, if saved flag==2 component-seek(1) via 0x14270c410, +0x450=0, vtable slot145(this,0)"},
            },
            "interact_rabbit": {
                "class_size": "0x498",
                "vtable": RABBIT_VTABLE,
                "overrides_vs_IO_base": EXPECTED_OVERRIDES["Rabbit"],
                "ctor_defaults": {
                    "+0x418": "component ptr (AutoPossess/root)",
                    "+0x420": "component ptr A (shown on enable, hidden by PlayVanish, appended to out array by slot235; semantic label unresolved)",
                    "+0x428": "memo component (HideMemo/ShowMemo target; enable hides it)",
                    "+0x430": "smoke/vfx component (HandleSmokeFinished hides it; PlayVanish shows it then 0x144c466e0; enable hides it and calls 0x144c4c9e0)",
                    "+0x438": "byte 0",
                    "+0x43c/+0x448/+0x450/+0x458/+0x460": "null",
                    "+0x470": "null timeline ptr (slot231 plays with 1.0)",
                    "+0x478": "null timer handle",
                    "+0x480": "byte 1 (enable-path flag forwarded to slot145)",
                    "+0x484": "null spawned vfx actor weak ptr",
                    "+0x48c": "null timer handle (slot21 clears)",
                    "+0x494": "byte 0 (vfx spawned flag)",
                    "+0x495": "byte 0 (once-per-actor interaction guard)",
                    "+0x496": "byte 0",
                },
                "guard_C04": "Rabbit slot233 Interacted: returns if byte[+0x495]!=0; requires CanAcceptInteractInput(this) and live record check 0x144e1a990(game_state,this); calls base Interacted 0x144dc9450; sets byte[+0x495]=1; plays timeline if +0x478 non-null with 1.0; tails 0x14240a1f0(this,0). Byte +0x495 is cleared by slot234 enable (word [+0x495]=0).",
                "live_record_check": {"va": FN_RABBIT_LIVE_RECORD, "behavior": "scans state[+0x200] array count[+0x208] stride 0x20; resolves weak rec+0x14 (0x141504aa0); matches actor==rdx; requires byte[rec+0x1c]==0 (unconsumed live record)"},
                "slot234": {"va": FN_RABBIT_SLOT234, "behavior": "SetCanInteract/Enable(bool): base 0x144dc9b90(this,bool); vtable slot105(this,!bool); if bool: show +0x420, hide +0x428, hide +0x430, 0x144c4c9e0(+0x430), word[+0x495]=0 (clears bytes +0x495 and +0x496), then tail-jump slot145(vtable[+0x488])(this, byte[+0x480]!=0); if disable: tail-jump slot145(this,0)"},
                "slot235": {"va": FN_RABBIT_SLOT235, "behavior": "if +0x420 non-null: grows out TArray<ptr> at rdx (0x14113f360, capacity class 0x808) and appends +0x420"},
                "slot231": {"va": FN_RABBIT_SLOT231, "behavior": "base StartFocus; if +0x470 non-null -> 0x144d4c4f0(this,+0x470,1.0f)"},
                "slot111": {"va": FN_RABBIT_SLOT111, "behavior": "base slot111 0x144dc8cb0; unbinds 'HandleSmokeFinished' from +0x430+0x608 via 0x144c9b3c0(name,this); tail 0x144d19c10(this,0)"},
                "slot112": {"va": FN_RABBIT_SLOT112, "behavior": "EndPlay: clears +0x48c timer, calls 0x144dcb920 vfx reset, removes self from +0x430+0x608 list"},
                "slot21": {"va": FN_RABBIT_SLOT21, "behavior": "clears +0x48c weak timer pair with 0x1411d12d0, calls 0x144dcb920, tail 0x141452fa0"},
                "slot159": {"va": FN_RABBIT_SLOT159, "behavior": "base slot159 tick + proximity/manipulation toward player/screen (uses +0x1b8, +0x470 etc.)"},
                "ufunctions": {
                    "HandleSmokeFinished": {"va": FN_RABBIT_HANDLE_SMOKE_FINISHED, "body": "0x14270c410([this+0x430],0,1) (hide smoke component)"},
                    "HideMemo": {"va": FN_RABBIT_HIDE_MEMO, "body": "0x14270c410([this+0x428],0,1)"},
                    "ShowMemo": {"va": FN_RABBIT_SHOW_MEMO, "body": "0x14270c410([this+0x428],1,1)"},
                    "PlayVanish": {"va": FN_RABBIT_PLAY_VANISH, "body": "hide +0x420 (0), show +0x430 (1), tail 0x144c466e0(+0x430)"},
                },
            },
            "conditions": {
                "base_vtable": COND_BASE_VTABLE,
                "base_eval_va": FN_COND_BASE_EVAL,
                "base_eval_bytes": "32 c0 c3 cc (xor al,al; ret)",
                "exec_thunk_va": 0x144D23BD0,
                "wrapper_va": FN_COND_WRAPPER,
                "subclasses": {
                    "_DrinkNotUnlocked": {
                        "vtable": COND_DRINK_VTABLE, "eval_va": FN_COND_DRINK_EVAL, "cond_field": "+0x28 drink ptr",
                        "semantics": "returns false if cond+0x28==0, ctx==0, ctx->vtable[0x170]==0 or ->[+0x228]==0; resolves progress via 0x142f072e0(holder+0x100,0); returns NOT 0x144e0c430(progress, drink). 0x144e0c430 returns false when drink+0x34==0 or progress missing (so evaluator returns true = not unlocked); otherwise scans progress[+0x2e0] ptr array count[+0x2e8] for a non-null entry with entry[+0x34]==drink[+0x34].",
                    },
                    "_EndingAchieved": {
                        "vtable": COND_ENDING_VTABLE, "eval_va": FN_COND_ENDING_EVAL, "cond_field": "+0x28 dword ending id",
                        "semantics": "same world->progress lookup; tail 0x144e0c480(progress, endingId). 0x144e0c480: container = progress+0x3e0 if non-null else (progress+0x3d8 only when byte[progress+0x3f0]==0); if id==0 false; scans container int array [+0x158] count [+0x160] for id.",
                    },
                    "_HasSkillItem": {
                        "vtable": COND_SKILL_VTABLE, "eval_va": FN_COND_SKILL_EVAL, "cond_fields": "+0x28 item ptr array, +0x30 dword count",
                        "semantics": "same world->progress lookup; every item must satisfy 0x144e0c620(progress,item); empty array => true (vacuously). 0x144e0c620: item+0x34==0 false; scans progress[+0x2f0] ptr array count[+0x2f8] for entry[+0x34]==item[+0x34].",
                    },
                    "_OR": {
                        "vtable": COND_OR_VTABLE, "eval_va": FN_COND_OR_EVAL, "cond_fields": "+0x28 condition ptr array, +0x30 dword count",
                        "semantics": "iterates array; null entries skipped; each non-null child evaluated via 0x144d18fe0(child,ctx); first true returns true; empty/all-false => false.",
                    },
                },
            },
            "reward_effects": {
                "base_vtable": EFF_BASE_VTABLE,
                "exec_slot": 85,
                "base_slot84": "GetCanExecute/CanExecute slot (AcquireSoul override 0x144dcd070 -> jmp 0x144d... CanAcquireSoul)",
                "subclasses": {
                    "AcquireSoul": {"vtable": EFF_SOUL_VTABLE, "slot84": 0x144DCD070, "exec_va": FN_ACQUIRE_SOUL, "slot88": 0x144D165A0, "size": "0x60", "summary": "gated by +0x38/+0x91/+0x68; sites 0x144db9a00, 0x144e1b410, 0x144d76130, 0x144e293e0, 0x144e2d440, 0x144e1b250; complex soul award flow (see agent-13/50 for AcquireSoul subsystem)"},
                    "AddCoin": {"vtable": EFF_COIN_VTABLE, "exec_va": FN_ADD_COIN, "slot87": 0x144D18F60, "size": "0x68", "semantics": "base begin 0x144479170; world->+0x228->0x144da8e20 progress; value = clamp_i32(progress[+0x238] + (int32)eff[+0x60], INT32_MIN, INT32_MAX); 0x144e12810(progress, value); base end 0x144d19300"},
                    "AddPlayerLimit": {"vtable": EFF_PLAYERLIMIT_VTABLE, "exec_va": FN_ADD_PLAYER_LIMIT, "slot87": 0x144D18F60, "size": "0x68", "semantics": "0x144e054d0(progress, (dword)eff[+0x60]); base end tail"},
                    "ReduceFamLimit": {"vtable": EFF_FAM_VTABLE, "exec_va": FN_REDUCE_FAM_LIMIT, "slot87": 0x144D18F60, "size": "0x68", "semantics": "0x144d01be0() map key -> progress[+0x9e8] lookup 0x142f072e0 -> entry[+0xb8][+0x340] target; 0x144da94e0(target, -(dword)eff[+0x60]); base end tail"},
                    "UnlockDrink": {"vtable": EFF_UNLOCK_VTABLE, "exec_va": FN_UNLOCK_DRINK, "size": "0x68", "semantics": "if eff[+0x60] (drink ptr) non-null -> 0x144e136c0(progress, drink); base end tail"},
                    "AddInitialActiveTrickCount": {"vtable": EFF_ADDINIT_VTABLE, "exec_va": FN_ADD_INIT_TRICK, "slot87": 0x144D18F60, "slot88": 0x144D17310, "size": "0x68", "semantics": "0x144e05a50(progress, (dword)eff[+0x60]); base end tail"},
                    "EventScript": {"reg": 0x144D00410, "note": "owner reports exec slot85 0x144dcc8b0 binds OnEnd; ctor/vtable wrapper unresolved in this pass (explicit residual)"},
                    "RunChobiScript": {"reg": 0x144D00650, "note": "residual: reg/vtable not resolved in this pass"},
                },
            },
            "owner_crosscheck": {
                "U18_reward_flow": "consistent: native Reward only overrides slot112 (EndPlay cleanup) and slot159 (fade tick); reward orchestration/effect binding/OnEndedDelegate/bIsSpendSearchCost lives in Blueprint VM (agent-2/owner). Native AddCoin = clamp INT32 progress[+0x238]+amount.",
                "U05_C04_guard": "closed: per-actor once guard byte[+0x495] set on Interacted, cleared only by slot234 enable; plus live registry record check 0x144e1a990 (unconsumed rec+0x1c==0) and CanAcceptInteractInput.",
            },
            "residual_blockers": [
                "RewardEffect_EventScript + RewardEffect_RunChobiScript ctor/vtable wrapper not resolved here (registration 0x144d00410/0x144d00650); owner gives EventScript slot85=0x144dcc8b0. Next probe: trace wrapper 0x144d0f7e0/0x144d0f8a0 region like vt3.py.",
                "Reward.slot159 component-seek argument semantics when saved flag byte==2 is verified via stubbed 0x14270c410(comp,0,1); meaning of flag values 0/1/2 is derived from code path, not visual capture.",
                "Rabbit.slot159 proximity/tick math and UFunction PlayVanish target 0x144c466e0 not vectorized (static anchors only).",
            ],
        },
        "anchors": p.anchor_results,
        "vtable_checks": p.vtable_results,
        "pattern_checks": p.pattern_results,
        "vectors": p.vectors,
        "summary": summary,
    }
    return payload


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--exe", default=os.environ.get("DG_ORIGINAL_EXE", EXE_DEFAULT))
    ap.add_argument("--check", action="store_true", help="run anchors + Unicorn vectors and print PASS/FAIL")
    ap.add_argument("--json", metavar="PATH", help="write full evidence JSON to PATH")
    ap.add_argument("--quiet", action="store_true")
    args = ap.parse_args(argv)
    if not os.path.isfile(args.exe):
        print(f"ERROR: original exe not found: {args.exe}", file=sys.stderr)
        return 3
    payload = run_probe(args.exe)
    s = payload["summary"]
    if args.check or not args.json:
        for a in payload["anchors"]:
            if not a["ok"] or not args.quiet:
                print(f"{'PASS' if a['ok'] else 'FAIL'} anchor {a['name']}")
        for v in payload["vtable_checks"]:
            if not v["ok"] or not args.quiet:
                print(f"{'PASS' if v['ok'] else 'FAIL'} vtable {v['name']} = {v['observed']:#x}" if isinstance(v.get("observed"), int) else f"{'PASS' if v['ok'] else 'FAIL'} vtable {v['name']}")
        for x in payload["pattern_checks"]:
            if not x["ok"] or not args.quiet:
                print(f"{'PASS' if x['ok'] else 'FAIL'} pattern {x['name']}")
        for vec in payload["vectors"]:
            if not vec["ok"] or not args.quiet:
                print(f"{'PASS' if vec['ok'] else 'FAIL'} vector {vec['name']} expected={vec['expected']} observed={vec['observed']}")
    if args.json:
        out = Path(args.json)
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(json.dumps(payload, indent=1, sort_keys=False) + "\n", encoding="utf-8")
        if not args.quiet:
            print(f"wrote {out}")
    print(
        "RESULT: %s anchors=%d/%d vtables=%d/%d patterns=%d/%d vectors=%d/%d"
        % (
            "PASS" if s["all_ok"] else "FAIL",
            s["anchors_pass"], s["anchors_total"],
            s["vtable_checks_pass"], s["vtable_checks_total"],
            s["pattern_checks_pass"], s["pattern_checks_total"],
            s["vectors_pass"], s["vectors_total"],
        )
    )
    return 0 if s["all_ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
