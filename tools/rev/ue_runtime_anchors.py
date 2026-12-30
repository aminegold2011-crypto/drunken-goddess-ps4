#!/usr/bin/env python3
"""Deterministic UE5.8 runtime / reflection anchor extractor for task p37.

This script reads the original Windows UE 5.8 shipping executable (never
committed to git), verifies every recorded anchor against the PE bytes with
pefile + capstone, attaches curated Ghidra 12.2 pseudocode excerpts from
tools/rev/pseudocode_excerpts.json, and writes the canonical anchor map to
analysis/rev/ue_runtime_anchors.json.

Usage (from the repo root):
    python -X utf8 tools/rev/ue_runtime_anchors.py
    python -X utf8 tools/rev/ue_runtime_anchors.py --check

The original executable defaults to the fleet cache path below and can be
overridden with --exe or the DGPS4_ORIGINAL_EXE environment variable. No host
paths, timestamps, or machine-specific values are written to the JSON output.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import struct
import sys
from collections import Counter
from pathlib import Path

import capstone
import pefile
from capstone.x86 import (
    X86_OP_IMM,
    X86_OP_MEM,
    X86_OP_REG,
    X86_REG_GS,
    X86_REG_RIP,
)

REPO_ROOT = Path(__file__).resolve().parents[2]
EXCERPTS_REL = "tools/rev/pseudocode_excerpts.json"
OUTPUT_REL = "analysis/rev/ue_runtime_anchors.json"

SCHEMA = "dgps4.ue-runtime-anchors.v1"
GENERATOR = "tools/rev/ue_runtime_anchors.py"
TASK = "p37"
AGENT = "agent-8"

EXE_NAME = "PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe"
DEFAULT_EXE = Path(
    os.environ.get(
        "DGPS4_ORIGINAL_EXE",
        r"C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64"
        r"\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe",
    )
)
EXPECTED_SIZE = 151_393_064
EXPECTED_SHA256 = (
    "9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082"
)
EXPECTED_IMAGE_BASE = 0x140000000
EXPECTED_ENTRY_RVA = 0x67CB628
EXPECTED_TIMESTAMP = 0x8ED99CFF
EXPECTED_PDATA_ENTRIES = 458_625

MASK64 = 0xFFFFFFFFFFFFFFFF


class CheckError(RuntimeError):
    """A hardcoded expectation did not match the PE bytes."""


def hx(value: int | None) -> str | None:
    if value is None:
        return None
    return f"0x{value:x}"


class Binary:
    """PE image reader with strict anchor-check helpers."""

    def __init__(self, path: Path):
        self.path = Path(path)
        if not self.path.is_file():
            raise CheckError(f"original executable not found: {self.path}")
        raw = self.path.read_bytes()
        self.size = len(raw)
        self.sha256 = hashlib.sha256(raw).hexdigest()
        if self.size != EXPECTED_SIZE:
            raise CheckError(f"size mismatch: {self.size} != {EXPECTED_SIZE}")
        if self.sha256 != EXPECTED_SHA256:
            raise CheckError(f"sha256 mismatch: {self.sha256}")
        self.pe = pefile.PE(data=raw, fast_load=True)
        self.data = raw
        self.image_base = self.pe.OPTIONAL_HEADER.ImageBase
        self.entry_rva = self.pe.OPTIONAL_HEADER.AddressOfEntryPoint
        self.entry_va = self.image_base + self.entry_rva
        self.timestamp = self.pe.FILE_HEADER.TimeDateStamp
        if self.image_base != EXPECTED_IMAGE_BASE:
            raise CheckError(f"image base mismatch: {hex(self.image_base)}")
        if self.entry_rva != EXPECTED_ENTRY_RVA:
            raise CheckError(f"entry RVA mismatch: {hex(self.entry_rva)}")
        if self.timestamp != EXPECTED_TIMESTAMP:
            raise CheckError(f"timestamp mismatch: {hex(self.timestamp)}")
        self.sections = []
        for sec in self.pe.sections:
            name = sec.Name.rstrip(b"\0").decode("ascii")
            self.sections.append(
                {
                    "name": name,
                    "va": self.image_base + sec.VirtualAddress,
                    "vsize": sec.Misc_VirtualSize,
                    "raw_off": sec.PointerToRawData,
                    "raw_size": sec.SizeOfRawData,
                }
            )
        self.cs = capstone.Cs(capstone.CS_ARCH_X86, capstone.CS_MODE_64)
        self.cs.detail = True
        self.pdata = self._load_pdata()
        self.pdata_first_end = self._first_fragment_ends = {}
        self._stub_scan_cache = None

    def section(self, name: str) -> dict:
        for sec in self.sections:
            if sec["name"] == name:
                return sec
        raise CheckError(f"missing section {name}")

    def section_of(self, va: int) -> dict | None:
        for sec in self.sections:
            span = max(sec["vsize"], sec["raw_size"])
            if sec["va"] <= va < sec["va"] + span:
                return sec
        return None

    def read(self, va: int, size: int) -> bytes:
        sec = self.section_of(va)
        if sec is None:
            raise CheckError(f"read outside sections: {hex(va)} +{size}")
        off = va - sec["va"]
        if off + size > max(sec["vsize"], sec["raw_size"]):
            raise CheckError(f"read crosses section end: {hex(va)} +{size}")
        if off >= sec["raw_size"]:
            return bytes(size)
        take = min(size, sec["raw_size"] - off)
        chunk = self.data[sec["raw_off"] + off : sec["raw_off"] + off + take]
        if take < size:
            chunk += bytes(size - take)
        return chunk

    def u8(self, va: int) -> int:
        return self.read(va, 1)[0]

    def u16(self, va: int) -> int:
        return struct.unpack("<H", self.read(va, 2))[0]

    def u32(self, va: int) -> int:
        return struct.unpack("<I", self.read(va, 4))[0]

    def u64(self, va: int) -> int:
        return struct.unpack("<Q", self.read(va, 8))[0]

    def cstr(self, va: int, maxlen: int = 300) -> str | None:
        raw = self.read(va, maxlen)
        end = raw.find(b"\0")
        if end >= 0:
            raw = raw[:end]
        if not raw or any(b < 0x20 or b >= 0x7F for b in raw):
            return None
        return raw.decode("ascii")

    def wstr(self, va: int, maxlen: int = 300) -> str | None:
        raw = self.read(va, maxlen)
        chars = []
        for i in range(0, len(raw) - 1, 2):
            code = raw[i] | (raw[i + 1] << 8)
            if code == 0:
                break
            if code < 0x20 or code > 0x7E:
                return None
            chars.append(chr(code))
        if len(chars) < 2:
            return None
        return "".join(chars)

    def _load_pdata(self) -> dict[int, tuple[int, int, int]]:
        sec = self.section(".pdata")
        raw = self.data[sec["raw_off"] : sec["raw_off"] + sec["raw_size"]]
        table: dict[int, tuple[int, int, int]] = {}
        kept = 0
        for off in range(0, len(raw) - 11, 12):
            begin, end, unwind = struct.unpack_from("<III", raw, off)
            if begin == 0 and end == 0:
                continue
            if begin == 0 or end <= begin:
                raise CheckError(f"bad .pdata record at raw {hex(off)}")
            table[self.image_base + begin] = (
                self.image_base + begin,
                self.image_base + end,
                self.image_base + unwind,
            )
            kept += 1
        if kept != EXPECTED_PDATA_ENTRIES:
            raise CheckError(
                f".pdata entry count {kept} != {EXPECTED_PDATA_ENTRIES}"
            )
        return table

    @staticmethod
    def unwind_flags(unwind_va_byte: int) -> int:
        return unwind_va_byte >> 3

    def pdata_flags(self, va: int) -> int:
        rec = self.pdata[va]
        return self.unwind_flags(self.u8(rec[2]))

    def function_extent(self, va: int) -> dict | None:
        rec = self.pdata.get(va)
        if rec is None:
            return None
        start, end, unwind = rec
        fragments = [
            {
                "start": hx(start),
                "end": hx(end),
                "unwind_flags": self.unwind_flags(self.u8(unwind)),
            }
        ]
        cur_end = end
        while True:
            nxt = self.pdata.get(cur_end)
            if nxt is None:
                break
            flags = self.unwind_flags(self.u8(nxt[2]))
            if flags != 4:
                break
            fragments.append(
                {
                    "start": hx(nxt[0]),
                    "end": hx(nxt[1]),
                    "unwind_flags": flags,
                }
            )
            cur_end = nxt[1]
        return {
            "start": start,
            "end": cur_end,
            "size": cur_end - start,
            "fragments": fragments,
        }

    def disasm(self, lo: int, hi: int, strict: bool = True) -> list:
        code = self.read(lo, hi - lo)
        insns = list(self.cs.disasm(code, lo))
        if not insns:
            raise CheckError(f"no instructions decoded at {hex(lo)}")
        last = insns[-1].address + insns[-1].size
        if strict and last != hi:
            raise CheckError(
                f"decode ended at {hex(last)} instead of {hex(hi)} "
                f"after {len(insns)} insns from {hex(lo)}"
            )
        return insns

    def scan_qwords(self, va: int, size: int, value: int) -> list[int]:
        raw = self.read(va, size)
        hits = []
        for off in range(0, len(raw) - 7, 8):
            if struct.unpack_from("<Q", raw, off)[0] == value:
                hits.append(va + off)
        return hits


# ---------------------------------------------------------------------------
# Instruction operand helpers (capstone x86-64)


def at(insns: list, addr: int):
    for ins in insns:
        if ins.address == addr:
            return ins
    raise CheckError(f"instruction not found at {hex(addr)}")


def is_call(ins) -> bool:
    return ins.mnemonic == "call"


def imm_target(ins) -> int | None:
    if ins.operands and ins.operands[0].type == X86_OP_IMM:
        return ins.operands[0].imm & MASK64
    return None


def call_target(ins) -> int | None:
    if ins.mnemonic in ("call", "jmp"):
        return imm_target(ins)
    return None


def branch_target(ins) -> int | None:
    return imm_target(ins)


def call_is_indirect(ins) -> bool:
    if ins.mnemonic != "call":
        return False
    op = ins.operands[0]
    return op.type in (X86_OP_MEM, X86_OP_REG)


def rip_targets(ins) -> list[int]:
    out = []
    for op in ins.operands:
        if op.type == X86_OP_MEM and op.mem.base == X86_REG_RIP:
            out.append((ins.address + ins.size + op.mem.disp) & MASK64)
    return out


def mem_ops(ins) -> list:
    return [op for op in ins.operands if op.type == X86_OP_MEM]


def imm_ops(ins) -> list[int]:
    return [op.imm & MASK64 for op in ins.operands if op.type == X86_OP_IMM]


def mem_disps(ins) -> list[int]:
    return [op.mem.disp for op in mem_ops(ins)]


def calls_to(insns: list, target: int) -> list[int]:
    out = []
    for ins in insns:
        if is_call(ins) and call_target(ins) == target:
            out.append(ins.address)
    return out


def refs_to(insns: list, target: int) -> list[int]:
    out = []
    for ins in insns:
        if target in rip_targets(ins):
            out.append(ins.address)
    return out


class Ctx:
    """Per-anchor verification and evidence collector."""

    def __init__(self, binary: Binary, anchor_id: str):
        self.b = binary
        self.anchor_id = anchor_id
        self.checks = 0
        self.evidence: list[dict] = []

    def req(self, cond: bool, desc: str):
        if not cond:
            raise CheckError(f"{self.anchor_id}: {desc}")
        self.checks += 1

    def insn(
        self,
        insns: list,
        addr: int,
        mnemonic: str | None = None,
        *,
        target: int | None = None,
        rip: int | None = None,
        disp: int | None = None,
        imm: int | None = None,
        op_str: str | None = None,
        indirect_call: bool = False,
        gs_disp: int | None = None,
        text: str | None = None,
    ):
        try:
            ins = at(insns, addr)
        except CheckError as exc:
            raise CheckError(f"{self.anchor_id}: {exc}") from None
        label = f"{hex(addr)} {ins.mnemonic} {ins.op_str}"
        if mnemonic is not None:
            self.req(ins.mnemonic == mnemonic, f"{label}: expected {mnemonic}")
        if target is not None:
            self.req(
                branch_target(ins) == target,
                f"{label}: expected target {hex(target)} got {imm_target(ins)}",
            )
        if rip is not None:
            self.req(
                rip in rip_targets(ins),
                f"{label}: expected rip target {hex(rip)} got "
                f"{[hex(x) for x in rip_targets(ins)]}",
            )
        if disp is not None:
            self.req(
                disp in mem_disps(ins),
                f"{label}: expected mem disp {hex(disp)} got "
                f"{[hex(x & MASK64) for x in mem_disps(ins)]}",
            )
        if imm is not None:
            self.req(
                imm in imm_ops(ins),
                f"{label}: expected imm {hex(imm)} got "
                f"{[hex(x) for x in imm_ops(ins)]}",
            )
        if op_str is not None:
            self.req(ins.op_str == op_str, f"{label}: expected op_str {op_str!r}")
        if indirect_call:
            self.req(call_is_indirect(ins), f"{label}: expected indirect call")
        if gs_disp is not None:
            ok = any(
                op.type == X86_OP_MEM
                and op.mem.segment == X86_REG_GS
                and op.mem.disp == gs_disp
                for op in ins.operands
            )
            self.req(ok, f"{label}: expected gs:[{hex(gs_disp)}]")
        if text is not None:
            self.req(text in ins.op_str, f"{label}: expected {text!r} in op_str")
        return ins

    def call(self, insns: list, addr: int, target: int):
        return self.insn(insns, addr, "call", target=target)

    def rip(self, insns: list, addr: int, target: int, mnemonic: str | None = None):
        return self.insn(insns, addr, mnemonic, rip=target)

    def ev(self, kind: str, address, detail: str):
        item = {"kind": kind}
        if address is not None:
            item["address"] = hx(address) if isinstance(address, int) else str(address)
        item["detail"] = detail
        self.evidence.append(item)

    def func(self, va: int, name: str, role: str, *, end: int | None = None,
             fragments: int | None = None, absent_pdata: bool = False):
        if absent_pdata:
            if va in self.b.pdata:
                raise CheckError(f"{self.anchor_id}: {hex(va)} unexpectedly in .pdata")
            info = {
                "name": name,
                "start": hx(va),
                "end": hx(end),
                "size": end - va,
                "fragments": 0,
                "pdata_chained": False,
                "source": "linear decode (no .pdata entry)",
                "role": role,
            }
            return info
        ext = self.b.function_extent(va)
        if ext is None:
            raise CheckError(f"{self.anchor_id}: no .pdata for {hex(va)}")
        if end is not None:
            self.req(
                ext["end"] == end,
                f"{name} end {hex(ext['end'])} != {hex(end)}",
            )
        if fragments is not None:
            self.req(
                len(ext["fragments"]) == fragments,
                f"{name} fragments {len(ext['fragments'])} != {fragments}",
            )
        return {
            "name": name,
            "start": hx(ext["start"]),
            "end": hx(ext["end"]),
            "size": ext["size"],
            "fragments": len(ext["fragments"]),
            "pdata_chained": len(ext["fragments"]) > 1,
            "source": ".pdata (UNW_FLAG_CHAININFO merged)" if len(ext["fragments"]) > 1 else ".pdata",
            "role": role,
        }

    def claim(self, cid: str, statement: str, confidence: str, evidence: list[str],
              notes: str | None = None, status: str = "resolved", next_probe: str | None = None):
        item = {
            "id": f"p37.{self.anchor_id}.{cid}",
            "statement": statement,
            "confidence": confidence,
            "status": status,
            "evidence": evidence,
        }
        if notes is not None:
            item["notes"] = notes
        if next_probe is not None:
            item["next_probe"] = next_probe
        return item


def base_anchor(ctx: Ctx, title: str, category: str, address: int, confidence: str,
                rationale: str, summary: str) -> dict:
    return {
        "id": ctx.anchor_id,
        "title": title,
        "category": category,
        "address": hx(address),
        "rva": hx(address - ctx.b.image_base),
        "confidence": confidence,
        "confidence_rationale": rationale,
        "summary": summary,
        "checks_passed": 0,
        "function_bounds": None,
        "functions": [],
        "details": {},
        "claims": [],
        "evidence": None,
        "excerpt_ids": [],
        "pseudocode_excerpts": [],
    }

def build_pe_entry_winmain_guardedmain(b: Binary) -> tuple[dict, Ctx]:
    aid = "pe_entry_winmain_guardedmain"
    c = Ctx(b, aid)
    anchor = base_anchor(
        c,
        "PE entry point, CRT main, WinMain, GuardedMain",
        "startup",
        0x1467CB628,
        "confirmed",
        "Entry chain is directly encoded in the PE header and consecutive call/jmp instructions; every address below is checked against the shipping binary bytes.",
        "The PE entry stub runs the CRT startup at 0x1467d4bbc, then tail-jumps to CRT main 0x1467cb4b4. CRT main calls WinMain 0x14446c5c0, which calls GuardedMain 0x144464d10. GuardedMain calls the guarded startup path 0x1444639e0 and, in that branch, performs startup helpers and calls LaunchEngineLoop 0x1444636c0.",
    )
    c.req(b.entry_va == 0x1467CB628, "PE entry VA != 0x1467cb628")
    c.ev("pe_header", 0x1467CB628, "AddressOfEntryPoint RVA 0x67cb628 -> VA 0x1467cb628 (ImageBase 0x140000000)")

    entry = b.disasm(0x1467CB628, 0x1467CB63A)
    c.insn(entry, 0x1467CB628, "sub", imm=0x28)
    c.insn(entry, 0x1467CB62C, "call", target=0x1467D4BBC)
    c.insn(entry, 0x1467CB631, "add", imm=0x28)
    c.insn(entry, 0x1467CB635, "jmp", target=0x1467CB4B4)
    c.ev("insn", 0x1467CB62C, "call 0x1467d4bbc (CRT startup); jmp 0x1467cb4b4 at 0x1467cb635")

    crt = b.disasm(0x1467CB4B4, 0x1467CB625)
    c.call(crt, 0x1467CB5B5, 0x14446C5C0)
    c.ev("insn", 0x1467CB5B5, "call WinMain 0x14446c5c0")

    winmain = b.disasm(0x14446C5C0, 0x14446C664)
    c.call(winmain, 0x14446C5CF, 0x144464D10)
    c.ev("insn", 0x14446C5CF, "call GuardedMain 0x144464d10")

    guarded = b.disasm(0x144464D10, 0x144464EB9)
    c.insn(guarded, 0x144464E44, "mov", rip=0x148842E09, imm=1)
    c.call(guarded, 0x144464E4E, 0x1444639E0)
    c.call(guarded, 0x144464E7D, 0x142C92CB0)
    c.call(guarded, 0x144464E84, 0x141194A50)
    c.call(guarded, 0x144464E8C, 0x141148E30)
    c.insn(guarded, 0x144464E91, "lea", rip=0x147555680)
    c.call(guarded, 0x144464E9B, 0x141328630)
    c.insn(guarded, 0x144464EA2, "mov")
    c.call(guarded, 0x144464EA5, 0x1444636C0)
    c.req(b.wstr(0x147555680) == "LaunchWindowsStartup.ExceptionHandler",
          "exception handler string mismatch at 0x147555680")
    c.ev("insn", 0x144464E44, "mov byte ptr [0x148842e09], 1 (startup gate byte)")
    c.ev("insn", 0x144464E4E, "call guarded startup path 0x1444639e0")
    c.ev("insn", 0x144464EA5, "call LaunchEngineLoop 0x1444636c0 after init helpers; lea rdx, 0x147555680 at 0x144464e91")
    c.ev("string", 0x147555680, "wide string 'LaunchWindowsStartup.ExceptionHandler'")

    anchor["function_bounds"] = {
        "start": "0x1467cb628", "end": "0x1467cb63a", "size": 0x12,
        "fragments": 1, "pdata_chained": False, "source": ".pdata",
    }
    c.func(0x1467CB628, "_start_entry", "PE entry stub", end=0x1467CB63A, fragments=1)
    anchor["functions"] = [
        c.func(0x1467CB628, "PE entry stub", "entry", end=0x1467CB63A, fragments=1),
        c.func(0x1467CB4B4, "CRT main", "startup", end=0x1467CB625, fragments=1),
        c.func(0x14446C5C0, "WinMain", "startup", end=0x14446C664, fragments=1),
        c.func(0x144464D10, "GuardedMain", "startup", end=0x144464EB9, fragments=1),
        c.func(0x1444639E0, "guarded startup path", "startup", end=0x144463A14, fragments=1),
        c.func(0x1444636C0, "LaunchEngineLoop", "startup", end=0x1444639DA, fragments=1),
    ]
    c.ev("bounds", 0x14446C5C0, "WinMain 0x14446c5c0-0x14446c664; preceding 0x14446c5a0-0x14446c5c0 is a separate .pdata function")
    anchor["details"] = {
        "entry_rva": "0x67cb628",
        "entry_va": "0x1467cb628",
        "guarded_startup_gate_byte": "0x148842e09",
        "exception_handler_name": "LaunchWindowsStartup.ExceptionHandler",
    }
    anchor["claims"] = [
        c.claim(
            "entry-chain",
            "The PE entry point 0x1467cb628 (0x1467cb628-0x1467cb63a) calls CRT startup 0x1467d4bbc and tail-jumps to CRT main 0x1467cb4b4 at 0x1467cb635.",
            "confirmed", ["0x1467cb628", "0x1467cb62c", "0x1467cb635", "0x1467cb4b4"],
        ),
        c.claim(
            "winmain-guardedmain",
            "CRT main 0x1467cb4b4 calls WinMain 0x14446c5c0 at 0x1467cb5b5, and WinMain calls GuardedMain 0x144464d10 at 0x14446c5cf.",
            "confirmed", ["0x1467cb5b5", "0x14446c5cf", "0x14446c5c0", "0x144464d10"],
        ),
        c.claim(
            "guardedmain-launch",
            "GuardedMain 0x144464d10 writes byte 1 to 0x148842e09 at 0x144464e44, calls the guarded startup path 0x1444639e0 at 0x144464e4e, and in the guarded branch calls LaunchEngineLoop 0x1444636c0 at 0x144464ea5 after helper calls and a reference to the wide string 0x147555680 ('LaunchWindowsStartup.ExceptionHandler').",
            "confirmed", ["0x144464e44", "0x144464e4e", "0x144464e7d", "0x144464e91", "0x144464ea5", "0x147555680"],
        ),
    ]
    return anchor, c


def build_engine_loop_lifecycle(b: Binary) -> tuple[dict, Ctx]:
    aid = "engine_loop_lifecycle"
    c = Ctx(b, aid)
    anchor = base_anchor(
        c,
        "Engine loop lifecycle: LaunchEngineLoop, FEngineLoop::Init, Tick",
        "engine_lifecycle",
        0x1444636C0,
        "confirmed",
        "All call targets, global references and string checkpoints are directly present in the disassembly of the shipping binary; function bounds include chained .pdata fragments for Tick.",
        "LaunchEngineLoop 0x1444636c0 drives PreInitPre (0x1444679b0, with helper 0x1444628a0), PreInitPost 0x144465c70, FEngineLoop::Init 0x144463a20, a tick loop calling FEngineLoop::Tick 0x14446b0a0 while byte 0x148842e0a is zero, and shutdown through 0x144462f70. FEngineLoop::Init looks up /Script/Engine.Engine and GameEngine, creates GEngine with NewObject 0x14138b180 and stores it at 0x1489a1348, then calls GEngine virtual slots +0x2c0 (Init) and +0x2c8 (Start).",
    )
    loop = b.disasm(0x1444636C0, 0x1444639DA)
    c.call(loop, 0x1444637E2, 0x1444679B0)
    c.call(loop, 0x1444637F4, 0x1444628A0)
    c.call(loop, 0x14446381A, 0x1444628A0)
    c.call(loop, 0x144463808, 0x144465C70)
    c.call(loop, 0x1444638F6, 0x144463A20)
    c.insn(loop, 0x144463980, "lea", rip=0x148707830)
    c.call(loop, 0x144463987, 0x14446B0A0)
    c.insn(loop, 0x14446398C, "cmp", rip=0x148842E0A, imm=0)
    c.insn(loop, 0x144463993, "je", target=0x144463980)
    c.insn(loop, 0x144463964, "cmp", rip=0x148842DD8)
    c.insn(loop, 0x14446396D, "cmp", rip=0x148842E0A)
    c.insn(loop, 0x144463995, "cmp", rip=0x148842DD8)
    c.call(loop, 0x1444639A5, 0x1412B7560)
    c.call(loop, 0x1444639B1, 0x144462F70)
    c.call(loop, 0x1444639BA, 0x1411B98B0)
    c.ev("insn", 0x144463987, "call FEngineLoop::Tick 0x14446b0a0; loop back edge je 0x144463980 at 0x144463993 while byte [0x148842e0a] == 0")
    c.ev("insn", 0x144463980, "lea rcx, [rip+0x42a3ea9] -> 0x148707830 immediately before Tick call")
    c.ev("insn", 0x1444639B1, "call exit routine 0x144462f70 after tick loop")

    init = b.disasm(0x144463A20, 0x144464263)
    for addr, s in [
        (0x147554DE8, "FEngineLoop::Init"),
        (0x147554E00, "Create GEngine"),
        (0x147554E38, "GEngine->ParseCommandline()"),
        (0x147554E68, "GEngine->Init"),
        (0x147554F78, "GEngine->Start()"),
    ]:
        c.req(b.cstr(addr) == s, f"init ANSI string mismatch at {hex(addr)}")
    for addr, s in [
        (0x146981E50, "/Script/Engine.Engine"),
        (0x146EEC1A0, "GameEngine"),
    ]:
        c.req(b.wstr(addr) == s, f"init wide string mismatch at {hex(addr)}")
    c.req((b.cstr(0x147554E10) or "").startswith("Failed to load Game Engine class"), "failure string mismatch")
    c.req((b.cstr(0x1475536C0) or "").endswith("LaunchEngineLoop.cpp"), "source path string mismatch")
    for addr, target in [
        (0x144463A41, 0x147554DE8),
        (0x144463B01, 0x147554E00),
        (0x144463BC2, 0x147554E10),
        (0x144463BCE, 0x1475536C0),
        (0x144463B3C, 0x146981E50),
        (0x144463B31, 0x146EEC1A0),
        (0x144463C76, 0x147554E38),
        (0x144463DD3, 0x147554E68),
        (0x144463FB7, 0x147554F78),
    ]:
        c.insn(init, addr, "lea", rip=target)
    c.call(init, 0x144463BB2, 0x141500B40)
    c.call(init, 0x144463C0F, 0x14138B180)
    c.insn(init, 0x144463C19, "mov", rip=0x1489A1348)
    c.insn(init, 0x144463C87, rip=0x1489A1348)
    c.call(init, 0x144463C8E, 0x143053DE0)
    c.insn(init, 0x144463DE4, rip=0x1489A1348)
    c.insn(init, 0x144463DEE, "mov", disp=0)
    c.insn(init, 0x144463DF1, "call", disp=0x2C0)
    c.insn(init, 0x144463FC8, rip=0x1489A1348)
    c.insn(init, 0x144463FCF, "mov", disp=0)
    c.insn(init, 0x144463FD2, "call", disp=0x2C8)
    c.ev("insn", 0x144463BB2, "call class lookup 0x141500b40 for /Script/Engine.Engine -> GameEngine")
    c.ev("insn", 0x144463C0F, "call NewObject 0x14138b180; result stored to GEngine global 0x1489a1348 at 0x144463c19")
    c.ev("insn", 0x144463DF1, "call qword ptr [rax+0x2c0] (GEngine->Init) after lea 0x147554e68")
    c.ev("insn", 0x144463FD2, "call qword ptr [rax+0x2c8] (GEngine->Start) after lea 0x147554f78")
    c.ev("string", 0x1475536C0, "ANSI source path ending LaunchEngineLoop.cpp")
    c.ev("string", 0x147554E68, "ANSI string 'GEngine->Init'; 0x147554f78 is 'GEngine->Start()'")

    anchor["function_bounds"] = {
        "start": "0x1444636c0", "end": "0x1444639da", "size": 0x31A,
        "fragments": 1, "pdata_chained": False, "source": ".pdata",
    }
    anchor["functions"] = [
        c.func(0x1444636C0, "LaunchEngineLoop", "engine loop driver", end=0x1444639DA, fragments=1),
        c.func(0x1444679B0, "PreInitPre helper", "pre-init", end=0x14446A870, fragments=8),
        c.func(0x1444628A0, "PreInit helper", "pre-init", end=0x14446293B, fragments=1),
        c.func(0x144465C70, "PreInitPost helper", "pre-init", end=0x1444679A5, fragments=5),
        c.func(0x144463A20, "FEngineLoop::Init", "engine init", end=0x144464263, fragments=1),
        c.func(0x14446B0A0, "FEngineLoop::Tick", "engine tick", end=0x14446C3C4, fragments=13),
        c.func(0x144462F70, "engine exit routine", "engine shutdown", end=0x1444632E5, fragments=1),
    ]
    tick_first_end = b.pdata[0x14446B0A0][1]
    c.req(tick_first_end == 0x14446B0C6, f"Tick first .pdata fragment end {hex(tick_first_end)}")
    c.req(b.pdata_flags(0x14446B0A0) == 3, "Tick first fragment flags != 3")
    c.ev("pdata", 0x14446B0A0, "Tick composite 0x14446b0a0-0x14446c3c4 merges 13 .pdata fragments (first fragment alone ends 0x14446b0c6; next 12 fragments use UNW_FLAG_CHAININFO)")
    anchor["details"] = {
        "gengine_global": "0x1489a1348",
        "tick_loop_flag_byte": "0x148842e0a",
        "exit_flag_byte": "0x148842dd8",
        "tick_pre_call_lea_target": "0x148707830",
        "init_vtable_calls": {"+0x2c0": "GEngine->Init", "+0x2c8": "GEngine->Start()"},
        "string_checkpoints_ansi": {
            "FEngineLoop::Init": "0x147554de8",
            "Create GEngine": "0x147554e00",
            "failure_message": "0x147554e10",
            "LaunchEngineLoop.cpp": "0x1475536c0",
            "GEngine->ParseCommandline()": "0x147554e38",
            "GEngine->Init": "0x147554e68",
            "GEngine->Start()": "0x147554f78",
        },
        "string_checkpoints_wide": {
            "/Script/Engine.Engine": "0x146981e50",
            "GameEngine": "0x146eec1a0",
        },
    }
    anchor["claims"] = [
        c.claim(
            "loop-sequence",
            "LaunchEngineLoop 0x1444636c0 (0x1444636c0-0x1444639da) calls 0x1444679b0 at 0x1444637e2, 0x1444628a0 at 0x1444637f4 and 0x14446381a, 0x144465c70 at 0x144463808, and FEngineLoop::Init 0x144463a20 at 0x1444638f6.",
            "confirmed", ["0x1444637e2", "0x1444637f4", "0x14446381a", "0x144463808", "0x1444638f6"],
        ),
        c.claim(
            "tick-loop",
            "The engine loop repeatedly calls FEngineLoop::Tick 0x14446b0a0 at 0x144463987 and loops back from 0x144463993 to 0x144463980 while byte [0x148842e0a] == 0; the Tick composite extent is 0x14446b0a0-0x14446c3c4 over 13 chained .pdata fragments.",
            "confirmed", ["0x144463980", "0x144463987", "0x14446398c", "0x144463993", "0x14446b0a0", "0x14446c3c4"],
        ),
        c.claim(
            "loop-exit",
            "After the tick loop, LaunchEngineLoop checks bytes 0x148842dd8 and 0x148842e0a and calls 0x1412b7560 at 0x1444639a5, engine exit routine 0x144462f70 at 0x1444639b1, and 0x1411b98b0 at 0x1444639ba.",
            "confirmed", ["0x144463964", "0x14446396d", "0x144463995", "0x1444639a5", "0x1444639b1", "0x1444639ba"],
        ),
        c.claim(
            "gengine-init-start",
            "FEngineLoop::Init 0x144463a20 looks up class /Script/Engine.Engine (0x146981e50) / GameEngine (0x146eec1a0) via 0x141500b40, creates GEngine via NewObject 0x14138b180 at 0x144463c0f, stores it to 0x1489a1348 at 0x144463c19, and calls virtual slots [GEngine+0x2c0] at 0x144463df1 (after string 0x147554e68 'GEngine->Init') and [GEngine+0x2c8] at 0x144463fd2 (after string 0x147554f78 'GEngine->Start()').",
            "confirmed", ["0x144463b31", "0x144463b3c", "0x144463bb2", "0x144463c0f", "0x144463c19", "0x144463df1", "0x144463fd2"],
        ),
    ]
    return anchor, c


def build_uobject_process_event(b: Binary) -> tuple[dict, Ctx]:
    aid = "uobject_process_event"
    c = Ctx(b, aid)
    anchor = base_anchor(
        c,
        "UObject::ProcessEvent",
        "reflection",
        0x1414CF160,
        "confirmed",
        "Function bounds, vtable slot, call-site count, flag masks and all call targets are directly read from the shipping binary; no runtime execution is claimed.",
        "ProcessEvent 0x1414cf160-0x1414cf580 is UObject vtable slot 74 (vtable 0x146978150 + 0x250 = 0x1469783a0). It reads the object index/class, checks GUObjectArray (0x14891bb00/0x14891bb08), tests UFunction flags 0x400 at [UFunction+0xb0] (with a separate test of 0x400000 later), calls vtable slots +0x258/+0x260, resolves default objects via vtable +0x390, constructs an FFrame with 0x1414c3280, and calls UFunction::Invoke 0x1413ee620 at 0x1414cf496.",
    )
    ext = b.function_extent(0x1414CF160)
    c.req(ext is not None and ext["end"] == 0x1414CF580 and len(ext["fragments"]) == 1, "ProcessEvent extent mismatch")
    fn = b.disasm(0x1414CF160, 0x1414CF580)
    c.insn(fn, 0x1414CF17F, "mov", rip=0x1487EEE00)
    c.insn(fn, 0x1414CF190, "mov", disp=0xC)
    c.insn(fn, 0x1414CF195, "cmp", rip=0x14891BB08)
    c.insn(fn, 0x1414CF1B3, rip=0x14891BB00)
    c.insn(fn, 0x1414CF1CE, "test", imm=0x10200000)
    c.insn(fn, 0x1414CF1D9, "test", disp=0xB0, imm=0x400)
    c.insn(fn, 0x1414CF1E3, "je", target=0x1414CF220)
    c.insn(fn, 0x1414CF1E5, "mov")
    c.insn(fn, 0x1414CF1F1, "call", disp=0x258)
    c.insn(fn, 0x1414CF20E, "mov", disp=0x260)
    c.insn(fn, 0x1414CF218, "call", text="r10")
    c.insn(fn, 0x1414CF245, "test", disp=0xB0, imm=0x8000)
    c.insn(fn, 0x1414CF261, "call", disp=0x390)
    c.insn(fn, 0x1414CF26A, "mov", gs_disp=0x58)
    c.insn(fn, 0x1414CF276, rip=0x148B732F0)
    c.call(fn, 0x1414CF2A6, 0x14124E1C0)
    c.call(fn, 0x1414CF2B2, 0x1467CAB8C)
    c.call(fn, 0x1414CF397, 0x1414C3280)
    c.insn(fn, 0x1414CF39C, "test", disp=0xB0, imm=0x400000)
    c.call(fn, 0x1414CF496, 0x1413EE620)
    c.insn(fn, 0x1414CF516, "lea", rip=0x1469C2578)
    c.call(fn, 0x1414CF561, 0x1467CA450)
    c.call(fn, 0x1414CF552, 0x1412C22C0)
    c.call(fn, 0x1414CF549, 0x1411C4430)
    c.call(fn, 0x1414CF377, 0x1467D6535)
    c.call(fn, 0x1414CF501, 0x1467D6535)
    c.call(fn, 0x1414CF35D, 0x1467D6541)
    c.call(fn, 0x1414CF450, 0x1467D6541)
    c.ev("insn", 0x1414CF1D9, "test dword ptr [rdi+0xb0], 0x400 (UFunction flag test)")
    c.ev("insn", 0x1414CF1F1, "call qword ptr [rax+0x258]; call r10 at 0x1414cf218 after mov r10,[rcx+0x260]")
    c.ev("insn", 0x1414CF261, "call qword ptr [rax+0x390] (default object resolution) after test [rdi+0xb0], 0x8000")
    c.ev("insn", 0x1414CF397, "call FFrame ctor 0x1414c3280 (TLS chain / __tls_index 0x148b732f0 at 0x1414cf276)")
    c.ev("insn", 0x1414CF39C, "test dword ptr [rdi+0xb0], 0x400000 (distinct second flag mask from 0x400)")
    c.ev("insn", 0x1414CF496, "call UFunction::Invoke 0x1413ee620")

    slot = b.u64(0x146978150 + 74 * 8)
    c.req(slot == 0x1414CF160, f"vtable slot 74 {hex(slot)} != 0x1414cf160")
    rdata = b.section(".rdata")
    hits = b.scan_qwords(rdata["va"], rdata["vsize"], 0x1414CF160)
    c.req(len(hits) == 3706, f"rdata aligned qword refs {len(hits)} != 3706")
    c.req(hits[0] == 0x1469783A0 and hits[-1] == 0x147E43FF0, "rdata ref first/last mismatch")
    c.ev("vtable", 0x1469783A0, "UObject vtable 0x146978150 slot 74 (+0x250) == 0x1414cf160; first of 3706 aligned qword references in .rdata")
    c.ev("table", 0x146978150, "vtable slot 0 is deleting destructor 0x1413912e0; .rdata qword refs to ProcessEvent: 3706, range 0x1469783a0-0x147e43ff0")
    c.ev("global", 0x14891BB00, "GUObjectArray-related globals tested/loaded: 0x14891bb08 (cmp at 0x1414cf195) and 0x14891bb00 (load at 0x1414cf1b3)")
    anchor["function_bounds"] = {
        "start": "0x1414cf160", "end": "0x1414cf580", "size": 0x420,
        "fragments": 1, "pdata_chained": False, "source": ".pdata",
    }
    anchor["functions"] = [
        c.func(0x1414CF160, "UObject::ProcessEvent", "reflection dispatch", end=0x1414CF580, fragments=1),
        c.func(0x1413EE620, "UFunction::Invoke", "script/native invoke", end=0x1413EE6CA, fragments=1),
        c.func(0x1414C3280, "FFrame constructor", "FFrame setup", end=0x1414C3375, fragments=1),
    ]
    anchor["details"] = {
        "vtable": "0x146978150",
        "vtable_slot": 74,
        "vtable_slot_offset": "0x250",
        "vtable_slot_address": "0x1469783a0",
        "rdata_process_event_qword_refs": len(hits),
        "rdata_first_ref": hx(hits[0]),
        "rdata_last_ref": hx(hits[-1]),
        "flag_tests": {
            "ufunction_native_flag_0x400": "0x1414cf1d9",
            "ufunction_second_flag_0x400000": "0x1414cf39c",
            "object_flags_0x8000": "0x1414cf245",
        },
        "invoke_call_site": "0x1414cf496",
        "fframe_ctor_call_site": "0x1414cf397",
    }
    anchor["claims"] = [
        c.claim(
            "location-vtable",
            "ProcessEvent is at 0x1414cf160-0x1414cf580 and is UObject vtable 0x146978150 slot 74 (+0x250, slot address 0x1469783a0); .rdata contains 3706 aligned qword references to 0x1414cf160.",
            "confirmed", ["0x1414cf160", "0x1414cf580", "0x146978150", "0x1469783a0"],
        ),
        c.claim(
            "object-flag-and-default",
            "ProcessEvent reads the object index at [rcx+0xc], compares against [0x14891bb08] with GUObjectArray pointer at 0x14891bb00, tests UFunction flags with 'test dword [rdi+0xb0], 0x400' at 0x1414cf1d9, calls [rax+0x258]/[rcx+0x260] at 0x1414cf1f1/0x1414cf218, tests 0x8000 at 0x1414cf245, and calls vtable +0x390 at 0x1414cf261.",
            "confirmed", ["0x1414cf190", "0x1414cf195", "0x1414cf1b3", "0x1414cf1ce", "0x1414cf1d9", "0x1414cf1f1", "0x1414cf20e", "0x1414cf245", "0x1414cf261"],
        ),
        c.claim(
            "fframe-invoke",
            "ProcessEvent constructs an FFrame via 0x1414c3280 at 0x1414cf397, tests a second UFunction flag mask 0x400000 at 0x1414cf39c (distinct from the 0x400 test at 0x1414cf1d9), and calls UFunction::Invoke 0x1413ee620 at 0x1414cf496.",
            "confirmed", ["0x1414cf397", "0x1414cf39c", "0x1414cf496", "0x1413ee620"],
            notes="The 0x400 and 0x400000 masks are two separate tests at different addresses; do not conflate them.",
        ),
    ]
    return anchor, c

def build_ufunction_invoke(b: Binary) -> tuple[dict, Ctx]:
    aid = "ufunction_invoke"
    c = Ctx(b, aid)
    anchor = base_anchor(
        c,
        "UFunction::Invoke",
        "reflection",
        0x1413EE620,
        "confirmed",
        "Short leaf function fully decoded from .pdata bytes; every instruction reference is asserted.",
        "UFunction::Invoke 0x1413ee620-0x1413ee6ca loads [UFunction+0x20] at 0x1413ee63a, calls helper 0x1414331e0 at 0x1413ee64c and conditionally 0x1414f3530 at 0x1413ee680, saves the previous FFrame+0x90 value at 0x1413ee688, stores the UFunction pointer into FFrame+0x90 at 0x1413ee692, loads the function pointer from [rbp+0xd8] at 0x1413ee69c, calls it at 0x1413ee6a6, and restores FFrame+0x90 at 0x1413ee6b2.",
    )
    ext = b.function_extent(0x1413EE620)
    c.req(ext is not None and ext["end"] == 0x1413EE6CA and len(ext["fragments"]) == 1, "Invoke extent mismatch")
    fn = b.disasm(0x1413EE620, 0x1413EE6CA)
    c.insn(fn, 0x1413EE63A, "mov", disp=0x20)
    c.call(fn, 0x1413EE64C, 0x1414331E0)
    c.call(fn, 0x1413EE680, 0x1414F3530)
    c.insn(fn, 0x1413EE688, "mov", disp=0x90)
    c.insn(fn, 0x1413EE692, "mov", disp=0x90)
    c.insn(fn, 0x1413EE69C, "mov", disp=0xD8)
    c.insn(fn, 0x1413EE6A6, "call", text="rax")
    c.insn(fn, 0x1413EE6B2, "mov", disp=0x90)
    c.ev("insn", 0x1413EE692, "store UFunction into FFrame+0x90; previous value saved at 0x1413ee688 and restored at 0x1413ee6b2")
    c.ev("insn", 0x1413EE69C, "mov rax, [rbp+0xd8]; call rax at 0x1413ee6a6")
    anchor["function_bounds"] = {
        "start": "0x1413ee620", "end": "0x1413ee6ca", "size": 0xAA,
        "fragments": 1, "pdata_chained": False, "source": ".pdata",
    }
    anchor["functions"] = [
        c.func(0x1413EE620, "UFunction::Invoke", "reflection invoke", end=0x1413EE6CA, fragments=1),
    ]
    anchor["details"] = {
        "ufunction_field_0x20": "[rcx+0x20]",
        "fframe_field_0x90": "temporary UFunction pointer save/restore",
        "call_pointer_offset": "0xd8 (from rbp, presumably UFunction)",
        "helper_calls": ["0x1414331e0", "0x1414f3530"],
    }
    anchor["claims"] = [
        c.claim(
            "invoke-flow",
            "UFunction::Invoke 0x1413ee620-0x1413ee6ca saves FFrame+0x90, stores the UFunction at FFrame+0x90 at 0x1413ee692, calls [rbp+0xd8] at 0x1413ee6a6, and restores FFrame+0x90 at 0x1413ee6b2.",
            "confirmed", ["0x1413ee688", "0x1413ee692", "0x1413ee69c", "0x1413ee6a6", "0x1413ee6b2"],
        ),
        c.claim(
            "invoke-helpers",
            "UFunction::Invoke reads [rcx+0x20] at 0x1413ee63a, calls 0x1414331e0 at 0x1413ee64c, and conditionally calls 0x1414f3530 at 0x1413ee680.",
            "confirmed", ["0x1413ee63a", "0x1413ee64c", "0x1413ee680"],
        ),
    ]
    return anchor, c


GNATIVES_OPCODES = sorted(
    [0, 1, 2, 6, 7, 9, 11, 12, 15]
    + list(range(17, 21)) + [22, 23]
    + list(range(25, 48)) + [49]
    + list(range(51, 58)) + [59, 61, 63]
    + list(range(65, 71)) + [72]
    + list(range(74, 86)) + list(range(90, 102))
    + list(range(103, 110)) + list(range(112, 116))
)

GNATIVES_SELECTED = {
    0: 0x1414D9E70, 1: 0x1414D8CC0, 2: 0x1414D86A0, 6: 0x1414D91B0,
    7: 0x1414D91D0, 9: 0x1414D7CB0, 11: 0x141148E30, 12: 0x1414DA440,
    15: 0x1414D9240, 17: 0x1414D7F00, 18: 0x1414D8040, 19: 0x1414DA310,
    20: 0x1414D9640, 22: 0x1414D89A0, 27: 0x1414DC2F0, 28: 0x1414D8BA0,
    29: 0x1414D8EC0, 30: 0x1414D8BC0, 31: 0x1414DB4D0, 32: 0x1414D8EA0,
    33: 0x1414DA3F0, 34: 0x1414DA840, 72: 0x1414D9E20, 74: 0x141148E30,
    92: 0x1414D7600, 101: 0x1414D76E0, 106: 0x141148E30,
    107: 0x1414D78E0, 112: 0x1414D7DD0, 113: 0x1414D7DC0,
    114: 0x1414D7D80, 115: 0x141148E30,
}


def build_gnatives_script_vm(b: Binary) -> tuple[dict, Ctx]:
    aid = "gnatives_script_vm"
    c = Ctx(b, aid)
    anchor = base_anchor(
        c,
        "GNatives script VM dispatch and registration stubs",
        "script_vm",
        0x1414C0670,
        "probable",
        "The VM dispatch loop, on-disk GNatives table contents, default handler and 91 registration stub bodies are directly observed and confirmed in the binary. The effective post-static-initialization handler table is marked probable because the runtime execution of the static-initializer stubs has not been traced; each stub writes its handler to its slot and only skips the mismatch-opcode write when the prior slot value equals the default.",
        "The script VM loop 0x1414c0670-0x1414c0712 reads a bytecode byte via FFrame+0x20, dispatches opcodes 0..254 through GNatives at 0x148650550 with a special inline path for opcode 0x71, and calls the selected handler via 'mov r9,[rdi+r9*8]; call r9'. On disk all 255 slots contain the default handler 0x1414bfa10; slot 255 is not a pointer. Each of the 91 seven-instruction registration stubs in .text (0x140fa48e0-0x140fa6be0, non-uniform spacing, 84 unique handlers) compares its GNatives slot against default 0x1414bfa10, writes its handler to the slot unconditionally, and writes the opcode to 0x14891b8a8 only if the prior slot value was not default (the 'je +0xa' skips that error write). A .rdata pointer cluster contains 91 stub pointers in 96 positions (5 intervening non-stub pointers).",
    )
    ext = b.function_extent(0x1414C0670)
    c.req(ext is not None and ext["end"] == 0x1414C0712 and len(ext["fragments"]) == 1, "VM dispatch extent mismatch")
    vm = b.disasm(0x1414C0670, 0x1414C0712)
    c.insn(vm, 0x1414C067D, "lea", rip=0x148650550)
    c.insn(vm, 0x1414C0690, "mov")
    c.insn(vm, 0x1414C0693, "mov", disp=0x20)
    c.insn(vm, 0x1414C0697, "movzx")
    c.insn(vm, 0x1414C069B, "lea", disp=1)
    c.insn(vm, 0x1414C069F, "cmp", imm=0x71)
    c.insn(vm, 0x1414C06A3, "jne", target=0x1414C06EF)
    c.insn(vm, 0x1414C06EF, "mov", disp=0x18)
    c.insn(vm, 0x1414C06F3, "mov", disp=0x18)
    c.insn(vm, 0x1414C06F7, "mov")
    c.insn(vm, 0x1414C06FA, "mov", disp=0x20)
    c.insn(vm, 0x1414C06FE, "mov")
    c.insn(vm, 0x1414C0702, "call", text="r9")
    c.insn(vm, 0x1414C0705, "jmp", target=0x1414C0690)
    c.ev("insn", 0x1414C067D, "lea rdi, [rip+...] -> GNatives table 0x148650550")
    c.ev("insn", 0x1414C069F, "cmp r9b, 0x71; special inline opcode 0x71 path; normal path jumps to 0x1414c06ef")
    c.ev("insn", 0x1414C06FE, "mov r9, [rdi+r9*8]; call r9 at 0x1414c0702; loop back jmp 0x1414c0690 at 0x1414c0705")

    table = 0x148650550
    default = 0x1414BFA10
    slots = [b.u64(table + 8 * i) for i in range(256)]
    c.req(slots[:255] == [default] * 255, "GNatives slots 0..254 not all default 0x1414bfa10")
    c.req(slots[255] == 0x800000000F4240, f"GNatives slot 255 {hex(slots[255])} != 0x800000000f4240")
    c.ev("table", table, "GNatives table 0x148650550: 255 slots (opcodes 0..254) all contain default handler 0x1414bfa10 on disk; adjacent slot 255 contains non-pointer 0x800000000f4240")
    c.ev("table", 0x14891B8A8, "GNatives mismatch/registration opcode dword 0x14891b8a8 written by registration stubs when slot != default")

    dext = b.function_extent(default)
    c.req(dext is not None and dext["end"] == 0x1414BFB41 and len(dext["fragments"]) == 1, "default handler extent mismatch")
    dflt = b.disasm(default, 0x1414BFB41)
    for addr, target in [
        (0x1414BFA53, 0x1411F2530), (0x1414BFA70, 0x1411756B0),
        (0x1414BFA7F, 0x1411FDC50), (0x1414BFAA1, 0x1411F0880),
        (0x1414BFAB4, 0x1411E5AD0), (0x1414BFAC7, 0x14115A730),
        (0x1414BFAEE, 0x1411C4430), (0x1414BFAF8, 0x141151540),
        (0x1414BFB02, 0x1411FFD00), (0x1414BFB0F, 0x1412D20C0),
    ]:
        c.call(dflt, addr, target)
    c.ev("insn", 0x1414BFA53, "default handler 0x1414bfa10-0x1414bfb41 calls 10 helpers: 0x1411f2530, 0x1411756b0, 0x1411fdc50, 0x1411f0880, 0x1411e5ad0, 0x14115a730, 0x1411c4430, 0x141151540, 0x1411ffd00, 0x1412d20c0")

    # Byte-pattern scan for the 91 registration stubs (41 bytes, 7 instructions).
    text = b.section(".text")
    raw = b.data[text["raw_off"] : text["raw_off"] + text["raw_size"]]
    stub_offsets = []
    pos = 0
    while True:
        i = raw.find(b"\x48\x8d\x05", pos)
        if i < 0:
            break
        if (
            i + 41 <= len(raw)
            and raw[i + 7 : i + 10] == b"\x48\x39\x05"
            and raw[i + 14 : i + 17] == b"\x48\x8d\x05"
            and raw[i + 21 : i + 24] == b"\x48\x89\x05"
            and raw[i + 28 : i + 30] == b"\x74\x0a"
            and raw[i + 30 : i + 32] == b"\xc7\x05"
            and raw[i + 40] == 0xC3
        ):
            stub_offsets.append(i)
            pos = i + 41
        else:
            pos = i + 1
    stubs = [text["va"] + off for off in stub_offsets]
    c.req(len(stubs) == 91, f"GNatives stub pattern hits {len(stubs)} != 91")
    c.req(stubs[0] == 0x140FA48E0 and stubs[-1] == 0x140FA6BE0, "stub first/last mismatch")
    stub_entries = []
    op_to_handler = {}
    gaps = Counter()
    for idx, stub in enumerate(stubs):
        if idx:
            gaps[stub - stubs[idx - 1]] += 1
        insns = b.disasm(stub, stub + 41)
        c.req(len(insns) == 7, f"stub {hex(stub)} decoded {len(insns)} insns")
        i0, i1, i2, i3, i4, i5, i6 = insns
        c.req(i0.mnemonic == "lea" and rip_targets(i0) == [default], f"stub {hex(stub)} insn0")
        t1 = rip_targets(i1)
        c.req(i1.mnemonic == "cmp" and len(t1) == 1 and "qword ptr" in i1.op_str, f"stub {hex(stub)} insn1")
        slot = t1[0]
        c.req(i2.mnemonic == "lea" and len(rip_targets(i2)) == 1, f"stub {hex(stub)} insn2")
        handler = rip_targets(i2)[0]
        c.req(i3.mnemonic == "mov" and rip_targets(i3) == [slot] and "qword ptr" in i3.op_str, f"stub {hex(stub)} insn3")
        c.req(i4.mnemonic == "je" and imm_target(i4) == stub + 0x28, f"stub {hex(stub)} je")
        c.req(i5.mnemonic == "mov" and rip_targets(i5) == [0x14891B8A8] and "dword ptr" in i5.op_str, f"stub {hex(stub)} insn5")
        c.req(i6.mnemonic == "ret", f"stub {hex(stub)} ret")
        c.req((slot - table) % 8 == 0, f"stub {hex(stub)} unaligned slot {hex(slot)}")
        opcode = (slot - table) // 8
        c.req(0 <= opcode <= 254 and imm_ops(i5) == [opcode], f"stub {hex(stub)} opcode {opcode}")
        c.req(slot == table + 8 * opcode, f"stub {hex(stub)} slot mismatch")
        c.req(text["va"] <= handler < text["va"] + text["vsize"], f"stub {hex(stub)} handler outside .text")
        stub_entries.append({
            "opcode": opcode, "stub": hx(stub), "slot": hx(slot), "handler": hx(handler),
        })
        op_to_handler[str(opcode)] = hx(handler)
    opcodes = sorted(e["opcode"] for e in stub_entries)
    c.req(opcodes == GNATIVES_OPCODES, "GNatives opcode set mismatch")
    unique_handlers = sorted({e["handler"] for e in stub_entries})
    c.req(len(unique_handlers) == 84, f"unique handlers {len(unique_handlers)} != 84")
    by_op = {e["opcode"]: e["handler"] for e in stub_entries}
    for op, handler in GNATIVES_SELECTED.items():
        c.req(by_op.get(op) == hx(handler), f"opcode {op} handler {by_op.get(op)} != {hex(handler)}")
    c.req(stub_entries[0] == {"opcode": 92, "stub": "0x140fa48e0", "slot": hx(table + 8 * 92), "handler": "0x1414d7600"}, "first stub mismatch")
    c.req(sum(gaps.values()) == 90 and gaps.get(0x60, 0) < 90, f"unexpected stub spacing: {dict(gaps)}")
    # Spacing summary as observed: 91 stubs are NOT uniformly 0x60 apart.
    c.ev("pattern", 0x140FA48E0, "91 exact 41-byte registration stubs 0x140fa48e0-0x140fa6be0 (91 opcodes -> 84 unique handlers); template lea default; cmp slot; lea handler; mov slot (unconditional); je +0xa (skip error write when prior slot == default); mov [0x14891b8a8], opcode; ret")
    c.ev("table", 0x148650550, "91 opcodes covered: " + ",".join(str(x) for x in opcodes))
    c.ev("bytes", 0x141148E30, "handler for opcodes 11, 74, 106, 115 is 0x141148e30: bytes c2 00 00 (ret 0), no .pdata entry")

    # .rdata cluster of stub pointers (96 qword positions, 91 stub pointers + 5 non-stub pointers).
    rdata = b.section(".rdata")
    rr = b.read(rdata["va"], rdata["vsize"])
    stub_set = set(stubs)
    rdata_hits = []
    for idx, (val,) in enumerate(struct.iter_unpack("<Q", rr[: len(rr) // 8 * 8])):
        if val in stub_set:
            rdata_hits.append((rdata["va"] + idx * 8, val))
    c.req(len(rdata_hits) == 91, f"rdata stub pointer hits {len(rdata_hits)} != 91")
    c.req(len({v for _, v in rdata_hits}) == 91, "rdata stub pointer not one-to-one with stubs")
    c.req(rdata_hits[0] == (0x1468F4E90, 0x140FA4D60), "rdata first stub pointer mismatch")
    c.req(rdata_hits[-1] == (0x1468F5480, 0x140FA4A60), "rdata last stub pointer mismatch")
    deltas = [rdata_hits[i + 1][0] - rdata_hits[i][0] for i in range(len(rdata_hits) - 1)]
    c.req(deltas.count(0x10) == 89 and deltas.count(0x60) == 1, f"rdata stub pointer spacing {Counter(deltas)}")
    jump_idx = deltas.index(0x60)
    c.req(rdata_hits[jump_idx][0] == 0x1468F53D0 and rdata_hits[jump_idx + 1][0] == 0x1468F5430, "rdata 0x60 gap location mismatch")
    intervening = []
    for addr in range(0x1468F53E0, 0x1468F5430, 0x10):
        val = b.u64(addr)
        c.req(val not in stub_set and val != 0, f"intervening rdata pointer {hex(addr)}")
        intervening.append({"address": hx(addr), "value": hx(val)})
    c.req([x["value"] for x in intervening] == [
        "0x140fa5180", "0x140fa5460", "0x140fa61a0", "0x140fa5860", "0x140fa61e0"
    ], "intervening non-stub pointer values mismatch")
    c.ev("table", 0x1468F4E90, ".rdata stub pointer cluster 0x1468f4e90-0x1468f5480: 91 stub pointers plus 5 intervening 16-byte non-stub pointers at 0x1468f53e0-0x1468f5420 (values 0x140fa5180, 0x140fa5460, 0x140fa61a0, 0x140fa5860, 0x140fa61e0); one 0x60 gap between 0x1468f53d0 and 0x1468f5430, 89 transitions at 0x10")

    anchor["function_bounds"] = {
        "start": "0x1414c0670", "end": "0x1414c0712", "size": 0xA2,
        "fragments": 1, "pdata_chained": False, "source": ".pdata",
    }
    anchor["functions"] = [
        c.func(0x1414C0670, "GNatives VM dispatch loop", "script VM", end=0x1414C0712, fragments=1),
        c.func(0x1414BFA10, "default GNatives handler", "script VM default", end=0x1414BFB41, fragments=1),
        c.func(0x141148E30, "ret 0 placeholder handler", "script VM handler stub", end=0x141148E33,
               absent_pdata=True),
    ]
    anchor["details"] = {
        "gnatives_table": hx(table),
        "table_slots_tested": 256,
        "default_handler": hx(default),
        "default_handler_slot_count": 255,
        "slot_255_non_pointer": hx(slots[255]),
        "opcode_71_special_cmp_addr": "0x1414c069f",
        "registration_stub_count": len(stubs),
        "registration_stub_first": hx(stubs[0]),
        "registration_stub_last": hx(stubs[-1]),
        "unique_handler_count": len(unique_handlers),
        "opcodes": opcodes,
        "stub_spacing_histogram": {hx(k): v for k, v in sorted(gaps.items())},
        "opcode_to_handler": op_to_handler,
        "stubs": stub_entries,
        "rdata_stub_pointer_cluster": {
            "first": hx(rdata_hits[0][0]),
            "last": hx(rdata_hits[-1][0]),
            "stub_pointer_count": len(rdata_hits),
            "gap_0x60_between": ["0x1468f53d0", "0x1468f5430"],
            "intervening_non_stub_pointers": intervening,
        },
    }
    anchor["claims"] = [
        c.claim(
            "vm-dispatch",
            "The VM dispatch loop 0x1414c0670-0x1414c0712 loads GNatives 0x148650550 at 0x1414c067d, reads the opcode via [rdx+0x20] at 0x1414c0693, branches on opcode 0x71 at 0x1414c069f, and dispatches via 'mov r9,[rdi+r9*8]; call r9' at 0x1414c06fe/0x1414c0702.",
            "confirmed", ["0x1414c067d", "0x1414c0693", "0x1414c069f", "0x1414c06fe", "0x1414c0702"],
        ),
        c.claim(
            "ondisk-default-table",
            "On disk, GNatives 0x148650550 slots 0..254 (255 slots) all contain 0x1414bfa10, and slot 255 contains the non-pointer value 0x800000000f4240; default handler 0x1414bfa10-0x1414bfb41 calls ten helpers.",
            "confirmed", ["0x148650550", "0x1414bfa10", "0x1414bfb41"],
        ),
        c.claim(
            "registration-stubs",
            "91 exact 41-byte registration stubs at 0x140fa48e0-0x140fa6be0 encode opcode, GNatives slot and handler (84 unique handlers, opcodes [0,1,2,6,7,9,11,12,15,17-20,22,23,25-47,49,51-57,59,61,63,65-70,72,74-85,90-101,103-109,112-115]); each compares the slot against default 0x1414bfa10, unconditionally writes its handler to the slot, and writes the opcode to 0x14891b8a8 only when the prior slot value was not default ('je +0xa' at stub+0x1c skips that error write).",
            "confirmed", ["0x140fa48e0", "0x140fa6be0", "0x14891b8a8"],
            notes="Stubs are not uniformly spaced; they were found by exact byte-pattern scan. 91 of 96 contiguous .rdata pointer positions point to stubs.",
        ),
        c.claim(
            "effective-handler-map",
            "Installing the stub-encoded handlers as the effective runtime GNatives entries is inferred from static registration stubs; on disk every slot equals default 0x1414bfa10 and each stub would write its handler when run (skipping only the 0x14891b8a8 error write when the prior slot was default), but startup execution of the 91 stubs is not runtime-observed.",
            "probable", ["0x140fa48e0", "0x140fa48fc", "0x148650550", "0x14891b8a8"],
            notes="Static-initializer execution order / runtime slot values were not observed; effective handler mapping depends on the stubs being invoked during startup.",
            status="open",
            next_probe="Trace the startup static initializer / breakpoint at 0x140fa48e0 and dump GNatives 0x148650550 after initialization (or identify the CRT initializer table entry referencing the 0x1468f4e90 stub pointer cluster).",
        ),
        c.claim(
            "rdata-stub-cluster",
            "The .rdata stub pointer cluster 0x1468f4e90-0x1468f5480 holds 91 stub pointers and 5 intervening non-stub pointers (0x140fa5180, 0x140fa5460, 0x140fa61a0, 0x140fa5860, 0x140fa61e0) separated by 89 0x10 steps and one 0x60 gap (0x1468f53d0 -> 0x1468f5430).",
            "confirmed", ["0x1468f4e90", "0x1468f5480", "0x1468f53d0", "0x1468f5430", "0x1468f53e0"],
        ),
    ]
    return anchor, c

def build_fframe_construction(b: Binary) -> tuple[dict, Ctx]:
    aid = "fframe_construction"
    c = Ctx(b, aid)
    anchor = base_anchor(
        c,
        "FFrame constructor",
        "reflection",
        0x1414C3280,
        "confirmed",
        "Single .pdata function fully decoded; vtable, field offsets, TLS index and linked-list manipulation instructions are asserted directly.",
        "FFrame constructor 0x1414c3280-0x1414c3375 calls 0x1412c1900 at 0x1414c32a1, installs vtable 0x1469c2578 at 0x1414c32ab/0x1414c32b4, initializes UFunction/bytecode/outer/parameter fields (offsets 0x10..0xa1, including dword +0x74 = 8), and links the frame into a TLS chain at [TLS+0xbc0] using __tls_index 0x148b732f0, storing the previous head at +0x98 and copying/OR-ing flag byte +0xa1.",
    )
    ext = b.function_extent(0x1414C3280)
    c.req(ext is not None and ext["end"] == 0x1414C3375 and len(ext["fragments"]) == 1, "FFrame ctor extent mismatch")
    fn = b.disasm(0x1414C3280, 0x1414C3375)
    c.call(fn, 0x1414C32A1, 0x1412C1900)
    c.insn(fn, 0x1414C32AB, "lea", rip=0x1469C2578)
    c.insn(fn, 0x1414C32B4, "mov", disp=0)
    for disp in [0x10, 0x18, 0x20, 0x28, 0x30, 0x38, 0x40, 0x68, 0x70,
                 0x74, 0x78, 0x80, 0x88, 0x90, 0x98, 0xA0, 0xA1]:
        c.req(any(disp in mem_disps(x) for x in fn), f"FFrame ctor missing field offset {hex(disp)}")
    c.req(any(x.mnemonic == "mov" and 0x74 in mem_disps(x) and 8 in imm_ops(x) for x in fn),
          "FFrame ctor +0x74 != 8")
    c.insn(fn, 0x1414C32F3, "mov", gs_disp=0x58)
    c.insn(fn, 0x1414C3312, "mov", rip=0x148B732F0)
    c.insn(fn, 0x1414C3318, "mov", imm=0xBC0)
    c.insn(fn, 0x1414C3326, "mov", text="r8")
    c.insn(fn, 0x1414C332A, "mov", text="r8")
    c.insn(fn, 0x1414C3330, disp=0x98)
    c.insn(fn, 0x1414C333C, disp=0xA1)
    c.insn(fn, 0x1414C3343, disp=0xA1)
    c.insn(fn, 0x1414C334F, disp=0xA1)
    c.insn(fn, 0x1414C3355, disp=0xA1)
    c.ev("insn", 0x1414C32AB, "lea vtable 0x1469c2578; store at 0x1414c32b4")
    c.ev("insn", 0x1414C3318, "TLS gs:[0x58] + __tls_index 0x148b732f0; frame chain head at [TLS block + 0xbc0]")
    c.ev("insn", 0x1414C3330, "store previous chain head at FFrame+0x98; copy/OR flag byte +0xa1 at 0x1414c333c..0x1414c3355")
    anchor["function_bounds"] = {
        "start": "0x1414c3280", "end": "0x1414c3375", "size": 0xF5,
        "fragments": 1, "pdata_chained": False, "source": ".pdata",
    }
    anchor["functions"] = [
        c.func(0x1414C3280, "FFrame constructor", "reflection frame setup", end=0x1414C3375, fragments=1),
    ]
    anchor["details"] = {
        "vtable": "0x1469c2578",
        "fields": {
            "+0x10": "param_2/r8", "+0x18": "rdx", "+0x20": "[r8+0x60]",
            "+0x28": "r9", "+0x30": "0", "+0x38": "0", "+0x40": "0",
            "+0x68": "0", "+0x70": "0", "+0x74": "8", "+0x78": "stack arg",
            "+0x80": "0", "+0x88": "stack arg", "+0x90": "0", "+0x98": "previous TLS chain head",
            "+0x9c": "padding/reserved", "+0xa0": "word 0", "+0xa1": "flags byte copied/OR-ed",
        },
        "tls_index_global": "0x148b732f0",
        "tls_block_offset": "0xbc0",
        "helper_call": "0x1412c1900",
    }
    anchor["claims"] = [
        c.claim(
            "fframe-vtable-fields",
            "FFrame constructor 0x1414c3280-0x1414c3375 calls 0x1412c1900 at 0x1414c32a1, installs vtable 0x1469c2578 at 0x1414c32ab/0x1414c32b4, and initializes fields at offsets 0x10,0x18,0x20,0x28,0x30,0x38,0x40,0x68,0x70,0x74(=8),0x78,0x80,0x88,0x90,0x98,0xa0,0xa1.",
            "confirmed", ["0x1414c32a1", "0x1414c32ab", "0x1414c32b4", "0x1414c3318"],
        ),
        c.claim(
            "fframe-tls-chain",
            "FFrame constructor reads gs:[0x58] at 0x1414c32f3 and __tls_index 0x148b732f0 at 0x1414c3312, manipulates the chain head at [TLS+0xbc0] at 0x1414c3326/0x1414c332a, stores the previous head at +0x98 at 0x1414c3330, and copies/ORs flag byte +0xa1 at 0x1414c333c..0x1414c3355.",
            "confirmed", ["0x1414c32f3", "0x1414c3312", "0x1414c3326", "0x1414c332a", "0x1414c3330", "0x1414c333c", "0x1414c3343", "0x1414c334f", "0x1414c3355"],
        ),
    ]
    return anchor, c


def build_fname_construction_pool(b: Binary) -> tuple[dict, Ctx]:
    aid = "fname_construction_pool"
    c = Ctx(b, aid)
    anchor = base_anchor(
        c,
        "FName constructors and FNamePool lookup",
        "fname",
        0x1413027A0,
        "confirmed",
        "All four functions are decoded from .pdata bytes (including the three-fragment wide constructor composite); call targets, globals, limits, hash helper and index masking are asserted directly.",
        "FName ANSI constructor 0x1413027a0-0x141302937 enforces length <= 0x400, lowercases input (case-insensitive 'NONE' compare at 0x1413028be), hashes via 0x1411bd530 at 0x1413028d0 and uses cookie 0x1467ca450; the wide constructor composite 0x141302940-0x141302b4a spans three chained .pdata fragments and lowercases UTF-16 before the same hash helper. FNamePool lookup 0x141312450-0x14131259d selects the ANSI/wide constructor, uses lock/release globals 0x1468f1a18/0x1468f1a10, probes using 0x141301b50, inserts via 0x141301620, and returns the name index masked to 29 bits. Wrapper 0x141304350-0x141304492 converts/validates a name and calls the pool lookup.",
    )
    ext_ansi = b.function_extent(0x1413027A0)
    c.req(ext_ansi is not None and ext_ansi["end"] == 0x141302937 and len(ext_ansi["fragments"]) == 1, "FName ANSI ctor extent mismatch")
    ansi = b.disasm(0x1413027A0, 0x141302937)
    c.insn(ansi, 0x1413027CD, "cmp", imm=0x400)
    c.insn(ansi, 0x1413027D4, "jbe", target=0x141302871)
    c.call(ansi, 0x14130280C, 0x141199C40)
    c.call(ansi, 0x141302858, 0x14125B430)
    c.call(ansi, 0x14130286A, 0x1411C4430)
    c.insn(ansi, 0x1413028B9, "and", imm=0xDFDFDFDF)
    c.insn(ansi, 0x1413028BE, "cmp", imm=0x454E4F4E)
    c.call(ansi, 0x1413028D0, 0x1411BD530)
    c.call(ansi, 0x14130291E, 0x1467CA450)
    c.req(0x146964FC0 in {t for x in ansi for t in rip_targets(x)}, "UnrealNames.cpp ref missing")
    c.req(0x146964F50 in {t for x in ansi for t in rip_targets(x)}, "FName length error ref missing")
    c.req((b.cstr(0x146964FC0) or "").endswith("UnrealNames.cpp"), "UnrealNames.cpp string mismatch")
    c.req((b.cstr(0x146964F50) or "").startswith("FName length is too long"), "FName length error string mismatch")
    c.ev("insn", 0x1413027CD, "cmp r8d, 0x400; jbe at 0x1413027d4 enforces max name length 0x400")
    c.ev("insn", 0x1413028B9, "and eax, 0xdfdfdfdf; cmp eax, 0x454e4f4e detects case-insensitive 'NONE' at 0x1413028b2-0x1413028c3")
    c.ev("insn", 0x1413028D0, "call hash helper 0x1411bd530; cookie 0x1467ca450 at 0x14130291e")
    c.ev("string", 0x146964FC0, "ANSI source path ending UnrealNames.cpp; 0x146964f50 references 'FName length is too long...'")

    ext_wide = b.function_extent(0x141302940)
    c.req(
        ext_wide is not None and ext_wide["end"] == 0x141302B4A
        and [f["end"] for f in ext_wide["fragments"]] == ["0x1413029ec", "0x141302a93", "0x141302b4a"]
        and [f["unwind_flags"] for f in ext_wide["fragments"]] == [3, 4, 4],
        "FName wide ctor chained extent mismatch",
    )
    wide = b.disasm(0x141302940, 0x141302B4A)
    c.call(wide, 0x1413029A1, 0x14125B430)
    c.call(wide, 0x141302ADA, 0x1411BD530)
    c.call(wide, 0x141302B30, 0x1467CA450)
    c.ev("pdata", 0x141302940, "wide ctor composite 0x141302940-0x141302b4a merges 3 chained .pdata fragments ending 0x1413029ec, 0x141302a93, 0x141302b4a (unwind flags 3,4,4)")
    c.ev("insn", 0x141302ADA, "call hash helper 0x1411bd530 (wide buffer, len*2); cookie 0x1467ca450 at 0x141302b30")

    ext_pool = b.function_extent(0x141312450)
    c.req(ext_pool is not None and ext_pool["end"] == 0x14131259D and len(ext_pool["fragments"]) == 1, "FNamePool lookup extent mismatch")
    pool = b.disasm(0x141312450, 0x14131259D)
    c.call(pool, 0x14131248A, 0x1413027A0)
    c.call(pool, 0x141312496, 0x141302940)
    c.rip(pool, 0x1413124BB, 0x1468F1A18)
    c.call(pool, 0x14131253D, 0x141301B50)
    c.insn(pool, 0x141312562, "and", imm=0x1FFFFFFF)
    c.call(pool, 0x141312577, 0x141301620)
    c.rip(pool, 0x14131257F, 0x1468F1A10)
    c.ev("insn", 0x14131248A, "calls ANSI ctor 0x1413027a0; wide ctor 0x141302940 at 0x141312496")
    c.ev("insn", 0x1413124BB, "indirect lock global 0x1468f1a18; release global 0x1468f1a10 at 0x14131257f")
    c.ev("insn", 0x141312562, "and eax, 0x1fffffff returns 29-bit FName index; compare helper 0x141301b50 at 0x14131253d, insert 0x141301620 at 0x141312577")

    ext_wrap = b.function_extent(0x141304350)
    c.req(ext_wrap is not None and ext_wrap["end"] == 0x141304492 and len(ext_wrap["fragments"]) == 1, "FName wrapper extent mismatch")
    wrap = b.disasm(0x141304350, 0x141304492)
    c.call(wrap, 0x141304371, 0x1467D6619)
    c.call(wrap, 0x141304395, 0x141302B50)
    c.rip(wrap, 0x1413043DF, 0x146964618)
    c.call(wrap, 0x141304405, 0x14130ACE0)
    c.call(wrap, 0x141304436, 0x141304920)
    c.call(wrap, 0x14130445A, 0x141312450)
    c.req(b.cstr(0x146964618) == "ERROR_NAME_SIZE_EXCEEDED", "ERROR_NAME_SIZE_EXCEEDED string mismatch")
    c.ev("insn", 0x14130445A, "wrapper 0x141304350 calls pool lookup 0x141312450; calls UnrealNames init 0x141304920 at 0x141304436; references ERROR_NAME_SIZE_EXCEEDED 0x146964618 at 0x1413043df")

    anchor["function_bounds"] = {
        "start": "0x1413027a0", "end": "0x141302937", "size": 0x197,
        "fragments": 1, "pdata_chained": False, "source": ".pdata",
    }
    anchor["functions"] = [
        c.func(0x1413027A0, "FName ANSI constructor", "FName construction", end=0x141302937, fragments=1),
        c.func(0x141302940, "FName wide constructor", "FName construction", end=0x141302B4A, fragments=3),
        c.func(0x141312450, "FNamePool lookup/insert", "name pool", end=0x14131259D, fragments=1),
        c.func(0x141304350, "FName name-conversion wrapper", "name conversion", end=0x141304492, fragments=1),
    ]
    anchor["details"] = {
        "max_name_length": "0x400",
        "none_check": "case-insensitive 'NONE' (0xdfdfdfdf / 0x454e4f4e)",
        "hash_helper": "0x1411bd530",
        "stack_cookie": "0x1467ca450",
        "wide_ctor_fragments": [
            {"start": "0x141302940", "end": "0x1413029ec", "unwind_flags": 3},
            {"start": "0x1413029ec", "end": "0x141302a93", "unwind_flags": 4},
            {"start": "0x141302a93", "end": "0x141302b4a", "unwind_flags": 4},
        ],
        "pool_lock_global": "0x1468f1a18",
        "pool_release_global": "0x1468f1a10",
        "pool_compare_helper": "0x141301b50",
        "pool_insert_helper": "0x141301620",
        "index_mask": "0x1fffffff",
        "source_strings": {"UnrealNames.cpp": "0x146964fc0", "length_error": "0x146964f50", "ERROR_NAME_SIZE_EXCEEDED": "0x146964618"},
    }
    anchor["claims"] = [
        c.claim(
            "ansi-ctor",
            "FName ANSI constructor 0x1413027a0-0x141302937 rejects lengths above 0x400 at 0x1413027cd, compares case-insensitively against 'NONE' at 0x1413028b9/0x1413028be, calls hash helper 0x1411bd530 at 0x1413028d0, and reads cookie 0x1467ca450 at 0x14130291e.",
            "confirmed", ["0x1413027cd", "0x1413028b9", "0x1413028be", "0x1413028d0", "0x14130291e", "0x146964fc0"],
        ),
        c.claim(
            "wide-ctor-composite",
            "The FName wide constructor is the composite function 0x141302940-0x141302b4a spanning three .pdata fragments (0x1413029ec, 0x141302a93, 0x141302b4a; unwind flags 3,4,4), calls 0x14125b430 at 0x1413029a1 and hash helper 0x1411bd530 at 0x141302ada, and reads cookie 0x1467ca450 at 0x141302b30.",
            "confirmed", ["0x141302940", "0x141302b4a", "0x1413029a1", "0x141302ada", "0x141302b30"],
        ),
        c.claim(
            "pool-lookup",
            "FNamePool lookup 0x141312450-0x14131259d calls ANSI ctor 0x1413027a0 at 0x14131248a and wide ctor 0x141302940 at 0x141312496, references lock/release globals 0x1468f1a18/0x1468f1a10 at 0x1413124bb/0x14131257f, compares via 0x141301b50 at 0x14131253d, inserts via 0x141301620 at 0x141312577, and returns index & 0x1fffffff at 0x141312562.",
            "confirmed", ["0x14131248a", "0x141312496", "0x1413124bb", "0x14131253d", "0x141312562", "0x141312577", "0x14131257f"],
        ),
        c.claim(
            "conversion-wrapper",
            "Name-conversion wrapper 0x141304350-0x141304492 calls 0x1467d6619 at 0x141304371, 0x141302b50 at 0x141304395, 0x14130ace0 at 0x141304405, UnrealNames init 0x141304920 at 0x141304436 and FNamePool lookup 0x141312450 at 0x14130445a; it references wide error string 0x146964618 'ERROR_NAME_SIZE_EXCEEDED' at 0x1413043df.",
            "confirmed", ["0x141304371", "0x141304395", "0x1413043df", "0x141304405", "0x141304436", "0x14130445a", "0x146964618"],
        ),
    ]
    return anchor, c

def build_unrealnames_hardcoded_init(b: Binary) -> tuple[dict, Ctx]:
    aid = "unrealnames_hardcoded_init"
    c = Ctx(b, aid)
    anchor = base_anchor(
        c,
        "UnrealNames hardcoded FName initialization",
        "fname",
        0x141304920,
        "confirmed",
        "Full 0x141304920-0x141307e36 function decoded (3037 instructions); call histogram, unique string references, wide strings and table offset are computed and asserted.",
        "Hardcoded-name initializer 0x141304920-0x141307e36 calls FNamePool lookup 0x141312450 241 times (250 direct call instructions total), references 245 unique string targets (241 ASCII and 4 wide), passes 'ExecuteUbergraph' at 0x146963e80, and writes a table/count at [rsi+0x143b8]. Wide diagnostic strings include 'Duplicate hardcoded name', 'DuplicatedHardcodedName', 'UnrealEd', and 'FNamePool.DuplicateHardcodedName'.",
    )
    ext = b.function_extent(0x141304920)
    c.req(ext is not None and ext["end"] == 0x141307E36 and len(ext["fragments"]) == 1, "UnrealNames extent mismatch")
    fn = b.disasm(0x141304920, 0x141307E36)
    c.req(len(fn) == 3037, f"UnrealNames instruction count {len(fn)} != 3037")
    c.req(fn[-1].address + fn[-1].size == 0x141307E36, "UnrealNames last instruction end mismatch")
    calls = [(x.address, call_target(x)) for x in fn if is_call(x) and call_target(x) is not None]
    c.req(len(calls) == 250, f"direct calls {len(calls)} != 250")
    call_hist = Counter(t for _, t in calls)
    expected_hist = {
        0x141312450: 241, 0x1467D6541: 3, 0x1411CDB90: 2,
        0x141301740: 1, 0x1411F0880: 1, 0x1412D35B0: 1, 0x141328630: 1,
    }
    c.req(dict(call_hist) == expected_hist, f"UnrealNames call histogram mismatch: {dict(call_hist)}")
    pool_calls = [a for a, t in calls if t == 0x141312450]
    c.req(pool_calls[0] == 0x141304A72 and pool_calls[-1] == 0x141307D0F, "FNamePool call first/last mismatch")
    c.req(calls[0] == (0x141304953, 0x1467D6541), "first direct call mismatch")
    c.req((0x141304969, 0x1411CDB90) in calls, "first 0x1411cdb90 call mismatch")
    c.call(fn, 0x141307D5A, 0x141301740)
    c.call(fn, 0x141307DEC, 0x1411F0880)
    c.call(fn, 0x141307DF6, 0x1412D35B0)
    c.call(fn, 0x141307E17, 0x141328630)
    c.call(fn, 0x141304969, 0x1411CDB90)
    c.req(any(0x10000 in imm_ops(x) for x in fn[:40]), "initial memset size 0x10000 not present near function head")
    c.ev("insn", 0x141304969, "calls 0x1411cdb90 (2 calls total, first here); memset-like zeroing of 0x10000 bytes early in function")

    refs = set()
    for x in fn:
        for t in rip_targets(x):
            refs.add(t)
    ascii_refs = {}
    wide_refs = {}
    for t in sorted(refs):
        w = b.wstr(t)
        if w is not None:
            wide_refs[t] = w
            continue
        s = b.cstr(t)
        if s is not None:
            ascii_refs[t] = s
    c.req(len(refs) == 245, f"unique RIP refs {len(refs)} != 245")
    c.req(len(ascii_refs) == 241 and len(wide_refs) == 4,
          f"string ref classification ascii={len(ascii_refs)} wide={len(wide_refs)}")
    expected_wide = {
        0x146964388: "Duplicate hardcoded name",
        0x1469643C0: "DuplicatedHardcodedName",
        0x146954AB8: "UnrealEd",
        0x1469643F0: "FNamePool.DuplicateHardcodedName",
    }
    c.req(wide_refs == expected_wide, f"wide refs mismatch: { {hex(k): v for k, v in wide_refs.items()} }")
    c.insn(fn, 0x1413069C0, "lea", rip=0x146963E80)
    c.req(b.cstr(0x146963E80) == "ExecuteUbergraph", "ExecuteUbergraph string mismatch")
    c.insn(fn, 0x141306996, "mov", disp=0x143B8)
    c.ev("pattern", 0x141304920, "250 direct calls, 241 to FNamePool lookup 0x141312450 (first 0x141304a72, last 0x141307d0f); other calls: 0x1467d6541 x3, 0x1411cdb90 x2, 0x141301740, 0x1411f0880, 0x1412d35b0, 0x141328630")
    c.ev("pattern", 0x146954AB8, "245 unique string refs: 241 ASCII + 4 wide (UnrealEd 0x146954ab8; Duplicate hardcoded name 0x146964388; DuplicatedHardcodedName 0x1469643c0; FNamePool.DuplicateHardcodedName 0x1469643f0)")
    c.ev("insn", 0x1413069C0, "lea rax, [0x146963e80] ('ExecuteUbergraph') passed to FNamePool lookup")
    c.ev("insn", 0x141306996, "mov dword ptr [rsi+0x143b8], ecx (hardcoded-name table offset +0x143b8)")

    anchor["function_bounds"] = {
        "start": "0x141304920", "end": "0x141307e36", "size": 0x3516,
        "fragments": 1, "pdata_chained": False, "source": ".pdata",
    }
    anchor["functions"] = [
        c.func(0x141304920, "UnrealNames hardcoded-name initializer", "hardcoded names", end=0x141307E36, fragments=1),
    ]
    anchor["details"] = {
        "instruction_count": len(fn),
        "direct_call_count": len(calls),
        "call_target_histogram": {hx(k): v for k, v in sorted(call_hist.items())},
        "pool_lookup_call_count": len(pool_calls),
        "pool_lookup_first_call": hx(pool_calls[0]),
        "pool_lookup_last_call": hx(pool_calls[-1]),
        "unique_rip_ref_count": len(refs),
        "ascii_string_ref_count": len(ascii_refs),
        "wide_string_ref_count": len(wide_refs),
        "wide_string_refs": {hx(k): v for k, v in wide_refs.items()},
        "execute_ubergraph_string": "0x146963e80",
        "hardcoded_table_offset": "0x143b8",
    }
    anchor["claims"] = [
        c.claim(
            "call-histogram",
            "UnrealNames initializer 0x141304920-0x141307e36 contains 3037 instructions and 250 direct calls: 241 to FNamePool lookup 0x141312450 (first 0x141304a72, last 0x141307d0f), 3 to 0x1467d6541, 2 to 0x1411cdb90, and one each to 0x141301740, 0x1411f0880, 0x1412d35b0, 0x141328630.",
            "confirmed", ["0x141304920", "0x141307e36", "0x141304a72", "0x141307d0f", "0x141304969"],
        ),
        c.claim(
            "string-refs",
            "UnrealNames initializer has 245 unique RIP-relative string targets: 241 ASCII strings and 4 wide strings at 0x146964388 ('Duplicate hardcoded name'), 0x1469643c0 ('DuplicatedHardcodedName'), 0x146954ab8 ('UnrealEd') and 0x1469643f0 ('FNamePool.DuplicateHardcodedName').",
            "confirmed", ["0x146964388", "0x1469643c0", "0x146954ab8", "0x1469643f0"],
        ),
        c.claim(
            "ubergraph-table",
            "UnrealNames initializer passes the ANSI string 0x146963e80 ('ExecuteUbergraph') via lea at 0x1413069c0 and writes a dword at [rsi+0x143b8] at 0x141306996.",
            "confirmed", ["0x1413069c0", "0x146963e80", "0x141306996"],
        ),
    ]
    return anchor, c


def build_uobject_lifetime_allocation(b: Binary) -> tuple[dict, Ctx]:
    aid = "uobject_lifetime_allocation"
    c = Ctx(b, aid)
    anchor = base_anchor(
        c,
        "UObject lifetime, NewObject and static construction",
        "uobject",
        0x1413912E0,
        "confirmed",
        "Function bounds and every call/store are read from the binary; 0x141148e30 is verified as bytes c2 00 00 (ret 0, 3 bytes) with no .pdata entry and 0x144d37880 is linearly decoded (no .pdata entry).",
        "UObject deleting destructor 0x1413912e0-0x141391338 installs vtable 0x146978150, calls leaf helper 0x1414c4f90 at 0x1413912f9 (three instructions that install vtable 0x1469b4f68 at [rcx]), tests flags 1 and 4, and calls either 0x144d37880 at 0x14139130d or 0x141148e30 at 0x141391325 (0x141148e30 is 'ret 0', bytes c2 00 00, no .pdata). 0x144d37880 dispatches through global 0x148842e50 vtable+0x48. NewObject wrapper 0x14138b180-0x14138b263 calls 0x1414ec840, 0x1414e9aa0 and construction helper 0x1414fdda0; helper 0x1414fdda0-0x1414fdf1d calls lookup 0x1414fd450 and invokes a callback loaded from [rbp+0xb0].",
    )
    ext_dtor = b.function_extent(0x1413912E0)
    c.req(ext_dtor is not None and ext_dtor["end"] == 0x141391338 and len(ext_dtor["fragments"]) == 1, "dtor extent mismatch")
    dtor = b.disasm(0x1413912E0, 0x141391338)
    c.insn(dtor, 0x1413912EA, "lea", rip=0x146978150)
    c.insn(dtor, 0x1413912F3, "mov", disp=0)
    c.call(dtor, 0x1413912F9, 0x1414C4F90)
    c.insn(dtor, 0x1413912FE, "test", imm=1)
    c.insn(dtor, 0x141391307, "test", imm=4)
    c.call(dtor, 0x14139130D, 0x144D37880)
    c.call(dtor, 0x141391325, 0x141148E30)
    c.req(any(x.mnemonic == "mov" and 0x28 in imm_ops(x) for x in dtor), "dtor edx=0x28 setup missing")
    c.ev("insn", 0x1413912EA, "deleting destructor installs UObject vtable 0x146978150; calls leaf helper 0x1414c4f90 at 0x1413912f9")
    c.ev("insn", 0x1413912FE, "test dil,1 at 0x1413912fe and test dil,4 at 0x141391307; calls 0x144d37880 at 0x14139130d or 0x141148e30 at 0x141391325 (edx=0x28)")

    c.req(0x1414C4F90 not in b.pdata, "0x1414c4f90 unexpectedly has .pdata")
    body = b.disasm(0x1414C4F90, 0x1414C4F9B)
    c.req(len(body) == 3, f"0x1414c4f90 insn count {len(body)} != 3")
    c.insn(body, 0x1414C4F90, "lea", rip=0x1469B4F68)
    c.insn(body, 0x1414C4F97, "mov", disp=0)
    c.insn(body, 0x1414C4F9A, "ret")
    c.ev("insn", 0x1414C4F90, "leaf helper 0x1414c4f90 (no .pdata): lea rax -> 0x1469b4f68; mov [rcx], rax at 0x1414c4f97; ret at 0x1414c4f9a")

    c.req(0x141148E30 not in b.pdata, "0x141148e30 unexpectedly has .pdata")
    c.req(b.read(0x141148E30, 3) == b"\xc2\x00\x00", "0x141148e30 is not c2 00 00 (ret 0)")
    ret_insns = b.disasm(0x141148E30, 0x141148E33)
    c.req(len(ret_insns) == 1 and ret_insns[0].mnemonic == "ret", "0x141148e30 disasm not single ret 0")
    c.ev("bytes", 0x141148E30, "0x141148e30 is bytes c2 00 00 (ret 0, 3 bytes) with no .pdata entry (used as deallocation callback)")

    c.req(0x144D37880 not in b.pdata, "0x144d37880 unexpectedly has .pdata")
    free_fn = b.disasm(0x144D37880, 0x144D378A3)
    c.req(len(free_fn) == 10, f"0x144d37880 insn count {len(free_fn)} != 10")
    c.insn(free_fn, 0x144D37880, "test", text="rcx, rcx")
    c.insn(free_fn, 0x144D37883, "je", target=0x144D378A2)
    c.insn(free_fn, 0x144D37885, "mov", rip=0x148842E50)
    c.insn(free_fn, 0x144D3788F, "je", target=0x1411C44F0)
    c.insn(free_fn, 0x144D3789E, "jmp", disp=0x48)
    c.insn(free_fn, 0x144D378A2, "ret")
    c.ev("insn", 0x144D37885, "0x144d37880 loads global 0x148842e50, jumps to 0x1411c44f0 if null, else jmp qword ptr [rax+0x48] at 0x144d3789e")

    ext_new = b.function_extent(0x14138B180)
    c.req(ext_new is not None and ext_new["end"] == 0x14138B263 and len(ext_new["fragments"]) == 1, "NewObject extent mismatch")
    newobj = b.disasm(0x14138B180, 0x14138B263)
    c.insn(newobj, 0x14138B192, "mov", rip=0x1487EEE00)
    c.call(newobj, 0x14138B1D4, 0x1414EC840)
    c.call(newobj, 0x14138B1E1, 0x1414E9AA0)
    c.call(newobj, 0x14138B214, 0x1414FDDA0)
    c.insn(newobj, 0x14138B23B, "call", disp=0x10)
    c.call(newobj, 0x14138B24C, 0x1467CA450)
    c.ev("insn", 0x14138B214, "call construction helper 0x1414fdda0; earlier calls 0x1414ec840 at 0x14138b1d4 and 0x1414e9aa0 at 0x14138b1e1")

    ext_sc = b.function_extent(0x1414FDDA0)
    c.req(ext_sc is not None and ext_sc["end"] == 0x1414FDF1D and len(ext_sc["fragments"]) == 1, "StaticConstruct extent mismatch")
    sc = b.disasm(0x1414FDDA0, 0x1414FDF1D)
    for addr, target in [
        (0x1414FDE0C, 0x1414CAEC0), (0x1414FDE1D, 0x141504D50),
        (0x1414FDE40, 0x1411C4930), (0x1414FDE97, 0x1414FD450),
        (0x1414FDEBA, 0x1414E9420), (0x1414FDECC, 0x1414E9ED0),
        (0x1414FDED8, 0x1414137E0),
    ]:
        c.call(sc, addr, target)
    c.insn(sc, 0x1414FDEA5, "mov", disp=0xB0)
    c.insn(sc, 0x1414FDEC2, "call", text="rbx")
    c.insn(sc, 0x1414FDEE7, "call", disp=0x10)
    c.call(sc, 0x1414FDEFC, 0x1467CA450)
    c.ev("insn", 0x1414FDEC2, "indirect call rbx after mov rbx,[rbp+0xb0] at 0x1414fdea5; lookup 0x1414fd450 called at 0x1414fde97; later indirect call [rdx+0x10] at 0x1414fdee7")

    anchor["function_bounds"] = {
        "start": "0x1413912e0", "end": "0x141391338", "size": 0x58,
        "fragments": 1, "pdata_chained": False, "source": ".pdata",
    }
    anchor["functions"] = [
        c.func(0x1413912E0, "UObject deleting destructor", "uobject destruction", end=0x141391338, fragments=1),
        c.func(0x1414C4F90, "secondary vtable install leaf", "uobject destruction",
               end=0x1414C4F9B, absent_pdata=True),
        c.func(0x141148E30, "ret 0 deallocation callback", "deallocation stub", end=0x141148E33, absent_pdata=True),
        c.func(0x144D37880, "free dispatch helper", "deallocation dispatch", end=0x144D378A3, absent_pdata=True),
        c.func(0x14138B180, "NewObject wrapper", "object allocation", end=0x14138B263, fragments=1),
        c.func(0x1414FDDA0, "static construction helper", "object construction", end=0x1414FDF1D, fragments=1),
    ]
    anchor["details"] = {
        "uobject_vtable": "0x146978150",
        "secondary_vtable_leaf": "0x1414c4f90 -> vtable 0x1469b4f68",
        "deallocation_helpers": {
            "0x141148e30": "bytes c2 00 00 (ret 0), no .pdata",
            "0x144d37880": "loads global 0x148842e50; if non-null, jmp qword ptr [rax+0x48]; no .pdata",
        },
        "newobject_calls": ["0x1414ec840", "0x1414e9aa0", "0x1414fdda0"],
        "static_construct_calls": [
            "0x1414caec0", "0x141504d50", "0x1411c4930", "0x1414fd450",
            "0x1414e9420", "call rbx ([rbp+0xb0])", "0x1414e9ed0",
            "0x1414137e0", "call [rdx+0x10]",
        ],
        "stack_cookie": "0x1467ca450",
    }
    anchor["claims"] = [
        c.claim(
            "deleting-dtor",
            "UObject deleting destructor 0x1413912e0-0x141391338 installs vtable 0x146978150 at 0x1413912ea, calls leaf 0x1414c4f90 at 0x1413912f9 (installs vtable 0x1469b4f68), tests flags 1 and 4 at 0x1413912fe/0x141391307, and calls 0x144d37880 at 0x14139130d or 0x141148e30 at 0x141391325.",
            "confirmed", ["0x1413912ea", "0x1413912f9", "0x1413912fe", "0x141391307", "0x14139130d", "0x141391325"],
        ),
        c.claim(
            "ret-and-free-helpers",
            "0x141148e30 is bytes c2 00 00 ('ret 0') with no .pdata entry; 0x144d37880 (also no .pdata entry) tests rcx, loads global 0x148842e50, jumps to 0x1411c44f0 when null, otherwise tail-jumps through [rax+0x48] at 0x144d3789e.",
            "confirmed", ["0x141148e30", "0x144d37880", "0x144d37885", "0x144d3789e"],
        ),
        c.claim(
            "newobject-wrapper",
            "NewObject wrapper 0x14138b180-0x14138b263 calls 0x1414ec840 at 0x14138b1d4, 0x1414e9aa0 at 0x14138b1e1, construction helper 0x1414fdda0 at 0x14138b214, an indirect call through [rdx+0x10] at 0x14138b23b, and references cookie 0x1467ca450 at 0x14138b24c.",
            "confirmed", ["0x14138b180", "0x14138b263", "0x14138b1d4", "0x14138b1e1", "0x14138b214", "0x14138b23b", "0x14138b24c"],
        ),
        c.claim(
            "static-construct",
            "Construction helper 0x1414fdda0-0x1414fdf1d calls 0x1414fd450 at 0x1414fde97, loads a callback from [rbp+0xb0] at 0x1414fdea5 and calls it via rbx at 0x1414fdec2, then calls 0x1414e9ed0 at 0x1414fdecc, 0x1414137e0 at 0x1414fded8, and [rdx+0x10] at 0x1414fdee7.",
            "confirmed", ["0x1414fdda0", "0x1414fdf1d", "0x1414fde97", "0x1414fdea5", "0x1414fdec2", "0x1414fdecc", "0x1414fded8", "0x1414fdee7"],
        ),
    ]
    return anchor, c

def build_static_find_object(b: Binary) -> tuple[dict, Ctx]:
    aid = "static_find_object"
    c = Ctx(b, aid)
    anchor = base_anchor(
        c,
        "StaticFindObjectFast wrapper and internal lookup",
        "reflection",
        0x141500380,
        "confirmed",
        "Both functions are decoded from .pdata bytes, including the three-fragment implementation composite; guards, source-line constants, helper calls and string refs are asserted.",
        "StaticFindObjectFast wrapper 0x141500380-0x141500436 checks serializing/GC guards with source lines 0x217/0x218 and calls 0x1414cd5b0, 0x14125b430, 0x141419860, 0x141474ff0, 0x1414f2380, then implementation 0x1415004e0 at 0x141500416. The implementation 0x1415004e0-0x141500a30 spans three chained .pdata fragments, checks guards, probes GUObjectArray hash buckets (offset 0x68, entry stride 0x20, inline global 0x14891bda8), and calls helpers 0x1414e9830, 0x1414f7fa0, 0x1411c4430 and 0x14141a2a0.",
    )
    ext_w = b.function_extent(0x141500380)
    c.req(ext_w is not None and ext_w["end"] == 0x141500436 and len(ext_w["fragments"]) == 1, "StaticFind wrapper extent mismatch")
    wrap = b.disasm(0x141500380, 0x141500436)
    c.call(wrap, 0x1415003A8, 0x1414CD5B0)
    c.call(wrap, 0x1415003C4, 0x14125B430)
    c.call(wrap, 0x1415003C9, 0x141419860)
    c.call(wrap, 0x1415003EA, 0x141474FF0)
    c.call(wrap, 0x1415003F5, 0x1414F2380)
    c.call(wrap, 0x141500416, 0x1415004E0)
    c.req(any(0x217 in imm_ops(x) for x in wrap), "wrapper source line 0x217 missing")
    c.req(any(0x218 in imm_ops(x) for x in wrap), "wrapper source line 0x218 missing")
    c.req(len(refs_to(wrap, 0x1469C6130)) > 0 and len(refs_to(wrap, 0x1469C6180)) > 0 and len(refs_to(wrap, 0x1469C61E0)) > 0,
          "StaticFind guard strings not referenced")
    c.req((b.cstr(0x1469C6130) or "").startswith("Illegal call to StaticFindObjectFast() while serializing"), "serializing guard string mismatch")
    c.req((b.cstr(0x1469C6180) or "").endswith("UObjectGlobals.cpp"), "source path string mismatch")
    c.req((b.cstr(0x1469C61E0) or "").startswith("Illegal call to StaticFindObjectFast() while garbage collecting"), "GC guard string mismatch")
    c.ev("insn", 0x141500416, "wrapper calls implementation 0x1415004e0; guard strings at 0x1469c6130/0x1469c6180/0x1469c61e0 and line constants 0x217/0x218")
    c.ev("insn", 0x1415003EA, "calls 0x141474ff0 and 0x1414f2380 (context lookup helpers) before implementation call")

    ext_i = b.function_extent(0x1415004E0)
    c.req(
        ext_i is not None and ext_i["end"] == 0x141500A30
        and [f["end"] for f in ext_i["fragments"]] == ["0x1415004fe", "0x141500a02", "0x141500a30"]
        and [f["unwind_flags"] for f in ext_i["fragments"]] == [3, 4, 4],
        "StaticFind impl chained extent mismatch",
    )
    impl = b.disasm(0x1415004E0, 0x141500A30)
    c.call(impl, 0x14150052B, 0x141474FF0)
    c.call(impl, 0x141500570, 0x141419860)
    c.call(impl, 0x141500731, 0x141419860)
    c.call(impl, 0x141500579, 0x1411CD1C0)
    c.call(impl, 0x14150073A, 0x1411CD1C0)
    for addr in [0x14150058D, 0x1415006F4, 0x14150074E, 0x1415009AD]:
        c.insn(impl, addr, "call", indirect_call=True)
    c.call(impl, 0x141500704, 0x1414E9830)
    c.call(impl, 0x14150095B, 0x1414F7FA0)
    c.call(impl, 0x1415009C0, 0x1411C4430)
    c.call(impl, 0x141500A0E, 0x14141A2A0)
    c.call(impl, 0x141500A21, 0x1467CA450)
    for disp in [0xC0, 0xB0, 0x78, 0x68, 0x20]:
        c.req(any(disp in mem_disps(x) for x in impl), f"StaticFind impl missing mem disp {hex(disp)}")
    c.req(len(refs_to(impl, 0x14891BDA8)) > 0, "inline GUObjectArray global 0x14891bda8 not referenced")
    c.req(any(x.mnemonic == "shl" and 5 in imm_ops(x) for x in impl), "entry stride shl 5 not present")
    c.ev("insn", 0x141500704, "calls 0x1414e9830; guard calls 0x141419860/0x1411cd1c0; indirect calls at 0x14150058d, 0x1415006f4, 0x14150074e, 0x1415009ad")
    c.ev("pattern", 0x1415004E0, "GUObjectArray bucket walk uses offsets 0xc0/0xb0/0x78/0x68, entry stride 0x20 (shl 5), inline global 0x14891bda8")
    c.ev("pdata", 0x1415004E0, "impl composite 0x1415004e0-0x141500a30 merges 3 chained .pdata fragments ending 0x1415004fe, 0x141500a02, 0x141500a30 (unwind flags 3,4,4)")

    anchor["function_bounds"] = {
        "start": "0x141500380", "end": "0x141500436", "size": 0xB6,
        "fragments": 1, "pdata_chained": False, "source": ".pdata",
    }
    anchor["functions"] = [
        c.func(0x141500380, "StaticFindObjectFast wrapper", "object lookup", end=0x141500436, fragments=1),
        c.func(0x1415004E0, "StaticFindObjectFast internal implementation", "object lookup", end=0x141500A30, fragments=3),
    ]
    anchor["details"] = {
        "wrapper_function": "0x141500380",
        "impl_function": "0x1415004e0",
        "impl_fragments": [
            {"start": "0x1415004e0", "end": "0x1415004fe", "unwind_flags": 3},
            {"start": "0x1415004fe", "end": "0x141500a02", "unwind_flags": 4},
            {"start": "0x141500a02", "end": "0x141500a30", "unwind_flags": 4},
        ],
        "guard_source_lines": {"serializing": "0x217", "garbage_collecting": "0x218"},
        "guard_strings": {
            "0x1469c6130": "Illegal call to StaticFindObjectFast() while serializing object data!",
            "0x1469c6180": "UObjectGlobals.cpp source path",
            "0x1469c61e0": "Illegal call to StaticFindObjectFast() while garbage collecting!",
        },
        "helper_calls": [
            "0x1414cd5b0", "0x14125b430", "0x141419860", "0x141474ff0",
            "0x1414f2380", "0x1411cd1c0", "0x1414e9830", "0x1414f7fa0",
            "0x1411c4430", "0x14141a2a0",
        ],
        "guobjectarray_inline_global": "0x14891bda8",
        "entry_stride": "0x20",
        "cookie": "0x1467ca450",
    }
    anchor["claims"] = [
        c.claim(
            "wrapper",
            "StaticFindObjectFast wrapper 0x141500380-0x141500436 enforces serializing and GC guard messages (0x1469c6130/0x1469c6180/0x1469c61e0, source lines 0x217/0x218), calls 0x1414cd5b0 at 0x1415003a8, 0x14125b430 at 0x1415003c4, 0x141419860 at 0x1415003c9, 0x141474ff0 at 0x1415003ea, 0x1414f2380 at 0x1415003f5, and implementation 0x1415004e0 at 0x141500416.",
            "confirmed", ["0x141500380", "0x141500436", "0x1415003a8", "0x1415003c4", "0x1415003c9", "0x1415003ea", "0x1415003f5", "0x141500416", "0x1469c6130"],
        ),
        c.claim(
            "impl-composite-guards",
            "StaticFindObjectFast internal implementation is the composite 0x1415004e0-0x141500a30 over three .pdata fragments (0x1415004fe, 0x141500a02, 0x141500a30; flags 3,4,4); it calls 0x141474ff0 at 0x14150052b, 0x141419860 at 0x141500570/0x141500731, 0x1411cd1c0 at 0x141500579/0x14150073a, and has indirect calls at 0x14150058d, 0x1415006f4, 0x14150074e, 0x1415009ad.",
            "confirmed", ["0x1415004e0", "0x141500a30", "0x14150052b", "0x141500570", "0x141500731", "0x141500579", "0x14150073a", "0x14150058d"],
        ),
        c.claim(
            "bucket-walk",
            "StaticFindObjectFast implementation walks GUObjectArray buckets using offsets 0xc0/0xb0/0x78/0x68, 0x20-byte entry stride (shl 5), inline global 0x14891bda8, and calls 0x1414e9830 at 0x141500704, 0x1414f7fa0 at 0x14150095b, 0x1411c4430 at 0x1415009c0 and 0x14141a2a0 at 0x141500a0e.",
            "confirmed", ["0x141500704", "0x14150095b", "0x1415009c0", "0x141500a0e", "0x14891bda8"],
        ),
    ]
    return anchor, c


def build_class_registration_umg(b: Binary) -> tuple[dict, Ctx]:
    aid = "class_registration_umg"
    c = Ctx(b, aid)
    anchor = base_anchor(
        c,
        "UClass registration wrapper and implementation",
        "reflection",
        0x1413EC640,
        "confirmed",
        "Wrapper and implementation are decoded in full from .pdata bytes; allocation size/type, vtable, field init and callback calls are asserted.",
        "Class registration wrapper 0x1413ec640-0x1413ec6d4 calls implementation 0x1413e1240 at 0x1413ec6c7. Implementation 0x1413e1240-0x1413e14de allocates 0x210 bytes via 0x1414c6910 with type descriptor 0x14891b624, installs UClass vtable 0x14698e8f8, initializes fields (including dword +0x15c = 0x80), calls 0x141304720 twice and helpers 0x1413e4a30, 0x1413f6e20, 0x14141a2a0, 0x1413efe90, 0x1414cfd30, plus three indirect callbacks.",
    )
    ext_w = b.function_extent(0x1413EC640)
    c.req(ext_w is not None and ext_w["end"] == 0x1413EC6D4 and len(ext_w["fragments"]) == 1, "class reg wrapper extent mismatch")
    wrap = b.disasm(0x1413EC640, 0x1413EC6D4)
    c.call(wrap, 0x1413EC6C7, 0x1413E1240)
    c.ev("insn", 0x1413EC6C7, "wrapper 0x1413ec640 calls registration implementation 0x1413e1240")

    ext_i = b.function_extent(0x1413E1240)
    c.req(ext_i is not None and ext_i["end"] == 0x1413E14DE and len(ext_i["fragments"]) == 1, "class reg impl extent mismatch")
    impl = b.disasm(0x1413E1240, 0x1413E14DE)
    c.insn(impl, 0x1413E1267, "lea", rip=0x14891B624)
    c.insn(impl, 0x1413E1276, "mov", imm=0x210)
    c.insn(impl, 0x1413E127B, "mov", imm=8)
    c.call(impl, 0x1413E1281, 0x1414C6910)
    c.call(impl, 0x1413E12AD, 0x1413E4A30)
    c.insn(impl, 0x1413E12BA, "lea", rip=0x14698E8F8)
    c.insn(impl, 0x1413E12C9, "mov")
    c.req(len(calls_to(impl, 0x141304720)) == 2, "expected 2 calls to 0x141304720")
    c.insn(impl, 0x1413E1384, "mov", disp=0x15C, imm=0x80)
    c.insn(impl, 0x1413E1448, "lea", rip=0x1413F6E20)
    c.call(impl, 0x1413E1463, 0x1413F6E20)
    c.insn(impl, 0x1413E146A, "call", text="r8")
    c.call(impl, 0x1413E147E, 0x14141A2A0)
    c.insn(impl, 0x1413E1494, "lea", rip=0x1413EFE90)
    c.call(impl, 0x1413E14A0, 0x1413EFE90)
    c.insn(impl, 0x1413E14A7, "call", text="rdx")
    c.insn(impl, 0x1413E14AC, "lea", rip=0x1413F7500)
    c.call(impl, 0x1413E14B9, 0x1414CFD30)
    c.insn(impl, 0x1413E14C3, "call", text="rsi")
    c.ev("insn", 0x1413E1281, "allocates 0x210 bytes via 0x1414c6910 with type descriptor 0x14891b624, alignment 8")
    c.ev("insn", 0x1413E12BA, "installs UClass vtable 0x14698e8f8 (lea at 0x1413e12ba, store at 0x1413e12c9)")
    c.ev("insn", 0x1413E1384, "initializes dword [rdi+0x15c] = 0x80 (class flags field initialization)")
    c.ev("insn", 0x1413E1463, "calls 0x1413e4a30 at 0x1413e12ad, 0x1413f6e20 at 0x1413e1463, 0x14141a2a0 at 0x1413e147e, 0x1413efe90 at 0x1413e14a0, 0x1414cfd30 at 0x1413e14b9; indirect callbacks at 0x1413e146a, 0x1413e14a7, 0x1413e14c3")

    anchor["function_bounds"] = {
        "start": "0x1413ec640", "end": "0x1413ec6d4", "size": 0x94,
        "fragments": 1, "pdata_chained": False, "source": ".pdata",
    }
    anchor["functions"] = [
        c.func(0x1413EC640, "class registration wrapper", "class registration", end=0x1413EC6D4, fragments=1),
        c.func(0x1413E1240, "class registration implementation", "class registration", end=0x1413E14DE, fragments=1),
    ]
    anchor["details"] = {
        "wrapper": "0x1413ec640",
        "implementation": "0x1413e1240",
        "allocation_size": "0x210",
        "allocator": "0x1414c6910",
        "allocator_type_descriptor": "0x14891b624",
        "allocator_alignment": 8,
        "uclass_vtable": "0x14698e8f8",
        "flags_field_0x15c": "0x80",
        "helper_calls": [
            "0x1413e4a30", "0x141304720 (x2)", "0x1413f6e20", "0x14141a2a0",
            "0x1413efe90", "0x1414cfd30",
        ],
        "indirect_callbacks": ["0x1413e146a (r8)", "0x1413e14a7 (rdx)", "0x1413e14c3 (rsi)"],
    }
    anchor["claims"] = [
        c.claim(
            "wrapper-impl",
            "0x1413ec640-0x1413ec6d4 is a wrapper that calls class registration implementation 0x1413e1240 at 0x1413ec6c7.",
            "confirmed", ["0x1413ec640", "0x1413ec6c7", "0x1413e1240"],
        ),
        c.claim(
            "impl-allocation-vtable",
            "Class registration implementation 0x1413e1240-0x1413e14de allocates 0x210 bytes via 0x1414c6910 at 0x1413e1281 with type descriptor 0x14891b624 and alignment 8, installs UClass vtable 0x14698e8f8 at 0x1413e12ba/0x1413e12c9, and initializes dword [rdi+0x15c] = 0x80 at 0x1413e1384.",
            "confirmed", ["0x1413e1267", "0x1413e1281", "0x1413e12ba", "0x1413e12c9", "0x1413e1384"],
        ),
        c.claim(
            "impl-callbacks",
            "Class registration implementation calls 0x1413e4a30 at 0x1413e12ad, 0x141304720 twice, 0x1413f6e20 at 0x1413e1463, 0x14141a2a0 at 0x1413e147e, 0x1413efe90 at 0x1413e14a0, 0x1414cfd30 at 0x1413e14b9, and makes indirect calls r8/rdx/rsi at 0x1413e146a/0x1413e14a7/0x1413e14c3.",
            "confirmed", ["0x1413e12ad", "0x1413e1463", "0x1413e147e", "0x1413e14a0", "0x1413e14b9", "0x1413e146a", "0x1413e14a7", "0x1413e14c3"],
        ),
    ]
    return anchor, c


def build_native_function_binding(b: Binary) -> tuple[dict, Ctx]:
    aid = "native_function_binding"
    c = Ctx(b, aid)
    anchor = base_anchor(
        c,
        "Native function registration and table binder",
        "reflection",
        0x1413EFEB0,
        "confirmed",
        "Registration function and three-fragment binder composite are decoded from .pdata bytes; vector field offsets, growth helper, row stride and append stores are asserted.",
        "Native function registration 0x1413efeb0-0x1413eff1b converts an FName via 0x141304350 at 0x1413efec5 and appends a 16-byte {FName, function pointer} entry to the UClass native-function vector at UClass+0x1f8 (count +0x200, capacity +0x204), growing via 0x14113f360 when full. Table binder 0x1413eff20-0x1413f00ea spans three chained .pdata fragments, iterates 16-byte {name, fn} lookup rows, converts names, grows the same vector via 0x14113f360 at 0x1413f005b, and stores each {FName, fn} pair at base+count*16.",
    )
    ext_r = b.function_extent(0x1413EFEB0)
    c.req(ext_r is not None and ext_r["end"] == 0x1413EFF1B and len(ext_r["fragments"]) == 1, "native register extent mismatch")
    reg = b.disasm(0x1413EFEB0, 0x1413EFF1B)
    c.call(reg, 0x1413EFEC5, 0x141304350)
    c.insn(reg, 0x1413EFECA, "mov", disp=0x200)
    c.insn(reg, 0x1413EFED0, "lea", disp=0x204)
    c.req(any(0x810 in imm_ops(x) for x in reg), "vector growth size 0x810 missing in registration function")
    c.call(reg, 0x1413EFEE8, 0x14113F360)
    c.insn(reg, 0x1413EFEF8, "mov")
    c.insn(reg, 0x1413EFF0E, "mov", disp=0)
    c.insn(reg, 0x1413EFF11, "mov", disp=8)
    c.req(any(0x1F8 in mem_disps(x) for x in reg), "UClass+0x1f8 vector base not referenced")
    c.ev("insn", 0x1413EFEB0, "native function registration converts FName via 0x141304350 at 0x1413efec5; vector count [rbx+0x200], capacity [rbx+0x204], base [rbx+0x1f8], growth 0x14113f360 at 0x1413efee8")
    c.ev("insn", 0x1413EFF0E, "appends {FName qword at 0x1413eff0e, fn ptr r8 at 0x1413eff11}; increments count at 0x1413efef8")

    ext_b = b.function_extent(0x1413EFF20)
    c.req(
        ext_b is not None and ext_b["end"] == 0x1413F00EA
        and [f["end"] for f in ext_b["fragments"]] == ["0x1413eff55", "0x1413f00d0", "0x1413f00ea"]
        and [f["unwind_flags"] for f in ext_b["fragments"]] == [3, 4, 4],
        "native binder chained extent mismatch",
    )
    binder = b.disasm(0x1413EFF20, 0x1413F00EA)
    c.insn(binder, 0x1413EFF3E, "mov")
    c.insn(binder, 0x1413EFF41, "movsxd", disp=8)
    c.insn(binder, 0x1413EFF45, "shl", imm=4)
    c.insn(binder, 0x1413EFF5F, "lea", disp=0x1F8)
    c.insn(binder, 0x1413EFF80, "mov")
    c.insn(binder, 0x1413EFF83, "mov", disp=8)
    c.call(binder, 0x1413EFF9B, 0x1467D6619)
    c.call(binder, 0x1413EFFAB, 0x141196110)
    c.call(binder, 0x1413EFFF1, 0x1411790A0)
    c.call(binder, 0x1413F001C, 0x14118F210)
    c.call(binder, 0x1413F0042, 0x141304720)
    c.insn(binder, 0x1413F0047, "mov", disp=8)
    c.insn(binder, 0x1413F004A, "cmp", disp=0xC)
    c.insn(binder, 0x1413F0054, "lea", disp=0xC)
    c.call(binder, 0x1413F005B, 0x14113F360)
    c.insn(binder, 0x1413F006B, "mov", disp=8)
    c.insn(binder, 0x1413F006E, "shl", imm=4)
    c.insn(binder, 0x1413F0072, "add")
    c.insn(binder, 0x1413F0075, "mov", disp=0)
    c.insn(binder, 0x1413F0078, "mov", disp=8)
    c.call(binder, 0x1413F0089, 0x1411C4430)
    c.call(binder, 0x1413F00DB, 0x1467CA450)
    c.ev("insn", 0x1413EFF5F, "binder sets rsi = UClass+0x1f8; input rows are 16 bytes ({name ptr, fn ptr}) loaded at 0x1413eff80/0x1413eff83; stride 16 (shl 4 at 0x1413eff45)")
    c.ev("insn", 0x1413F0075, "appends {FName at base+count*16, fn at +8}; count/capacity at [rsi+8]/[rsi+0xc]; grows via 0x14113f360 at 0x1413f005b")
    c.ev("pdata", 0x1413EFF20, "binder composite 0x1413eff20-0x1413f00ea merges 3 chained .pdata fragments ending 0x1413eff55, 0x1413f00d0, 0x1413f00ea")

    anchor["function_bounds"] = {
        "start": "0x1413efeb0", "end": "0x1413eff1b", "size": 0x6B,
        "fragments": 1, "pdata_chained": False, "source": ".pdata",
    }
    anchor["functions"] = [
        c.func(0x1413EFEB0, "native function registration", "UClass function table", end=0x1413EFF1B, fragments=1),
        c.func(0x1413EFF20, "native function table binder", "UClass function table", end=0x1413F00EA, fragments=3),
    ]
    anchor["details"] = {
        "vector_base_offset": "UClass+0x1f8",
        "vector_count_offset": "UClass+0x200",
        "vector_capacity_offset": "UClass+0x204",
        "entry_size": 16,
        "entry_layout": "{FName qword at +0, function pointer qword at +8}",
        "growth_helper": "0x14113f360",
        "growth_element_size": "0x810",
        "fname_conversion_wrapper": "0x141304350",
        "binder_fragments": [
            {"start": "0x1413eff20", "end": "0x1413eff55", "unwind_flags": 3},
            {"start": "0x1413eff55", "end": "0x1413f00d0", "unwind_flags": 4},
            {"start": "0x1413f00d0", "end": "0x1413f00ea", "unwind_flags": 4},
        ],
        "binder_row_layout": "{name string pointer, function pointer} 16-byte rows",
    }
    anchor["claims"] = [
        c.claim(
            "register-fn",
            "Native function registration 0x1413efeb0-0x1413eff1b converts the name via 0x141304350 at 0x1413efec5 and appends {FName, fn} to the UClass vector at +0x1f8 with count +0x200 and capacity +0x204, growing (element size 0x810) via 0x14113f360 at 0x1413efee8, then writing at 0x1413eff0e/0x1413eff11 and incrementing count at 0x1413efef8.",
            "confirmed", ["0x1413efeb0", "0x1413efec5", "0x1413efeca", "0x1413efed0", "0x1413efee8", "0x1413efef8", "0x1413eff0e", "0x1413eff11"],
        ),
        c.claim(
            "binder-composite",
            "Native function table binder 0x1413eff20-0x1413f00ea is a three-fragment composite (fragment ends 0x1413eff55, 0x1413f00d0, 0x1413f00ea; unwind flags 3,4,4) using rsi = UClass+0x1f8 at 0x1413eff5f, iterating 16-byte rows (shl 4 at 0x1413eff45) and calling 0x1467d6619, 0x141196110, 0x1411790a0, 0x14118f210 and 0x141304720.",
            "confirmed", ["0x1413eff20", "0x1413f00ea", "0x1413eff5f", "0x1413eff80", "0x1413eff83", "0x1413eff9b", "0x1413f0042"],
        ),
        c.claim(
            "binder-append",
            "The binder grows the UClass vector via 0x14113f360 at 0x1413f005b when count == capacity ([rsi+8]/[rsi+0xc]), computes base+count*16 (shl 4 at 0x1413f006e), appends the {FName, fn} pair at 0x1413f0075/0x1413f0078, and releases the lock via 0x1411c4430 at 0x1413f0089.",
            "confirmed", ["0x1413f0047", "0x1413f004a", "0x1413f0054", "0x1413f005b", "0x1413f006b", "0x1413f006e", "0x1413f0075", "0x1413f0078", "0x1413f0089"],
        ),
    ]
    return anchor, c

UMG_MODULE_STRING = 0x14736CA50
UMG_WRAPPER = 0x1413EC640
UMG_BINDER = 0x1413EFF20
UMG_ALT_REGISTER = 0x1414EDC40

UMG_CLASSES = [
    {
        "class": "UUserWidget", "short": "UserWidget", "name_va": 0x1473CA3C0,
        "stub": 0x143DBE0A0, "end": 0x143DBE181, "cache": 0x148ABC1E8,
        "flags": 0x10000001, "flags_addr": 0x143DBE12D, "size": 0x328,
        "size_addr": 0x143DBE13D, "align_addr": 0x143DBE135,
        "wrapper_call": 0x143DBE145, "callback": 0x143DDF410,
        "callback_lea": 0x143DBE0CA, "callback_end": 0x143DDF44C,
        "count": 0x43, "table": 0x1473CA430, "count_addr": 0x143DDF41B,
        "table_lea_addr": 0x143DDF423, "binder_call": 0x143DDF442,
        "first_row": (0x1473BB150, 0x143DE0710), "last_row": (0x1473BE778, 0x143DEDCC0),
    },
    {
        "class": "UWidget", "short": "Widget", "name_va": 0x1473B1B10,
        "stub": 0x143D5B4C0, "end": 0x143D5B5A1, "cache": 0x148ABA928,
        "flags": 0x10000001, "flags_addr": 0x143D5B54D, "size": 0x178,
        "size_addr": 0x143D5B55D, "align_addr": 0x143D5B555,
        "wrapper_call": 0x143D5B565, "callback": 0x143DA76E0,
        "callback_lea": 0x143D5B4EA, "callback_end": 0x143DA771C,
        "count": 0x39, "table": 0x1473B1780, "count_addr": 0x143DA76EB,
        "table_lea_addr": 0x143DA76F3, "binder_call": 0x143DA7712,
        "first_row": (0x14739DD00, 0x143DAB9D0), "last_row": (0x14738FB38, 0x143DB9A30),
    },
    {
        "class": "UPanelWidget", "short": "PanelWidget", "name_va": 0x1473A8920,
        "stub": 0x143D62AD0, "end": 0x143D62BB1, "cache": 0x148ABA898,
        "flags": 0x10000001, "flags_addr": 0x143D62B5D, "size": 0x190,
        "size_addr": 0x143D62B6D, "align_addr": 0x143D62B65,
        "wrapper_call": 0x143D62B75, "callback": 0x143DA6FE0,
        "callback_lea": 0x143D62AFA, "callback_end": 0x143DA701C,
        "count": 0x0A, "table": 0x1473A8880, "count_addr": 0x143DA6FEB,
        "table_lea_addr": 0x143DA6FF3, "binder_call": 0x143DA7012,
        "first_row": (0x14738C880, 0x143DA91A0), "last_row": (0x147391600, 0x143DAF200),
    },
    {
        "class": "UWidgetTree", "short": "WidgetTree", "name_va": 0x1473CA8B8,
        "stub": 0x143DBA210, "end": 0x143DBA2E6, "cache": 0x148ABC1B8,
        "flags": 0x10000000, "flags_addr": 0x143DBA292, "size": 0x88,
        "size_addr": 0x143DBA2A2, "align_addr": 0x143DBA29A,
        "wrapper_call": 0x143DBA2AA, "callback": None,
        "r9_zero_addr": 0x143DBA236, "alt_call": 0x143DBA2D5,
        "alt_rdx_lea": (0x143DBA2C7, 0x1473BE7A0),
    },
    {
        "class": "UWidgetBlueprintGeneratedClass", "short": "WidgetBlueprintGeneratedClass",
        "name_va": 0x1473CAD30, "stub": 0x143DBB8F0, "end": 0x143DBB9CD,
        "cache": 0x148ABC188, "flags": 0x10000000, "flags_addr": 0x143DBB979,
        "size": 0x3E0, "size_addr": 0x143DBB989, "align_addr": 0x143DBB981,
        "wrapper_call": 0x143DBB991, "callback": None,
        "r9_zero_addr": 0x143DBB916, "alt_call": 0x143DBB9BC,
    },
    {
        "class": "UWidgetBlueprintLibrary", "short": "WidgetBlueprintLibrary",
        "name_va": 0x1473CB0D0, "stub": 0x143DBB0A0, "end": 0x143DBB181,
        "cache": 0x148ABC200, "flags": 0x10000000, "flags_addr": 0x143DBB12D,
        "size": 0x28, "size_addr": 0x143DBB13D, "align_addr": 0x143DBB135,
        "wrapper_call": 0x143DBB145, "callback": 0x143DDF450,
        "callback_lea": 0x143DBB0CA, "callback_end": 0x143DDF48C,
        "count": 0x36, "table": 0x1473CAD70, "count_addr": 0x143DDF45B,
        "table_lea_addr": 0x143DDF463, "binder_call": 0x143DDF482,
        "first_row": (0x1473B4428, 0x143DE0FC0), "last_row": (0x1473C1BD0, 0x143DEDB70),
    },
    {
        "class": "UCanvasPanelSlot", "short": "CanvasPanelSlot", "name_va": 0x147382FE0,
        "stub": 0x143CE0180, "end": 0x143CE0261, "cache": 0x148AB98B0,
        "flags": 0x10000000, "flags_addr": 0x143CE020D, "size": 0x88,
        "size_addr": 0x143CE021D, "align_addr": 0x143CE0215,
        "wrapper_call": 0x143CE0225, "callback": 0x143D494B0,
        "callback_lea": 0x143CE01AA, "callback_end": 0x143D494EC,
        "count": 0x12, "table": 0x147382EC0, "count_addr": 0x143D494BB,
        "table_lea_addr": 0x143D494C3, "binder_call": 0x143D494E2,
        "first_row": (0x14736E378, 0x143D50980), "last_row": (0x147371298, 0x143D59370),
    },
]


def build_umg_widget_base_classes(b: Binary) -> tuple[dict, Ctx]:
    aid = "umg_widget_base_classes"
    c = Ctx(b, aid)
    anchor = base_anchor(
        c,
        "UMG widget base class registration stubs and native function tables",
        "umg",
        0x143DBE0A0,
        "confirmed",
        "All seven stubs and five init callbacks are decoded in full from .pdata bytes; class-name strings, module string, cache globals, registration flags/sizes, wrapper calls and native function table rows are asserted directly.",
        "Seven UMG class registration stubs in /Script/UMG (0x14736ca50) call the class registration wrapper 0x1413ec640 with class-name wide strings, align 8, per-class size and flags: UUserWidget (size 0x328, flags 0x10000001, 67 native functions), UWidget (0x178, 0x10000001, 57), UPanelWidget (0x190, 0x10000001, 10), UWidgetTree (0x88, 0x10000000, no native table), UWidgetBlueprintGeneratedClass (0x3e0, 0x10000000, no native table), UWidgetBlueprintLibrary (0x28, 0x10000000, 54), UCanvasPanelSlot (0x88, 0x10000000, 18). The five classes with native functions have 13-instruction init callbacks that call the class stub with ecx=0 then bind a table via 0x1413eff20 at 0x1413ddf442/0x143da7712/0x143da7012/0x143ddf482/0x143d494e2. Each stub also has a cl!=0 re-registration path calling 0x1414edc40.",
    )
    c.req(b.wstr(UMG_MODULE_STRING) == "/Script/UMG", "UMG module string mismatch")
    c.ev("string", UMG_MODULE_STRING, "wide string '/Script/UMG' referenced by all seven registration stubs")
    classes_details = []
    native_summary = []
    for spec in UMG_CLASSES:
        cls = spec["class"]
        stub = spec["stub"]
        c.req(b.wstr(spec["name_va"]) == spec["short"], f"{cls} name string mismatch")
        ext = b.function_extent(stub)
        c.req(ext is not None and ext["end"] == spec["end"] and len(ext["fragments"]) == 1, f"{cls} stub extent mismatch")
        insns = b.disasm(stub, spec["end"])
        c.req(0x14736CA50 in {t for x in insns for t in rip_targets(x)}, f"{cls} missing /Script/UMG ref")
        c.req(len(refs_to(insns, spec["name_va"])) > 0, f"{cls} missing own name ref")
        c.insn(insns, stub + 0xF, "mov", rip=spec["cache"])
        if spec["callback"] is not None:
            c.insn(insns, spec["callback_lea"], "lea", rip=spec["callback"])
        else:
            c.insn(insns, spec["r9_zero_addr"], "xor")
            c.req(len(calls_to(insns, UMG_BINDER)) == 0, f"{cls} unexpectedly calls binder")
        c.insn(insns, spec["flags_addr"], "mov", disp=0x30, imm=spec["flags"])
        c.insn(insns, spec["align_addr"], "mov", disp=0x28, imm=8)
        c.insn(insns, spec["size_addr"], "mov", disp=0x20, imm=spec["size"])
        c.call(insns, spec["wrapper_call"], UMG_WRAPPER)
        c.req(len(calls_to(insns, UMG_ALT_REGISTER)) == 1, f"{cls} alt-register call count != 1")
        if "alt_call" in spec:
            c.call(insns, spec["alt_call"], UMG_ALT_REGISTER)
        if "alt_rdx_lea" in spec:
            addr, target = spec["alt_rdx_lea"]
            c.insn(insns, addr, "lea", rip=target)
        entry = {
            "class": cls,
            "class_name_string": {"address": hx(spec["name_va"]), "wide_text": spec["short"]},
            "module_string": "0x14736ca50",
            "stub": hx(stub),
            "stub_end": hx(spec["end"]),
            "cache_global": hx(spec["cache"]),
            "flags": hx(spec["flags"]),
            "alignment": 8,
            "object_size": hx(spec["size"]),
            "wrapper_call_site": hx(spec["wrapper_call"]),
            "wrapper": hx(UMG_WRAPPER),
            "alt_register_call_target": hx(UMG_ALT_REGISTER),
            "callback": hx(spec["callback"]) if spec["callback"] is not None else None,
            "native_function_count": spec.get("count", 0),
            "native_function_table": hx(spec["table"]) if spec["callback"] is not None else None,
        }
        if spec["callback"] is not None:
            cb = spec["callback"]
            cbext = b.function_extent(cb)
            c.req(cbext is not None and cbext["end"] == spec["callback_end"] and len(cbext["fragments"]) == 1,
                  f"{cls} callback extent mismatch")
            cbins = b.disasm(cb, spec["callback_end"])
            c.req(len(cbins) == 13, f"{cls} callback instruction count {len(cbins)} != 13")
            c.req(len(calls_to(cbins, stub)) == 1, f"{cls} callback does not call class stub once")
            c.req(calls_to(cbins, UMG_BINDER) == [spec["binder_call"]], f"{cls} callback binder call mismatch")
            c.insn(cbins, spec["count_addr"], "mov", disp=0x28, imm=spec["count"])
            c.insn(cbins, spec["table_lea_addr"], "lea", rip=spec["table"])
            table = spec["table"]
            count = spec["count"]
            first = (b.u64(table), b.u64(table + 8))
            last_addr = table + (count - 1) * 16
            last = (b.u64(last_addr), b.u64(last_addr + 8))
            c.req(first == spec["first_row"], f"{cls} native table first row mismatch")
            c.req(last == spec["last_row"], f"{cls} native table last row mismatch")
            entry["callback_bounds"] = {"start": hx(cb), "end": hx(spec["callback_end"]), "insn_count": 13}
            entry["native_table_first_row"] = {"name_string_ptr": hx(first[0]), "handler": hx(first[1])}
            entry["native_table_last_row"] = {"name_string_ptr": hx(last[0]), "handler": hx(last[1])}
            entry["binder_call_site"] = hx(spec["binder_call"])
            native_summary.append({
                "class": cls, "callback": hx(cb), "count": count, "table": hx(table),
                "first_handler": hx(first[1]), "last_handler": hx(last[1]),
            })
            c.ev("insn", spec["binder_call"], f"{cls} init callback 0x{cb:x}-0x{spec['callback_end']:x} calls stub 0x{stub:x} (ecx=0) then binder 0x1413eff20 with count 0x{count:x} and table 0x{table:x}")
            c.ev("table", table, f"{cls} native function table 0x{table:x}: count 0x{count:x}; first row {hx(first[0])}/{hx(first[1])}; last row {hx(last[0])}/{hx(last[1])}")
        c.ev("insn", spec["wrapper_call"], f"{cls} registration stub 0x{stub:x}-0x{spec['end']:x}: module /Script/UMG, name 0x{spec['name_va']:x} '{spec['short']}', cache 0x{spec['cache']:x}, flags 0x{spec['flags']:x}, align 8, size 0x{spec['size']:x}, wrapper call 0x1413ec640")
        classes_details.append(entry)

    anchor["function_bounds"] = {
        "start": "0x143dbe0a0", "end": "0x143dbe181", "size": 0xE1,
        "fragments": 1, "pdata_chained": False, "source": ".pdata",
    }
    funcs = []
    for spec in UMG_CLASSES:
        funcs.append(c.func(spec["stub"], f"{spec['class']} registration stub", "UMG class registration",
                            end=spec["end"], fragments=1))
    for spec in UMG_CLASSES:
        if spec["callback"] is not None:
            funcs.append(c.func(spec["callback"], f"{spec['class']} native init callback", "UMG native binding",
                                end=spec["callback_end"], fragments=1))
    anchor["functions"] = funcs
    anchor["details"] = {
        "module": "/Script/UMG",
        "module_string_address": hx(UMG_MODULE_STRING),
        "registration_wrapper": hx(UMG_WRAPPER),
        "native_binder": hx(UMG_BINDER),
        "alt_reregister_function": hx(UMG_ALT_REGISTER),
        "classes": classes_details,
        "native_function_tables": native_summary,
    }
    anchor["claims"] = [
        c.claim(
            "stub-registration",
            "Seven UMG class registration stubs (UUserWidget 0x143dbe0a0-0x143dbe181, UWidget 0x143d5b4c0-0x143d5b5a1, UPanelWidget 0x143d62ad0-0x143d62bb1, UWidgetTree 0x143dba210-0x143dba2e6, UWidgetBlueprintGeneratedClass 0x143dbb8f0-0x143dbb9cd, UWidgetBlueprintLibrary 0x143dbb0a0-0x143dbb181, UCanvasPanelSlot 0x143ce0180-0x143ce0261) reference /Script/UMG (0x14736ca50) and their class-name wide string, and call class registration wrapper 0x1413ec640.",
            "confirmed", ["0x143dbe0a0", "0x143d5b4c0", "0x143d62ad0", "0x143dba210", "0x143dbb8f0", "0x143dbb0a0", "0x143ce0180", "0x14736ca50", "0x1413ec640"],
        ),
        c.claim(
            "sizes-flags",
            "Stub flags/sizes are: UUserWidget 0x10000001/0x328, UWidget 0x10000001/0x178, UPanelWidget 0x10000001/0x190, UWidgetTree 0x10000000/0x88, UWidgetBlueprintGeneratedClass 0x10000000/0x3e0, UWidgetBlueprintLibrary 0x10000000/0x28, UCanvasPanelSlot 0x10000000/0x88; all set alignment 8 at [rsp+0x28], flags at [rsp+0x30], size at [rsp+0x20] and have a cl!=0 re-registration path calling 0x1414edc40.",
            "confirmed", ["0x143dbe12d", "0x143d5b54d", "0x143d62b5d", "0x143dba292", "0x143dbb979", "0x143dbb12d", "0x143ce020d", "0x1414edc40"],
            notes="Only UUserWidget/UWidget/UPanelWidget have flags 0x10000001; the other four use 0x10000000.",
        ),
        c.claim(
            "native-tables",
            "Five init callbacks call their class stub (ecx=0) and then bind native function tables via 0x1413eff20: UUserWidget 67 entries at 0x1473ca430, UWidget 57 at 0x1473b1780, UPanelWidget 10 at 0x1473a8880, UWidgetBlueprintLibrary 54 at 0x1473cad70, UCanvasPanelSlot 18 at 0x147382ec0.",
            "confirmed", ["0x143ddf410", "0x1473ca430", "0x143da76e0", "0x1473b1780", "0x143da6fe0", "0x1473a8880", "0x143ddf450", "0x1473cad70", "0x143d494b0", "0x147382ec0", "0x1413eff20"],
        ),
        c.claim(
            "no-native-table-classes",
            "UWidgetTree and UWidgetBlueprintGeneratedClass have no init callback and zero r9 at 0x143dba236/0x143dbb916 (no native function table); UWidgetBlueprintLibrary (0x143dbb0ca -> 0x143ddf450) and UCanvasPanelSlot (0x143ce01aa -> 0x143d494b0) do have callbacks and native tables of 54 and 18 entries despite flags 0x10000000.",
            "confirmed", ["0x143dba236", "0x143dbb916", "0x143dbb0ca", "0x143ddf450", "0x143ce01aa", "0x143d494b0"],
            notes="Flags 0x10000001 vs 0x10000000 does not correlate one-to-one with presence of a native table.",
        ),
    ]
    return anchor, c

ANCHOR_BUILDERS = [
    ("pe_entry_winmain_guardedmain", build_pe_entry_winmain_guardedmain),
    ("engine_loop_lifecycle", build_engine_loop_lifecycle),
    ("uobject_process_event", build_uobject_process_event),
    ("ufunction_invoke", build_ufunction_invoke),
    ("gnatives_script_vm", build_gnatives_script_vm),
    ("fframe_construction", build_fframe_construction),
    ("fname_construction_pool", build_fname_construction_pool),
    ("unrealnames_hardcoded_init", build_unrealnames_hardcoded_init),
    ("uobject_lifetime_allocation", build_uobject_lifetime_allocation),
    ("static_find_object", build_static_find_object),
    ("class_registration_umg", build_class_registration_umg),
    ("native_function_binding", build_native_function_binding),
    ("umg_widget_base_classes", build_umg_widget_base_classes),
]


def load_excerpts(path: Path) -> tuple[dict, bytes, dict[str, list[dict]]]:
    raw = path.read_bytes()
    doc = json.loads(raw.decode("utf-8"))
    if doc.get("schema") != "dgps4.pseudocode-excerpts.v1":
        raise CheckError(f"unexpected excerpts schema: {doc.get('schema')}")
    excerpts = doc.get("excerpts")
    if not isinstance(excerpts, list) or len(excerpts) != 31:
        raise CheckError("expected 31 curated pseudocode excerpts")
    by_anchor: dict[str, list[dict]] = {}
    seen = set()
    for ex in excerpts:
        for key in ("id", "anchor_id", "target_key", "function", "description", "origin", "code"):
            if key not in ex:
                raise CheckError(f"excerpt missing {key}: {ex.get('id')}")
        if ex["id"] in seen:
            raise CheckError(f"duplicate excerpt id {ex['id']}")
        seen.add(ex["id"])
        by_anchor.setdefault(ex["anchor_id"], []).append(ex)
    return doc, raw, by_anchor


def build_document(binary: Binary, excerpts_path: Path) -> tuple[dict, int]:
    excerpts_doc, excerpts_raw, by_anchor = load_excerpts(excerpts_path)
    anchors = []
    total_checks = 0
    seen_anchor_ids = set()
    for anchor_id, builder in ANCHOR_BUILDERS:
        anchor, ctx = builder(binary)
        if anchor["id"] != anchor_id:
            raise CheckError(f"anchor id mismatch: {anchor['id']} != {anchor_id}")
        seen_anchor_ids.add(anchor_id)
        anchor["checks_passed"] = ctx.checks
        anchor["evidence"] = ctx.evidence
        anchor["confidence_counts"] = dict(
            sorted(Counter(cl["confidence"] for cl in anchor["claims"]).items())
        )
        total_checks += ctx.checks
        exs = by_anchor.get(anchor_id, [])
        if not exs:
            raise CheckError(f"no curated pseudocode excerpts for anchor {anchor_id}")
        anchor["excerpt_ids"] = [ex["id"] for ex in exs]
        anchor["pseudocode_excerpts"] = [
            {
                "id": ex["id"],
                "target_key": ex["target_key"],
                "function": ex["function"],
                "description": ex["description"],
                "origin": ex["origin"],
                "code": ex["code"],
            }
            for ex in exs
        ]
        anchors.append(anchor)
    extra_excerpt_anchors = sorted(set(by_anchor) - seen_anchor_ids)
    if extra_excerpt_anchors:
        raise CheckError(f"excerpts reference unknown anchors: {extra_excerpt_anchors}")
    all_claims = [cl for a in anchors for cl in a["claims"]]
    if len(anchors) != 13:
        raise CheckError(f"anchor count {len(anchors)} != 13")
    if len(all_claims) < 30:
        raise CheckError(f"claim count {len(all_claims)} too small")
    # Every anchor-level evidence item must have a kind and detail; no host paths.
    text_blob = json.dumps(anchors, ensure_ascii=False)
    for forbidden in ("C:\\", "C:/", "dgps4-a8", "dgps4-cache", "\\Users\\"):
        if forbidden in text_blob:
            raise CheckError(f"host path fragment {forbidden!r} leaked into anchor data")
    claim_conf = Counter(cl["confidence"] for cl in all_claims)
    anchor_conf = Counter(a["confidence"] for a in anchors)
    doc = {
        "schema": SCHEMA,
        "title": "UE5.8 shipping runtime and reflection anchor map (Drunken Goddess Reflux)",
        "task": TASK,
        "agent": AGENT,
        "generated_by": GENERATOR,
        "description": (
            "Deterministic anchor map of recovered UE5.8 runtime/reflection entry points in the "
            "original Windows shipping executable. Each anchor records verified PE addresses, "
            "chained .pdata function bounds, instruction/table evidence, confidence and curated "
            "Ghidra 12.2 pseudocode excerpts. Regenerate/verify with "
            "'python -X utf8 tools/rev/ue_runtime_anchors.py [--check]'."
        ),
        "binary": {
            "name": EXE_NAME,
            "size": binary.size,
            "sha256": binary.sha256,
            "image_base": hx(binary.image_base),
            "entry_rva": hx(binary.entry_rva),
            "entry_va": hx(binary.entry_va),
            "time_date_stamp": hx(binary.timestamp),
            "pdata_entries": len(binary.pdata),
            "sections": [
                {
                    "name": s["name"], "va": hx(s["va"]), "vsize": hx(s["vsize"]),
                    "raw_offset": hx(s["raw_off"]), "raw_size": hx(s["raw_size"]),
                }
                for s in binary.sections
            ],
        },
        "tools": {
            "pefile": pefile.__version__,
            "capstone": capstone.__version__,
        },
        "excerpts_source": {
            "path": EXCERPTS_REL if excerpts_path.resolve() == (REPO_ROOT / EXCERPTS_REL).resolve() else str(excerpts_path.name),
            "schema": excerpts_doc["schema"],
            "sha256": hashlib.sha256(excerpts_raw).hexdigest(),
            "excerpt_count": len(excerpts_doc["excerpts"]),
            "note": "Curated Ghidra 12.2 excerpts regenerated with tools/rev/p37_extract_pseudocode_excerpts.py from temporary full decompile output (not committed).",
        },
        "summary": {
            "anchor_count": len(anchors),
            "anchor_ids": [a["id"] for a in anchors],
            "function_count": sum(len(a["functions"]) for a in anchors),
            "claim_count": len(all_claims),
            "excerpt_count": sum(len(a["pseudocode_excerpts"]) for a in anchors),
            "checks_passed": total_checks,
            "anchor_confidence_counts": dict(sorted(anchor_conf.items())),
            "claim_confidence_counts": dict(sorted(claim_conf.items())),
        },
        "anchors": anchors,
    }
    return doc, total_checks


def canonical_json(doc: dict) -> str:
    return json.dumps(doc, indent=2, ensure_ascii=False, sort_keys=True) + "\n"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--exe", default=str(DEFAULT_EXE), help="path to original shipping exe")
    parser.add_argument("--excerpts", default=str(REPO_ROOT / EXCERPTS_REL),
                        help="path to curated pseudocode_excerpts.json")
    parser.add_argument("--out", default=str(REPO_ROOT / OUTPUT_REL),
                        help="output anchor map JSON path")
    parser.add_argument("--check", action="store_true",
                        help="regenerate and verify existing output file is byte-identical")
    args = parser.parse_args(argv)
    try:
        binary = Binary(Path(args.exe))
        doc, total_checks = build_document(binary, Path(args.excerpts))
        text = canonical_json(doc)
        out_path = Path(args.out)
        sha = hashlib.sha256(text.encode("utf-8")).hexdigest()
        if args.check:
            if not out_path.is_file():
                raise CheckError(f"output file missing: {out_path}")
            current = out_path.read_bytes()
            if current != text.encode("utf-8"):
                raise CheckError(
                    f"{out_path} differs from freshly regenerated output "
                    f"(existing {len(current)} bytes, new {len(text.encode('utf-8'))} bytes)"
                )
            print(f"OK: {OUTPUT_REL} is byte-identical ({len(current)} bytes, sha256 {sha})")
        else:
            out_path.parent.mkdir(parents=True, exist_ok=True)
            out_path.write_bytes(text.encode("utf-8"))
            print(f"wrote {out_path} ({len(text.encode('utf-8'))} bytes, sha256 {sha})")
        summary = doc["summary"]
        print(
            f"anchors={summary['anchor_count']} functions={summary['function_count']} "
            f"claims={summary['claim_count']} excerpts={summary['excerpt_count']} "
            f"checks={total_checks}"
        )
        return 0
    except CheckError as exc:
        print(f"CHECK FAILED: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())







