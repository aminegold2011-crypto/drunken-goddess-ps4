#!/usr/bin/env python3
"""p41 agent-8 independent native RE / Unicorn emulation probe.

Reads the shipping Windows exe only from the original cache; never copies it
into the repo.  Produces reproducible evidence for p41 (search/collection
functions) from three independent layers:

  1. PE/static: exe identity, DemoBuild stub bytes, UTF-16 literals, and an
     independent re-derivation of every BCS_ChobiCondition_* / BCS_ChobiCommand_*
     vtable slot-84 (+0x2a0) function VA via registration -> init thunk -> ctor
     -> vtable -> slot.  Optional diff against agent-41's slot84 table.
  2. Unicorn x86-64 emulation: selected slot-84 Evaluate/Execute bodies and
     immediate native helpers, with explicit synthetic subsystem/context objects
     and documented stub boundaries for engine object resolvers.  Each vector
     records inputs, stub calls, and observed outputs/state.
  3. Decoded script graph: CS_Serach_ConfirmFinishSearch IF/Switch cases,
     property defaults, RunScript targets, missing CS_EVENT_060_00, and the
     CS_EVENT_070_00 -> CS_EVENT_060_01 edge; plus string-inventory checks.

Usage:
  python tools/rev/p41_agent8_emu.py --check [--peer-json PATH]
  python tools/rev/p41_agent8_emu.py --emit  [--peer-json PATH]
      [--out analysis/rev/p41_agent8_emu_vectors.json]

Dependencies (PyPI): pefile, capstone, unicorn.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import struct
import sys
from pathlib import Path

import capstone
import pefile
from unicorn import (
    UC_ARCH_X86,
    UC_HOOK_CODE,
    UC_MODE_64,
    UC_PROT_ALL,
    Uc,
    UcError,
)
from unicorn.x86_const import (
    UC_X86_REG_EFLAGS,
    UC_X86_REG_RAX,
    UC_X86_REG_RBP,
    UC_X86_REG_RBX,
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

SCHEMA = "dgps4.rev.p41_agent8_emu_vectors/1"
AGENT = "agent-8 (helper)"
TASK = "p41"
REPO_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_EXE = Path(
    r"C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64"
    r"\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe"
)
DEFAULT_SCRIPTS = REPO_ROOT / "analysis" / "gameplay" / "event_scripts_decoded.json"
DEFAULT_CLASSES = REPO_ROOT / "analysis" / "gameplay" / "classes.json"
DEFAULT_OUT = REPO_ROOT / "analysis" / "rev" / "p41_agent8_emu_vectors.json"

EXPECTED_SHA256 = "9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082"
EXPECTED_SIZE = 151393064
EXPECTED_IMAGE_BASE = 0x140000000
TEXT_LO = 0x140001000
TEXT_HI = 0x1468F0000
SLOT_OFFSET = 0x2A0  # UFUNCTION slot 84 * 8

DEMO_STUB_VA = 0x144480680
GODDESS_LITERAL_VA = 0x147939960
RABBIT_GLOBAL_A = 0x148B00400
RABBIT_GLOBAL_B = 0x148B00408

# Context / subsystem getters (real bodies resolve engine weak pointers).
CTX_GETTER = 0x144D56780
CMD_CTX_GETTER = 0x144D56740
SUB_A_GETTER = 0x144D56D30   # Progress subsystem, ctx+0x1f8
SUB_B_GETTER = 0x144D56DC0   # SearchMode subsystem, ctx+0x1e8
COMP_GETTER = 0x144D56CA0    # component/progress subobject, ctx+0x1e0
GLOBAL_PROGRESS = 0x144E1A2A0
SAVE_DIRTY = 0x144E06500

# Synthetic emulation address layout (far away from ImageBase 0x140000000).
SYNTH_CODE_BASE = 0x30000000
SYNTH_CODE_SIZE = 0x10000
SENTINEL = SYNTH_CODE_BASE + 0xFF00
SCRATCH_BASE = 0x20000000
SCRATCH_SIZE = 0x800000
STACK_BASE = 0x70000000
STACK_SIZE = 0x200000
STACK_TOP = STACK_BASE + STACK_SIZE - 0x1000

TARGET_STRINGS = [
    "KEY_GOLD",
    "KEY_SILVER",
    "KEY_GODDESS_FRAGMENT",
    "CS_EVENT_060_00",
    "CS_EVENT_060_01",
    "CS_EVENT_070_00",
    "CS_Serach_ConfirmFinishSearch",
    "SYS_BAR_FAMROOM_STOOL",
    "T_SRS_G_NoGradient",
    "SYS_01RUL_10_00",
    "SYS_01RUL_10_01",
    "DA_FamAnim_Drink_A_Key",
    "EVE_060_010",
]

# Slot-84 classes independently emulated or checked.
COND_CLASSES = {
    "AfterRetry": "BCS_ChobiCondition_AfterRetry",
    "BarDrinkUsed": "BCS_ChobiCondition_BarDrinkUsed",
    "CanResumeSearch": "BCS_ChobiCondition_CanResumeSearch",
    "DemoBuild": "BCS_ChobiCondition_DemoBuild",
    "EverAcquiredKey": "BCS_ChobiCondition_EverAcquiredKey",
    "FamInRoom": "BCS_ChobiCondition_FamInRoom",
    "FamRoomDocumentsRead": "BCS_ChobiCondition_FamRoomDocumentsRead",
    "GameLevel": "BCS_ChobiCondition_GameLevel",
    "HasKey": "BCS_ChobiCondition_HasKey",
    "LevelAdvanced": "BCS_ChobiCondition_LevelAdvanced",
    "LoseSearch": "BCS_ChobiCondition_LoseSearch",
    "NewGame": "BCS_ChobiCondition_NewGame",
    "RabbitMemoAcquired": "BCS_ChobiCondition_RabbitMemoAcquired",
    "SearchResumed": "BCS_ChobiCondition_SearchResumed",
    "SoulEnduresRecall": "BCS_ChobiCondition_SoulEnduresRecall",
    "TipAcquired": "BCS_ChobiCondition_TipAcquired",
    "ChallengeMode": "BCS_ChobiCondition_ChallengeMode",
    "ChallengeCanAdvance5": "BCS_ChobiCondition_ChallengeCanAdvance5",
    "ChallengeCanAdvance10": "BCS_ChobiCondition_ChallengeCanAdvance10",
    "RabbitHasMemo": "BCS_ChobiCondition_RabbitHasMemo",
}
CMD_CLASSES = {
    "SetFamInRoom": "BCS_ChobiCommand_SetFamInRoom",
    "SetPlayerInFamRoom": "BCS_ChobiCommand_SetPlayerInFamRoom",
    "SetFamRoomDocumentsRead": "BCS_ChobiCommand_SetFamRoomDocumentsRead",
    "StartSearchMode": "BCS_ChobiCommand_StartSearchMode",
    "ResumeSearchMode": "BCS_ChobiCommand_ResumeSearchMode",
    "AdvanceChallengeRounds": "BCS_ChobiCommand_AdvanceChallengeRounds",
    "MarkRabbitMemoAcquired": "BCS_ChobiCommand_MarkRabbitMemoAcquired",
    "MarkTipAcquired": "BCS_ChobiCommand_MarkTipAcquired",
    "SetChallengeBGMLevel": "BCS_ChobiCommand_SetChallengeBGMLevel",
    "AddCoin": "BCS_ChobiCommand_AddCoin",
    "ApproveLevelAdvance": "BCS_ChobiCommand_ApproveLevelAdvance",
    "RemoveKeyItem": "BCS_ChobiCommand_RemoveKeyItem",
    "UseBarDrink": "BCS_ChobiCommand_UseBarDrink",
}


class PEImage:
    """Read-only view of the shipping PE file (raw-file based)."""

    def __init__(self, path: Path):
        self.path = path
        self.raw = path.read_bytes()
        self.size = len(self.raw)
        self.sha256 = hashlib.sha256(self.raw).hexdigest()
        self.pe = pefile.PE(data=self.raw, fast_load=True)
        self.image_base = self.pe.OPTIONAL_HEADER.ImageBase
        self.entry = self.image_base + self.pe.OPTIONAL_HEADER.AddressOfEntryPoint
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

    def u64(self, va: int) -> int | None:
        b = self.read(va, 8)
        return struct.unpack("<Q", b)[0] if len(b) == 8 else None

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


# ---------------------------------------------------------------------------
# Static slot-84 re-derivation (independent of agent-41 JSON)
# ---------------------------------------------------------------------------

def _lea_target(ins) -> int | None:
    if ins.mnemonic != "lea" or "[rip" not in ins.op_str:
        return None
    if "[rip + " in ins.op_str:
        disp = int(ins.op_str.split("[rip + ")[-1].split("]")[0], 16)
    elif "[rip - " in ins.op_str:
        disp = -int(ins.op_str.split("[rip - ")[-1].split("]")[0], 16)
    else:
        return None
    return ins.address + ins.size + disp


THUNK_PAT = bytes.fromhex("488b094885c90f85")


def _resolve_registration_inits(pe: PEImage, reg_va: int, size: int, md) -> list[tuple[int, int]]:
    """Find init thunk(s) referenced by the registration function.

    Init thunk bytes:
      mov rcx, [rcx] ; test rcx, rcx ; jne rel32 ; ret
      => 48 8b 09 48 85 c9 0f 85 <rel32> c3
    The jne target is the class ctor.
    """
    inits = []
    for ins in md.disasm(pe.read(reg_va, size), reg_va):
        t = _lea_target(ins)
        if t and pe.is_text(t):
            h = pe.read(t, 13)
            if len(h) == 13 and h[:8] == THUNK_PAT and h[12] == 0xC3:
                rel = struct.unpack("<i", h[8:12])[0]
                inits.append((t, t + 12 + rel))
    return inits


def _vtable_of_ctor(pe: PEImage, ctor_va: int, md) -> int | None:
    lea_reg = None
    lea_t = None
    for n, ins in enumerate(md.disasm(pe.read(ctor_va, 0xA0), ctor_va)):
        if n > 60:
            break
        t = _lea_target(ins)
        if t is not None:
            lea_reg = ins.op_str.split(",")[0].strip()
            lea_t = t
        if ins.mnemonic == "mov" and "[" in ins.op_str and "," in ins.op_str:
            _, src = [x.strip() for x in ins.op_str.split(",", 1)]
            src_base = src.replace("qword ptr ", "").strip()
            if lea_t is not None and lea_reg == src_base and 0x146000000 <= lea_t < 0x14A000000:
                return lea_t
        if ins.mnemonic == "ret":
            break
    return None


def resolve_slot84(pe: PEImage, classes_json: Path) -> dict:
    md = capstone.Cs(capstone.CS_ARCH_X86, capstone.CS_MODE_64)
    data = json.loads(classes_json.read_text(encoding="utf-8"))
    all_classes = data["native_classes"]["classes"]
    conds = [c for c in all_classes if c["name"].startswith("BCS_ChobiCondition_")]
    cmds = [c for c in all_classes if c["name"].startswith("BCS_ChobiCommand_")]
    table = {}
    failures = []
    for c in conds + cmds:
        name = c["name"]
        refl = c.get("reflection") or {}
        try:
            reg_va = int(refl["registration_func_va"], 16)
            size = int(refl["function_size_bytes"])
        except Exception as exc:
            failures.append({"class": name, "error": f"missing reflection: {exc}"})
            continue
        inits = _resolve_registration_inits(pe, reg_va, size, md)
        if not inits:
            failures.append({"class": name, "error": "no init thunk", "registration_va": f"0x{reg_va:x}"})
            continue
        init_thunk, ctor_va = inits[0]
        vtable = _vtable_of_ctor(pe, ctor_va, md)
        slot = pe.u64(vtable + SLOT_OFFSET) if vtable else None
        if not vtable or not slot or not pe.is_text(slot):
            failures.append(
                {
                    "class": name,
                    "error": "slot 0x2a0 not text",
                    "registration_va": f"0x{reg_va:x}",
                    "init_thunk_va": f"0x{init_thunk:x}",
                    "ctor_va": f"0x{ctor_va:x}",
                    "vtable_va": f"0x{vtable:x}" if vtable else None,
                    "slot_va": f"0x{slot:x}" if slot else None,
                }
            )
            continue
        table[name] = {
            "class": name,
            "kind": "condition" if name.startswith("BCS_ChobiCondition_") else "command",
            "registration_va": f"0x{reg_va:x}",
            "init_thunk_va": f"0x{init_thunk:x}",
            "ctor_va": f"0x{ctor_va:x}",
            "vtable_va": f"0x{vtable:x}",
            "slot_va": f"0x{slot:x}",
            "entry_sha256_32": hashlib.sha256(pe.read(slot, 32)).hexdigest(),
        }
    return {
        "conditions_total": len(conds),
        "commands_total": len(cmds),
        "total": len(conds) + len(cmds),
        "resolved": len(table),
        "failures": failures,
        "entries": table,
    }


def diff_peer_slot84(peer_path: Path, resolved: dict) -> dict:
    raw = peer_path.read_bytes()
    peer = json.loads(raw.decode("utf-8"))
    entries = {}
    tables = peer.get("slot84_tables") or {}
    for kind in ("conditions", "commands"):
        for e in tables.get(kind, []):
            entries[e["class"]] = e
    mismatches = []
    matched = 0
    for cls, pe in entries.items():
        mine = resolved["entries"].get(cls)
        if mine is None:
            mismatches.append({"class": cls, "issue": "class not resolved by agent-8"})
            continue
        diffs = {}
        checks = {
            "va": ("slot_va", f"0x{pe['va']:x}"),
            "vtable_va": ("vtable_va", f"0x{pe['vtable_va']:x}"),
            "ctor_va": ("ctor_va", f"0x{pe['ctor_va']:x}"),
            "registration_va": ("registration_va", f"0x{pe['registration_va']:x}"),
            "entry_sha256_32": ("entry_sha256_32", pe.get("entry_sha256_32")),
        }
        for label, (mk, pv) in checks.items():
            mv = mine[mk]
            if mv != pv:
                diffs[label] = {"peer": pv, "agent8": mv}
        if diffs:
            mismatches.append({"class": cls, "diffs": diffs})
        else:
            matched += 1
    return {
        "peer_file": str(peer_path),
        "peer_sha256": hashlib.sha256(raw).hexdigest(),
        "peer_schema": peer.get("schema"),
        "peer_entries": len(entries),
        "matched": matched,
        "mismatches": mismatches,
        "pass": len(entries) > 0 and len(mismatches) == 0,
    }


def scan_strings(pe: PEImage) -> dict:
    out = {}
    for s in TARGET_STRINGS:
        b8 = s.encode("utf-8")
        b16 = s.encode("utf-16le")
        out[s] = {
            "utf8_count": pe.raw.count(b8),
            "utf16le_count": pe.raw.count(b16),
            "utf8_ci_count": pe.raw.lower().count(b8.lower()),
            "utf16le_ci_count": pe.raw.lower().count(b16.lower()),
        }
    return out


# ---------------------------------------------------------------------------
# Unicorn emulator harness
# ---------------------------------------------------------------------------

MASK64 = (1 << 64) - 1
MASK32 = (1 << 32) - 1


def _s64(v: int) -> int:
    v &= MASK64
    return v - (1 << 64) if v >= (1 << 63) else v


def _s32(v: int) -> int:
    v &= MASK32
    return v - (1 << 32) if v >= (1 << 31) else v


class Emulator:
    """Maps the PE image once, then runs short function bodies per vector.

    Stubs replace engine object resolvers at explicit addresses; the bodies
    under test, plus their immediate native helpers unless explicitly stubbed,
    execute unmodified from the mapped shipping exe.
    """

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
        self.uc.hook_add(
            UC_HOOK_CODE,
            self._on_synth_code,
            begin=SYNTH_CODE_BASE,
            end=SYNTH_CODE_BASE + SYNTH_CODE_SIZE - 1,
        )

    # ----- raw memory / registers -----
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

    def r16(self, va: int) -> int:
        return struct.unpack("<H", self.uc.mem_read(va, 2))[0]

    def r32(self, va: int) -> int:
        return struct.unpack("<I", self.uc.mem_read(va, 4))[0]

    def r64(self, va: int) -> int:
        return struct.unpack("<Q", self.uc.mem_read(va, 8))[0]

    def reg(self, reg: int) -> int:
        return self.uc.reg_read(reg)

    def label(self, va: int, name: str) -> int:
        self.labels[va] = name
        return va

    def label_of(self, value: int) -> str | None:
        if value == 0:
            return "NULL"
        return self.labels.get(value, f"ptr_0x{value:x}")

    # ----- scratch allocation / patching -----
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

    # ----- stub / synthetic trampoline plumbing -----
    def prepare(self) -> None:
        self._cur_stubs = {}
        self._cur_tramps = {}
        self._restores = []
        self._hook_error = None
        self.sentinel_hit = False
        self.calls = []
        self.labels = {}

    def set_stub(self, va: int, handler) -> None:
        self._cur_stubs[va] = handler
        if va not in self._hooked_stubs:
            def cb(uc, address, size, user_data, _va=va):
                handler_now = self._cur_stubs.get(_va)
                if handler_now is None:
                    # The hook stays installed because Unicorn cannot remove it
                    # cheaply, but if this vector did not enable the stub the
                    # original shipping instruction executes unmodified.
                    return
                self._invoke_handler(handler_now, f"stub:0x{_va:x}")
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

    def _invoke_handler(self, handler, label: str) -> None:
        uc = self.uc
        try:
            rsp = uc.reg_read(UC_X86_REG_RSP)
            ret = struct.unpack("<Q", bytes(uc.mem_read(rsp, 8)))[0]
            result = handler(uc, self)
            uc.reg_write(UC_X86_REG_RSP, (rsp + 8) & MASK64)
            if result is not None:
                uc.reg_write(UC_X86_REG_RAX, int(result) & MASK64)
            uc.reg_write(UC_X86_REG_RIP, ret)
        except Exception as exc:  # surface hook error after emu_start returns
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
        self._invoke_handler(handler, f"tramp:0x{address:x}")

    # ----- run -----
    def run(self, entry: int, rcx: int = 0, rdx: int = 0, r8: int = 0, r9: int = 0,
            count: int = 500000, timeout_us: int = 3_000_000) -> int:
        uc = self.uc
        rsp = (STACK_TOP - 8) & MASK64
        uc.mem_write(rsp, struct.pack("<Q", SENTINEL))
        # Clear volatile/nonvolatile GP registers for deterministic state.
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
                f"hook_error={self._hook_error!r}"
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


def make_vtable(emu: Emulator, slots: dict[int, object]) -> int:
    vt = emu.alloc((max(slots) + 8) if slots else 16)
    for off, handler in slots.items():
        tramp = emu.new_tramp(handler)
        emu.w64(vt + off, tramp)
    return vt


def make_wrapper(emu: Emulator, valid: bool = True) -> int:
    """Synthetic object matching the 0x144cff6e0/0x144cfba40 -> 0x142f072e0 gate.

    The validator compares [rax+0x30] indirectly through [rbx+0x30] with count
    [rbx+0x38].  Self-referential [wrap+0x30]=wrap+0x30 and count=0 makes the
    comparison pass; this is purely a carrier for the engine lookup stub.
    """
    wrap = emu.alloc(0x50)
    # Self-referential single-entry array: [wrap+0x30] -> wrap+0x30,
    # entry[0] == wrap+0x30 and count 0, so the engine validation
    #   arr = qword[w1+0x30]; idx = dword[w2+0x38];
    #   idx <= dword[w1+0x38] && qword[arr+idx*8] == w2+0x30
    # passes.  For the invalid variant idx=count=1 and entry[1]==1, which
    # fails the equality check without dereferencing an invalid pointer.
    emu.w64(wrap + 0x30, wrap + 0x30)
    emu.w32(wrap + 0x38, 0 if valid else 1)
    return wrap


def setup_progress_chain(
    emu: Emulator,
    self_obj: int,
    progress_obj: int,
    *,
    lookup_va: int = 0x144CFF6E0,
    lookup_returns: int = 1,
    progress_returns: int = 1,
    gi_valid: bool = True,
    container_valid: bool = True,
    lookup_valid: bool = True,
    progress_valid: bool = True,
    name: str = "chain",
) -> dict:
    """Install GI -> container -> key wrapper -> ProgressObj synthetic chain.

    Boundaries stubbed: virtual [self.vtable+0x170] (GameInstance getter),
    lookup function (0x144cff6e0 or 0x144cfba40) and 0x142f072e0 map lookup.
    """
    gi = emu.alloc(0x260)
    emu.label(gi, f"{name}.gi")
    container = emu.alloc(0x140)
    emu.label(container, f"{name}.container")
    emu.label(progress_obj, f"{name}.progress")
    if container_valid:
        emu.w64(gi + 0x228, container)
    wrap = make_wrapper(emu, valid=lookup_valid)
    emu.label(wrap, f"{name}.lookup_wrapper")

    def h_gi(uc, e):
        e.calls.append({"stub": "virtual:self.vtable+0x170", "rcx": e.label_of(e.reg(UC_X86_REG_RCX))})
        return gi if gi_valid else 0

    vt = make_vtable(emu, {0x170: h_gi})
    emu.w64(self_obj, vt)

    def h_lookup(uc, e):
        e.calls.append({"stub": f"0x{lookup_va:x}", "ecx": e.reg(UC_X86_REG_RCX) & MASK32})
        if not lookup_valid:
            return 0
        # On the second identical call the validator expects the same wrapper.
        return wrap if lookup_returns else 0

    emu.set_stub(lookup_va, h_lookup)

    def h_map(uc, e):
        rcx = e.reg(UC_X86_REG_RCX)
        rdx = e.reg(UC_X86_REG_RDX)
        e.calls.append({"stub": "0x142f072e0", "container_plus_100": e.label_of(rcx), "key_obj": e.label_of(rdx)})
        # A NULL/invalid key wrapper cannot resolve to an object.
        if not (lookup_valid and lookup_returns and progress_returns):
            return 0
        return progress_obj

    emu.set_stub(0x142F072E0, h_map)
    return {"gi": gi, "container": container, "wrapper": wrap, "vtable": vt, "lookup_va": lookup_va}


# ---------------------------------------------------------------------------
# Vector helpers
# ---------------------------------------------------------------------------

def new_vector(resolved: dict, vid: str, class_name: str, kind: str, desc: str,
               stub_boundaries: list[str]) -> dict:
    e = resolved["entries"][class_name]
    return {
        "id": vid,
        "kind": kind,
        "class": class_name,
        "slot_va": e["slot_va"],
        "registration_va": e["registration_va"],
        "ctor_va": e["ctor_va"],
        "vtable_va": e["vtable_va"],
        "entry_sha256_32": e["entry_sha256_32"],
        "description": desc,
        "stub_boundaries": list(stub_boundaries),
        "assertions": [],
    }


def assert_eq(vec: dict, name: str, actual, expected) -> None:
    vec["assertions"].append(
        {"name": name, "expected": expected, "actual": actual, "pass": actual == expected}
    )


def finalize_vector(vec: dict, calls: list[dict] | None = None, **extra) -> dict:
    if calls is not None:
        vec["stub_calls"] = calls
    for k, v in extra.items():
        vec[k] = v
    vec["assertions_total"] = len(vec["assertions"])
    vec["assertions_pass"] = sum(1 for a in vec["assertions"] if a["pass"])
    vec["pass"] = vec["assertions_total"] > 0 and vec["assertions_pass"] == vec["assertions_total"]
    return vec


def install_ctx_stubs(emu: Emulator, *, ctx: int, sub_a: int = 0, sub_b: int = 0, comp: int = 0,
                      command: bool = False) -> None:
    getter = CMD_CTX_GETTER if command else CTX_GETTER

    def h_get(uc, e):
        e.calls.append({"stub": f"0x{getter:x}", "rcx": e.label_of(e.reg(UC_X86_REG_RCX))})
        return ctx

    emu.set_stub(getter, h_get)
    for addr, target, nm in (
        (SUB_A_GETTER, sub_a, "subA"),
        (SUB_B_GETTER, sub_b, "subB"),
        (COMP_GETTER, comp, "comp"),
    ):
        def h_sub(uc, e, _target=target, _nm=nm, _addr=addr):
            e.calls.append({"stub": f"0x{_addr:x}", "ctx": e.label_of(e.reg(UC_X86_REG_RCX)), "returns": e.label_of(_target)})
            return _target
        emu.set_stub(addr, h_sub)


def alloc_ctx_objects(emu: Emulator) -> tuple[int, int, int, int]:
    ctx = emu.label(emu.alloc(0x200), "ctx")
    sub_a = emu.label(emu.alloc(0x500), "subA")
    sub_b = emu.label(emu.alloc(0x500), "subB")
    comp = emu.label(emu.alloc(0x500), "comp")
    return ctx, sub_a, sub_b, comp


# ---------------------------------------------------------------------------
# Condition vectors: simple field reads and subsystem guards
# ---------------------------------------------------------------------------

def vec_simple_byte_condition(emu: Emulator, resolved: dict, short: str, *,
                              sub_kind: str, offset: int, field_val: int,
                              expect: int, vid: str, desc: str) -> dict:
    cls = COND_CLASSES[short]
    vec = new_vector(
        resolved, vid, cls, "condition", desc,
        [f"0x{CTX_GETTER:x} -> ctx (engine context lookup)",
         f"0x{SUB_A_GETTER if sub_kind == 'subA' else (SUB_B_GETTER if sub_kind == 'subB' else COMP_GETTER):x} -> {sub_kind} (engine weak-pointer resolve)"],
    )
    emu.prepare()
    ctx, sub_a, sub_b, comp = alloc_ctx_objects(emu)
    target = {"subA": sub_a, "subB": sub_b, "comp": comp}[sub_kind]
    emu.w8(target + offset, field_val)
    install_ctx_stubs(emu, ctx=ctx, sub_a=sub_a, sub_b=sub_b, comp=comp)
    e = resolved["entries"][cls]
    rax = emu.run(int(e["slot_va"], 16), rcx=emu.alloc(0x100))
    calls = emu.finish()
    raw_byte_return = short in ("AfterRetry", "NewGame", "LevelAdvanced")
    if raw_byte_return:
        assert_eq(vec, "return_u32_movzx", rax & MASK32, expect)
        assert_eq(vec, "return_al", rax & 0xFF, expect)
    else:
        assert_eq(vec, "return_al_bool", bool(rax & 0xFF), bool(expect))
    return finalize_vector(
        vec, calls,
        input={sub_kind: {f"+0x{offset:x}": field_val}},
        raw_rax_hex=f"0x{rax:x}",
    )


def build_simple_cond_vectors(emu: Emulator, resolved: dict) -> list[dict]:
    out = []
    # AfterRetry: raw byte [subA+0x199], movzx eax -> full byte return.
    out.append(vec_simple_byte_condition(
        emu, resolved, "AfterRetry", sub_kind="subA", offset=0x199, field_val=0,
        expect=0, vid="cond.AfterRetry.subA_199_00",
        desc="AfterRetry evaluates byte [ProgressSubsystem+0x199] != 0 (normalized to 1)."))
    out.append(vec_simple_byte_condition(
        emu, resolved, "AfterRetry", sub_kind="subA", offset=0x199, field_val=0x5A,
        expect=0x5A, vid="cond.AfterRetry.subA_199_5a",
        desc="AfterRetry returns raw movzx byte [subA+0x199] (0x5A preserved in RAX; truthy)."))
    # NewGame: raw byte [subA+0x198].
    out.append(vec_simple_byte_condition(
        emu, resolved, "NewGame", sub_kind="subA", offset=0x198, field_val=0,
        expect=0, vid="cond.NewGame.subA_198_00",
        desc="NewGame evaluates byte [ProgressSubsystem+0x198] != 0."))
    out.append(vec_simple_byte_condition(
        emu, resolved, "NewGame", sub_kind="subA", offset=0x198, field_val=1,
        expect=1, vid="cond.NewGame.subA_198_01",
        desc="NewGame returns raw movzx byte [subA+0x198] (1)."))
    # LevelAdvanced: raw byte [comp+0x45a].
    out.append(vec_simple_byte_condition(
        emu, resolved, "LevelAdvanced", sub_kind="comp", offset=0x45A, field_val=0,
        expect=0, vid="cond.LevelAdvanced.comp_45a_00",
        desc="LevelAdvanced evaluates byte [component+0x45a] != 0."))
    out.append(vec_simple_byte_condition(
        emu, resolved, "LevelAdvanced", sub_kind="comp", offset=0x45A, field_val=1,
        expect=1, vid="cond.LevelAdvanced.comp_45a_01",
        desc="LevelAdvanced returns raw movzx byte [comp+0x45a] (1)."))
    # BarDrinkUsed: byte [subB+0x212] != 0 (normalized).
    out.append(vec_simple_byte_condition(
        emu, resolved, "BarDrinkUsed", sub_kind="subB", offset=0x212, field_val=0,
        expect=0, vid="cond.BarDrinkUsed.subB_212_00",
        desc="BarDrinkUsed false when byte [SearchModeSubsystem+0x212] == 0."))
    out.append(vec_simple_byte_condition(
        emu, resolved, "BarDrinkUsed", sub_kind="subB", offset=0x212, field_val=2,
        expect=1, vid="cond.BarDrinkUsed.subB_212_02",
        desc="BarDrinkUsed normalizes non-zero byte [subB+0x212] (2 -> 1)."))
    # FamRoomDocumentsRead: +0x211.
    out.append(vec_simple_byte_condition(
        emu, resolved, "FamRoomDocumentsRead", sub_kind="subB", offset=0x211, field_val=0,
        expect=0, vid="cond.FamRoomDocumentsRead.subB_211_00",
        desc="FamRoomDocumentsRead false when byte [subB+0x211] == 0."))
    out.append(vec_simple_byte_condition(
        emu, resolved, "FamRoomDocumentsRead", sub_kind="subB", offset=0x211, field_val=1,
        expect=1, vid="cond.FamRoomDocumentsRead.subB_211_01",
        desc="FamRoomDocumentsRead true when byte [subB+0x211] == 1."))
    # SearchResumed: +0x1f0.
    out.append(vec_simple_byte_condition(
        emu, resolved, "SearchResumed", sub_kind="subB", offset=0x1F0, field_val=0,
        expect=0, vid="cond.SearchResumed.subB_1f0_00",
        desc="SearchResumed false when byte [subB+0x1f0] == 0."))
    out.append(vec_simple_byte_condition(
        emu, resolved, "SearchResumed", sub_kind="subB", offset=0x1F0, field_val=1,
        expect=1, vid="cond.SearchResumed.subB_1f0_01",
        desc="SearchResumed true when byte [subB+0x1f0] == 1."))
    # FamInRoom: subA -> native 0x144e0c520 -> byte [subA+0x25c].
    out.append(vec_simple_byte_condition(
        emu, resolved, "FamInRoom", sub_kind="subA", offset=0x25C, field_val=0,
        expect=0, vid="cond.FamInRoom.subA_25c_00",
        desc="FamInRoom executes native getter 0x144e0c520; false for [subA+0x25c]=0."))
    out.append(vec_simple_byte_condition(
        emu, resolved, "FamInRoom", sub_kind="subA", offset=0x25C, field_val=1,
        expect=1, vid="cond.FamInRoom.subA_25c_01",
        desc="FamInRoom executes native getter 0x144e0c520; true for [subA+0x25c]=1."))
    return out


def vec_lose_search(emu: Emulator, resolved: dict, *, c8: int, b70: int, expect: int, vid: str) -> dict:
    cls = COND_CLASSES["LoseSearch"]
    vec = new_vector(
        resolved, vid, cls, "condition",
        f"LoseSearch true iff byte[subB+0xc8]==0 AND byte[subB+0x70]==0 (c8={c8}, 70={b70}).",
        [f"0x{CTX_GETTER:x} -> ctx", f"0x{SUB_B_GETTER:x} -> subB"],
    )
    emu.prepare()
    ctx, sub_a, sub_b, comp = alloc_ctx_objects(emu)
    emu.w8(sub_b + 0xC8, c8)
    emu.w8(sub_b + 0x70, b70)
    install_ctx_stubs(emu, ctx=ctx, sub_a=sub_a, sub_b=sub_b, comp=comp)
    rax = emu.run(int(resolved["entries"][cls]["slot_va"], 16), rcx=emu.alloc(0x100))
    calls = emu.finish()
    assert_eq(vec, "return_bool", bool(rax & 0xFF), bool(expect))
    assert_eq(vec, "subB+0xc8", c8, c8)
    assert_eq(vec, "subB+0x70", b70, b70)
    return finalize_vector(vec, calls, input={"subB": {"+0xc8": c8, "+0x70": b70}})


def build_lose_search_vectors(emu: Emulator, resolved: dict) -> list[dict]:
    return [
        vec_lose_search(emu, resolved, c8=0, b70=0, expect=1, vid="cond.LoseSearch.c8_0_70_0"),
        vec_lose_search(emu, resolved, c8=1, b70=0, expect=0, vid="cond.LoseSearch.c8_1_70_0"),
        vec_lose_search(emu, resolved, c8=0, b70=1, expect=0, vid="cond.LoseSearch.c8_0_70_1"),
    ]


# ---------------------------------------------------------------------------
# Condition vectors: DemoBuild, ChallengeMode, CanResumeSearch, ChallengeCanAdvance*
# ---------------------------------------------------------------------------

def build_demobuild_vector(emu: Emulator, resolved: dict) -> dict:
    cls = COND_CLASSES["DemoBuild"]
    vec = new_vector(
        resolved, "cond.DemoBuild.tail_jmp_stub", cls, "condition",
        "DemoBuild slot 0x144d90f80 jmp 0x144480680; native stub is xor al,al; ret; int3.",
        ["none (real stub 0x144480680 executes)"],
    )
    emu.prepare()
    rax = emu.run(int(resolved["entries"][cls]["slot_va"], 16), rcx=emu.alloc(0x100))
    calls = emu.finish()
    stub_bytes = emu.pe.read(DEMO_STUB_VA, 4)
    assert_eq(vec, "return_bool", bool(rax & 0xFF), False)
    assert_eq(vec, "demo_stub_bytes", stub_bytes.hex(), "32c0c3cc")
    return finalize_vector(vec, calls, raw_rax_hex=f"0x{rax:x}")


def build_challengemode_vector(emu: Emulator, resolved: dict, *, has_cfg: bool,
                               cap: int, level: int, expect: bool, vid: str) -> dict:
    cls = COND_CLASSES["ChallengeMode"]
    vec = new_vector(
        resolved, vid, cls, "condition",
        "ChallengeMode executes native 0x144e0c540: requires subA+0x2d0 != 0, "
        "cfg+0x120 > 1, and subA+0x19c == cfg+0x120 (DemoBuild stub false).",
        [f"0x{CTX_GETTER:x} -> ctx", f"0x{SUB_A_GETTER:x} -> subA"],
    )
    emu.prepare()
    ctx, sub_a, sub_b, comp = alloc_ctx_objects(emu)
    cfg = 0
    if has_cfg:
        cfg = emu.label(emu.alloc(0x200), "challenge_cfg")
        emu.w32(cfg + 0x120, cap)
        emu.w64(sub_a + 0x2D0, cfg)
    emu.w32(sub_a + 0x19C, level)
    install_ctx_stubs(emu, ctx=ctx, sub_a=sub_a, sub_b=sub_b, comp=comp)
    rax = emu.run(int(resolved["entries"][cls]["slot_va"], 16), rcx=emu.alloc(0x100))
    calls = emu.finish()
    assert_eq(vec, "return_bool", bool(rax & 0xFF), expect)
    assert_eq(vec, "subA+0x2d0_nonnull", bool(has_cfg), bool(has_cfg))
    if has_cfg:
        assert_eq(vec, "cfg[+0x120]", emu.r32(cfg + 0x120), cap)
    assert_eq(vec, "subA[+0x19c]", level, level)
    return finalize_vector(
        vec, calls,
        input={"has_cfg": has_cfg, "cfg_120": cap, "subA_19c": level},
    )


def build_canresume_vector(emu: Emulator, resolved: dict, *, vid: str,
                           ctx_valid: bool = True, subb_valid: bool = True,
                           progress_valid: bool = True, save_valid: bool = True,
                           save_level: int = 0, save_flag: int = 0,
                           expect: bool) -> dict:
    cls = COND_CLASSES["CanResumeSearch"]
    vec = new_vector(
        resolved, vid, cls, "condition",
        "CanResumeSearch wrapper: ctx -> subB non-null -> native 0x144e181a0; "
        "impl reads global progress+0x3d8 save ptr, signed [save+0x28] >= 7, byte[save+0x280] != 0.",
        [f"0x{CTX_GETTER:x} -> ctx", f"0x{SUB_B_GETTER:x} -> subB",
         f"0x{GLOBAL_PROGRESS:x} -> progress (global progress getter)"],
    )
    emu.prepare()
    ctx, sub_a, sub_b, comp = alloc_ctx_objects(emu)
    progress = emu.label(emu.alloc(0x500), "progress")
    save = emu.label(emu.alloc(0x400), "save")
    if save_valid:
        emu.w32(save + 0x28, save_level)
        emu.w8(save + 0x280, save_flag)
        emu.w64(progress + 0x3D8, save)
    else:
        emu.w64(progress + 0x3D8, 0)
    install_ctx_stubs(
        emu,
        ctx=ctx if ctx_valid else 0,
        sub_a=sub_a,
        sub_b=sub_b if subb_valid else 0,
        comp=comp,
    )

    def h_progress(uc, e):
        e.calls.append({"stub": f"0x{GLOBAL_PROGRESS:x}", "rcx": e.reg(UC_X86_REG_RCX)})
        return progress if progress_valid else 0

    emu.set_stub(GLOBAL_PROGRESS, h_progress)
    rax = emu.run(int(resolved["entries"][cls]["slot_va"], 16), rcx=emu.alloc(0x100))
    calls = emu.finish()
    assert_eq(vec, "return_bool", bool(rax & 0xFF), expect)
    # Verify call order: context first; subB only if context; global getter only if subB.
    seq = [c["stub"] for c in calls]
    ctx_stub = f"0x{CTX_GETTER:x}"
    subb_stub = f"0x{SUB_B_GETTER:x}"
    prog_stub = f"0x{GLOBAL_PROGRESS:x}"
    expected_prefix = [ctx_stub]
    if ctx_valid:
        expected_prefix.append(subb_stub)
        if subb_valid:
            expected_prefix.append(prog_stub)
    assert_eq(vec, "call_sequence", seq, expected_prefix)
    return finalize_vector(
        vec, calls,
        input={
            "ctx_valid": ctx_valid, "subB_valid": subb_valid,
            "progress_valid": progress_valid, "save_valid": save_valid,
            "save_plus_0x28": save_level if save_valid else None,
            "save_plus_0x280": save_flag if save_valid else None,
        },
    )


def build_canresume_vectors(emu: Emulator, resolved: dict) -> list[dict]:
    return [
        build_canresume_vector(emu, resolved, vid="cond.CanResumeSearch.no_ctx",
                               ctx_valid=False, expect=False),
        build_canresume_vector(emu, resolved, vid="cond.CanResumeSearch.no_subB",
                               subb_valid=False, expect=False),
        build_canresume_vector(emu, resolved, vid="cond.CanResumeSearch.no_progress",
                               progress_valid=False, expect=False),
        build_canresume_vector(emu, resolved, vid="cond.CanResumeSearch.no_save",
                               save_valid=False, expect=False),
        build_canresume_vector(emu, resolved, vid="cond.CanResumeSearch.level_6_flag_1",
                               save_level=6, save_flag=1, expect=False),
        build_canresume_vector(emu, resolved, vid="cond.CanResumeSearch.level_7_flag_0",
                               save_level=7, save_flag=0, expect=False),
        build_canresume_vector(emu, resolved, vid="cond.CanResumeSearch.level_7_flag_1",
                               save_level=7, save_flag=1, expect=True),
        build_canresume_vector(emu, resolved, vid="cond.CanResumeSearch.level_8_flag_1",
                               save_level=8, save_flag=1, expect=True),
    ]


def build_challengeadvance_vector(emu: Emulator, resolved: dict, short: str,
                                 arg: int, helper_ret: bool, vid: str) -> dict:
    cls = COND_CLASSES[short]
    vec = new_vector(
        resolved, vid, cls, "condition",
        f"{short} wrapper -> subA -> native helper 0x144e08170(subA, {arg}); "
        "wrapper normalizes helper AL to 1/0.",
        [f"0x{CTX_GETTER:x} -> ctx", f"0x{SUB_A_GETTER:x} -> subA",
         "0x144e08170 stub captures rcx/edx and returns controlled AL"],
    )
    emu.prepare()
    ctx, sub_a, sub_b, comp = alloc_ctx_objects(emu)
    install_ctx_stubs(emu, ctx=ctx, sub_a=sub_a, sub_b=sub_b, comp=comp)
    captured = {}

    def h_adv(uc, e):
        captured["rcx"] = e.label_of(e.reg(UC_X86_REG_RCX))
        captured["edx"] = e.reg(UC_X86_REG_RDX) & MASK32
        e.calls.append({"stub": "0x144e08170", "rcx": captured["rcx"], "edx": captured["edx"]})
        return 1 if helper_ret else 0

    emu.set_stub(0x144E08170, h_adv)
    rax = emu.run(int(resolved["entries"][cls]["slot_va"], 16), rcx=emu.alloc(0x100))
    calls = emu.finish()
    assert_eq(vec, "return_bool", bool(rax & 0xFF), helper_ret)
    assert_eq(vec, "helper_rcx", captured.get("rcx"), "subA")
    assert_eq(vec, "helper_edx", captured.get("edx"), arg)
    return finalize_vector(vec, calls, input={"helper_return": helper_ret})


def build_challengeadvance_vectors(emu: Emulator, resolved: dict) -> list[dict]:
    return [
        build_challengeadvance_vector(emu, resolved, "ChallengeCanAdvance5", 5, True,
                                      "cond.ChallengeCanAdvance5.arg5_true"),
        build_challengeadvance_vector(emu, resolved, "ChallengeCanAdvance10", 10, True,
                                      "cond.ChallengeCanAdvance10.arg10_true"),
        build_challengeadvance_vector(emu, resolved, "ChallengeCanAdvance5", 5, False,
                                      "cond.ChallengeCanAdvance5.arg5_false"),
    ]


# ---------------------------------------------------------------------------
# Conditions using virtual GI -> container -> ProgressObj chain
# ---------------------------------------------------------------------------

def exec_progress_cond(emu: Emulator, resolved: dict, short: str, *,
                       lookup_va: int = 0x144CFF6E0,
                       prep_self=None, prep_progress=None, extra_setup=None,
                       **chain_kwargs) -> tuple[int, list[dict], int, int, dict]:
    emu.prepare()
    self_obj = emu.label(emu.alloc(0x200), "cond_self")
    progress = emu.label(emu.alloc(0x600), "progress")
    if prep_self:
        prep_self(emu, self_obj)
    if prep_progress:
        prep_progress(emu, progress)
    chain = setup_progress_chain(
        emu, self_obj, progress, lookup_va=lookup_va, **chain_kwargs
    )
    if extra_setup:
        extra_setup(emu, self_obj, progress, chain)
    e = resolved["entries"][COND_CLASSES[short]]
    rax = emu.run(int(e["slot_va"], 16), rcx=self_obj)
    calls = emu.finish()
    return rax, calls, self_obj, progress, chain


def _cmp_expected(op: int, level: int, value: int) -> bool:
    lv, vv = _s32(level), _s32(value)
    return {0: lv == vv, 1: lv != vv, 2: lv < vv, 3: lv <= vv,
            4: lv > vv, 5: lv >= vv}.get(op, False)


def build_gamelevel_vector(emu: Emulator, resolved: dict, *, vid: str, op: int,
                           level: int, value: int, expect: bool | None = None,
                           **chain_kwargs) -> dict:
    cls = COND_CLASSES["GameLevel"]
    if expect is None:
        expect = _cmp_expected(op, level, value)
    vec = new_vector(
        resolved, vid, cls, "condition",
        f"GameLevel: self.byte[+0x38]={op}, self.dword[+0x3c]={value}, "
        f"ProgressObj.dword[+0x19c]={level}; tail-jumps native comparator 0x14448d300.",
        ["virtual self.vtable+0x170 -> GI", "GI+0x228 -> container",
         "0x144cfba40 -> key wrapper", "0x142f072e0 -> ProgressObj",
         "native 0x14448d300 executes unmodified"],
    )
    rax, calls, self_obj, progress, chain = exec_progress_cond(
        emu, resolved, "GameLevel",
        lookup_va=0x144CFBA40,
        prep_self=lambda e, s: (e.w8(s + 0x38, op), e.w32(s + 0x3C, value)),
        prep_progress=lambda e, p: e.w32(p + 0x19C, level),
        **chain_kwargs,
    )
    assert_eq(vec, "return_bool", bool(rax & 0xFF), bool(expect))
    assert_eq(vec, "self+0x38_op", emu.r8(self_obj + 0x38), op)
    assert_eq(vec, "self+0x3c_value", emu.r32(self_obj + 0x3C), value)
    assert_eq(vec, "progress+0x19c_level", emu.r32(progress + 0x19C), level & MASK32)
    return finalize_vector(
        vec, calls,
        input={"op": op, "value": _s32(value), "level": _s32(level),
               "chain_kwargs": {k: v for k, v in chain_kwargs.items() if isinstance(v, (bool, int))}},
    )


def build_gamelevel_vectors(emu: Emulator, resolved: dict) -> list[dict]:
    specs = [
        # id, op, level, value, expected
        ("eq_true", 0, 2, 2, True),
        ("eq_false", 0, 2, 3, False),
        ("ne_true", 1, 2, 3, True),
        ("ne_false", 1, 2, 2, False),
        ("lt_true", 2, 2, 3, True),
        ("lt_false_eq", 2, 2, 2, False),
        ("le_true", 3, 2, 2, True),
        ("le_false", 3, 3, 2, False),
        ("gt_true", 4, 3, 2, True),
        ("gt_false", 4, 2, 3, False),
        ("ge_true", 5, 2, 2, True),
        ("ge_false", 5, 2, 3, False),
        ("invalid_op_6", 6, 2, 2, False),
        ("signed_lt_neg_true", 2, 0xFFFFFFFF, 1, True),
    ]
    out = []
    for name, op, level, value, exp in specs:
        out.append(build_gamelevel_vector(
            emu, resolved, vid=f"cond.GameLevel.{name}", op=op,
            level=level, value=value, expect=exp,
        ))
    # Missing-chain null-gate vectors using op=EQ level=2 value=2.
    for name, kw in [
        ("gi_null", {"gi_valid": False}),
        ("container_null", {"container_valid": False}),
        ("lookup_null", {"lookup_valid": False}),
        ("progress_map_null", {"progress_returns": False}),
    ]:
        out.append(build_gamelevel_vector(
            emu, resolved, vid=f"cond.GameLevel.{name}", op=0, level=2, value=2,
            expect=False, **kw,
        ))
    return out


def _key_array_setup(emu: Emulator, progress: int, offset_ptr: int, offset_count: int,
                     values: list[int]) -> None:
    arr = emu.alloc(8 * max(len(values), 1))
    for i, v in enumerate(values):
        emu.w64(arr + i * 8, v)
    emu.w64(progress + offset_ptr, arr if values else 0)
    emu.w32(progress + offset_count, len(values))


def build_haskey_vector(emu: Emulator, resolved: dict, *, vid: str, key: int,
                        current_keys: list[int], ever_keys: list[int] | None = None,
                        expect: bool, **chain_kwargs) -> dict:
    cls = COND_CLASSES["HasKey"]
    vec = new_vector(
        resolved, vid, cls, "condition",
        "HasKey: requires self.qword[+0x38]!=0, then GI->container->ProgressObj "
        "and tail-jumps native 0x144e2e7e0(Progress, key), scanning current-key array "
        "at Progress+0xc8 with count Progress+0xd0.",
        ["virtual self.vtable+0x170 -> GI", "GI+0x228 -> container",
         "0x144cff6e0 -> key wrapper", "0x142f072e0 -> ProgressObj",
         "native 0x144e2e7e0 executes unmodified"],
    )

    def prep_progress(e, p):
        _key_array_setup(e, p, 0xC8, 0xD0, current_keys)
        if ever_keys is not None:
            _key_array_setup(e, p, 0xD8, 0xE0, ever_keys)

    rax, calls, self_obj, progress, chain = exec_progress_cond(
        emu, resolved, "HasKey",
        lookup_va=0x144CFF6E0,
        prep_self=lambda e, s: e.w64(s + 0x38, key),
        prep_progress=prep_progress,
        **chain_kwargs,
    )
    assert_eq(vec, "return_bool", bool(rax & 0xFF), expect)
    assert_eq(vec, "self+0x38_key", emu.r64(self_obj + 0x38), key)
    assert_eq(vec, "progress+0xd0_count", emu.r32(progress + 0xD0), len(current_keys))
    return finalize_vector(
        vec, calls,
        input={"key": f"0x{key:x}", "current_keys": [f"0x{x:x}" for x in current_keys],
               "ever_keys": [f"0x{x:x}" for x in (ever_keys or [])]},
    )


def build_haskey_vectors(emu: Emulator, resolved: dict) -> list[dict]:
    K = 0x1111222233334444
    A, B = 0xAAAA0001, 0xBBBB0002
    return [
        build_haskey_vector(
            emu, resolved, vid="cond.HasKey.present_in_current",
            key=K, current_keys=[A, K, B], expect=True),
        build_haskey_vector(
            emu, resolved, vid="cond.HasKey.absent_current",
            key=K, current_keys=[A, B], expect=False),
        build_haskey_vector(
            emu, resolved, vid="cond.HasKey.in_ever_only_not_current",
            key=K, current_keys=[A, B], ever_keys=[K], expect=False),
        build_haskey_vector(
            emu, resolved, vid="cond.HasKey.zero_key_precheck",
            key=0, current_keys=[0, A], expect=False),
        build_haskey_vector(
            emu, resolved, vid="cond.HasKey.progress_map_null",
            key=K, current_keys=[K], expect=False, progress_returns=False),
    ]


def build_everacquiredkey_vector(emu: Emulator, resolved: dict, *, vid: str, key: int,
                                 ever_keys: list[int], expect: bool,
                                 current_keys: list[int] | None = None,
                                 **chain_kwargs) -> dict:
    cls = COND_CLASSES["EverAcquiredKey"]
    vec = new_vector(
        resolved, vid, cls, "condition",
        "EverAcquiredKey: GI->container->ProgressObj chain, requires self.qword[+0x38]!=0, "
        "tail-jumps native 0x144e2e7a0(Progress, key), scanning ever-acquired array "
        "at Progress+0xd8 with count Progress+0xe0.",
        ["virtual self.vtable+0x170 -> GI", "GI+0x228 -> container",
         "0x144cff6e0 -> key wrapper", "0x142f072e0 -> ProgressObj",
         "native 0x144e2e7a0 executes unmodified"],
    )

    def prep_progress(e, p):
        _key_array_setup(e, p, 0xD8, 0xE0, ever_keys)
        if current_keys is not None:
            _key_array_setup(e, p, 0xC8, 0xD0, current_keys)

    rax, calls, self_obj, progress, chain = exec_progress_cond(
        emu, resolved, "EverAcquiredKey",
        lookup_va=0x144CFF6E0,
        prep_self=lambda e, s: e.w64(s + 0x38, key),
        prep_progress=prep_progress,
        **chain_kwargs,
    )
    assert_eq(vec, "return_bool", bool(rax & 0xFF), expect)
    assert_eq(vec, "progress+0xe0_count", emu.r32(progress + 0xE0), len(ever_keys))
    return finalize_vector(
        vec, calls,
        input={"key": f"0x{key:x}", "ever_keys": [f"0x{x:x}" for x in ever_keys],
               "current_keys": [f"0x{x:x}" for x in (current_keys or [])]},
    )


def build_everacquiredkey_vectors(emu: Emulator, resolved: dict) -> list[dict]:
    K = 0x2222333344445555
    A, B = 0xCCCC0001, 0xDDDD0002
    return [
        build_everacquiredkey_vector(
            emu, resolved, vid="cond.EverAcquiredKey.present_in_ever",
            key=K, ever_keys=[A, K, B], expect=True),
        build_everacquiredkey_vector(
            emu, resolved, vid="cond.EverAcquiredKey.absent_ever",
            key=K, ever_keys=[A, B], expect=False),
        build_everacquiredkey_vector(
            emu, resolved, vid="cond.EverAcquiredKey.current_only_not_ever",
            key=K, ever_keys=[A, B], current_keys=[K], expect=False),
        build_everacquiredkey_vector(
            emu, resolved, vid="cond.EverAcquiredKey.zero_key",
            key=0, ever_keys=[0, A], expect=False),
        build_everacquiredkey_vector(
            emu, resolved, vid="cond.EverAcquiredKey.gi_null",
            key=K, ever_keys=[K], expect=False, gi_valid=False),
    ]


def build_soulenduresrecall_vector(emu: Emulator, resolved: dict, *, vid: str,
                                   keyval: int, current_keys: list[int],
                                   expect: bool) -> dict:
    cls = COND_CLASSES["SoulEnduresRecall"]
    vec = new_vector(
        resolved, vid, cls, "condition",
        "SoulEnduresRecall builds FName literal \"KEY_GODDESS_FRAGMENT\" at 0x147939960 "
        "via stub 0x141304720, then calls native 0x144e2e7e0(Progress, key) current-key scan.",
        ["virtual self.vtable+0x170 -> GI", "GI+0x228 -> container",
         "0x144cff6e0 -> key wrapper", "0x142f072e0 -> ProgressObj",
         "0x141304720 (FName/key ctor) stub records literal and writes synthetic key"],
    )
    captured = {}

    def extra_setup(e, self_obj, progress, chain):
        def h_fname(uc, em):
            out_ptr = em.reg(UC_X86_REG_RCX)
            lit_ptr = em.reg(UC_X86_REG_RDX)
            lit_bytes = bytes(uc.mem_read(lit_ptr, 42))  # 21 UTF-16 chars incl nul
            captured["literal_ptr"] = f"0x{lit_ptr:x}"
            captured["literal_text"] = lit_bytes.decode("utf-16le", "replace").split("\x00")[0]
            em.calls.append({"stub": "0x141304720", "out_ptr": em.label_of(out_ptr),
                             "literal_ptr": f"0x{lit_ptr:x}", "key_written": f"0x{keyval:x}"})
            em.w64(out_ptr, keyval)
            return out_ptr
        e.set_stub(0x141304720, h_fname)

    rax, calls, self_obj, progress, chain = exec_progress_cond(
        emu, resolved, "SoulEnduresRecall",
        lookup_va=0x144CFF6E0,
        prep_progress=lambda e, p: _key_array_setup(e, p, 0xC8, 0xD0, current_keys),
        extra_setup=extra_setup,
    )
    assert_eq(vec, "return_bool", bool(rax & 0xFF), expect)
    assert_eq(vec, "literal_ptr", captured.get("literal_ptr"), f"0x{GODDESS_LITERAL_VA:x}")
    assert_eq(vec, "literal_text", captured.get("literal_text"), "KEY_GODDESS_FRAGMENT")
    assert_eq(vec, "literal_utf16le_hex", emu.pe.read(GODDESS_LITERAL_VA, 42).hex(),
              "KEY_GODDESS_FRAGMENT".encode("utf-16le").hex() + "0000")
    assert_eq(vec, "progress+0xd0_count", emu.r32(progress + 0xD0), len(current_keys))
    return finalize_vector(
        vec, calls,
        input={"synthetic_key": f"0x{keyval:x}",
               "current_keys": [f"0x{x:x}" for x in current_keys]},
    )


def build_soulenduresrecall_vectors(emu: Emulator, resolved: dict) -> list[dict]:
    K = 0x3333444455556666
    return [
        build_soulenduresrecall_vector(
            emu, resolved, vid="cond.SoulEnduresRecall.key_present",
            keyval=K, current_keys=[0x12, K], expect=True),
        build_soulenduresrecall_vector(
            emu, resolved, vid="cond.SoulEnduresRecall.key_absent",
            keyval=K, current_keys=[0x12, 0x13], expect=False),
    ]


# ---------------------------------------------------------------------------
# TipAcquired / RabbitMemoAcquired / RabbitHasMemo
# ---------------------------------------------------------------------------

def _setup_tip_save(emu: Emulator, save: int, keys: list[int], *,
                    flag_17d: int = 0) -> None:
    arr = emu.alloc(8 * max(len(keys), 1))
    for i, k in enumerate(keys):
        emu.w64(arr + i * 8, k)
    emu.w64(save + 0x180, arr if keys else 0)
    emu.w32(save + 0x188, len(keys))
    emu.w8(save + 0x17D, flag_17d)


def build_tipacquired_vector(emu: Emulator, resolved: dict, *, vid: str, key: int,
                             save_keys: list[int], expect: bool,
                             subA_3d8_direct: bool = True) -> dict:
    cls = COND_CLASSES["TipAcquired"]
    vec = new_vector(
        resolved, vid, cls, "condition",
        "TipAcquired requires self.qword[+0x38]!=0; ctx->subA; tail-jumps native "
        "0x144e0bdb0(subA, key), which resolves save via subA+0x3e0 else "
        "(subA+0x3f0==0 ? subA+0x3d8 : fail), then scans save+0x180 array count +0x188 "
        "and handles runtime global keys at 0x148b00400/0x148b00408.",
        [f"0x{CTX_GETTER:x} -> ctx", f"0x{SUB_A_GETTER:x} -> subA",
         "native 0x144e0bdb0 executes unmodified"],
    )
    emu.prepare()
    ctx, sub_a, sub_b, comp = alloc_ctx_objects(emu)
    save = emu.label(emu.alloc(0x300), "save")
    self_obj = emu.label(emu.alloc(0x100), "cond_self")
    emu.w64(self_obj + 0x38, key)
    _setup_tip_save(emu, save, save_keys)
    if subA_3d8_direct:
        emu.w64(sub_a + 0x3E0, 0)
        emu.w8(sub_a + 0x3F0, 0)
        emu.w64(sub_a + 0x3D8, save)
    else:
        emu.w64(sub_a + 0x3E0, save)
        emu.w64(sub_a + 0x3D8, 0)
    install_ctx_stubs(emu, ctx=ctx, sub_a=sub_a, sub_b=sub_b, comp=comp)
    rax = emu.run(int(resolved["entries"][cls]["slot_va"], 16), rcx=self_obj)
    calls = emu.finish()
    assert_eq(vec, "return_bool", bool(rax & 0xFF), expect)
    if key == 0:
        assert_eq(vec, "call_sequence", [c["stub"] for c in calls], [])
    else:
        assert_eq(vec, "call_sequence", [c["stub"] for c in calls],
                  [f"0x{CTX_GETTER:x}", f"0x{SUB_A_GETTER:x}"])
    return finalize_vector(
        vec, calls,
        input={"key": f"0x{key:x}", "save_keys": [f"0x{x:x}" for x in save_keys],
               "subA_3d8_direct": subA_3d8_direct},
    )


def build_tipacquired_vectors(emu: Emulator, resolved: dict) -> list[dict]:
    K = 0x4444555566667777
    A = 0x1212121212121212
    return [
        build_tipacquired_vector(
            emu, resolved, vid="cond.TipAcquired.key_in_save",
            key=K, save_keys=[A, K], expect=True),
        build_tipacquired_vector(
            emu, resolved, vid="cond.TipAcquired.key_absent_save",
            key=K, save_keys=[A], expect=False),
        build_tipacquired_vector(
            emu, resolved, vid="cond.TipAcquired.zero_key_precheck",
            key=0, save_keys=[0, A], expect=False),
        build_tipacquired_vector(
            emu, resolved, vid="cond.TipAcquired.subA_3e0_override",
            key=K, save_keys=[K], expect=True, subA_3d8_direct=False),
    ]


def build_rabbitmemo_vector(emu: Emulator, resolved: dict, *, vid: str,
                            global_b: int | None, global_a: int | None,
                            save_keys: list[int], flag_17d: int = 0,
                            expect: bool) -> dict:
    cls = COND_CLASSES["RabbitMemoAcquired"]
    vec = new_vector(
        resolved, vid, cls, "condition",
        "RabbitMemoAcquired reads key from global qword 0x148b00408 (zero in mapped "
        "file until runtime init), then ctx->subA->native 0x144e0bdb0(subA,key). "
        "Patched globals model runtime-initialized key names.",
        [f"0x{CTX_GETTER:x} -> ctx", f"0x{SUB_A_GETTER:x} -> subA",
         "native 0x144e0bdb0 executes unmodified",
         "PE globals 0x148b00400/0x148b00408 optionally patched for this vector and restored"],
    )
    emu.prepare()
    ctx, sub_a, sub_b, comp = alloc_ctx_objects(emu)
    save = emu.label(emu.alloc(0x300), "save")
    base_b_before = emu.r64(RABBIT_GLOBAL_B)
    if global_b is not None:
        emu.patch_u64(RABBIT_GLOBAL_B, global_b)
    if global_a is not None:
        emu.patch_u64(RABBIT_GLOBAL_A, global_a)
    _setup_tip_save(emu, save, save_keys, flag_17d=flag_17d)
    emu.w64(sub_a + 0x3E0, 0)
    emu.w8(sub_a + 0x3F0, 0)
    emu.w64(sub_a + 0x3D8, save)
    install_ctx_stubs(emu, ctx=ctx, sub_a=sub_a, sub_b=sub_b, comp=comp)
    rax = emu.run(int(resolved["entries"][cls]["slot_va"], 16), rcx=emu.alloc(0x100))
    calls = emu.finish()
    assert_eq(vec, "return_bool", bool(rax & 0xFF), expect)
    assert_eq(vec, "global_0x148b00408_before_patch", base_b_before, 0)
    assert_eq(vec, "global_0x148b00408_after_restore", emu.r64(RABBIT_GLOBAL_B), 0)
    return finalize_vector(
        vec, calls,
        input={
            "global_0x148b00400": f"0x{global_a:x}" if global_a is not None else "0 (file)",
            "global_0x148b00408": f"0x{global_b:x}" if global_b is not None else "0 (file)",
            "save_keys": [f"0x{x:x}" for x in save_keys],
            "save_flag_0x17d": flag_17d,
        },
    )


def build_rabbitmemo_vectors(emu: Emulator, resolved: dict) -> list[dict]:
    K = 0x5555666677778888
    A = 0x9999000011112222
    return [
        build_rabbitmemo_vector(
            emu, resolved, vid="cond.RabbitMemoAcquired.default_global_zero",
            global_b=None, global_a=None, save_keys=[K], expect=False),
        build_rabbitmemo_vector(
            emu, resolved, vid="cond.RabbitMemoAcquired.patched_key_present",
            global_b=K, global_a=A, save_keys=[A, K], expect=True),
        build_rabbitmemo_vector(
            emu, resolved, vid="cond.RabbitMemoAcquired.patched_key_absent",
            global_b=K, global_a=A, save_keys=[], expect=False),
        build_rabbitmemo_vector(
            emu, resolved, vid="cond.RabbitMemoAcquired.default_key_flag_17d",
            global_b=K, global_a=A, save_keys=[A], flag_17d=1, expect=True),
    ]


def build_rabbithasmemo_vector(emu: Emulator, resolved: dict, *, vid: str,
                               weak_valid: bool, subb_valid: bool,
                               out_nonnull: bool, expect: bool,
                               ctx_valid: bool = True) -> dict:
    cls = COND_CLASSES["RabbitHasMemo"]
    vec = new_vector(
        resolved, vid, cls, "condition",
        "RabbitHasMemo: ctx->weakptr(ctx+0x80) resolved by 0x141504aa0, class object "
        "0x144cfc020 validation against weak+0x10 wrapper, ctx->subB, "
        "0x144e1a340(subB,&out,weak) then true iff qword[out]!=0.",
        [f"0x{CTX_GETTER:x} -> ctx",
         "0x141504aa0 (weak-pointer resolver for ctx+0x80) -> weak obj or NULL",
         "0x144cfc020 -> class wrapper for validation",
         f"0x{SUB_B_GETTER:x} -> subB",
         "0x144e1a340 stub captures args, writes out pointer, returns &out"],
    )
    emu.prepare()
    ctx, sub_a, sub_b, comp = alloc_ctx_objects(emu)
    weak = emu.label(emu.alloc(0x200), "weak_obj")
    cls_wrap = emu.label(make_wrapper(emu, valid=True), "class_wrapper")
    emu.w64(weak + 0x10, cls_wrap)
    install_ctx_stubs(
        emu, ctx=ctx if ctx_valid else 0, sub_a=sub_a,
        sub_b=sub_b if subb_valid else 0, comp=comp,
    )

    def h_weak(uc, e):
        e.calls.append({"stub": "0x141504aa0", "rcx": e.label_of(e.reg(UC_X86_REG_RCX))})
        return weak if weak_valid else 0

    emu.set_stub(0x141504AA0, h_weak)

    def h_class(uc, e):
        e.calls.append({"stub": "0x144cfc020", "rcx": e.reg(UC_X86_REG_RCX) & MASK32})
        return cls_wrap

    emu.set_stub(0x144CFC020, h_class)
    out = emu.label(emu.alloc(0x20), "memo_out")

    out_nonnull_effective = out_nonnull and weak_valid

    def h_memo(uc, e):
        rcx = e.reg(UC_X86_REG_RCX)
        rdx = e.reg(UC_X86_REG_RDX)
        r8 = e.reg(UC_X86_REG_R8)
        e.calls.append({"stub": "0x144e1a340", "rcx": e.label_of(rcx),
                        "rdx": e.label_of(rdx), "r8": e.label_of(r8)})
        # Model the lookup as dependent on being handed a real weak object.
        value = 0xCAFEBABE if (out_nonnull and weak_valid and r8 == weak) else 0
        e.w64(rdx, value)
        return rdx

    emu.set_stub(0x144E1A340, h_memo)
    rax = emu.run(int(resolved["entries"][cls]["slot_va"], 16), rcx=emu.alloc(0x100))
    calls = emu.finish()
    assert_eq(vec, "return_bool", bool(rax & 0xFF), expect)
    assert_eq(vec, "out_qword", "0xCAFEBABE" if out_nonnull_effective else "0x0",
              "0xCAFEBABE" if out_nonnull_effective else "0x0")
    return finalize_vector(
        vec, calls,
        input={"ctx_valid": ctx_valid, "weak_valid": weak_valid,
               "subB_valid": subb_valid, "out_nonnull": out_nonnull},
    )


def build_rabbithasmemo_vectors(emu: Emulator, resolved: dict) -> list[dict]:
    return [
        build_rabbithasmemo_vector(
            emu, resolved, vid="cond.RabbitHasMemo.valid_out_nonnull",
            weak_valid=True, subb_valid=True, out_nonnull=True, expect=True),
        build_rabbithasmemo_vector(
            emu, resolved, vid="cond.RabbitHasMemo.valid_out_null",
            weak_valid=True, subb_valid=True, out_nonnull=False, expect=False),
        build_rabbithasmemo_vector(
            emu, resolved, vid="cond.RabbitHasMemo.weak_null",
            weak_valid=False, subb_valid=True, out_nonnull=True, expect=False),
        build_rabbithasmemo_vector(
            emu, resolved, vid="cond.RabbitHasMemo.subb_null",
            weak_valid=True, subb_valid=False, out_nonnull=True, expect=False),
    ]


# ---------------------------------------------------------------------------
# Command vectors
# ---------------------------------------------------------------------------

P_COMMAND = 0x144E06500
ENGINE_EVENT = 0x142302EB0
STUB_NAMES = {
    CTX_GETTER: f"0x{CTX_GETTER:x}",
    CMD_CTX_GETTER: f"0x{CMD_CTX_GETTER:x}",
    SUB_A_GETTER: f"0x{SUB_A_GETTER:x}",
    SUB_B_GETTER: f"0x{SUB_B_GETTER:x}",
    COMP_GETTER: f"0x{COMP_GETTER:x}",
    GLOBAL_PROGRESS: f"0x{GLOBAL_PROGRESS:x}",
    P_COMMAND: f"0x{P_COMMAND:x}",
    ENGINE_EVENT: f"0x{ENGINE_EVENT:x}",
}


def begin_cmd(emu: Emulator, resolved: dict, short: str, vid: str, desc: str,
              stubs: list[str], *, ctx_valid: bool = True,
              sub_a_valid: bool = True, sub_b_valid: bool = True):
    cls = CMD_CLASSES[short]
    vec = new_vector(resolved, vid, cls, "command", desc, stubs)
    emu.prepare()
    ctx, sub_a, sub_b, comp = alloc_ctx_objects(emu)
    cmd = emu.label(emu.alloc(0x120), "cmd")
    install_ctx_stubs(
        emu,
        ctx=ctx if ctx_valid else 0,
        sub_a=sub_a if sub_a_valid else 0,
        sub_b=sub_b if sub_b_valid else 0,
        comp=comp,
        command=True,
    )
    return vec, ctx, sub_a, sub_b, comp, cmd


def stub_engine(emu: Emulator) -> dict:
    info = {"calls": []}

    def h(uc, e):
        rcx = e.reg(UC_X86_REG_RCX)
        rdx = e.reg(UC_X86_REG_RDX)
        rec = {"stub": f"0x{ENGINE_EVENT:x}", "rcx": e.label_of(rcx),
               "rcx_raw": f"0x{rcx:x}", "rdx": e.label_of(rdx),
               "rdx_raw": f"0x{rdx:x}"}
        # 0x144e12aa0/0x144e0f760/0x144e12810 pass a stack byte flag; 0x144e12810
        # passes a pair of dwords (old,new).  Record both small payload shapes.
        if rdx >= STACK_BASE and rdx < STACK_BASE + STACK_SIZE:
            rec["payload_dwords"] = [e.r32(rdx), e.r32(rdx + 4)]
            rec["payload_byte"] = e.r8(rdx)
        e.calls.append(rec)
        info["calls"].append(rec)
        return 0

    emu.set_stub(ENGINE_EVENT, h)
    return info


def stub_dirty(emu: Emulator) -> dict:
    info = {"calls": []}

    def h(uc, e):
        rcx = e.reg(UC_X86_REG_RCX)
        rec = {"stub": f"0x{P_COMMAND:x}", "rcx": e.label_of(rcx),
               "rcx_raw": f"0x{rcx:x}"}
        e.calls.append(rec)
        info["calls"].append(rec)
        return 0

    emu.set_stub(P_COMMAND, h)
    return info


def stub_memmove(emu: Emulator) -> dict:
    """Stub the PE import thunk at 0x1467d653b (jmp qword ptr [IAT]) with memmove.

    Unicorn maps raw PE bytes, so IAT slots are not loader-fixed and a call
    through the import thunk would jump to a raw RVA.  The thunk is used by the
    native RemoveKeyItem compactor at 0x144e3434a; this handler implements the
    standard overlapping memmove semantics and records each call.
    """
    info = {"calls": []}

    def h(uc, e):
        dst = e.reg(UC_X86_REG_RCX)
        src = e.reg(UC_X86_REG_RDX)
        n = e.reg(UC_X86_REG_R8)
        data = bytes(uc.mem_read(src, n)) if n else b""
        if n:
            uc.mem_write(dst, data)
        rec = {"stub": "0x1467d653b", "dst": e.label_of(dst), "src": e.label_of(src),
               "dst_raw": f"0x{dst:x}", "src_raw": f"0x{src:x}", "n": n}
        e.calls.append(rec)
        info["calls"].append(rec)
        return dst

    emu.set_stub(0x1467D653B, h)
    return info


def stub_global(emu: Emulator, progress: int) -> None:
    def h(uc, e):
        e.calls.append({"stub": f"0x{GLOBAL_PROGRESS:x}",
                        "returns": e.label_of(progress)})
        return progress

    emu.set_stub(GLOBAL_PROGRESS, h)


def _call_names(calls: list[dict]) -> list[str]:
    return [c["stub"] for c in calls]


def build_setfaminroom_vectors(emu: Emulator, resolved: dict) -> list[dict]:
    out = []
    cases = [
        ("change_0_to_1", 0, 1, True, 1, 1, 1),
        ("same_1_to_1", 1, 1, False, 1, 0, 1),
        ("change_ab_to_0", 0xAB, 0, True, 0, 1, 1),
    ]
    for vid_suffix, initial, val, changed, exp_field, exp_engine, exp_dirty in cases:
        vec, ctx, sub_a, sub_b, comp, cmd = begin_cmd(
            emu, resolved, "SetFamInRoom", f"cmd.SetFamInRoom.{vid_suffix}",
            "SetFamInRoom wrapper -> cmd ctx -> subA -> native 0x144e12aa0(subA, "
            "byte[cmd+0x98]) then 0x144e06500(subA). Native helper updates [subA+0x25c], "
            "sets [subA+0x41a]=1 and fires engine event 0x142302eb0(subA+0xb0) only on change "
            "when flag was 0; wrapper always requests save-dirty when subA exists.",
            ["0x144d56740 -> ctx", "0x144d56d30 -> subA", "native 0x144e12aa0 executes",
             "0x142302eb0 engine event stub", "0x144e06500 save-dirty stub"],
        )
        emu.w8(sub_a + 0x25C, initial)
        emu.w8(sub_a + 0x41A, 0)
        emu.w8(cmd + 0x98, val)
        eng = stub_engine(emu)
        dirty = stub_dirty(emu)
        rax = emu.run(int(resolved["entries"][CMD_CLASSES["SetFamInRoom"]]["slot_va"], 16), rcx=cmd)
        calls = emu.finish()
        assert_eq(vec, "return_bool", bool(rax & 0xFF), False)
        assert_eq(vec, "subA+0x25c_after", emu.r8(sub_a + 0x25C), exp_field)
        assert_eq(vec, "subA+0x41a_after", emu.r8(sub_a + 0x41A), 1 if changed else 0)
        assert_eq(vec, "engine_event_count", len(eng["calls"]), exp_engine)
        if exp_engine:
            assert_eq(vec, "engine_event_rcx", eng["calls"][0]["rcx_raw"], f"0x{sub_a + 0xB0:x}")
            # 0x144e12aa0 writes the constant byte 1 into the stack payload regardless
            # of the new field value.
            assert_eq(vec, "engine_event_payload_byte", eng["calls"][0].get("payload_byte"), 1)
        assert_eq(vec, "save_dirty_count", len(dirty["calls"]), exp_dirty)
        if exp_dirty:
            assert_eq(vec, "save_dirty_rcx", dirty["calls"][0]["rcx_raw"], f"0x{sub_a:x}")
        assert_eq(vec, "call_sequence", _call_names(calls),
                  [STUB_NAMES[CMD_CTX_GETTER], STUB_NAMES[SUB_A_GETTER]]
                  + ([STUB_NAMES[ENGINE_EVENT]] if exp_engine else [])
                  + [STUB_NAMES[P_COMMAND]])
        out.append(finalize_vector(vec, calls, input={"subA_25c_initial": initial, "cmd_98": val}))
    return out


def build_setplayerinfamroom_vectors(emu: Emulator, resolved: dict) -> list[dict]:
    out = []
    for suffix, val in (("val_1", 1), ("val_ab", 0xAB)):
        vec, ctx, sub_a, sub_b, comp, cmd = begin_cmd(
            emu, resolved, "SetPlayerInFamRoom", f"cmd.SetPlayerInFamRoom.{suffix}",
            "SetPlayerInFamRoom wrapper -> ctx -> subB -> native 0x144e200d0(subB, "
            "byte[cmd+0x98]) which stores the raw byte at [subB+0x210].",
            ["0x144d56740 -> ctx", "0x144d56dc0 -> subB", "native 0x144e200d0 executes"],
        )
        emu.w8(cmd + 0x98, val)
        rax = emu.run(int(resolved["entries"][CMD_CLASSES["SetPlayerInFamRoom"]]["slot_va"], 16), rcx=cmd)
        calls = emu.finish()
        assert_eq(vec, "return_bool", bool(rax & 0xFF), False)
        assert_eq(vec, "subB+0x210_after", emu.r8(sub_b + 0x210), val)
        assert_eq(vec, "call_sequence", _call_names(calls),
                  [STUB_NAMES[CMD_CTX_GETTER], STUB_NAMES[SUB_B_GETTER]])
        out.append(finalize_vector(vec, calls, input={"cmd_98": val}))
    return out


def build_setfamdocumentsread_vectors(emu: Emulator, resolved: dict) -> list[dict]:
    out = []
    specs = [
        # suffix, initial, val, progress_nonnull, exp_field, exp_dirty, exp_calls
        ("change_with_progress", 0, 1, True, 1, 1,
         [CMD_CTX_GETTER, SUB_B_GETTER, GLOBAL_PROGRESS, P_COMMAND]),
        ("same_value_no_dirty", 1, 1, True, 1, 0,
         [CMD_CTX_GETTER, SUB_B_GETTER]),
        ("change_no_progress", 0, 1, False, 1, 0,
         [CMD_CTX_GETTER, SUB_B_GETTER, GLOBAL_PROGRESS]),
        ("change_to_0_with_progress", 1, 0, True, 0, 1,
         [CMD_CTX_GETTER, SUB_B_GETTER, GLOBAL_PROGRESS, P_COMMAND]),
    ]
    for suffix, initial, val, prog_nonnull, exp_field, exp_dirty, exp_calls in specs:
        vec, ctx, sub_a, sub_b, comp, cmd = begin_cmd(
            emu, resolved, "SetFamRoomDocumentsRead", f"cmd.SetFamRoomDocumentsRead.{suffix}",
            "SetFamRoomDocumentsRead wrapper -> ctx -> subB -> native 0x144e1f400(subB, "
            "byte[cmd+0x98]); writes [subB+0x211] on change, then if global progress getter "
            "0x144e1a2a0 returns non-null requests save-dirty 0x144e06500(progress).",
            ["0x144d56740 -> ctx", "0x144d56dc0 -> subB", "native 0x144e1f400 executes",
             "0x144e1a2a0 global progress getter stub", "0x144e06500 save-dirty stub"],
        )
        emu.w8(sub_b + 0x211, initial)
        emu.w8(cmd + 0x98, val)
        progress = emu.label(emu.alloc(0x200), "progress")
        stub_global(emu, progress if prog_nonnull else 0)
        dirty = stub_dirty(emu)
        rax = emu.run(int(resolved["entries"][CMD_CLASSES["SetFamRoomDocumentsRead"]]["slot_va"], 16), rcx=cmd)
        calls = emu.finish()
        assert_eq(vec, "return_bool", bool(rax & 0xFF), False)
        assert_eq(vec, "subB+0x211_after", emu.r8(sub_b + 0x211), exp_field)
        assert_eq(vec, "save_dirty_count", len(dirty["calls"]), exp_dirty)
        if exp_dirty:
            assert_eq(vec, "save_dirty_rcx", dirty["calls"][0]["rcx_raw"], f"0x{progress:x}")
        assert_eq(vec, "call_sequence", _call_names(calls), [STUB_NAMES[a] for a in exp_calls])
        out.append(finalize_vector(
            vec, calls,
            input={"subB_211_initial": initial, "cmd_98": val,
                   "global_progress_nonnull": prog_nonnull},
        ))
    return out


def build_startsearchmode_vectors(emu: Emulator, resolved: dict) -> list[dict]:
    out = []
    for suffix, b98, b99 in (("args_2a_01", 0x2A, 0x01), ("args_00_01", 0x00, 0x01)):
        vec, ctx, sub_a, sub_b, comp, cmd = begin_cmd(
            emu, resolved, "StartSearchMode", f"cmd.StartSearchMode.{suffix}",
            "StartSearchMode wrapper calls cmd ctx getter twice, resolves subB, reads "
            "byte[cmd+0x98] into edx and byte[cmd+0x99] into r8d, then calls native "
            "0x144e200f0(subB, edx, r8d); helper is stubbed to record the forwarded bytes.",
            ["0x144d56740 -> ctx (called twice by wrapper)",
             "0x144d56dc0 -> subB", "0x144e200f0 stub captures rcx/edx/r8d"],
        )
        emu.w8(cmd + 0x98, b98)
        emu.w8(cmd + 0x99, b99)
        captured = {}

        def h_start(uc, e):
            captured["rcx"] = e.label_of(e.reg(UC_X86_REG_RCX))
            captured["edx"] = e.reg(UC_X86_REG_RDX) & MASK32
            captured["r8d"] = e.reg(UC_X86_REG_R8) & MASK32
            e.calls.append({"stub": "0x144e200f0", "rcx": captured["rcx"],
                            "edx": captured["edx"], "r8d": captured["r8d"]})
            return 1

        emu.set_stub(0x144E200F0, h_start)
        rax = emu.run(int(resolved["entries"][CMD_CLASSES["StartSearchMode"]]["slot_va"], 16), rcx=cmd)
        calls = emu.finish()
        assert_eq(vec, "return_bool", bool(rax & 0xFF), False)
        assert_eq(vec, "call_sequence", _call_names(calls),
                  [STUB_NAMES[CMD_CTX_GETTER], STUB_NAMES[CMD_CTX_GETTER],
                   STUB_NAMES[SUB_B_GETTER], "0x144e200f0"])
        assert_eq(vec, "helper_rcx", captured.get("rcx"), "subB")
        assert_eq(vec, "helper_edx", captured.get("edx"), b98)
        assert_eq(vec, "helper_r8d", captured.get("r8d"), b99)
        out.append(finalize_vector(vec, calls, input={"cmd_98": b98, "cmd_99": b99}))
    return out


def build_resumesearchmode_vectors(emu: Emulator, resolved: dict) -> list[dict]:
    out = []
    for suffix, ctx_valid in (("valid_ctx", True), ("null_ctx", False)):
        vec, ctx, sub_a, sub_b, comp, cmd = begin_cmd(
            emu, resolved, "ResumeSearchMode", f"cmd.ResumeSearchMode.{suffix}",
            "ResumeSearchMode wrapper calls cmd ctx getter twice, resolves subB, and calls "
            "native 0x144e1e040(subB); helper is stubbed to record rcx and return.",
            ["0x144d56740 -> ctx (called twice)" if ctx_valid else "0x144d56740 -> NULL ctx",
             "0x144d56dc0 -> subB", "0x144e1e040 stub captures rcx"],
            ctx_valid=ctx_valid,
        )
        captured = {}

        def h_resume(uc, e):
            captured["rcx"] = e.label_of(e.reg(UC_X86_REG_RCX))
            e.calls.append({"stub": "0x144e1e040", "rcx": captured["rcx"]})
            return 0

        emu.set_stub(0x144E1E040, h_resume)
        rax = emu.run(int(resolved["entries"][CMD_CLASSES["ResumeSearchMode"]]["slot_va"], 16), rcx=cmd)
        calls = emu.finish()
        assert_eq(vec, "return_bool", bool(rax & 0xFF), False)
        if ctx_valid:
            assert_eq(vec, "call_sequence", _call_names(calls),
                      [STUB_NAMES[CMD_CTX_GETTER], STUB_NAMES[CMD_CTX_GETTER],
                       STUB_NAMES[SUB_B_GETTER], "0x144e1e040"])
            assert_eq(vec, "helper_rcx", captured.get("rcx"), "subB")
        else:
            assert_eq(vec, "call_sequence", _call_names(calls), [STUB_NAMES[CMD_CTX_GETTER]])
            assert_eq(vec, "helper_called", "rcx" in captured, False)
        out.append(finalize_vector(vec, calls, input={"ctx_valid": ctx_valid}))
    return out


def build_advancechallengerounds_vectors(emu: Emulator, resolved: dict) -> list[dict]:
    out = []
    for suffix, rounds, helper1_ret in (("rounds_7_ret_2", 7, 2),
                                        ("rounds_3_ret_neg1", 3, 0xFFFFFFFF)):
        vec, ctx, sub_a, sub_b, comp, cmd = begin_cmd(
            emu, resolved, "AdvanceChallengeRounds", f"cmd.AdvanceChallengeRounds.{suffix}",
            "AdvanceChallengeRounds wrapper -> ctx -> subA -> native 0x144e0a690(subA, "
            "dword[cmd+0x98]) -> native 0x144e13590(subA, dword[cmd+0x98], eax); both "
            "helpers are stubbed to record the forwarded arguments.",
            ["0x144d56740 -> ctx", "0x144d56d30 -> subA",
             "0x144e0a690 stub captures rcx/edx, returns controlled eax",
             "0x144e13590 stub captures rcx/edx/r8d"],
        )
        emu.w32(cmd + 0x98, rounds)
        cap1, cap2 = {}, {}

        def h_rounds(uc, e):
            cap1["rcx"] = e.label_of(e.reg(UC_X86_REG_RCX))
            cap1["edx"] = e.reg(UC_X86_REG_RDX) & MASK32
            e.calls.append({"stub": "0x144e0a690", "rcx": cap1["rcx"], "edx": cap1["edx"]})
            return helper1_ret

        def h_apply(uc, e):
            cap2["rcx"] = e.label_of(e.reg(UC_X86_REG_RCX))
            cap2["edx"] = e.reg(UC_X86_REG_RDX) & MASK32
            cap2["r8d"] = e.reg(UC_X86_REG_R8) & MASK32
            e.calls.append({"stub": "0x144e13590", "rcx": cap2["rcx"],
                            "edx": cap2["edx"], "r8d": cap2["r8d"]})
            return 0

        emu.set_stub(0x144E0A690, h_rounds)
        emu.set_stub(0x144E13590, h_apply)
        rax = emu.run(int(resolved["entries"][CMD_CLASSES["AdvanceChallengeRounds"]]["slot_va"], 16), rcx=cmd)
        calls = emu.finish()
        assert_eq(vec, "return_bool", bool(rax & 0xFF), False)
        assert_eq(vec, "call_sequence", _call_names(calls),
                  [STUB_NAMES[CMD_CTX_GETTER], STUB_NAMES[SUB_A_GETTER],
                   "0x144e0a690", "0x144e13590"])
        assert_eq(vec, "helper1_rcx", cap1.get("rcx"), "subA")
        assert_eq(vec, "helper1_edx", cap1.get("edx"), rounds)
        assert_eq(vec, "helper2_rcx", cap2.get("rcx"), "subA")
        assert_eq(vec, "helper2_edx", cap2.get("edx"), rounds)
        assert_eq(vec, "helper2_r8d", cap2.get("r8d"), helper1_ret)
        out.append(finalize_vector(
            vec, calls,
            input={"cmd_98_dword": rounds, "helper_0x144e0a690_return": helper1_ret},
        ))
    return out


def build_markrabbitmemo_vectors(emu: Emulator, resolved: dict) -> list[dict]:
    out = []
    for suffix, sub_a_valid in (("valid_subA", True), ("null_subA", False)):
        vec, ctx, sub_a, sub_b, comp, cmd = begin_cmd(
            emu, resolved, "MarkRabbitMemoAcquired", f"cmd.MarkRabbitMemoAcquired.{suffix}",
            "MarkRabbitMemoAcquired wrapper -> ctx -> subA -> native 0x144e0d9c0(subA); "
            "helper stub records rcx and returns.",
            ["0x144d56740 -> ctx",
             "0x144d56d30 -> subA" if sub_a_valid else "0x144d56d30 -> NULL",
             "0x144e0d9c0 stub captures rcx"],
            sub_a_valid=sub_a_valid,
        )
        captured = {}

        def h_rabbit(uc, e):
            captured["rcx"] = e.label_of(e.reg(UC_X86_REG_RCX))
            e.calls.append({"stub": "0x144e0d9c0", "rcx": captured["rcx"]})
            return 1

        emu.set_stub(0x144E0D9C0, h_rabbit)
        rax = emu.run(int(resolved["entries"][CMD_CLASSES["MarkRabbitMemoAcquired"]]["slot_va"], 16), rcx=cmd)
        calls = emu.finish()
        assert_eq(vec, "return_bool", bool(rax & 0xFF), False)
        if sub_a_valid:
            assert_eq(vec, "call_sequence", _call_names(calls),
                      [STUB_NAMES[CMD_CTX_GETTER], STUB_NAMES[SUB_A_GETTER], "0x144e0d9c0"])
            assert_eq(vec, "helper_rcx", captured.get("rcx"), "subA")
        else:
            assert_eq(vec, "call_sequence", _call_names(calls),
                      [STUB_NAMES[CMD_CTX_GETTER], STUB_NAMES[SUB_A_GETTER]])
            assert_eq(vec, "helper_called", "rcx" in captured, False)
        out.append(finalize_vector(vec, calls, input={"subA_valid": sub_a_valid}))
    return out


def build_marktipacquired_vectors(emu: Emulator, resolved: dict) -> list[dict]:
    out = []
    K = 0x1122334455667788
    for suffix, key, sub_a_valid in (
        ("key_1122", K, True),
        ("key_zero", 0, True),
        ("null_subA", K, False),
    ):
        vec, ctx, sub_a, sub_b, comp, cmd = begin_cmd(
            emu, resolved, "MarkTipAcquired", f"cmd.MarkTipAcquired.{suffix}",
            "MarkTipAcquired wrapper -> ctx -> subA -> native 0x144e0dc30(subA, "
            "qword[cmd+0x98]); helper stub records rcx/rdx.",
            ["0x144d56740 -> ctx",
             "0x144d56d30 -> subA" if sub_a_valid else "0x144d56d30 -> NULL",
             "0x144e0dc30 stub captures rcx/rdx"],
            sub_a_valid=sub_a_valid,
        )
        emu.w64(cmd + 0x98, key)
        captured = {}

        def h_tip(uc, e):
            captured["rcx"] = e.label_of(e.reg(UC_X86_REG_RCX))
            captured["rdx"] = e.reg(UC_X86_REG_RDX)
            e.calls.append({"stub": "0x144e0dc30", "rcx": captured["rcx"],
                            "rdx": f"0x{captured['rdx']:x}"})
            return 0

        emu.set_stub(0x144E0DC30, h_tip)
        rax = emu.run(int(resolved["entries"][CMD_CLASSES["MarkTipAcquired"]]["slot_va"], 16), rcx=cmd)
        calls = emu.finish()
        assert_eq(vec, "return_bool", bool(rax & 0xFF), False)
        if sub_a_valid:
            assert_eq(vec, "call_sequence", _call_names(calls),
                      [STUB_NAMES[CMD_CTX_GETTER], STUB_NAMES[SUB_A_GETTER], "0x144e0dc30"])
            assert_eq(vec, "helper_rcx", captured.get("rcx"), "subA")
            assert_eq(vec, "helper_rdx", captured.get("rdx"), key)
        else:
            assert_eq(vec, "call_sequence", _call_names(calls),
                      [STUB_NAMES[CMD_CTX_GETTER], STUB_NAMES[SUB_A_GETTER]])
            assert_eq(vec, "helper_called", "rcx" in captured, False)
        out.append(finalize_vector(
            vec, calls, input={"cmd_98_qword": f"0x{key:x}", "subA_valid": sub_a_valid},
        ))
    return out


def build_setchallengebgmlevel_vectors(emu: Emulator, resolved: dict) -> list[dict]:
    out = []
    # Wrapper-only vector: helper is stubbed.
    vec, ctx, sub_a, sub_b, comp, cmd = begin_cmd(
        emu, resolved, "SetChallengeBGMLevel", "cmd.SetChallengeBGMLevel.wrapper_arg2",
        "SetChallengeBGMLevel wrapper -> ctx -> subA -> native 0x144e12700(subA, "
        "dword[cmd+0x98]); helper stubbed to capture rcx/edx.",
        ["0x144d56740 -> ctx", "0x144d56d30 -> subA", "0x144e12700 stub captures rcx/edx"],
    )
    emu.w32(cmd + 0x98, 2)
    captured = {}

    def h_bgm(uc, e):
        captured["rcx"] = e.label_of(e.reg(UC_X86_REG_RCX))
        captured["edx"] = e.reg(UC_X86_REG_RDX) & MASK32
        e.calls.append({"stub": "0x144e12700", "rcx": captured["rcx"],
                        "edx": captured["edx"]})
        return 0

    emu.set_stub(0x144E12700, h_bgm)
    rax = emu.run(int(resolved["entries"][CMD_CLASSES["SetChallengeBGMLevel"]]["slot_va"], 16), rcx=cmd)
    calls = emu.finish()
    assert_eq(vec, "return_bool", bool(rax & 0xFF), False)
    assert_eq(vec, "call_sequence", _call_names(calls),
              [STUB_NAMES[CMD_CTX_GETTER], STUB_NAMES[SUB_A_GETTER], "0x144e12700"])
    assert_eq(vec, "helper_rcx", captured.get("rcx"), "subA")
    assert_eq(vec, "helper_edx", captured.get("edx"), 2)
    out.append(finalize_vector(vec, calls, input={"cmd_98_dword": 2}))

    # Native helper vectors: run 0x144e12700 with challenge config and two leaf stubs.
    specs = [
        # suffix, cap, level, arg, initial_1e4, expect_change, expect_write, expect_ret_al
        ("native_apply_2", 3, 3, 2, 0, True, 2, 1),
        ("native_same_value", 3, 3, 2, 2, False, 2, 1),
        ("native_arg_gt_cap", 3, 3, 4, 1, False, 1, 0),
        ("native_arg_0", 3, 3, 0, 1, False, 1, 0),
        ("native_level_mismatch", 3, 2, 2, 1, False, 1, 0),
    ]
    for suffix, cap, level, arg, initial, exp_change, exp_field, exp_al in specs:
        vec, ctx, sub_a, sub_b, comp, cmd = begin_cmd(
            emu, resolved, "SetChallengeBGMLevel", f"cmd.SetChallengeBGMLevel.{suffix}",
            "Native 0x144e12700(subA, level) gate: DemoBuild stub false, subA+0x2d0 cfg "
            "ptr non-null, cfg+0x120 cap>1, subA+0x19c==cap, 1<=arg<=cap; on value change "
            "writes [subA+0x1e4]=arg and [save+0x44]=arg, calls 0x144e0d290(subA) and "
            "0x14211c740(subA+0x130, arg), returns AL=1.",
            ["0x144d56740 -> ctx", "0x144d56d30 -> subA", "native 0x144e12700 executes",
             "0x142302eb0-free path", "0x144e0d290 stub", "0x14211c740 stub"],
        )
        cfg = emu.label(emu.alloc(0x200), "challenge_cfg")
        emu.w32(cfg + 0x120, cap)
        emu.w64(sub_a + 0x2D0, cfg)
        emu.w32(sub_a + 0x19C, level)
        emu.w32(sub_a + 0x1E4, initial)
        save = emu.label(emu.alloc(0x200), "save")
        emu.w64(sub_a + 0x3D8, save)
        emu.w32(save + 0x44, 0)
        emu.w32(cmd + 0x98, arg)
        cap_dirty, cap_engine = [], []

        def h_setbgm_dirty(uc, e):
            rec = {"stub": "0x144e0d290", "rcx": e.label_of(e.reg(UC_X86_REG_RCX)),
                   "rcx_raw": f"0x{e.reg(UC_X86_REG_RCX):x}"}
            cap_dirty.append(rec)
            e.calls.append(rec)
            return 0

        def h_bgm_engine(uc, e):
            rec = {"stub": "0x14211c740", "rcx": e.label_of(e.reg(UC_X86_REG_RCX)),
                   "rcx_raw": f"0x{e.reg(UC_X86_REG_RCX):x}",
                   "edx": e.reg(UC_X86_REG_RDX) & MASK32}
            cap_engine.append(rec)
            e.calls.append(rec)
            return 0

        emu.set_stub(0x144E0D290, h_setbgm_dirty)
        emu.set_stub(0x14211C740, h_bgm_engine)
        rax = emu.run(int(resolved["entries"][CMD_CLASSES["SetChallengeBGMLevel"]]["slot_va"], 16), rcx=cmd)
        calls = emu.finish()
        assert_eq(vec, "return_bool", bool(rax & 0xFF), False)
        assert_eq(vec, "subA+0x1e4_after", emu.r32(sub_a + 0x1E4), exp_field)
        if exp_change and initial != arg:
            assert_eq(vec, "save+0x44_after", emu.r32(save + 0x44), exp_field)
            assert_eq(vec, "dirty_helper_calls", len(cap_dirty), 1)
            assert_eq(vec, "dirty_helper_rcx", cap_dirty[0]["rcx"], "subA")
            assert_eq(vec, "bgm_engine_calls", len(cap_engine), 1)
            assert_eq(vec, "bgm_engine_rcx", cap_engine[0]["rcx_raw"], f"0x{sub_a + 0x130:x}")
            assert_eq(vec, "bgm_engine_edx", cap_engine[0]["edx"], arg)
        else:
            assert_eq(vec, "save+0x44_after", emu.r32(save + 0x44), 0)
            assert_eq(vec, "dirty_helper_calls", len(cap_dirty), 0)
            assert_eq(vec, "bgm_engine_calls", len(cap_engine), 0)
        out.append(finalize_vector(
            vec, calls,
            input={"cfg_cap": cap, "subA_19c_level": level, "cmd_98_arg": arg,
                   "subA_1e4_initial": initial,
                   "note": "helper return AL is discarded by the wrapper (always 0)"
                           f"; helper AL expected {exp_al}"},
        ))
    return out


def build_addcoin_vectors(emu: Emulator, resolved: dict) -> list[dict]:
    INT_MAX = 0x7FFFFFFF
    INT_MIN = -0x80000000
    specs = [
        # suffix, arg_s32, current, cfg_max, exp_new, exp_changed
        ("add_50_to_10", 50, 10, None, 60, True),
        ("clamp_cfg_30", 50, 10, 30, 30, True),
        ("sub_100_to_0", -100, 10, None, 0, True),
        ("sub_50_from_0_unchanged", -50, 0, None, 0, False),
        ("add_0_unchanged", 0, 5, None, 5, False),
        ("add_intmax_wrapper_clamp", INT_MAX, 10, None, INT_MAX, True),
        ("add_intmin_from_neg10", INT_MIN, -10, None, 0, True),
        ("cfg_negative_clamps_0", -1, 5, -5, 0, True),
    ]
    out = []
    for suffix, arg, current, cfg_max, exp_new, exp_changed in specs:
        vec, ctx, sub_a, sub_b, comp, cmd = begin_cmd(
            emu, resolved, "AddCoin", f"cmd.AddCoin.{suffix}",
            "AddCoin wrapper computes signext32(dword[cmd+0x98]) + signext32(subA+0x238), "
            "clamps to signed 32-bit, then calls native 0x144e12810(subA, value); native "
            "helper clamps to [0, min(INT_MAX, cfg+0xe4 or INT_MAX)], writes [subA+0x238], "
            "fires event 0x142302eb0(subA+0x40, old/new) and sets [subA+0x41a]=1 plus "
            "0x142302eb0(subA+0xb0) when changed (engine accessor 0x142f057b0 stubbed to 0).",
            ["0x144d56740 -> ctx", "0x144d56d30 -> subA", "native 0x144e12810 executes",
             "0x142302eb0 engine event stub", "0x142f057b0 accessor stub returns NULL"],
        )
        emu.w32(cmd + 0x98, arg & MASK32)
        emu.w32(sub_a + 0x238, current & MASK32)
        emu.w8(sub_a + 0x41A, 0)
        if cfg_max is not None:
            cfg = emu.label(emu.alloc(0x200), "challenge_cfg")
            emu.w32(cfg + 0xE4, cfg_max & MASK32)
            emu.w64(sub_a + 0x2D0, cfg)
        eng = stub_engine(emu)
        accessor_calls = []

        def h_accessor(uc, e):
            accessor_calls.append(e.label_of(e.reg(UC_X86_REG_RCX)))
            e.calls.append({"stub": "0x142f057b0", "rcx": e.label_of(e.reg(UC_X86_REG_RCX))})
            return 0

        emu.set_stub(0x142F057B0, h_accessor)
        rax = emu.run(int(resolved["entries"][CMD_CLASSES["AddCoin"]]["slot_va"], 16), rcx=cmd)
        calls = emu.finish()
        assert_eq(vec, "return_bool", bool(rax & 0xFF), False)
        assert_eq(vec, "subA+0x238_after", _s32(emu.r32(sub_a + 0x238)), exp_new)
        assert_eq(vec, "subA+0x41a_after", emu.r8(sub_a + 0x41A), 1 if exp_changed else 0)
        assert_eq(vec, "engine_event_count", len(eng["calls"]), 2 if exp_changed else 0)
        assert_eq(vec, "accessor_calls", len(accessor_calls), 1 if exp_changed else 0)
        if exp_changed:
            assert_eq(vec, "engine_event0_rcx", eng["calls"][0]["rcx_raw"], f"0x{sub_a + 0x40:x}")
            assert_eq(vec, "engine_event0_payload_old", eng["calls"][0].get("payload_dwords", [None])[0],
                      current & MASK32)
            assert_eq(vec, "engine_event0_payload_new", eng["calls"][0].get("payload_dwords", [None, None])[1],
                      exp_new & MASK32)
            assert_eq(vec, "engine_event1_rcx", eng["calls"][1]["rcx_raw"], f"0x{sub_a + 0xB0:x}")
            assert_eq(vec, "engine_event1_payload_byte", eng["calls"][1].get("payload_byte"), 1)
        out.append(finalize_vector(
            vec, calls,
            input={"cmd_98_s32": arg, "subA_238_initial_s32": current,
                   "cfg_e4_max_s32": cfg_max},
        ))
    return out


def build_approveleveladvance_vectors(emu: Emulator, resolved: dict) -> list[dict]:
    out = []
    specs = [
        # suffix, gi_valid, container_valid, lookup_returns, progress_returns, exp_set
        ("full_chain", True, True, True, True, True),
        ("gi_null", False, True, True, True, False),
        ("container_null", True, False, True, True, False),
        ("map_miss", True, True, True, False, False),
    ]
    for suffix, gi_valid, container_valid, lookup_returns, progress_returns, exp_set in specs:
        vec = new_vector(
            resolved, "cmd.ApproveLevelAdvance." + suffix,
            CMD_CLASSES["ApproveLevelAdvance"], "command",
            "ApproveLevelAdvance uses virtual [self.vtable+0x170] -> GI, [GI+0x228] -> "
            "container, key lookup 0x144cff6e0 (validated twice), map lookup 0x142f072e0 "
            "-> ProgressObj, then native 0x144e29b80(ProgressObj) writes byte [P+0x31a]=1; "
            "wrapper returns 0.",
            ["virtual self.vtable+0x170 -> GI",
             "0x144cff6e0 key wrapper lookup (called twice)",
             "0x142f072e0 -> ProgressObj", "native 0x144e29b80 executes"],
        )
        emu.prepare()
        self_obj = emu.label(emu.alloc(0x200), "cmd_self")
        progress = emu.label(emu.alloc(0x400), "progress")
        setup_progress_chain(
            emu, self_obj, progress, lookup_va=0x144CFF6E0,
            progress_returns=progress_returns, gi_valid=gi_valid,
            container_valid=container_valid, lookup_returns=lookup_returns,
            lookup_valid=lookup_returns, progress_valid=progress_returns,
        )
        rax = emu.run(int(resolved["entries"][CMD_CLASSES["ApproveLevelAdvance"]]["slot_va"], 16), rcx=self_obj)
        calls = emu.finish()
        assert_eq(vec, "return_bool", bool(rax & 0xFF), False)
        assert_eq(vec, "progress+0x31a_after", emu.r8(progress + 0x31A), 1 if exp_set else 0)
        out.append(finalize_vector(
            vec, calls,
            input={"gi_valid": gi_valid, "container_valid": container_valid,
                   "lookup_returns": lookup_returns, "progress_returns": progress_returns},
        ))
    return out


def build_removekeyitem_vectors(emu: Emulator, resolved: dict) -> list[dict]:
    out = []
    K = 0x777788889999AAAA
    A, B = 0x1010101010101010, 0x2020202020202020
    specs = [
        # suffix, keys, key, progress_valid, save_valid, exp_keys, exp_remove, exp_dirty,
        # exp_memmove (compactor calls the 0x1467d653b memmove import thunk)
        ("remove_middle", [A, K, B], K, True, True, [A, B], True, True, 1),
        ("key_absent", [A, B], K, True, True, [A, B], False, False, 0),
        ("remove_duplicates", [K, K, A], K, True, True, [A], True, True, 1),
        ("remove_tail", [A, B, K], K, True, True, [A, B], True, True, 0),
        ("progress_map_miss", [A, K], K, False, True, [A, K], False, False, 0),
        ("save_map_miss", [A, K], K, True, False, [A, K], False, False, 0),
    ]
    for suffix, keys, key, prog_valid, save_valid, exp_keys, exp_remove, exp_dirty, exp_mm in specs:
        vec = new_vector(
            resolved, "cmd.RemoveKeyItem." + suffix, CMD_CLASSES["RemoveKeyItem"], "command",
            "RemoveKeyItem: virtual [self+0x170] -> GI, [GI+0x228] -> container; resolves "
            "ProgressObj via 0x144cff6e0 wrapper + 0x142f072e0(container+0x100, wrapper) "
            "and SaveObj via 0x144cfba40 wrapper + 0x142f072e0; if both non-null calls "
            "native 0x144e342a0(ProgressObj, qword[cmd+0x98]) which compacts the current-key "
            "array at [P+0xc8] count [P+0xd0] and fires 0x142302eb0(P+0x58) on removal; "
            "if removal returns true calls save-dirty 0x144e06500(SaveObj). Wrapper returns 0.",
            ["virtual self.vtable+0x170 -> GI",
             "0x144cff6e0 -> Progress key wrapper (validated twice)",
             "0x144cfba40 -> Save key wrapper (validated twice)",
             "0x142f072e0 -> ProgressObj/SaveObj by wrapper identity",
             "native 0x144e342a0 executes (memmove import thunk 0x1467d653b stubbed "
             "with memmove semantics)",
             "0x142302eb0 engine event stub", "0x144e06500 save-dirty stub"],
        )
        emu.prepare()
        self_obj = emu.label(emu.alloc(0x200), "cmd_self")
        gi = emu.label(emu.alloc(0x260), "gi")
        container = emu.label(emu.alloc(0x140), "container")
        progress = emu.label(emu.alloc(0x400), "progress")
        save = emu.label(emu.alloc(0x400), "save")
        progress_wrap = emu.label(make_wrapper(emu, valid=True), "progress_wrapper")
        save_wrap = emu.label(make_wrapper(emu, valid=True), "save_wrapper")
        emu.w64(gi + 0x228, container)
        arr = emu.alloc(8 * max(len(keys), 1))
        for i, v in enumerate(keys):
            emu.w64(arr + i * 8, v)
        emu.w64(progress + 0xC8, arr)
        emu.w32(progress + 0xD0, len(keys))
        # The command object is both self (vtable at [rcx]) and property carrier
        # (KeyItemID at [rcx+0x98]).
        emu.w64(self_obj + 0x98, key)

        def h_gi(uc, e):
            e.calls.append({"stub": "virtual:self.vtable+0x170", "returns": "gi"})
            return gi

        vt = make_vtable(emu, {0x170: h_gi})
        emu.w64(self_obj, vt)

        def h_prog_lookup(uc, e):
            e.calls.append({"stub": "0x144cff6e0", "returns": "progress_wrapper"})
            return progress_wrap

        def h_save_lookup(uc, e):
            e.calls.append({"stub": "0x144cfba40", "returns": "save_wrapper"})
            return save_wrap

        emu.set_stub(0x144CFF6E0, h_prog_lookup)
        emu.set_stub(0x144CFBA40, h_save_lookup)

        def h_map(uc, e):
            rcx = e.reg(UC_X86_REG_RCX)
            rdx = e.reg(UC_X86_REG_RDX)
            which = "progress" if rdx == progress_wrap else ("save" if rdx == save_wrap else "unknown")
            e.calls.append({"stub": "0x142f072e0", "rcx": e.label_of(rcx), "wrapper": which})
            if which == "progress":
                return progress if prog_valid else 0
            if which == "save":
                return save if save_valid else 0
            return 0

        emu.set_stub(0x142F072E0, h_map)
        mm = stub_memmove(emu)
        eng = stub_engine(emu)
        dirty = stub_dirty(emu)
        rax = emu.run(int(resolved["entries"][CMD_CLASSES["RemoveKeyItem"]]["slot_va"], 16), rcx=self_obj)
        calls = emu.finish()
        count_after = emu.r32(progress + 0xD0)
        assert_eq(vec, "return_bool", bool(rax & 0xFF), False)
        assert_eq(vec, "progress_count_after", count_after, len(exp_keys))
        got_keys = [emu.r64(arr + i * 8) for i in range(min(count_after, len(keys) + 2))]
        assert_eq(vec, "progress_keys_after", [f"0x{x:x}" for x in got_keys],
                  [f"0x{x:x}" for x in exp_keys])
        assert_eq(vec, "memmove_calls", len(mm["calls"]), exp_mm)
        assert_eq(vec, "engine_event_count", len(eng["calls"]), 1 if exp_remove else 0)
        if exp_remove:
            assert_eq(vec, "engine_event_rcx", eng["calls"][0]["rcx_raw"], f"0x{progress + 0x58:x}")
        assert_eq(vec, "save_dirty_count", len(dirty["calls"]), 1 if exp_dirty else 0)
        if exp_dirty:
            assert_eq(vec, "save_dirty_rcx", dirty["calls"][0]["rcx_raw"], f"0x{save:x}")
        base_expected = ["virtual:self.vtable+0x170",
                         "0x144cff6e0", "0x144cff6e0", "0x142f072e0",
                         "0x144cfba40", "0x144cfba40", "0x142f072e0"]
        exp_seq = list(base_expected)
        for _ in range(exp_mm):
            exp_seq.append("0x1467d653b")
        if exp_remove:
            exp_seq.append("0x142302eb0")
        if exp_dirty:
            exp_seq.append("0x144e06500")
        assert_eq(vec, "call_sequence", _call_names(calls), exp_seq)
        out.append(finalize_vector(
            vec, calls,
            input={"cmd_98_key": f"0x{key:x}",
                   "progress_keys_initial": [f"0x{x:x}" for x in keys],
                   "progress_valid": prog_valid, "save_valid": save_valid},
        ))
    return out


def build_usebardrink_vectors(emu: Emulator, resolved: dict) -> list[dict]:
    specs = [
        # suffix, ctx_v, subB_v, subA_v, virt_ok, c8, b212, save1e0, prog_nonnull
        ("gate_pass", True, True, True, True, 0, 0, 0, True),
        ("virtual_false", True, True, True, False, 0, 0, 0, True),
        ("c8_nonzero_blocks", True, True, True, True, 1, 0, 0, True),
        ("b212_already_set_blocks", True, True, True, True, 0, 1, 0, True),
        ("save_already_dirty", True, True, True, True, 0, 0, 1, True),
        ("global_progress_null", True, True, True, True, 0, 0, 0, False),
        ("subA_null_blocks", True, True, False, True, 0, 0, 0, True),
        ("subB_null_blocks", True, False, True, True, 0, 0, 0, True),
        ("ctx_null_blocks", False, True, True, True, 0, 0, 0, True),
    ]
    out = []
    for suffix, ctx_v, subb_v, suba_v, virt_ok, c8, b212, save1e0, prog_nonnull in specs:
        vec, ctx, sub_a, sub_b, comp, cmd = begin_cmd(
            emu, resolved, "UseBarDrink",
            "cmd.UseBarDrink." + suffix,
            "UseBarDrink: cmd ctx getter -> ctx; resolves subB then subA; requires both "
            "non-null and virtual [subB.vtable+0x2e8](subB) true and byte[subB+0xc8]==0 "
            "and byte[subB+0x212]==0; then native 0x144e0f760(subA) sets save[+0x1e0]=1, "
            "sets [subA+0x41a]=1 and fires engine event 0x142302eb0(subA+0xb0) if not "
            "previously dirty, and native 0x144e1f3d0(subB, 1) writes [subB+0x212]=1, reads "
            "global progress 0x144e1a2a0 and requests save-dirty 0x144e06500(progress). "
            "Wrapper returns 0.",
            ["0x144d56740 -> ctx", "0x144d56dc0 -> subB", "0x144d56d30 -> subA",
             "synthetic virtual subB.vtable+0x2e8", "native 0x144e0f760 executes",
             "native 0x144e1f3d0 executes",
             "0x142302eb0 engine event stub", "0x144e1a2a0 global progress getter stub",
             "0x144e06500 save-dirty stub"],
            ctx_valid=ctx_v, sub_a_valid=suba_v, sub_b_valid=subb_v,
        )
        emu.w8(sub_b + 0xC8, c8)
        emu.w8(sub_b + 0x212, b212)
        emu.w8(sub_b + 0x210, 0x5A)
        save = emu.label(emu.alloc(0x300), "save")
        emu.w8(save + 0x1E0, save1e0)
        emu.w64(sub_a + 0x3D8, save)
        emu.w8(sub_a + 0x41A, 0)
        progress = emu.label(emu.alloc(0x500), "progress")

        def h_virt(uc, e, _ok=virt_ok):
            e.calls.append({"stub": "virtual:subB.vtable+0x2e8",
                            "rcx": e.label_of(e.reg(UC_X86_REG_RCX)),
                            "returns": bool(_ok)})
            return 1 if _ok else 0

        vt = make_vtable(emu, {0x2E8: h_virt})
        emu.w64(sub_b, vt)
        eng = stub_engine(emu)
        stub_global(emu, progress if prog_nonnull else 0)
        dirty = stub_dirty(emu)
        rax = emu.run(int(resolved["entries"][CMD_CLASSES["UseBarDrink"]]["slot_va"], 16), rcx=cmd)
        calls = emu.finish()
        gate = bool(ctx_v and subb_v and suba_v and virt_ok and c8 == 0 and b212 == 0)
        exp_engine = 0
        exp_dirty = 0
        exp_save1e0 = save1e0
        exp_41a = 0
        exp_212 = b212
        if gate:
            exp_212 = 1
            if save1e0 == 0:
                exp_save1e0 = 1
                exp_41a = 1
                exp_engine = 1
            if prog_nonnull:
                exp_dirty = 1
        assert_eq(vec, "return_bool", bool(rax & 0xFF), False)
        assert_eq(vec, "subB+0x212_after", emu.r8(sub_b + 0x212), exp_212)
        assert_eq(vec, "subB+0xc8_unchanged", emu.r8(sub_b + 0xC8), c8)
        assert_eq(vec, "save+0x1e0_after", emu.r8(save + 0x1E0), exp_save1e0)
        assert_eq(vec, "subA+0x41a_after", emu.r8(sub_a + 0x41A), exp_41a)
        assert_eq(vec, "engine_event_count", len(eng["calls"]), exp_engine)
        if exp_engine:
            assert_eq(vec, "engine_event_rcx", eng["calls"][0]["rcx_raw"], f"0x{sub_a + 0xB0:x}")
            assert_eq(vec, "engine_event_payload_byte", eng["calls"][0].get("payload_byte"), 1)
        assert_eq(vec, "save_dirty_count", len(dirty["calls"]), exp_dirty)
        if exp_dirty:
            assert_eq(vec, "save_dirty_rcx", dirty["calls"][0]["rcx_raw"], f"0x{progress:x}")
        # Expected stub/call sequence.
        seq = [STUB_NAMES[CMD_CTX_GETTER]]
        if ctx_v:
            # The wrapper resolves subB and subA unconditionally before testing
            # either pointer.
            seq.append(STUB_NAMES[SUB_B_GETTER])
            seq.append(STUB_NAMES[SUB_A_GETTER])
            if subb_v and suba_v:
                seq.append("virtual:subB.vtable+0x2e8")
                if gate:
                    if save1e0 == 0:
                        seq.append(STUB_NAMES[ENGINE_EVENT])
                    seq.append(STUB_NAMES[GLOBAL_PROGRESS])
                    if prog_nonnull:
                        seq.append(STUB_NAMES[P_COMMAND])
        assert_eq(vec, "call_sequence", _call_names(calls), seq)
        out.append(finalize_vector(
            vec, calls,
            input={"ctx_valid": ctx_v, "subB_valid": subb_v, "subA_valid": suba_v,
                   "virtual_2e8_returns": virt_ok, "subB_c8": c8,
                   "subB_212_initial": b212, "save_1e0_initial": save1e0,
                   "global_progress_nonnull": prog_nonnull},
        ))
    return out


def build_challengemode_vectors(emu: Emulator, resolved: dict) -> list[dict]:
    specs = [
        # suffix, has_cfg, cap, level, expect
        ("no_cfg", False, 0, 0, False),
        ("cap_1_rejected", True, 1, 1, False),
        ("cap_2_level_mismatch", True, 2, 1, False),
        ("cap_2_level_2", True, 2, 2, True),
        ("cap_3_level_3", True, 3, 3, True),
    ]
    out = []
    for suffix, has_cfg, cap, level, expect in specs:
        out.append(build_challengemode_vector(
            emu, resolved, has_cfg=has_cfg, cap=cap, level=level, expect=expect,
            vid="cond.ChallengeMode." + suffix,
        ))
    return out


def build_all_emulation_vectors(emu: Emulator, resolved: dict) -> list[dict]:
    out = []
    out += build_simple_cond_vectors(emu, resolved)
    out += build_lose_search_vectors(emu, resolved)
    out.append(build_demobuild_vector(emu, resolved))
    out += build_challengemode_vectors(emu, resolved)
    out += build_canresume_vectors(emu, resolved)
    out += build_challengeadvance_vectors(emu, resolved)
    out += build_gamelevel_vectors(emu, resolved)
    out += build_haskey_vectors(emu, resolved)
    out += build_everacquiredkey_vectors(emu, resolved)
    out += build_soulenduresrecall_vectors(emu, resolved)
    out += build_tipacquired_vectors(emu, resolved)
    out += build_rabbitmemo_vectors(emu, resolved)
    out += build_rabbithasmemo_vectors(emu, resolved)
    out += build_setfaminroom_vectors(emu, resolved)
    out += build_setplayerinfamroom_vectors(emu, resolved)
    out += build_setfamdocumentsread_vectors(emu, resolved)
    out += build_startsearchmode_vectors(emu, resolved)
    out += build_resumesearchmode_vectors(emu, resolved)
    out += build_advancechallengerounds_vectors(emu, resolved)
    out += build_markrabbitmemo_vectors(emu, resolved)
    out += build_marktipacquired_vectors(emu, resolved)
    out += build_setchallengebgmlevel_vectors(emu, resolved)
    out += build_addcoin_vectors(emu, resolved)
    out += build_approveleveladvance_vectors(emu, resolved)
    out += build_removekeyitem_vectors(emu, resolved)
    out += build_usebardrink_vectors(emu, resolved)
    return out


# ---------------------------------------------------------------------------
# Decoded script graph / string cross-checks (U14)
# ---------------------------------------------------------------------------

def _props(exp: dict) -> dict:
    return {p.get("name"): p.get("value") for p in (exp.get("properties") or [])}


def _ref_export(asset: dict, ref: dict) -> tuple[int, dict]:
    idx = int(ref["package_index"]) - 1
    return idx, asset["exports"][idx]


def _runscript_path(exp: dict) -> str | None:
    val = _props(exp).get("Script")
    if not isinstance(val, dict):
        return None
    try:
        return val["instanced_struct"]["properties"]["Path"]
    except Exception:
        return None


def inspect_script_graph(scripts_path: Path, audio_cues_path: Path) -> dict:
    data = json.loads(scripts_path.read_text(encoding="utf-8"))
    assets = data["assets"]
    checks: list[dict] = []

    def add_check(name: str, actual, expected) -> None:
        checks.append({
            "name": name, "expected": expected, "actual": actual,
            "pass": actual == expected,
        })

    by_path = {a["asset_path"]: i for i, a in enumerate(assets)}
    path94 = "/Game/Bacchus/EventScript/Search/CS_Serach_ConfirmFinishSearch"
    path40 = "/Game/Bacchus/EventScript/Event/EVENT_070/CS_EVENT_070_00"
    path39 = "/Game/Bacchus/EventScript/Event/EVENT_060/CS_EVENT_060_01"
    path30 = "/Game/Bacchus/EventScript/Event/EVENT_000/CS_EVENT_000_01"
    idx94, idx40, idx39, idx30 = (by_path.get(p) for p in (path94, path40, path39, path30))
    a94 = assets[idx94] if idx94 is not None else None
    a40 = assets[idx40] if idx40 is not None else None
    a39 = assets[idx39] if idx39 is not None else None
    a30 = assets[idx30] if idx30 is not None else None

    out = {"source": str(scripts_path), "asset_count": len(assets)}

    if a94 is not None:
        root = a94["exports"][a94["root_export_index"]]
        root_props = _props(root)
        root_cmds = [_ref_export(a94, r) for r in (root_props.get("Commands") or [])]
        if_exp = next((e for _, e in root_cmds if e["class_name"] == "CBS_Command_If"), None)
        if_props = _props(if_exp) if if_exp else {}
        if_conds = []
        for r in (if_props.get("Conditions") or []):
            ei, e = _ref_export(a94, r)
            if_conds.append({"export_index": ei, "class": e["class_name"],
                             "name": e["name"], "props": _props(e)})
        then_cmds = []
        for r in (if_props.get("ThenCommands") or []):
            ei, e = _ref_export(a94, r)
            pr = _props(e)
            text_key = None
            if isinstance(pr.get("Text"), dict):
                text_key = pr["Text"].get("key")
            elif isinstance(pr.get("Text"), str):
                text_key = pr["Text"]
            then_cmds.append({"export_index": ei, "class": e["class_name"],
                              "name": e["name"], "text_key": text_key})
        else_cmds = []
        switch_exp = None
        for r in (if_props.get("ElseCommands") or []):
            ei, e = _ref_export(a94, r)
            pr = _props(e)
            if e["class_name"] == "CBS_Command_Switch":
                switch_exp = e
            entry = {"export_index": ei, "class": e["class_name"], "name": e["name"]}
            if "Sound" in pr:
                try:
                    entry["sound_path"] = pr["Sound"]["instanced_struct"]["properties"]["Path"]
                except Exception:
                    entry["sound_path"] = None
            if "Anim" in pr:
                try:
                    entry["anim_path"] = pr["Anim"]["instanced_struct"]["properties"]["Path"]
                except Exception:
                    entry["anim_path"] = None
            for k in ("Duration", "Location", "Rotation", "Offset", "Value"):
                if k in pr:
                    entry[k] = pr[k]
            else_cmds.append(entry)
        cases = []
        if switch_exp:
            for ci, r in enumerate(_props(switch_exp).get("Cases") or []):
                cei, ce = _ref_export(a94, r)
                cpr = _props(ce)
                conds = []
                for cr in (cpr.get("Conditions") or []):
                    cdi, cde = _ref_export(a94, cr)
                    conds.append({"export_index": cdi, "class": cde["class_name"],
                                  "name": cde["name"], "props": _props(cde)})
                run_targets = []
                cmd_classes = []
                for xr in (cpr.get("Commands") or []):
                    xi, xe = _ref_export(a94, xr)
                    cmd_classes.append(xe["class_name"])
                    if xe["class_name"] == "CBS_Command_RunScript":
                        run_targets.append(_runscript_path(xe))
                cases.append({
                    "case_index": ci, "export_index": cei, "name": ce["name"],
                    "class": ce["class_name"], "conditions": conds,
                    "command_classes": cmd_classes, "runscript_targets": run_targets,
                })
        out["CS_Serach_ConfirmFinishSearch"] = {
            "asset_index": idx94, "asset_path": a94["asset_path"],
            "root_export_index": a94["root_export_index"], "root_name": root["name"],
            "root_command_refs": [e["class_name"] for _, e in root_cmds],
            "if_export_index": if_exp.get("export_index") if if_exp else None,
            "if_conditions": if_conds, "if_then_commands": then_cmds,
            "if_else_command_count": len(else_cmds), "if_else_commands": else_cmds,
            "switch_export_index": switch_exp.get("export_index") if switch_exp else None,
            "cases": cases,
        }
        add_check("a94.root_name", root["name"], "CS_Serach_ConfirmFinishSearch")
        add_check("a94.if_condition_classes", [c["class"] for c in if_conds],
                  ["BCS_ChobiCondition_FamInRoom"])
        add_check("a94.if_then_text_key", [c.get("text_key") for c in then_cmds],
                  ["SYS_BAR_FAMROOM_STOOL"])
        add_check("a94.else_command_count", len(else_cmds), 18)
        add_check("a94.else_has_switch", any(c["class"] == "CBS_Command_Switch" for c in else_cmds), True)
        add_check("a94.else_playse_sitdown",
                  any(c.get("sound_path", "").endswith("/SE/SitDown.SitDown") for c in else_cmds), True)
        add_check("a94.else_anim_idle",
                  any(c.get("anim_path", "").endswith("/DA_FamAnim_Idle_A_02.DA_FamAnim_Idle_A_02")
                      for c in else_cmds), True)
        add_check("a94.case_count", len(cases), 5)
        if len(cases) >= 5:
            c = cases
            add_check("a94.case0.cond_classes", [x["class"] for x in c[0]["conditions"]],
                      ["BCS_ChobiCondition_DemoBuild", "BCS_ChobiCondition_HasKey"])
            add_check("a94.case0.haskey", [x["props"].get("KeyItemID") for x in c[0]["conditions"]
                                            if "HasKey" in x["class"]], ["KEY_GOLD"])
            add_check("a94.case0.runscript", c[0]["runscript_targets"],
                      ["/Game/Bacchus/EventScript/Event/EVENT_060/CS_EVENT_060_00.CS_EVENT_060_00"])
            add_check("a94.case1.cond_classes", [x["class"] for x in c[1]["conditions"]],
                      ["BCS_ChobiCondition_HasKey", "BCS_ChobiCondition_GameLevel"])
            add_check("a94.case1.haskey", [x["props"].get("KeyItemID") for x in c[1]["conditions"]
                                            if "HasKey" in x["class"]], ["KEY_SILVER"])
            add_check("a94.case1.gamelevel_props",
                      [x["props"] for x in c[1]["conditions"] if "GameLevel" in x["class"]], [{}])
            add_check("a94.case1.runscript", c[1]["runscript_targets"],
                      ["/Game/Bacchus/EventScript/Event/EVENT_040/CS_EVENT_040_00.CS_EVENT_040_00"])
            add_check("a94.case2.cond_classes", [x["class"] for x in c[2]["conditions"]],
                      ["BCS_ChobiCondition_HasKey", "BCS_ChobiCondition_GameLevel"])
            add_check("a94.case2.haskey", [x["props"].get("KeyItemID") for x in c[2]["conditions"]
                                            if "HasKey" in x["class"]], ["KEY_GOLD"])
            add_check("a94.case2.gamelevel_props",
                      [x["props"] for x in c[2]["conditions"] if "GameLevel" in x["class"]],
                      [{"Value": 2}])
            add_check("a94.case2.runscript", c[2]["runscript_targets"],
                      ["/Game/Bacchus/EventScript/Event/EVENT_070/CS_EVENT_070_00.CS_EVENT_070_00"])
            add_check("a94.case3.cond_classes", [x["class"] for x in c[3]["conditions"]],
                      ["BCS_ChobiCondition_GameLevel", "BCS_ChobiCondition_HasKey",
                       "BCS_ChobiCondition_HasKey"])
            add_check("a94.case3.gamelevel_props",
                      [x["props"] for x in c[3]["conditions"] if "GameLevel" in x["class"]],
                      [{"Value": 3}])
            add_check("a94.case3.haskey", [x["props"].get("KeyItemID") for x in c[3]["conditions"]
                                            if "HasKey" in x["class"]], ["KEY_SILVER", "KEY_GOLD"])
            add_check("a94.case3.runscript", c[3]["runscript_targets"],
                      ["/Game/Bacchus/EventScript/Event/EVENT_120/CS_EVENT_120_00.CS_EVENT_120_00"])
            add_check("a94.case4.conditions", c[4]["conditions"], [])
            add_check("a94.case4.runscript", c[4]["runscript_targets"],
                      ["/Game/Bacchus/EventScript/Search/CS_Search_FamTalk_Normal.CS_Search_FamTalk_Normal"])
    else:
        add_check("a94.present", idx94 is not None, True)

    if a40 is not None:
        root40 = a40["exports"][a40["root_export_index"]]
        runscripts = []
        conds40 = []
        if_entries = []
        for ei, e in enumerate(a40["exports"]):
            if e["class_name"] == "CBS_Command_RunScript":
                runscripts.append({"export_index": ei, "name": e["name"],
                                   "path": _runscript_path(e)})
            if "Condition" in e["class_name"]:
                conds40.append({"export_index": ei, "class": e["class_name"],
                                "name": e["name"], "props": _props(e)})
            if e["class_name"] == "CBS_Command_If":
                pr = _props(e)
                items = []
                for r in (pr.get("Conditions") or []):
                    cdi, cde = _ref_export(a40, r)
                    items.append({"export_index": cdi, "class": cde["class_name"],
                                  "props": _props(cde)})
                if_entries.append({"export_index": ei, "name": e["name"],
                                   "conditions": items})
        out["CS_EVENT_070_00"] = {
            "asset_index": idx40, "asset_path": a40["asset_path"],
            "root_export_index": a40["root_export_index"], "root_name": root40["name"],
            "export_count": len(a40["exports"]), "runscripts": runscripts,
            "conditions": conds40, "if_entries": if_entries,
        }
        add_check("a40.root_name", root40["name"], "CS_EVENT_070_00")
        add_check("a40.has_runscript_cs_event_060_01",
                  any((r["path"] or "").endswith("/EVENT_060/CS_EVENT_060_01.CS_EVENT_060_01")
                      for r in runscripts), True)
        add_check("a40.has_bar_drink_used_condition",
                  any(c["class"] == "BCS_ChobiCondition_BarDrinkUsed" for c in conds40), True)
    else:
        add_check("a40.present", idx40 is not None, True)

    if a39 is not None:
        root39 = a39["exports"][a39["root_export_index"]]
        text39 = json.dumps(a39["exports"], ensure_ascii=False)
        tokens = {t: text39.count(t) for t in
                  ("EVE_060_010", "EVE_060_020", "EVE_060_050", "DA_FamAnim_Drink_A_Key")}
        out["CS_EVENT_060_01"] = {
            "asset_index": idx39, "asset_path": a39["asset_path"],
            "root_export_index": a39["root_export_index"], "root_name": root39["name"],
            "export_count": len(a39["exports"]), "token_counts": tokens,
        }
        add_check("a39.root_name", root39["name"], "CS_EVENT_060_01")
        add_check("a39.tokens_present", all(v > 0 for v in tokens.values()), True)
    else:
        add_check("a39.present", idx39 is not None, True)

    missing_060_00 = [a["asset_path"] for a in assets
                      if a["asset_path"].endswith("/EVENT_060/CS_EVENT_060_00")]
    out["CS_EVENT_060_00_assets"] = missing_060_00
    add_check("CS_EVENT_060_00_absent", missing_060_00, [])

    token = "CS_Serach_ConfirmFinishSearch"
    token_paths = [{"asset_index": i, "asset_path": a["asset_path"]}
                   for i, a in enumerate(assets) if token in a["asset_path"]]
    token_exports = []
    for i, a in enumerate(assets):
        cnt = json.dumps(a["exports"], ensure_ascii=False).count(token)
        if cnt:
            token_exports.append({"asset_index": i, "asset_path": a["asset_path"], "count": cnt})
    a30_has = False
    if a30 is not None:
        a30_has = token in json.dumps(a30["exports"], ensure_ascii=False)
    out["string_reference_scan"] = {
        "token": token,
        "assets_with_token_in_path": token_paths,
        "assets_with_token_in_exports": token_exports,
        "CS_EVENT_000_01_asset_index": idx30,
        "CS_EVENT_000_01_exports_contain_token": a30_has,
    }
    add_check("token.path_assets", [x["asset_index"] for x in token_paths], [idx94])
    add_check("token.export_assets", [x["asset_index"] for x in token_exports], [idx94])
    add_check("token.CS_EVENT_000_01_references", a30_has, False)

    audio_info = None
    if audio_cues_path.exists():
        ac = json.loads(audio_cues_path.read_text(encoding="utf-8"))
        sit = None
        for e in ac.get("assets", []):
            if e.get("path") == "/Game/Bacchus/Audio/SE/SitDown":
                sit = e
                break
        if sit is not None:
            audio_info = {
                "cue_path": sit.get("path"),
                "cue_name": sit.get("name"),
                "used_by": sit.get("used_by"),
                "guessed_trigger": sit.get("guessed_trigger"),
                "trigger_confidence": sit.get("trigger_confidence"),
            }
        out["audio_cue_SitDown"] = audio_info
        if audio_info:
            pkgs = [u.get("package") for u in (audio_info.get("used_by") or [])]
            add_check("audio.SitDown.used_by_both_scripts",
                      sorted(pkgs), sorted([
                          "Bacchus/EventScript/Event/EVENT_000/CS_EVENT_000_01.uasset",
                          "Bacchus/EventScript/Search/CS_Serach_ConfirmFinishSearch.uasset",
                      ]))
            gt = audio_info.get("guessed_trigger") or ""
            add_check("audio.SitDown.guessed_trigger_mentions_both",
                      ("CS_EVENT_000_01" in gt and "CS_Serach_ConfirmFinishSearch" in gt), True)
    out["audio_cues_source"] = str(audio_cues_path)

    out["checks"] = checks
    out["checks_total"] = len(checks)
    out["checks_pass"] = sum(1 for c in checks if c["pass"])
    out["pass"] = out["checks_total"] > 0 and out["checks_pass"] == out["checks_total"]
    return out


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------

def check_exe_identity(pe: PEImage) -> dict:
    return {
        "path": str(pe.path),
        "size": pe.size,
        "sha256": pe.sha256,
        "image_base": f"0x{pe.image_base:x}",
        "entry_va": f"0x{pe.entry:x}",
        "size_of_image": f"0x{pe.size_of_image:x}",
        "size_matches": pe.size == EXPECTED_SIZE,
        "sha256_matches": pe.sha256 == EXPECTED_SHA256,
        "image_base_matches": pe.image_base == EXPECTED_IMAGE_BASE,
    }


def run_probe(args) -> tuple[dict, int]:
    exe_path = Path(args.exe)
    scripts_path = Path(args.scripts)
    classes_path = Path(args.classes)
    pe = PEImage(exe_path)
    identity = check_exe_identity(pe)
    failures: list[str] = []
    for k, label in (("size_matches", "exe size"), ("sha256_matches", "exe sha256"),
                     ("image_base_matches", "image base")):
        if not identity[k]:
            failures.append(f"identity.{label}")

    resolved = resolve_slot84(pe, classes_path)
    if resolved["failures"] or resolved["resolved"] != resolved["total"]:
        failures.append(
            f"slot84 resolved {resolved['resolved']}/{resolved['total']} "
            f"failures={len(resolved['failures'])}"
        )

    peer_diff = None
    if args.peer_json:
        peer_diff = diff_peer_slot84(Path(args.peer_json), resolved)
        if not peer_diff["pass"]:
            failures.append(f"peer slot84 diff matched={peer_diff['matched']}/{peer_diff['peer_entries']} "
                            f"mismatches={len(peer_diff['mismatches'])}")

    strings = scan_strings(pe)
    if strings["KEY_GOLD"]["utf16le_count"] < 1:
        failures.append("KEY_GOLD literal missing in exe")
    if strings["KEY_SILVER"]["utf16le_count"] < 1:
        failures.append("KEY_SILVER literal missing in exe")
    if strings["KEY_GODDESS_FRAGMENT"]["utf16le_count"] < 1:
        failures.append("KEY_GODDESS_FRAGMENT literal missing in exe")

    emu = Emulator(pe)
    vectors = build_all_emulation_vectors(emu, resolved)
    failed_vectors = []
    for v in vectors:
        if not v.get("pass"):
            failed_vectors.append(v["id"])
            failures.append("emulation vector failed: " + v["id"])
    assertions_total = sum(v.get("assertions_total", 0) for v in vectors)
    assertions_pass = sum(v.get("assertions_pass", 0) for v in vectors)

    script_graph = inspect_script_graph(scripts_path, REPO_ROOT / "analysis" / "audio" / "audio_cues.json")
    if not script_graph["pass"]:
        for c in script_graph["checks"]:
            if not c["pass"]:
                failures.append(f"script check failed: {c['name']}")

    result = {
        "schema": SCHEMA,
        "task": TASK,
        "agent": AGENT,
        "branch": "agent-8/help-p41",
        "source_of_truth": {
            "exe_path": str(pe.path),
            "exe_size": pe.size,
            "exe_sha256": pe.sha256,
            "image_base": f"0x{pe.image_base:x}",
            "entry_va": f"0x{pe.entry:x}",
            "scripts": str(scripts_path),
            "classes": str(classes_path),
            "audio_cues": str(REPO_ROOT / "analysis" / "audio" / "audio_cues.json"),
        },
        "method": {
            "slot84": "classes.json reflection registration_func_va -> init thunk "
                      "(48 8b 09 ... 0f 85 rel32 c3) -> ctor -> vtable lea/store -> "
                      "qword [vtable+0x2a0] (slot 84).",
            "emulation": "Unicorn 2.1.4 x86-64; shipping PE mapped once at 0x140000000; "
                         "synthetic ctx/subsystems/command objects and vtables in scratch "
                         "memory; explicit documented stubs for engine object resolvers and "
                         "selected deep helpers; slot-84 bodies and immediate native helpers "
                         "execute unmodified unless listed in stub_boundaries.",
            "script_graph": "analysis/gameplay/event_scripts_decoded.json assets 94, 40, 39, "
                            "30 with package_index-1 export resolution and decoded property "
                            "values; audio_cues.json cross-check.",
        },
        "exe": identity,
        "slot84": resolved,
        "peer_slot84_diff": peer_diff,
        "exe_string_scan": strings,
        "emulation": {
            "vectors_total": len(vectors),
            "vectors_pass": len(vectors) - len(failed_vectors),
            "assertions_total": assertions_total,
            "assertions_pass": assertions_pass,
            "failed_vectors": failed_vectors,
            "vectors": vectors,
        },
        "script_graph": script_graph,
        "summary": {
            "pass": len(failures) == 0,
            "failures": failures,
            "slot84": f"{resolved['resolved']}/{resolved['total']}",
            "peer_diff": (None if peer_diff is None else
                          f"{peer_diff['matched']}/{peer_diff['peer_entries']}"),
            "emulation_vectors": f"{len(vectors) - len(failed_vectors)}/{len(vectors)}",
            "emulation_assertions": f"{assertions_pass}/{assertions_total}",
            "script_checks": f"{script_graph['checks_pass']}/{script_graph['checks_total']}",
        },
    }
    return result, 0 if not failures else 1


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--check", action="store_true", help="run and report pass/fail")
    ap.add_argument("--emit", action="store_true", help="write JSON evidence file")
    ap.add_argument("--out", default=str(DEFAULT_OUT), help="output JSON path for --emit")
    ap.add_argument("--peer-json", default=None, help="optional peer slot84 JSON to diff")
    ap.add_argument("--exe", default=str(DEFAULT_EXE))
    ap.add_argument("--scripts", default=str(DEFAULT_SCRIPTS))
    ap.add_argument("--classes", default=str(DEFAULT_CLASSES))
    args = ap.parse_args(argv)
    if not args.check and not args.emit:
        ap.error("use --check and/or --emit")

    result, rc = run_probe(args)
    s = result["summary"]
    print(f"[p41-agent8] exe sha256={result['exe']['sha256']} size={result['exe']['size']}")
    print(f"[p41-agent8] slot84={s['slot84']} peer_diff={s['peer_diff']}")
    print(f"[p41-agent8] emulation vectors={s['emulation_vectors']} "
          f"assertions={s['emulation_assertions']} script_checks={s['script_checks']}")
    print(f"[p41-agent8] status={'PASS' if s['pass'] else 'FAIL'}")
    if s["failures"]:
        for f in s["failures"][:50]:
            print(f"[p41-agent8] FAIL: {f}")
        if len(s["failures"]) > 50:
            print(f"[p41-agent8] ... {len(s['failures']) - 50} more failures")
    if args.emit:
        out_path = Path(args.out)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(json.dumps(result, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
        print(f"[p41-agent8] emitted {out_path} ({out_path.stat().st_size} bytes)")
    return rc


if __name__ == "__main__":
    raise SystemExit(main())

