#!/usr/bin/env python3
"""p06 agent-27 helper: deterministic static + Unicorn evidence for U01 and U09.

Executes the shipping Windows exe's own x86-64 bytes for the
BCS_SearchModeSubsystem search/suspend/resume/force-end state machine and the
search-count field pipeline.  Engine services outside this slice are explicit,
logged stub boundaries.  No original game bytes are stored in the repository.

Usage:
  python tools/rev/p06_agent27_probe.py --check
  python tools/rev/p06_agent27_probe.py --emit --out analysis/rev/p06_agent27_u01_u09.json

Dependencies (PyPI, installed on agent-27): pefile, capstone, unicorn.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import platform
import struct
import sys
from pathlib import Path

import capstone
import pefile
import unicorn
from unicorn import UC_ARCH_X86, UC_HOOK_CODE, UC_MODE_64, UC_PROT_ALL, Uc, UcError
from unicorn.x86_const import (
    UC_X86_REG_EFLAGS, UC_X86_REG_RAX, UC_X86_REG_RBX, UC_X86_REG_RBP,
    UC_X86_REG_RDI, UC_X86_REG_RDX, UC_X86_REG_RIP, UC_X86_REG_RSI,
    UC_X86_REG_RSP, UC_X86_REG_R10, UC_X86_REG_R11, UC_X86_REG_R12,
    UC_X86_REG_R13, UC_X86_REG_R14, UC_X86_REG_R15, UC_X86_REG_R8,
    UC_X86_REG_R9, UC_X86_REG_RCX,
)

DEFAULT_EXE = Path(
    r"C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64"
    r"\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe"
)
EXPECTED_SIZE = 151_393_064
EXPECTED_SHA256 = "9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082"
MASK32 = 0xFFFFFFFF
MASK64 = 0xFFFFFFFFFFFFFFFF

SYNTH_CODE_BASE = 0x30000000
SYNTH_CODE_SIZE = 0x10000
SENTINEL = SYNTH_CODE_BASE + 0xFF00
SCRATCH_BASE = 0x20000000
SCRATCH_SIZE = 0x400000
STACK_BASE = 0x70000000
STACK_SIZE = 0x200000
STACK_TOP = STACK_BASE + STACK_SIZE - 0x1000
FP_PTR = SCRATCH_BASE + 0x3F0000  # synthetic backing store for local TArray copies


def f32bits(x: float) -> int:
    return struct.unpack("<I", struct.pack("<f", x))[0]


def bitsf32(u: int) -> float:
    return struct.unpack("<f", struct.pack("<I", u & MASK32))[0]


def s32(u: int) -> int:
    u &= MASK32
    return u - 0x100000000 if u & 0x80000000 else u


class PEImage:
    """Raw-file view of the shipping PE."""

    def __init__(self, path: Path):
        self.path = path
        self.raw = path.read_bytes()
        self.size = len(self.raw)
        self.sha256 = hashlib.sha256(self.raw).hexdigest()
        self.pe = pefile.PE(data=self.raw, fast_load=True)
        self.image_base = self.pe.OPTIONAL_HEADER.ImageBase
        self.size_of_image = self.pe.OPTIONAL_HEADER.SizeOfImage
        self.entry = self.image_base + self.pe.OPTIONAL_HEADER.AddressOfEntryPoint
        self.sections = []
        for s in self.pe.sections:
            self.sections.append({
                "name": s.Name.decode("ascii", "replace").rstrip("\x00"),
                "va": self.image_base + s.VirtualAddress,
                "vsize": s.Misc_VirtualSize,
                "raw_off": s.PointerToRawData,
                "raw_size": s.SizeOfRawData,
                "chars": s.Characteristics,
            })

    def va_to_off(self, va: int) -> int | None:
        rva = va - self.image_base
        for s in self.sections:
            if s["va"] <= va < s["va"] + max(s["vsize"], s["raw_size"]):
                off = s["raw_off"] + rva - (s["va"] - self.image_base)
                if 0 <= off < self.size:
                    return off
        return None

    def read(self, va: int, size: int) -> bytes:
        off = self.va_to_off(va)
        if off is None:
            return b""
        return self.raw[off:off + size]

    def u8(self, va: int) -> int:
        b = self.read(va, 1)
        return b[0] if b else 0

    def i32(self, va: int) -> int:
        b = self.read(va, 4)
        return s32(struct.unpack("<I", b)[0]) if len(b) == 4 else 0

    def u64(self, va: int) -> int | None:
        b = self.read(va, 8)
        return struct.unpack("<Q", b)[0] if len(b) == 8 else None

    def f32(self, va: int) -> float | None:
        b = self.read(va, 4)
        return bitsf32(struct.unpack("<I", b)[0]) if len(b) == 4 else None

    def cstr(self, va: int, limit: int = 96) -> str:
        b = self.read(va, limit).split(b"\x00")[0]
        return b.decode("ascii", "replace")

    def wstr(self, va: int, limit: int = 96) -> str:
        b = self.read(va, limit * 2)
        s = b.decode("utf-16le", "replace")
        return s.split("\x00")[0]

    def section_of(self, va: int) -> dict | None:
        for s in self.sections:
            if s["va"] <= va < s["va"] + max(s["vsize"], s["raw_size"]):
                return s
        return None

    def is_text(self, va: int) -> bool:
        s = self.section_of(va)
        return bool(s and s["name"] == ".text")

    def disasm(self, va: int, n: int = 16) -> list[dict]:
        md = capstone.Cs(capstone.CS_ARCH_X86, capstone.CS_MODE_64)
        return [
            {"va": f"0x{i.address:x}", "bytes": bytes(i.bytes).hex(),
             "mnemonic": i.mnemonic, "op_str": i.op_str}
            for i in md.disasm(self.read(va, 96), va)
        ][:n]

    def map_into(self, uc: Uc) -> None:
        page = 0x1000
        size = (self.size_of_image + page - 1) & ~(page - 1)
        uc.mem_map(self.image_base, size, UC_PROT_ALL)
        hdr = self.pe.OPTIONAL_HEADER.SizeOfHeaders
        uc.mem_write(self.image_base, self.raw[:hdr])
        for s in self.sections:
            chunk = self.raw[s["raw_off"]:s["raw_off"] + s["raw_size"]]
            if chunk:
                uc.mem_write(s["va"], chunk)


class Emulator:
    """Maps the shipping PE once; each vector runs with fresh synthetic memory."""

    def __init__(self, pe: PEImage):
        self.pe = pe
        self.uc = Uc(UC_ARCH_X86, UC_MODE_64)
        pe.map_into(self.uc)
        self.uc.mem_map(SYNTH_CODE_BASE, SYNTH_CODE_SIZE, UC_PROT_ALL)
        self.uc.mem_map(SCRATCH_BASE, SCRATCH_SIZE, UC_PROT_ALL)
        self.uc.mem_map(STACK_BASE, STACK_SIZE, UC_PROT_ALL)
        self.uc.mem_write(SENTINEL, b"\xc3")
        self._hooked: set[int] = set()
        self._scratch_next = SCRATCH_BASE
        self._tramp_next = SYNTH_CODE_BASE + 0x20
        self._stubs: dict[int, object] = {}
        self._tramps: dict[int, object] = {}
        self._hook_error: Exception | None = None
        self.sentinel_hit = False
        self.calls: list[dict] = []
        self.uc.hook_add(UC_HOOK_CODE, self._on_synth,
                         begin=SYNTH_CODE_BASE, end=SYNTH_CODE_BASE + SYNTH_CODE_SIZE - 1)

    # memory helpers
    def w8(self, va, v): self.uc.mem_write(va, struct.pack("<B", v & 0xFF))
    def w16(self, va, v): self.uc.mem_write(va, struct.pack("<H", v & 0xFFFF))
    def w32(self, va, v): self.uc.mem_write(va, struct.pack("<I", v & MASK32))
    def w64(self, va, v): self.uc.mem_write(va, struct.pack("<Q", v & MASK64))
    def w32f(self, va, x): self.w32(va, f32bits(x))
    def r8(self, va): return struct.unpack("<B", self.uc.mem_read(va, 1))[0]
    def r16(self, va): return struct.unpack("<H", self.uc.mem_read(va, 2))[0]
    def r32(self, va): return struct.unpack("<I", self.uc.mem_read(va, 4))[0]
    def r32s(self, va): return s32(self.r32(va))
    def r32f(self, va): return bitsf32(self.r32(va))
    def r64(self, va): return struct.unpack("<Q", self.uc.mem_read(va, 8))[0]

    def alloc(self, size: int, align: int = 16) -> int:
        off = (self._scratch_next + align - 1) & ~(align - 1)
        self._scratch_next = off + max(size, 8)
        if self._scratch_next > SCRATCH_BASE + SCRATCH_SIZE:
            raise RuntimeError("synthetic scratch exhausted")
        self.uc.mem_write(off, b"\x00" * max(size, 8))
        return off

    def prepare(self) -> None:
        self._stubs = {}
        self._tramps = {}
        self._hook_error = None
        self.sentinel_hit = False
        self.calls = []
        self._scratch_next = SCRATCH_BASE
        self._tramp_next = SYNTH_CODE_BASE + 0x20
        self._fp_next = FP_PTR + 0x100

    def set_stub(self, va: int, handler) -> None:
        self._stubs[va] = handler
        if va not in self._hooked:
            def cb(uc, address, size, user_data, _va=va):
                h = self._stubs.get(_va)
                if h is not None:
                    self._invoke(h)
            self.uc.hook_add(UC_HOOK_CODE, cb, begin=va, end=va)
            self._hooked.add(va)

    def new_tramp(self, handler) -> int:
        addr = self._tramp_next
        self._tramp_next += 0x10
        if addr >= SENTINEL - 0x10:
            raise RuntimeError("synthetic trampoline space exhausted")
        self.uc.mem_write(addr, b"\xc3")
        self._tramps[addr] = handler
        return addr

    def _invoke(self, handler) -> None:
        uc = self.uc
        try:
            rsp = uc.reg_read(UC_X86_REG_RSP)
            ret = struct.unpack("<Q", bytes(uc.mem_read(rsp, 8)))[0]
            res = handler(uc, self)
            uc.reg_write(UC_X86_REG_RSP, (rsp + 8) & MASK64)
            if res is not None:
                uc.reg_write(UC_X86_REG_RAX, int(res) & MASK64)
            uc.reg_write(UC_X86_REG_RIP, ret)
        except Exception as exc:
            self._hook_error = exc
            uc.emu_stop()

    def _on_synth(self, uc, address, size, user_data) -> None:
        if address == SENTINEL:
            self.sentinel_hit = True
            uc.emu_stop()
            return
        h = self._tramps.get(address)
        if h is None:
            self._hook_error = RuntimeError(f"unexpected synthetic code 0x{address:x}")
            uc.emu_stop()
            return
        self._invoke(h)

    def args4(self, uc) -> tuple[int, int, int, int]:
        return (uc.reg_read(UC_X86_REG_RCX), uc.reg_read(UC_X86_REG_RDX),
                uc.reg_read(UC_X86_REG_R8), uc.reg_read(UC_X86_REG_R9))

    def log(self, uc, va: int, name: str) -> dict:
        a = self.args4(uc)
        rec = {"stub": name, "va": f"0x{va:x}", "args": list(a)}
        self.calls.append(rec)
        return rec

    def simple(self, va: int, name: str, ret=0) -> None:
        def h(uc, em, _va=va, _name=name, _ret=ret):
            em.log(uc, _va, _name)
            return _ret
        self.set_stub(va, h)

    def run(self, entry: int, rcx=0, rdx=0, r8=0, r9=0,
            count: int = 4_000_000, timeout_us: int = 8_000_000) -> int:
        uc = self.uc
        rsp = (STACK_TOP - 8) & MASK64
        uc.mem_write(rsp, struct.pack("<Q", SENTINEL))
        for r in (UC_X86_REG_RAX, UC_X86_REG_RBX, UC_X86_REG_RBP, UC_X86_REG_RDI,
                  UC_X86_REG_RSI, UC_X86_REG_R10, UC_X86_REG_R11, UC_X86_REG_R12,
                  UC_X86_REG_R13, UC_X86_REG_R14, UC_X86_REG_R15):
            uc.reg_write(r, 0)
        for r, v in ((UC_X86_REG_RSP, rsp), (UC_X86_REG_RCX, rcx), (UC_X86_REG_RDX, rdx),
                     (UC_X86_REG_R8, r8), (UC_X86_REG_R9, r9)):
            uc.reg_write(r, v & MASK64)
        uc.reg_write(UC_X86_REG_EFLAGS, 0x202)
        try:
            uc.emu_start(entry, 0, timeout=timeout_us, count=count)
        except UcError as exc:
            raise RuntimeError(
                f"Unicorn {exc} RIP=0x{uc.reg_read(UC_X86_REG_RIP):x} entry=0x{entry:x} "
                f"hook_error={self._hook_error!r} calls={self.calls[-4:]}") from exc
        if self._hook_error is not None:
            raise self._hook_error
        if not self.sentinel_hit:
            raise RuntimeError(f"no return to sentinel, RIP=0x{uc.reg_read(UC_X86_REG_RIP):x}")
        return uc.reg_read(UC_X86_REG_RAX)

# ---------------------------------------------------------------------------
# Static facts (shipping exe bytes)
# ---------------------------------------------------------------------------
FUNCS = [
    ("CanResumeFromSave", 0x144E181A0, 0x144D1CD00, "U01 body + UFunction wrapper"),
    ("ResumeFromSave", 0x144E1E040, 0x144D27630, "U01 body + UFunction wrapper"),
    ("Start", 0x144E200F0, 0x144D2A550, "U01 body + UFunction wrapper"),
    ("ForceEndSearch", 0x144E1A020, 0x144D1E130, "U01 body + UFunction wrapper"),
    ("SkipNextSearchCostReduction", 0x144E200E0, 0x144D2A470, "U01 body + UFunction wrapper"),
    ("IsCanSearch", 0x144D23670, None, "U01 reflected getter"),
    ("IsSkipping", 0x144D240F0, None, "U01 reflected getter"),
    ("SetKeyItemDisplaysForceHidden", 0x144E20080, 0x144D28AB0, "U01 body + UFunction wrapper"),
    ("SetPlayerInFamRoom", 0x144E200D0, None, "U01 setter"),
    ("SearchResumed", 0x144D92880, None, "U01 ChobiContext query"),
    ("LoseSearch", 0x144D92470, None, "U01 ChobiContext query"),
    ("CanResumeSearch", 0x144D909E0, None, "U01 ChobiContext query"),
    ("OnUpdateAlcohol", 0x144E20DA0, None, "U09 search-count recompute (thunk 0x144e1b430)"),
    ("UpdateAlcoholStatus", 0x144DAB010, None, "U09 BCS_DrinkerStatusComponent update helper"),
    ("ResolveGameRuleAsset", 0x144E03A70, None, "U09 game rule resolver"),
    ("ProgressSubsystem", 0x144E1A2A0, None, "U01 progress subsystem accessor"),
    ("WriteToSave", 0x144E20EC0, None, "U01/U09 counterpart (covered by agent-58/60)"),
]

DESCRIPTORS = [
    ("BCS_SearchModeSubsystem", 0x1478FAF90, 20, 0x144D061C0),
    ("BCS_MainGameSubsystem", 0x1478E77D0, 62, 0x144D01BE0),
    ("BCS_MainGameRuleDataAsset", 0x1478E7960, 60, 0x144D040B0),
    ("BCS_DrinkerStatusComponent", 0x1478A5250, 31, 0x144CE8A90),
    ("BCS_Drinker", 0x1478AA500, 4, 0x144CE7A90),
    ("BCS_Drinker_Player", 0x1478B4F50, 1, 0x144CEB590),
    ("BCS_PlayerProgressSubsystem", 0x1478F6F40, 74, 0x144CFBA40),
]

# FProperty type-code values that carry a normal member offset; 0x4c is a
# bool bitfield (offset is bit-packed, not a byte offset).
PROP_F18 = {0x3: "IntProperty", 0x1E: "EnumProperty", 0xA: "FloatProperty/byte-adjacent",
            0x16: "StructProperty/Array", 0x17: "MapProperty", 0x1B: "MulticastDelegate",
            0x52: "ObjectProperty/WeakObjectProperty", 0xE: "ObjectProperty/ClassProperty",
            0x4C: "BoolProperty"}


KEY_BYTES = [
    ("Start f1f1 guard", 0x144E200FA, "80b9f101000000"),
    ("Start f1f0 clear", 0x144E20111, "c681f001000000"),
    ("Start param3 test", 0x144E20118, "84db"),
    ("Start bIsWon store", 0x144E20147, "40887770"),
    ("Start SEARCH_COUNT lea", 0x144E2017B, "488d1546cdb102"),
    ("Start TOILET_SEARCH lea", 0x144E2019F, "488d1542cdb102"),
    ("Start memmove call", 0x144E20379, "e8bd619b01"),
    ("Start terminal jmp", 0x144E203E5, "48ffa0f0020000"),
    ("Start resume guard set c8", 0x144E203EC, "889fc8000000"),
    ("Start count=1", 0x144E203FA, "c7477801000000"),
    ("Resume version guard", 0x144E1E070, "83782807"),
    ("Resume inprogress guard", 0x144E1E07A, "80b88002000000"),
    ("Resume first vt call", 0x144E1E08D, "ff90e8020000"),
    ("Resume flags word", 0x144E1E22B, "66c787f00100000101"),
    ("Resume Start call", 0x144E1E302, "e8e91d0000"),
    ("Resume clear f1_1", 0x144E1E30D, "4088b7f1010000"),
    ("Resume second vt call", 0x144E1E314, "ff90e8020000"),
    ("Resume success f1_2=0", 0x144E1E465, "c687f201000000"),
    ("ForceEnd load count", 0x144E1A026, "8b4178"),
    ("ForceEnd test jle", 0x144E1A02C, "85c07e49"),
    ("ForceEnd store 0", 0x144E1A036, "894b78"),
    ("ForceEnd bcast80", 0x144E1A042, "488d8b80000000"),
    ("ForceEnd bcasta0", 0x144E1A04E, "488d8ba0000000"),
    ("ForceEnd tail jmp", 0x144E1A074, "e987c4feff"),
    ("SearchResumed guard", 0x144D9289B, "80b8f001000000"),
    ("LoseSearch c8 guard", 0x144D9248B, "80b8c800000000"),
    ("LoseSearch 70 guard", 0x144D92494, "80787000"),
    ("OnUpdate f2 guard", 0x144E20DA6, "80b9f201000000"),
    ("OnUpdate 213 guard", 0x144E20DB6, "80b91302000000"),
    ("OnUpdate idiv", 0x144E20E45, "f7b908020000"),
    ("OnUpdate max load", 0x144E20E50, "8b8904020000"),
    ("OnUpdate cmovl", 0x144E20E58, "0f4cc8"),
    ("OnUpdate min1 cmovg", 0x144E20E62, "0f4fc1"),
    ("OnUpdate store74", 0x144E20E65, "894374"),
    ("OnUpdate store78", 0x144E20E68, "894378"),
    ("Status minss1", 0x144DAB059, "f30f5d0dd7b2b701"),
    ("Status state2", 0x144DAB072, "c683a001000002"),
    ("Status state1", 0x144DAB084, "c683a001000001"),
    ("Status state0", 0x144DAB098, "c683a001000000"),
]


def parse_props(pe: PEImage, rec: int, count: int) -> list[dict]:
    prarr = pe.u64(rec + 0x28)
    out = []
    for idx in range(count):
        p = pe.u64(prarr + idx * 8)
        if not p:
            break
        name = pe.cstr(pe.u64(p))
        f18 = pe.u64(p + 0x18)
        q30 = pe.u64(p + 0x30) or 0
        q38 = pe.u64(p + 0x38) or 0
        if f18 not in PROP_F18:
            continue
        # Map/array wrapper metadata entries point at offset 0 (q30 == 1) and
        # duplicate/support the real property record that follows them.
        if q30 == 1:
            continue
        item = {"index": idx, "name": name, "f18": f"0x{f18:x}",
                "type": PROP_F18[f18]}
        if f18 == 0x4C:
            item["offset"] = None
            item["note"] = "bool bitfield (bit index in FProperty metadata)"
        else:
            item["offset"] = f"0x{(q30 >> 16) & 0xFFFF:x}"
        if q38:
            item["type_class_ptr"] = f"0x{q38:x}"
        out.append(item)
    return out


def static_facts(pe: PEImage) -> dict:
    funcs = {}
    for name, entry, wrapper, role in FUNCS:
        b32 = pe.read(entry, 32)
        rec = {
            "impl_va": f"0x{entry:x}",
            "wrapper_va": f"0x{wrapper:x}" if wrapper else None,
            "role": role,
            "in_text": pe.is_text(entry),
            "entry32_hex": b32.hex(),
            "entry32_sha256": hashlib.sha256(b32).hexdigest(),
            "first_insns": [f"{i['mnemonic']} {i['op_str']}".strip()
                            for i in pe.disasm(entry, 4)],
        }
        if wrapper:
            rec["wrapper_first_insns"] = [
                f"{i['mnemonic']} {i['op_str']}".strip()
                for i in pe.disasm(wrapper, 5)]
        funcs[name] = rec
    descs = {}
    for name, rec_va, count, reg in DESCRIPTORS:
        props = parse_props(pe, rec_va, count)
        descs[name] = {
            "registration_record_va": f"0x{rec_va:x}",
            "class_registration_func_va": f"0x{reg:x}",
            "raw_property_slots_scanned": count,
            "offset_bearing_property_records": len(props),
            "note": "Raw descriptor slot array includes map/array metadata records (q30==1, no byte offset) and type codes outside the offset-bearing set; only records with a byte offset (or bool bitfield flag) are listed.",
            "properties": props,
        }
    constants = {
        "ratio_min_1_0": {"va": "0x146926338", "f32": pe.f32(0x146926338)},
        "alcohol_state_high_0_6": {"va": "0x146A129CC", "f32": pe.f32(0x146A129CC)},
        "alcohol_state_low_0_2": {"va": "0x1469698A0", "f32": pe.f32(0x1469698A0)},
        "ftext_SEARCH_COUNT": {"va": "0x14793CEC8", "text": pe.wstr(0x14793CEC8)},
        "ftext_TOILET_SEARCH": {"va": "0x14793CEE8", "text": pe.wstr(0x14793CEE8)},
        "fname_OnUpdateAlcohol": {"va": "0x14793CE00", "text": pe.cstr(0x14793CE00)},
        "func_0x144E200E0_skip": {"hex": pe.read(0x144E200E0, 8).hex()},
        "func_0x144D909E0_canrem": {"hex": pe.read(0x144D909E0, 8).hex()},
        "demo_build_0x144480680": {"hex": pe.read(0x144480680, 4).hex()},
    }
    strings_ok = {
        "SEARCH_COUNT_is_utf16": bool(pe.read(0x14793CEC8, 24) == "SEARCH_COUNT".encode("utf-16le")),
        "TOILET_SEARCH_is_utf16": bool(pe.read(0x14793CEE8, 26) == "TOILET_SEARCH".encode("utf-16le")),
        "OnUpdateAlcohol_is_ascii": bool(pe.cstr(0x14793CE00, 16) == "OnUpdateAlcohol"),
        "threshold_high_is_0_6f": bool(f32bits(0.6) == (struct.unpack("<I", pe.read(0x146A129CC, 4))[0])),
        "threshold_low_is_0_2f": bool(f32bits(0.2) == (struct.unpack("<I", pe.read(0x1469698A0, 4))[0])),
    }
    return {
        "schema": "p06_agent27_u01_u09_v1",
        "producer": "agent-27 (p06 helper)",
        "source_binary": {
            "path": str(DEFAULT_EXE),
            "size": pe.size,
            "sha256": pe.sha256,
            "image_base": f"0x{pe.image_base:x}",
            "entry_point": f"0x{pe.entry:x}",
            "size_of_image": pe.size_of_image,
            "sections": [{"name": s["name"], "va": f"0x{s['va']:x}",
                          "vsize": s["vsize"], "raw_off": s["raw_off"],
                          "raw_size": s["raw_size"]} for s in pe.sections],
        },
        "tool_versions": {
            "python": platform.python_version(),
            "capstone": capstone.__version__,
            "pefile": getattr(pefile, "__version__", "unknown"),
            "unicorn": unicorn.__version__,
        },
        "functions": funcs,
        "reflection_descriptors": descs,
        "key_instruction_bytes": [
            {"name": n, "va": f"0x{a:x}", "hex": pe.read(a, len(bytes.fromhex(h))).hex(),
             "expected_hex": h, "first_insn": pe.disasm(a, 1)[0] if pe.disasm(a, 1) else None}
            for n, a, h in KEY_BYTES
        ],
        "constants": constants,
        "string_and_constant_checks": strings_ok,
    }


def static_checks(pe: PEImage) -> list[dict]:
    checks = []

    def add(name, cond, detail):
        checks.append({"name": name, "passed": bool(cond), "detail": detail})

    add("exe_size", pe.size == EXPECTED_SIZE, pe.size)
    add("exe_sha256", pe.sha256 == EXPECTED_SHA256, pe.sha256)
    add("image_base", pe.image_base == 0x140000000, hex(pe.image_base))
    add("entry_point", pe.entry == 0x1467CB628, hex(pe.entry))
    for name, entry, wrapper, _ in FUNCS:
        add(f"{name}_impl_in_text", pe.is_text(entry), hex(entry))
        if wrapper:
            add(f"{name}_wrapper_in_text", pe.is_text(wrapper), hex(wrapper))
    add("skip_entry_bytes", pe.read(0x144E200E0, 8) == bytes.fromhex("c6815901000001c3"),
        pe.read(0x144E200E0, 8).hex())
    add("skip_wrapper_is_jmp", pe.read(0x144D2A485, 5)[0] == 0xE9,
        pe.read(0x144D2A485, 5).hex())
    add("forceend_wrapper_is_jmp", pe.read(0x144D1E145, 5)[0] == 0xE9,
        pe.read(0x144D1E145, 5).hex())
    add("demo_build_stub_false", pe.read(0x144480680, 4) == bytes.fromhex("32c0c3cc"),
        pe.read(0x144480680, 4).hex())
    add("f32_1_0", pe.f32(0x146926338) == 1.0, pe.read(0x146926338, 4).hex())
    add("f32_0_6_threshold", pe.f32(0x146A129CC) == bitsf32(f32bits(0.6)),
        pe.read(0x146A129CC, 4).hex())
    add("f32_0_2_threshold", pe.f32(0x1469698A0) == bitsf32(f32bits(0.2)),
        pe.read(0x1469698A0, 4).hex())
    add("SEARCH_COUNT_ftext", pe.wstr(0x14793CEC8) == "SEARCH_COUNT",
        pe.wstr(0x14793CEC8))
    add("TOILET_SEARCH_ftext", pe.wstr(0x14793CEE8) == "TOILET_SEARCH",
        pe.wstr(0x14793CEE8))
    add("OnUpdateAlcohol_fname", pe.cstr(0x14793CE00) == "OnUpdateAlcohol",
        pe.cstr(0x14793CE00))
    for n, a, h in KEY_BYTES:
        add(f"bytes_{n}", pe.read(a, len(bytes.fromhex(h))).hex() == h,
            pe.read(a, len(bytes.fromhex(h))).hex())
    # Key reflection field offsets (guards against descriptor misparse).
    d = {n: parse_props(pe, r, c) for n, r, c, _ in DESCRIPTORS}
    def find(cls, nm):
        return next((p for p in d[cls] if p["name"] == nm), None)
    for cls, nm, off in [
        ("BCS_SearchModeSubsystem", "MaxSearchCount", "0x74"),
        ("BCS_SearchModeSubsystem", "CurrentCanSearchCount", "0x78"),
        ("BCS_SearchModeSubsystem", "OnSearchCountChanged", "0x80"),
        ("BCS_SearchModeSubsystem", "OnMaxSearchCountChanged", "0x90"),
        ("BCS_SearchModeSubsystem", "OnSearchExhausted", "0xa0"),
        ("BCS_SearchModeSubsystem", "MainGamePlayer", "0x68"),
        ("BCS_MainGameSubsystem", "Player", "0xb0"),
        ("BCS_MainGameSubsystem", "Bartender", "0xb8"),
        ("BCS_MainGameSubsystem", "Board", "0x2a8"),
        ("BCS_MainGameSubsystem", "MainGameRule", "0x2d0"),
        ("BCS_MainGameRuleDataAsset", "MaxSearchAvailableCount", "0x204"),
        ("BCS_MainGameRuleDataAsset", "SearchAvailableCountDenominator", "0x208"),
        ("BCS_DrinkerStatusComponent", "AlcoholCurrent", "0x124"),
        ("BCS_DrinkerStatusComponent", "AlcoholPrevious", "0x128"),
        ("BCS_DrinkerStatusComponent", "AlcoholMax", "0x12c"),
        ("BCS_DrinkerStatusComponent", "AlcoholCurrentPercent", "0x130"),
        ("BCS_DrinkerStatusComponent", "AlcoholState", "0x1a0"),
        ("BCS_DrinkerStatusComponent", "OnUpdatedAlcohol", "0xd0"),
        ("BCS_Drinker", "DrinkerStatus", "0x340"),
        ("BCS_PlayerProgressSubsystem", "CurrentRound", "0x26c"),
        ("BCS_PlayerProgressSubsystem", "CurrentLevelWinCount", "0x274"),
        ("BCS_PlayerProgressSubsystem", "SaveData", "0x3d8"),
    ]:
        p = find(cls, nm)
        add(f"prop_{cls}_{nm}", bool(p and p.get("offset") == off),
            p.get("offset") if p else None)
    p = find("BCS_SearchModeSubsystem", "bIsWon")
    add("prop_bIsWon_bool", bool(p and p.get("f18") == "0x4c"), p)
    return checks

# ---------------------------------------------------------------------------
# Vector harness and reusable stub boundaries
# ---------------------------------------------------------------------------
def _add_stub(em: Emulator, va: int, name: str, fn=None, ret: int = 0, log: bool = True):
    """Install a stub; fn(uc, em, args, rec) may write memory and returns RAX override."""
    def h(uc, _em):
        args = _em.args4(uc)
        rec = {"stub": name, "va": f"0x{va:x}", "args": list(args)}
        _em.calls.append(rec)
        if fn is not None:
            r = fn(uc, _em, args, rec)
            if r is not None:
                return r
        return ret
    em.set_stub(va, h)


def _vtable(em, sm: int, entries: dict[int, object], log_name="vtable"):
    vt = em.alloc(0x320)
    em.w64(sm, vt)
    for off, handler in entries.items():
        def make(_off, _h):
            def h(uc, _em):
                rec = {"stub": f"{log_name}+0x{_off:x}", "va": f"0x{_off:x}", "args": []}
                _em.calls.append(rec)
                return _h(uc, _em, sm, rec)
            return h
        addr = em.new_tramp(make(off, handler))
        em.w64(vt + off, addr)
    return vt


def _seq_handler(vals):
    state = {"n": 0}
    def h(uc, em, sm, rec):
        n = state["n"]
        state["n"] += 1
        rec["call"] = n + 1
        rec["f1"] = em.r8(sm + 0x1F0)
        rec["f1_1"] = em.r8(sm + 0x1F1)
        rec["f1_2"] = em.r8(sm + 0x1F2)
        return vals[min(n, len(vals) - 1)]
    return h


def _basic_calls(em: Emulator, **cfg) -> dict:
    """Install the common engine boundary stubs; returns mutable config dict."""
    ctx = {
        "progress": cfg.get("progress", 0),
        "world": cfg.get("world", 0),
        "manager": cfg.get("manager", 0),
        "text_obj": cfg.get("text_obj", 0),
        "holder": cfg.get("holder", 0),
        "game_rule": cfg.get("game_rule", 0),
        "round_value": cfg.get("round_value", 12),
        "keep": cfg.get("keep", {}),
        "status_calls": cfg.get("status_calls", []),
        "weak_pack": cfg.get("weak_pack", True),
    }

    def progress_stub(uc, em, args, rec):
        rec["ret"] = ctx["progress"]
        return ctx["progress"]
    _add_stub(em, 0x144E1A2A0, "progress_accessor_0x144e1a2a0", progress_stub)

    def world_stub(uc, em, args, rec):
        rec["ret"] = ctx["world"]
        return ctx["world"]
    _add_stub(em, 0x142F07690, "world_accessor_0x142f07690", world_stub)

    def manager_stub(uc, em, args, rec):
        rec["ret"] = ctx["manager"]
        return ctx["manager"]
    _add_stub(em, 0x144D49B10, "maingame_subsystem_0x144d49b10", manager_stub)

    def textmgr_stub(uc, em, args, rec):
        rec["ret"] = ctx["text_obj"]
        return ctx["text_obj"]
    _add_stub(em, 0x144DE9EC0, "text_manager_resolve_0x144de9ec0", textmgr_stub)

    def ftext_stub(uc, em, args, rec):
        out, lit = args[0], args[1]
        rec["literal"] = em.pe.wstr(lit, 64)
        em.w64(out, 0x1111222233334444)
        em.w64(out + 8, 0)
        return out
    _add_stub(em, 0x141304720, "ftext_literal_0x141304720", ftext_stub)

    def display_stub(uc, em, args, rec):
        rec["text_mgr"] = args[0]
        rec["ftext_word"] = args[1]
        rec["flag"] = args[2]
        return 0
    _add_stub(em, 0x144DD9DE0, "display_text_0x144dd9de0", display_stub)

    def weak_valid(uc, em, args, rec):
        rec["ptr"] = args[0]
        rec["valid"] = bool(em.r64(args[0]))
        return 1 if em.r64(args[0]) else 0
    _add_stub(em, 0x141505FD0, "weak_valid_0x141505fd0", weak_valid)

    def weak_resolve(uc, em, args, rec):
        val = em.r64(args[0])
        rec["ptr"] = args[0]
        rec["ret"] = val
        return val
    _add_stub(em, 0x141504AA0, "weak_resolve_0x141504aa0", weak_resolve)

    def weak_pack(uc, em, args, rec):
        raw = em.r64(args[1])
        em.w64(args[0], raw)
        rec["raw"] = raw
        return 0
    _add_stub(em, 0x141502DF0, "weak_pack_0x141502df0", weak_pack)

    def keep(uc, em, args, rec):
        ent = args[0]
        val = bool(ctx["keep"].get(ent, True))
        rec["entry"] = ent
        rec["keep"] = val
        return 1 if val else 0
    _add_stub(em, 0x141504B00, "weak_keep_0x141504b00", keep)

    if cfg.get("stub_status", True):
        def status(uc, em, args, rec):
            rec["cfg"] = args[0]
            rec["value"] = s32(args[1])
            rec["preserve_prev"] = args[2] & 0xFF
            ctx["status_calls"].append((args[0], s32(args[1]), args[2] & 0xFF))
            return 0
        _add_stub(em, 0x144DAB010, "update_alcohol_status_0x144dab010", status)

    if cfg.get("stub_onupdate", True):
        def onupdate(uc, em, args, rec):
            rec["sm"] = args[0]
            return 0
        _add_stub(em, 0x144E20DA0, "on_update_alcohol_0x144e20da0", onupdate)

    def fname_stub(uc, em, args, rec):
        rec["text"] = em.pe.cstr(args[1], 64)
        em.w64(args[0], 0xAABBCCDD00000001)
        return args[0]
    _add_stub(em, 0x141304350, "fname_from_string_0x141304350", fname_stub)

    def delegate_bcast(uc, em, args, rec):
        rec["delegate"] = args[0]
        rec["obj"] = args[1]
        rec["fname"] = args[2]
        return 0
    _add_stub(em, 0x144C9B3C0, "delegate_broadcast_0x144c9b3c0", delegate_bcast)

    def memmove_stub(uc, em, args, rec):
        dst, src, n = args[0], args[1], args[2]
        data = bytes(uc.mem_read(src, n))
        uc.mem_write(dst, data)
        rec["dst"], rec["src"], rec["len"] = dst, src, n
        return dst
    _add_stub(em, 0x1467D653B, "memmove_0x1467d653b", memmove_stub)

    def shrink_stub(uc, em, args, rec):
        # rcx=elem size, rdx=align, r8=&array, r9=count, arg5=&capacity
        rsp = uc.reg_read(UC_X86_REG_RSP)
        rec["elem_size"], rec["align"], rec["array"], rec["new_count"] = args[0], args[1], args[2], args[3]
        rec["cap_slot"] = struct.unpack("<Q", bytes(uc.mem_read(rsp + 0x28, 8)))[0]
        return 0
    _add_stub(em, 0x14113FD70, "array_shrink_0x14113fd70", shrink_stub)

    def gc_stub(uc, em, args, rec):
        return 0
    _add_stub(em, 0x14141A2A0, "gc_keepalive_0x14141a2a0", gc_stub)

    def game_rule_stub(uc, em, args, rec):
        rec["ret"] = ctx["game_rule"]
        return ctx["game_rule"]
    _add_stub(em, 0x144E03A70, "game_rule_asset_0x144e03a70", game_rule_stub)

    def broadcast_stub(uc, em, args, rec):
        rdx = args[1]
        rec["delegate"] = args[0]
        rec["old_dword"] = s32(em.r32(rdx))
        rec["new_dword"] = s32(em.r32(rdx + 4))
        rec["value64"] = em.r64(rdx)
        return 0
    _add_stub(em, 0x142302EB0, "delegate_broadcast_pair_0x142302eb0", broadcast_stub)
    ctx["em"] = em
    return ctx


def _log1(em, va, name, uc):
    args = em.args4(uc)
    rec = {"stub": name, "va": f"0x{va:x}", "args": list(args)}
    em.calls.append(rec)
    return rec


def run_vector(emu: Emulator, vid: str, group: str, fn_name: str, entry_va: int,
               desc: str, setup) -> dict:
    emu.prepare()
    spec = setup(emu)
    regs = spec.get("regs", {})
    rax = emu.run(entry_va, rcx=regs.get("rcx", 0), rdx=regs.get("rdx", 0),
                  r8=regs.get("r8", 0), r9=regs.get("r9", 0))
    checks_out = []
    failures = []
    for cname, expected, getter in spec["checks"]:
        if callable(expected):
            expected = expected(spec)
        expected = _jsonable(expected)
        try:
            actual = getter(emu, rax, spec)
            actual = _jsonable(actual)
        except Exception as exc:
            actual = f"ERROR: {exc}"
        passed = (actual == expected)
        checks_out.append({"name": cname, "expected": _jsonable(expected),
                           "actual": actual, "passed": passed})
        if not passed:
            failures.append(f"{cname}: expected {expected!r}, got {actual!r}")
    rec = {
        "id": vid, "group": group, "fn": fn_name, "entry_va": f"0x{entry_va:x}",
        "wrapper_va": f"0x{spec['wrapper_va']:x}" if spec.get("wrapper_va") else None,
        "description": desc,
        "inputs": spec.get("inputs", {}),
        "stub_boundaries": sorted({c["stub"] for c in emu.calls}),
        "stub_call_count": len(emu.calls),
        "calls": emu.calls,
        "checks": checks_out,
        "passed": not failures and rax is not None,
        "failures": failures,
    }
    if failures:
        raise AssertionError(f"{vid}: " + "; ".join(failures))
    return rec


def _jsonable(v):
    if isinstance(v, (bytes, bytearray)):
        return v.hex()
    if isinstance(v, tuple):
        return [_jsonable(x) for x in v]
    if isinstance(v, list):
        return [_jsonable(x) for x in v]
    return v


def calls_named(em: Emulator, name: str) -> list[dict]:
    return [c for c in em.calls if c["stub"] == name]


def first_call(em: Emulator, name: str) -> dict:
    cs = calls_named(em, name)
    return cs[0] if cs else {}


def _boot_sm(em: Emulator, entries=None):
    sm = em.alloc(0x400)
    _vtable(em, sm, entries or {0x2F0: lambda uc, em, sm, rec: 0x2222})
    return sm


def _calls_seq(em: Emulator, name: str, key: str = "literal"):
    return [c.get(key) for c in calls_named(em, name)]

# ---------------------------------------------------------------------------
# U01 vectors: CanResumeFromSave / Start
# ---------------------------------------------------------------------------
def make_can_resume_vectors(emu: Emulator) -> list[dict]:
    out = []
    def setup(progress=1, save=1, version=7, inprog=1):
        em = emu
        p = em.alloc(0x500) if progress else 0
        s = em.alloc(0x400) if save else 0
        if p:
            em.w64(p + 0x3D8, s)
        if s:
            em.w32(s + 0x28, version)
            em.w8(s + 0x280, inprog)
        _basic_calls(em, progress=p)
        return {"regs": {"rcx": 0x1234}, "progress": p, "save": s,
                "inputs": {"progress_present": bool(progress), "save_present": bool(save),
                           "save_version": version, "save_bInProgress": inprog},
                "checks": [
                    ("rax_bool", 0, lambda em, rax, sp: rax & 0xFF),
                    ("progress_calls", 1, lambda em, rax, sp: len(calls_named(em, "progress_accessor_0x144e1a2a0"))),
                ]}
    # body ignores rcx except passing to progress accessor
    for vid, cfg, exp in [
        ("canresume_progress_null", dict(progress=0), 0),
        ("canresume_save_null", dict(progress=1, save=0), 0),
        ("canresume_version_6", dict(progress=1, save=1, version=6, inprog=1), 0),
        ("canresume_inprogress_0", dict(progress=1, save=1, version=7, inprog=0), 0),
        ("canresume_true", dict(progress=1, save=1, version=7, inprog=1), 1),
        ("canresume_version_8_true", dict(progress=1, save=1, version=8, inprog=1), 1),
    ]:
        def mk(cfg=cfg, exp=exp):
            def s(em):
                sp = setup(**cfg)
                sp["checks"][0] = ("rax_bool", exp, lambda em, rax, sp: rax & 0xFF)
                if not cfg.get("progress", 0):
                    sp["checks"][1] = ("progress_calls", 1, lambda em, rax, sp: len(calls_named(em, "progress_accessor_0x144e1a2a0")))
                return sp
            return s
        out.append(run_vector(emu, vid, "U01_canresume", "CanResumeFromSave", 0x144E181A0,
                              "CanResumeFromSave body save/version/in-progress guard", mk()))
    # wrapper: frame code bump + bool write-through
    def sw(em):
        p = em.alloc(0x500); s = em.alloc(0x400)
        em.w64(p + 0x3D8, s); em.w32(s + 0x28, 7); em.w8(s + 0x280, 1)
        frame = em.alloc(0x100); em.w64(frame + 0x20, 0x1000)
        outbyte = em.alloc(0x10); em.w8(outbyte, 0xAA)
        _basic_calls(em, progress=p)
        return {"regs": {"rcx": 0x1234, "rdx": frame, "r8": outbyte}, "wrapper_va": 0x144D1CD00,
                "frame": frame, "outbyte": outbyte,
                "inputs": {"frame_code_before": 0x1000, "save_version": 7, "save_bInProgress": 1},
                "checks": [
                    ("rax_bool", 1, lambda em, rax, sp: rax & 0xFF),
                    ("result_byte", 1, lambda em, rax, sp: em.r8(sp["outbyte"])),
                    ("frame_code_after", 0x1001, lambda em, rax, sp: em.r64(sp["frame"] + 0x20)),
                ]}
    out.append(run_vector(emu, "canresume_wrapper_forward", "U01_canresume", "CanResumeFromSave",
                          0x144D1CD00, "UFunction wrapper 0x144d1cd00 bumps frame code and stores bool", sw))
    return out


def _start_setup(em: Emulator, *, f1f1=0, f1f0=0, p2=0, p3=0, progress=False, world=False,
                 manager=False, text=False, text_obj=None, player=False, cfg=False, entries=None,
                 old74=9, old78=9, c8=0, set78=None):
    sm = _boot_sm(em, {0x2F0: lambda uc, em, sm, rec: 0x2222})
    em.w8(sm + 0x1F1, f1f1)
    em.w8(sm + 0x1F0, f1f0)
    em.w8(sm + 0xC8, c8)
    em.w32(sm + 0x74, old74)
    em.w32(sm + 0x78, old78 if set78 is None else set78)
    p = em.alloc(0x600) if progress else 0
    if p:
        em.w8(p + 0x41C, 7); em.w8(p + 0x1B7, 7)
    w = em.alloc(0x300) if world else 0
    if w and text:
        em.w64(w + 0x228, 0x9999)
    m = em.alloc(0x300) if manager else 0
    player_ptr = 0
    cfg_ptr = 0
    keep = {}
    if player:
        player_ptr = em.alloc(0x380)
    if cfg:
        cfg_ptr = em.alloc(0x200)
        base = 0
        if entries:
            base = em.alloc(len(entries) * 0x10)
            keep = {}
            for i, spec in enumerate(entries):
                ent = base + i * 0x10
                weak = sm if spec.get("self") else (0x7000 + i)
                em.w64(ent, weak)
                em.w64(ent + 8, spec.get("flag", 0x111))
                if spec.get("keep") is True:
                    keep[ent] = True
                elif spec.get("keep") is False:
                    keep[ent] = False
        em.w64(cfg_ptr + 0xD0, base)
        em.w32(cfg_ptr + 0xD8, len(entries or []))
        em.w32(cfg_ptr + 0xDC, len(entries or []))
    else:
        keep = {}
    if player_ptr:
        em.w64(player_ptr + 0x340, cfg_ptr)
    if m:
        em.w64(m + 0xB0, player_ptr)
        em.w64(m + 0xB8, 0)
    text_manager_ret = (0x4444 if text else 0) if text_obj is None else text_obj
    ctx = _basic_calls(em, progress=p, world=w, manager=m,
                       text_obj=text_manager_ret, keep=keep)
    return {"regs": {"rcx": sm, "rdx": p2, "r8": p3}, "sm": sm, "progress": p,
            "world": w, "manager": m, "player": player_ptr, "cfg": cfg_ptr, "ctx": ctx,
            "keep": keep}


def make_start_vectors(emu: Emulator) -> list[dict]:
    out = []
    def add(vid, desc, cfg, check_extra):
        def setup(em):
            sp = _start_setup(em, **cfg)
            sm, p, w, m, cfgp = sp["sm"], sp["progress"], sp["world"], sp["manager"], sp["cfg"]
            base_checks = [
                ("terminal_vtable_calls", 1,
                 lambda em, rax, sp: len([c for c in em.calls if c["stub"] == "vtable+0x2f0"])),
                ("terminal_rax", 0x2222, lambda em, rax, sp: rax),
            ]
            sp["checks"] = base_checks + check_extra(em, sp)
            sp["inputs"] = {"f1f1": cfg.get("f1f1", 0), "f1f0": cfg.get("f1f0", 0),
                            "param2_dl": cfg.get("p2", 0), "param3_r8b": cfg.get("p3", 0),
                            "progress": bool(p), "world": bool(w), "manager": bool(m),
                            "text": cfg.get("text", False), "player": bool(sp["player"]),
                            "cfg": bool(cfgp), "old74": cfg.get("old74", 9),
                            "old78": cfg.get("old78", 9), "c8_initial": cfg.get("c8", 0)}
            return sp
        out.append(run_vector(emu, vid, "U01_start", "Start", 0x144E200F0, desc, setup))

    add("start_guard_f1f1_param3_true",
        "When resume-in-progress flag sm+0x1f1!=0 and Param3==1: set c8=1, count=1, return via vtable+0x2f0; no world/onupdate/status",
        dict(f1f1=1, f1f0=5, p2=0, p3=1, progress=True, world=True, manager=True, player=True, cfg=True, set78=7),
        lambda em, sp: [
            ("f1f1", 1, lambda em, rax, sp: em.r8(sp["sm"] + 0x1F1)),
            ("f1f0_unchanged", 5, lambda em, rax, sp: em.r8(sp["sm"] + 0x1F0)),
            ("c8", 1, lambda em, rax, sp: em.r8(sp["sm"] + 0xC8)),
            ("count78", 1, lambda em, rax, sp: em.r32(sp["sm"] + 0x78)),
            ("bIsWon70", 0, lambda em, rax, sp: em.r8(sp["sm"] + 0x70)),
            ("progress_not_called", 0, lambda em, rax, sp: len(calls_named(em, "progress_accessor_0x144e1a2a0"))),
            ("world_not_called", 0, lambda em, rax, sp: len(calls_named(em, "world_accessor_0x142f07690"))),
            ("onupdate_not_called", 0, lambda em, rax, sp: len(calls_named(em, "on_update_alcohol_0x144e20da0"))),
            ("status_not_called", 0, lambda em, rax, sp: len(calls_named(em, "update_alcohol_status_0x144dab010"))),
        ])
    add("start_guard_f1f1_param3_false_branch",
        "sm+0x1f1!=0 with Param3==0: c8=0, bIsWon=Param2=1, skip text block because f1f1!=0, manager null -> terminal",
        dict(f1f1=1, f1f0=5, p2=1, p3=0, world=False, manager=False, set78=7),
        lambda em, sp: [
            ("f1f1", 1, lambda em, rax, sp: em.r8(sp["sm"] + 0x1F1)),
            ("f1f0_unchanged", 5, lambda em, rax, sp: em.r8(sp["sm"] + 0x1F0)),
            ("c8", 0, lambda em, rax, sp: em.r8(sp["sm"] + 0xC8)),
            ("bIsWon70", 1, lambda em, rax, sp: em.r8(sp["sm"] + 0x70)),
            ("count78_unchanged", 7, lambda em, rax, sp: em.r32(sp["sm"] + 0x78)),
            ("progress_not_called", 0, lambda em, rax, sp: len(calls_named(em, "progress_accessor_0x144e1a2a0"))),
            ("world_calls", 1, lambda em, rax, sp: len(calls_named(em, "world_accessor_0x142f07690"))),
            ("manager_calls", 1, lambda em, rax, sp: len(calls_named(em, "maingame_subsystem_0x144d49b10"))),
            ("text_literals", [], lambda em, rax, sp: _calls_seq(em, "ftext_literal_0x141304720")),
        ])
    add("start_f1f0_param3_true",
        "fresh search (f1f1==0) with Param3==1: clear f1f0, c8=1, count=1, return via vtable+0x2f0 before world/onupdate",
        dict(f1f1=0, f1f0=1, p2=1, p3=1, progress=True, world=True, manager=True, player=True, cfg=True, set78=5),
        lambda em, sp: [
            ("f1f0_cleared", 0, lambda em, rax, sp: em.r8(sp["sm"] + 0x1F0)),
            ("c8", 1, lambda em, rax, sp: em.r8(sp["sm"] + 0xC8)),
            ("count78", 1, lambda em, rax, sp: em.r32(sp["sm"] + 0x78)),
            ("bIsWon70_unchanged", 0, lambda em, rax, sp: em.r8(sp["sm"] + 0x70)),
            ("progress_not_called", 0, lambda em, rax, sp: len(calls_named(em, "progress_accessor_0x144e1a2a0"))),
            ("onupdate_not_called", 0, lambda em, rax, sp: len(calls_named(em, "on_update_alcohol_0x144e20da0"))),
        ])
    add("start_f1f0_progress_null",
        "fresh search, Param3==0, progress subsystem missing: f1f0=0, c8=0, bIsWon=1, proceeds to world/manager (null) then terminal",
        dict(f1f1=0, f1f0=1, p2=1, p3=0, progress=False, world=False, manager=False),
        lambda em, sp: [
            ("f1f0_cleared", 0, lambda em, rax, sp: em.r8(sp["sm"] + 0x1F0)),
            ("c8", 0, lambda em, rax, sp: em.r8(sp["sm"] + 0xC8)),
            ("bIsWon70", 1, lambda em, rax, sp: em.r8(sp["sm"] + 0x70)),
            ("progress_calls", 1, lambda em, rax, sp: len(calls_named(em, "progress_accessor_0x144e1a2a0"))),
            ("world_calls", 2, lambda em, rax, sp: len(calls_named(em, "world_accessor_0x142f07690"))),
            ("manager_calls", 1, lambda em, rax, sp: len(calls_named(em, "maingame_subsystem_0x144d49b10"))),
            ("onupdate_not_called", 0, lambda em, rax, sp: len(calls_named(em, "on_update_alcohol_0x144e20da0"))),
        ])
    add("start_happy_param2_false_texts_and_status",
        "fresh search, Param2=0: progress+0x41c cleared, bIsWon=0, texts SEARCH_COUNT+TOILET_SEARCH, player weak set, status update (cfg,0,0), OnUpdateAlcohol, delegate cleanup broadcast",
        dict(f1f1=0, f1f0=1, p2=0, p3=0, progress=True, world=True, manager=True, text=True, player=True, cfg=True, entries=[]),
        lambda em, sp: [
            ("f1f0_cleared", 0, lambda em, rax, sp: em.r8(sp["sm"] + 0x1F0)),
            ("c8", 0, lambda em, rax, sp: em.r8(sp["sm"] + 0xC8)),
            ("bIsWon70", 0, lambda em, rax, sp: em.r8(sp["sm"] + 0x70)),
            ("progress_41c", 0, lambda em, rax, sp: em.r8(sp["progress"] + 0x41C)),
            ("progress_1b7_untouched", 7, lambda em, rax, sp: em.r8(sp["progress"] + 0x1B7)),
            ("sm68_player", lambda sp: sp["player"], lambda em, rax, sp: em.r64(sp["sm"] + 0x68)),
            ("text_literals", ["SEARCH_COUNT", "TOILET_SEARCH"], lambda em, rax, sp: _calls_seq(em, "ftext_literal_0x141304720")),
            ("display_calls", 2, lambda em, rax, sp: len(calls_named(em, "display_text_0x144dd9de0"))),
            ("display_first_text_mgr", lambda sp: 0x4444, lambda em, rax, sp: first_call(em, "display_text_0x144dd9de0").get("text_mgr")),
            ("status_calls", lambda sp: [(sp["cfg"], 0, 0)], lambda em, rax, sp: sp["ctx"]["status_calls"]),
            ("status_calls_count", 1, lambda em, rax, sp: len(calls_named(em, "update_alcohol_status_0x144dab010"))),
            ("onupdate_calls", 1, lambda em, rax, sp: len(calls_named(em, "on_update_alcohol_0x144e20da0"))),
            ("fname_literal", ["OnUpdateAlcohol"], lambda em, rax, sp: _calls_seq(em, "fname_from_string_0x141304350", "text")),
            ("delegate_final_broadcast", 1, lambda em, rax, sp: len(calls_named(em, "delegate_broadcast_0x144c9b3c0"))),
            ("delegate_bcast_rcx", lambda sp: sp["cfg"] + 0xD0, lambda em, rax, sp: first_call(em, "delegate_broadcast_0x144c9b3c0").get("delegate")),
            ("delegate_bcast_rdx", lambda sp: sp["sm"], lambda em, rax, sp: first_call(em, "delegate_broadcast_0x144c9b3c0").get("obj")),
            ("array_shrink_calls", 0, lambda em, rax, sp: len(calls_named(em, "array_shrink_0x14113fd70"))),
        ])
    add("start_happy_param2_true_only_search_count",
        "fresh search, Param2=1: bIsWon=1, only SEARCH_COUNT text, status update skipped because bIsWon!=0, OnUpdateAlcohol + cleanup still run",
        dict(f1f1=0, f1f0=0, p2=1, p3=0, progress=True, world=True, manager=True, text=True, player=True, cfg=True, entries=[]),
        lambda em, sp: [
            ("bIsWon70", 1, lambda em, rax, sp: em.r8(sp["sm"] + 0x70)),
            ("text_literals", ["SEARCH_COUNT"], lambda em, rax, sp: _calls_seq(em, "ftext_literal_0x141304720")),
            ("display_calls", 1, lambda em, rax, sp: len(calls_named(em, "display_text_0x144dd9de0"))),
            ("status_not_called", 0, lambda em, rax, sp: len(calls_named(em, "update_alcohol_status_0x144dab010"))),
            ("onupdate_calls", 1, lambda em, rax, sp: len(calls_named(em, "on_update_alcohol_0x144e20da0"))),
            ("delegate_final_broadcast", 1, lambda em, rax, sp: len(calls_named(em, "delegate_broadcast_0x144c9b3c0"))),
        ])
    add("start_world_null",
        "fresh search, Param2=1, world accessor returns null: no text/manager/status/onupdate, terminal via vtable+0x2f0",
        dict(f1f1=0, p2=1, p3=0, progress=True, world=False, manager=False),
        lambda em, sp: [
            ("bIsWon70", 1, lambda em, rax, sp: em.r8(sp["sm"] + 0x70)),
            ("progress_41c", 0, lambda em, rax, sp: em.r8(sp["progress"] + 0x41C)),
            ("world_calls", 2, lambda em, rax, sp: len(calls_named(em, "world_accessor_0x142f07690"))),
            ("manager_calls", 1, lambda em, rax, sp: len(calls_named(em, "maingame_subsystem_0x144d49b10"))),
            ("text_literals", [], lambda em, rax, sp: _calls_seq(em, "ftext_literal_0x141304720")),
            ("onupdate_not_called", 0, lambda em, rax, sp: len(calls_named(em, "on_update_alcohol_0x144e20da0"))),
        ])
    add("start_text_manager_null",
        "world has +0x228 text surface input but text manager resolver returns null: no display calls, flow continues to manager null and terminal",
        dict(f1f1=0, p2=1, p3=0, progress=True, world=True, text=True, text_obj=0, manager=False),
        lambda em, sp: [
            ("world_calls", 3, lambda em, rax, sp: len(calls_named(em, "world_accessor_0x142f07690"))),
            ("text_literals", [], lambda em, rax, sp: _calls_seq(em, "ftext_literal_0x141304720")),
            ("display_calls", 0, lambda em, rax, sp: len(calls_named(em, "display_text_0x144dd9de0"))),
            ("manager_calls", 1, lambda em, rax, sp: len(calls_named(em, "maingame_subsystem_0x144d49b10"))),
            ("onupdate_not_called", 0, lambda em, rax, sp: len(calls_named(em, "on_update_alcohol_0x144e20da0"))),
        ])
    add("start_manager_null",
        "world and text manager present, main-game subsystem resolver returns null: no weak pack/status/onupdate, terminal after text display",
        dict(f1f1=0, p2=1, p3=0, progress=True, world=True, text=True, manager=False),
        lambda em, sp: [
            ("display_calls", 1, lambda em, rax, sp: len(calls_named(em, "display_text_0x144dd9de0"))),
            ("weak_pack_not_called", 0, lambda em, rax, sp: len(calls_named(em, "weak_pack_0x141502df0"))),
            ("status_not_called", 0, lambda em, rax, sp: len(calls_named(em, "update_alcohol_status_0x144dab010"))),
            ("onupdate_not_called", 0, lambda em, rax, sp: len(calls_named(em, "on_update_alcohol_0x144e20da0"))),
        ])
    # cleanup loop vector
    ent_spec = [
        {"self": False, "flag": 0x111, "keep": True},
        {"self": True, "flag": 0x222},
        {"self": False, "flag": 0, "keep": True},
        {"self": False, "flag": 0x333, "keep": False},
        {"self": False, "flag": 0x444, "keep": True},
    ]
    def setup_cleanup(em):
        sp = _start_setup(em, f1f1=0, p2=1, p3=0, progress=True, world=True,
                          manager=True, player=True, cfg=True, entries=ent_spec)
        sm, cfgp = sp["sm"], sp["cfg"]
        base = em.r64(cfgp + 0xD0)
        # capture pre-shrink count snapshots in the stub log by reading later final memory
        sp["base"] = base
        checks = [
            ("count_final", 2, lambda em, rax, sp: em.r32(sp["cfg"] + 0xD8)),
            ("entry0_kept", [0x7000, 0x111], lambda em, rax, sp: [em.r64(sp["base"]), em.r64(sp["base"] + 8)]),
            ("entry1_kept_moved_from_index4", [0x7004, 0x444], lambda em, rax, sp: [em.r64(sp["base"] + 0x10), em.r64(sp["base"] + 0x18)]),
            ("memmove_calls", 3, lambda em, rax, sp: len(calls_named(em, "memmove_0x1467d653b"))),
            ("shrink_calls", 3, lambda em, rax, sp: len(calls_named(em, "array_shrink_0x14113fd70"))),
            ("shrink_new_counts", [4, 3, 2], lambda em, rax, sp: [c["new_count"] for c in calls_named(em, "array_shrink_0x14113fd70")]),
            ("shrink_elem_sizes", [0x10, 0x10, 0x10], lambda em, rax, sp: [c["elem_size"] for c in calls_named(em, "array_shrink_0x14113fd70")]),
            ("keep_calls", 3, lambda em, rax, sp: len(calls_named(em, "weak_keep_0x141504b00"))),
            ("final_delegate_broadcast", 1, lambda em, rax, sp: len(calls_named(em, "delegate_broadcast_0x144c9b3c0"))),
            ("onupdate_calls", 1, lambda em, rax, sp: len(calls_named(em, "on_update_alcohol_0x144e20da0"))),
            ("status_not_called_because_won", 0, lambda em, rax, sp: len(calls_named(em, "update_alcohol_status_0x144dab010"))),
        ]
        sp["checks"] = checks
        sp["inputs"] = {"entries": 5, "removal_rules": "resolve==sm OR entry+8==0 OR keep(entry,1)==false"}
        return sp
    out.append(run_vector(emu, "start_cleanup_remove_loop", "U01_start", "Start",
                          0x144E200F0, "Delegate cfg+0xd0 backward compaction: remove self, null-validity, keep-false; memmove/shrink calls and final count", setup_cleanup))
    # keep vector
    def setup_keep(em):
        specs = [{"self": False, "flag": 0x111, "keep": True}, {"self": False, "flag": 0x222, "keep": True}]
        sp = _start_setup(em, f1f1=0, p2=0, p3=0, progress=True, world=True,
                          manager=True, player=True, cfg=True, entries=specs)
        sp["checks"] = [
            ("count_kept", 2, lambda em, rax, sp: em.r32(sp["cfg"] + 0xD8)),
            ("memmove_not_called", 0, lambda em, rax, sp: len(calls_named(em, "memmove_0x1467d653b"))),
            ("shrink_not_called", 0, lambda em, rax, sp: len(calls_named(em, "array_shrink_0x14113fd70"))),
            ("keep_calls", 2, lambda em, rax, sp: len(calls_named(em, "weak_keep_0x141504b00"))),
            ("final_delegate_broadcast", 1, lambda em, rax, sp: len(calls_named(em, "delegate_broadcast_0x144c9b3c0"))),
        ]
        sp["inputs"] = {"entries": 2, "all_kept": True}
        return sp
    out.append(run_vector(emu, "start_cleanup_all_kept", "U01_start", "Start",
                          0x144E200F0, "Delegate cleanup keeps all valid entries: no memmove/shrink, final broadcast still runs", setup_keep))
    # cfgs missing
    def setup_nocfg(em):
        sp = _start_setup(em, f1f1=0, p2=0, p3=0, progress=True, world=True,
                          manager=True, player=True, cfg=False)
        sp["checks"] = [
            ("sm68_player", sp["player"], lambda em, rax, sp: em.r64(sp["sm"] + 0x68)),
            ("weak_pack_called", 1, lambda em, rax, sp: len(calls_named(em, "weak_pack_0x141502df0"))),
            ("status_not_called", 0, lambda em, rax, sp: len(calls_named(em, "update_alcohol_status_0x144dab010"))),
            ("onupdate_called", 1, lambda em, rax, sp: len(calls_named(em, "on_update_alcohol_0x144e20da0"))),
            ("delegate_broadcast_not_called", 0, lambda em, rax, sp: len(calls_named(em, "delegate_broadcast_0x144c9b3c0"))),
        ]
        sp["inputs"] = {"manager": True, "player": True, "cfg": False}
        return sp
    out.append(run_vector(emu, "start_player_cfg_null", "U01_start", "Start",
                          0x144E200F0, "Player weak set but DrinkerStatus cfg (+0x340) null: no status update and no delegate cleanup", setup_nocfg))
    return out

# ---------------------------------------------------------------------------
# U01 vectors: ResumeFromSave
# ---------------------------------------------------------------------------
def _resume_setup(em: Emulator, *, progress=True, save=True, version=7, inprog=1, won=1,
                  vseq=(0, 1), arr1_count=2, arr2_count=1, world=True, manager=True,
                  player=True, bart=True, board=True, old74=11, old78=22,
                  round_value=12, win_count=5, init_flags=(0, 0, 0)):
    sm = em.alloc(0x500)
    vt = _vtable(em, sm, {0x2E8: _seq_handler(list(vseq)),
                          0x2F0: lambda uc, em, sm, rec: 0x2222})
    em.w32(sm + 0x74, old74); em.w32(sm + 0x78, old78)
    em.w8(sm + 0x1F0, init_flags[0]); em.w8(sm + 0x1F1, init_flags[1]); em.w8(sm + 0x1F2, init_flags[2])
    em.w8(sm + 0x211, 0x7A); em.w8(sm + 0x212, 0x7B)

    p = em.alloc(0x700) if progress else 0
    s = em.alloc(0x500) if save else 0
    if p:
        em.w32(p + 0x26C, 3); em.w32(p + 0x274, win_count)
        em.w8(p + 0x41C, 7); em.w8(p + 0x1B7, 7)
        em.w64(p + 0x3D8, s)
    src1 = src2 = 0
    if s:
        em.w32(s + 0x28, version); em.w8(s + 0x280, inprog); em.w8(s + 0x281, won)
        em.w32(s + 0x284, 0xA1); em.w32(s + 0x288, 0xB2)
        em.w32(s + 0x28C, 4); em.w32(s + 0x290, 9)
        if arr1_count:
            src1 = em.alloc(arr1_count * 0x10 + 0x10)
            for i in range(arr1_count):
                em.w64(src1 + i * 0x10, 0xE100 + i); em.w64(src1 + i * 0x10 + 8, 0xE200 + i)
        if arr2_count:
            src2 = em.alloc(arr2_count * 0x14 + 0x10)
            for i in range(arr2_count * 0x14):
                em.w8(src2 + i, (0x30 + i) & 0xFF)
        em.w64(s + 0x298, src1); em.w32(s + 0x2A0, arr1_count); em.w32(s + 0x2A4, arr1_count)
        em.w64(s + 0x2A8, 0x1122334455667788); em.w8(s + 0x2B0, 0x5A)
        em.w64(s + 0x2B8, src2); em.w32(s + 0x2C0, arr2_count); em.w32(s + 0x2C4, arr2_count)
        em.w8(s + 0x2C8, 0x31); em.w8(s + 0x2C9, 0x32)
    w = em.alloc(0x300) if world else 0
    m = em.alloc(0x400) if manager else 0
    pptr = bptr = 0
    pcfg = bcfg = 0
    if player:
        pptr = em.alloc(0x380); pcfg = em.alloc(0x180); em.w64(pptr + 0x340, pcfg)
    if bart:
        bptr = em.alloc(0x380); bcfg = em.alloc(0x180); em.w64(bptr + 0x340, bcfg)
    board_ptr = em.alloc(0x200) if board else 0
    if m:
        em.w64(m + 0xB0, pptr); em.w64(m + 0xB8, bptr); em.w64(m + 0x2A8, board_ptr)
    ctx = _basic_calls(em, progress=p, world=w, manager=m, round_value=round_value)

    # local TArray allocator 0x14115d520: rcx=elem_size, edx=4, r8d=count, r9=0,
    # [rsp+0x28]=&ptr, [rsp+0x30]=count, [rsp+0x38]=&cap/out.
    def alloc_stub(uc, _em, args, rec):
        rsp = uc.reg_read(UC_X86_REG_RSP)
        ptr_slot = struct.unpack("<Q", bytes(uc.mem_read(rsp + 0x28, 8)))[0]
        count_arg = struct.unpack("<I", bytes(uc.mem_read(rsp + 0x30, 4)))[0]
        cap_slot = struct.unpack("<Q", bytes(uc.mem_read(rsp + 0x38, 8)))[0]
        ptr = (_em._fp_next + 0x0F) & ~0x0F
        _em._fp_next = ptr + max(args[2] * args[0], 0x100)
        _em.w64(ptr_slot, ptr)
        _em.w32(cap_slot, count_arg)
        rec.update({"elem_size": args[0], "align": args[1], "count": args[2],
                    "ptr_slot": ptr_slot, "count_arg": count_arg, "cap_slot": cap_slot,
                    "allocated_ptr": ptr})
        return 0
    _add_stub(em, 0x14115D520, "array_alloc_local_0x14115d520", alloc_stub)

    def memcpy_stub(uc, _em, args, rec):
        dst, src, n = args[0], args[1], args[2]
        data = bytes(uc.mem_read(src, n))
        uc.mem_write(dst, data)
        rec.update({"dst": dst, "src": src, "len": n, "copied_sha256": hashlib.sha256(data).hexdigest()})
        return dst
    _add_stub(em, 0x1467D6535, "memcpy_0x1467d6535", memcpy_stub)

    def round_stub(uc, _em, args, rec):
        rec["progress"] = args[0]
        rec["round"] = ctx["round_value"]
        return ctx["round_value"]
    _add_stub(em, 0x144E0A7A0, "progress_round_getter_0x144e0a7a0", round_stub)

    def level_stub(uc, _em, args, rec):
        rec["manager"] = args[0]; rec["level_in"] = s32(args[1])
        return (s32(args[1]) + 1000) & MASK32
    _add_stub(em, 0x144DF1330, "bartender_level_resolve_0x144df1330", level_stub)

    def set_level_stub(uc, _em, args, rec):
        rec["status"] = args[0]; rec["level"] = s32(args[1])
        return 0
    _add_stub(em, 0x144DAAFA0, "bartender_level_set_0x144daafa0", set_level_stub)
    # 0x144dab010 already installed by _basic_calls as update_alcohol_status
    def start_stub(uc, _em, args, rec):
        rec["sm"] = args[0]; rec["param2_dl"] = args[1] & 0xFF; rec["param3_r8b"] = args[2] & 0xFF
        return 0
    _add_stub(em, 0x144E200F0, "start_body_0x144e200f0", start_stub)

    def board_stub(uc, _em, args, rec):
        rec["board"] = args[0]; rec["player_status"] = args[1]; rec["bartender_status"] = args[2]
        return 0
    _add_stub(em, 0x144E1D560, "board_resume_helper_0x144e1d560", board_stub)

    def free_stub(uc, _em, args, rec):
        rec["ptr"] = args[0]
        return 0
    _add_stub(em, 0x1411C4430, "free_local_0x1411c4430", free_stub)

    return {"regs": {"rcx": sm}, "sm": sm, "progress": p, "save": s, "world": w,
            "manager": m, "player": pptr, "bart": bptr, "player_cfg": pcfg,
            "bart_cfg": bcfg, "board": board_ptr, "src1": src1, "src2": src2,
            "arr1_count": arr1_count, "arr2_count": arr2_count, "ctx": ctx,
            "inputs": {"progress": bool(p), "save": bool(s), "save_version": version,
                       "save_bInProgress": inprog, "save_bWin": won,
                       "vtable_2e8_sequence": list(vseq),
                       "soulAssignments_count": arr1_count,
                       "rabbitAssignments_count": arr2_count,
                       "world": bool(w), "manager": bool(m), "player": bool(player),
                       "bartender": bool(bart), "board": bool(board),
                       "old74": old74, "old78": old78, "round_value": round_value,
                       "win_count": win_count}}


def make_resume_vectors(emu: Emulator) -> list[dict]:
    out = []
    def add(vid, desc, cfg, checks_fn, wrapper=False):
        def setup(em):
            sp = _resume_setup(em, **cfg)
            sp["checks"] = checks_fn(em, sp)
            if wrapper:
                frame = em.alloc(0x100); em.w64(frame + 0x20, 0x2000)
                outbyte = em.alloc(0x10); em.w8(outbyte, 0xAA)
                sp["regs"] = {"rcx": sp["sm"], "rdx": frame, "r8": outbyte}
                sp["wrapper_va"] = 0x144D27630
                sp["frame"] = frame; sp["outbyte"] = outbyte
                sp["inputs"]["frame_code_before"] = 0x2000
                sp["checks"] = sp["checks"] + [
                    ("wrapper_result_byte", 1, lambda em, rax, sp: em.r8(sp["outbyte"])),
                    ("wrapper_frame_code_after", 0x2001, lambda em, rax, sp: em.r64(sp["frame"] + 0x20)),
                ]
            return sp
        entry = 0x144D27630 if wrapper else 0x144E1E040
        out.append(run_vector(emu, vid, "U01_resume", "ResumeFromSave", entry, desc, setup))

    # guard vectors: expected rax 0, no alloc/copy/free; some call vtable once
    for vid, desc, cfg, vt_exp in [
        ("resume_guard_progress_null", "progress accessor null -> return 0 before snapshots/alloc", dict(progress=False, save=False, world=False, manager=False, player=False, bart=False, board=False), 0),
        ("resume_guard_save_null", "progress+0x3d8 save null -> return 0", dict(progress=True, save=False, world=False, manager=False, player=False, bart=False, board=False), 0),
        ("resume_guard_version_6", "save version < 7 -> return 0", dict(version=6, world=False, manager=False, player=False, bart=False, board=False), 0),
        ("resume_guard_inprogress_0", "save bInProgress byte +0x280 == 0 -> return 0", dict(inprog=0, world=False, manager=False, player=False, bart=False, board=False), 0),
        ("resume_guard_vtable_busy", "first virtual [vt+0x2e8] nonzero -> return 0 before local copies", dict(vseq=(1,), world=False, manager=False, player=False, bart=False, board=False), 1),
    ]:
        def cf(em, sp, vt_exp=vt_exp):
            return [
                ("rax_bool", 0, lambda em, rax, sp: rax & 0xFF),
                ("vtable_2e8_calls", vt_exp, lambda em, rax, sp: len(calls_named(em, "vtable+0x2e8"))),
                ("array_alloc_calls", 0, lambda em, rax, sp: len(calls_named(em, "array_alloc_local_0x14115d520"))),
                ("memcpy_calls", 0, lambda em, rax, sp: len(calls_named(em, "memcpy_0x1467d6535"))),
                ("free_calls", 0, lambda em, rax, sp: len(calls_named(em, "free_local_0x1411c4430"))),
                ("start_not_called", 0, lambda em, rax, sp: len(calls_named(em, "start_body_0x144e200f0"))),
            ]
        add(vid, desc, cfg, cf)

    def happy_special_checks(em, sp):
        p, s, sm = sp["progress"], sp["save"], sp["sm"]
        checks = []
        # status order: pre-Start player,bart; post-board player,bart
        exp_status = [(sp["player_cfg"], 0xA1, 0), (sp["bart_cfg"], 0xB2, 0),
                      (sp["player_cfg"], 0xA1, 0), (sp["bart_cfg"], 0xB2, 0)]
        bw = sp["inputs"]["save_bWin"]
        round_exp = sp["inputs"]["round_value"] + (0 if bw else 1)
        checks = [
            ("rax_bool", 1, lambda em, rax, sp: rax & 0xFF),
            ("vtable_2e8_calls", 2, lambda em, rax, sp: len(calls_named(em, "vtable+0x2e8"))),
            ("vtable_call2_state", [1, 1], lambda em, rax, sp: [calls_named(em, "vtable+0x2e8")[1]["f1"], calls_named(em, "vtable+0x2e8")[1]["f1_2"]]),
            ("final_f1", 1, lambda em, rax, sp: em.r8(sm + 0x1F0)),
            ("final_f1_1", 0, lambda em, rax, sp: em.r8(sm + 0x1F1)),
            ("final_f1_2", 0, lambda em, rax, sp: em.r8(sm + 0x1F2)),
            ("sm74_from_save290", 9, lambda em, rax, sp: em.r32(sm + 0x74)),
            ("sm78_from_save28c", 4, lambda em, rax, sp: em.r32(sm + 0x78)),
            ("sm211_from_save2c8", 0x31, lambda em, rax, sp: em.r8(sm + 0x211)),
            ("sm212_from_save2c9", 0x32, lambda em, rax, sp: em.r8(sm + 0x212)),
            ("progress_round_final", round_exp, lambda em, rax, sp: em.r32(p + 0x26C)),
            ("progress_41c", 0, lambda em, rax, sp: em.r8(p + 0x41C)),
            ("progress_1b7", 0, lambda em, rax, sp: em.r8(p + 0x1B7)),
            ("progress_1ba_untouched", lambda sp: sp.get("p1ba_initial", 0), lambda em, rax, sp: em.r8(p + 0x1BA)),
            ("alloc_calls", (1 if sp["arr1_count"] else 0) + (1 if sp["arr2_count"] else 0),
             lambda em, rax, sp: len(calls_named(em, "array_alloc_local_0x14115d520"))),
            ("alloc_elem_sizes", [x for x, n in ((0x10, sp["arr1_count"]), (0x14, sp["arr2_count"])) if n],
             lambda em, rax, sp: [c["elem_size"] for c in calls_named(em, "array_alloc_local_0x14115d520")]),
            ("alloc_counts", [x for x in (sp["arr1_count"], sp["arr2_count"]) if x],
             lambda em, rax, sp: [c["count"] for c in calls_named(em, "array_alloc_local_0x14115d520")]),
            ("memcpy_lens", [n * s for n, s in ((sp["arr1_count"], 0x10), (sp["arr2_count"], 0x14)) if n],
             lambda em, rax, sp: [c["len"] for c in calls_named(em, "memcpy_0x1467d6535")]),
            ("memcpy_srcs", [x for x in (sp["src1"], sp["src2"]) if x],
             lambda em, rax, sp: [c["src"] for c in calls_named(em, "memcpy_0x1467d6535")]),
            ("copied_bytes_match", True, lambda em, rax, sp: all(
                bytes(em.uc.mem_read(c["dst"], c["len"])) == bytes(em.uc.mem_read(c["src"], c["len"]))
                for c in calls_named(em, "memcpy_0x1467d6535"))),
            ("free_calls", (1 if sp["arr1_count"] else 0) + (1 if sp["arr2_count"] else 0),
             lambda em, rax, sp: len(calls_named(em, "free_local_0x1411c4430"))),
            ("free_ptrs_match_alloc_ptrs", True,
             lambda em, rax, sp: sorted(c["ptr"] for c in calls_named(em, "free_local_0x1411c4430")) ==
                                 sorted(c["allocated_ptr"] for c in calls_named(em, "array_alloc_local_0x14115d520"))),
            ("free_order_array2_then_array1", True,
             lambda em, rax, sp: (len(calls_named(em, "array_alloc_local_0x14115d520")) < 2) or
                                 ([c["ptr"] for c in calls_named(em, "free_local_0x1411c4430")][:2] ==
                                  [c["allocated_ptr"] for c in calls_named(em, "array_alloc_local_0x14115d520")][1::-1])),
            ("start_calls", 1, lambda em, rax, sp: len(calls_named(em, "start_body_0x144e200f0"))),
            ("start_param2_dl", bw, lambda em, rax, sp: first_call(em, "start_body_0x144e200f0").get("param2_dl")),
            ("start_param3_r8b", 0, lambda em, rax, sp: first_call(em, "start_body_0x144e200f0").get("param3_r8b")),
            ("status_calls", exp_status, lambda em, rax, sp: sp["ctx"]["status_calls"]),
            ("broadcasts", [(sp["sm"] + 0x90, sp["inputs"]["old74"], 9), (sp["sm"] + 0x80, sp["inputs"]["old78"], 4)]
             if (sp["inputs"]["old74"] != 9 or sp["inputs"]["old78"] != 4) else [],
             lambda em, rax, sp: [(c["delegate"], c["old_dword"], c["new_dword"]) for c in calls_named(em, "delegate_broadcast_pair_0x142302eb0")]),
            ("board_calls", 1, lambda em, rax, sp: len(calls_named(em, "board_resume_helper_0x144e1d560"))),
            ("board_args", [sp["board"], sp["player_cfg"], sp["bart_cfg"]],
             lambda em, rax, sp: [first_call(em, "board_resume_helper_0x144e1d560")[k] for k in ("board", "player_status", "bartender_status")]),
            ("bart_level_setter_calls", 1, lambda em, rax, sp: len(calls_named(em, "bartender_level_set_0x144daafa0"))),
            ("bart_level_resolve_calls", 1, lambda em, rax, sp: len(calls_named(em, "bartender_level_resolve_0x144df1330"))),
        ]
        return checks

    # full happy with win=1 changed counts
    def setup_happy(em, **over):
        cfg = dict(won=1, arr1_count=2, arr2_count=1, player=True, bart=True, board=True,
                   old74=11, old78=22)
        cfg.update(over)
        sp = _resume_setup(em, **cfg, init_flags=(0, 1, 0))
        sp["checks"] = happy_special_checks(em, sp)
        sp["inputs"].update({k: v for k, v in over.items()})
        # bartender level expected: won=1 -> max(1, win_count=5)=5 -> resolve->1005
        exp_level = max(1, 5) if cfg["won"] else max(0, 5) + 1
        sp["checks"] += [
            ("bart_level_final", exp_level, lambda em, rax, sp: first_call(em, "bartender_level_resolve_0x144df1330").get("level_in")),
            ("bart_level_resolve_value_arg", 1000 + exp_level, lambda em, rax, sp: first_call(em, "bartender_level_set_0x144daafa0").get("level")),
            ("bart_level_setter_status", sp["bart_cfg"], lambda em, rax, sp: first_call(em, "bartender_level_set_0x144daafa0").get("status")),
        ]
        return sp
    out.append(run_vector(emu, "resume_happy_full", "U01_resume", "ResumeFromSave", 0x144E1E040,
                          "Full ResumeFromSave: snapshots, local TArray copies, status updates, round/level, Start call, second virtual ok, broadcasts, board, frees, flags",
                          setup_happy))
    def setup_w0(em):
        sp = _resume_setup(em, won=0, arr1_count=2, arr2_count=1, player=True, bart=True, board=True,
                           old74=11, old78=22, round_value=12, win_count=5)
        sp["checks"] = happy_special_checks(em, sp) + [
            ("round_expected_inc", 13, lambda em, rax, sp: em.r32(sp["progress"] + 0x26C)),
            ("bart_level_in", 6, lambda em, rax, sp: first_call(em, "bartender_level_resolve_0x144df1330").get("level_in")),
            ("bart_level_set", 1006, lambda em, rax, sp: first_call(em, "bartender_level_set_0x144daafa0").get("level")),
        ]
        return sp
    out.append(run_vector(emu, "resume_happy_not_won_level_inc", "U01_resume", "ResumeFromSave", 0x144E1E040,
                          "ResumeFromSave with save+0x281==0: CurrentRound=r+1, bartender level=max(0,win)+1, Start Param2=0",
                          setup_w0))
    def setup_noarrays(em):
        sp = _resume_setup(em, won=1, arr1_count=0, arr2_count=0, player=True, bart=True, board=True,
                           old74=9, old78=4, round_value=12, win_count=5)
        sp["checks"] = happy_special_checks(em, sp)
        # No counts changed -> zero broadcasts already expected by happy_special_checks
        return sp
    out.append(run_vector(emu, "resume_happy_zero_arrays_no_broadcast", "U01_resume", "ResumeFromSave", 0x144E1E040,
                          "ResumeFromSave with empty TArrays (no alloc/copy/free) and unchanged 0x74/0x78 (no 0x90/0x80 broadcasts)",
                          setup_noarrays))
    def setup_noplayers(em):
        sp = _resume_setup(em, won=1, arr1_count=0, arr2_count=0, player=False, bart=False, board=False,
                           old74=9, old78=4, round_value=12, win_count=5)
        sp["checks"] = [
            ("rax_bool", 1, lambda em, rax, sp: rax & 0xFF),
            ("status_calls", [], lambda em, rax, sp: sp["ctx"]["status_calls"]),
            ("bart_helper_not_called", 0, lambda em, rax, sp: len(calls_named(em, "bartender_level_resolve_0x144df1330"))),
            ("bart_setter_not_called", 0, lambda em, rax, sp: len(calls_named(em, "bartender_level_set_0x144daafa0"))),
            ("board_calls", 1, lambda em, rax, sp: len(calls_named(em, "board_resume_helper_0x144e1d560"))),
            ("board_args_nulls", [0, 0, 0], lambda em, rax, sp: [first_call(em, "board_resume_helper_0x144e1d560")[k] for k in ("board", "player_status", "bartender_status")]),
            ("start_calls", 1, lambda em, rax, sp: len(calls_named(em, "start_body_0x144e200f0"))),
            ("final_f1", 1, lambda em, rax, sp: em.r8(sp["sm"] + 0x1F0)),
            ("final_f1_1", 0, lambda em, rax, sp: em.r8(sp["sm"] + 0x1F1)),
        ]
        return sp
    out.append(run_vector(emu, "resume_happy_no_players", "U01_resume", "ResumeFromSave", 0x144E1E040,
                          "ResumeFromSave with null Player/Bartender/Board: skips status and level helpers, still calls board helper with nulls",
                          setup_noplayers))
    # rollback
    def setup_rollback(em):
        sp = _resume_setup(em, won=1, vseq=(0, 0), arr1_count=2, arr2_count=1, player=True,
                           bart=True, board=True, old74=11, old78=22, init_flags=(5, 5, 5))
        sp["p1ba_initial"] = em.r8(sp["progress"] + 0x1BA)
        sp["checks"] = [
            ("rax_bool", 0, lambda em, rax, sp: rax & 0xFF),
            ("vtable_2e8_calls", 2, lambda em, rax, sp: len(calls_named(em, "vtable+0x2e8"))),
            ("sm74_restored", 11, lambda em, rax, sp: em.r32(sp["sm"] + 0x74)),
            ("sm78_restored", 22, lambda em, rax, sp: em.r32(sp["sm"] + 0x78)),
            ("f1_cleared", 0, lambda em, rax, sp: em.r8(sp["sm"] + 0x1F0)),
            ("f1_1_cleared", 0, lambda em, rax, sp: em.r8(sp["sm"] + 0x1F1)),
            ("f1_2_cleared", 0, lambda em, rax, sp: em.r8(sp["sm"] + 0x1F2)),
            ("sm211_untouched", 0x7A, lambda em, rax, sp: em.r8(sp["sm"] + 0x211)),
            ("sm212_untouched", 0x7B, lambda em, rax, sp: em.r8(sp["sm"] + 0x212)),
            ("progress_41c_untouched", 7, lambda em, rax, sp: em.r8(sp["progress"] + 0x41C)),
            ("progress_1b7_untouched", 7, lambda em, rax, sp: em.r8(sp["progress"] + 0x1B7)),
            ("prestart_status_calls", [(sp["player_cfg"], 0xA1, 0), (sp["bart_cfg"], 0xB2, 0)], lambda em, rax, sp: sp["ctx"]["status_calls"]),
            ("start_calls", 1, lambda em, rax, sp: len(calls_named(em, "start_body_0x144e200f0"))),
            ("broadcast_not_called", 0, lambda em, rax, sp: len(calls_named(em, "delegate_broadcast_pair_0x142302eb0"))),
            ("board_not_called", 0, lambda em, rax, sp: len(calls_named(em, "board_resume_helper_0x144e1d560"))),
            ("post_board_status_not_called", 2, lambda em, rax, sp: len(sp["ctx"]["status_calls"])),
            ("alloc_calls", 2, lambda em, rax, sp: len(calls_named(em, "array_alloc_local_0x14115d520"))),
            ("memcpy_calls", 2, lambda em, rax, sp: len(calls_named(em, "memcpy_0x1467d6535"))),
            ("free_calls", 2, lambda em, rax, sp: len(calls_named(em, "free_local_0x1411c4430"))),
        ]
        return sp
    out.append(run_vector(emu, "resume_vtable_second_busy_rollback", "U01_resume", "ResumeFromSave", 0x144E1E040,
                          "Second [vt+0x2e8] returns 0 -> rollback 0x74/0x78, clear 0x1f0/0x1f1/0x1f2, skip broadcasts/board, free locals, return 0",
                          setup_rollback))
    # early cleanup on world null after copying locals
    def setup_world_null(em):
        sp = _resume_setup(em, won=1, vseq=(0, 1), arr1_count=1, arr2_count=1, world=False,
                           manager=False, player=False, bart=False, board=False)
        sp["checks"] = [
            ("rax_bool", 0, lambda em, rax, sp: rax & 0xFF),
            ("vtable_2e8_calls", 1, lambda em, rax, sp: len(calls_named(em, "vtable+0x2e8"))),
            ("alloc_calls", 2, lambda em, rax, sp: len(calls_named(em, "array_alloc_local_0x14115d520"))),
            ("memcpy_calls", 2, lambda em, rax, sp: len(calls_named(em, "memcpy_0x1467d6535"))),
            ("free_calls", 2, lambda em, rax, sp: len(calls_named(em, "free_local_0x1411c4430"))),
            ("start_not_called", 0, lambda em, rax, sp: len(calls_named(em, "start_body_0x144e200f0"))),
            ("f1_untouched", 0, lambda em, rax, sp: em.r8(sp["sm"] + 0x1F0)),
            ("f1_2_untouched", 0, lambda em, rax, sp: em.r8(sp["sm"] + 0x1F2)),
            ("sm74_untouched", 11, lambda em, rax, sp: em.r32(sp["sm"] + 0x74)),
            ("sm78_untouched", 22, lambda em, rax, sp: em.r32(sp["sm"] + 0x78)),
        ]
        return sp
    out.append(run_vector(emu, "resume_world_null_after_copies_cleanup", "U01_resume", "ResumeFromSave", 0x144E1E040,
                          "Snapshots and local TArray copies happen before world/manager guard; world null frees both local copies and returns 0",
                          setup_world_null))
    # wrapper happy
    def setup_wrapper(em):
        sp = _resume_setup(em, won=1, vseq=(0, 1), arr1_count=0, arr2_count=0, player=False,
                           bart=False, board=False, old74=9, old78=4)
        frame = em.alloc(0x100); em.w64(frame + 0x20, 0x2000)
        outbyte = em.alloc(0x10); em.w8(outbyte, 0xAA)
        sp["regs"] = {"rcx": sp["sm"], "rdx": frame, "r8": outbyte}
        sp["wrapper_va"] = 0x144D27630
        sp["frame"] = frame; sp["outbyte"] = outbyte
        sp["inputs"]["frame_code_before"] = 0x2000
        sp["checks"] = [
            ("rax_bool", 1, lambda em, rax, sp: rax & 0xFF),
            ("wrapper_result_byte", 1, lambda em, rax, sp: em.r8(sp["outbyte"])),
            ("wrapper_frame_code_after", 0x2001, lambda em, rax, sp: em.r64(sp["frame"] + 0x20)),
            ("vtable_2e8_calls", 2, lambda em, rax, sp: len(calls_named(em, "vtable+0x2e8"))),
            ("final_f1", 1, lambda em, rax, sp: em.r8(sp["sm"] + 0x1F0)),
            ("final_f1_1", 0, lambda em, rax, sp: em.r8(sp["sm"] + 0x1F1)),
        ]
        return sp
    out.append(run_vector(emu, "resume_wrapper_forward", "U01_resume", "ResumeFromSave", 0x144D27630,
                          "UFunction wrapper 0x144d27630 bumps frame Code, calls body, writes bool result byte",
                          setup_wrapper))
    return out

# ---------------------------------------------------------------------------
# U01 vectors: ForceEndSearch, simple setters/getters, SetKeyItem, ChobiContext queries
# ---------------------------------------------------------------------------
def make_forceend_vectors(emu: Emulator) -> list[dict]:
    out = []
    def add(vid, desc, count78, progress_present, wrapper=False, frame_code=0):
        def setup(em):
            sm = em.alloc(0x100)
            em.w32(sm + 0x78, count78)
            p = em.alloc(0x200) if progress_present else 0
            ctx = _basic_calls(em, progress=p)
            def tail(uc, _em, args, rec):
                rec["tail_progress"] = args[0]
                return 0x7777
            _add_stub(em, 0x144E06500, "force_end_progress_reset_0x144e06500", tail)
            regs = {"rcx": sm}
            extra = [
                ("sm78_final", count78 if count78 <= 0 else 0, lambda em, rax, sp: s32(em.r32(sm + 0x78))),
                ("progress_getter_calls", 1 if count78 > 0 else 0,
                 lambda em, rax, sp: len(calls_named(em, "progress_accessor_0x144e1a2a0"))),
                ("tail_calls", 1 if (count78 > 0 and progress_present) else 0,
                 lambda em, rax, sp: len(calls_named(em, "force_end_progress_reset_0x144e06500"))),
                ("broadcast_calls", [(sm + 0x80, count78, 0), (sm + 0xA0, count78, 0)] if count78 > 0 else [],
                 lambda em, rax, sp: [(c["delegate"], c["old_dword"], c["new_dword"])
                                      for c in calls_named(em, "delegate_broadcast_pair_0x142302eb0")]),
            ]
            if count78 > 0 and progress_present:
                extra.append(("tail_rax", 0x7777, lambda em, rax, sp: rax))
            if wrapper:
                frame = em.alloc(0x100); em.w64(frame + 0x20, frame_code)
                regs = {"rcx": sm, "rdx": frame}
                extra.append(("frame_code_after", frame_code + (1 if frame_code else 0),
                              lambda em, rax, sp: em.r64(frame + 0x20)))
            return {"regs": regs, "sm": sm, "inputs": {
                        "count78": count78, "progress_present": progress_present,
                        "frame_code_before": frame_code if wrapper else None},
                    "wrapper_va": 0x144D1E130 if wrapper else None,
                    "checks": extra}
        entry = 0x144D1E130 if wrapper else 0x144E1A020
        out.append(run_vector(emu, vid, "U01_forceend", "ForceEndSearch", entry, desc, setup))
    add("forceend_count_zero", "count<=0: no write/broadcast/progress call, returns immediately", 0, True)
    add("forceend_count_negative", "negative count: no-op", -3, True)
    add("forceend_positive_progress_null", "count>0: zero it, broadcast 0x80 then 0xa0 {old,0}, progress null -> return", 3, False)
    add("forceend_positive_progress_tail", "count>0 with progress: broadcasts then tail-jumps 0x144e06500(progress), propagating return", 5, True)
    add("forceend_wrapper_forward", "wrapper bumps frame+0x20 Code and tail-jumps body; body clears count and broadcasts", 2, False, wrapper=True, frame_code=0x40)
    return out


def make_simple_vectors(emu: Emulator) -> list[dict]:
    out = []
    def add(vid, group, fn, entry, desc, setup):
        out.append(run_vector(emu, vid, group, fn, entry, desc, setup))
    def s_skip_body(em):
        sm = em.alloc(0x200); em.w8(sm + 0x159, 0)
        return {"regs": {"rcx": sm}, "inputs": {"byte159_before": 0},
                "checks": [("byte159_after", 1, lambda em, rax, sp: em.r8(sm + 0x159))]}
    add("skip_body_sets_flag", "U01_simple", "SkipNextSearchCostReduction", 0x144E200E0,
        "SkipNextSearchCostReduction body: byte[sm+0x159]=1", s_skip_body)
    def s_skip_wrap(em):
        sm = em.alloc(0x200); frame = em.alloc(0x100); em.w64(frame + 0x20, 0x5000)
        em.w8(sm + 0x159, 0)
        return {"regs": {"rcx": sm, "rdx": frame}, "inputs": {"frame_code_before": 0x5000},
                "checks": [("byte159_after", 1, lambda em, rax, sp: em.r8(sm + 0x159)),
                           ("frame_code_after", 0x5001, lambda em, rax, sp: em.r64(frame + 0x20))]}
    add("skip_wrapper_forward", "U01_simple", "SkipNextSearchCostReduction", 0x144D2A470,
        "wrapper bumps frame Code then tail-jumps to SkipNextSearchCostReduction body", s_skip_wrap)
    def s_cansearch(val, frame_code):
        def f(em):
            sm = em.alloc(0x200); frame = em.alloc(0x100); outb = em.alloc(0x10)
            em.w32(sm + 0x78, val); em.w64(frame + 0x20, frame_code); em.w8(outb, 0xAA)
            return {"regs": {"rcx": sm, "rdx": frame, "r8": outb},
                    "inputs": {"count78": val, "frame_code_before": frame_code},
                    "checks": [("result_byte", 1 if val > 0 else 0, lambda em, rax, sp: em.r8(outb)),
                               ("frame_code_after", frame_code + (1 if frame_code else 0), lambda em, rax, sp: em.r64(frame + 0x20))]}
        return f
    add("iscansearch_positive", "U01_simple", "IsCanSearch", 0x144D23670,
        "IsCanSearch: [r8]=(s32[sm+0x78]>0), bumps frame Code", s_cansearch(5, 0x80))
    add("iscansearch_zero", "U01_simple", "IsCanSearch", 0x144D23670,
        "IsCanSearch: count 0 -> false, frame Code 0 stays 0", s_cansearch(0, 0))
    def s_isskip(val, frame_code):
        def f(em):
            sm = em.alloc(0x200); frame = em.alloc(0x100); outb = em.alloc(0x10)
            em.w8(sm + 0x159, val); em.w64(frame + 0x20, frame_code); em.w8(outb, 0xAA)
            return {"regs": {"rcx": sm, "rdx": frame, "r8": outb},
                    "inputs": {"byte159": val, "frame_code_before": frame_code},
                    "checks": [("result_byte", val, lambda em, rax, sp: em.r8(outb)),
                               ("frame_code_after", frame_code + (1 if frame_code else 0), lambda em, rax, sp: em.r64(frame + 0x20))]}
        return f
    add("isskipping_false", "U01_simple", "IsSkipping", 0x144D240F0,
        "IsSkipping reads byte[sm+0x159]=0 and bumps frame", s_isskip(0, 0x100))
    add("isskipping_true", "U01_simple", "IsSkipping", 0x144D240F0,
        "IsSkipping reads byte[sm+0x159]=1", s_isskip(1, 0))
    def s_fam(dl, init):
        def f(em):
            sm = em.alloc(0x300); em.w8(sm + 0x210, init)
            return {"regs": {"rcx": sm, "rdx": dl}, "inputs": {"dl": dl, "initial": init},
                    "checks": [("byte210_after", dl & 1, lambda em, rax, sp: em.r8(sm + 0x210))]}
        return f
    add("set_player_in_fam_room_true", "U01_simple", "SetPlayerInFamRoom", 0x144E200D0,
        "SetPlayerInFamRoom writes byte[sm+0x210]=dl", s_fam(1, 0))
    add("set_player_in_fam_room_false", "U01_simple", "SetPlayerInFamRoom", 0x144E200D0,
        "SetPlayerInFamRoom writes 0 byte[sm+0x210]", s_fam(0, 1))
    return out


def make_setkey_vectors(emu: Emulator) -> list[dict]:
    out = []
    def add(vid, desc, dl, world_present, world_flag, init_15a=0):
        def setup(em):
            sm = em.alloc(0x300); em.w8(sm + 0x15A, init_15a)
            w = em.alloc(0x300) if world_present else 0
            if w:
                em.w8(w + 0x18D, world_flag)
            ctx = _basic_calls(em, world=w)
            # override world stub to snapshot byte 15a
            def wstub(uc, _em, args, rec):
                rec["byte_15a_at_world_call"] = _em.r8(sm + 0x15A)
                rec["ret"] = w
                return w
            _add_stub(em, 0x142F07690, "world_accessor_0x142f07690", wstub)
            def prep(uc, _em, args, rec):
                rec["sm"] = args[0]
                rec["byte_15a_before_set"] = _em.r8(sm + 0x15A)
                return 0
            _add_stub(em, 0x144E181E0, "setkey_prep_0x144e181e0", prep)
            def refresh(uc, _em, args, rec):
                rec["sm"] = args[0]
                rec["byte_15a_at_refresh"] = _em.r8(sm + 0x15A)
                return 0
            _add_stub(em, 0x144E1B940, "key_displays_refresh_0x144e1b940", refresh)
            checks = [
                ("byte15a_final", dl & 1, lambda em, rax, sp: em.r8(sm + 0x15A)),
                ("prep_calls", 1, lambda em, rax, sp: len(calls_named(em, "setkey_prep_0x144e181e0"))),
                ("prep_saw_old_15a", init_15a, lambda em, rax, sp: first_call(em, "setkey_prep_0x144e181e0").get("byte_15a_before_set")),
                ("world_calls", 1, lambda em, rax, sp: len(calls_named(em, "world_accessor_0x142f07690"))),
                ("world_saw_new_15a", dl & 1, lambda em, rax, sp: first_call(em, "world_accessor_0x142f07690").get("byte_15a_at_world_call")),
                ("refresh_calls", 1 if (world_present and (world_flag & 8) == 0) else 0,
                 lambda em, rax, sp: len(calls_named(em, "key_displays_refresh_0x144e1b940"))),
            ]
            return {"regs": {"rcx": sm, "rdx": dl}, "inputs": {"dl": dl, "world": world_present, "world_18d": world_flag, "init_15a": init_15a},
                    "checks": checks}
        out.append(run_vector(emu, vid, "U01_setkey", "SetKeyItemDisplaysForceHidden", 0x144E20080, desc, setup))
    add("setkey_world_null", "world null: helper 0x144e181e0 runs, byte+0x15a=dl, no refresh call", 1, False, 0, 0)
    add("setkey_world_flag_bit8_set", "world+0x18d bit 0x8 set: no 0x144e1b940 refresh", 1, True, 0x08, 0)
    add("setkey_world_refresh", "world present, world+0x18d bit 0x8 clear: call 0x144e1b940(sm) after setting byte+0x15a", 1, True, 0x00, 0)
    add("setkey_dl_zero_clears", "dl=0 clears byte+0x15a; bit8 set prevents refresh", 0, True, 0x08, 1)
    return out


def make_chobi_query_vectors(emu: Emulator) -> list[dict]:
    out = []
    def setup_common(em, *, holder_valid=True, weak_valid=True, sm_flags=None, progress_ok=False):
        sm = em.alloc(0x300)
        for off, val in (sm_flags or {}).items():
            em.w8(sm + off, val)
        h = em.alloc(0x300) if holder_valid else 0
        if h:
            em.w64(h + 0x1E8, sm if weak_valid else 0)
        p = s = 0
        if progress_ok:
            p = em.alloc(0x500); s = em.alloc(0x400)
            em.w64(p + 0x3D8, s); em.w32(s + 0x28, 7); em.w8(s + 0x280, 1)
        ctx = _basic_calls(em, progress=p, holder=h)
        def hget(uc, _em, args, rec):
            rec["ret"] = h
            return h
        _add_stub(em, 0x144D56780, "chobi_context_getter_0x144d56780", hget)
        return sm, h, p, s
    def add(vid, fn, entry, desc, flags, exp, holder_valid=True, weak_valid=True, progress_ok=False, expect_body=None):
        def setup(em):
            sm, h, p, s = setup_common(em, holder_valid=holder_valid, weak_valid=weak_valid,
                                       sm_flags=flags, progress_ok=progress_ok)
            checks = [
                ("rax_bool", exp, lambda em, rax, sp: rax & 0xFF),
                ("holder_getter_calls", 1, lambda em, rax, sp: len(calls_named(em, "chobi_context_getter_0x144d56780"))),
                ("weak_resolve_calls", 1 if holder_valid else 0,
                 lambda em, rax, sp: len(calls_named(em, "weak_resolve_0x141504aa0"))),
            ]
            if expect_body is not None:
                checks.append(("progress_accessor_calls", 1 if expect_body else 0,
                               lambda em, rax, sp: len(calls_named(em, "progress_accessor_0x144e1a2a0"))))
            return {"regs": {"rcx": 0x1234}, "inputs": {"holder": holder_valid, "weak_to_sm": weak_valid,
                                                        "flags": flags, "progress_ok": progress_ok},
                    "checks": checks}
        out.append(run_vector(emu, vid, "U01_chobi_queries", fn, entry, desc, setup))
    add("search_resumed_true", "SearchResumed", 0x144D92880,
        "SearchResumed: holder -> weak +0x1e8 -> sm -> byte[sm+0x1f0]!=0", {0x1F0: 1}, 1)
    add("search_resumed_false", "SearchResumed", 0x144D92880,
        "SearchResumed: byte[sm+0x1f0]==0 -> false", {0x1F0: 0}, 0)
    add("search_resumed_holder_null", "SearchResumed", 0x144D92880,
        "SearchResumed: holder null -> false without weak resolve", {}, 0, holder_valid=False)
    add("search_resumed_weak_null", "SearchResumed", 0x144D92880,
        "SearchResumed: weak resolve returns null -> false", {}, 0, weak_valid=False)
    add("lose_search_true", "LoseSearch", 0x144D92470,
        "LoseSearch: c8==0 && bIsWon(0x70)==0 -> true", {0xC8: 0, 0x70: 0}, 1)
    add("lose_search_c8_true", "LoseSearch", 0x144D92470,
        "LoseSearch: c8!=0 -> false even if bIsWon 0", {0xC8: 1, 0x70: 0}, 0)
    add("lose_search_won_true", "LoseSearch", 0x144D92470,
        "LoseSearch: bIsWon!=0 -> false even if c8 0", {0xC8: 0, 0x70: 1}, 0)
    add("lose_search_holder_null", "LoseSearch", 0x144D92470,
        "LoseSearch: holder null -> false", {}, 0, holder_valid=False)
    add("can_resume_search_true", "CanResumeSearch", 0x144D909E0,
        "CanResumeSearch: holder->weak->sm->CanResumeFromSave with save v7+inprogress", {}, 1,
        progress_ok=True, expect_body=True)
    add("can_resume_search_guard_false", "CanResumeSearch", 0x144D909E0,
        "CanResumeSearch: valid sm but CanResumeFromSave false (no save) -> false", {}, 0, expect_body=True)
    add("can_resume_search_holder_null", "CanResumeSearch", 0x144D909E0,
        "CanResumeSearch: holder null -> false, body not called", {}, 0, holder_valid=False, expect_body=False)
    add("can_resume_search_weak_null", "CanResumeSearch", 0x144D909E0,
        "CanResumeSearch: weak resolve null -> false, body not called", {}, 0, weak_valid=False, expect_body=False)
    return out

# ---------------------------------------------------------------------------
# U09 vectors: OnUpdateAlcohol formula and UpdateAlcoholStatus
# ---------------------------------------------------------------------------
def _idiv_trunc(a: int, b: int) -> int:
    q = abs(a) // abs(b)
    return -q if (a < 0) != (b < 0) else q


def make_onupdate_vectors(emu: Emulator) -> list[dict]:
    out = []
    def add_guard(vid, desc, *, f2=0, f213=0, weak_present=True, cfg_present=True,
                  asset_present=True, old74=9, old78=9):
        def setup(em):
            sm = em.alloc(0x300)
            em.w8(sm + 0x1F2, f2); em.w8(sm + 0x213, f213)
            em.w32(sm + 0x74, old74); em.w32(sm + 0x78, old78)
            player = em.alloc(0x380) if weak_present else 0
            if player:
                em.w64(sm + 0x68, player)
            cfg = em.alloc(0x200) if (player and cfg_present) else 0
            if player and cfg_present:
                em.w64(player + 0x340, cfg)
            asset = em.alloc(0x300) if asset_present else 0
            if asset:
                em.w32(asset + 0x204, 4); em.w32(asset + 0x208, 5)
            _basic_calls(em, game_rule=asset, stub_status=False, stub_onupdate=False)
            checks = [
                ("sm74_final", old74, lambda em, rax, sp: em.r32(sm + 0x74)),
                ("sm78_final", old78, lambda em, rax, sp: em.r32(sm + 0x78)),
                ("broadcast_count", 0, lambda em, rax, sp: len(calls_named(em, "delegate_broadcast_pair_0x142302eb0"))),
            ]
            return {"regs": {"rcx": sm}, "inputs": {"f1_2": f2, "b213": f213, "weak_present": weak_present,
                                                      "cfg_present": cfg_present, "asset_present": asset_present},
                    "checks": checks}
        out.append(run_vector(emu, vid, "U09_onupdate", "OnUpdateAlcohol", 0x144E20DA0, desc, setup))

    add_guard("onupdate_guard_f1_2", "byte[sm+0x1f2]!=0 -> immediate return (no calls)", f2=1)
    add_guard("onupdate_guard_213", "byte[sm+0x213]!=0 -> immediate return (no calls)", f213=1)
    add_guard("onupdate_weak_invalid", "sm+0x68 weak invalid -> return before resolver/asset", weak_present=False)
    add_guard("onupdate_cfg_null", "player+0x340 DrinkerStatus null -> return before asset resolver", cfg_present=False)
    add_guard("onupdate_asset_null", "asset resolver returns null -> epilogue without writing counts/broadcasts", asset_present=False)

    def add_formula(vid, desc, alc, maxv, denom, old74, old78):
        def setup(em):
            sm = em.alloc(0x300); player = em.alloc(0x380); cfg = em.alloc(0x200)
            asset = em.alloc(0x300)
            em.w8(sm + 0x1F2, 0); em.w8(sm + 0x213, 0)
            em.w32(sm + 0x74, old74); em.w32(sm + 0x78, old78)
            em.w64(sm + 0x68, player); em.w64(player + 0x340, cfg)
            em.w32(cfg + 0x124, alc)
            em.w32(asset + 0x204, maxv); em.w32(asset + 0x208, denom)
            _basic_calls(em, game_rule=asset, stub_status=False, stub_onupdate=False)
            raw = _idiv_trunc(alc, denom) + 1
            new = max(1, min(raw, maxv))
            exp_bcast = []
            if old74 != new:
                exp_bcast.append((sm + 0x90, old74, new))
            if old78 != new:
                exp_bcast.append((sm + 0x80, old78, new))
            checks = [
                ("sm74_final", new, lambda em, rax, sp: s32(em.r32(sm + 0x74))),
                ("sm78_final", new, lambda em, rax, sp: s32(em.r32(sm + 0x78))),
                ("broadcasts", exp_bcast, lambda em, rax, sp: [
                    (c["delegate"], c["old_dword"], c["new_dword"])
                    for c in calls_named(em, "delegate_broadcast_pair_0x142302eb0")]),
                ("weak_valid_calls", 1, lambda em, rax, sp: len(calls_named(em, "weak_valid_0x141505fd0"))),
                ("weak_resolve_calls", 1, lambda em, rax, sp: len(calls_named(em, "weak_resolve_0x141504aa0"))),
                ("asset_calls", 1, lambda em, rax, sp: len(calls_named(em, "game_rule_asset_0x144e03a70"))),
            ]
            return {"regs": {"rcx": sm}, "inputs": {"alcohol_current": alc, "asset_204_max": maxv,
                                                      "asset_208_denominator": denom, "old74": old74, "old78": old78},
                    "checks": checks}
        out.append(run_vector(emu, vid, "U09_onupdate", "OnUpdateAlcohol", 0x144E20DA0, desc, setup))

    add_formula("onupdate_formula_alc0", "alc=0/5+1=1, clamp -> 1; both delegates broadcast", 0, 4, 5, 9, 9)
    add_formula("onupdate_formula_alc19", "alc=19/5+1=4 -> 4 (at max); both delegates broadcast", 19, 4, 5, 9, 9)
    add_formula("onupdate_formula_alc20_clamped_max", "alc=20/5+1=5 clamped by asset+0x204=4 -> 4", 20, 4, 5, 9, 9)
    add_formula("onupdate_formula_alc14", "alc=14/5+1=3; only 0x90 changes (old78 already 3)", 14, 4, 5, 9, 3)
    add_formula("onupdate_formula_max_zero_floor_one", "asset max=0 still clamped up to 1 (max(1,..))", 100, 0, 5, 9, 9)
    add_formula("onupdate_formula_negative_alcohol", "alc=-12, C idiv -12/5=-2 trunc toward zero, +1=-1 -> clamp 1", -12, 4, 5, 9, 9)
    add_formula("onupdate_formula_unchanged_no_broadcast", "new=2 equals both old74/old78 -> no broadcasts", 9, 4, 5, 2, 2)
    add_formula("onupdate_formula_da38_like", "alc=24, denom=5, max=10: 24/5+1=5 (auto-calc calibration, DA_MainGameRule max=4/denom=5)", 24, 10, 5, 9, 9)
    add_formula("onupdate_formula_single_change_80", "new=4 with old74 already 4 -> only 0x80 broadcast", 20, 4, 5, 4, 9)
    return out


def make_status_vectors(emu: Emulator) -> list[dict]:
    out = []
    def add_status(vid, desc, *, cur=10, prev=7, maxv=100, edx=50, r8b=0, owner=0x12345678):
        def setup(em):
            cfg = em.alloc(0x220)
            em.w32(cfg + 0x124, cur); em.w32(cfg + 0x128, prev); em.w32(cfg + 0x12C, maxv)
            em.w64(cfg + 0x1C8, owner)
            _basic_calls(em, stub_status=False)
            # New value max(edx,0) via signed cmovg
            new = edx if edx > 0 else 0
            new_prev = new if (r8b & 0xFF) == 0 else cur
            new_prev_signed = s32(new_prev & MASK32) if (r8b & 0xFF) != 0 else new
            if maxv > 0:
                # x86 cvtdq2ps/divss/minss(1.0) with integer operands.
                ratio_val = float(new) / float(maxv)
                ratio_f = bitsf32(f32bits(ratio_val))
                if ratio_f > 1.0:
                    ratio_f = 1.0
                state = 2 if ratio_f > bitsf32(f32bits(0.6)) else (1 if ratio_f > bitsf32(f32bits(0.2)) else 0)
            else:
                ratio_f = 0.0
                state = 0
            def fbits_eq(a, b):
                return f32bits(a) == f32bits(b)
            checks = [
                ("current", new, lambda em, rax, sp: s32(em.r32(cfg + 0x124))),
                ("previous", new_prev_signed, lambda em, rax, sp: s32(em.r32(cfg + 0x128))),
                ("percent_f32_bits", f32bits(ratio_f), lambda em, rax, sp: em.r32(cfg + 0x130)),
                ("state", state, lambda em, rax, sp: em.r8(cfg + 0x1A0)),
                ("broadcast_calls", 1, lambda em, rax, sp: len(calls_named(em, "delegate_broadcast_pair_0x142302eb0"))),
                ("broadcast_delegate", cfg + 0xD0, lambda em, rax, sp: first_call(em, "delegate_broadcast_pair_0x142302eb0").get("delegate")),
                ("broadcast_owner", owner, lambda em, rax, sp: first_call(em, "delegate_broadcast_pair_0x142302eb0").get("value64")),
                ("weak_resolve_rcx", cfg + 0x1C8, lambda em, rax, sp: first_call(em, "weak_resolve_0x141504aa0").get("ptr")),
            ]
            return {"regs": {"rcx": cfg, "rdx": edx & MASK32, "r8": r8b},
                    "inputs": {"alcohol_current_before": cur, "alcohol_previous_before": prev,
                               "alcohol_max": maxv, "edx": edx, "r8b": r8b, "owner_pointer": owner},
                    "checks": checks}
        out.append(run_vector(emu, vid, "U09_status", "UpdateAlcoholStatus", 0x144DAB010, desc, setup))

    add_status("status_r8b0_overwrites_previous", "edx=50,max=100,r8b=0: current=50, previous=50, percent=.5, state1", cur=10, prev=7, maxv=100, edx=50, r8b=0)
    add_status("status_r8b1_previous_becomes_old_current", "edx=70,max=100,r8b=1: current=70, previous=old current(10), percent=.7 (>0.6), state2", cur=10, prev=7, maxv=100, edx=70, r8b=1)
    add_status("status_negative_clamped_zero", "edx=-5 -> new=0, previous=0 (r8b=0), percent=0, state0", cur=10, prev=7, maxv=100, edx=-5, r8b=0)
    add_status("status_negative_r8b1", "edx=-5, r8b=1 -> current 0, previous=old current 10, percent0, state0", cur=10, prev=7, maxv=100, edx=-5, r8b=1)
    add_status("status_max_zero_branch", "max<=0 -> percent 0, state0, broadcast still runs", cur=10, prev=7, maxv=0, edx=5, r8b=1)
    add_status("status_ratio_exact_0_2_state0", "ratio exactly 0.2f is NOT >0.2f -> state0", cur=0, prev=0, maxv=100, edx=20, r8b=0)
    add_status("status_ratio_just_above_0_2_state1", "21/100=0.21 >0.2 <=0.6 -> state1", cur=0, prev=0, maxv=100, edx=21, r8b=0)
    add_status("status_ratio_exact_0_6_state1", "60/100=0.6 not >0.6, >0.2 -> state1", cur=0, prev=0, maxv=100, edx=60, r8b=0)
    add_status("status_ratio_just_above_0_6_state2", "61/100=0.61 >0.6 -> state2", cur=0, prev=0, maxv=100, edx=61, r8b=0)
    add_status("status_ratio_clamped_1_0", "150/100 minss clamps percent to 1.0f, state2, previous=old current (r8b=1)", cur=10, prev=7, maxv=100, edx=150, r8b=1)
    add_status("status_owner_null", "cfg+0x1c8 weak/owner qword 0: broadcast still called with null owner", cur=10, prev=7, maxv=100, edx=50, r8b=0, owner=0)
    return out

# ---------------------------------------------------------------------------
# Driver
# ---------------------------------------------------------------------------
def run_all(pe: PEImage, emu: Emulator) -> dict:
    vectors = []
    for maker in (
        make_can_resume_vectors, make_start_vectors, make_resume_vectors,
        make_forceend_vectors, make_simple_vectors, make_setkey_vectors,
        make_chobi_query_vectors, make_onupdate_vectors, make_status_vectors,
    ):
        vectors.extend(maker(emu))
    groups = {}
    for v in vectors:
        g = groups.setdefault(v["group"], {"vectors": 0, "checks": 0, "passed": 0})
        g["vectors"] += 1
        g["checks"] += len(v["checks"])
        g["passed"] += sum(1 for c in v["checks"] if c["passed"])
    total_checks = sum(len(v["checks"]) for v in vectors)
    passed_checks = sum(sum(1 for c in v["checks"] if c["passed"]) for v in vectors)
    return {
        "schema": "p06_agent27_u01_u09_v1",
        "producer": "agent-27 (p06 helper)",
        "scope": {
            "task": "p06",
            "slice": "U01 SearchModeSubsystem suspend/resume/start/force-end state machine + U09 search-count field/formula proof",
            "excluded": "persistence WriteToSave/ReadFromSaveData (agent-58/60), ReduceSearchCount (agent-30/60), RefreshKeyItemDisplays 0x144e1b940 (agent-29), outer interact-point glue (agent-11), asset-side checks (agent-34)",
            "method": "static PE decode/reflection descriptors + Unicorn execution of shipping x86-64 bodies with logged engine-service stubs",
        },
        "static": {
            "checks_passed": sum(1 for c in static_checks(pe) if c["passed"]),
            "checks_total": len(static_checks(pe)),
            "checks": static_checks(pe),
            "facts": static_facts(pe),
        },
        "summary": {
            "vectors": len(vectors),
            "vectors_passed": sum(1 for v in vectors if v["passed"]),
            "assertions": total_checks,
            "assertions_passed": passed_checks,
            "groups": groups,
            "stub_boundary_count": len({c["stub"] for v in vectors for c in v["calls"]}),
            "stub_boundaries": sorted({c["stub"] for v in vectors for c in v["calls"]}),
        },
        "vectors": vectors,
    }


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--exe", default=str(DEFAULT_EXE))
    ap.add_argument("--check", action="store_true", help="run static PE/reflection checks only")
    ap.add_argument("--emit", action="store_true", help="run all vectors and emit JSON")
    ap.add_argument("--out", default="analysis/rev/p06_agent27_u01_u09.json")
    args = ap.parse_args(argv)
    pe = PEImage(Path(args.exe))
    if args.check and not args.emit:
        checks = static_checks(pe)
        for c in checks:
            print(("PASS" if c["passed"] else "FAIL"), c["name"], c["detail"])
        passed = sum(1 for c in checks if c["passed"])
        print(f"STATIC: {passed}/{len(checks)}")
        return 0 if passed == len(checks) else 1
    emu = Emulator(pe)
    data = run_all(pe, emu)
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_bytes((json.dumps(data, indent=1, ensure_ascii=False) + "\n").encode("utf-8"))
    s = data["summary"]
    st = data["static"]
    print(f"STATIC: {st['checks_passed']}/{st['checks_total']}")
    print(f"VECTORS: {s['vectors_passed']}/{s['vectors']}  ASSERTIONS: {s['assertions_passed']}/{s['assertions']}  STUB_BOUNDARIES: {s['stub_boundary_count']}")
    for g, v in sorted(s["groups"].items()):
        print(f"  {g}: vectors={v['vectors']} checks={v['passed']}/{v['checks']}")
    print(f"OUT: {out} bytes={out.stat().st_size} sha256={hashlib.sha256(out.read_bytes()).hexdigest()}")
    ok = st["checks_passed"] == st["checks_total"] and s["vectors_passed"] == s["vectors"] and s["assertions_passed"] == s["assertions"]
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
