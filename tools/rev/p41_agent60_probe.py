#!/usr/bin/env python3
"""p41 agent-60 helper probe: independent raw-PE + Unicorn vectors for the
search/collection slice.

Scope:
  * CS_EVENT_060_00 / SYS_BAR_FAMROOM_STOOL branch evidence (cooked assets + exe)
  * U09 search counter clamp / decrement / clear (0x144e20da0, 0x144e1b8d0,
    0x144e1a020)
  * U10 challenge rounds: GetSkipCost 0x144e0a690, CanAdvanceChallenge
    0x144e08170, AdvanceChallengeRounds 0x144e13590, 5/10 wrappers
    0x144d90be0/0x144d90b70, 0x144d72570/0x144d72540, BCS_GameLevelDataAsset
    ctor 0x144de6870
  * U15 level-advance gate 0x144e2e820, IsFinalLevelCleared 0x144e2e9b0,
    ApproveLevelAdvance 0x144d72660, TryAdvanceGameLevelOnRoundStart
    0x144e35b20, key-id extractor 0x144e34710, round-delta 0x144e35e40
  * U20 ReturnKeyItemOnCurrentWin 0x144e35a30 + GatherReturnKeys 0x144e2b060
  * Soul persistence ReadFromSaveData 0x144e31ec0 / WriteToSaveData 0x144e35e90

The script maps the original shipping Windows UE 5.8 executable from
C:\\dgps4-cache\\original into Unicorn, executes original x86-64 bodies, and
replaces only engine object resolvers / container helpers / delegates at
explicit stub boundaries. No original game file is copied into the repo.

Usage:
  python tools/rev/p41_agent60_probe.py --check
  python tools/rev/p41_agent60_probe.py --emit [--out analysis/rev/p41_agent60_vectors.json]

Dependencies (PyPI): pefile, capstone, unicorn.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import platform
import struct
import sys
from datetime import datetime, timezone
from pathlib import Path

import capstone
import pefile
import unicorn
from unicorn import UC_ARCH_X86, UC_HOOK_CODE, UC_MODE_64, UC_PROT_ALL, Uc, UcError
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
)

SCHEMA = "dgps4.rev.p41_agent60_vectors/1"
AGENT = "agent-60 (helper)"
TASK = "p41"
REPO_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_EXE = Path(
    r"C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64"
    r"\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe"
)
DEFAULT_OUT = REPO_ROOT / "analysis" / "rev" / "p41_agent60_vectors.json"

EXPECTED_SHA256 = "9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082"
EXPECTED_SIZE = 151393064
EXPECTED_IMAGE_BASE = 0x140000000
TEXT_LO = 0x140001000
TEXT_HI = 0x1468F0000

ADDR_DEMO_STUB = 0x144480680          # 32 c0 c3 cc: xor al,al; ret; int3
ADDR_SET_APPROVAL = 0x144E29B80       # c6 81 1a 03 00 00 01 c3: mov byte [rcx+0x31a],1; ret
ADDR_DEMO_THUNK = 0x144D90F80         # jmp 0x144480680
ADDR_MEMCPY_IAT = 0x1468F24A8         # behind 0x1467d6535
ADDR_MEMMOVE_IAT = 0x1468F2448        # behind 0x1467d653b
ADDR_WEAK_PTR_GLOBAL = 0x1489189C0    # shared BSS weak-ptr refcount guard (zero in mapped image)

STRINGS = {
    "ChallengeSkipOptions_ascii": (0x1478F0AE0, "ascii"),
    "DemoBuild_ascii": (0x1478A14DA, "ascii"),
    "SYS_DESCRIPTOR_ChallengeSkipOptions": (0x1478EFD50, "descriptor"),
    "BCS_GameLevelDataAsset_utf16": (0x1479039B0, "utf16"),
    "BCS_SoulSubsystem_utf16": (0x1479214F0, "utf16"),
    "KEY_GOLD_utf16": (0x14793CD58, "utf16"),
    "KEY_SILVER_utf16": (0x14793D2A0, "utf16"),
    "KEY_GODDESS_FRAGMENT_utf16": (0x147939960, "utf16"),
}
TOKEN_SCAN = [
    "CS_EVENT_060_00", "CS_EVENT_060_01", "CS_Serach_ConfirmFinishSearch",
    "SYS_BAR_FAMROOM_STOOL", "T_SRS_G_NoGradient",
    "KEY_GOLD", "KEY_SILVER", "KEY_GODDESS_FRAGMENT",
    "ChallengeSkipOptions", "DemoBuild", "BCS_GameLevelDataAsset",
    "BCS_SoulSubsystem", "AdvanceChallengeRounds", "ApproveLevelAdvance",
    "ChallengeCanAdvance5", "ChallengeCanAdvance10",
]
EXPECTED_TOKENS = {
    "CS_EVENT_060_00": (0, 0), "CS_EVENT_060_01": (0, 0),
    "CS_Serach_ConfirmFinishSearch": (0, 0), "SYS_BAR_FAMROOM_STOOL": (0, 0),
    "T_SRS_G_NoGradient": (0, 0), "KEY_GOLD": (0, 1), "KEY_SILVER": (0, 1),
    "KEY_GODDESS_FRAGMENT": (0, 1), "ChallengeSkipOptions": (1, 0),
    "DemoBuild": (1, 4), "BCS_GameLevelDataAsset": (0, 2),
    "BCS_SoulSubsystem": (0, 2), "AdvanceChallengeRounds": (2, 2),
    "ApproveLevelAdvance": (0, 2), "ChallengeCanAdvance5": (0, 2),
    "ChallengeCanAdvance10": (0, 2),
}

# Functions registered for static body hashing. wrapper is the public
# UFunction/slot wrapper where identified; None means implementation body only.
FUNCS = {
    "u09_OnUpdateAlcohol": {"impl": 0x144E20DA0, "wrapper": 0x144D25A00, "thunk": 0x144E1B430},
    "u09_ReduceSearchCount": {"impl": 0x144E1B8D0, "wrapper": 0x144D264F0},
    "u09_ClearSearchCount": {"impl": 0x144E1A020, "wrapper": None},
    "u10_GetSkipCost": {"impl": 0x144E0A690, "wrapper": None},
    "u10_CanAdvanceChallenge": {"impl": 0x144E08170, "wrapper": None},
    "u10_AdvanceChallengeRounds": {"impl": 0x144E13590, "wrapper": None},
    "u10_ChallengeCanAdvance5": {"impl": 0x144D90BE0, "wrapper": None},
    "u10_ChallengeCanAdvance10": {"impl": 0x144D90B70, "wrapper": None},
    "u10_ChallengeAdvanceCommand": {"impl": 0x144D72570, "wrapper": None},
    "u10_ChallengeManagerCtor": {"impl": 0x144D72540, "wrapper": None},
    "u10_GameLevelDataAssetCtor": {"impl": 0x144DE6870, "wrapper": None},
    "u10_LevelDataResolve": {"impl": 0x144E0AEC0, "wrapper": None},
    "u10_GetMaxLevel": {"impl": 0x144E0B640, "wrapper": None},
    "u10_SetLevelWinCount": {"impl": 0x144E12A30, "wrapper": None},
    "u10_TouchProgress": {"impl": 0x144E0D290, "wrapper": None},
    "u15_LevelAdvanceGate": {"impl": 0x144E2E820, "wrapper": None},
    "u15_IsFinalLevelCleared": {"impl": 0x144E2E9B0, "wrapper": None},
    "u15_ApproveLevelAdvance": {"impl": 0x144D72660, "wrapper": None},
    "u15_TryAdvanceGameLevelOnRoundStart": {"impl": 0x144E35B20, "wrapper": None},
    "u15_ExtractKeyId": {"impl": 0x144E34710, "wrapper": None},
    "u15_SetApprovalByte": {"impl": 0x144E29B80, "wrapper": None},
    "u15_CanAdvanceWithRoundDelta": {"impl": 0x144E35E40, "wrapper": None},
    "u15_GetClearedRound": {"impl": 0x144E0A7A0, "wrapper": None},
    "u20_ReturnKeyItemOnCurrentWin": {"impl": 0x144E35A30, "wrapper": 0x144D27660},
    "u20_GatherReturnKeys": {"impl": 0x144E2B060, "wrapper": None},
    "save_ReadFromSaveData": {"impl": 0x144E31EC0, "wrapper": 0x144D26460},
    "save_WriteToSaveData": {"impl": 0x144E35E90, "wrapper": 0x144D2AD20},
    "demo_DemoBuildPredicate": {"impl": 0x144480680, "wrapper": None},
}

# Tiny leaf functions that carry no .pdata RUNTIME_FUNCTION record in this
# image; verified by raw byte hash in static_facts() instead.
LEAF_FUNCS = {
    "u10_GetMaxLevel",          # <64 bytes leaf, has pdata? no
    "u15_SetApprovalByte",      # c6 81 1a 03 00 00 01 c3
    "u15_GetClearedRound",      # 8b 81 70 02 00 00 c3
    "demo_DemoBuildPredicate",  # 32 c0 c3 cc
}

MASK64 = (1 << 64) - 1
MASK32 = (1 << 32) - 1


def s32(v: int) -> int:
    v &= MASK32
    return v - (1 << 32) if v >= (1 << 31) else v


def hx(v: int | None) -> str:
    return "NULL" if not v else f"0x{v:x}"


class PEImage:
    """Read-only raw-file view of the shipping PE plus .pdata function bounds."""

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
        self.pdata: dict[int, tuple[int, int]] = {}
        try:
            dd = self.pe.OPTIONAL_HEADER.DATA_DIRECTORY[3]
            off = self.va_to_off(self.image_base + dd.VirtualAddress)
            if off is not None:
                for i in range(dd.Size // 12):
                    beg, end, _unwind = struct.unpack_from("<III", self.raw, off + i * 12)
                    if beg and end > beg:
                        self.pdata[self.image_base + beg] = (self.image_base + beg, self.image_base + end)
        except Exception:
            self.pdata = {}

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

    def body_bounds(self, va: int) -> tuple[int, str]:
        """Full function extent.

        This image's .pdata splits some large functions into several adjacent
        RUNTIME_FUNCTION records (chunk ends exactly equal the next begin), so
        contiguous records are merged. Tiny leaf helpers carry no .pdata record
        at all and are bounded by their first C3 ret within 32 bytes.
        """
        bounds = self.pdata.get(va)
        if bounds:
            end = bounds[1]
            while end in self.pdata and self.pdata[end][1] > end:
                end = self.pdata[end][1]
            return end, "pdata_merged"
        raw = self.read(va, 32)
        idx = raw.find(b"\xc3")
        end = va + (idx + 1 if idx >= 0 else len(raw))
        return end, "leaf_to_ret"

    def body(self, va: int) -> bytes:
        end, _kind = self.body_bounds(va)
        return self.read(va, max(end - va, 1))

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
    """Maps the PE once; each vector gets fresh synthetic memory and stubs."""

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
        self._grow_seq = 0
        self._resize_seq = 0
        self._add_seq = 0
        self._copy_seq = 0
        self.uc.hook_add(
            UC_HOOK_CODE, self._on_synth_code,
            begin=SYNTH_CODE_BASE, end=SYNTH_CODE_BASE + SYNTH_CODE_SIZE - 1,
        )

    def w8(self, va: int, v: int) -> None:
        self.uc.mem_write(va, struct.pack("<B", v & 0xFF))

    def w16(self, va: int, v: int) -> None:
        self.uc.mem_write(va, struct.pack("<H", v & 0xFFFF))

    def w32(self, va: int, v: int) -> None:
        self.uc.mem_write(va, struct.pack("<I", v & MASK32))

    def w64(self, va: int, v: int) -> None:
        self.uc.mem_write(va, struct.pack("<Q", v & MASK64))

    def r8(self, va: int) -> int:
        return struct.unpack("<B", self.uc.mem_read(va, 1))[0]

    def r32(self, va: int) -> int:
        return struct.unpack("<I", self.uc.mem_read(va, 4))[0]

    def r32s(self, va: int) -> int:
        return s32(self.r32(va))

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

    def prepare(self) -> None:
        # Reset scratch per vector so synthetic objects never alias across runs.
        self._scratch_next = SCRATCH_BASE
        self._tramp_next = SYNTH_CODE_BASE + 0x20
        self._cur_stubs = {}
        self._cur_tramps = {}
        self._restores = []
        self._hook_error = None
        self.sentinel_hit = False
        self.calls = []
        self.labels = {}
        self._grow_seq = self._resize_seq = self._add_seq = self._copy_seq = 0

    def set_stub(self, va: int, handler) -> None:
        self._cur_stubs[va] = handler
        if va not in self._hooked_stubs:
            def cb(uc, address, size, user_data, _va=va):
                handler_now = self._cur_stubs.get(_va)
                if handler_now is not None:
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

    def run(self, entry: int, rcx=0, rdx=0, r8=0, r9=0,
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
# Static facts and checks
# ---------------------------------------------------------------------------

def asset_crosscheck() -> dict:
    base = REPO_ROOT / "analysis" / "gameplay"
    es = json.loads((base / "event_scripts_decoded.json").read_text(encoding="utf-8"))
    sm = json.loads((base / "search_mode.json").read_text(encoding="utf-8"))
    da_raw = (base / "data_assets.json").read_text(encoding="utf-8")
    gl = json.loads((base / "extracted" / "data" / "game_levels.json").read_text(encoding="utf-8"))
    gl_raw = (base / "extracted" / "data" / "game_levels.json").read_text(encoding="utf-8")
    es_paths = [a.get("asset_path", "") for a in es.get("assets", [])]
    stool = next((e for e in sm.get("event_scripts", []) if e.get("name") == "CS_Serach_ConfirmFinishSearch"), None)
    ref060 = next((r for r in sm.get("referenced_event_scripts", [])
                   if "CS_EVENT_060_00" in json.dumps(r)), None)
    ref060_01 = next((r for r in sm.get("referenced_event_scripts", [])
                      if r.get("name") == "CS_EVENT_060_01"), None)
    ac = sm.get("asset_reference_check", {})
    missing = [m.get("package", "") for m in ac.get("missing_packages", [])]
    switch_cases = []
    blackbelt_text = []
    if stool:
        tree0 = stool.get("tree", [{}])[0]
        for node in tree0.get("then", []):
            if node.get("cmd") == "ShowBlackBelt":
                blackbelt_text.append(node.get("props", {}).get("Text"))
        for node in tree0.get("else", []):
            if node.get("cmd") == "Switch":
                for case in node.get("cases", []):
                    conds = [c.get("class") for c in case.get("conditions", [])]
                    runs = [r.get("props", {}).get("Script", {}).get("Path")
                            for r in case.get("then", []) if r.get("cmd") == "RunScript"]
                    switch_cases.append({"conditions": conds, "runs": runs})
    return {
        "event_scripts_decoded_assets": len(es.get("assets", [])),
        "event_scripts_decoded_060_00_assets": sum("CS_EVENT_060_00" in p for p in es_paths),
        "event_scripts_decoded_060_01_assets": sum("CS_EVENT_060_01" in p for p in es_paths),
        "search_mode_event_scripts": len(sm.get("event_scripts", [])),
        "search_mode_referenced_event_scripts": len(sm.get("referenced_event_scripts", [])),
        "search_mode_missing_scripts": sm.get("counts", {}).get("referenced_event_scripts_missing"),
        "missing_packages": missing,
        "stool_script_present": bool(stool and stool.get("present")),
        "stool_script_run_scripts": list(stool.get("run_scripts", [])) if stool else [],
        "stool_script_has_060_00_ref": bool(stool and any("CS_EVENT_060_00" in r for r in stool.get("run_scripts", []))),
        "stool_blackbelt_text": blackbelt_text,
        "stool_switch_cases": switch_cases,
        "ref_060_00_present": ref060.get("present") if ref060 else None,
        "ref_060_00_referenced_by": ref060.get("referenced_by") if ref060 else None,
        "ref_060_01_present": ref060_01.get("present") if ref060_01 else None,
        "data_assets_raw_060_00_count": da_raw.count("CS_EVENT_060_00"),
        "game_levels_assets": len(gl.get("assets", [])),
        "game_levels_raw_ChallengeSkipOptions_count": gl_raw.count("ChallengeSkipOptions"),
    }


def static_facts(pe: PEImage) -> dict:
    funcs = {}
    for name, meta in FUNCS.items():
        entry = meta["impl"]
        body = pe.body(entry)
        end_va, extent_kind = pe.body_bounds(entry)
        bounds = pe.pdata.get(entry)
        rec = {
            "impl_va": f"0x{entry:x}",
            "wrapper_va": f"0x{meta['wrapper']:x}" if meta.get("wrapper") else None,
            "in_text": pe.is_text(entry),
            "entry32_sha256": hashlib.sha256(pe.read(entry, 32)).hexdigest(),
            "body_size": len(body),
            "body_end_va": f"0x{end_va:x}",
            "body_extent": extent_kind,
            "body_sha256": hashlib.sha256(body).hexdigest(),
            "pdata_first_chunk_end_va": f"0x{bounds[1]:x}" if bounds else None,
        }
        if meta.get("thunk"):
            th = meta["thunk"]
            tb = pe.read(th, 5)
            rel = struct.unpack("<i", tb[1:5])[0] if len(tb) == 5 and tb[0] == 0xE9 else None
            rec["thunk_va"] = f"0x{th:x}"
            rec["thunk_target"] = f"0x{th + 5 + rel:x}" if rel is not None else None
            rec["thunk_targets_body"] = bool(rel is not None and th + 5 + rel == entry)
        funcs[name] = rec

    strings = {}
    for name, (va, kind) in STRINGS.items():
        raw = pe.read(va, 96)
        if kind == "ascii":
            val = raw.split(b"\x00")[0].decode("ascii", "replace")
            strings[name] = {"va": f"0x{va:x}", "kind": kind, "value": val}
        elif kind == "utf16":
            val = raw.decode("utf-16le", "replace").split("\x00")[0]
            strings[name] = {"va": f"0x{va:x}", "kind": kind, "value": val}
        else:
            ptr = struct.unpack_from("<Q", raw, 0)[0]
            meta = struct.unpack_from("<Q", raw, 0x30)[0]
            name_ptr = pe.read(ptr, 48).split(b"\x00")[0].decode("ascii", "replace")
            strings[name] = {
                "va": f"0x{va:x}", "kind": kind, "name_ptr": f"0x{ptr:x}",
                "name": name_ptr, "meta_qword": f"0x{meta:x}",
                "offset": f"0x{meta >> 16:x}", "flag": f"0x{meta & 0xffff:x}",
            }

    demo_thunk = pe.read(ADDR_DEMO_THUNK, 5)
    rel = struct.unpack("<i", demo_thunk[1:5])[0] if len(demo_thunk) == 5 and demo_thunk[0] == 0xE9 else None
    tokens = {}
    for tok in TOKEN_SCAN:
        tokens[tok] = {
            "ascii_count": pe.raw.count(tok.encode("ascii")),
            "utf16_count": pe.raw.count(tok.encode("utf-16le")),
        }

    return {
        "exe": {
            "path": str(pe.path), "size": pe.size, "sha256": pe.sha256,
            "image_base": f"0x{pe.image_base:x}", "size_of_image": pe.size_of_image,
            "pdata_entries": len(pe.pdata),
        },
        "identity_ok": (
            pe.sha256 == EXPECTED_SHA256 and pe.size == EXPECTED_SIZE
            and pe.image_base == EXPECTED_IMAGE_BASE
        ),
        "raw_checks": {
            "demo_build_stub": {
                "va": f"0x{ADDR_DEMO_STUB:x}", "bytes": pe.read(ADDR_DEMO_STUB, 8).hex(),
                "expect_32c0c3cc": pe.read(ADDR_DEMO_STUB, 4).hex() == "32c0c3cc",
            },
            "set_approval_byte": {
                "va": f"0x{ADDR_SET_APPROVAL:x}", "bytes": pe.read(ADDR_SET_APPROVAL, 12).hex(),
                "expect": pe.read(ADDR_SET_APPROVAL, 8).hex() == "c6811a03000001c3",
            },
            "demo_thunk": {
                "va": f"0x{ADDR_DEMO_THUNK:x}", "bytes": demo_thunk.hex(),
                "target": f"0x{ADDR_DEMO_THUNK + 5 + rel:x}" if rel is not None else None,
                "targets_demo_stub": bool(rel is not None and ADDR_DEMO_THUNK + 5 + rel == ADDR_DEMO_STUB),
            },
            "memcpy_iat": {"va": f"0x{ADDR_MEMCPY_IAT:x}", "raw": pe.read(ADDR_MEMCPY_IAT, 8).hex()},
            "memmove_iat": {"va": f"0x{ADDR_MEMMOVE_IAT:x}", "raw": pe.read(ADDR_MEMMOVE_IAT, 8).hex()},
            "weak_ptr_global": {"va": f"0x{ADDR_WEAK_PTR_GLOBAL:x}"},
        },
        "strings": strings,
        "tokens": tokens,
        "functions": funcs,
        "asset_crosscheck": asset_crosscheck(),
    }


def evaluate_static_checks(f: dict) -> dict:
    fn = f["functions"]
    tok = f["tokens"]
    rc = f["raw_checks"]
    ac = f["asset_crosscheck"]
    st = f["strings"]
    return {
        "exe_identity_size_sha256_imagebase": f["identity_ok"],
        # Leaf helpers <=8 bytes have no .pdata unwind entry; every other
        # registered body must resolve to a .pdata record (merged across the
        # adjacent split chunks this image uses for some large functions).
        "pdata_function_bounds_resolved": all(
            fn[n]["pdata_first_chunk_end_va"] is not None
            and fn[n]["body_extent"] == "pdata_merged"
            for n in FUNCS if n not in LEAF_FUNCS
        ),
        "leaf_functions_in_text_no_pdata": all(
            fn[n]["in_text"] and fn[n]["pdata_first_chunk_end_va"] is None
            and fn[n]["body_extent"] == "leaf_to_ret" for n in LEAF_FUNCS
        ),
        "all_registered_entries_in_text": all(v["in_text"] for v in fn.values()),
        "demo_build_stub_32c0c3cc": rc["demo_build_stub"]["expect_32c0c3cc"],
        "set_approval_mov_byte_31a_1_ret": rc["set_approval_byte"]["expect"],
        "demo_thunk_jmp_demo_stub": rc["demo_thunk"]["targets_demo_stub"],
        "onupdatealcohol_thunk_jmp_body": fn["u09_OnUpdateAlcohol"]["thunk_targets_body"],
        "string_challenge_skip_options_ascii": st["ChallengeSkipOptions_ascii"]["value"] == "ChallengeSkipOptions",
        "descriptor_challenge_skip_options_offset_40": (
            st["SYS_DESCRIPTOR_ChallengeSkipOptions"]["name"] == "ChallengeSkipOptions"
            and st["SYS_DESCRIPTOR_ChallengeSkipOptions"]["meta_qword"] == "0x400001"
        ),
        "demo_build_string_ascii": st["DemoBuild_ascii"]["value"] == "DemoBuild",
        "class_names_utf16": (
            st["BCS_GameLevelDataAsset_utf16"]["value"] == "BCS_GameLevelDataAsset"
            and st["BCS_SoulSubsystem_utf16"]["value"] == "BCS_SoulSubsystem"
        ),
        "key_item_names_utf16": (
            st["KEY_GOLD_utf16"]["value"] == "KEY_GOLD"
            and st["KEY_SILVER_utf16"]["value"] == "KEY_SILVER"
            and st["KEY_GODDESS_FRAGMENT_utf16"]["value"] == "KEY_GODDESS_FRAGMENT"
        ),
        "exe_token_counts_match_observed": all(
            (tok[t]["ascii_count"], tok[t]["utf16_count"]) == exp
            for t, exp in EXPECTED_TOKENS.items()
        ),
        "asset_060_00_absent_060_01_present": (
            ac["event_scripts_decoded_assets"] == 126
            and ac["event_scripts_decoded_060_00_assets"] == 0
            and ac["event_scripts_decoded_060_01_assets"] == 1
            and ac["ref_060_00_present"] is False
            and ac["ref_060_01_present"] is True
        ),
        "stool_branch_references_missing_060_00": (
            ac["stool_script_present"]
            and ac["stool_script_has_060_00_ref"]
            and ac["stool_blackbelt_text"] == ["@text:DA_LocalizeTextData_UI:SYS_BAR_FAMROOM_STOOL"]
            and len(ac["stool_switch_cases"]) == 5
            and ac["stool_switch_cases"][0]["conditions"] == ["DemoBuild", "HasKey"]
            and ac["stool_switch_cases"][0]["runs"] == ["@ref:/Game/Bacchus/EventScript/Event/EVENT_060/CS_EVENT_060_00"]
            and ac["stool_switch_cases"][4]["conditions"] == []
        ),
        "search_mode_missing_packages_include_060_00_and_gradient": (
            ac["search_mode_event_scripts"] == 27
            and ac["search_mode_referenced_event_scripts"] == 19
            and ac["search_mode_missing_scripts"] == 1
            and any("CS_EVENT_060_00" in p for p in ac["missing_packages"])
            and any("T_SRS_G_NoGradient" in p for p in ac["missing_packages"])
        ),
        "data_assets_and_levels_do_not_define_060_00_or_skip_options": (
            ac["data_assets_raw_060_00_count"] == 0
            and ac["game_levels_assets"] == 5
            and ac["game_levels_raw_ChallengeSkipOptions_count"] == 0
        ),
    }


# ---------------------------------------------------------------------------
# Vector framework and shared synthetic-object builders
# ---------------------------------------------------------------------------

def run_vector(emu: Emulator, *, vid: str, fn_name: str, entry_va: int,
               wrapper_va: int | None, desc: str, stub_boundaries: list[str],
               setup) -> dict:
    emu.prepare()
    spec = setup(emu)
    regs = spec.get("regs", {})
    run_error = None
    try:
        rax = emu.run(
            entry_va, rcx=regs.get("rcx", 0), rdx=regs.get("rdx", 0),
            r8=regs.get("r8", 0), r9=regs.get("r9", 0),
        )
    except Exception as exc:
        rax = 0
        run_error = f"{type(exc).__name__}:{exc}"
    calls = emu.finish()
    assertions = []
    for name, expected, fn in spec.get("checks", []):
        try:
            actual = fn(rax, calls)
        except Exception as exc:  # keep vector output structured on failed probe
            actual = f"ERROR:{type(exc).__name__}:{exc}"
        assertions.append({
            "name": name, "expected": expected, "actual": actual,
            "pass": actual == expected,
        })
    vec = {
        "id": vid, "function": fn_name, "entry_va": f"0x{entry_va:x}",
        "wrapper_va": f"0x{wrapper_va:x}" if wrapper_va else None,
        "entry_sha256_32": hashlib.sha256(emu.pe.read(entry_va, 32)).hexdigest(),
        "entry_body_sha256": hashlib.sha256(emu.pe.body(entry_va)).hexdigest(),
        "rax": f"0x{rax & MASK64:x}",
        "description": desc,
        "stub_boundaries": list(stub_boundaries),
        "inputs": spec.get("inputs", {}),
        "stub_calls": calls,
        "assertions": assertions,
        "assertions_total": len(assertions),
        "assertions_pass": sum(1 for a in assertions if a["pass"]),
    }
    if run_error:
        vec["error"] = run_error
    vec["pass"] = (
        run_error is None and vec["assertions_total"] > 0
        and vec["assertions_pass"] == vec["assertions_total"]
    )
    if spec.get("extra"):
        vec.update(spec["extra"])
    return vec


def named(calls: list[dict], key: str) -> list[dict]:
    return [c for c in calls if key in c.get("stub", "")]


def call_count(calls: list[dict], key: str) -> int:
    return len(named(calls, key))


def log_call(emu: Emulator, name: str, va: int, extra: dict | None = None):
    uc = emu.uc
    rec = {
        "stub": name, "va": f"0x{va:x}",
        "rcx": hx(emu.reg(UC_X86_REG_RCX)),
        "rdx": hx(emu.reg(UC_X86_REG_RDX)),
        "r8": hx(emu.reg(UC_X86_REG_R8)),
        "r9": hx(emu.reg(UC_X86_REG_R9)),
    }
    if extra:
        rec.update(extra)
    emu.calls.append(rec)
    return rec


def install_simple_stub(e: Emulator, va: int, name: str, ret=0):
    def h(uc, emu):
        log_call(emu, name, va)
        return ret
    e.set_stub(va, h)


def install_broadcast_stub(e: Emulator):
    def h(uc, emu):
        rcx = emu.reg(UC_X86_REG_RCX)
        rdx = emu.reg(UC_X86_REG_RDX)
        rec = {
            "stub": "0x142302eb0 broadcast", "va": "0x142302eb0",
            "delegate": hx(rcx), "delegate_label": emu.label_of(rcx),
            "payload_ptr": hx(rdx),
        }
        try:
            rec["payload_i32"] = [emu.r32s(rdx), emu.r32s(rdx + 4)]
            rec["payload_qword"] = hx(emu.r64(rdx))
            rec["payload_qword2"] = hx(emu.r64(rdx + 8))
        except Exception:
            pass
        emu.calls.append(rec)
        return 0
    e.set_stub(0x142302EB0, h)


def make_class_object(e: Emulator, label: str = "game_class") -> int:
    """Class metadata satisfying the repeated class check pattern.

    C+0x38 = count (1); C+0x30 = pointer to a table whose [count] == C+0x30.
    The table form also serves 0x144d72660, which treats the returned class
    pointer as the checked object.
    """
    c = e.alloc(0x50)
    arr = e.alloc(0x18)
    e.w64(c + 0x30, arr)
    e.w32(c + 0x38, 1)
    e.w64(arr + 8, c + 0x30)
    e.label(c, label)
    return c


def make_resolved_object(e: Emulator, key_id: int, class_obj: int, *,
                         pass_check: bool = True, label: str | None = None) -> int:
    """Reflected object R: R+0x10 -> S; S+0x38=1; S+0x30=table; table[1]==C+0x30; R+0x2c=key."""
    r = e.alloc(0x48)
    s = e.alloc(0x48)
    arr = e.alloc(0x18)
    e.w64(r + 0x10, s)
    e.w32(s + 0x38, 1)
    e.w64(s + 0x30, arr)
    e.w64(arr + 8, (class_obj + 0x30) if pass_check else 0)
    e.w64(r + 0x2c, key_id)
    if label:
        e.label(r, label)
    return r


def install_resolvers(e: Emulator, mapping: dict[int, object], class_specs: list[tuple[int, int]]) -> None:
    """Install shared softref resolver + class resolvers.

    mapping[entry_base] is either an int returned on every lookup or a list
    consumed until its last element, which then repeats. This supports
    [NULL, R] weak-retry sequences while allowing repeated level resolves.
    """
    state = {}
    for base, val in mapping.items():
        state[base] = {"val": val, "i": 0}

    def resolve_h(uc, emu):
        entry = emu.reg(UC_X86_REG_RCX)
        st = state.get(entry)
        rec = {"stub": "0x1414ae5b0 reflect_resolve", "va": "0x1414ae5b0",
               "entry": hx(entry), "entry_label": emu.label_of(entry)}
        if st is None:
            rec["returned"] = "NULL"
            emu.calls.append(rec)
            return 0
        val = st["val"]
        if isinstance(val, list):
            idx = min(st["i"], len(val) - 1)
            ret = val[idx]
            if st["i"] < len(val) - 1:
                st["i"] += 1
            rec["attempt"] = idx + 1
        else:
            ret = val
        rec["returned"] = emu.label_of(ret) if ret else "NULL"
        emu.calls.append(rec)
        return ret or 0

    def weak_h(uc, emu):
        log_call(emu, "0x1414d5a90 weak_resolve", 0x1414D5A90)
        return 0

    e.set_stub(0x1414AE5B0, resolve_h)
    e.set_stub(0x1414D5A90, weak_h)
    for va, class_obj in class_specs:
        def make_class_h(_va, _c):
            def h(uc, emu):
                log_call(emu, f"0x{_va:x} class_resolver", _va,
                         {"returned": emu.label_of(_c)})
                return _c
            return h
        e.set_stub(va, make_class_h(va, class_obj))


def install_progress_resolver(e: Emulator, progress: int, va: int = 0x144E2DC40) -> None:
    def h(uc, emu):
        log_call(emu, f"0x{va:x} progress_resolver", va, {"returned": emu.label_of(progress)})
        return progress
    e.set_stub(va, h)


def layout_entries(e: Emulator, class_obj: int, specs: list, mapping: dict,
                   label: str = "entries") -> int:
    """Lay out 0x28-stride reflected entries.

    specs: list of (flag_nonzero: bool, steps) where steps is a list of
    None | (key_id, pass_check).
    """
    block = e.alloc(max(len(specs), 1) * 0x28)
    e.label(block, label)
    for i, (flag, steps) in enumerate(specs):
        eb = block + i * 0x28
        if flag:
            e.w64(eb + 8, 1)
        seq = []
        for step in steps:
            if step is None:
                seq.append(0)
            else:
                key, ok = step
                seq.append(make_resolved_object(e, key, class_obj, pass_check=ok))
        mapping[eb] = seq if len(seq) != 1 else seq[0]
    return block


def make_level(e: Emulator, class_key: int, *, tag: str = "level_data",
               flag90: int = 1, flag91: int = 0, win_threshold: int = 0,
               skip_pairs: list[tuple[int, int]] | None = None,
               required: list | None = None,
               strip: list | None = None,
               groups: list[tuple[int, list]] | None = None,
               resolver_map: dict | None = None) -> int:
    # 0x144e0aec0 returns the resolved UObject R itself after validating its
    # class token (S=[R+0x10]); all asset fields live on R.
    L = e.alloc(0x180)
    e.label(L, tag)
    s = e.alloc(0x48)
    arr = e.alloc(0x18)
    e.w64(L + 0x10, s)
    e.w32(s + 0x38, 1)
    e.w64(s + 0x30, arr)
    e.w64(arr + 8, class_key + 0x30)
    e.w8(L + 0x90, flag90)
    e.w8(L + 0x91, flag91)
    e.w32(L + 0xA8, win_threshold)
    rmap = resolver_map if resolver_map is not None else {}
    if skip_pairs:
        arr = e.alloc(len(skip_pairs) * 8)
        for i, (key, cost) in enumerate(skip_pairs):
            e.w32(arr + i * 8, key)
            e.w32(arr + i * 8 + 4, cost)
        e.w64(L + 0x40, arr)
        e.w32(L + 0x48, len(skip_pairs))
    if required is not None:
        block = layout_entries(e, class_key, required, rmap, "required_key_entries")
        e.w64(L + 0x98, block)
        e.w32(L + 0xA0, len(required))
    if strip is not None:
        block = layout_entries(e, class_key, strip, rmap, "key_strip_entries")
        e.w64(L + 0x70, block)
        e.w32(L + 0x78, len(strip))
    if groups is not None:
        garr = e.alloc(max(len(groups), 1) * 0x18)
        e.label(garr, "return_groups")
        for gi, (index, specs) in enumerate(groups):
            ga = garr + gi * 0x18
            e.w32(ga, index)
            block = layout_entries(e, class_key, specs, rmap, f"return_group_{index}_{gi}")
            e.w64(ga + 8, block)
            e.w32(ga + 0x10, len(specs))
        e.w64(L + 0x80, garr)
        e.w32(L + 0x88, len(groups))
    return L


def make_progress(e: Emulator, level_data: int, *, level: int = 1, coins: int = 0,
                  round: int = 0, cleared: int = 0, win: int = 0,
                  tag: str = "progress", alloc_size: int = 0x440) -> int:
    p = e.alloc(alloc_size)
    e.label(p, tag)
    e.w32(p + 0x19C, level)
    e.w32(p + 0x238, coins)
    e.w32(p + 0x26C, round)
    e.w32(p + 0x270, cleared)
    e.w32(p + 0x274, win)
    e.w64(p + 0x2D0, level_data)
    return p


def make_progress_with_levels(e: Emulator, level_specs: list[dict], *,
                              class_key: int, class_level: int,
                              resolver_map: dict | None = None,
                              data_tag: str = "progress_data") -> tuple[int, list[int], int]:
    """Build progress-data with softref level array + synthetic level objects.

    level_specs items: {"meta": {...make_level kwargs...}, "cur_level": ...}
    The progress object is returned with level defaulting to spec 0's cur_level;
    caller may overwrite [progress+0x19c].
    """
    rmap = resolver_map if resolver_map is not None else {}
    data = e.alloc(0x160)
    e.label(data, data_tag)
    entries = e.alloc(max(len(level_specs), 1) * 0x28)
    e.label(entries, "level_softref_entries")
    e.w32(data + 0x120, len(level_specs))
    e.w64(data + 0x118, entries)
    levels = []
    for i, spec in enumerate(level_specs):
        meta = dict(spec.get("meta", {}))
        L = make_level(e, class_level, resolver_map=rmap, tag=f"level_{i+1}", **meta)
        levels.append(L)
        rmap[entries + i * 0x28] = L
    cur = level_specs[0].get("cur_level", 1) if level_specs else 1
    p = make_progress(e, data, level=cur,
                      coins=level_specs[0].get("coins", 0) if level_specs else 0,
                      round=level_specs[0].get("round", 0) if level_specs else 0,
                      cleared=level_specs[0].get("cleared", 0) if level_specs else 0,
                      win=level_specs[0].get("win", 0) if level_specs else 0)
    return p, levels, data


def install_grow_stub(e: Emulator):
    """TArray grow 0x14113f360: ecx=0x408 (8-byte elems), rdx=&TArray, r8=&cap."""
    def h(uc, emu):
        ecx = emu.reg(UC_X86_REG_RCX) & MASK32
        arr = emu.reg(UC_X86_REG_RDX)
        cap_ptr = emu.reg(UC_X86_REG_R8)
        count = emu.r32s(arr + 8)
        cap = emu.r32s(cap_ptr)
        new_cap = max(cap * 2, count + 1, 1)
        new_buf = emu.alloc((new_cap + 1) * 8)
        old_buf = emu.r64(arr)
        old_count = max(count, 0)
        if old_buf and old_count:
            uc.mem_write(new_buf, bytes(uc.mem_read(old_buf, old_count * 8)))
        emu.w64(arr, new_buf)
        emu.w32(cap_ptr, new_cap)
        emu.label(new_buf, f"grown_array_{emu._grow_seq}")
        emu._grow_seq += 1
        emu.calls.append({
            "stub": "0x14113f360 array_grow", "va": "0x14113f360",
            "ecx": hx(ecx), "arr": hx(arr), "old_count": count, "old_cap": cap,
            "new_cap": new_cap, "returned_index": old_count,
        })
        return old_count
    e.set_stub(0x14113F360, h)


def install_add_stub(e: Emulator, va: int = 0x1412BC710, name: str = "0x1412bc710 array_add"):
    """TArray add (qword) helper: rcx=&TArray, rdx=&qword value."""
    def h(uc, emu):
        arr = emu.reg(UC_X86_REG_RCX)
        val_ptr = emu.reg(UC_X86_REG_RDX)
        val = emu.r64(val_ptr) if val_ptr else 0
        ptr = emu.r64(arr)
        count = emu.r32s(arr + 8)
        cap = emu.r32s(arr + 12)
        if count == cap or not ptr:
            new_cap = max(cap * 2, count + 1, 1)
            new_buf = emu.alloc((new_cap + 1) * 8)
            if ptr and count > 0:
                uc.mem_write(new_buf, bytes(uc.mem_read(ptr, count * 8)))
            ptr = new_buf
            emu.w64(arr, ptr)
            emu.w32(arr + 12, new_cap)
            emu.label(ptr, f"added_array_{emu._add_seq}")
            emu._add_seq += 1
        emu.w64(ptr + count * 8, val)
        emu.w32(arr + 8, count + 1)
        emu.calls.append({
            "stub": name, "va": f"0x{va:x}", "arr": hx(arr),
            "value_ptr": hx(val_ptr), "value": hx(val),
            "old_count": count, "new_count": count + 1,
        })
        return 0
    e.set_stub(va, h)


def install_copyassign_stub(e: Emulator):
    """TArray copy-assign 0x14122a2e0: rcx=dest, rdx=src; copies count qwords."""
    def h(uc, emu):
        dest = emu.reg(UC_X86_REG_RCX)
        src = emu.reg(UC_X86_REG_RDX)
        sptr = emu.r64(src)
        scount = emu.r32s(src + 8)
        buf = emu.alloc(max(scount, 1) * 8 + 8)
        if sptr and scount > 0:
            uc.mem_write(buf, bytes(uc.mem_read(sptr, scount * 8)))
        emu.w64(dest, buf)
        emu.w32(dest + 8, scount)
        emu.w32(dest + 12, max(scount, 1))
        emu.label(buf, f"copyassign_array_{emu._copy_seq}")
        emu._copy_seq += 1
        emu.calls.append({
            "stub": "0x14122a2e0 array_copyassign", "va": "0x14122a2e0",
            "dest": hx(dest), "src": hx(src), "count": scount,
            "values": [hx(emu.r64(sptr + i * 8)) for i in range(max(scount, 0))] if sptr else [],
        })
        return dest
    e.set_stub(0x14122A2E0, h)


def patch_memcpy(e: Emulator):
    def h(uc, emu):
        dst = emu.reg(UC_X86_REG_RCX)
        src = emu.reg(UC_X86_REG_RDX)
        n = emu.reg(UC_X86_REG_R8)
        data = bytes(uc.mem_read(src, n)) if n else b""
        if n:
            uc.mem_write(dst, data)
        emu.calls.append({
            "stub": "memcpy", "va": f"0x{ADDR_MEMCPY_IAT:x}",
            "dst": hx(dst), "src": hx(src), "n": n, "copy_hex": data[:64].hex(),
        })
        return dst
    e.patch_u64(ADDR_MEMCPY_IAT, e.new_tramp(h))


def patch_memmove(e: Emulator):
    def h(uc, emu):
        dst = emu.reg(UC_X86_REG_RCX)
        src = emu.reg(UC_X86_REG_RDX)
        n = emu.reg(UC_X86_REG_R8)
        data = bytes(uc.mem_read(src, n)) if n else b""
        if n:
            uc.mem_write(dst, data)
        emu.calls.append({
            "stub": "memmove", "va": f"0x{ADDR_MEMMOVE_IAT:x}",
            "dst": hx(dst), "src": hx(src), "n": n, "copy_hex": data[:64].hex(),
        })
        return dst
    e.patch_u64(ADDR_MEMMOVE_IAT, e.new_tramp(h))

def install_resize_stub(e: Emulator, va: int = 0x14115D520,
                        name: str = "0x14115d520 array_resize") -> None:
    """TArray resize: ecx=elem, edx=align, r8d=count, r9d=oldcap; stack args
    [rsp+0x28]=TArray*, [rsp+0x30]=count, [rsp+0x38]=cap_ptr at callee entry."""
    def h(uc, emu):
        rsp = emu.reg(UC_X86_REG_RSP)
        tarr = emu.r64(rsp + 0x28)
        count = emu.r64(rsp + 0x30) & MASK32
        cap_ptr = emu.r64(rsp + 0x38)
        elem = emu.reg(UC_X86_REG_RCX) & MASK32
        oldcap = emu.reg(UC_X86_REG_R9) & MASK32
        new_cap = max(count, oldcap, 1)
        buf = emu.alloc((new_cap + 2) * max(elem, 1))
        old_ptr = emu.r64(tarr)
        old_count = emu.r32s(tarr + 8)
        if old_ptr and old_count > 0 and elem:
            n = min(old_count, count) * elem
            if n:
                uc.mem_write(buf, bytes(uc.mem_read(old_ptr, n)))
        emu.w64(tarr, buf)
        emu.w32(tarr + 8, count)
        if cap_ptr:
            emu.w32(cap_ptr, new_cap)
        emu.calls.append({
            "stub": name, "va": f"0x{va:x}",
            "ecx": hx(elem), "edx": hx(emu.reg(UC_X86_REG_RDX) & MASK32),
            "r8": hx(count), "r9": hx(oldcap), "tarray": hx(tarr),
            "count": count, "cap_ptr": hx(cap_ptr),
            "new_ptr": hx(buf), "new_cap": new_cap,
        })
        return buf
    e.set_stub(va, h)


def install_reserve_stub(e: Emulator, va: int = 0x1411400D0,
                         name: str = "0x1411400d0 array_reserve") -> None:
    def h(uc, emu):
        rsp = emu.reg(UC_X86_REG_RSP)
        emu.calls.append({
            "stub": name, "va": f"0x{va:x}",
            "ecx": hx(emu.reg(UC_X86_REG_RCX) & MASK32),
            "edx": hx(emu.reg(UC_X86_REG_RDX) & MASK32),
            "r8": hx(emu.reg(UC_X86_REG_R8) & MASK32),
            "r9": hx(emu.reg(UC_X86_REG_R9)),
            "stack_arg5": hx(emu.r64(rsp + 0x28)),
            "stack_cap_ptr": hx(emu.r64(rsp + 0x30)),
        })
        return 0
    e.set_stub(va, h)


def install_shrink_stub(e: Emulator, va: int = 0x14113FD70,
                        name: str = "0x14113fd70 array_shrink") -> None:
    def h(uc, emu):
        rsp = emu.reg(UC_X86_REG_RSP)
        cap_ptr = emu.r64(rsp + 0x28)
        count = emu.reg(UC_X86_REG_R9) & MASK32
        emu.calls.append({
            "stub": name, "va": f"0x{va:x}",
            "ecx": hx(emu.reg(UC_X86_REG_RCX) & MASK32),
            "edx": hx(emu.reg(UC_X86_REG_RDX) & MASK32),
            "r8": hx(emu.reg(UC_X86_REG_R8)),
            "r9": hx(count), "cap_ptr": hx(cap_ptr),
        })
        return 0
    e.set_stub(va, h)


def install_write_map_resize_stub(e: Emulator, va: int = 0x14113F800,
                                  name: str = "0x14113f800 write_map_reshape") -> None:
    """WriteToSaveData map copy: ecx=0x14, edx=4, r8d=count, r9=map_base,
    [rsp+0x28]=count_ptr, [rsp+0x30]=cap_ptr (callee-entry stack)."""
    def h(uc, emu):
        rsp = emu.reg(UC_X86_REG_RSP)
        count = emu.reg(UC_X86_REG_R8) & MASK32
        base = emu.reg(UC_X86_REG_R9)
        count_ptr = emu.r64(rsp + 0x28)
        cap_ptr = emu.r64(rsp + 0x30)
        elem = emu.reg(UC_X86_REG_RCX) & MASK32
        buf = emu.alloc(max(count, 1) * max(elem, 1) + 8)
        emu.w64(base, buf)
        if count_ptr:
            emu.w32(count_ptr, count)
        if cap_ptr:
            emu.w32(cap_ptr, max(count, 1))
        emu.calls.append({
            "stub": name, "va": f"0x{va:x}",
            "ecx": hx(elem), "edx": hx(emu.reg(UC_X86_REG_RDX) & MASK32),
            "r8": hx(count), "r9_map_base": hx(base),
            "count_ptr": hx(count_ptr), "cap_ptr": hx(cap_ptr),
            "new_ptr": hx(buf),
        })
        return 0
    e.set_stub(va, h)


# ---------------------------------------------------------------------------
# U09: search counter (OnUpdateAlcohol / ReduceSearchCount / ClearSearchCount)
# ---------------------------------------------------------------------------

def make_search_state(e: Emulator, *, f74: int = 2, f78: int = 9,
                      f1f2: int = 0, f213: int = 0, f159: int = 0,
                      tag: str = "search_state") -> int:
    sm = e.alloc(0x260)
    e.label(sm, tag)
    e.w32(sm + 0x74, f74)
    e.w32(sm + 0x78, f78)
    e.w8(sm + 0x1F2, f1f2)
    e.w8(sm + 0x213, f213)
    e.w8(sm + 0x159, f159)
    return sm


def build_u09_vectors(e: Emulator) -> list[dict]:
    """U09 vectors. Expected numeric fields are computed in closed form and
    then compared against memory after executing the original x86 body."""
    vecs: list[dict] = []
    entry = 0x144E20DA0

    def onupd_setup(*, f74, f78, val124, divv, maxv, flags=(0, 0), guard=1,
                    has_obj=True, cfg_nonnull=True):
        def setup(emu):
            sm = make_search_state(e, f74=f74, f78=f78, f1f2=flags[0], f213=flags[1])
            e.label(sm, "search_state")
            install_broadcast_stub(e)
            install_simple_stub(e, 0x141505FD0, "guard_0x141505fd0", ret=guard)
            obj = e.alloc(0x360); e.label(obj, "subsystem_obj")
            install_simple_stub(e, 0x141504AA0, "get_0x141504aa0", ret=obj)
            rdi = e.alloc(0x140); e.label(rdi, "rdi_holder")
            if has_obj:
                e.w64(obj + 0x340, rdi)
            e.w32(rdi + 0x124, val124)
            cfg = e.alloc(0x220); e.label(cfg, "config_0x144e03a70")
            e.w32(cfg + 0x208, divv)
            e.w32(cfg + 0x204, maxv)
            install_simple_stub(e, 0x144E03A70, "cfg_0x144e03a70",
                                ret=cfg if cfg_nonnull else 0)
            # closed-form expected result of the original clamp sequence
            new = None
            if not flags[0] and not flags[1] and guard:
                raw = (val124 // divv) + 1
                ecx = raw if raw < maxv else maxv
                new = ecx if ecx > 1 else 1
            if not has_obj or not cfg_nonnull:
                new = None
            exp74 = f74 if new is None else new
            exp78 = f78 if new is None else new
            def bcs():
                out = []
                if new is not None and f74 != new:
                    out.append([hx(sm + 0x90), [f74, new]])
                if new is not None and f78 != new:
                    out.append([hx(sm + 0x80), [f78, new]])
                return out
            exp_guard = 0 if (flags[0] or flags[1]) else 1
            exp_get = exp_guard if guard else 0
            exp_cfg = exp_get if has_obj else 0
            checks = [
                ("f74_after", exp74, lambda rax, calls: e.r32s(sm + 0x74)),
                ("f78_after", exp78, lambda rax, calls: e.r32s(sm + 0x78)),
                ("broadcasts", bcs(), lambda rax, calls: [
                    [c["delegate"], c.get("payload_i32")] for c in named(calls, "broadcast")]),
                ("guard_calls", exp_guard, lambda rax, calls: call_count(calls, "guard_0x141505fd0")),
                ("getter_calls", exp_get, lambda rax, calls: call_count(calls, "get_0x141504aa0")),
                ("cfg_calls", exp_cfg, lambda rax, calls: call_count(calls, "cfg_0x144e03a70")),
            ]
            return {"regs": {"rcx": sm}, "checks": checks, "inputs": {
                "f74": f74, "f78": f78, "val124": val124, "divisor": divv,
                "max": maxv, "flags": list(flags), "guard": guard,
                "has_obj": has_obj, "cfg_nonnull": cfg_nonnull}}
        return setup

    cases = [
        ("u09_onupdate_clamp", "floor(250/100)+1=3 clamped to max 4 -> 3; both counters broadcast old->3", dict(f74=2, f78=9, val124=250, divv=100, maxv=4)),
        ("u09_onupdate_floor_trunc_and_max", "floor(99/1000)+1=1 (integer div) -> clamp up to 1; broadcasts 3->1, 4->1", dict(f74=3, f78=4, val124=99, divv=1000, maxv=5)),
        ("u09_onupdate_clamp_low_one", "max=0 -> min(raw=3,0)=0 -> max(0,1)=1; old 1/1 unchanged, no broadcast", dict(f74=1, f78=1, val124=250, divv=100, maxv=0)),
        ("u09_onupdate_skip_flag_1f2", "byte sm+0x1f2 suppresses update", dict(f74=2, f78=9, val124=250, divv=100, maxv=4, flags=(1, 0))),
        ("u09_onupdate_skip_flag_213", "byte sm+0x213 suppresses update", dict(f74=2, f78=9, val124=250, divv=100, maxv=4, flags=(0, 1))),
        ("u09_onupdate_guard_false", "0x141505fd0 returns false -> early return", dict(f74=2, f78=9, val124=250, divv=100, maxv=4, guard=0)),
        ("u09_onupdate_no_holder", "subsystem+0x340 null -> early return before config call", dict(f74=2, f78=9, val124=250, divv=100, maxv=4, has_obj=False)),
        ("u09_onupdate_null_config", "0x144e03a70 null -> early return, fields unchanged", dict(f74=2, f78=9, val124=250, divv=100, maxv=4, cfg_nonnull=False)),
    ]
    for vid, desc, kw in cases:
        vecs.append(run_vector(
            e, vid=vid, fn_name="u09_OnUpdateAlcohol", entry_va=entry,
            wrapper_va=None, desc=desc,
            stub_boundaries=["0x142302eb0 broadcast", "0x141505fd0 guard",
                             "0x141504aa0 getter", "0x144e03a70 config getter"],
            setup=onupd_setup(**kw)))

    # ReduceSearchCount 0x144e1b8d0
    def reduce_setup(*, f78, f159=0, lookup_obj=False):
        def setup(emu):
            sm = make_search_state(e, f78=f78, f159=f159)
            install_broadcast_stub(e)
            obj = e.alloc(0x40); e.label(obj, "search_subsystem_tail")
            install_simple_stub(e, 0x144E1A2A0, "lookup_0x144e1a2a0",
                                ret=obj if lookup_obj else 0)
            install_simple_stub(e, 0x144E06500, "tail_0x144e06500", ret=0)
            old = f78
            new = old if f159 else (old - 1)
            if f159:
                exp_bcs = []
            else:
                exp_bcs = [[hx(sm + 0x80), [old, old - 1]]]
            checks = [
                ("f78_after", new, lambda rax, calls: e.r32s(sm + 0x78)),
                ("f159_after", 0, lambda rax, calls: e.r8(sm + 0x159)),
                ("broadcasts", exp_bcs, lambda rax, calls: [
                    [c["delegate"], c.get("payload_i32")] for c in named(calls, "broadcast")]),
                ("lookup_calls", 0 if f159 else 1, lambda rax, calls: call_count(calls, "lookup_0x144e1a2a0")),
                ("tail_calls", 1 if (not f159 and lookup_obj) else 0,
                 lambda rax, calls: call_count(calls, "tail_0x144e06500")),
                ("tail_arg", [hx(obj)] if (not f159 and lookup_obj) else None,
                 lambda rax, calls: [c["rcx"] for c in named(calls, "tail_0x144e06500")] or None),
            ]
            return {"regs": {"rcx": sm}, "checks": checks, "inputs": {"f78": f78, "f159": f159}}
        return setup

    for vid, desc, kw in [
        ("u09_reduce_normal", "counter 3->2, broadcast {3,2} on sm+0x80, lookup returns null", dict(f78=3)),
        ("u09_reduce_tail_call", "counter 3->2 then tail-jump 0x144e06500(subsystem)", dict(f78=3, lookup_obj=True)),
        ("u09_reduce_flag_skip", "byte sm+0x159 set -> cleared to 0, counter untouched, no broadcast", dict(f78=5, f159=1)),
        ("u09_reduce_from_zero", "no lower clamp: 0-1 = -1, broadcast {0,-1}", dict(f78=0)),
    ]:
        vecs.append(run_vector(
            e, vid=vid, fn_name="u09_ReduceSearchCount", entry_va=0x144E1B8D0,
            wrapper_va=None, desc=desc,
            stub_boundaries=["0x142302eb0 broadcast", "0x144e1a2a0 subsystem lookup",
                             "0x144e06500 tail helper"],
            setup=reduce_setup(**kw)))

    # ClearSearchCount 0x144e1a020
    def clear_setup(*, f78, lookup_obj=False):
        def setup(emu):
            sm = make_search_state(e, f78=f78)
            install_broadcast_stub(e)
            obj = e.alloc(0x40); e.label(obj, "search_subsystem_tail")
            install_simple_stub(e, 0x144E1A2A0, "lookup_0x144e1a2a0",
                                ret=obj if lookup_obj else 0)
            install_simple_stub(e, 0x144E06500, "tail_0x144e06500", ret=0)
            if f78 > 0:
                exp_bcs = [[hx(sm + 0x80), [f78, 0]], [hx(sm + 0xa0), [f78, 0]]]
            else:
                exp_bcs = []
            checks = [
                ("f78_after", 0, lambda rax, calls: e.r32s(sm + 0x78)),
                ("broadcasts", exp_bcs, lambda rax, calls: [
                    [c["delegate"], c.get("payload_i32")] for c in named(calls, "broadcast")]),
                ("lookup_calls", 1 if f78 > 0 else 0, lambda rax, calls: call_count(calls, "lookup_0x144e1a2a0")),
                ("tail_calls", 1 if (f78 > 0 and lookup_obj) else 0,
                 lambda rax, calls: call_count(calls, "tail_0x144e06500")),
            ]
            return {"regs": {"rcx": sm}, "checks": checks, "inputs": {"f78": f78}}
        return setup

    for vid, desc, kw in [
        ("u09_clear_positive", "counter 4 -> 0, broadcast {4,0} on sm+0x80 and sm+0xa0, lookup once", dict(f78=4)),
        ("u09_clear_zero", "counter already 0 -> no calls", dict(f78=0)),
        ("u09_clear_tail_call", "clear then tail-jump 0x144e06500(subsystem)", dict(f78=2, lookup_obj=True)),
    ]:
        vecs.append(run_vector(
            e, vid=vid, fn_name="u09_ClearSearchCount", entry_va=0x144E1A020,
            wrapper_va=None, desc=desc,
            stub_boundaries=["0x142302eb0 broadcast", "0x144e1a2a0 subsystem lookup",
                             "0x144e06500 tail helper"],
            setup=clear_setup(**kw)))
    return vecs


# ---------------------------------------------------------------------------
# U10: challenge rounds / skip costs / level data asset
# ---------------------------------------------------------------------------

def make_u10_progress(e: Emulator, *, num_levels: int = 2, cur_level: int = 2,
                      coins: int = 1000, round_field: int = 20, cleared: int = 0,
                      win: int = 1, skip_pairs=None, threshold: int = 10,
                      flag90: int = 1, flag91: int = 0, required=None,
                      strip=None, groups=None):
    cls = make_class_object(e, "class_BCS_GameLevelDataAsset")
    rmap: dict = {}
    specs = []
    for i in range(num_levels):
        is_cur = (i + 1 == cur_level)
        specs.append({
            "cur_level": cur_level if i == 0 else 1,
            "coins": coins, "round": round_field, "cleared": cleared, "win": win,
            "meta": {
                "flag90": flag90 if is_cur else 1,
                "flag91": flag91 if is_cur else 0,
                "win_threshold": threshold,
                "skip_pairs": skip_pairs,
                "required": required, "strip": strip, "groups": groups,
            },
        })
    p, levels, data = make_progress_with_levels(
        e, specs, class_key=cls, class_level=cls, resolver_map=rmap)
    install_resolvers(e, rmap, [(0x144D0C0F0, cls), (0x144D053B0, cls)])
    return p, levels, data, cls, rmap


def build_u10_vectors(e: Emulator) -> list[dict]:
    vecs: list[dict] = []
    PAIRS = [(5, 400), (10, 800)]

    # GetSkipCost 0x144e0a690
    def skip_setup(*, num_levels=1, cur_level=1, skip_pairs=PAIRS, null_data=False, key=5):
        def setup(emu):
            if null_data:
                p = make_progress(e, 0, level=cur_level)
                checks = [
                    ("ret_minus1", 0xFFFFFFFF, lambda rax, calls: rax & MASK32),
                    ("resolve_calls", 0, lambda rax, calls: call_count(calls, "reflect_resolve")),
                ]
                return {"regs": {"rcx": p, "rdx": key}, "checks": checks,
                        "inputs": {"key": key, "progress_data": None}}
            p, levels, data, cls, rmap = make_u10_progress(
                e, num_levels=num_levels, cur_level=cur_level, skip_pairs=skip_pairs)
            cost = None
            for k, c in (skip_pairs or []):
                if k == key:
                    cost = c
                    break
            if not (1 <= cur_level <= num_levels):
                exp = 0xFFFFFFFF
            else:
                exp = 0xFFFFFFFF if cost is None else cost
            checks = [
                ("ret_cost", exp, lambda rax, calls: rax & MASK32),
                ("resolve_calls", 1 if (1 <= cur_level <= num_levels) else 0,
                 lambda rax, calls: call_count(calls, "reflect_resolve")),
                ("class_calls", 1 if (1 <= cur_level <= num_levels) else 0,
                 lambda rax, calls: call_count(calls, "class_resolver")),
            ]
            return {"regs": {"rcx": p, "rdx": key}, "checks": checks, "inputs": {
                "key": key, "num_levels": num_levels, "cur_level": cur_level}}
        return setup

    for vid, desc, kw in [
        ("u10_skipcost_key5", "level 1 ChallengeSkipOptions [5,400] -> 400", dict(key=5)),
        ("u10_skipcost_key10", "level 1 ChallengeSkipOptions [10,800] -> 800", dict(key=10)),
        ("u10_skipcost_miss", "key 7 absent -> 0xffffffff", dict(key=7)),
        ("u10_skipcost_null_level_data", "progress+0x2d0 null -> 0xffffffff, resolver not called", dict(null_data=True)),
        ("u10_skipcost_level_oob", "cur_level 2 with 1 level -> 0x144e0aec0 null -> 0xffffffff", dict(cur_level=2)),
    ]:
        vecs.append(run_vector(
            e, vid=vid, fn_name="u10_GetSkipCost", entry_va=0x144E0A690,
            wrapper_va=None, desc=desc,
            stub_boundaries=["0x144e0aec0 level resolve (real)", "0x1414ae5b0 softref resolve",
                             "0x144d0c0f0 class resolve"],
            setup=skip_setup(**kw)))

    # CanAdvanceChallenge 0x144e08170
    def can_setup(*, num_levels=2, cur_level=2, coins=1000, win=1, skip_pairs=PAIRS,
                  threshold=10, flag90=1, option_key=5):
        def setup(emu):
            p, levels, data, cls, rmap = make_u10_progress(
                e, num_levels=num_levels, cur_level=cur_level, coins=coins, win=win,
                skip_pairs=skip_pairs, threshold=threshold, flag90=flag90)
            # closed-form predicate mirror of the recovered gates
            exp = 0
            if num_levels > 1 and cur_level == num_levels:
                L = levels[cur_level - 1]
                cost = None
                for k, c in (skip_pairs or []):
                    if k == option_key:
                        cost = c
                        break
                if (cost is not None and cost >= 0 and flag90 != 0
                        and win + 1 >= 1 and option_key > 0 and coins >= cost
                        and threshold > 0 and (win + 1 + option_key) <= threshold):
                    exp = 1
            exp_class = 2 if (num_levels > 1 and cur_level == num_levels) else 0
            checks = [
                ("al_result", exp, lambda rax, calls: rax & 0xFF),
                ("class_calls", exp_class, lambda rax, calls: call_count(calls, "class_resolver")),
            ]
            return {"regs": {"rcx": p, "rdx": option_key}, "checks": checks, "inputs": {
                "option_key": option_key, "num_levels": num_levels, "cur_level": cur_level,
                "coins": coins, "win": win, "threshold": threshold, "flag90": flag90,
                "skip_pairs": skip_pairs}}
        return setup

    for vid, desc, kw in [
        ("u10_canadvance5_true", "final level 2/2, option 5 cost 400, coins 1000, win 1+1+5<=10 -> true", dict(option_key=5)),
        ("u10_canadvance10_true", "final level 2/2, option 10 cost 800, coins 1000, win 0+1+10<=10 -> false (win 1 default: 1+1+10=12)", dict(option_key=10, win=0, threshold=11)),
        ("u10_canadvance_fail_coins", "coins 399 < cost 400 -> false", dict(coins=399, option_key=5)),
        ("u10_canadvance_fail_win_threshold", "win 5+1+5=11 > threshold 10 -> false", dict(win=5, option_key=5)),
        ("u10_canadvance_fail_flag90", "level byte+0x90=0 -> false", dict(flag90=0, option_key=5)),
        ("u10_canadvance_fail_not_final_level", "level 1 of 2 != numLevels -> false before resolve", dict(cur_level=1, option_key=5)),
        ("u10_canadvance_fail_key_missing", "option key 7 not in table -> false", dict(option_key=7)),
        ("u10_canadvance_fail_negative_cost", "cost -1 < 0 -> false", dict(skip_pairs=[(5, -1)], option_key=5)),
        ("u10_canadvance_fail_single_level", "numLevels<=1 -> false", dict(num_levels=1, cur_level=1, option_key=5)),
    ]:
        vecs.append(run_vector(
            e, vid=vid, fn_name="u10_CanAdvanceChallenge", entry_va=0x144E08170,
            wrapper_va=None, desc=desc,
            stub_boundaries=["0x144480680 DemoBuild (real stub body returns false)",
                             "0x144e0aec0 level resolve (real)", "0x1414ae5b0 softref resolve",
                             "0x144d0c0f0 class resolve"],
            setup=can_setup(**kw)))

    # AdvanceChallengeRounds 0x144e13590
    def adv_setup(*, num_levels=2, cur_level=2, coins=1000, round_field=20, win=2,
                  skip_pairs=PAIRS, threshold=10, flag90=1, round_arg=5, cost_arg=400):
        def setup(emu):
            p, levels, data, cls, rmap = make_u10_progress(
                e, num_levels=num_levels, cur_level=cur_level, coins=coins,
                round_field=round_field, win=win, skip_pairs=skip_pairs,
                threshold=threshold, flag90=flag90)
            e.w32(p + 0x1DC, 0x1234)
            e.w8(p + 0x1E0, 1)
            install_broadcast_stub(e)
            table_cost = None
            for k, c in (skip_pairs or []):
                if k == round_arg:
                    table_cost = c
                    break
            ok = (num_levels > 1 and cur_level == num_levels and flag90 != 0
                  and table_cost is not None and table_cost == cost_arg
                  and win + 1 >= 1 and round_arg > 0 and cost_arg >= 0 and coins >= cost_arg
                  and threshold > 0 and (win + 1 + round_arg) <= threshold)
            exp_coins = coins - cost_arg if ok else coins
            exp_win = (win + round_arg) if ok else win
            exp_flag1a0 = (1 if (round_field % 10 == 0) else 0) if ok else 0
            exp_bcs = []
            if ok:
                if coins != exp_coins:
                    exp_bcs.append([hx(p + 0x40), [coins, exp_coins]])
                exp_bcs.append([hx(p + 0xB0), None])  # byte payload 1 checked separately
            checks = [
                ("al_result", 1 if ok else 0, lambda rax, calls: rax & 0xFF),
                ("coins_after", exp_coins, lambda rax, calls: e.r32s(p + 0x238)),
                ("win_after", exp_win, lambda rax, calls: e.r32s(p + 0x274)),
                ("round_mult10_flag", exp_flag1a0, lambda rax, calls: e.r8(p + 0x1A0)),
                ("reset_1dc", 0 if ok else 0x1234, lambda rax, calls: e.r32s(p + 0x1DC)),
                ("reset_1e0", 0 if ok else 1, lambda rax, calls: e.r8(p + 0x1E0)),
                ("touched_41a", 1 if ok else 0, lambda rax, calls: e.r8(p + 0x41A)),
                ("broadcast_delegates", [b[0] for b in exp_bcs], lambda rax, calls: [
                    c["delegate"] for c in named(calls, "broadcast")]),
                ("broadcast_coin_payload", [coins, exp_coins] if (ok and coins != exp_coins) else None,
                 lambda rax, calls: next((c.get("payload_i32") for c in named(calls, "broadcast")
                                          if c["delegate"] == hx(p + 0x40)), None)),
                ("broadcast_touch_byte", 1 if ok else None,
                 lambda rax, calls: next((int(c.get("payload_qword"), 16)
                                          for c in named(calls, "broadcast")
                                          if c["delegate"] == hx(p + 0xB0)), None)),
            ]
            return {"regs": {"rcx": p, "rdx": round_arg, "r8": cost_arg}, "checks": checks,
                    "inputs": {"round": round_arg, "cost": cost_arg, "coins": coins,
                               "win": win, "threshold": threshold, "num_levels": num_levels,
                               "cur_level": cur_level, "cycle_field": round_field,
                               "flag90": flag90, "skip_pairs": skip_pairs}}
        return setup

    for vid, desc, kw in [
        ("u10_advance_round5_success", "win=2,round=5,cost=400: coins 1000->600, win->7, CurrentRound 20%10==0 sets +0x1a0=1, +0x1dc/+0x1e0 cleared, +0x41a touched, broadcasts +0x40 {1000,600} and +0xb0 byte 1", dict()),
        ("u10_advance_round10_success", "round=10,cost=800,win=0,threshold=12,coins=1000->200, win->10, round_field=21 sets +0x1a0=0", dict(round_arg=10, cost_arg=800, win=0, threshold=12, round_field=21)),
        ("u10_advance_fail_cost_mismatch", "table cost 400 != passed 399 -> false, no state change", dict(cost_arg=399)),
        ("u10_advance_fail_coins", "coins 300 < 400 -> false", dict(coins=300)),
        ("u10_advance_fail_win_limit", "win 5+1+5=11 > threshold 10 -> false", dict(win=5)),
        ("u10_advance_fail_not_final_level", "level 1/2 != numLevels -> false", dict(cur_level=1)),
        ("u10_advance_fail_flag90", "byte level+0x90=0 -> false", dict(flag90=0)),
    ]:
        vecs.append(run_vector(
            e, vid=vid, fn_name="u10_AdvanceChallengeRounds", entry_va=0x144E13590,
            wrapper_va=None, desc=desc,
            stub_boundaries=["0x144480680 DemoBuild (real)", "0x144e0aec0/0x144e0a690 (real)",
                             "0x144e12a30 SetLevelWinCount (real)", "0x144e0d290 TouchProgress (real)",
                             "0x142302eb0 broadcast", "0x1414ae5b0 softref resolve",
                             "0x144d0c0f0 class resolve"],
            setup=adv_setup(**kw)))

    # ChallengeCanAdvance5/10 wrappers 0x144d90be0 / 0x144d90b70
    def wrapper_setup(*, wrapper_key, ret, null_progress=False):
        def setup(emu):
            mgr = e.alloc(0x40); e.label(mgr, "game_instance_mgr")
            p = e.alloc(0x40); e.label(p, "progress_arg")
            install_simple_stub(e, 0x144D56780, "0x144d56780 instance_getter", ret=mgr)
            install_simple_stub(e, 0x144D56D30, "0x144d56d30 progress_getter",
                                ret=0 if null_progress else p)
            install_simple_stub(e, 0x144E08170, "0x144e08170 CanAdvanceChallenge", ret=ret)
            cap = named_calls = None
            checks = [
                ("al_result", ret if not null_progress else 0, lambda rax, calls: rax & 0xFF),
                ("instance_calls", 1, lambda rax, calls: call_count(calls, "0x144d56780")),
                ("progress_calls", 1, lambda rax, calls: call_count(calls, "0x144d56d30")),
                ("canadvance_calls", 0 if null_progress else 1,
                 lambda rax, calls: call_count(calls, "0x144e08170")),
                ("canadvance_args", [] if null_progress else [[hx(p), hx(wrapper_key)]],
                 lambda rax, calls: [[c["rcx"], c["rdx"]]
                                     for c in named(calls, "0x144e08170")]),
            ]
            return {"regs": {}, "checks": checks, "inputs": {
                "wrapper_option_key": wrapper_key, "stub_return": ret,
                "null_progress": null_progress}}
        return setup

    for vid, entry, key, desc, kw in [
        ("u10_canadvance5_wrapper_true", 0x144D90BE0, 5, "0x144d90be0 -> 0x144d56780 -> 0x144d56d30 -> 0x144e08170(p, 5); true passthrough", dict(wrapper_key=5, ret=1)),
        ("u10_canadvance10_wrapper_true", 0x144D90B70, 10, "0x144d90b70 -> 0x144e08170(p, 10); true passthrough", dict(wrapper_key=10, ret=1)),
        ("u10_canadvance5_wrapper_false", 0x144D90BE0, 5, "inner CanAdvance false -> al=0", dict(wrapper_key=5, ret=0)),
        ("u10_canadvance5_wrapper_null_progress", 0x144D90BE0, 5, "progress getter null -> al=0 without inner call", dict(wrapper_key=5, ret=1, null_progress=True)),
    ]:
        vecs.append(run_vector(
            e, vid=vid, fn_name=("u10_ChallengeCanAdvance5" if key == 5 else "u10_ChallengeCanAdvance10"),
            entry_va=entry, wrapper_va=None, desc=desc,
            stub_boundaries=["0x144d56780 instance getter", "0x144d56d30 progress getter",
                             "0x144e08170 CanAdvanceChallenge"],
            setup=wrapper_setup(**kw)))

    # 0x144d72570 ChallengeAdvanceCommand + 0x144d72540 manager ctor
    def advance_cmd_setup(emu):
        thisobj = e.alloc(0x120); e.label(thisobj, "challenge_manager_this")
        e.w32(thisobj + 0x98, 5)
        mgr = e.alloc(0x40); e.label(mgr, "game_instance_mgr")
        p, levels, data, cls, rmap = make_u10_progress(
            e, num_levels=2, cur_level=2, coins=1000, round_field=20, win=1,
            skip_pairs=PAIRS, threshold=10)
        install_simple_stub(e, 0x144D56740, "0x144d56740 instance_getter_740", ret=mgr)
        install_simple_stub(e, 0x144D56780, "0x144d56780 instance_getter_780", ret=0)
        install_simple_stub(e, 0x144D56D30, "0x144d56d30 progress_getter", ret=p)
        install_broadcast_stub(e)
        checks = [
            ("rax_zero_always", 0, lambda rax, calls: rax & 0xFF),
            ("getter740_calls", 1, lambda rax, calls: call_count(calls, "0x144d56740")),
            ("getter780_calls", 0, lambda rax, calls: call_count(calls, "0x144d56780")),
            ("progress_calls", 1, lambda rax, calls: call_count(calls, "0x144d56d30")),
            ("coins_after", 600, lambda rax, calls: e.r32s(p + 0x238)),
            ("win_after", 6, lambda rax, calls: e.r32s(p + 0x274)),
            ("broadcasts", [[hx(p + 0x40), [1000, 600]], [hx(p + 0xB0), [1, 0]]],
             lambda rax, calls: [[c["delegate"], c.get("payload_i32")]
                                 for c in named(calls, "broadcast")]),
            ("touch_byte", 1, lambda rax, calls: next((int(c.get("payload_qword"), 16)
                for c in named(calls, "broadcast") if c["delegate"] == hx(p + 0xB0)), None)),
        ]
        return {"regs": {"rcx": thisobj}, "checks": checks, "inputs": {
            "this_0x98": 5, "coins": 1000, "win": 1}}
    vecs.append(run_vector(
        e, vid="u10_advance_command_combined", fn_name="u10_ChallengeAdvanceCommand",
        entry_va=0x144D72570, wrapper_va=None,
        desc="0x144d72570 reads [this+0x98]=5, GetSkipCost(5)=400, AdvanceChallengeRounds(p,5,400); returns 0 even on success",
        stub_boundaries=["0x144d56740 returns instance", "0x144d56d30 returns progress",
                         "0x144e0a690/0x144e13590 real", "0x142302eb0 broadcast",
                         "0x1414ae5b0/0x144d0c0f0 resolvers"],
        setup=advance_cmd_setup))

    def mgr_ctor_setup(emu):
        thisobj = e.alloc(0x120); e.label(thisobj, "challenge_manager_this")
        install_simple_stub(e, 0x144D56330, "0x144d56330 base_ctor", ret=0)
        checks = [
            ("rax_is_this", hx(thisobj), lambda rax, calls: hx(rax)),
            ("base_ctor_rcx", [hx(thisobj)], lambda rax, calls: [c["rcx"] for c in named(calls, "0x144d56330")]),
            ("field_98", 5, lambda rax, calls: e.r32s(thisobj + 0x98)),
            ("vtable", "0x14785f288", lambda rax, calls: hx(e.r64(thisobj))),
        ]
        return {"regs": {"rcx": thisobj}, "checks": checks, "inputs": {}}
    vecs.append(run_vector(
        e, vid="u10_challenge_manager_ctor", fn_name="u10_ChallengeManagerCtor",
        entry_va=0x144D72540, wrapper_va=None,
        desc="0x144d72540 calls base ctor 0x144d56330, sets vtable 0x14785f288 and [this+0x98]=5, returns this",
        stub_boundaries=["0x144d56330 base ctor"], setup=mgr_ctor_setup))

    # BCS_GameLevelDataAsset ctor 0x144de6870
    def leveldata_ctor_setup(emu):
        obj = e.alloc(0x200); e.label(obj, "level_data_asset")
        install_simple_stub(e, 0x1414F2300, "0x1414f2300 base_ctor_meta", ret=0x1111)
        install_simple_stub(e, 0x14278B0F0, "0x14278b0f0 uobject_ctor", ret=0)
        install_simple_stub(e, 0x141178C10, "0x141178c10 array_field_ctor", ret=0)
        install_grow_stub(e)
        install_resize_stub(e)
        patch_memcpy(e)
        def arr40_vals(rax, calls):
            ptr = e.r64(obj + 0x40)
            cnt = e.r32s(obj + 0x48)
            if not ptr or cnt != 2:
                return None
            return [hx(e.r64(ptr)), hx(e.r64(ptr + 8))]
        def arr60_bytes(rax, calls):
            ptr = e.r64(obj + 0x60)
            cnt = e.r32s(obj + 0x68)
            if not ptr:
                return None
            return [cnt, bytes(e.uc.mem_read(ptr, 4)).hex()]
        exp_q0 = hx((0x190 << 32) | 5)
        exp_q1 = hx((0x320 << 32) | 10)
        checks = [
            ("rax_is_obj", hx(obj), lambda rax, calls: hx(rax)),
            ("vtable", "0x1479036f0", lambda rax, calls: hx(e.r64(obj))),
            ("uobject_ctor_rcx", [hx(obj)], lambda rax, calls: [c["rcx"] for c in named(calls, "0x14278b0f0")]),
            ("scalars_28_50_54_58_5c_14c", [1, 10, 2, 3, 0x50, 0x46], lambda rax, calls: [
                e.r32s(obj + 0x28), e.r32s(obj + 0x50), e.r32s(obj + 0x54),
                e.r32s(obj + 0x58), e.r32s(obj + 0x5C), e.r32s(obj + 0x14C)]),
            ("zeros_90_a8", [0, 0], lambda rax, calls: [e.r32s(obj + 0x90) & 0xFFFF, e.r32s(obj + 0xA8)]),
            ("array40_count", 2, lambda rax, calls: e.r32s(obj + 0x48)),
            ("array40_pairs", [exp_q0, exp_q1], arr40_vals),
            ("array60_count_bytes", [4, "08070309"], arr60_bytes),
            ("grow_calls", 2, lambda rax, calls: call_count(calls, "array_grow")),
            ("resize_calls", [[hx(1), hx(1), hx(4), hx(obj + 0x60), 4, hx(obj + 0x6C)]],
             lambda rax, calls: [[c["ecx"], c["edx"], c["r8"], c["tarray"], c["count"], c["cap_ptr"]]
                                 for c in named(calls, "array_resize")]),
            ("memcpy_4_bytes", ["08070309"], lambda rax, calls: [
                c["copy_hex"] for c in named(calls, "memcpy") if c.get("n") == 4]),
            ("array_field_ctor_args", [hx(obj + 0xd8), hx(obj + 0x100), hx(obj + 0x128)],
             lambda rax, calls: [c["rcx"] for c in named(calls, "0x141178c10")]),
        ]
        return {"regs": {"rcx": obj}, "checks": checks, "inputs": {}}
    vecs.append(run_vector(
        e, vid="u10_leveldata_asset_ctor", fn_name="u10_GameLevelDataAssetCtor",
        entry_va=0x144DE6870, wrapper_va=None,
        desc="BCS_GameLevelDataAsset ctor: defaults +0x28=1,+0x50=10,+0x54=2,+0x58=3,+0x5c=0x50,+0x14c=0x46; TArray at +0x40 becomes [(5,400),(10,800)] (dword pairs); TArray<uint8> at +0x60 becomes 08 07 03 09",
        stub_boundaries=["0x1414f2300 meta ctor", "0x14278b0f0 UObject ctor",
                         "0x141178c10 array field ctor", "0x14113f360 grow",
                         "0x14115d520 resize", "0x1467d6535 memcpy (IAT trampoline)"],
        setup=leveldata_ctor_setup))
    return vecs


def set_soul_keys(e: Emulator, soul: int, keys,
                  arr_off: int = 0xC8, count_off: int = 0xD0, cap_off: int = 0xD4) -> int:
    buf = e.alloc(max(len(keys), 1) * 8 + 8)
    for i, k in enumerate(keys):
        e.w64(buf + i * 8, k)
    e.w64(soul + arr_off, buf)
    e.w32(soul + count_off, len(keys))
    e.w32(soul + cap_off, max(len(keys), 1))
    return buf


def make_soul(e: Emulator, *, keys=None, f31a: int = 0, f319: int = 0,
              tag: str = "soul") -> int:
    soul = e.alloc(0x340)
    e.label(soul, tag)
    e.w8(soul + 0x319, f319)
    e.w8(soul + 0x31A, f31a)
    if keys is not None:
        set_soul_keys(e, soul, keys)
    return soul


# ---------------------------------------------------------------------------
# U15: level-advance gate / approval / try-advance on round start
# ---------------------------------------------------------------------------

def build_u15_vectors(e: Emulator) -> list[dict]:
    vecs: list[dict] = []

    def gate_setup(*, win=0, add=0, flag90=1, flag91=0, threshold=0, required=None,
                   keys=None, f31a=0):
        def setup(emu):
            p, levels, data, cls, rmap = make_u10_progress(
                e, num_levels=1, cur_level=1, win=win, threshold=threshold,
                flag90=flag90, flag91=flag91, required=required)
            soul = make_soul(e, keys=keys or [], f31a=f31a)
            ok = flag90 != 0
            if ok and flag91:
                ok = f31a != 0
            elif ok:
                ok = (win + add) >= threshold
            if ok and required:
                for flag, steps in required:
                    if not flag:
                        continue
                    found = False
                    for st in steps:
                        if st is None:
                            continue
                        kid, passed = st
                        if passed and kid in (keys or []):
                            found = True
                            break
                    if not found:
                        ok = False
                        break
            exp = 1 if ok else 0
            checks = [("al_gate", exp, lambda rax, calls: rax & 0xFF)]
            return {"regs": {"rcx": soul, "rdx": p, "r8": add}, "checks": checks,
                    "inputs": {"win": win, "add": add, "threshold": threshold,
                               "flag90": flag90, "flag91": flag91, "f31a": f31a,
                               "keys": list(keys or []), "required": required}}
        return setup

    gate_cases = [
        ("u15_gate_basic_success", "flag90=1, win 2 >= threshold 2, no required keys -> true", dict(win=2, threshold=2, keys=[])),
        ("u15_gate_win_add_success", "threshold=3, win=1, add=2 -> 3>=3 -> true", dict(win=1, add=2, threshold=3, keys=[])),
        ("u15_gate_win_add_fail", "threshold=3, win=1, add=1 -> 2<3 -> false", dict(win=1, add=1, threshold=3, keys=[])),
        ("u15_gate_win_threshold_fail", "threshold=2, win=1, add=0 -> false", dict(win=1, add=0, threshold=2, keys=[])),
        ("u15_gate_approval_byte_missing", "flag91=1 requires soul+0x31a!=0; soul+0x31a=0 -> false", dict(flag91=1, f31a=0, threshold=99, win=0, keys=[])),
        ("u15_gate_approval_byte_present", "flag91=1, soul+0x31a=1 skips win check (win=0, threshold=99) -> true", dict(flag91=1, f31a=1, threshold=99, win=0, keys=[])),
        ("u15_gate_required_keys_present", "required key entries ids 101 and 102 both owned -> true", dict(threshold=0, win=0, keys=[101, 102], required=[(True, [(101, True)]), (True, [(102, True)])])),
        ("u15_gate_required_key_missing", "required 102 missing from owned keys -> false", dict(threshold=0, win=0, keys=[101], required=[(True, [(101, True)]), (True, [(102, True)])])),
        ("u15_gate_required_flag_zero_skips", "entry flag qword (entry+8)==0 skips resolution/enforcement -> true", dict(threshold=0, win=0, keys=[], required=[(False, [(103, True)])])),
        ("u15_gate_key_class_check_fail", "resolved object fails class check 0x144d053b0 -> false", dict(threshold=0, win=0, keys=[101], required=[(True, [(101, False)])])),
        ("u15_gate_key_weak_retry", "first resolve null, flag set -> 0x1414d5a90 + second resolve succeeds -> true", dict(threshold=0, win=0, keys=[55], required=[(True, [None, (55, True)])])),
        ("u15_gate_flag90_false", "level byte+0x90=0 -> false before key loop", dict(flag90=0, threshold=0, win=0, keys=[])),
    ]
    for vid, desc, kw in gate_cases:
        vecs.append(run_vector(
            e, vid=vid, fn_name="u15_LevelAdvanceGate", entry_va=0x144E2E820,
            wrapper_va=None, desc=desc,
            stub_boundaries=["0x144e0b640 GetMaxLevel (real)", "0x144e0aec0 level resolve (real)",
                             "0x144480680 DemoBuild (real)", "0x1414ae5b0 softref resolve",
                             "0x1414d5a90 weak resolve", "0x144d053b0 class resolve"],
            setup=gate_setup(**kw)))

    def gate_null_setup(emu):
        soul = make_soul(e, keys=[])
        checks = [("al_gate", 0, lambda rax, calls: rax & 0xFF)]
        return {"regs": {"rcx": soul, "rdx": 0, "r8": 0}, "checks": checks,
                "inputs": {"progress": None}}
    vecs.append(run_vector(
        e, vid="u15_gate_null_progress", fn_name="u15_LevelAdvanceGate",
        entry_va=0x144E2E820, wrapper_va=None, desc="progress rdx=0 -> false immediately",
        stub_boundaries=[], setup=gate_null_setup))

    # IsFinalLevelCleared 0x144e2e9b0
    def final_setup(*, num_levels=1, cur_level=1, flag90=1, threshold=0):
        def setup(emu):
            p, levels, data, cls, rmap = make_u10_progress(
                e, num_levels=num_levels, cur_level=cur_level, win=0,
                threshold=threshold, flag90=flag90, required=[])
            soul = make_soul(e, keys=[])
            install_progress_resolver(e, p)
            ok = 1 if (cur_level >= num_levels and flag90 != 0 and 0 >= threshold) else 0
            checks = [("al_final_cleared", ok, lambda rax, calls: rax & 0xFF)]
            return {"regs": {"rcx": soul}, "checks": checks, "inputs": {
                "num_levels": num_levels, "cur_level": cur_level, "flag90": flag90}}
        return setup
    for vid, desc, kw in [
        ("u15_isfinal_true", "1 level, cur=1>=max=1, gate passes (flag90=1, threshold=0) -> true", dict(num_levels=1, cur_level=1, flag90=1)),
        ("u15_isfinal_level_lt_max", "2 levels, cur=1<max=2 -> false even though gate would pass", dict(num_levels=2, cur_level=1, flag90=1)),
        ("u15_isfinal_gate_false", "1 level, cur=1, flag90=0 -> gate false", dict(num_levels=1, cur_level=1, flag90=0)),
    ]:
        vecs.append(run_vector(
            e, vid=vid, fn_name="u15_IsFinalLevelCleared", entry_va=0x144E2E9B0,
            wrapper_va=None, desc=desc,
            stub_boundaries=["0x144e2dc40 progress resolver", "0x144e0b640/0x144e0aec0 real",
                             "0x144e2e820 gate (real)", "0x1414ae5b0/0x144d0c0f0 resolvers"],
            setup=final_setup(**kw)))

    # ApproveLevelAdvance 0x144d72660
    def approve_setup(*, null_gi=False):
        def setup(emu):
            thisobj = e.alloc(0x40); e.label(thisobj, "approve_manager")
            vt = e.alloc(0x200); e.label(vt, "approve_vtable")
            e.w64(thisobj, vt)
            gi = e.alloc(0x240); e.label(gi, "game_instance")
            rdi = e.alloc(0x140); e.label(rdi, "approve_rdi")
            if not null_gi:
                e.w64(gi + 0x228, rdi)
            def slot(uc, emu):
                emu.calls.append({"stub": "approve_vtable_slot_170", "va": "[this]+0x170",
                                  "returned": hx(gi)})
                return gi
            e.w64(vt + 0x170, e.new_tramp(slot))
            cls = make_class_object(e, "class_approve_self")
            soul = make_soul(e, keys=[], f31a=0, tag="approve_soul")
            install_simple_stub(e, 0x144CFF6E0, "0x144cff6e0 class_resolver", ret=cls)
            install_simple_stub(e, 0x142F072E0, "0x142f072e0 world_map_find",
                                ret=0 if null_gi else soul)
            checks = [
                ("al_always_false", 0, lambda rax, calls: rax & 0xFF),
                ("vtable_calls", 1, lambda rax, calls: call_count(calls, "approve_vtable_slot_170")),
                ("class_resolver_calls", 0 if null_gi else 2,
                 lambda rax, calls: call_count(calls, "0x144cff6e0 class_resolver")),
                ("map_find_calls", 0 if null_gi else 1,
                 lambda rax, calls: call_count(calls, "0x142f072e0 world_map_find")),
                ("map_find_args", [] if null_gi else [[hx(rdi + 0x100), hx(cls)]],
                 lambda rax, calls: [[c["rcx"], c["rdx"]]
                                     for c in named(calls, "0x142f072e0 world_map_find")]),
                ("soul_31a_after", 0 if null_gi else 1, lambda rax, calls: e.r8(soul + 0x31A)),
            ]
            return {"regs": {"rcx": thisobj}, "checks": checks,
                    "inputs": {"gameinstance_228": None if null_gi else "rdi"}}
        return setup
    for vid, desc, kw in [
        ("u15_approve_level_advance", "vtable[0x170] returns gameinstance -> [+0x228]=rdi -> class check -> map find soul -> soul+0x31a=1; returns false", dict()),
        ("u15_approve_null_gi_field", "gameinstance+0x228 null -> returns false, no class/map lookups, approval byte untouched", dict(null_gi=True)),
    ]:
        vecs.append(run_vector(
            e, vid=vid, fn_name="u15_ApproveLevelAdvance", entry_va=0x144D72660,
            wrapper_va=None, desc=desc,
            stub_boundaries=["[this]+0x170 virtual call via trampoline",
                             "0x144cff6e0 class resolver", "0x142f072e0 map find",
                             "0x144e29b80 set soul+0x31a=1 (real)"],
            setup=approve_setup(**kw)))

    # TryAdvanceGameLevelOnRoundStart 0x144e35b20
    def tryadv_setup(*, num_levels=2, cur_level=1, win=0, threshold=0, flag90=1,
                     flag91=0, keys=(5, 7, 9, 7, 11), strip=None, f319=0, f31a=1,
                     apply_level=True, null_progress=False):
        def setup(emu):
            p, levels, data, cls, rmap = make_u10_progress(
                e, num_levels=num_levels, cur_level=cur_level, win=win,
                threshold=threshold, flag90=flag90, flag91=flag91, strip=strip)
            install_progress_resolver(e, 0 if null_progress else p)
            install_broadcast_stub(e)
            patch_memmove(e)
            def setlevel_h(uc, emu):
                rcx = emu.reg(UC_X86_REG_RCX); edx = emu.reg(UC_X86_REG_RDX) & MASK32
                emu.calls.append({"stub": "0x144e12940 SetGameLevel", "va": "0x144e12940",
                                  "rcx": hx(rcx), "edx": edx & MASK32})
                if apply_level:
                    emu.w32(rcx + 0x19C, edx)
                return 0
            e.set_stub(0x144E12940, setlevel_h)
            soul = make_soul(e, keys=list(keys), f319=f319, f31a=f31a)
            # closed-form expectation
            strip_ids = []
            if strip:
                for flag, steps in strip:
                    if not flag:
                        continue
                    for st in steps:
                        if st is None:
                            continue
                        kid, passed = st
                        if passed:
                            strip_ids.append(kid)
            ok = True
            if f319:
                ok = False
            elif null_progress:
                ok = False
            elif cur_level >= num_levels:
                ok = False
            elif flag90 == 0:
                ok = False
            elif flag91 and not f31a:
                ok = False
            elif (not flag91) and (win + 0) < threshold:
                ok = False
            if apply_level is False:
                ok = False
            exp_keys = [k for k in keys if k not in set(strip_ids)] if ok else list(keys)
            exp_removed = len(keys) - len(exp_keys) if ok else 0
            exp_memmove = 0
            if ok and exp_removed > 0:
                # count contiguous runs that shift earlier in the original body's run loop
                exp_memmove = None  # exact count asserted via observed call list below
            exp_level = (cur_level + 1) if ok else cur_level
            exp_bcs = 1 if (ok and exp_removed > 0) else 0
            checks = [
                ("al_result", 1 if ok else 0, lambda rax, calls: rax & 0xFF),
                ("soul_31a_after", 0, lambda rax, calls: e.r8(soul + 0x31A)),
                ("level_after", exp_level, lambda rax, calls: e.r32s(p + 0x19C)),
                ("setlevel_calls", 0 if (f319 or null_progress or cur_level >= num_levels or flag90 == 0 or (flag91 and not f31a) or ((not flag91) and win < threshold)) else 1,
                 lambda rax, calls: call_count(calls, "0x144e12940 SetGameLevel")),
                ("setlevel_args", [] if not (ok or (not apply_level and not f319 and not null_progress and cur_level < num_levels and flag90 != 0)) else [[hx(p), cur_level + 1]],
                 lambda rax, calls: [[c["rcx"], c["edx"]]
                                     for c in named(calls, "0x144e12940 SetGameLevel")]),
                ("owned_keys_after", exp_keys,
                 lambda rax, calls: [e.r64(e.r64(soul + 0xC8) + i * 8) for i in range(max(e.r32s(soul + 0xD0), 0))]),
                ("owned_count_after", len(exp_keys), lambda rax, calls: e.r32s(soul + 0xD0)),
                ("key_changed_broadcasts", exp_bcs, lambda rax, calls: call_count(calls, "broadcast")),
                ("key_broadcast_delegates", [hx(soul + 0x58)] if exp_bcs else [],
                 lambda rax, calls: [c["delegate"] for c in named(calls, "broadcast")]),
                ("memmove_calls_nonzero", bool(ok and exp_removed > 0),
                 lambda rax, calls: call_count(calls, "memmove") > 0),
            ]
            return {"regs": {"rcx": soul}, "checks": checks, "inputs": {
                "num_levels": num_levels, "cur_level": cur_level, "win": win,
                "threshold": threshold, "flag90": flag90, "flag91": flag91,
                "f319": f319, "f31a": f31a, "keys": list(keys), "strip": strip,
                "apply_level": apply_level, "null_progress": null_progress}}
        return setup

    strip_7 = [(True, [(7, True)])]
    try_cases = [
        ("u15_tryadvance_success_key_removal", "keys [5,7,9,7,11], new level strip id 7 -> [5,9,11], count 3, one broadcast soul+0x58, memmove compaction", dict(strip=strip_7)),
        ("u15_tryadvance_success_no_strip", "no strip entries on new level -> level 1->2, keys unchanged, no broadcast", dict(strip=[], keys=[7, 8])),
        ("u15_tryadvance_guard_319", "soul+0x319=1 -> fail early, soul+0x31a cleared from 1 to 0, no progress lookup", dict(f319=1, f31a=1)),
        ("u15_tryadvance_at_max_level", "cur level 2 >= max level 2 -> fail, soul+0x31a cleared", dict(cur_level=2, num_levels=2)),
        ("u15_tryadvance_gate_false", "level 1 byte+0x90=0 -> gate false, level unchanged", dict(flag90=0)),
        ("u15_tryadvance_no_level_change", "0x144e12940 stub leaves [progress+0x19c] unchanged -> fail after call", dict(apply_level=False, strip=[], keys=[])),
        ("u15_tryadvance_null_progress", "progress resolver returns null -> fail early", dict(null_progress=True)),
    ]
    for vid, desc, kw in try_cases:
        vecs.append(run_vector(
            e, vid=vid, fn_name="u15_TryAdvanceGameLevelOnRoundStart",
            entry_va=0x144E35B20, wrapper_va=None, desc=desc,
            stub_boundaries=["0x144e2dc40 progress resolver", "0x144e0b640/0x144e2e820/0x144e0aec0 real",
                             "0x144e12940 SetGameLevel stubbed to bump level", "0x142302eb0 broadcast",
                             "0x1467d653b memmove (IAT trampoline)",
                             "0x1414ae5b0/0x1414d5a90/0x144d053b0 resolvers"],
            setup=tryadv_setup(**kw)))

    # ExtractKeyId 0x144e34710
    def ex_setup(kind):
        def setup(emu):
            cls = make_class_object(e, "class_key_object")
            rmap = {}
            entry = e.alloc(0x28); e.label(entry, "keyentry")
            out = e.alloc(8); e.w64(out, 0xDEAD)
            soul = e.alloc(0x40)
            if kind != "flagzero":
                e.w64(entry + 8, 1)
            if kind == "valid":
                rmap[entry] = make_resolved_object(e, 42, cls, pass_check=True)
                exp_out, exp_res, exp_weak, exp_cls = 42, 1, 0, 1
            elif kind == "classfail":
                rmap[entry] = make_resolved_object(e, 42, cls, pass_check=False)
                exp_out, exp_res, exp_weak, exp_cls = 0, 1, 0, 1
            elif kind == "retry":
                rmap[entry] = [0, make_resolved_object(e, 55, cls, pass_check=True)]
                exp_out, exp_res, exp_weak, exp_cls = 55, 2, 1, 1
            else:  # flagzero
                exp_out, exp_res, exp_weak, exp_cls = 0, 0, 0, 0
            install_resolvers(e, rmap, [(0x144D053B0, cls)])
            checks = [
                ("rax_out_ptr", hx(out), lambda rax, calls: hx(rax)),
                ("out_value", exp_out, lambda rax, calls: e.r32s(out)),
                ("resolve_calls", exp_res, lambda rax, calls: call_count(calls, "reflect_resolve")),
                ("weak_calls", exp_weak, lambda rax, calls: call_count(calls, "weak_resolve")),
                ("class_calls", exp_cls, lambda rax, calls: call_count(calls, "class_resolver")),
            ]
            return {"regs": {"rcx": soul, "rdx": out, "r8": entry}, "checks": checks,
                    "inputs": {"kind": kind}}
        return setup
    for vid, desc, kind in [
        ("u15_extract_keyid_valid", "valid flag+resolve+class -> *out=42, returns out pointer", "valid"),
        ("u15_extract_keyid_flag_zero", "entry+8 == 0 -> *out=0, no resolver calls, returns out pointer", "flagzero"),
        ("u15_extract_keyid_class_fail", "resolved object fails class check -> *out=0", "classfail"),
        ("u15_extract_keyid_weak_retry", "first resolve null -> weak resolve + second resolve -> *out=55", "retry"),
    ]:
        vecs.append(run_vector(
            e, vid=vid, fn_name="u15_ExtractKeyId", entry_va=0x144E34710,
            wrapper_va=None, desc=desc,
            stub_boundaries=["0x144480680 DemoBuild (real)", "0x1414ae5b0/0x1414d5a90 resolvers",
                             "0x144d053b0 class resolver"],
            setup=ex_setup(kind)))

    # 0x144e35e40 round-delta wrapper + 0x144e0a7a0 getter
    def delta_setup(*, cleared, round_field, null_progress=False):
        def setup(emu):
            p = make_progress(e, 0, level=1, cleared=cleared, round=round_field)
            install_progress_resolver(e, 0 if null_progress else p)
            install_simple_stub(e, 0x144E2E820, "0x144e2e820 gate_stub", ret=1)
            soul = e.alloc(0x40)
            add = 1 if (cleared < round_field) else 0
            checks = [
                ("al_result", 0 if null_progress else 1, lambda rax, calls: rax & 0xFF),
                ("gate_calls", 0 if null_progress else 1,
                 lambda rax, calls: call_count(calls, "0x144e2e820 gate_stub")),
                ("gate_args", [] if null_progress else [[hx(soul), hx(p), hx(add)]],
                 lambda rax, calls: [[c["rcx"], c["rdx"], c["r8"]]
                                     for c in named(calls, "0x144e2e820 gate_stub")]),
            ]
            return {"regs": {"rcx": soul}, "checks": checks,
                    "inputs": {"cleared": cleared, "current_round": round_field,
                               "null_progress": null_progress}}
        return setup
    for vid, desc, kw in [
        ("u15_rounddelta_add1", "ClearedRound 3 < CurrentRound 5 -> add=1 passed to 0x144e2e820", dict(cleared=3, round_field=5)),
        ("u15_rounddelta_add0_equal", "ClearedRound 5 == CurrentRound 5 -> add=0", dict(cleared=5, round_field=5)),
        ("u15_rounddelta_add0_greater", "ClearedRound 7 > CurrentRound 5 -> add=0", dict(cleared=7, round_field=5)),
        ("u15_rounddelta_null_progress", "progress resolver null -> returns 0, no gate call", dict(cleared=0, round_field=0, null_progress=True)),
    ]:
        vecs.append(run_vector(
            e, vid=vid, fn_name="u15_CanAdvanceWithRoundDelta", entry_va=0x144E35E40,
            wrapper_va=None, desc=desc,
            stub_boundaries=["0x144e2dc40 progress resolver", "0x144e2e820 gate stub"],
            setup=delta_setup(**kw)))

    def getter_setup(emu):
        p = make_progress(e, 0, level=1, cleared=7, round=5)
        checks = [("eax_cleared", 7, lambda rax, calls: rax & MASK32)]
        return {"regs": {"rcx": p}, "checks": checks, "inputs": {}}
    vecs.append(run_vector(
        e, vid="u15_get_cleared_round", fn_name="u15_GetClearedRound",
        entry_va=0x144E0A7A0, wrapper_va=None,
        desc="0x144e0a7a0 returns dword [progress+0x270] (ClearedRound)",
        stub_boundaries=[], setup=getter_setup))
    return vecs


# ---------------------------------------------------------------------------
# U20: return key items on win + gather returnable key items
# ---------------------------------------------------------------------------

def build_u20_vectors(e: Emulator) -> list[dict]:
    vecs: list[dict] = []

    def return_setup(*, item_id, gather_ids=(11, 12), owned=()):
        def setup(emu):
            soul = make_soul(e, keys=list(owned), tag="return_soul")
            # soul+0xe8 append buffer starts empty
            arr = e.alloc(max(len(gather_ids), 1) * 8 + 8)
            for i, v in enumerate(gather_ids):
                e.w64(arr + i * 8, v)
            e.label(arr, "gather_result_buffer")
            def gather_h(uc, emu):
                out = emu.reg(UC_X86_REG_RDX)
                emu.calls.append({"stub": "0x144e2b060 gather_return_keys_stub",
                                  "va": "0x144e2b060", "rcx": hx(emu.reg(UC_X86_REG_RCX)),
                                  "rdx": hx(out), "returned": hx(out),
                                  "gather_ids": list(gather_ids)})
                emu.w64(out, arr)
                emu.w32(out + 8, len(gather_ids))
                return out
            e.set_stub(0x144E2B060, gather_h)
            install_simple_stub(e, 0x1411C4430, "0x1411c4430 free", ret=0)
            install_simple_stub(e, 0x144E2E240, "0x144e2e240 GrantKeyItem", ret=0)
            install_add_stub(e)
            found = item_id != 0 and item_id in gather_ids
            ok = item_id != 0 and found
            need_grant = ok and item_id not in owned
            exp_free = 1 if item_id != 0 else 0
            checks = [
                ("al_result", 1 if ok else 0, lambda rax, calls: rax & 0xFF),
                ("gather_calls", 0 if item_id == 0 else 1,
                 lambda rax, calls: call_count(calls, "gather_return_keys_stub")),
                ("free_calls", exp_free, lambda rax, calls: call_count(calls, "0x1411c4430 free")),
                ("free_arg", [hx(arr)] if exp_free else [],
                 lambda rax, calls: [c["rcx"] for c in named(calls, "0x1411c4430 free")]),
                ("grant_calls", 1 if need_grant else 0,
                 lambda rax, calls: call_count(calls, "0x144e2e240 GrantKeyItem")),
                ("grant_args", [[hx(soul), hx(item_id)]] if need_grant else [],
                 lambda rax, calls: [[c["rcx"], c["rdx"]]
                                     for c in named(calls, "0x144e2e240 GrantKeyItem")]),
                ("add_calls", 1 if need_grant else 0,
                 lambda rax, calls: call_count(calls, "array_add")),
                ("add_args", [[hx(soul + 0xE8), hx(item_id)]] if need_grant else [],
                 lambda rax, calls: [[c["arr"], c["value"]] for c in named(calls, "array_add")]),
                ("soul_e8_values", [item_id] if need_grant else [],
                 lambda rax, calls: [e.r64(e.r64(soul + 0xE8) + i * 8)
                                     for i in range(e.r32s(soul + 0xF0))]
                 if e.r32s(soul + 0xF0) > 0 else []),
            ]
            return {"regs": {"rcx": soul, "rdx": item_id}, "checks": checks, "inputs": {
                "item_id": item_id, "gather_ids": list(gather_ids), "owned": list(owned)}}
        return setup

    for vid, desc, kw in [
        ("u20_return_id_zero", "id 0 -> false immediately, no gather/free/grant", dict(item_id=0)),
        ("u20_return_not_in_gather_list", "gather [11,12], id 99 absent -> free tmp, return false", dict(item_id=99)),
        ("u20_return_grant_new_key", "gather [11,12], id 12, not owned -> free, GrantKeyItem(soul,12), append to soul+0xe8, return true", dict(item_id=12)),
        ("u20_return_already_owned", "gather [11,12], id 12 already in soul+0xc8 -> free, return true, no grant/append", dict(item_id=12, owned=(12,))),
    ]:
        vecs.append(run_vector(
            e, vid=vid, fn_name="u20_ReturnKeyItemOnCurrentWin", entry_va=0x144E35A30,
            wrapper_va=None, desc=desc,
            stub_boundaries=["0x144e2b060 gather stub writes tmp TArray", "0x1411c4430 free",
                             "0x144e2e240 GrantKeyItem", "0x1412bc710 array add"],
            setup=return_setup(**kw)))

    def gather_setup(*, num_levels=1, cur_level=1, win=0, cleared=0, round_field=0,
                     groups=None, null_progress=False, null_level_data=False):
        def setup(emu):
            install_grow_stub(e)
            if null_progress:
                install_progress_resolver(e, 0)
                soul = e.alloc(0x40)
                out = e.alloc(0x10); e.w64(out, 0xAAAAAAAA); e.w64(out + 8, 0xBBBBBBBB)
                checks = [
                    ("rax_out", hx(out), lambda rax, calls: hx(rax)),
                    ("out_zeroed", [0, 0], lambda rax, calls: [e.r64(out), e.r32s(out + 8)]),
                    ("grow_calls", 0, lambda rax, calls: call_count(calls, "array_grow")),
                    ("resolve_calls", 0, lambda rax, calls: call_count(calls, "reflect_resolve")),
                ]
                return {"regs": {"rcx": soul, "rdx": out}, "checks": checks,
                        "inputs": {"null_progress": True}}
            if null_level_data:
                p = make_progress(e, 0, level=1)
                install_progress_resolver(e, p)
                soul = e.alloc(0x40)
                out = e.alloc(0x10); e.w64(out, 0xAAAAAAAA); e.w64(out + 8, 0xBBBBBBBB)
                checks = [
                    ("rax_out", hx(out), lambda rax, calls: hx(rax)),
                    ("out_zeroed", [0, 0], lambda rax, calls: [e.r64(out), e.r32s(out + 8)]),
                    ("grow_calls", 0, lambda rax, calls: call_count(calls, "array_grow")),
                    # no level_data pointer -> 0x144e0aec0 returns before resolving
                    ("resolve_calls", 0, lambda rax, calls: call_count(calls, "reflect_resolve")),
                ]
                return {"regs": {"rcx": soul, "rdx": out}, "checks": checks,
                        "inputs": {"null_level_data": True}}
            p, levels, data, cls, rmap = make_u10_progress(
                e, num_levels=num_levels, cur_level=cur_level, win=win, cleared=cleared,
                round_field=round_field, groups=groups, skip_pairs=None, threshold=0)
            install_progress_resolver(e, p)
            soul = e.alloc(0x40)
            out = e.alloc(0x10); e.w64(out, 0xAAAAAAAA); e.w64(out + 8, 0xBBBBBBBB)
            target = win + (1 if cleared < round_field else 0)
            exp_ids = []
            for gidx, specs in (groups or []):
                if gidx != target:
                    continue
                for flag, steps in specs:
                    if not flag:
                        continue
                    for st in steps:
                        if st is None:
                            continue
                        kid, passed = st
                        if passed and kid not in exp_ids:
                            exp_ids.append(kid)
            # level resolution uses the shared resolver/class stubs once each
            exp_res = 1; exp_weak = 0; exp_cls = 1
            if groups:
                for gidx, specs in groups:
                    if gidx != target:
                        continue
                    for flag, steps in specs:
                        if not flag:
                            continue
                        exp_res += len(steps)
                        exp_weak += sum(1 for st in steps if st is None)
                        exp_cls += 1
            # grow occurs once per newly appended unique id (cap grows to 1 then 2 ...)
            exp_grow = len(exp_ids)
            checks = [
                ("rax_out", hx(out), lambda rax, calls: hx(rax)),
                ("out_ids", exp_ids,
                 lambda rax, calls: [e.r64(e.r64(out) + i * 8) for i in range(e.r32s(out + 8))]),
                ("out_count", len(exp_ids), lambda rax, calls: e.r32s(out + 8)),
                ("grow_calls", exp_grow, lambda rax, calls: call_count(calls, "array_grow")),
                ("target_round", target, lambda rax, calls: e.r32s(p + 0x274) + (1 if e.r32s(p + 0x270) < e.r32s(p + 0x26C) else 0)),
                ("resolve_calls", exp_res, lambda rax, calls: call_count(calls, "reflect_resolve")),
                ("weak_calls", exp_weak, lambda rax, calls: call_count(calls, "weak_resolve")),
                ("class_calls", exp_cls, lambda rax, calls: call_count(calls, "class_resolver")),
            ]
            return {"regs": {"rcx": soul, "rdx": out}, "checks": checks, "inputs": {
                "win": win, "cleared": cleared, "current_round": round_field,
                "target": target, "groups_structure": groups}}
        return setup

    groups_a = [
        (3, [(True, [(21, True)]), (True, [(22, True)]), (True, [(21, True)]), (False, [(23, True)])]),
        (9, [(True, [(99, True)])]),
    ]
    for vid, desc, kw in [
        ("u20_gather_group_match_dedup", "win=3, cleared==round -> target 3; group 3 yields [21,22,21] dedup -> [21,22]; group 9 ignored; flag=0 entry skipped", dict(win=3, cleared=5, round_field=5, groups=groups_a)),
        ("u20_gather_cleared_lt_round_adds_one", "cleared 1<round 5 -> target=win+1=3 -> gathers group 3 [21,22] (not target 2)", dict(win=2, cleared=1, round_field=5, groups=groups_a)),
        ("u20_gather_target_changes_without_add", "win=2, cleared==round 5 -> target 2 -> picks group 2 [31] not group 3 [41]", dict(win=2, cleared=5, round_field=5, groups=[(2, [(True, [(31, True)])]), (3, [(True, [(41, True)])])])),
        ("u20_gather_weak_retry", "entry flag set, resolve null -> weak resolve + second resolve -> id 55 appended", dict(win=0, cleared=0, round_field=0, groups=[(0, [(True, [None, (55, True)])])])),
        ("u20_gather_class_check_fail", "resolved object fails class check -> no ids, no grow", dict(win=0, cleared=0, round_field=0, groups=[(0, [(True, [(66, False)])])])),
        ("u20_gather_empty_groups", "level has groups pointer with count 0 -> out {0,0}", dict(win=0, cleared=0, round_field=0, groups=[])),
        ("u20_gather_null_progress", "progress resolver null -> out zeroed, returns out pointer", dict(null_progress=True)),
        ("u20_gather_null_level_data", "progress+0x2d0 null -> out zeroed, returns out pointer", dict(null_level_data=True)),
    ]:
        vecs.append(run_vector(
            e, vid=vid, fn_name="u20_GatherReturnKeys", entry_va=0x144E2B060,
            wrapper_va=None, desc=desc,
            stub_boundaries=["0x144e2dc40 progress resolver", "0x144e0a880/0x144e0aec0 level resolve (real)",
                             "0x144480680 DemoBuild (real)", "0x1414ae5b0/0x1414d5a90 resolvers",
                             "0x144d053b0 class resolver", "0x14113f360 grow",
                             "0x1414ae5b0 softref resolve"],
            setup=gather_setup(**kw)))
    return vecs


# ---------------------------------------------------------------------------
# Soul persistence: ReadFromSaveData 0x144e31ec0 / WriteToSaveData 0x144e35e90
# ---------------------------------------------------------------------------

def install_readfrom_stubs(e: Emulator) -> None:
    install_broadcast_stub(e)
    install_simple_stub(e, 0x141218D70, "0x141218d70 map_reset_a", ret=0)
    install_simple_stub(e, 0x14120DFF0, "0x14120dff0 map_reset_b", ret=0)
    install_reserve_stub(e)
    install_simple_stub(e, 0x141151160, "0x141151160 fstring_resize", ret=0)
    install_simple_stub(e, 0x1411C4430, "0x1411c4430 free", ret=0)
    install_simple_stub(e, 0x144E2A9C0, "0x144e2a9c0 tail_a", ret=0)
    install_simple_stub(e, 0x144E365B0, "0x144e365b0 tail_b", ret=0)
    install_simple_stub(e, 0x144E32490, "0x144e32490 tail_c", ret=0)
    install_simple_stub(e, 0x1417F9EB0, "0x1417f9eb0 map_merge_cb", ret=0)

    def iter_h(uc, emu):
        rcx = emu.reg(UC_X86_REG_RCX)
        log_call(emu, "0x141149f80 map_iter_advance", 0x141149F80)
        # one-element synthetic sparse map: advance past element 0 -> end sentinel 1
        emu.w32(rcx + 0x14, 1)
        return 0
    e.set_stub(0x141149F80, iter_h)
    install_add_stub(e)
    install_grow_stub(e)
    install_shrink_stub(e)
    patch_memmove(e)


def build_persistence_vectors(e: Emulator) -> list[dict]:
    vecs: list[dict] = []

    # ReadFrom save=null full reset vector
    def read_reset_setup(emu):
        soul = e.alloc(0x340); e.label(soul, "soul_readfrom_reset")
        freebuf = e.alloc(0x20); e.label(freebuf, "soul_0x130_old_ptr")
        e.w32(soul + 0x80, 99)
        e.w32(soul + 0x84, 5)
        e.w32(soul + 0xC0, 0)            # <=1 -> dil=0 path
        e.w32(soul + 0xA0, 0x55)
        e.w32(soul + 0xA4, 0x200)        # out of [0,0x80] -> clamp 0x80 + call 0x141151160
        e.w32(soul + 0xAC, 0x77)
        e.w32(soul + 0xD0, 9); e.w32(soul + 0xD4, 7)
        e.w32(soul + 0xE0, 8); e.w32(soul + 0xE4, 6)
        e.w32(soul + 0x110, 5); e.w32(soul + 0x114, 4)
        e.w32(soul + 0x120, 6); e.w32(soul + 0x124, 3)
        e.w64(soul + 0x128, 0x1234)
        e.w64(soul + 0x130, freebuf); e.w64(soul + 0x138, 0x55)
        e.w32(soul + 0xF0, 9); e.w32(soul + 0xF4, 0xFFFFFFFF)      # cap signed <0
        e.w32(soul + 0x100, 10); e.w32(soul + 0x104, 0xFFFFFFFE)   # cap signed <0
        e.w8(soul + 0x31A, 1); e.w8(soul + 0x318, 1)
        install_readfrom_stubs(e)
        exp_reserves = [
            [hx(soul + 0x78), hx(soul + 0x84)],
            [hx(soul + 0xC8), hx(soul + 0xD4)],
            [hx(soul + 0xD8), hx(soul + 0xE4)],
            [hx(soul + 0x108), hx(soul + 0x114)],
            [hx(soul + 0x118), hx(soul + 0x124)],
            [hx(soul + 0xE8), hx(soul + 0xF4)],
            [hx(soul + 0xF8), hx(soul + 0x104)],
        ]
        checks = [
            ("reserve_calls", exp_reserves, lambda rax, calls: [
                [c["r9"], c["stack_cap_ptr"]] for c in named(calls, "array_reserve")]),
            ("zeroed_counts", [0, 0, 0, 0, 0, 0, 0], lambda rax, calls: [
                e.r32s(soul + 0x80), e.r32s(soul + 0xD0), e.r32s(soul + 0xE0),
                e.r32s(soul + 0x110), e.r32s(soul + 0x120), e.r32s(soul + 0xF0),
                e.r32s(soul + 0x100)]),
            ("a8_aC", [-1, 0], lambda rax, calls: [e.r32s(soul + 0xA8), e.r32s(soul + 0xAC)]),
            ("a0_a4_after_fstring", [0, 0x80], lambda rax, calls: [e.r32s(soul + 0xA0), e.r32s(soul + 0xA4)]),
            ("fstring_resize_args", [[hx(soul + 0x88), "NULL"]],
             lambda rax, calls: [[c["rcx"], c["rdx"]] for c in named(calls, "fstring_resize")]),
            ("map_reset_a", [hx(soul + 0x78)],
             lambda rax, calls: [c["rcx"] for c in named(calls, "map_reset_a")]),
            ("map_reset_b_count", 0, lambda rax, calls: call_count(calls, "map_reset_b")),
            ("free_old_130_ptr", [hx(freebuf)],
             lambda rax, calls: [c["rcx"] for c in named(calls, "free")]),
            ("zero_128_130_138", [0, 0, 0], lambda rax, calls: [
                e.r64(soul + 0x128), e.r64(soul + 0x130), e.r64(soul + 0x138)]),
            ("flags_31a_318_zero", [0, 0], lambda rax, calls: [e.r8(soul + 0x31A), e.r8(soul + 0x318)]),
            ("tail_a_args", [hx(soul)],
             lambda rax, calls: [c["rcx"] for c in named(calls, "tail_a")]),
            ("tail_b_args", [hx(soul + 0x2B0)],
             lambda rax, calls: [c["rcx"] for c in named(calls, "tail_b")]),
            ("tail_c_args", [[hx(soul), "NULL"]],
             lambda rax, calls: [[c["rcx"], c["rdx"]] for c in named(calls, "tail_c")]),
            ("broadcast_delegates", [hx(soul + 0x58), hx(soul + 0x68)],
             lambda rax, calls: [c["delegate"] for c in named(calls, "broadcast")]),
            ("broadcast_payload_save_ptr", ["NULL", "NULL"],
             lambda rax, calls: [c.get("payload_qword") for c in named(calls, "broadcast")]),
        ]
        return {"regs": {"rcx": soul, "rdx": 0}, "checks": checks, "inputs": {"save": None}}
    vecs.append(run_vector(
        e, vid="persist_readfrom_null_save_reset", fn_name="save_ReadFromSaveData",
        entry_va=0x144E31EC0, wrapper_va=None,
        desc="save=null: clears map/owned-key/extra arrays and FString; clamps FString cap 0x200->0x80; frees soul+0x130; clears +0x31a/+0x318; tail calls 0x144e2a9c0(soul), 0x144e365b0(soul+0x2b0), 0x144e32490(soul,0), broadcasts on soul+0x58 and soul+0x68 with save pointer (null) payload",
        stub_boundaries=["0x141218d70/0x14120dff0 map reset helpers", "0x1411400d0 array reserve",
                         "0x141151160 FString resize", "0x1411c4430 free",
                         "0x144e2a9c0/0x144e365b0/0x144e32490 tail helpers",
                         "0x142302eb0 broadcast"],
        setup=read_reset_setup))

    # ReadFrom c0>1 path
    def read_c0_setup(emu):
        soul = e.alloc(0x340); e.label(soul, "soul_readfrom_c0")
        e.w32(soul + 0xC0, 2)
        install_readfrom_stubs(e)
        checks = [
            ("map_reset_a_count", 0, lambda rax, calls: call_count(calls, "map_reset_a")),
            ("map_reset_b_args", [hx(soul + 0x78)],
             lambda rax, calls: [c["rcx"] for c in named(calls, "map_reset_b")]),
            ("c0_after", 1, lambda rax, calls: e.r32s(soul + 0xC0)),
            ("reserve_calls", 0, lambda rax, calls: call_count(calls, "array_reserve")),
            ("tail_c_calls", 1, lambda rax, calls: call_count(calls, "tail_c")),
        ]
        return {"regs": {"rcx": soul, "rdx": 0}, "checks": checks, "inputs": {"c0_in": 2}}
    vecs.append(run_vector(
        e, vid="persist_readfrom_c0_gt1_path", fn_name="save_ReadFromSaveData",
        entry_va=0x144E31EC0, wrapper_va=None,
        desc="soul+0xc0=2 (>1): dil=1, skip 0x141218d70; set soul+0xc0=1 then call 0x14120dff0(soul+0x78)",
        stub_boundaries=["0x141218d70/0x14120dff0 map reset helpers",
                         "0x144e2a9c0/0x144e365b0/0x144e32490 tail helpers",
                         "0x142302eb0 broadcast"],
        setup=read_c0_setup))

    # ReadFrom non-null save merge + array copies + recent-5 truncation
    def read_merge_setup(emu):
        soul = e.alloc(0x340); e.label(soul, "soul_readfrom_merge")
        save = e.alloc(0x300); e.label(save, "save_readfrom_merge")
        elems = e.alloc(0x28); e.label(elems, "save_map_elements")
        e.w64(elems + 0, 0x1234); e.w32(elems + 8, 7)
        e.w64(elems + 0x14, 0x5678); e.w32(elems + 0x14 + 8, 9)
        e.w64(save + 0x1F0, elems)
        e.w32(save + 0x218, 1)       # map count at map+0x28
        e.w64(save + 0x200, 1)       # inline bitset word bit0=1
        e.w64(save + 0x210, 0)       # bitset pointer null -> inline
        arr240 = e.alloc(4 * 8 + 8); e.label(arr240, "save_240")
        for i, v in enumerate([0, 101, 0, 102]):
            e.w64(arr240 + i * 8, v)
        e.w64(save + 0x240, arr240); e.w32(save + 0x248, 4)
        arr250 = e.alloc(2 * 8 + 8); e.label(arr250, "save_250")
        for i, v in enumerate([0, 201]):
            e.w64(arr250 + i * 8, v)
        e.w64(save + 0x250, arr250); e.w32(save + 0x258, 2)
        arr260 = e.alloc(2 * 8 + 8); e.label(arr260, "save_260")
        for i, v in enumerate([301, 302]):
            e.w64(arr260 + i * 8, v)
        e.w64(save + 0x260, arr260); e.w32(save + 0x268, 2)
        arr270 = e.alloc(7 * 8 + 8); e.label(arr270, "save_270_recent7")
        for i, v in enumerate([401, 402, 403, 404, 405, 406, 407]):
            e.w64(arr270 + i * 8, v)
        e.w64(save + 0x270, arr270); e.w32(save + 0x278, 7)
        install_readfrom_stubs(e)
        def arr_vals(base):
            ptr = e.r64(base)
            cnt = e.r32s(base + 8)
            if not ptr or cnt < 0:
                return None
            return [e.r64(ptr + i * 8) for i in range(cnt)]
        checks = [
            ("map_merge_calls", [[hx(soul + 0x78), hx(elems), hx(elems + 8)]],
             lambda rax, calls: [[c["rcx"], c["rdx"], c["r8"]]
                                 for c in named(calls, "map_merge_cb")]),
            ("map_iter_calls", 1, lambda rax, calls: call_count(calls, "map_iter_advance")),
            ("map_reset_a", [hx(soul + 0x78)],
             lambda rax, calls: [c["rcx"] for c in named(calls, "map_reset_a")]),
            ("owned_keys_c8", [101, 102], lambda rax, calls: arr_vals(soul + 0xC8)),
            ("owned_count", 2, lambda rax, calls: e.r32s(soul + 0xD0)),
            ("d8_array", [201], lambda rax, calls: arr_vals(soul + 0xD8)),
            ("d8_count", 1, lambda rax, calls: e.r32s(soul + 0xE0)),
            ("array_108", [301, 302], lambda rax, calls: arr_vals(soul + 0x108)),
            ("array_108_count", 2, lambda rax, calls: e.r32s(soul + 0x110)),
            ("recent5_118", [403, 404, 405, 406, 407], lambda rax, calls: arr_vals(soul + 0x118)),
            ("recent5_count", 5, lambda rax, calls: e.r32s(soul + 0x120)),
            ("memmove_calls", 2, lambda rax, calls: call_count(calls, "memmove")),
            ("memmove_each_40_bytes", [0x28, 0x28],
             lambda rax, calls: [c["n"] for c in named(calls, "memmove")]),
            ("shrink_calls", [[hx(soul + 0x118), hx(5), hx(soul + 0x124)],
                              [hx(soul + 0x118), hx(5), hx(soul + 0x124)]],
             lambda rax, calls: [[c["r8"], c["r9"], c["cap_ptr"]]
                                 for c in named(calls, "array_shrink")]),
            ("grow_calls_108", 2, lambda rax, calls: len([
                c for c in named(calls, "array_grow") if c["arr"] == hx(soul + 0x108)])),
            ("grow_calls_118", 4, lambda rax, calls: len([
                c for c in named(calls, "array_grow") if c["arr"] == hx(soul + 0x118)])),
            ("broadcasts", 2, lambda rax, calls: call_count(calls, "broadcast")),
            ("broadcast_delegates", [hx(soul + 0x58), hx(soul + 0x68)],
             lambda rax, calls: [c["delegate"] for c in named(calls, "broadcast")]),
            ("broadcast_payload_save_ptr", [hx(save), hx(save)],
             lambda rax, calls: [c.get("payload_qword") for c in named(calls, "broadcast")]),
            ("tail_a_b_c", [1, 1, 1], lambda rax, calls: [
                call_count(calls, "tail_a"), call_count(calls, "tail_b"), call_count(calls, "tail_c")]),
        ]
        return {"regs": {"rcx": soul, "rdx": save}, "checks": checks,
                "inputs": {"save": "synthetic", "map_count": 1, "save_240": [0, 101, 0, 102],
                           "save_250": [0, 201], "save_260": [301, 302],
                           "save_270": [401, 402, 403, 404, 405, 406, 407]}}
    vecs.append(run_vector(
        e, vid="persist_readfrom_save_merge_and_copies", fn_name="save_ReadFromSaveData",
        entry_va=0x144E31EC0, wrapper_va=None,
        desc="non-null save: one synthetic sparse map entry merges via 0x1417f9eb0(soul+0x78,elem,val_ptr); save+0x240/0x250 append non-zero qwords to soul+0xc8/+0xd8; save+0x260 appends to soul+0x108; save+0x270 7 qwords appended to soul+0x118 with recent-5 window truncation (2 memmove of 0x28 bytes + 2 shrink calls, final 403..407)",
        stub_boundaries=["0x141218d70/0x14120dff0 map reset helpers", "0x1411400d0 array reserve",
                         "0x141151160 FString resize", "0x1411c4430 free",
                         "0x1417f9eb0 map element merge callback",
                         "0x141149f80 map iterator advance (stubbed to end after 1 element)",
                         "0x1412bc710 array add", "0x14113f360 grow", "0x14113fd70 shrink",
                         "0x1467d653b memmove (IAT trampoline)",
                         "0x144e2a9c0/0x144e365b0/0x144e32490 tail helpers",
                         "0x142302eb0 broadcast"],
        setup=read_merge_setup))

    # WriteTo null save
    def write_null_setup(emu):
        soul = e.alloc(0x340)
        checks = [("no_stub_calls", [], lambda rax, calls: calls)]
        return {"regs": {"rcx": soul, "rdx": 0}, "checks": checks, "inputs": {"save": None}}
    vecs.append(run_vector(
        e, vid="persist_writeto_null_save", fn_name="save_WriteToSaveData",
        entry_va=0x144E35E90, wrapper_va=None,
        desc="save rdx=0 -> immediate return, no helper calls",
        stub_boundaries=[], setup=write_null_setup))

    def install_writeto_stubs(e: Emulator) -> None:
        install_simple_stub(e, 0x14117F2D0, "0x14117f2d0 map_policy_copy", ret=0)
        install_simple_stub(e, 0x1414734D0, "0x1414734d0 map_clear_reserve", ret=0)
        install_write_map_resize_stub(e)
        install_simple_stub(e, 0x14117E9B0, "0x14117e9b0 fstring_copy", ret=0)
        install_copyassign_stub(e)
        install_resize_stub(e)
        patch_memcpy(e)
        patch_memmove(e)

    # WriteTo map copy + filter + d8 copy + copyassign vectors
    def write_full_setup(emu):
        soul = e.alloc(0x340); e.label(soul, "soul_writeto")
        save = e.alloc(0x300); e.label(save, "save_writeto")
        soul_map = e.alloc(0x28); e.label(soul_map, "soul_map_elements")
        e.w64(soul_map + 0, 0x1234); e.w32(soul_map + 8, 7)
        e.w64(soul_map + 0x14, 0x5678); e.w32(soul_map + 0x14 + 8, 9)
        e.w64(soul + 0x78, soul_map)
        e.w32(soul + 0x80, 2)
        e.w32(soul + 0xC0, 3)
        e.w64(soul + 0xB0, 0x11223344)
        e.w32(soul + 0xA8, 0x11111111)
        e.w32(soul + 0xAC, 0x22222222)
        e.w32(soul + 0x88, 0x55667788)
        set_soul_keys(e, soul, [10, 20, 30], 0xC8, 0xD0, 0xD4)
        set_soul_keys(e, soul, [20], 0xE8, 0xF0, 0xF4)
        set_soul_keys(e, soul, [77, 88], 0xD8, 0xE0, 0xE4)
        set_soul_keys(e, soul, [901, 902], 0x108, 0x110, 0x114)
        set_soul_keys(e, soul, [801, 802], 0x118, 0x120, 0x124)
        e.w64(save + 0x25C, 0)
        install_writeto_stubs(e)
        def save_240_base():
            return e.r64(save + 0x240)
        checks = [
            ("map_policy_args", [[hx(save + 0x228), hx(save + 0x238), hx(soul + 0xB0), hx(3)]],
             lambda rax, calls: [[c["rcx"], c["rdx"], c["r8"], c["r9"]]
                                 for c in named(calls, "map_policy_copy")]),
            ("map_clear_reserve_args", [[hx(save + 0x1F0), hx(2)]],
             lambda rax, calls: [[c["rcx"], c["rdx"]]
                                 for c in named(calls, "map_clear_reserve")]),
            ("map_reshape_args", [[hx(2), hx(save + 0x1F8), hx(save + 0x1FC), hx(save + 0x1F0)]],
             lambda rax, calls: [[c["r8"], c["count_ptr"], c["cap_ptr"], c["r9_map_base"]]
                                 for c in named(calls, "write_map_reshape")]),
            ("fstring_copy_args", [[hx(save + 0x200), hx(soul + 0x88)]],
             lambda rax, calls: [[c["rcx"], c["rdx"]]
                                 for c in named(calls, "fstring_copy")]),
            ("save_map_count_cap", [2, 2],
             lambda rax, calls: [e.r32s(save + 0x1F8), e.r32s(save + 0x1FC)]),
            ("save_map_copied_entries", [[0x1234, 7], [0x5678, 9]],
             lambda rax, calls: [[e.r64(e.r64(save + 0x1F0) + i * 0x14),
                                  e.r32s(e.r64(save + 0x1F0) + i * 0x14 + 8)] for i in range(2)]),
            ("map_aux_220_224", [0x11111111, 0x22222222],
             lambda rax, calls: [e.r32s(save + 0x220), e.r32s(save + 0x224)]),
            ("memcpy_calls", [[0x28, hx(soul_map)], [0x10, hx(e.r64(soul + 0xD8))]],
             lambda rax, calls: [[c["n"], c["src"]] for c in named(calls, "memcpy")]),
            ("copyassign_calls", [
                [hx(save + 0x240), hx(soul + 0xC8), 3],
                [hx(save + 0x260), hx(soul + 0x108), 2],
                [hx(save + 0x270), hx(soul + 0x118), 2]],
             lambda rax, calls: [[c["dest"], c["src"], c["count"]]
                                 for c in named(calls, "array_copyassign")]),
            ("save_240_filtered", [10, 30],
             lambda rax, calls: [e.r64(save_240_base() + i * 8)
                                 for i in range(e.r32s(save + 0x248))]
             if save_240_base() else None),
            ("save_240_count", 2, lambda rax, calls: e.r32s(save + 0x248)),
            ("filter_memmove", [[8]], lambda rax, calls: [
                [c["n"]] for c in named(calls, "memmove")]),
            ("resize_250_call", [[hx(8), hx(4), hx(2), hx(save + 0x250), 2, hx(save + 0x25C)]],
             lambda rax, calls: [[c["ecx"], c["edx"], c["r8"], c["tarray"],
                                  c["count"], c["cap_ptr"]]
                                 for c in named(calls, "array_resize")]),
            ("save_250_values", [77, 88], lambda rax, calls: [
                e.r64(e.r64(save + 0x250) + i * 8) for i in range(e.r32s(save + 0x258))]),
            ("save_250_count_cap", [2, 2],
             lambda rax, calls: [e.r32s(save + 0x258), e.r32s(save + 0x25C)]),
            ("save_260_values", [901, 902], lambda rax, calls: [
                e.r64(e.r64(save + 0x260) + i * 8) for i in range(e.r32s(save + 0x268))]),
            ("save_270_values", [801, 802], lambda rax, calls: [
                e.r64(e.r64(save + 0x270) + i * 8) for i in range(e.r32s(save + 0x278))]),
        ]
        return {"regs": {"rcx": soul, "rdx": save}, "checks": checks,
                "inputs": {"soul_map": [[0x1234, 7], [0x5678, 9]], "owned_c8": [10, 20, 30],
                           "excluded_e8": [20], "d8": [77, 88], "arr_108": [901, 902],
                           "arr_118": [801, 802]}}
    vecs.append(run_vector(
        e, vid="persist_writeto_map_filter_copies", fn_name="save_WriteToSaveData",
        entry_va=0x144E35E90, wrapper_va=None,
        desc="non-null save: copies map (2x0x14 bytes via memcpy, save+0x220/224 <- soul+0xa8/0xac), copies owned keys [10,20,30] to save+0x240 then filters out soul+0xe8 excluded id 20 via run compaction+memmove -> [10,30]; copies [77,88] via resize+memcpy to save+0x250; copy-assigns soul+0x108->save+0x260 and soul+0x118->save+0x270",
        stub_boundaries=["0x14117f2d0 map policy copy", "0x1414734d0 map clear/reserve",
                         "0x14113f800 map reshape/reserve", "0x14117e9b0 FString copy",
                         "0x14122a2e0 array copy-assign", "0x14115d520 array resize",
                         "0x1467d6535 memcpy / 0x1467d653b memmove (IAT trampolines)"],
        setup=write_full_setup))

    def write_empty_setup(emu):
        soul = e.alloc(0x340); e.label(soul, "soul_writeto_empty")
        save = e.alloc(0x300); e.label(save, "save_writeto_empty")
        # all arrays/map empty; soul+0xc0 etc zero
        e.w64(save + 0x25C, 0)
        install_writeto_stubs(e)
        checks = [
            ("map_reshape_count0", [[hx(0), hx(save + 0x1F8), hx(save + 0x1FC)]],
             lambda rax, calls: [[c["r8"], c["count_ptr"], c["cap_ptr"]]
                                 for c in named(calls, "write_map_reshape")]),
            ("memcpy_calls", 0, lambda rax, calls: call_count(calls, "memcpy")),
            ("resize_calls", 0, lambda rax, calls: call_count(calls, "array_resize")),
            ("memmove_calls", 0, lambda rax, calls: call_count(calls, "memmove")),
            ("copyassign_calls", 3, lambda rax, calls: call_count(calls, "array_copyassign")),
            ("save_25c_zero", 0, lambda rax, calls: e.r32s(save + 0x25C)),
            ("save_1f8_zero", 0, lambda rax, calls: e.r32s(save + 0x1F8)),
        ]
        return {"regs": {"rcx": soul, "rdx": save}, "checks": checks,
                "inputs": {"soul_map_count": 0, "d8_count": 0, "save_25c": 0}}
    vecs.append(run_vector(
        e, vid="persist_writeto_empty_containers", fn_name="save_WriteToSaveData",
        entry_va=0x144E35E90, wrapper_va=None,
        desc="empty soul map (count 0) and empty d8 array with save+0x25c=0: map reshape still called with count 0 but no memcpy; d8 path takes count=0&cap=0 branch sets save+0x25c=0 without resize/memcpy; copy-assign helpers still called for empty arrays",
        stub_boundaries=["0x14117f2d0 map policy copy", "0x1414734d0 map clear/reserve",
                         "0x14113f800 map reshape/reserve", "0x14117e9b0 FString copy",
                         "0x14122a2e0 array copy-assign", "0x14115d520 array resize",
                         "0x1467d6535 memcpy / 0x1467d653b memmove (IAT trampolines)"],
        setup=write_empty_setup))
    return vecs


# ---------------------------------------------------------------------------
# CLI and static fact check output
# ---------------------------------------------------------------------------

def build_all_vectors(pe: PEImage) -> list[dict]:
    emu = Emulator(pe)
    vecs: list[dict] = []
    vecs += build_u09_vectors(emu)
    vecs += build_u10_vectors(emu)
    vecs += build_u15_vectors(emu)
    vecs += build_u20_vectors(emu)
    vecs += build_persistence_vectors(emu)
    return vecs


def print_check_summary(checks: dict, facts: dict) -> None:
    passed = sum(1 for v in checks.values() if v)
    print(f"[check] exe sha256={facts['exe']['sha256']} size={facts['exe']['size']} "
          f"image_base={facts['exe']['image_base']}")
    print(f"[check] static checks: {passed}/{len(checks)} pass")
    for name, ok in checks.items():
        if not ok:
            print(f"[check] FAIL {name}")
    ac = facts["asset_crosscheck"]
    print(f"[check] assets: event_scripts={ac['event_scripts_decoded_assets']} "
          f"060_00={ac['event_scripts_decoded_060_00_assets']} "
          f"060_01={ac['event_scripts_decoded_060_01_assets']} "
          f"ref_060_00_present={ac['ref_060_00_present']} "
          f"stool_has_ref={ac['stool_script_has_060_00_ref']}")


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--exe", default=str(DEFAULT_EXE), help="path to shipping exe")
    ap.add_argument("--check", action="store_true", help="run static checks only")
    ap.add_argument("--emit", action="store_true", help="run Unicorn vectors and write JSON")
    ap.add_argument("--out", default=str(DEFAULT_OUT), help="vector JSON output path")
    args = ap.parse_args(argv)
    do_check = args.check or not args.emit
    do_emit = args.emit

    pe = PEImage(Path(args.exe))
    facts = static_facts(pe)
    checks = evaluate_static_checks(facts)
    if do_check:
        print_check_summary(checks, facts)
    data = {
        "schema": SCHEMA,
        "task": TASK,
        "agent": AGENT,
        "generated_utc": datetime.now(timezone.utc).isoformat(),
        "tool": {
            "python": platform.python_version(),
            "capstone": getattr(capstone, "__version__", "unknown"),
            "unicorn": getattr(unicorn, "__version__", "unknown"),
            "pefile": getattr(pefile, "__version__", "unknown"),
        },
        "exe": facts["exe"],
        "static_checks": checks,
        "static_checks_total": len(checks),
        "static_checks_pass": sum(1 for v in checks.values() if v),
        "static_facts": facts,
    }
    all_ok = all(checks.values())
    if do_emit:
        vectors = build_all_vectors(pe)
        failed = [v["id"] for v in vectors if not v["pass"]]
        data["vectors"] = vectors
        data["summary"] = {
            "total": len(vectors),
            "pass": sum(1 for v in vectors if v["pass"]),
            "fail": failed,
            "assertions_total": sum(v["assertions_total"] for v in vectors),
            "assertions_pass": sum(v["assertions_pass"] for v in vectors),
        }
        out_path = Path(args.out)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(json.dumps(data, indent=2), encoding="utf-8")
        s = data["summary"]
        print(f"[emit] vectors: {s['pass']}/{s['total']} pass, "
              f"assertions: {s['assertions_pass']}/{s['assertions_total']} pass -> {out_path}")
        for vid in failed:
            print(f"[emit] FAIL {vid}")
        all_ok = all_ok and not failed
    return 0 if all_ok else 1


if __name__ == "__main__":
    sys.exit(main())
# === END ===
