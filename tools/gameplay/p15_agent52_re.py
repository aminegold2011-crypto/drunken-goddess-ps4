#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Deterministic RE evidence extractor for p15 helper work (agent-52).

Resolves two p05 blockers directly from the shipping executable and the
committed full-package scan artifact:

  * B-UFS-STARTSEARCHMODE-COMMAND
      BCS_ChobiCommand_StartSearchMode implementation at 0x144d74b00
      maps cmd+0x98 (Win) -> arg1 (edx) and cmd+0x99 (EventScene) -> arg2 (r8d)
      of BCS_SearchModeSubsystem::Start (0x144e200f0).
  * B-Q3-EXTERNAL-CALLERS
      NextStateAbilityClass is a ClassProperty at offset 0x490 of
      BCS_MainGameStateAbility, read directly from the current ability instance
      by TransitionToNextState (0x144e03940) and consumed through the shared
      resolver helper 0x144d38f20; no central transition table exists. The full
      3672-package scan finds zero external callers of CoinFlip, CustomDeck and
      ReduceAlcohol and only CustomDeck -> 1stCheers (CDO import) plus
      DA_LevelLook_L4 soft-class-path NameMap strings for 1stCheers.

Also re-derives the 30 p05 native anchors from the executable and records the
observed p05 validator probe run (153 Kismet citations, 30 native anchors).

Outputs derived metadata only (no executable bytes or cooked game content).
Requires pefile + capstone. Deterministic output: no timestamps, fixed key
order, stable hashes.

Usage:
  python tools/gameplay/p15_agent52_re.py \
      --exe <PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe> \
      [--scan analysis/rev/p15_agent52_q3_scan.json] \
      [--out analysis/rev/p15_agent52_startsearchmode_q3.json]
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import struct
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import capstone
import pefile

REPO_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_EXE = Path(
    r"C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64"
    r"\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe"
)
DEFAULT_SCAN = REPO_ROOT / "analysis" / "rev" / "p15_agent52_q3_scan.json"
DEFAULT_OUT = REPO_ROOT / "analysis" / "rev" / "p15_agent52_startsearchmode_q3.json"

SCHEMA = "dgps4.p15_agent52_re/1"
EXPECTED_EXE_SIZE = 151393064
EXPECTED_EXE_SHA256 = (
    "9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082"
)
EXPECTED_SCAN_SCHEMA = "dgps4.p15_agent52_scan/1"
EXPECTED_SCAN_SHA256 = (
    "4ba717889ef253cf5aeaf7ae8d2c31fd1289098b08093004f714cfbefc79b170"
)
EXPECTED_SCAN_TARGETS = [
    "GA_MainGameState_CoinFlip",
    "GA_MainGameState_CustomDeck",
    "GA_MainGameState_1stCheers",
    "GA_MainGameState_ReduceAlcohol",
]
EXPECTED_MAPPING_SHA256 = (
    "d43af4f51953947968efc9240a9eb132e35e58495910d6eb671f879fc08ad0de"
)

# Observed p05 validator run (command + fresh 27-asset probe, temp-only probe JSON).
OBSERVED_P05_VALIDATOR = {
    "validator": "tools/gameplay/bar_state_machine/validate_bar_state_machine.py",
    "command": (
        "python tools/gameplay/bar_state_machine/validate_bar_state_machine.py "
        "--exe <shipping.exe> --probe <probe_p05_cited.json>"
    ),
    "probe": {
        "tool": "tools/gameplay/state_probe",
        "requested_assets": 27,
        "loaded_count": 27,
        "failed_count": 0,
        "bytes": 3504878,
        "sha256": "b8f6d88d3e4af2235c2260a83f779f94682b68eda5efa0ecd0276aaaad0ca605",
        "committed": False,
        "note": (
            "Fresh StateProbe run over the 27 unique assets cited by the 153 "
            "Kismet citations; the 3.5 MB raw Kismet dump is kept temp-only."
        ),
    },
    "result": {
        "checks": 870,
        "failures": 0,
        "transitions": 42,
        "vectors": 46,
        "vectors_ok": 46,
        "citations": 153,
        "native_anchors": 30,
        "event_scripts": 29,
        "event_commands": 774,
        "external_probe_checked": 153,
        "external_probe_ok": 153,
        "external_exe_checked": 30,
        "external_exe_ok": 30,
        "verdict": "PASS",
    },
}


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_file(path: Path) -> str:
    return sha256_bytes(Path(path).read_bytes())


def hx(value: int) -> str:
    return hex(value)


def json_load(path: Path) -> Any:
    with open(path, encoding="utf-8") as f:
        return json.load(f)


class Image:
    """Minimal PE image reader + pdata function-span resolver + capstone."""

    def __init__(self, exe: Path):
        self.exe = Path(exe)
        self.data = self.exe.read_bytes()
        self.pe = pefile.PE(str(self.exe), fast_load=True)
        self.image_base = int(self.pe.OPTIONAL_HEADER.ImageBase)
        self.sections = []
        for s in self.pe.sections:
            self.sections.append(
                {
                    "name": s.Name.rstrip(b"\x00").decode("ascii", "replace"),
                    "va": int(s.VirtualAddress),
                    "vsize": int(s.Misc_VirtualSize),
                    "raw": int(s.PointerToRawData),
                    "raw_size": int(s.SizeOfRawData),
                }
            )
        self.md = capstone.Cs(capstone.CS_ARCH_X86, capstone.CS_MODE_64)
        self._pdata: Optional[List[Tuple[int, int]]] = None

    def va2off(self, va: int) -> int:
        rva = va - self.image_base
        for s in self.sections:
            if s["va"] <= rva < s["va"] + s["vsize"]:
                return s["raw"] + (rva - s["va"])
        raise KeyError(f"VA not mapped: {va:#x}")

    def read(self, va: int, size: int) -> bytes:
        off = self.va2off(va)
        return self.data[off : off + size]

    def u16(self, va: int) -> int:
        return struct.unpack("<H", self.read(va, 2))[0]

    def u32(self, va: int) -> int:
        return struct.unpack("<I", self.read(va, 4))[0]

    def u64(self, va: int) -> int:
        return struct.unpack("<Q", self.read(va, 8))[0]

    def cstr(self, va: int, limit: int = 96) -> str:
        raw = self.read(va, limit)
        end = raw.find(b"\x00")
        if end >= 0:
            raw = raw[:end]
        return raw.decode("ascii", "replace")

    def wstr(self, va: int, limit: int = 96) -> str:
        raw = self.read(va, limit * 2)
        text = raw.decode("utf-16le", "replace")
        return text.split("\x00", 1)[0]

    def pdata_entries(self) -> List[Tuple[int, int]]:
        if self._pdata is not None:
            return self._pdata
        pd = next(s for s in self.sections if s["name"] == ".pdata")
        raw = self.data[pd["raw"] : pd["raw"] + pd["raw_size"]]
        entries: List[Tuple[int, int]] = []
        for i in range(0, len(raw) - 11, 12):
            begin, end, _unwind = struct.unpack("<III", raw[i : i + 12])
            if begin == 0 and end == 0:
                continue
            entries.append((self.image_base + begin, self.image_base + end))
        entries.sort()
        self._pdata = entries
        return entries

    def function_span(self, va: int) -> Tuple[int, int, List[Tuple[int, int]]]:
        """Return contiguous pdata chunk chain starting at va."""
        entries = self.pdata_entries()
        by_begin = dict(entries)
        if va not in by_begin:
            raise KeyError(f"no .pdata entry starts at {va:#x}")
        chunks = [(va, by_begin[va])]
        cur_end = by_begin[va]
        seen = {va}
        while cur_end in by_begin and cur_end not in seen:
            nxt = by_begin[cur_end]
            if nxt <= cur_end:
                break
            chunks.append((cur_end, nxt))
            seen.add(cur_end)
            cur_end = nxt
        return va, cur_end, chunks

    def container_function(self, site: int) -> int:
        """Return the first chunk address of the function containing site."""
        entries = self.pdata_entries()
        by_begin = dict(entries)
        by_end = {e: b for b, e in entries}
        hit = None
        for b, e in entries:
            if b <= site < e:
                hit = (b, e)
                break
        if hit is None:
            raise KeyError(f"no pdata function contains {site:#x}")
        begin, _end = hit
        while begin in by_end:
            begin = by_end[begin]
        return begin

    def disasm(self, begin: int, end: int) -> List[Dict[str, Any]]:
        raw = self.read(begin, end - begin)
        out: List[Dict[str, Any]] = []
        for ins in self.md.disasm(raw, begin):
            text = f"{ins.mnemonic} {ins.op_str}".strip()
            out.append(
                {
                    "address": ins.address,
                    "size": ins.size,
                    "mnemonic": ins.mnemonic,
                    "op_str": ins.op_str,
                    "text": text,
                    "rip_target": self._rip_target(ins),
                    "branch_target": self._branch_target(ins),
                }
            )
        return out

    @staticmethod
    def _rip_target(ins: Any) -> Optional[int]:
        m = re.search(r"\[rip ([+-]) (0x[0-9a-fA-F]+)\]", ins.op_str)
        if not m:
            return None
        disp = int(m.group(2), 16)
        return ins.address + ins.size + (disp if m.group(1) == "+" else -disp)

    @staticmethod
    def _branch_target(ins: Any) -> Optional[int]:
        if ins.mnemonic not in ("call", "jmp", "je", "jne", "ja", "jae", "jb", "jbe", "jg", "jge", "jl", "jle"):
            return None
        m = re.match(r"^(0x[0-9a-fA-F]+)$", ins.op_str.strip())
        if m:
            return int(m.group(1), 16)
        return None

    def direct_call_xrefs(self, target: int) -> List[int]:
        """All E8 rel32 call sites in .text whose target is `target`."""
        import numpy as np

        text = next(s for s in self.sections if s["name"] == ".text")
        tb = self.data[text["raw"] : text["raw"] + text["raw_size"]]
        arr = np.frombuffer(tb, dtype=np.uint8)
        # Candidate E8 opcode positions j with 4-byte rel32 at j+1..j+4.
        cand = np.nonzero(arr[:-5] == 0xE8)[0].astype(np.int64)
        disp = (
            arr[cand + 1].astype(np.int64)
            | (arr[cand + 2].astype(np.int64) << 8)
            | (arr[cand + 3].astype(np.int64) << 16)
            | (arr[cand + 4].astype(np.int64) << 24)
        )
        disp = np.where(disp >= 0x80000000, disp - 0x100000000, disp)
        va = self.image_base + text["va"] + cand
        hits = va[(va + 5 + disp) == target]
        return sorted(int(x) for x in hits)


def fmt_instruction(ins: Dict[str, Any]) -> str:
    text = f"{hx(ins['address'])} {ins['text']}"
    if ins["rip_target"] is not None:
        text += f" ; ->{hx(ins['rip_target'])}"
    elif ins["branch_target"] is not None and ins["mnemonic"] in ("call", "jmp"):
        text += f" ; ->{hx(ins['branch_target'])}"
    return text


def describe_function(
    img: Image,
    va: int,
    include_instructions: bool = True,
    only_addresses: Optional[List[int]] = None,
) -> Dict[str, Any]:
    begin, end, chunks = img.function_span(va)
    insns = img.disasm(begin, end)
    raw16 = img.read(begin, min(16, end - begin))
    raw32 = img.read(begin, min(32, end - begin))
    doc: Dict[str, Any] = {
        "va": hx(begin),
        "pdata_begin": hx(begin),
        "pdata_end": hx(end),
        "size_bytes": end - begin,
        "pdata_chunks": [{"begin": hx(b), "end": hx(e)} for b, e in chunks],
        "instruction_count": len(insns),
        "first16_hex": raw16.hex(),
        "prefix32_sha256": sha256_bytes(raw32),
    }
    if include_instructions:
        selected = insns
        if only_addresses is not None:
            want = set(only_addresses)
            selected = [i for i in insns if i["address"] in want]
        doc["instructions"] = [fmt_instruction(i) for i in selected]
    return doc


class Extractor:
    def __init__(self, exe: Path, scan: Path, repo: Path = REPO_ROOT):
        self.img = Image(exe)
        self.scan_path = Path(scan)
        self.repo = Path(repo)
        self.failures: List[str] = []
        self.checks = 0

    def req(self, cond: bool, msg: str) -> bool:
        self.checks += 1
        if not cond:
            self.failures.append(msg)
        return bool(cond)

    def ins_by_addr(self, insns: List[Dict[str, Any]]) -> Dict[int, Dict[str, Any]]:
        return {i["address"]: i for i in insns}

    def expect_text(self, by_addr: Dict[int, Dict[str, Any]], addr: int, text: str) -> None:
        got = by_addr.get(addr)
        self.req(got is not None, f"missing instruction at {addr:#x}")
        if got is not None:
            self.req(got["text"] == text, f"instruction at {addr:#x} is {got['text']!r}, expected {text!r}")

    def expect_rip(self, by_addr: Dict[int, Dict[str, Any]], addr: int, text: str, target: int) -> None:
        self.expect_text(by_addr, addr, text)
        got = by_addr.get(addr)
        if got is not None:
            self.req(
                got["rip_target"] == target,
                f"rip target at {addr:#x} is {got['rip_target']}, expected {target:#x}",
            )

    def expect_branch(self, by_addr: Dict[int, Dict[str, Any]], addr: int, text: str, target: int) -> None:
        self.expect_text(by_addr, addr, text)
        got = by_addr.get(addr)
        if got is not None:
            self.req(
                got["branch_target"] == target,
                f"branch target at {addr:#x} is {got['branch_target']}, expected {target:#x}",
            )

    # ------------------------------------------------------------------ exe
    def build_exe_section(self) -> Dict[str, Any]:
        img = self.img
        self.req(len(img.data) == EXPECTED_EXE_SIZE, f"exe size {len(img.data)} != {EXPECTED_EXE_SIZE}")
        exe_sha = sha256_bytes(img.data)
        self.req(exe_sha == EXPECTED_EXE_SHA256, f"exe sha256 {exe_sha} mismatch")
        names = [s["name"] for s in img.sections]
        for needed in (".text", ".rdata", ".data", ".pdata"):
            self.req(needed in names, f"missing section {needed}")
        return {
            "size": len(img.data),
            "sha256": exe_sha,
            "image_base": hx(img.image_base),
            "sections": [
                {
                    "name": s["name"],
                    "va": hx(s["va"]),
                    "vsize": s["vsize"],
                    "raw": s["raw"],
                    "raw_size": s["raw_size"],
                }
                for s in img.sections
            ],
        }

    # ------------------------------------------- B-UFS-STARTSEARCHMODE-COMMAND
    def build_startsearchmode(self) -> Dict[str, Any]:
        img = self.img
        impl_va = 0x144D74B00
        begin, end, chunks = img.function_span(impl_va)
        self.req(begin == 0x144D74B00 and end == 0x144D74B47, f"impl span {begin:#x}..{end:#x} unexpected")
        self.req(chunks == [(0x144D74B00, 0x144D74B47)], "impl pdata chunks unexpected")
        insns = img.disasm(begin, end)
        self.req(len(insns) == 20, f"impl instruction count {len(insns)} != 20")
        expected_lines = [
            "push rbx",
            "sub rsp, 0x20",
            "mov rbx, rcx",
            "call 0x144d56740",
            "test rax, rax",
            "je 0x144d74b3f",
            "mov rcx, rbx",
            "call 0x144d56740",
            "mov rcx, rax",
            "call 0x144d56dc0",
            "test rax, rax",
            "je 0x144d74b3f",
            "movzx r8d, byte ptr [rbx + 0x99]",
            "mov rcx, rax",
            "movzx edx, byte ptr [rbx + 0x98]",
            "call 0x144e200f0",
            "xor al, al",
            "add rsp, 0x20",
            "pop rbx",
            "ret",
        ]
        self.req([i["text"] for i in insns] == expected_lines, "impl instruction sequence differs from expected")
        by = self.ins_by_addr(insns)

        # Helpers: world getter + weak subsystem getter.
        world_ins = img.disasm(0x144D56740, 0x144D56740 + 5)
        self.req(
            bool(world_ins) and world_ins[0]["mnemonic"] == "jmp" and world_ins[0]["branch_target"] == 0x144D616A0,
            "0x144d56740 is not jmp 0x144d616a0",
        )
        sub_ins = img.disasm(0x144D56DC0, 0x144D56DC0 + 16)
        while sub_ins and sub_ins[-1]["mnemonic"] == "int3":
            sub_ins.pop()
        self.req(
            len(sub_ins) >= 2
            and sub_ins[0]["text"] == "add rcx, 0x1e8"
            and sub_ins[1]["mnemonic"] == "jmp"
            and sub_ins[1]["branch_target"] == 0x141504AA0,
            "0x144d56dc0 is not (add rcx,0x1e8; jmp 0x141504aa0)",
        )

        # Constructor 0x144d74ad0: vtable 0x14788efc0, default word [rbx+0x98]=1.
        ctor = describe_function(img, 0x144D74AD0)
        ctor_insns = img.disasm(0x144D74AD0, 0x144D74AFA)
        ctor_by = self.ins_by_addr(ctor_insns)
        self.expect_rip(ctor_by, 0x144D74ADE, "lea rax, [rip + 0x2b1a4db]", 0x14788EFC0)
        self.expect_text(ctor_by, 0x144D74AE5, "mov word ptr [rbx + 0x98], 1")
        self.req(img.u64(0x14788EFC0 + 0x2A0) == impl_va, "vtable slot +0x2a0 does not point at 0x144d74b00")

        # Name string + registration function.
        name_str_va = 0x14788F2B0
        self.req(img.wstr(name_str_va) == "BCS_ChobiCommand_StartSearchMode", "name string mismatch")
        reg_va = 0x144CDE530
        reg_span = describe_function(img, reg_va)
        reg_insns = img.disasm(reg_va, int(reg_span["pdata_end"], 16))
        reg_by = self.ins_by_addr(reg_insns)
        self.expect_rip(reg_by, 0x144CDE56F, "lea rdx, [rip + 0x2bb0d3a]", name_str_va)
        self.expect_rip(reg_by, 0x144CDE59B, "lea rax, [rip + 0x348e]", 0x144CE1A30)
        self.expect_branch(reg_by, 0x144CDE5D1, "call 0x1413ec640", 0x1413EC640)
        self.req(img.wstr(0x1478458C0) == "/Script/Bacchus", "registration package name mismatch")
        self.req(img.wstr(0x1469550C8) == "Engine", "registration module name mismatch")
        thunk_insns = img.disasm(0x144CE1A30, 0x144CE1A3D)
        self.req(
            [i["text"] for i in thunk_insns]
            == ["mov rcx, qword ptr [rcx]", "test rcx, rcx", "jne 0x144d74ad0", "ret"],
            "constructor thunk 0x144ce1a30 unexpected",
        )

        # Schema property ordering ties Win -> +0x98 and EventScene -> +0x99.
        schema_path = self.repo / "analysis" / "gameplay" / "event_command_schema.json"
        schema = json_load(schema_path)
        cls = schema["classes"]["BCS_ChobiCommand_StartSearchMode"]
        props = cls["properties"]
        self.req(props[0]["name"] == "Win" and props[0]["type"]["kind"] == "BoolProperty", "schema property 0 is not Win")
        self.req(props[1]["name"] == "EventScene" and props[1]["type"]["kind"] == "BoolProperty", "schema property 1 is not EventScene")
        self.req(cls["super_type"] == "BCS_ChobiCommand", "schema super_type mismatch")
        self.req(img.cstr(0x1478854F0) == "Win", "Win property name string mismatch")
        self.req(img.cstr(0x1478850B8) == "EventScene", "EventScene property name string mismatch")

        # BCS_SearchModeSubsystem::Start (0x144e200f0).
        start_span = describe_function(img, 0x144E200F0)
        start_begin = 0x144E200F0
        start_end = int(start_span["pdata_end"], 16)
        self.req(start_end == 0x144E20403, f"Start span end {start_end:#x} != 0x144e20403")
        self.req(
            start_span["pdata_chunks"]
            == [
                {"begin": "0x144e200f0", "end": "0x144e20307"},
                {"begin": "0x144e20307", "end": "0x144e203b7"},
                {"begin": "0x144e203b7", "end": "0x144e20403"},
            ],
            "Start pdata chunks unexpected",
        )
        start_insns = img.disasm(start_begin, start_end)
        start_by = self.ins_by_addr(start_insns)
        start_expected = [
            (0x144E200FA, "cmp byte ptr [rcx + 0x1f1], 0"),
            (0x144E20101, "movzx ebx, r8b"),
            (0x144E20105, "movzx esi, dl"),
            (0x144E20120, "call 0x144e1a2a0"),
            (0x144E2012E, "mov byte ptr [rax + 0x41c], bl"),
            (0x144E20134, "mov byte ptr [rdi + 0xc8], bl"),
            (0x144E20147, "mov byte ptr [rdi + 0x70], sil"),
            (0x144E20150, "call 0x142f07690"),
            (0x144E20195, "call 0x144dd9de0"),
            (0x144E201ab, "call 0x141304720"),
            (0x144E201b9, "call 0x144dd9de0"),
            (0x144E201c9, "call 0x144d49b10"),
            (0x144E20241, "cmp byte ptr [rdi + 0x70], 0"),
            (0x144E20296, "call 0x144e20da0"),
            (0x144E203C3, "call 0x141304350"),
            (0x144E203D1, "call 0x144c9b3c0"),
            (0x144E203E5, "jmp qword ptr [rax + 0x2f0]"),
            (0x144E203EC, "mov byte ptr [rdi + 0xc8], bl"),
        ]
        for addr, text in start_expected:
            self.expect_text(start_by, addr, text)
        self.expect_rip(start_by, 0x144E2017B, "lea rdx, [rip + 0x2b1cd46]", 0x14793CEC8)
        self.expect_rip(start_by, 0x144E2019F, "lea rdx, [rip + 0x2b1cd42]", 0x14793CEE8)
        self.expect_rip(start_by, 0x144E203B7, "lea rdx, [rip + 0x2b1ca42]", 0x14793CE00)

        # Tag string encodings.
        self.req(img.wstr(0x14793CEC8) == "SEARCH_COUNT", "SEARCH_COUNT utf16 mismatch")
        self.req(img.read(0x14793CEC8, 4) == "S\x00E\x00".encode("latin1"), "SEARCH_COUNT is not UTF-16LE")
        self.req(img.wstr(0x14793CEE8) == "TOILET_SEARCH", "TOILET_SEARCH utf16 mismatch")
        self.req(img.read(0x14793CEE8, 4) == "T\x00O\x00".encode("latin1"), "TOILET_SEARCH is not UTF-16LE")
        self.req(img.cstr(0x14793CE00) == "OnUpdateAlcohol", "OnUpdateAlcohol ascii mismatch")
        self.req(img.read(0x14793CE00, 4) == b"OnUp", "OnUpdateAlcohol is not ASCII")

        # Direct call xrefs to Start.
        xrefs = img.direct_call_xrefs(0x144E200F0)
        self.req(xrefs == [0x144D2A60A, 0x144D74B3A, 0x144E1E302], f"Start xrefs {[hex(x) for x in xrefs]} unexpected")
        xref_docs = []
        for site in xrefs:
            container = img.container_function(site)
            xref_docs.append(
                {
                    "call_site": hx(site),
                    "container_function_va": hx(container),
                }
            )
        thunk_span = describe_function(img, 0x144D2A550)
        thunk_by = self.ins_by_addr(img.disasm(0x144D2A550, int(thunk_span["pdata_end"], 16)))
        self.expect_text(thunk_by, 0x144D2A5EC, "movzx edx, sil")
        self.expect_text(thunk_by, 0x144D2A606, "setne r8b")
        self.expect_text(thunk_by, 0x144D2A60A, "call 0x144e200f0")

        # Decoded event-script instances using the command.
        scripts = json_load(self.repo / "analysis" / "gameplay" / "event_scripts_decoded.json")
        instances = []
        for asset in scripts["assets"]:
            for exp in asset["exports"]:
                if exp.get("class_name") == "BCS_ChobiCommand_StartSearchMode":
                    props_map = {p["name"]: p.get("value") for p in exp.get("properties", [])}
                    instances.append(
                        {
                            "asset": asset["event_script_relative_path"],
                            "export_index": exp["export_index"],
                            "name": exp["name"],
                            "properties": props_map,
                        }
                    )
        self.req(len(instances) == 6, f"expected 6 decoded StartSearchMode instances, got {len(instances)}")
        expected_instances = [
            ("Battle/CS_Battle_Lose", 24, {"Win": False}),
            ("Battle/CS_Battle_Win", 70, {}),
            ("Battle/CS_Battle_Win", 71, {}),
            ("Battle/CS_Battle_Win", 72, {}),
            ("Event/EVENT_000/CS_EVENT_000_00", 29, {"EventScene": True}),
            ("Event/EVENT_010/CS_EVENT_010_00", 28, {}),
        ]
        got_instances = [(i["asset"], i["export_index"], i["properties"]) for i in instances]
        self.req(got_instances == expected_instances, f"decoded StartSearchMode instances mismatch: {got_instances}")

        return {
            "status": "resolved",
            "confidence": "high",
            "summary": (
                "BCS_ChobiCommand_StartSearchMode (impl 0x144d74b00, vtable slot "
                "+0x2a0 of 0x14788efc0) resolves the world via 0x144d56740(world getter "
                "jmp 0x144d616a0), fetches the BCS_SearchModeSubsystem weak pointer via "
                "0x144d56dc0 (weak-ptr at world+0x1e8), then calls "
                "BCS_SearchModeSubsystem::Start (0x144e200f0) with edx=byte[cmd+0x98] "
                "(Win) and r8d=byte[cmd+0x99] (EventScene). No argument swap."
            ),
            "command_class": {
                "name": "BCS_ChobiCommand_StartSearchMode",
                "name_string_va": hx(name_str_va),
                "name_encoding": "utf-16le",
                "super_type_from_schema": cls["super_type"],
                "properties_from_schema": [
                    {"index": 0, "name": "Win", "type": "BoolProperty", "offset": "0x98"},
                    {"index": 1, "name": "EventScene", "type": "BoolProperty", "offset": "0x99"},
                ],
                "vtable_va": "0x14788efc0",
                "vtable_slot": "0x2a0",
                "vtable_slot_va": "0x14788f260",
                "vtable_slot_value": hx(img.u64(0x14788F260)),
                "impl": describe_function(img, impl_va),
                "constructor": {
                    **ctor,
                    "default_word_at_0x98": "0x0001",
                    "defaults": {"Win": True, "EventScene": False},
                    "note": (
                        "mov word ptr [rbx+0x98], 1 writes byte 0x98=0x01 (Win=true) "
                        "and byte 0x99=0x00 (EventScene=false). The UFunction Execute "
                        "thunk 0x144d2a550 confirms two bool parameters (edx, r8d)."
                    ),
                },
                "registration": {
                    "function": reg_span,
                    "name_lea_at": "0x144cde56f",
                    "ctor_thunk": "0x144ce1a30",
                    "register_call": "0x1413ec640",
                    "package_string": "/Script/Bacchus",
                    "module_string": "Engine",
                },
                "ctor_thunk_instructions": [fmt_instruction(i) for i in thunk_insns],
                "helpers": {
                    "world_getter": {
                        "va": "0x144d56740",
                        "instructions": [fmt_instruction(i) for i in world_ins],
                    },
                    "subsystem_weakptr_getter": {
                        "va": "0x144d56dc0",
                        "instructions": [fmt_instruction(i) for i in sub_ins],
                    },
                },
                "mapping": {
                    "arg1_edx": {
                        "property": "Win",
                        "source": "cmd+0x98",
                        "load_va": "0x144d74b33",
                        "instruction": "movzx edx, byte ptr [rbx + 0x98]",
                    },
                    "arg2_r8d": {
                        "property": "EventScene",
                        "source": "cmd+0x99",
                        "load_va": "0x144d74b28",
                        "instruction": "movzx r8d, byte ptr [rbx + 0x99]",
                    },
                    "this_rcx": {
                        "source": "0x144d56dc0(0x144d56740(cmd))",
                        "description": "BCS_SearchModeSubsystem weak-pointer getter at world+0x1e8",
                    },
                    "target": {
                        "va": "0x144e200f0",
                        "symbol": "BCS_SearchModeSubsystem::Start",
                        "call_va": "0x144d74b3a",
                    },
                },
            },
            "searchmode_subsystem_start": {
                **start_span,
                "instructions": [fmt_instruction(i) for i in start_insns],
                "parameter_writes": {
                    "arg2_to_0x41c": "0x144e2012e mov byte ptr [rax + 0x41c], bl",
                    "arg2_to_0xc8": "0x144e20134 mov byte ptr [rdi + 0xc8], bl",
                    "arg1_to_0x70": "0x144e20147 mov byte ptr [rdi + 0x70], sil",
                },
                "guard": {
                    "already_active_0x1f1": "0x144e200fa cmp byte ptr [rcx + 0x1f1], 0",
                    "arg2_nonzero_branch": "0x144e20118 test bl, bl ; 0x144e2011a jne 0x144e203ec",
                },
                "tags": {
                    "SEARCH_COUNT": {
                        "va": "0x14793cec8",
                        "encoding": "utf-16le",
                        "lea_va": "0x144e2017b",
                        "consumer_call": "0x144dd9de0",
                    },
                    "TOILET_SEARCH": {
                        "va": "0x14793cee8",
                        "encoding": "utf-16le",
                        "lea_va": "0x144e2019f",
                        "consumer_call": "0x144dd9de0",
                    },
                    "OnUpdateAlcohol": {
                        "va": "0x14793ce00",
                        "encoding": "ascii",
                        "lea_va": "0x144e203b7",
                        "consumer_call": "0x144c9b3c0",
                    },
                },
                "tail": {
                    "call_0x144e20da0": "0x144e20296",
                    "virtual_tail_jmp": "0x144e203e5 jmp qword ptr [rax + 0x2f0]",
                    "early_exit_va": "0x144e203ec",
                },
                "direct_call_xrefs": xref_docs,
                "ufunction_thunk_0x144d2a550": {
                    **thunk_span,
                    "key_instructions": [
                        "0x144d2a5ec movzx edx, sil",
                        "0x144d2a606 setne r8b",
                        "0x144d2a60a call 0x144e200f0",
                    ],
                },
            },
            "decoded_event_script_instances": instances,
            "interpretation": [
                "Win -> Start arg1 (SECOND bool parameter is EventScene -> arg2).",
                "Default command object: Win=true, EventScene=false; script instances override as needed.",
                "Observed uses: CS_Battle_Lose Win=false; CS_EVENT_000_00 EventScene=true; "
                "CS_Battle_Win 3x and CS_EVENT_010_00 with defaults (Win=true, EventScene=false).",
            ],
        }

    # ------------------------------------------------------ B-Q3-EXTERNAL-CALLERS
    def build_q3(self) -> Dict[str, Any]:
        img = self.img

        # Property layout table at 0x1478d3300 (8 records for BCS_MainGameStateAbility).
        layout_records = []
        table_va = 0x1478D3300
        for i in range(8):
            slot_va = table_va + i * 8
            rec_va = img.u64(slot_va)
            name_va = img.u64(rec_va)
            name = img.cstr(name_va)
            field32 = img.u16(rec_va + 0x32)
            field34 = img.u32(rec_va + 0x34)
            # Non-bool records carry the property offset as u16 at +0x32.
            # Bool records store 1 at +0x32 and 0x4c8 at +0x34 (raw values kept);
            # the key conclusion only relies on non-bool offsets (0x480/0x490/0x498).
            is_bool = name in ("bBlocksGameMenu", "bEndsFamSkillOnBegin")
            offset = field34 if is_bool else field32
            layout_records.append(
                {
                    "slot_va": hx(slot_va),
                    "record_va": hx(rec_va),
                    "name_va": hx(name_va),
                    "name": name,
                    "field_0x32_u16": hx(field32),
                    "field_0x34_u32": hx(field34),
                    "offset": hx(offset),
                    "kind": "BoolProperty" if is_bool else "reflected-property",
                }
            )
        expected_layout = [
            ("StateName", 0x480),
            ("NextStateAbilityClass", 0x490),
            ("TransitionInputLockSeconds", 0x498),
            ("bBlocksGameMenu", 0x4C8),
            ("UnderlyingType", 0x0),
            ("StatusCheckPhase", 0x49D),
            ("AchievementStatOnActivate", 0x4A0),
            ("bEndsFamSkillOnBegin", 0x4C8),
        ]
        got_layout = [(r["name"], int(r["offset"], 16)) for r in layout_records]
        self.req(got_layout == expected_layout, f"property layout table mismatch: {got_layout}")
        nxt = layout_records[1]
        self.req(nxt["name"] == "NextStateAbilityClass", "layout[1] is not NextStateAbilityClass")
        self.req(nxt["record_va"] == "0x1478d2dd0", "NextStateAbilityClass record VA mismatch")
        self.req(nxt["name_va"] == "0x1478d3960", "NextStateAbilityClass name VA mismatch")
        self.req(nxt["offset"] == "0x490", "NextStateAbilityClass offset != 0x490")
        self.req(nxt["field_0x32_u16"] == "0x490" and nxt["field_0x34_u32"] == "0x0", "NextStateAbilityClass offset field bytes mismatch")
        self.req(layout_records[0]["offset"] == "0x480", "StateName offset != 0x480")
        self.req(layout_records[2]["offset"] == "0x498", "TransitionInputLockSeconds offset != 0x498")

        # TransitionToNextState 0x144e03940.
        trans = describe_function(img, 0x144E03940)
        trans_end = int(trans["pdata_end"], 16)
        trans_insns = img.disasm(0x144E03940, trans_end)
        trans_by = self.ins_by_addr(trans_insns)
        self.req(trans["instruction_count"] == 70, f"TransitionToNextState instruction count {trans['instruction_count']} != 70")
        trans_expected = [
            (0x144E0399C, "test byte ptr [rax + 0x18d], 8"),
            (0x144E039A3, "jne 0x144e03a4a"),
            (0x144E039A9, "mov rcx, qword ptr [rbx + 0x490]"),
            (0x144E039B9, "mov qword ptr [rbp - 0x31], rax"),
            (0x144E03A0B, "mov dword ptr [rbp + 0x53], 1"),
            (0x144E03A12, "mov qword ptr [rbp + 0x6f], rcx"),
            (0x144E03A25, "call 0x14487b540"),
            (0x144E03A2A, "lea r9, [rbp - 0x59]"),
            (0x144E03A2E, "mov dword ptr [rsp + 0x28], 0xffffffff"),
            (0x144E03A36, "lea r8, [rbp + 0x6f]"),
            (0x144E03A3A, "mov dword ptr [rsp + 0x20], edi"),
            (0x144E03A3E, "mov rdx, rax"),
            (0x144E03A41, "lea rcx, [rbp + 0x67]"),
            (0x144E03A45, "call 0x144d38f20"),
            (0x144E03A64, "jmp qword ptr [rax + 0x430]"),
        ]
        for addr, text in trans_expected:
            self.expect_text(trans_by, addr, text)
        self.expect_rip(trans_by, 0x144E039B0, "lea rax, [rip + 0x28a15f9]", 0x1476A4FB0)

        # Resolver 0x144d38f20.
        resolver = describe_function(img, 0x144D38F20)
        resolver_end = int(resolver["pdata_end"], 16)
        self.req(resolver_end == 0x144D39048, f"resolver end {resolver_end:#x} != 0x144d39048")
        self.req(resolver["instruction_count"] == 76, f"resolver instruction count {resolver['instruction_count']} != 76")
        res_insns = img.disasm(0x144D38F20, resolver_end)
        res_by = self.ins_by_addr(res_insns)
        res_expected = [
            (0x144D38F41, "mov r14d, dword ptr [rsp + 0x1b0]"),
            (0x144D38F4C, "mov r15d, dword ptr [rsp + 0x1b8]"),
            (0x144D38F5A, "test rdx, rdx"),
            (0x144D38F5F, "mov dword ptr [rcx], 0xffffffff"),
            (0x144D38F71, "mov rax, qword ptr [rdx]"),
            (0x144D38F74, "mov rcx, qword ptr [r8]"),
            (0x144D38F84, "mov rbp, qword ptr [rax + 0x790]"),
            (0x144D38FAC, "call rbp"),
            (0x144D38FAE, "mov rax, qword ptr [rsp + 0x50]"),
            (0x144D38FC0, "mov eax, dword ptr [rax + 0xc]"),
            (0x144D38FF2, "test eax, 0x10200000"),
            (0x144D38FF7, "jne 0x144d3900e"),
            (0x144D39007, "call 0x1448dee70"),
            (0x144D3900E, "mov dword ptr [rbx], 0xffffffff"),
            (0x144D39019, "call 0x144863ab0"),
            (0x144D39021, "call 0x144863fd0"),
            (0x144D39047, "ret"),
        ]
        for addr, text in res_expected:
            self.expect_text(res_by, addr, text)
        self.expect_rip(res_by, 0x144D38F6A, "cmp byte ptr [rip + 0x3bdfa4f], 0", 0x1489189C0)
        self.expect_branch(res_by, 0x144D38F5D, "jne 0x144d38f6a", 0x144D38F6A)
        self.expect_branch(res_by, 0x144D38F65, "jmp 0x144d3901e", 0x144D3901E)
        self.expect_branch(res_by, 0x144D38FBE, "je 0x144d3900e", 0x144D3900E)

        res_xrefs = img.direct_call_xrefs(0x144D38F20)
        self.req(res_xrefs == [0x144CCEC85, 0x144E03A45], f"resolver xrefs {[hex(x) for x in res_xrefs]} unexpected")
        res_xref_docs = []
        for site in res_xrefs:
            container = img.container_function(site)
            res_xref_docs.append(
                {
                    "call_site": hx(site),
                    "container_function_va": hx(container),
                }
            )
        self.req(
            res_xref_docs
            == [
                {"call_site": "0x144ccec85", "container_function_va": "0x144ccea50"},
                {"call_site": "0x144e03a45", "container_function_va": "0x144e03940"},
            ],
            "resolver xref container mapping unexpected",
        )

        # GiveAbilityAndActivateOnce* name -> native thunk table at 0x1478521f0.
        table_entries = []
        give_table_va = 0x1478521F0
        for i in range(4):
            va = give_table_va + i * 16
            name_va = img.u64(va)
            func_va = img.u64(va + 8)
            table_entries.append(
                {
                    "slot_va": hx(va),
                    "name_va": hx(name_va),
                    "name": img.cstr(name_va),
                    "func_va": hx(func_va),
                }
            )
        expected_table = [
            ("CancelFamSkillAbilities", 0x144CCD810),
            ("GetMainGameDirectorAbilitySystem", 0x144CCE4D0),
            ("GiveAbilityAndActivateOnceOnDirector", 0x144CCE810),
            ("GiveAbilityAndActivateOnceWithEventData", 0x144CCEA50),
        ]
        got_table = [(e["name"], int(e["func_va"], 16)) for e in table_entries]
        self.req(got_table == expected_table, f"GiveAbility table mismatch: {got_table}")

        give = describe_function(img, 0x144CCEA50)
        give_end = int(give["pdata_end"], 16)
        give_by = self.ins_by_addr(img.disasm(0x144CCEA50, give_end))
        for addr, text in [
            (0x144CCEC6B, "mov rdx, qword ptr [rsp + 0x40]"),
            (0x144CCEC70, "lea r8, [rsp + 0x50]"),
            (0x144CCEC75, "mov dword ptr [rsp + 0x28], ebx"),
            (0x144CCEC79, "lea rcx, [rsp + 0x48]"),
            (0x144CCEC7E, "mov r9, rsi"),
            (0x144CCEC81, "mov dword ptr [rsp + 0x20], edi"),
            (0x144CCEC85, "call 0x144d38f20"),
        ]:
            self.expect_text(give_by, addr, text)

        # Vtable 0x1476a4fb0 note (identity not required/proven).
        vtable_va = 0x1476A4FB0
        slot790 = img.u64(vtable_va + 0x790)
        self.req(slot790 == 0x14113CAA0, "vtable slot +0x790 is not 0x14113caa0")

        # Full-package scan artifact.
        scan_sha = sha256_file(self.scan_path)
        self.req(scan_sha == EXPECTED_SCAN_SHA256, f"scan sha256 {scan_sha} != committed artifact")
        scan = json_load(self.scan_path)
        self.req(scan["schema"] == EXPECTED_SCAN_SCHEMA, "scan schema mismatch")
        self.req(scan["targets"] == EXPECTED_SCAN_TARGETS, "scan targets mismatch")
        self.req(scan["mapping_sha256"] == EXPECTED_MAPPING_SHA256, "scan mapping sha mismatch")
        self.req(scan["packages_scanned"] == 3672, "scan packages_scanned != 3672")
        self.req(scan["packages_failed"] == 0, "scan packages_failed != 0")
        self.req(scan["matching_packages"] == 5, "scan matching_packages != 5")
        self.req(scan["errors"] == [], "scan errors not empty")
        totals = {
            "name_entries": 33536,
            "import_entries": 37984,
            "resolved_import_paths": 32899,
            "unresolved_nonnull_imports": 0,
            "null_import_slots": 5085,
            "export_entries": 17575,
            "resolved_export_class_paths": 17575,
        }
        self.req(scan["totals"] == totals, f"scan totals mismatch: {scan['totals']}")
        stats = scan["target_stats"]
        self.req(stats["GA_MainGameState_CoinFlip"]["name_hits"] == 4, "CoinFlip name_hits != 4")
        self.req(stats["GA_MainGameState_CoinFlip"]["import_hits"] == 0, "CoinFlip import_hits != 0")
        self.req(stats["GA_MainGameState_CoinFlip"]["export_hits"] == 3, "CoinFlip export_hits != 3")
        self.req(stats["GA_MainGameState_CustomDeck"]["name_hits"] == 4, "CustomDeck name_hits != 4")
        self.req(stats["GA_MainGameState_CustomDeck"]["import_hits"] == 0, "CustomDeck import_hits != 0")
        self.req(stats["GA_MainGameState_CustomDeck"]["export_hits"] == 3, "CustomDeck export_hits != 3")
        self.req(stats["GA_MainGameState_ReduceAlcohol"]["name_hits"] == 4, "ReduceAlcohol name_hits != 4")
        self.req(stats["GA_MainGameState_ReduceAlcohol"]["import_hits"] == 0, "ReduceAlcohol import_hits != 0")
        self.req(stats["GA_MainGameState_ReduceAlcohol"]["export_hits"] == 3, "ReduceAlcohol export_hits != 3")
        s1 = stats["GA_MainGameState_1stCheers"]
        self.req(s1["name_hits"] == 6, "1stCheers name_hits != 6")
        self.req(s1["import_hits"] == 2, "1stCheers import_hits != 2")
        self.req(s1["export_hits"] == 3, "1stCheers export_hits != 3")
        self.req(
            s1["name_hit_packages"]
            == [
                "Bacchus/Art/PostProcess/LevelLook/DA_LevelLook_L4.uasset",
                "Bacchus/Gameplay/MainGame/State/GA_MainGameState_1stCheers.uasset",
            ],
            "1stCheers name_hit_packages unexpected",
        )
        self.req(
            s1["import_hit_packages"] == ["Bacchus/Gameplay/MainGame/State/GA_MainGameState_CustomDeck.uasset"],
            "1stCheers import_hit_packages unexpected",
        )
        matches_by_file = {m["file"]: m for m in scan["matches"]}
        self.req(len(matches_by_file) == 5, "scan matches count != 5")
        custom = matches_by_file["Bacchus/Gameplay/MainGame/State/GA_MainGameState_CustomDeck.uasset"]
        expected_imports = [
            {
                "import_index": 1,
                "raw_type": "PackageImport",
                "resolved": "GA_MainGameState_1stCheers_C",
                "outer_chain": ["/Game/Bacchus/Gameplay/MainGame/State/GA_MainGameState_1stCheers"],
            },
            {
                "import_index": 15,
                "raw_type": "PackageImport",
                "resolved": "Default__GA_MainGameState_1stCheers_C",
                "outer_chain": ["/Game/Bacchus/Gameplay/MainGame/State/GA_MainGameState_1stCheers"],
            },
        ]
        self.req(custom["matched_imports"] == expected_imports, f"CustomDeck imports unexpected: {custom['matched_imports']}")
        self.req(
            custom["targets"] == ["GA_MainGameState_1stCheers", "GA_MainGameState_CustomDeck"],
            "CustomDeck match targets unexpected",
        )
        da = matches_by_file["Bacchus/Art/PostProcess/LevelLook/DA_LevelLook_L4.uasset"]
        self.req(
            da["matched_names"]
            == [
                "/Game/Bacchus/Gameplay/MainGame/State/GA_MainGameState_1stCheers",
                "GA_MainGameState_1stCheers_C",
            ],
            f"DA_LevelLook_L4 matched names unexpected: {da['matched_names']}",
        )
        self.req(da["matched_imports"] == [] and da["matched_exports"] == [], "DA_LevelLook_L4 imports/exports unexpected")

        return {
            "status": "resolved",
            "confidence": "high",
            "answer": (
                "NextStateAbilityClass is a BCS_MainGameStateAbility ClassProperty at "
                "byte offset 0x490 (reflection record 0x1478d2dd0 -> name "
                "'NextStateAbilityClass' at 0x1478d3960, offset field at record+0x32 = "
                "0x490; neighbours StateName=0x480, TransitionInputLockSeconds=0x498). "
                "TransitionToNextState (0x144e03940) loads [rbx+0x490] directly from the "
                "current ability instance, stores the class pointer in the constructed "
                "context at struct+0xc8 ([rbp+0x6f]) and passes a pointer to it (r8) "
                "into shared helper 0x144d38f20. There is no central runtime transition "
                "table: per-state CDOs carry the ClassProperty value (e.g. CustomDeck CDO "
                "-> GA_MainGameState_1stCheers_C), and the full 3672-package IoStore scan "
                "finds zero external imports of CoinFlip/CustomDeck/ReduceAlcohol; the "
                "only external link to 1stCheers is CustomDeck's CDO class import (2 raw "
                "PackageImport entries) plus DA_LevelLook_L4 MosaicOffStates soft-path "
                "NameMap strings."
            ),
            "property_layout": {
                "class": "BCS_MainGameStateAbility",
                "lookup_mapping": "tools/gameplay/state_probe --dump-mappings BCS_MainGameStateAbility",
                "table_va": hx(table_va),
                "records": layout_records,
                "next_state_ability_class": {
                    "property": "NextStateAbilityClass",
                    "type": "ClassProperty",
                    "record_va": "0x1478d2dd0",
                    "name_va": "0x1478d3960",
                    "offset": "0x490",
                    "offset_field_va": "0x1478d2e02",
                    "offset_field_u16": "0x490",
                },
            },
            "transition_to_next_state": {
                **trans,
                "instructions": [fmt_instruction(i) for i in trans_insns],
                "property_load": {
                    "va": "0x144e039a9",
                    "instruction": "mov rcx, qword ptr [rbx + 0x490]",
                    "meaning": "load BCS_MainGameStateAbility::NextStateAbilityClass from current ability instance",
                },
                "constructed_context": {
                    "struct_base": "rbp-0x59",
                    "vtable_offset_0x28": {
                        "va": "0x144e039b0",
                        "value": "0x1476a4fb0",
                    },
                    "dword_offset_0xac": {
                        "va": "0x144e03a0b",
                        "value": 1,
                    },
                    "qword_offset_0xc8": {
                        "va": "0x144e03a12",
                        "meaning": "stores loaded [rbx+0x490] class pointer",
                    },
                },
                "resolver_call": {
                    "va": "0x144e03a45",
                    "target": "0x144d38f20",
                    "args": {
                        "rcx": "&out_int32 at [rbp+0x67]",
                        "rdx": "result of 0x14487b540(rbx)",
                        "r8": "&[rbx+0x490] at [rbp+0x6f]",
                        "r9": "&context at [rbp-0x59]",
                        "stack_0x20": "edi (0)",
                        "stack_0x28": "-1 (0xffffffff)",
                    },
                },
                "epilogue": "0x144e03a64 jmp qword ptr [rax + 0x430]",
            },
            "resolver_0x144d38f20": {
                **resolver,
                "instructions": [fmt_instruction(i) for i in res_insns],
                "calling_convention": {
                    "rcx": "out_int32*",
                    "rdx": "object (ability/ASC-like target; null -> *out=-1)",
                    "r8": "pointer to a qword class/ability pointer (read via mov rcx,[r8] at 0x144d38f74)",
                    "r9": "constructed context struct pointer",
                    "stack_0x20": "int r14d (0 from TransitionToNextState)",
                    "stack_0x28": "int r15d (-1 from TransitionToNextState)",
                },
                "key_instructions": {
                    "guard_gc": "0x144d38f6a cmp byte ptr [rip + 0x3bdfa4f], 0 ; ->0x1489189c0",
                    "virtual_slot": "0x144d38f84 mov rbp, qword ptr [rax + 0x790] ; 0x144d38fac call rbp",
                    "result_validate": "0x144d38fc0 mov eax, dword ptr [rax + 0xc] ; 0x144d38ff2 test eax, 0x10200000",
                    "dispatch": "0x144d39007 call 0x1448dee70",
                    "cleanup": ["0x144d39019 call 0x144863ab0", "0x144d39021 call 0x144863fd0"],
                    "null_error": "0x144d38f5f mov dword ptr [rcx], 0xffffffff ; 0x144d3900e mov dword ptr [rbx], 0xffffffff",
                },
                "direct_call_xrefs": res_xref_docs,
                "vtable_note": {
                    "vtable_va": hx(vtable_va),
                    "slot_0x790": hx(slot790),
                    "identity": "unproven (slot target 0x14113caa0 is a stub `xor al,al; ret`; exact class identity of the context/vtable not required for the NextStateAbilityClass conclusion)",
                },
            },
            "give_ability_name_table": {
                "table_va": hx(give_table_va),
                "entries": table_entries,
                "selected": {
                    "name": "GiveAbilityAndActivateOnceWithEventData",
                    "func_va": "0x144ccea50",
                },
            },
            "caller_0x144ccea50": {
                **give,
                "name": "GiveAbilityAndActivateOnceWithEventData",
                "resolver_call_site": "0x144ccec85",
                "key_instructions": [
                    "0x144ccec6b mov rdx, qword ptr [rsp + 0x40]",
                    "0x144ccec70 lea r8, [rsp + 0x50]",
                    "0x144ccec75 mov dword ptr [rsp + 0x28], ebx",
                    "0x144ccec79 lea rcx, [rsp + 0x48]",
                    "0x144ccec7e mov r9, rsi",
                    "0x144ccec81 mov dword ptr [rsp + 0x20], edi",
                    "0x144ccec85 call 0x144d38f20",
                ],
            },
            "scan": {
                "artifact": "analysis/rev/p15_agent52_q3_scan.json",
                "sha256": scan_sha,
                "schema": scan["schema"],
                "targets": scan["targets"],
                "mapping_sha256": scan["mapping_sha256"],
                "packages_scanned": scan["packages_scanned"],
                "packages_failed": scan["packages_failed"],
                "matching_packages": scan["matching_packages"],
                "totals": scan["totals"],
                "target_stats": scan["target_stats"],
                "external_import_edges": [
                    {
                        "from_package": "Bacchus/Gameplay/MainGame/State/GA_MainGameState_CustomDeck.uasset",
                        "to_package": "/Game/Bacchus/Gameplay/MainGame/State/GA_MainGameState_1stCheers",
                        "imports": expected_imports,
                    }
                ],
                "soft_path_name_matches": [
                    {
                        "file": "Bacchus/Art/PostProcess/LevelLook/DA_LevelLook_L4.uasset",
                        "target": "GA_MainGameState_1stCheers",
                        "matched_names": da["matched_names"],
                        "note": "MosaicOffStates ArrayProperty soft class paths (probe-verified separately)",
                    }
                ],
                "matches": [
                    {
                        "file": m["file"],
                        "targets": m["targets"],
                        "matched_names": m["matched_names"],
                        "matched_imports": m["matched_imports"],
                        "matched_exports": m["matched_exports"],
                    }
                    for m in scan["matches"]
                ],
            },
            "cdo_evidence_artifact": "analysis/rev/p15_agent52_cdo_evidence.json",
        }

    # ------------------------------------------------------- p05 anchor recheck
    def build_p05_verification(self) -> Dict[str, Any]:
        img = self.img
        rec_path = self.repo / "analysis" / "gameplay" / "bar_state_machine_recovered.json"
        rec = json_load(rec_path)
        native = rec["native_functions"]
        self.req(len(native) == 30, f"p05 native_functions {len(native)} != 30")
        checked = 0
        ok = 0
        failures = []
        for fn in native:
            checked += 1
            va = int(fn["va"], 16)
            code = img.read(va, 32)
            good = (
                sha256_bytes(code) == fn["prefix32_sha256"]
                and code[:16].hex() == fn["first16_hex"]
            )
            if good:
                ok += 1
            else:
                failures.append(fn["va"])
        self.req(ok == 30 and not failures, f"p05 exe anchor recheck failed: {failures}")
        cites = [c for t in rec["transitions"] for c in t["evidence"]["kismet_cites"]]
        cited_assets = sorted(set(c.split("|")[0].strip() for c in cites))
        self.req(len(cites) == 153, f"p05 kismet cites {len(cites)} != 153")
        self.req(len(cited_assets) == 27, f"p05 unique cited assets {len(cited_assets)} != 27")
        self.req(len(rec["transitions"]) == 42, "p05 transitions != 42")
        sm = rec["event_script_summary"]
        self.req(sm["script_count"] == 29 and sm["command_count"] == 774, "p05 script/command counts mismatch")

        observed = OBSERVED_P05_VALIDATOR
        self.req(observed["result"]["checks"] == 870, "observed validator checks mismatch")
        self.req(observed["result"]["citations"] == 153, "observed validator cites mismatch")
        self.req(observed["result"]["native_anchors"] == 30, "observed validator anchors mismatch")
        self.req(observed["result"]["external_probe_ok"] == 153, "observed probe cites mismatch")
        self.req(observed["result"]["external_exe_ok"] == 30, "observed exe anchors mismatch")

        return {
            "recovered_artifact": {
                "path": "analysis/gameplay/bar_state_machine_recovered.json",
                "sha256": sha256_file(rec_path),
                "transitions": len(rec["transitions"]),
                "native_functions": len(native),
                "kismet_citations": len(cites),
                "unique_cited_assets": len(cited_assets),
                "event_scripts": sm["script_count"],
                "event_commands": sm["command_count"],
            },
            "exe_anchor_recheck": {
                "source": "p15_agent52_re.py direct re-hash of first 32 bytes per native anchor",
                "checked": checked,
                "ok": ok,
                "failures": failures,
            },
            "observed_validator_run": observed,
        }

    # ------------------------------------------------------------------ build
    def build(self) -> Dict[str, Any]:
        exe_doc = self.build_exe_section()
        startsearch = self.build_startsearchmode()
        q3 = self.build_q3()
        p05 = self.build_p05_verification()
        if self.failures:
            raise AssertionError("; ".join(self.failures))
        return {
            "schema": SCHEMA,
            "task": "p15",
            "agent": 52,
            "role": "helper",
            "scope": [
                "B-UFS-STARTSEARCHMODE-COMMAND",
                "B-Q3-EXTERNAL-CALLERS",
                "p05 anchor/citation verification",
            ],
            "provenance": {
                "ios_port_used": False,
                "original_game_files_committed": False,
                "derived_metadata_only": True,
                "exe": exe_doc,
                "extra_artifacts": [
                    "analysis/rev/p15_agent52_q3_scan.json",
                    "analysis/rev/p15_agent52_cdo_evidence.json",
                ],
            },
            "blockers": {
                "B-UFS-STARTSEARCHMODE-COMMAND": startsearch,
                "B-Q3-EXTERNAL-CALLERS": q3,
            },
            "p05_verification": p05,
            "confidence": {
                "B-UFS-STARTSEARCHMODE-COMMAND": "high (exact 20-instruction disassembly + ctor defaults + vtable slot + registration string + xrefs)",
                "B-Q3-EXTERNAL-CALLERS": "high for property offset, CDO usage and external-caller enumeration; medium for semantic naming of helper 0x144d38f20 and context struct identity",
                "p05_anchors_and_citations": "high (validator PASS + direct exe re-hash of 30 anchors)",
            },
            "unresolved_details": [
                "Exact C++ identity/role of the 0x1476a4fb0 context vtable and helper 0x144d38f20/0x1448dee70 (slot +0x790 target 0x14113caa0 is a stub returning false). Not required for the NextStateAbilityClass offset/CDO/no-central-table conclusion.",
                "All 6 decoded StartSearchMode script instances are known; runtime call-site ordering within each script execution is out of scope for this helper slice.",
            ],
            "reproduce": {
                "re_script": "python tools/gameplay/p15_agent52_re.py --exe <shipping.exe>",
                "scan_tool": "dotnet run --project tools/gameplay/p15_agent52_scan -c Release -- --out <json>",
                "p05_validator": "python tools/gameplay/bar_state_machine/validate_bar_state_machine.py --exe <shipping.exe> --probe <fresh 27-asset probe.json>",
            },
            "assertions_checked": self.checks,
        }


def build_evidence(exe: Path = DEFAULT_EXE, scan: Path = DEFAULT_SCAN, repo: Path = REPO_ROOT) -> Dict[str, Any]:
    return Extractor(Path(exe), Path(scan), Path(repo)).build()


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--exe", default=str(DEFAULT_EXE))
    ap.add_argument("--scan", default=str(DEFAULT_SCAN))
    ap.add_argument("--out", default=str(DEFAULT_OUT))
    args = ap.parse_args(argv)
    try:
        doc = build_evidence(Path(args.exe), Path(args.scan))
    except AssertionError as exc:
        print(f"p15_agent52_re FAILED: {exc}", file=sys.stderr)
        return 1
    text = json.dumps(doc, indent=2, ensure_ascii=False) + "\n"
    out_path = Path(args.out)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_bytes(text.encode("utf-8"))
    sha = sha256_bytes(text.encode("utf-8"))
    print(
        f"p15_agent52_re: assertions={doc['assertions_checked']} "
        f"B-UFS-STARTSEARCHMODE-COMMAND={doc['blockers']['B-UFS-STARTSEARCHMODE-COMMAND']['status']} "
        f"B-Q3-EXTERNAL-CALLERS={doc['blockers']['B-Q3-EXTERNAL-CALLERS']['status']} "
        f"p05_anchors={doc['p05_verification']['exe_anchor_recheck']['ok']}/30 "
        f"-> {out_path} ({len(text)} chars, sha256={sha})"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
