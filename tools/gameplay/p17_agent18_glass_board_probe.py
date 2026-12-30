#!/usr/bin/env python3
"""Independent exe probe + vector oracle for p17 agent-18 glass/board handlers.

Slice: 9 BCS_ChobiCommand_* classes from the p09 EventScript dossier whose
Execute bodies are recovered exactly from the original Windows UE 5.8
shipping executable:

  AddGlass, ArrangeGlassesSymmetric, BreakAllGlasses, CountUpFamAlcoholMax,
  HideBoard, RemoveAllGlasses, SetGlassLabel, ShowBoard,
  ShowBoardPlayerAlcoholMaxPreview

The probe re-derives every static fact from the shipping PE (independent of
the p09 pseudocode):
  * Execute VA/size and .pdata fragment coverage, CFG-reachable extent
  * exact ordered direct call targets, virtual-call slots, memory
    displacements and immediates
  * rip-relative globals: GC retain gate 0x1489189c0, weak-object lookup
    globals 0x14891bb00/0x14891bb08
  * ASCII FName string literals passed to 0x141303e40 (ChobiHideBoard /
    ChobiShowBoard at length 0xe)
  * ctor field default stores, including the inline 16-byte zero helper
    0x14115eda0 and opaque FText helper 0x1411e5940
  * return-contract shape (constant false vs conditional yield)

It then emits:
  analysis/gameplay/p17_agent18_glass_board_handlers.json  (exe manifest)
  tests/vectors/p17_agent18_glass_board_vectors.json       (oracle vectors)

Usage:
  python tools/gameplay/p17_agent18_glass_board_probe.py --build
  python tools/gameplay/p17_agent18_glass_board_probe.py --check
"""
from __future__ import annotations

import argparse
import hashlib
import json
import struct
import sys
from pathlib import Path

try:
    import capstone
    import pefile
except ImportError as exc:  # pragma: no cover
    raise SystemExit("pefile and capstone are required: %s" % exc)

ROOT = Path(__file__).resolve().parents[2]
EXE_PATH = Path(
    r"C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64"
    r"\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe"
)
EXE_SHA256 = "9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082"
DOSSIER_PATH = ROOT / "analysis/gameplay/eventscript_vm_recovered.json"
MANIFEST_PATH = ROOT / "analysis/gameplay/p17_agent18_glass_board_handlers.json"
VECTORS_PATH = ROOT / "tests/vectors/p17_agent18_glass_board_vectors.json"

PREFIX = "BCS_ChobiCommand_"

# ---------------------------------------------------------------------------
# Modeled handler expectations (all addresses are shipping-exe VAs).
# `calls` is the exact, ordered list of direct `call rel32` targets as they
# appear in the CFG-disassembled Execute body (address order, duplicates kept).
# `slots` are virtual-call slot displacements.
# `cmd_fields` are command-object offsets (>= 0x98) read/written by Execute.
# `host_fields` / `struct_fields` are inline object offsets read by Execute.
# `ctor_defaults` maps an offset to the exact little-endian bytes written by
# the ctor for offsets >= 0x98 (empty writes left out).
# ---------------------------------------------------------------------------
MODELED = {
    "AddGlass": {
        "semantics": "glass_add",
        "summary": "root; save=0x144d56d30(root); ui=0x144d56ca0(root); glass=0x144e09f50(save,i32 cmd+0x98); selector=u8 cmd+0x9c; selector 1->placed_by1(root), 2->placed_by2(root); require glass and (selector==0 || placed); 0x144deb190(ui,glass,placed)",
        "execute_va": "0x144d6cc20",
        "execute_size": 178,
        "ctor_va": "0x144d6cbe0",
        "return_contract": "constant_false",
        "gate_global": False,
        "weak_globals": False,
        "calls": ["0x144d56740", "0x144d56d30", "0x144d56ca0",
                  "0x144e09f50", "0x144d56c10", "0x144d56cb0",
                  "0x144deb190"],
        "slots": [],
        "cmd_fields": ["0x98", "0x9c"],
        "host_fields": [],
        "struct_fields": [],
        "immediates": ["0x20"],
        "strings": [],
        "ctor_defaults": {"0x98": "00000000", "0x9c": "00"},
    },
    "ArrangeGlassesSymmetric": {
        "semantics": "glass_arrange_symmetric",
        "summary": "root; ui=0x144d56ca0(root); board=*(u64)(ui+0x1e8); gate retain(board); weak-valid(board); 0x144dc5aa0(board, f32 cmd+0x98)",
        "execute_va": "0x144d6cd10",
        "execute_size": 164,
        "ctor_va": "0x144d6cce0",
        "return_contract": "constant_false",
        "gate_global": True,
        "weak_globals": True,
        "calls": ["0x144d56740", "0x144d56ca0", "0x14141a2a0",
                  "0x144dc5aa0"],
        "slots": [],
        "cmd_fields": ["0x98"],
        "host_fields": ["0x1e8"],
        "struct_fields": ["0xc", "0x30"],
        "immediates": ["0x10200000", "0x10", "0x20"],
        "strings": [],
        "ctor_defaults": {"0x98": "00000040"},
    },
    "BreakAllGlasses": {
        "semantics": "glass_break_all",
        "summary": "root/ui/board(ui+0x1e8); gate retain(board); world=vcmd 0x170; effect struct cmd+0x98 resolved via 0x144c31740/0x144484390 and owner array check; snapshot board+0x310/0x318; per valid glass load comp=*(glass+0x1b8), transform cache comp+0x1d8, spawn actor 0x142a07040 and setup/vcall 0xaf8/0x3e0, remove glass 0x144dc6a40; free snapshot",
        "execute_va": "0x144d6ce20",
        "execute_size": 1395,
        "ctor_va": "0x144d6cdc0",
        "return_contract": "constant_false",
        "gate_global": True,
        "weak_globals": True,
        "calls": ["0x144d56740", "0x144d56ca0", "0x14141a2a0",
                  "0x144c31740", "0x144484390", "0x144c31740",
                  "0x14115d520", "0x144af5a90", "0x144d37810",
                  "0x144d37880", "0x144d37880", "0x14125cb50",
                  "0x14125b5d0", "0x142f9dd30", "0x144c332d0",
                  "0x142a07040", "0x144c4a4a0", "0x144c466e0",
                  "0x144c43c60", "0x144dc6a40", "0x1411c4430",
                  "0x1467ca450"],
        "slots": ["0x170", "0x3e0", "0xaf8"],
        "cmd_fields": ["0x98", "0xa8", "0xb0", "0xb8", "0xc0"],
        "host_fields": ["0x10", "0x1b8", "0x1d8", "0x1f0", "0x200",
                        "0x210", "0x220", "0x2a8", "0x30", "0x310",
                        "0x318", "0x38"],
        "struct_fields": ["0xc", "0x30"],
        "immediates": ["0x10200000", "0x40", "0x8", "0x2", "0x210"],
        "strings": [],
        "ctor_defaults": {
            "0x98": "00" * 16,
            "0xa8": "0000000000000000",
            "0xb0": "0000000000000000",
            "0xb8": "0000000000003440",
            "0xc0": "8fc2753d",
        },
    },
    "CountUpFamAlcoholMax": {
        "semantics": "alcohol_max_count_up",
        "summary": "clear cmd+e0/e8; resolve step sound instanced struct cmd+0xa0 (sound owner 0x142e45f70 + 0x144484390 + array check), gate retain, store cmd+0xd0; ctx=vcmd 0x170; scene=0x144d49b10(ctx); holder=*(scene+0xb8); target=*(holder+0x340) gate-retained; store cmd+0xec=-1; vcmd 0x2e8(target,&ec,&f0) helper 0x144d697b0; require target, ec!=-1, ec<f0; weak-assign cmd+b4/c4/bc; root flag 0x144d56750 cancels (re-applies diff); else 0x144daafa0(target,ec), f4=ec, f8=*(ctx+0x868), cmd+0x100=-1.0, arm 0x144d563d0, tick 0x144d69830, yield 1",
        "execute_va": "0x144d69520",
        "execute_size": 589,
        "ctor_va": "0x144d69380",
        "return_contract": "conditional_yield",
        "gate_global": True,
        "weak_globals": False,
        "calls": ["0x142e45f70", "0x144484390", "0x142e45f70",
                  "0x14141a2a0", "0x144d49b10", "0x14141a2a0",
                  "0x14141a2a0", "0x141502df0", "0x14141a2a0",
                  "0x141502df0", "0x142884850", "0x14141a2a0",
                  "0x141502df0", "0x144d56750", "0x144daafa0",
                  "0x144daafa0", "0x144d563d0", "0x144d69830"],
        "slots": ["0x170", "0x2e8"],
        "cmd_fields": ["0xa0", "0xa8", "0xb4", "0xbc", "0xc4",
                       "0xd0", "0xe0", "0xe8", "0xec", "0xf0",
                       "0xf4", "0xf8", "0x100"],
        "host_fields": ["0x10", "0x12c", "0x30", "0x340", "0x38",
                        "0xb8", "0x868"],
        "struct_fields": [],
        "immediates": ["0x20", "0xffffffff"],
        "strings": [],
        "ctor_defaults": {
            "0x98": "0000803f",
            "0x9c": "01",
            "0xa0": "00" * 16,
            "0xb0": "0900000000000000",
            "0xb8": "0000000000000000",
            "0xc0": "0000000000000000",
            "0xc8": "00000000",
            "0xd0": "0000000000000000",
            "0xd8": "0000000000000000",
            "0xe0": "0000000000000000",
            "0xe8": "00000000",
            "0xec": "ffffffffffffffff",
            "0xf4": "ffffffff",
            "0xf8": "0000000000000000",
            "0x100": "000000000000f0bf",
        },
    },
    "HideBoard": {
        "semantics": "board_hide",
        "summary": "root; ui=0x144d56ca0(root); comp=*(u64)(ui+0x2a8); inner=*(comp+0x10); FName(tmp,0xe,\"ChobiHideBoard\"@0x1478445c0,1) via 0x141303e40; fname=*(fname_buf); if vcall inner+0x3c8(fname): 0x144ccbfa0(comp,f32 cmd+0x98)",
        "execute_va": "0x144d72f90",
        "execute_size": 151,
        "ctor_va": "0x144d72f60",
        "return_contract": "constant_false",
        "gate_global": False,
        "weak_globals": False,
        "calls": ["0x144d56740", "0x144d56ca0", "0x141303e40",
                  "0x144ccbfa0"],
        "slots": ["0x3c8"],
        "cmd_fields": ["0x98"],
        "host_fields": ["0x10", "0x2a8"],
        "struct_fields": [],
        "immediates": ["0xe", "0x20"],
        "strings": [["0x1478445c0", "ChobiHideBoard"]],
        "ctor_defaults": {"0x98": "0000803f"},
    },
    "RemoveAllGlasses": {
        "semantics": "glass_remove_all",
        "summary": "root; ui=0x144d56ca0(root); gate read; board=*(ui+0x1e8); if gate: board null->return; retain(board); board null/weak-invalid->return; data=*(board+0x310); count=u32(board+0x318); if count: snapshot=0x14115d520(8,8,count,0,&l40,count,&l4c), 0x144af5a90(snapshot,data,count); per snapshot glass (skip null/weak-invalid) 0x144dc6a40(board,glass); free snapshot",
        "execute_va": "0x144d6d3d0",
        "execute_size": 421,
        "ctor_va": "0x144d6d3a0",
        "return_contract": "constant_false",
        "gate_global": True,
        "weak_globals": True,
        "calls": ["0x144d56740", "0x144d56ca0", "0x14141a2a0",
                  "0x14115d520", "0x144af5a90", "0x144dc6a40",
                  "0x1411c4430"],
        "slots": [],
        "cmd_fields": [],
        "host_fields": ["0x1e8", "0x310", "0x318"],
        "struct_fields": ["0xc", "0x30"],
        "immediates": ["0x10200000", "0x8", "0x58"],
        "strings": [],
        "ctor_defaults": {},
    },
    "SetGlassLabel": {
        "semantics": "glass_set_label",
        "summary": "root; ui=0x144d56ca0(root); board=*(ui+0x1e8); gate retain(board); weak-valid(board); count=i32(board+0x318); data=*(board+0x310); per i<count: glass=*(data+8i) skip null/weak-invalid; label=*(glass+0x2e0) skip null; if u32(label+0x34)==u32(cmd+0x98): 0x144dc4c20(glass,&cmd+0xa0 FText)",
        "execute_va": "0x144d6d800",
        "execute_size": 319,
        "ctor_va": "0x144d6d7c0",
        "return_contract": "constant_false",
        "gate_global": True,
        "weak_globals": True,
        "calls": ["0x144d56740", "0x144d56ca0", "0x14141a2a0",
                  "0x144dc4c20"],
        "slots": [],
        "cmd_fields": ["0x98", "0xa0"],
        "host_fields": ["0x1e8", "0x2e0", "0x310", "0x318", "0x34"],
        "struct_fields": ["0xc", "0x30"],
        "immediates": ["0x10200000", "0x8", "0x10"],
        "strings": [],
        "ctor_defaults": {
            "0x98": "00000000",
            "0xa0": "00" * 12,
        },
    },
    "ShowBoard": {
        "semantics": "board_show",
        "summary": "root; ui=0x144d56ca0(root); comp=*(ui+0x2a8); inner=*(comp+0x10); FName(tmp,0xe,\"ChobiShowBoard\"@0x1478447e0,1) via 0x141303e40; fname=*(fname_buf); if vcall inner+0x3c8(fname): 0x144ccbfe0(comp,f32 cmd+0x98)",
        "execute_va": "0x144d74790",
        "execute_size": 151,
        "ctor_va": "0x144d74760",
        "return_contract": "constant_false",
        "gate_global": False,
        "weak_globals": False,
        "calls": ["0x144d56740", "0x144d56ca0", "0x141303e40",
                  "0x144ccbfe0"],
        "slots": ["0x3c8"],
        "cmd_fields": ["0x98"],
        "host_fields": ["0x10", "0x2a8"],
        "struct_fields": [],
        "immediates": ["0xe", "0x20"],
        "strings": [["0x1478447e0", "ChobiShowBoard"]],
        "ctor_defaults": {"0x98": "0000803f"},
    },
    "ShowBoardPlayerAlcoholMaxPreview": {
        "semantics": "board_alcohol_max_preview",
        "summary": "root; ui=0x144d56dc0(root); ctx=vcmd 0x170; require ui/ctx; call_with_context 0x144e17910(ui,&cmd+d0,&cmd+d4); require ok && d0<d4; root flag 0x144d56750 or 0.0>=duration(cmd+0x98) -> 0x144e204d0(ui,d4) cancel; resolve step sound cmd+0xa0 -> cmd+0xb8 gate-retained; gate retain ctx; weak-assign cmd+0xc0; d8=u32(d0); dc=0; e8=*(ctx+0x858); arm 0x144d563d0; tick 0x144d71960; yield 1",
        "execute_va": "0x144d717a0",
        "execute_size": 440,
        "ctor_va": "0x144d716a0",
        "return_contract": "conditional_yield",
        "gate_global": True,
        "weak_globals": False,
        "calls": ["0x144d56740", "0x144d56dc0", "0x144e17910",
                  "0x144d56750", "0x142e45f70", "0x144484390",
                  "0x142e45f70", "0x14141a2a0", "0x14141a2a0",
                  "0x141502df0", "0x144d563d0", "0x144d71960",
                  "0x144e204d0"],
        "slots": ["0x170"],
        "cmd_fields": ["0x98", "0xa0", "0xa8", "0xb8", "0xc0",
                       "0xd0", "0xd4", "0xd8", "0xdc", "0xe8"],
        "host_fields": ["0x10", "0x30", "0x38", "0x858"],
        "struct_fields": [],
        "immediates": ["0x30"],
        "strings": [],
        "ctor_defaults": {
            "0x98": "0000803f",
            "0xa0": "00" * 16,
            "0xb0": "09000000",
            "0xb8": "0000000000000000",
            "0xc0": "0000000000000000",
            "0xc8": "0000000000000000",
            "0xd0": "ffffffffffffffff",
            "0xd8": "ffffffff",
            "0xdc": "0000000000000000",
            "0xe8": "0000000000000000",
        },
    },
}

HOST_DEFAULTS = {
    "root": 1,
    "save": 2,
    "ui_1e0": 3,
    "ui_1e8": 4,
    "placed_by1": 5,
    "placed_by2": 6,
    "glass": 7,
    "instance_owner": 8,
    "sound_owner": 9,
    "effect": 10,
    "world": 11,
    "scene": 12,
    "scene_min": 3,
    "snapshot": 13,
    "cache_alloc": 14,
    "transformed": 15,
    "spawned": 16,
    "effect_duration_bits": "0x3f800000",
    "fname_buf": 17,
    "ctx_actor": 18,
    "gate": True,
    "preview_ok": True,
    "preview_min": 0,
    "preview_max": 5,
    "inner_ok": True,
    "weak_valid": True,
    "weak_invalid": [],
    "mem": [],
    "call_returns": {},
}

SPECIAL_CALL_FIELDS = {
    "0x144d56740": "root",
    "0x144d56d30": "save",
    "0x144d56ca0": "ui_1e0",
    "0x144d56dc0": "ui_1e8",
    "0x144d56cb0": "placed_by1",
    "0x144d56c10": "placed_by2",
    "0x144e09f50": "glass",
    "0x144c31740": "instance_owner",
    "0x142e45f70": "sound_owner",
    "0x144484390": "effect",
    "0x144d37810": "cache_alloc",
    "0x14115d520": "snapshot",
    "0x14125cb50": "transformed",
    "0x142a07040": "spawned",
    "0x144c43c60": "effect_duration_bits",
    "0x141303e40": "fname_buf",
    "0x144d49b10": "scene",
    "0x142884850": "ctx_actor",
}


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


class PeImage:
    def __init__(self) -> None:
        if not EXE_PATH.exists():
            raise SystemExit("shipping exe not found: %s" % EXE_PATH)
        self.pe = pefile.PE(str(EXE_PATH), fast_load=True)
        self.image_base = int(self.pe.OPTIONAL_HEADER.ImageBase)
        self.sections = []
        for section in self.pe.sections:
            self.sections.append(
                (
                    int(section.VirtualAddress),
                    int(section.Misc_VirtualSize),
                    int(section.PointerToRawData),
                    int(section.SizeOfRawData),
                    section.Name.rstrip(b"\x00").decode("ascii", "replace"),
                )
            )
        self.md = capstone.Cs(capstone.CS_ARCH_X86, capstone.CS_MODE_64)
        self.md.detail = True
        self._pdata = self._load_pdata()

    def _load_pdata(self):
        pdata = None
        for s in self.pe.sections:
            if s.Name.rstrip(b"\x00") == b".pdata":
                pdata = s
                break
        if pdata is None:
            return []
        raw = pdata.get_data()
        entries = []
        for off in range(0, len(raw) - (len(raw) % 12), 12):
            begin, end, unwind = struct.unpack_from("<III", raw, off)
            if begin == 0 or end == 0:
                continue
            entries.append((begin, end, unwind))
        return entries

    def rva(self, va: int) -> int:
        return va - self.image_base

    def va(self, rva: int) -> int:
        return self.image_base + rva

    def read_va(self, va: int, size: int) -> bytes:
        rva = self.rva(va)
        for virt, vsize, raw_off, raw_size, _name in self.sections:
            if virt <= rva < virt + max(vsize, raw_size):
                delta = rva - virt
                if delta + size > raw_size:
                    return b""
                start = raw_off + delta
                return self.pe.__data__[start:start + size]
        return b""

    def section_of(self, va: int):
        rva = self.rva(va)
        for virt, vsize, raw_off, raw_size, name in self.sections:
            if virt <= rva < virt + max(vsize, raw_size):
                return name
        return None

    def disasm(self, va: int, size: int):
        raw = self.read_va(va, size)
        if len(raw) != size:
            return None
        insns = list(self.md.disasm(raw, va))
        if not insns:
            return None
        consumed = sum(i.size for i in insns)
        return insns if consumed == size else None

    def pdata_group(self, va: int):
        begin = self.rva(va)
        starts = {b: e for b, e, _u in self._pdata}
        if begin not in starts:
            return None
        first = (begin, starts[begin])
        cursor = begin
        while cursor in starts:
            cursor = starts[cursor]
        return first, cursor

    def function_cfg(self, entry_va: int, limit: int = 0x4000):
        pending = [entry_va]
        seen = {}
        complete = True
        budget = 8192
        while pending and budget > 0:
            budget -= 1
            va = pending.pop()
            if va in seen:
                continue
            raw = self.read_va(va, 15)
            if not raw:
                complete = False
                break
            decoded = list(self.md.disasm(raw, va, count=1))
            if not decoded:
                complete = False
                break
            insn = decoded[0]
            if insn.address < entry_va or insn.address - entry_va > limit:
                complete = False
                break
            seen[va] = insn
            nxt = insn.address + insn.size
            mnem = insn.mnemonic
            if mnem in ("ret", "int3", "ud2"):
                continue
            ops = insn.operands
            if mnem == "jmp":
                if ops and ops[0].type == capstone.x86.X86_OP_IMM:
                    pending.append(int(ops[0].imm))
                else:
                    complete = False
                continue
            if mnem.startswith("j") and len(ops) >= 1 and ops[0].type == capstone.x86.X86_OP_IMM:
                pending.append(int(ops[0].imm))
                pending.append(nxt)
                continue
            pending.append(nxt)
        if not seen:
            return None, 0, False
        end = max(i.address + i.size for i in seen.values())
        size = end - entry_va
        insns = self.disasm(entry_va, size)
        if insns is None:
            return None, size, False
        if len(insns) != len(seen):
            complete = False
        return insns, size, complete

    def format_va(self, va: int) -> str:
        return "0x%x" % va

    def decode_asciiz(self, va: int, limit: int = 64) -> str | None:
        raw = self.read_va(va, limit)
        out = []
        for byte in raw:
            if byte == 0:
                break
            if byte < 0x20 or byte > 0x7E:
                return None
            out.append(chr(byte))
        if len(out) < 2:
            return None
        return "".join(out)


class Checks:
    def __init__(self) -> None:
        self.total = 0
        self.failures = []

    def ok(self, condition: bool, label: str) -> bool:
        self.total += 1
        if not condition:
            self.failures.append(label)
        return bool(condition)


def analyze_ctor(pe: PeImage, ctor_va: int, checks: Checks, label: str):
    """Disassemble ctor until ret and collect explicit writes at offsets >=0x98.

    Handles: immediate stores (byte/dword/qword), xor-zeroed/reg-copied values,
    movabs 64-bit constants, rip-relative xmm constants, `lea rcx,[rbx+off]`
    followed by the 16-byte zero helper 0x14115eda0, and the opaque FText
    helper 0x1411e5940 (modeled as 12 zero bytes: qword ptr + flags dword).
    """
    raw = pe.read_va(ctor_va, 0x300)
    if not raw:
        checks.ok(False, label + ".ctor.readable")
        return {}
    insns = []
    for insn in pe.md.disasm(raw, ctor_va):
        insns.append(insn)
        if insn.mnemonic == "ret":
            break
    checks.ok(bool(insns) and insns[-1].mnemonic == "ret", label + ".ctor.ret")

    writes = {}
    regs = {}  # canonical name -> ('imm', bytes) | ('addr', va) | ('objptr', off)
    xmms = {}

    def canon_reg(reg_id):
        name = pe.md.reg_name(reg_id).lower()
        aliases = {
            "al": "rax", "ah": "rax", "ax": "rax", "eax": "rax",
            "bl": "rbx", "bh": "rbx", "bx": "rbx", "ebx": "rbx",
            "cl": "rcx", "ch": "rcx", "cx": "rcx", "ecx": "rcx",
            "dl": "rdx", "dh": "rdx", "dx": "rdx", "edx": "rdx",
            "r8b": "r8", "r8w": "r8", "r8d": "r8",
            "r9b": "r9", "r9w": "r9", "r9d": "r9",
        }
        return aliases.get(name, name)

    def write_bytes(off, data):
        if off < 0x98:
            return
        for i, b in enumerate(data):
            writes[off + i] = b

    X86 = capstone.x86
    for insn in insns:
        ops = insn.operands
        m = insn.mnemonic
        if m == "call":
            target = int(ops[0].imm) if ops and ops[0].type == X86.X86_OP_IMM else None
            if target == 0x14115eda0:
                ptr = regs.get("rcx")
                checks.ok(isinstance(ptr, tuple) and ptr[0] == "objptr",
                          label + ".ctor.zero16_arg")
                if isinstance(ptr, tuple) and ptr[0] == "objptr":
                    write_bytes(ptr[1], b"\x00" * 16)
            elif target == 0x1411e5940:
                ptr = regs.get("rcx")
                checks.ok(isinstance(ptr, tuple) and ptr[0] == "objptr",
                          label + ".ctor.ftext_arg")
                if isinstance(ptr, tuple) and ptr[0] == "objptr":
                    write_bytes(ptr[1], b"\x00" * 12)
            elif target == 0x144d56330:
                pass  # base BCS_ChobiCommand ctor
            else:
                checks.ok(False, "%s.ctor.unexpected_call_%s" % (
                    label, "0x%x" % target if target is not None else "indirect"))
            for r in ("rax", "rcx", "rdx", "r8", "r9", "r10", "r11"):
                regs.pop(r, None)
            continue
        if m == "xor" and len(ops) == 2 and ops[0].type == X86.X86_OP_REG and ops[0].reg == ops[1].reg:
            regs[canon_reg(ops[0].reg)] = ("imm", b"\x00" * 8)
            continue
        if m == "lea" and len(ops) == 2 and ops[0].type == X86.X86_OP_REG and ops[1].type == X86.X86_OP_MEM:
            mem = ops[1].mem
            dst = canon_reg(ops[0].reg)
            if mem.base == X86.X86_REG_RIP:
                regs[dst] = ("addr", insn.address + insn.size + mem.disp)
            elif mem.base == X86.X86_REG_RBX and mem.index == 0:
                regs[dst] = ("objptr", mem.disp)
            else:
                regs.pop(dst, None)
            continue
        if m == "movabs" and len(ops) == 2 and ops[0].type == X86.X86_OP_REG and ops[1].type == X86.X86_OP_IMM:
            regs[canon_reg(ops[0].reg)] = ("imm", (int(ops[1].imm) & 0xFFFFFFFFFFFFFFFF).to_bytes(8, "little"))
            continue
        if m in ("mov", "movups", "movsd", "movss", "movss") and len(ops) == 2:
            dst, src = ops
            if dst.type == X86.X86_OP_REG and src.type == X86.X86_OP_MEM and src.mem.base == X86.X86_REG_RIP:
                size = {X86.X86_OP_REG: dst.size}.get(dst.type, 0) or (16 if m == "movups" else 8 if m == "movsd" else 4)
                tgt = insn.address + insn.size + src.mem.disp
                xmms[dst.reg] = pe.read_va(tgt, size)
                continue
            if dst.type == X86.X86_OP_REG and src.type == X86.X86_OP_IMM:
                size = dst.size or 8
                value = int(src.imm) & ((1 << (size * 8)) - 1) if src.size else int(src.imm) & 0xFFFFFFFFFFFFFFFF
                if src.size:
                    value = int(src.imm) & ((1 << (src.size * 8)) - 1)
                regs[canon_reg(dst.reg)] = ("imm", value.to_bytes(8, "little"))
                continue
            if dst.type == X86.X86_OP_REG and src.type == X86.X86_OP_REG:
                key = canon_reg(src.reg)
                if key in regs:
                    regs[canon_reg(dst.reg)] = regs[key]
                else:
                    regs.pop(canon_reg(dst.reg), None)
                continue
            if dst.type == X86.X86_OP_MEM and dst.mem.base == X86.X86_REG_RBX and dst.mem.index == 0:
                off = dst.mem.disp
                size = dst.size or 8
                if off < 0x98:
                    # Base vtable / base-class fields are outside the slice.
                    continue
                if src.type == X86.X86_OP_REG:
                    if src.reg in xmms and len(xmms[src.reg]) >= size:
                        data = xmms[src.reg][:size]
                    else:
                        val = regs.get(canon_reg(src.reg))
                        if val is None or val[0] != "imm":
                            checks.ok(False, "%s.ctor.unknown_store_value_at_0x%x" % (label, off))
                            continue
                        data = val[1][:size]
                    write_bytes(off, data)
                elif src.type == X86.X86_OP_IMM:
                    data = (int(src.imm) & ((1 << (size * 8)) - 1)).to_bytes(size, "little")
                    write_bytes(off, data)
                continue
            if dst.type == X86.X86_OP_REG and src.type == X86.X86_OP_MEM:
                regs.pop(canon_reg(dst.reg), None)
                continue
        if m == "movzx" and len(ops) == 2 and ops[0].type == X86.X86_OP_REG:
            regs.pop(canon_reg(ops[0].reg), None)
    out = {}
    for off in sorted(writes):
        if off in (0x98,):
            pass
    # Coalesce contiguous byte writes into runs, preserving exact offsets.
    offsets = sorted(writes)
    idx = 0
    while idx < len(offsets):
        start = offsets[idx]
        run = bytearray([writes[start]])
        prev = start
        idx += 1
        while idx < len(offsets) and offsets[idx] == prev + 1:
            prev = offsets[idx]
            run.append(writes[prev])
            idx += 1
        out[start] = bytes(run)
    return out


def verify_handler(pe: PeImage, cls: str, entry: dict, spec: dict, checks: Checks):
    label = cls.replace(PREFIX, "")
    handler = entry["handler"]
    exec_va = int(handler["execute_va"], 16)
    ctor_va = int(handler["ctor_va"], 16)
    checks.ok(exec_va == int(spec["execute_va"], 16), label + ".execute_va_spec")
    checks.ok(ctor_va == int(spec["ctor_va"], 16), label + ".ctor_va_spec")
    checks.ok(pe.section_of(exec_va) == ".text", label + ".execute.in_text")
    checks.ok(pe.section_of(ctor_va) == ".text", label + ".ctor.in_text")

    pgroup = pe.pdata_group(exec_va)
    checks.ok(pgroup is not None and pgroup[0][0] == pe.rva(exec_va),
              label + ".pdata_start_entry")
    insns, cfg_size, cfg_complete = pe.function_cfg(exec_va)
    checks.ok(insns is not None and cfg_complete, label + ".cfg_extent_complete")
    if insns is None:
        return None
    checks.ok(cfg_size == spec["execute_size"],
              "%s.cfg_size %d != %d" % (label, cfg_size, spec["execute_size"]))
    checks.ok(pgroup is not None and pgroup[1] >= pe.rva(exec_va) + cfg_size,
              label + ".pdata_covers_cfg_extent")

    calls = [pe.format_va(int(i.operands[0].imm)) for i in insns
             if i.mnemonic == "call" and i.operands and
             i.operands[0].type == capstone.x86.X86_OP_IMM]
    checks.ok(calls == spec["calls"],
              "%s.calls_order %r != %r" % (label, calls, spec["calls"]))

    slot_candidates = {"0x170", "0x2e8", "0x3c8", "0x3e0", "0xaf8"}
    slots = []
    disps = set()
    imms = set()
    riptargets = []
    mnemonics = []
    for insn in insns:
        mnemonics.append((insn.mnemonic, insn.op_str))
        for op in insn.operands:
            if op.type == capstone.x86.X86_OP_MEM:
                if op.mem.base == capstone.x86.X86_REG_RIP:
                    riptargets.append((insn, insn.address + insn.size + op.mem.disp))
                else:
                    d = op.mem.disp
                    if d >= 0:
                        disps.add(d)
                        if "0x%x" % d in slot_candidates and insn.mnemonic in ("call", "mov"):
                            slots.append("0x%x" % d)
            elif op.type == capstone.x86.X86_OP_IMM:
                imms.add("0x%x" % (int(op.imm) & 0xFFFFFFFF))
    checks.ok(sorted(set(slots)) == sorted(spec["slots"]),
              "%s.slots %r != %r" % (label, sorted(set(slots)), spec["slots"]))
    for field in spec["cmd_fields"] + spec["host_fields"] + spec["struct_fields"]:
        checks.ok(int(field, 16) in disps, "%s.field_%s_present" % (label, field))
    for imm in spec["immediates"]:
        checks.ok(imm in imms, "%s.immediate_%s_present" % (label, imm))

    rips = {"0x%x" % tgt for _insn, tgt in riptargets}
    has_gate = "0x1489189c0" in rips
    has_weak = "0x14891bb00" in rips and "0x14891bb08" in rips
    checks.ok(has_gate == spec["gate_global"],
              "%s.gate_global %r != %r" % (label, has_gate, spec["gate_global"]))
    checks.ok(has_weak == spec["weak_globals"],
              "%s.weak_globals %r != %r" % (label, has_weak, spec["weak_globals"]))

    strings = []
    for _insn, tgt in riptargets:
        text = pe.decode_asciiz(tgt)
        if text is not None:
            strings.append((pe.format_va(tgt), text))
    got_strings = sorted(set(strings))
    want_strings = sorted((va, text) for va, text in spec.get("strings", []))
    checks.ok(got_strings == want_strings,
              "%s.strings %r != %r" % (label, got_strings, want_strings))
    for _va, text in spec.get("strings", []):
        checks.ok(len(text.encode("ascii")) == 0xe, label + ".string_len_0xe")
        checks.ok("0xe" in imms, label + ".string_len_imm_0xe")

    contract = spec["return_contract"]
    has_xor_al = any(m == "xor" and s == "al, al" for m, s in mnemonics)
    has_mov_al_1 = any(m == "mov" and s == "al, 1" for m, s in mnemonics)
    if contract == "constant_false":
        checks.ok(has_xor_al, label + ".return.xor_al")
        checks.ok(not has_mov_al_1, label + ".return.no_yield_branch")
    elif contract == "conditional_yield":
        checks.ok(has_xor_al and has_mov_al_1, label + ".return.conditional_yield")
    else:
        checks.ok(False, label + ".return.unknown_contract")

    stores = analyze_ctor(pe, ctor_va, checks, label)
    got_bytes = {}
    for off, raw in stores.items():
        for i, b in enumerate(raw):
            got_bytes[off + i] = b
    want_bytes = {}
    for off_hex, hexbytes in spec["ctor_defaults"].items():
        off = int(off_hex, 16)
        raw = bytes.fromhex(hexbytes)
        for i, b in enumerate(raw):
            want_bytes[off + i] = b
    checks.ok(got_bytes == want_bytes, "%s.ctor_defaults got=%s want=%s" % (
        label,
        "".join("%02x" % got_bytes[k] for k in sorted(got_bytes)),
        "".join("%02x" % want_bytes[k] for k in sorted(want_bytes)),
    ))

    schema_props = []
    for prop in entry.get("schema", {}).get("properties", []):
        if prop.get("offset") is None:
            continue
        schema_props.append({
            "name": prop["name"],
            "type": prop["type"]["kind"],
            "offset": prop["offset"],
            "inherited": bool(prop.get("inherited", False)),
        })
    return {
        "class": cls,
        "short_name": label,
        "family": entry.get("family"),
        "category": entry.get("category"),
        "event_kind": entry.get("event_kind"),
        "decoded_exports": entry.get("decoded_exports", 0),
        "observed_script_count": int((entry.get("observed") or {}).get("script_count", 0)),
        "execute_va": handler["execute_va"],
        "execute_size": cfg_size,
        "p09_execute_size": int(handler["execute_size"]),
        "p09_size_matches_cfg": cfg_size == int(handler["execute_size"]),
        "execute_size_basis": "CFG reachable extent from entry (linear disasm exact; pdata group covers range)",
        "p09_size_basis": handler.get("size_basis"),
        "ctor_va": handler["ctor_va"],
        "vtable": handler.get("vtable"),
        "slot84_va": handler.get("slot84_va"),
        "registration_func_va": handler.get("registration_func_va"),
        "register_native_va": handler.get("register_native_va"),
        "module": handler.get("module"),
        "class_size": handler.get("class_size"),
        "pdata_first_fragment": [pe.format_va(pe.va(pgroup[0][0])),
                                 pe.format_va(pe.va(pgroup[0][1]))] if pgroup else None,
        "pdata_contiguous_group_end": pe.format_va(pe.va(pgroup[1])) if pgroup else None,
        "schema_properties": schema_props,
        "modeled": True,
        "semantics_id": spec["semantics"],
        "summary": spec["summary"],
        "return_contract": contract,
        "direct_calls": calls,
        "virtual_slots": spec["slots"],
        "command_fields": spec["cmd_fields"],
        "host_fields": spec["host_fields"],
        "struct_fields": spec["struct_fields"],
        "immediates": spec["immediates"],
        "global_accesses": {
            "retain_gate_0x1489189c0": has_gate,
            "weak_lookup_0x14891bb00_0x14891bb08": has_weak,
        },
        "strings": [{"va": va, "text": text} for va, text in spec.get("strings", [])],
        "ctor_defaults": [{"offset": off, "hex": hx}
                          for off, hx in sorted(spec["ctor_defaults"].items())],
        "instruction_count": len(insns),
    }


def build_manifest(pe: PeImage, checks: Checks):
    checks.ok(EXE_PATH.exists() and sha256_file(EXE_PATH) == EXE_SHA256, "exe.sha256")
    dossier = json.loads(DOSSIER_PATH.read_text(encoding="utf-8"))
    commands = dossier["commands"]
    bcs = sorted(k for k in commands if k.startswith(PREFIX))
    checks.ok(len(bcs) == 157, "dossier.bcs_total_157")
    checks.ok(len(MODELED) == 9, "modeled_count_9")
    modeled_classes = sorted(PREFIX + name for name in MODELED)
    checks.ok(all(k in commands for k in modeled_classes), "dossier.modeled_names_present")

    handlers = []
    for cls in modeled_classes:
        short = cls[len(PREFIX):]
        record = verify_handler(pe, cls, commands[cls], MODELED[short], checks)
        if record is not None:
            handlers.append(record)
    handlers.sort(key=lambda h: h["class"])

    # Documented schema discrepancies (exe disassembly authoritative).
    discrepancies = [
        {
            "class": "BCS_ChobiCommand_BreakAllGlasses",
            "property": "Scale",
            "p09_schema_offset": "0xb8",
            "exe_offset": "0xc0",
            "exe_type": "float32",
            "evidence": "Execute reads f32 [cmd+0xc0] (0x144d6ce20 body) and ctor 0x144d6cdc0 stores imm32 0x3d75c28f (0.06f) at [rbx+0xc0]. Offsets +0xa8/+0xb0/+0xb8 are the three float64 components of Vector Offset (ctor stores 0.0, 0.0, 20.0 double bits 0x4034000000000000 there). p09 schema mislabels Vector.z/+0xb8 as the float Scale.",
            "confidence": "confirmed (disasm + ctor bytes)",
        },
        {
            "class": "BCS_ChobiCommand_CountUpFamAlcoholMax",
            "property": "ResolvedStepSound",
            "p09_schema_offset": "0xb8",
            "exe_offset": "0xd0",
            "exe_type": "object pointer / weak-ref slot",
            "evidence": "Execute resolves the instanced StepSound struct at cmd+0xa0 and writes the resolved object to [cmd+0xd0] (mov [rdi+0xd0], rsi at 0x144d695b5). The dispatches at [cmd+0xb4], [cmd+0xbc], [cmd+0xc4] are TWeakObjectPtr stores via 0x141502df0 (target, cmd+0xb4/c4/0xbc, &local); [rbx+0xb8] is the ctor zero-store overlapping the weak slots. Preview stores its ResolvedStepSound at cmd+0xb8.",
            "confidence": "confirmed (disasm; ctor zero coverage overlaps)",
        },
    ]
    break_h = next(h for h in handlers if h["short_name"] == "BreakAllGlasses")
    count_h = next(h for h in handlers if h["short_name"] == "CountUpFamAlcoholMax")
    checks.ok("0xc0" in break_h["command_fields"], "discrepancy.breakall_cmd_c0")
    checks.ok("0xd0" in count_h["command_fields"], "discrepancy.countup_cmd_d0")

    manifest = {
        "schema": "p17_agent18_glass_board_handlers/v1",
        "task": "p17",
        "agent": 18,
        "title": "Glass/board BCS_ChobiCommand handlers (9 exact Execute bodies + ctor defaults)",
        "builder": "tools/gameplay/p17_agent18_glass_board_probe.py",
        "source_exe": {
            "path_hint": "C:/dgps4-cache/original/PUKEY_GODDESS_SHOT_TRICK/Binaries/Win64/PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe",
            "sha256": EXE_SHA256,
            "image_base": "0x%x" % pe.image_base,
        },
        "source_dossier": {
            "path": "analysis/gameplay/eventscript_vm_recovered.json",
            "sha256": sha256_file(DOSSIER_PATH),
        },
        "scope": {
            "bcs_chobi_command_total": len(bcs),
            "modeled": len(MODELED),
            "classes": modeled_classes,
            "ctored": len(MODELED),
        },
        "verification": {
            "checks_run": checks.total,
            "failures": len(checks.failures),
        },
        "p09_schema_discrepancies": discrepancies,
        "host_contract": {
            "summary": "Deterministic Host abstraction shared by tools/gameplay/p17_agent18_glass_board_probe.py (PyHost) and tests/event_runtime/test_p17_agent18_glass_board_handlers.cpp (RecordingHost). Every call/virtual dispatch/weak check/load/store is recorded in a canonical ordered trace; Execute direct command writes are recorded in cmd_writes and compared as final full 0x120 cmd_hex.",
            "special_call_returns": SPECIAL_CALL_FIELDS,
            "special_call_notes": {
                "0x144e17910": "call_with_context: at entry writes i32 -1 to cmd+0xd0 and cmd+0xd4 (callee prologue 0x144e17925/0x144e1792e); when preview_ok writes preview_min to cmd+0xd0 and preview_max to cmd+0xd4 and returns 1, else returns 0. The full function may optionally call 0x144e44f10 when scene+0x2a8/max>min fade state is active; that engine-internal path is abstracted by preview_ok and not modeled.",
                "0x144d697b0": "vtable slot 0x2e8 helper invoked through virtual_call_on_command: emits one `vcmd 0x2e8 [h:target, cmd+0xec, cmd+0xf0] -> 0x0` trace line, writes cmd+0xec (i32) = (world!=0 && scene!=0) ? scene_min : -1, and when target!=0 silently loads u32 target+0x12c into cmd+0xf0. Internal vtable 0x170/0x144d49b10 calls and the target load are folded into this helper contract.",
                "0x141502df0": "weak-object assignment helper: call is traced with its cmd+out-slot pointer (b4/bc/c4 for CountUp, c0 for Preview) and local weak source; the engine-internal weak-ref bytes written by the helper are opaque and not modeled byte-wise.",
                "0x14115eda0": "ctor inline 16-byte zero helper (`xor eax,eax; mov [rcx],rax; mov [rcx+8],rax`).",
                "0x1411e5940": "ctor FText empty initializer: opaque shared-text pointer at cmd+0xa0 and flags dword +0xa8=0; modeled as 12 zero bytes at 0xa0 (Execute only passes &cmd+0xa0 to 0x144dc4c20, never dereferences it in the modeled body).",
                "0x144d563d0 / 0x144d69830 / 0x144d71960": "timer arm / tick start helpers; traced as opaque direct calls.",
                "0x144d56750": "root flag accessor; default returns 0 unless call_returns overrides it (e.g. {\"0x144d56750\": 1}).",
            },
            "retain_gate": "byte[0x1489189c0] != 0 read via host.global_retain_gate() (not traced); when gate && object != 0, call 0x14141a2a0(object) is traced.",
            "weak_object_valid": "inline weak-object-array lookup via globals 0x14891bb08/0x14891bb00 (object+0xc entry; flags64>>32 & 0x10200000 == 0 means valid); abstracted by host.weak_object_valid(object) traced as `weak h:0x.. -> true/false`, configured via weak_valid (default true) and weak_invalid (list of object handles forced invalid).",
            "memory_model": "host memory is keyed (object, offset) with raw 8-byte little-endian backing initialized from host.mem entries {object:int, offset:\"0x..\", kind:u8|u32|i32|u64|f64, value}. load_u8/u32/u64/f64 trace `load8/load32/load64/loadf64`; store_u64/store_f64 update backing bytes and trace `store64/storef64`. Unconfigured cells read as zero.",
            "unmodeled": [
                "BreakAllGlasses: stack-local transform/spawn tuple construction ([rbp-0x10..]) is not read by any host call and is not modeled; cmd+0xc0 scale is read and converted to double in the original body but the stack tuple is opaque to the Host contract.",
                "BreakAllGlasses: stack-scope destructor branch at 0x144d6d2d2 is engine-local teardown with no game-state interaction.",
                "Engine-side effects of opaque direct calls (0x144deb190, 0x144dc5aa0, 0x144dc6a40, 0x144dc4c20, 0x144ccbfa0/0x144ccbfe0, 0x142a07040, 0x144c4a4a0, 0x144c466e0, 0x144c43c60, 0x144e204d0, 0x144daafa0, 0x144d563d0, 0x144d69830, 0x144d71960) are represented by their exact call arguments and order."
            ],
            "trace_formats": [
                "call 0x%x [args] -> 0x%x",
                "vcall h:0x%x 0x%x [args] -> 0x%x",
                "vcmd 0x%x [args] -> 0x%x",
                "weak h:0x%x -> true|false",
                "load8 h:0x%x +0x%x -> u8:0x%x",
                "load32 h:0x%x +0x%x -> u32:0x%x",
                "load64 h:0x%x +0x%x -> 0x%x",
                "loadf64 h:0x%x +0x%x -> f64:0x%016x",
                "store64 h:0x%x +0x%x = 0x%x",
                "storef64 h:0x%x +0x%x = f64:0x%016x",
            ],
            "invariants": [
                "CountUpFamAlcoholMax root_flag branch: vcmd 0x2e8 fills cmd+0xf0 from load_u32(target+0x12c); the root_flag branch reloads u32(target+0x12c) without any intervening write, so current == wanted always in the single-threaded model and the 0x144daafa0 re-apply call is unreachable there.",
                "BreakAllGlasses cache compares use cmpneqpd (NaN != anything is true, including NaN != NaN); C++ `!=` and Python `!=` preserve this.",
            ],
        },
        "handlers": handlers,
    }
    return manifest


# ---------------------------------------------------------------------------
# Vector oracle: independent Python mirror of the 9 Execute bodies.
# Canonical trace lines are shared with RecordingHost in
# tests/event_runtime/test_p17_agent18_glass_board_handlers.cpp.
# ---------------------------------------------------------------------------

def va_hex(value: int) -> str:
    return "0x%x" % value


def parse_int(value) -> int:
    if isinstance(value, str):
        return int(value, 16) if value.lower().startswith("0x") else int(value, 10)
    return int(value)


def arg(kind: str, u: int = 0, text: str | None = None):
    return {"k": kind, "u": u, "text": text}


def fmt_arg(a) -> str:
    k = a["k"]
    u = a["u"]
    if k == "Handle":
        return "h:0x%x" % u
    if k == "Command":
        return "cmd"
    if k == "CmdPtr":
        return "cmd+0x%x" % u
    if k == "LocalPtr":
        return "local+0x%x" % u
    if k == "U8":
        return "u8:0x%x" % u
    if k == "U32":
        return "u32:0x%x" % u
    if k == "I32":
        return "i32:%d" % (u - (1 << 32) if u >= (1 << 31) else u)
    if k == "U64":
        return "u64:0x%x" % u
    if k == "F32":
        return "f32:0x%08x" % u
    if k == "FName":
        return "fname:0x%x" % u
    if k == "StringLiteral":
        return 'str:0x%x:"%s"' % (u, a["text"])
    raise ValueError(k)


def fmt_args(args) -> str:
    return "[" + ", ".join(fmt_arg(a) for a in args) + "]"


def f32_bits(value: float) -> int:
    return struct.unpack("<I", struct.pack("<f", value))[0]


def bits_f32(bits: int) -> float:
    return struct.unpack("<f", struct.pack("<I", bits & 0xFFFFFFFF))[0]


F32_0_01 = bits_f32(f32_bits(0.01))
F32_0_1 = bits_f32(f32_bits(0.1))


class CommandBytesPy:
    def __init__(self, fields):
        self.data = bytearray(0x120)
        self.writes = []
        for f in fields or []:
            off = int(f["offset"], 16)
            kind = f["kind"]
            if kind == "u8":
                self.data[off] = int(f["value"]) & 0xFF
            elif kind == "i32":
                self.data[off:off + 4] = struct.pack("<I", int(f["value"]) & 0xFFFFFFFF)
            elif kind == "u64":
                self.data[off:off + 8] = struct.pack("<Q", parse_int(f["value"]) & 0xFFFFFFFFFFFFFFFF)
            elif kind == "f32":
                bits = parse_int(f["bits"])
                self.data[off:off + 4] = struct.pack("<I", bits & 0xFFFFFFFF)
            else:
                raise ValueError(kind)

    def u8(self, off): return self.data[off]
    def u32(self, off): return struct.unpack_from("<I", self.data, off)[0]
    def i32(self, off): return struct.unpack_from("<i", self.data, off)[0]
    def u64(self, off): return struct.unpack_from("<Q", self.data, off)[0]
    def f32bits(self, off): return self.u32(off)
    def f32(self, off): return struct.unpack_from("<f", self.data, off)[0]
    def f64(self, off): return struct.unpack_from("<d", self.data, off)[0]

    def _log(self, off, kind, raw):
        self.writes.append({
            "offset": "0x%x" % off,
            "kind": kind,
            "value": "0x%x" % raw,
        })

    def set_u8(self, off, value):
        raw = int(value) & 0xFF
        self.data[off] = raw
        self._log(off, "u8", raw)

    def set_u32(self, off, value):
        raw = int(value) & 0xFFFFFFFF
        self.data[off:off + 4] = struct.pack("<I", raw)
        self._log(off, "u32", raw)

    def set_i32(self, off, value):
        raw = int(value) & 0xFFFFFFFF
        self.data[off:off + 4] = struct.pack("<I", raw)
        self._log(off, "i32", raw)

    def set_u64(self, off, value):
        raw = int(value) & 0xFFFFFFFFFFFFFFFF
        self.data[off:off + 8] = struct.pack("<Q", raw)
        self._log(off, "u64", raw)

    def set_f64(self, off, value):
        raw = struct.unpack("<Q", struct.pack("<d", value))[0]
        self.data[off:off + 8] = struct.pack("<Q", raw)
        self._log(off, "f64", raw)

    def hex(self):
        return self.data.hex()


class PyHost:
    def __init__(self, cfg):
        self.cfg = cfg
        self.trace = []
        self.mem = {}
        for entry in cfg.get("mem", []) or []:
            obj = int(entry["object"])
            off = parse_int(entry["offset"]) if not isinstance(entry["offset"], str) else int(entry["offset"], 16)
            if not isinstance(entry["offset"], str):
                off = int(entry["offset"])
            buf = bytearray(8)
            kind = entry["kind"]
            val = entry["value"]
            if kind == "u8":
                buf[0] = parse_int(val) & 0xFF
            elif kind == "u32":
                buf[0:4] = struct.pack("<I", parse_int(val) & 0xFFFFFFFF)
            elif kind == "i32":
                buf[0:4] = struct.pack("<I", int(val) & 0xFFFFFFFF)
            elif kind == "u64":
                buf[0:8] = struct.pack("<Q", parse_int(val) & 0xFFFFFFFFFFFFFFFF)
            elif kind == "f64":
                buf[0:8] = struct.pack("<Q", parse_int(val) & 0xFFFFFFFFFFFFFFFF)
            else:
                raise ValueError("unknown mem kind: %r" % kind)
            self.mem[(obj, off)] = buf
        self.call_returns = {}
        for key, val in (cfg.get("call_returns") or {}).items():
            self.call_returns[parse_int(key)] = parse_int(val)

    def _cell_read(self, obj, off):
        buf = self.mem.get((obj, off))
        return bytes(buf) if buf is not None else bytes(8)

    def _cell_write(self, obj, off, data):
        buf = self.mem.get((obj, off))
        if buf is None:
            buf = bytearray(8)
            self.mem[(obj, off)] = buf
        buf[0:len(data)] = data

    def _silent_u32(self, obj, off):
        return struct.unpack_from("<I", self._cell_read(obj, off), 0)[0]

    def call(self, va, args):
        if va in (0x144d56740, 0x144d56d30, 0x144d56ca0, 0x144d56dc0,
                  0x144d56cb0, 0x144d56c10, 0x144e09f50, 0x144c31740,
                  0x142e45f70, 0x144484390, 0x144d37810, 0x14115d520,
                  0x14125cb50, 0x142a07040, 0x144c43c60, 0x141303e40,
                  0x144d49b10, 0x142884850):
            field = SPECIAL_CALL_FIELDS[va_hex(va)]
            res = parse_int(self.cfg[field])
            if field == "effect_duration_bits":
                res &= 0xFFFFFFFF
            elif field in ("root", "save", "ui_1e0", "ui_1e8", "placed_by1",
                           "placed_by2", "glass", "instance_owner",
                           "sound_owner", "effect", "world", "scene",
                           "snapshot", "cache_alloc", "transformed",
                           "spawned", "fname_buf", "ctx_actor"):
                res &= 0xFFFFFFFFFFFFFFFF
        elif va in self.call_returns:
            res = self.call_returns[va]
        else:
            res = 0
        self.trace.append("call 0x%x %s -> 0x%x" % (va, fmt_args(args), res))
        return res

    def call_with_context(self, va, args, cmd):
        if va != 0x144e17910:
            return self.call(va, args)
        cmd.set_i32(0xD0, -1)
        cmd.set_i32(0xD4, -1)
        if self.cfg["preview_ok"]:
            cmd.set_i32(0xD0, int(self.cfg["preview_min"]))
            cmd.set_i32(0xD4, int(self.cfg["preview_max"]))
            res = 1
        else:
            res = 0
        self.trace.append("call 0x%x %s -> 0x%x" % (va, fmt_args(args), res))
        return res

    def vcall(self, obj, slot, args):
        res = 1 if (slot == 0x3C8 and self.cfg["inner_ok"]) else 0
        self.trace.append("vcall h:0x%x 0x%x %s -> 0x%x" % (obj, slot, fmt_args(args), res))
        return res

    def vcmd(self, cmd, slot, args):
        if slot == 0x170:
            res = parse_int(self.cfg["world"]) & 0xFFFFFFFFFFFFFFFF
            self.trace.append("vcmd 0x%x %s -> 0x%x" % (slot, fmt_args(args), res))
            return res
        if slot == 0x2E8:
            if parse_int(self.cfg["world"]) != 0 and parse_int(self.cfg["scene"]) != 0:
                ec = int(self.cfg["scene_min"])
            else:
                ec = -1
            cmd.set_i32(0xEC, ec)
            target = args[0]["u"] if args and args[0]["k"] == "Handle" else 0
            if target != 0:
                cmd.set_u32(0xF0, self._silent_u32(target, 0x12C))
            self.trace.append("vcmd 0x%x %s -> 0x0" % (slot, fmt_args(args)))
            return 0
        self.trace.append("vcmd 0x%x %s -> 0x0" % (slot, fmt_args(args)))
        return 0

    def weak_object_valid(self, obj):
        invalid = {parse_int(x) for x in self.cfg.get("weak_invalid", [])}
        res = bool(self.cfg["weak_valid"]) and obj not in invalid
        self.trace.append("weak h:0x%x -> %s" % (obj, "true" if res else "false"))
        return res

    def gate(self):
        return bool(self.cfg["gate"])

    def load_u8(self, obj, off):
        val = self._cell_read(obj, off)[0]
        self.trace.append("load8 h:0x%x +0x%x -> u8:0x%x" % (obj, off, val))
        return val

    def load_u32(self, obj, off):
        val = struct.unpack_from("<I", self._cell_read(obj, off), 0)[0]
        self.trace.append("load32 h:0x%x +0x%x -> u32:0x%x" % (obj, off, val))
        return val

    def load_u64(self, obj, off):
        val = struct.unpack_from("<Q", self._cell_read(obj, off), 0)[0]
        self.trace.append("load64 h:0x%x +0x%x -> 0x%x" % (obj, off, val))
        return val

    def load_f64(self, obj, off):
        raw = self._cell_read(obj, off)
        bits = struct.unpack_from("<Q", raw, 0)[0]
        val = struct.unpack_from("<d", raw, 0)[0]
        self.trace.append("loadf64 h:0x%x +0x%x -> f64:0x%016x" % (obj, off, bits))
        return val

    def store_u64(self, obj, off, value):
        raw = int(value) & 0xFFFFFFFFFFFFFFFF
        self._cell_write(obj, off, struct.pack("<Q", raw))
        self.trace.append("store64 h:0x%x +0x%x = 0x%x" % (obj, off, raw))

    def store_f64(self, obj, off, value):
        raw = struct.pack("<d", value)
        bits = struct.unpack("<Q", raw)[0]
        self._cell_write(obj, off, raw)
        self.trace.append("storef64 h:0x%x +0x%x = f64:0x%016x" % (obj, off, bits))


def s32(value: int) -> int:
    value &= 0xFFFFFFFF
    return value - (1 << 32) if value >= (1 << 31) else value


def gate_retain(host: PyHost, obj: int):
    if host.gate() and obj != 0:
        host.call(0x14141a2a0, [arg("Handle", obj)])


def resolve_instanced_effect(host: PyHost, cmd: CommandBytesPy, offset: int) -> int:
    if cmd.u64(offset + 8) == 0 or cmd.u64(offset) == 0:
        return 0
    g = host.call(0x142e45f70, [arg("U32", 0)])
    effect = host.call(0x144484390, [arg("CmdPtr", offset), arg("Command"), arg("Handle", g)])
    if effect == 0:
        return 0
    g2 = host.call(0x142e45f70, [arg("U32", 0)])
    owner = host.load_u64(effect, 0x10)
    index = s32(host.load_u32(g2, 0x38))
    limit = s32(host.load_u32(owner, 0x38))
    if index > limit:
        return 0
    array = host.load_u64(owner, 0x30)
    entry = host.load_u64(array, (index & 0xFFFFFFFF) * 8)
    if entry != g2 + 0x30:
        return 0
    return effect


def py_simulate(short: str, cmd: CommandBytesPy, cfg):
    host = PyHost(cfg)
    yield_ = False

    if short == "AddGlass":
        root = host.call(0x144d56740, [arg("Command")])
        if root == 0:
            return {"yield": False, "trace": host.trace,
                    "cmd_writes": cmd.writes, "cmd_hex": cmd.hex()}
        save = host.call(0x144d56d30, [arg("Handle", root)])
        ui = host.call(0x144d56ca0, [arg("Handle", root)])
        if save == 0 or ui == 0:
            return {"yield": False, "trace": host.trace,
                    "cmd_writes": cmd.writes, "cmd_hex": cmd.hex()}
        glass = host.call(0x144e09f50, [arg("Handle", save), arg("I32", cmd.i32(0x98) & 0xFFFFFFFF)])
        if glass == 0:
            return {"yield": False, "trace": host.trace,
                    "cmd_writes": cmd.writes, "cmd_hex": cmd.hex()}
        selector = cmd.u8(0x9C)
        placed = 0
        if ((selector - 1) & 0xFF) == 0:
            placed = host.call(0x144d56cb0, [arg("Handle", root)])
        elif ((selector - 1) & 0xFF) == 1:
            placed = host.call(0x144d56c10, [arg("Handle", root)])
        if selector != 0 and placed == 0:
            return {"yield": False, "trace": host.trace,
                    "cmd_writes": cmd.writes, "cmd_hex": cmd.hex()}
        host.call(0x144deb190, [arg("Handle", ui), arg("Handle", glass), arg("Handle", placed)])

    elif short == "ArrangeGlassesSymmetric":
        root = host.call(0x144d56740, [arg("Command")])
        if root == 0:
            return {"yield": False, "trace": host.trace,
                    "cmd_writes": cmd.writes, "cmd_hex": cmd.hex()}
        ui = host.call(0x144d56ca0, [arg("Handle", root)])
        if ui == 0:
            return {"yield": False, "trace": host.trace,
                    "cmd_writes": cmd.writes, "cmd_hex": cmd.hex()}
        board = host.load_u64(ui, 0x1E8)
        if board == 0:
            return {"yield": False, "trace": host.trace,
                    "cmd_writes": cmd.writes, "cmd_hex": cmd.hex()}
        gate_retain(host, board)
        if not host.weak_object_valid(board):
            return {"yield": False, "trace": host.trace,
                    "cmd_writes": cmd.writes, "cmd_hex": cmd.hex()}
        bits = cmd.f32bits(0x98)
        host.call(0x144dc5aa0, [arg("Handle", board), arg("F32", bits)])

    elif short == "BreakAllGlasses":
        root = host.call(0x144d56740, [arg("Command")])
        if root == 0:
            host.vcmd(cmd, 0x170, [])
            return {"yield": False, "trace": host.trace,
                    "cmd_writes": cmd.writes, "cmd_hex": cmd.hex()}
        ui = host.call(0x144d56ca0, [arg("Handle", root)])
        if ui == 0:
            host.vcmd(cmd, 0x170, [])
            return {"yield": False, "trace": host.trace,
                    "cmd_writes": cmd.writes, "cmd_hex": cmd.hex()}
        board = host.load_u64(ui, 0x1E8)
        gate_retain(host, board)
        world = host.vcmd(cmd, 0x170, [])
        if board == 0:
            return {"yield": False, "trace": host.trace,
                    "cmd_writes": cmd.writes, "cmd_hex": cmd.hex()}
        if not host.weak_object_valid(board):
            return {"yield": False, "trace": host.trace,
                    "cmd_writes": cmd.writes, "cmd_hex": cmd.hex()}
        if world == 0:
            return {"yield": False, "trace": host.trace,
                    "cmd_writes": cmd.writes, "cmd_hex": cmd.hex()}
        g = host.call(0x144c31740, [arg("U32", 0)])
        effect = host.call(0x144484390, [arg("CmdPtr", 0x98), arg("Command"), arg("Handle", g)])
        if effect == 0:
            return {"yield": False, "trace": host.trace,
                    "cmd_writes": cmd.writes, "cmd_hex": cmd.hex()}
        g2 = host.call(0x144c31740, [arg("U32", 0)])
        owner = host.load_u64(effect, 0x10)
        index = s32(host.load_u32(g2, 0x38))
        limit = s32(host.load_u32(owner, 0x38))
        if index > limit:
            return {"yield": False, "trace": host.trace,
                    "cmd_writes": cmd.writes, "cmd_hex": cmd.hex()}
        owner_array = host.load_u64(owner, 0x30)
        if host.load_u64(owner_array, (index & 0xFFFFFFFF) * 8) != g2 + 0x30:
            return {"yield": False, "trace": host.trace,
                    "cmd_writes": cmd.writes, "cmd_hex": cmd.hex()}
        count = host.load_u32(board, 0x318)
        data = host.load_u64(board, 0x310)
        snapshot = 0
        if count != 0:
            snapshot = host.call(0x14115d520, [
                arg("U32", 8), arg("U32", 8), arg("U32", count), arg("U32", 0),
                arg("LocalPtr", 0x50), arg("U32", count), arg("LocalPtr", 0x5C)])
            host.call(0x144af5a90, [arg("Handle", snapshot), arg("Handle", data), arg("U32", count)])
        _scale = float(cmd.f32(0xC0))
        offset_x = cmd.f64(0xA8)
        offset_y = cmd.f64(0xB0)
        offset_z = cmd.f64(0xB8)
        for i in range(count):
            glass = host.load_u64(snapshot, i * 8)
            if glass == 0:
                continue
            if not host.weak_object_valid(glass):
                continue
            comp = host.load_u64(glass, 0x1B8)
            if comp != 0:
                _px = host.load_f64(comp, 0x210) + offset_x
                _py = host.load_f64(comp, 0x218) + offset_y
                _pz = host.load_f64(comp, 0x220) + offset_z
                lo0 = host.load_f64(comp, 0x1F0)
                lo1 = host.load_f64(comp, 0x1F8)
                cache = host.load_u64(comp, 0x1D8)
                hi0 = host.load_f64(comp, 0x200)
                hi1 = host.load_f64(comp, 0x208)
                if cache == 0:
                    new_cache = host.call(0x144d37810, [arg("U32", 0x40)])
                    cache = new_cache
                    if new_cache != 0:
                        host.store_f64(new_cache, 0x00, 0.0)
                        host.store_f64(new_cache, 0x08, 0.0)
                        host.store_f64(new_cache, 0x10, 0.0)
                        host.store_f64(new_cache, 0x18, 1.0)
                        host.store_f64(new_cache, 0x20, 0.0)
                        host.store_f64(new_cache, 0x28, 0.0)
                        host.store_f64(new_cache, 0x30, 0.0)
                    host.store_u64(comp, 0x1D8, new_cache)
                    host.call(0x144d37880, [arg("Handle", 0), arg("U32", 0x40)])
                    host.call(0x144d37880, [arg("Handle", 0), arg("U32", 0x40)])
                    cache = host.load_u64(comp, 0x1D8)
                c0 = host.load_f64(cache, 0x00)
                c1 = host.load_f64(cache, 0x08)
                c2 = host.load_f64(cache, 0x10)
                c3 = host.load_f64(cache, 0x18)
                if c2 != hi0 or c3 != hi1 or c0 != lo0 or c1 != lo1:
                    host.store_f64(cache, 0x00, lo0)
                    host.store_f64(cache, 0x08, lo1)
                    host.store_f64(cache, 0x10, hi0)
                    host.store_f64(cache, 0x18, hi1)
                    transformed = host.call(0x14125cb50, [arg("LocalPtr", 0x60), arg("LocalPtr", 0x48)])
                    v0 = host.load_f64(transformed, 0x00)
                    v1 = host.load_f64(transformed, 0x08)
                    v2 = host.load_f64(transformed, 0x10)
                    host.store_f64(cache, 0x20, v0)
                    host.store_f64(cache, 0x28, v1)
                    host.store_f64(cache, 0x30, v2)
                _rx = host.load_f64(cache, 0x20)
                _ry = host.load_f64(cache, 0x28)
                _rz = host.load_f64(cache, 0x30)
            host.call(0x14125b5d0, [arg("LocalPtr", 0x1B0), arg("LocalPtr", 0x60)])
            host.call(0x142f9dd30, [arg("LocalPtr", 0x240)])
            spawn_ctx = host.call(0x144c332d0, [arg("U32", 0)])
            spawned = host.call(0x142a07040, [arg("Handle", world), arg("Handle", spawn_ctx),
                                               arg("LocalPtr", 0x1E0), arg("LocalPtr", 0x240)])
            if spawned != 0:
                actor = host.load_u64(spawned, 0x2A8)
                host.vcall(actor, 0xAF8, [arg("Handle", effect)])
                host.call(0x144c4a4a0, [arg("Handle", actor), arg("U32", 0)])
                host.call(0x144c466e0, [arg("Handle", actor)])
                duration_bits = host.call(0x144c43c60, [arg("Handle", effect)]) & 0xFFFFFFFF
                duration = bits_f32(duration_bits)
                floored = duration if duration > F32_0_01 else F32_0_01
                spawn_seconds = bits_f32(f32_bits(floored + F32_0_1))
                host.vcall(spawned, 0x3E0, [arg("F32", f32_bits(spawn_seconds))])
            host.call(0x144dc6a40, [arg("Handle", board), arg("Handle", glass)])
        if snapshot != 0:
            host.call(0x1411c4430, [arg("Handle", snapshot)])

    elif short == "CountUpFamAlcoholMax":
        cmd.set_u64(0xE0, 0)
        cmd.set_u32(0xE8, 0)
        step_sound = resolve_instanced_effect(host, cmd, 0xA0)
        gate_retain(host, step_sound)
        cmd.set_u64(0xD0, step_sound)
        target = 0
        ctx = host.vcmd(cmd, 0x170, [])
        if ctx != 0:
            scene = host.call(0x144d49b10, [arg("Handle", ctx)])
            if scene != 0:
                holder = host.load_u64(scene, 0xB8)
                if holder != 0:
                    gate = host.gate()
                    target = host.load_u64(holder, 0x340)
                    if gate and target != 0:
                        host.call(0x14141a2a0, [arg("Handle", target)])
        cmd.set_u64(0xEC, 0xFFFFFFFFFFFFFFFF)
        host.vcmd(cmd, 0x2E8, [arg("Handle", target), arg("CmdPtr", 0xEC), arg("CmdPtr", 0xF0)])
        if target == 0:
            return {"yield": False, "trace": host.trace,
                    "cmd_writes": cmd.writes, "cmd_hex": cmd.hex()}
        min_count = cmd.i32(0xEC)
        if min_count == -1:
            return {"yield": False, "trace": host.trace,
                    "cmd_writes": cmd.writes, "cmd_hex": cmd.hex()}
        if min_count >= cmd.i32(0xF0):
            return {"yield": False, "trace": host.trace,
                    "cmd_writes": cmd.writes, "cmd_hex": cmd.hex()}
        gate_retain(host, target)
        host.call(0x141502df0, [arg("CmdPtr", 0xB4), arg("LocalPtr", 0x40)])
        gate_retain(host, step_sound)
        host.call(0x141502df0, [arg("CmdPtr", 0xC4), arg("LocalPtr", 0x40)])
        actor = host.call(0x142884850, [arg("Command"), arg("U32", 0)])
        gate_retain(host, actor)
        host.call(0x141502df0, [arg("CmdPtr", 0xBC), arg("LocalPtr", 0x40)])
        if host.call(0x144d56750, [arg("Command")]) & 0xFF:
            wanted = cmd.i32(0xF0)
            current = s32(host.load_u32(target, 0x12C))
            if current != wanted:
                host.call(0x144daafa0, [arg("Handle", target), arg("I32", wanted & 0xFFFFFFFF)])
            return {"yield": False, "trace": host.trace,
                    "cmd_writes": cmd.writes, "cmd_hex": cmd.hex()}
        host.call(0x144daafa0, [arg("Handle", target), arg("I32", min_count & 0xFFFFFFFF)])
        cmd.set_u32(0xF4, cmd.u32(0xEC))
        tick = host.load_u64(ctx, 0x868)
        cmd.set_u64(0xF8, tick)
        cmd.set_u64(0x100, 0xBFF0000000000000)
        host.call(0x144d563d0, [arg("Command")])
        host.call(0x144d69830, [arg("Command")])
        yield_ = True

    elif short == "RemoveAllGlasses":
        root = host.call(0x144d56740, [arg("Command")])
        if root == 0:
            return {"yield": False, "trace": host.trace,
                    "cmd_writes": cmd.writes, "cmd_hex": cmd.hex()}
        ui = host.call(0x144d56ca0, [arg("Handle", root)])
        if ui == 0:
            return {"yield": False, "trace": host.trace,
                    "cmd_writes": cmd.writes, "cmd_hex": cmd.hex()}
        gate = host.gate()
        board = host.load_u64(ui, 0x1E8)
        if gate:
            if board == 0:
                return {"yield": False, "trace": host.trace,
                        "cmd_writes": cmd.writes, "cmd_hex": cmd.hex()}
            host.call(0x14141a2a0, [arg("Handle", board)])
        if board == 0:
            return {"yield": False, "trace": host.trace,
                    "cmd_writes": cmd.writes, "cmd_hex": cmd.hex()}
        if not host.weak_object_valid(board):
            return {"yield": False, "trace": host.trace,
                    "cmd_writes": cmd.writes, "cmd_hex": cmd.hex()}
        data = host.load_u64(board, 0x310)
        count = host.load_u32(board, 0x318)
        snapshot = 0
        if count != 0:
            snapshot = host.call(0x14115d520, [
                arg("U32", 8), arg("U32", 8), arg("U32", count), arg("U32", 0),
                arg("LocalPtr", 0x40), arg("U32", count), arg("LocalPtr", 0x4C)])
            host.call(0x144af5a90, [arg("Handle", snapshot), arg("Handle", data), arg("U32", count)])
        for i in range(count):
            glass = host.load_u64(snapshot, i * 8)
            if glass == 0:
                continue
            if not host.weak_object_valid(glass):
                continue
            host.call(0x144dc6a40, [arg("Handle", board), arg("Handle", glass)])
        if snapshot != 0:
            host.call(0x1411c4430, [arg("Handle", snapshot)])

    elif short == "SetGlassLabel":
        root = host.call(0x144d56740, [arg("Command")])
        if root == 0:
            return {"yield": False, "trace": host.trace,
                    "cmd_writes": cmd.writes, "cmd_hex": cmd.hex()}
        ui = host.call(0x144d56ca0, [arg("Handle", root)])
        if ui == 0:
            return {"yield": False, "trace": host.trace,
                    "cmd_writes": cmd.writes, "cmd_hex": cmd.hex()}
        board = host.load_u64(ui, 0x1E8)
        if board == 0:
            return {"yield": False, "trace": host.trace,
                    "cmd_writes": cmd.writes, "cmd_hex": cmd.hex()}
        gate_retain(host, board)
        if not host.weak_object_valid(board):
            return {"yield": False, "trace": host.trace,
                    "cmd_writes": cmd.writes, "cmd_hex": cmd.hex()}
        count = s32(host.load_u32(board, 0x318))
        data = host.load_u64(board, 0x310)
        for i in range(count):
            glass = host.load_u64(data, (i & 0xFFFFFFFF) * 8)
            if glass == 0:
                continue
            if not host.weak_object_valid(glass):
                continue
            label = host.load_u64(glass, 0x2E0)
            if label == 0:
                continue
            if host.load_u32(label, 0x34) == cmd.u32(0x98):
                host.call(0x144dc4c20, [arg("Handle", glass), arg("CmdPtr", 0xA0)])

    elif short in ("HideBoard", "ShowBoard"):
        root = host.call(0x144d56740, [arg("Command")])
        if root == 0:
            return {"yield": False, "trace": host.trace,
                    "cmd_writes": cmd.writes, "cmd_hex": cmd.hex()}
        ui = host.call(0x144d56ca0, [arg("Handle", root)])
        if ui == 0:
            return {"yield": False, "trace": host.trace,
                    "cmd_writes": cmd.writes, "cmd_hex": cmd.hex()}
        comp = host.load_u64(ui, 0x2A8)
        if comp == 0:
            return {"yield": False, "trace": host.trace,
                    "cmd_writes": cmd.writes, "cmd_hex": cmd.hex()}
        inner = host.load_u64(comp, 0x10)
        if short == "HideBoard":
            sva, text, effect_va = 0x1478445C0, "ChobiHideBoard", 0x144ccbfa0
        else:
            sva, text, effect_va = 0x1478447E0, "ChobiShowBoard", 0x144ccbfe0
        fname_buf = host.call(0x141303e40, [
            arg("LocalPtr", 0x38), arg("U32", 0xE),
            arg("StringLiteral", sva, text), arg("U32", 1)])
        fname = host.load_u64(fname_buf, 0)
        if not (host.vcall(inner, 0x3C8, [arg("FName", fname)]) & 0xFF):
            return {"yield": False, "trace": host.trace,
                    "cmd_writes": cmd.writes, "cmd_hex": cmd.hex()}
        bits = cmd.f32bits(0x98)
        host.call(effect_va, [arg("Handle", comp), arg("F32", bits)])

    elif short == "ShowBoardPlayerAlcoholMaxPreview":
        root = host.call(0x144d56740, [arg("Command")])
        if root == 0:
            host.vcmd(cmd, 0x170, [])
            return {"yield": False, "trace": host.trace,
                    "cmd_writes": cmd.writes, "cmd_hex": cmd.hex()}
        ui = host.call(0x144d56dc0, [arg("Handle", root)])
        ctx = host.vcmd(cmd, 0x170, [])
        if ui == 0 or ctx == 0:
            return {"yield": False, "trace": host.trace,
                    "cmd_writes": cmd.writes, "cmd_hex": cmd.hex()}
        if not (host.call_with_context(0x144e17910, [
                arg("Handle", ui), arg("CmdPtr", 0xD0), arg("CmdPtr", 0xD4)], cmd) & 0xFF):
            return {"yield": False, "trace": host.trace,
                    "cmd_writes": cmd.writes, "cmd_hex": cmd.hex()}
        if cmd.i32(0xD0) >= cmd.i32(0xD4):
            return {"yield": False, "trace": host.trace,
                    "cmd_writes": cmd.writes, "cmd_hex": cmd.hex()}
        if host.call(0x144d56750, [arg("Command")]) & 0xFF:
            host.call(0x144e204d0, [arg("Handle", ui), arg("I32", cmd.i32(0xD4) & 0xFFFFFFFF)])
            return {"yield": False, "trace": host.trace,
                    "cmd_writes": cmd.writes, "cmd_hex": cmd.hex()}
        duration = cmd.f32(0x98)
        if 0.0 >= duration:
            host.call(0x144e204d0, [arg("Handle", ui), arg("I32", cmd.i32(0xD4) & 0xFFFFFFFF)])
            return {"yield": False, "trace": host.trace,
                    "cmd_writes": cmd.writes, "cmd_hex": cmd.hex()}
        step_sound = resolve_instanced_effect(host, cmd, 0xA0)
        gate_retain(host, step_sound)
        cmd.set_u64(0xB8, step_sound)
        if host.gate():
            host.call(0x14141a2a0, [arg("Handle", ctx)])
        host.call(0x141502df0, [arg("CmdPtr", 0xC0), arg("LocalPtr", 0x50)])
        cmd.set_u32(0xD8, cmd.u32(0xD0))
        cmd.set_u64(0xDC, 0)
        tick = host.load_u64(ctx, 0x858)
        cmd.set_u64(0xE8, tick)
        host.call(0x144d563d0, [arg("Command")])
        host.call(0x144d71960, [arg("Command")])
        yield_ = True

    else:
        raise ValueError("no oracle for " + short)

    return {"yield": yield_, "trace": host.trace,
            "cmd_writes": cmd.writes, "cmd_hex": cmd.hex()}


def F(off, kind, value=None, bits=None):
    entry = {"offset": off, "kind": kind}
    if kind == "f32":
        entry["bits"] = bits
    else:
        entry["value"] = value
    return entry


def M(obj, off, kind, value):
    return {"object": obj, "offset": off, "kind": kind, "value": value}


def H(value: int) -> str:
    return "0x%x" % value


# Shared vector handle constants.
V_UI_1E0 = 3
V_UI_1E8 = 4
V_GLASS = 7
V_INST = 8
V_SOUND = 9
V_EFFECT = 10
V_WORLD = 11
V_SCENE = 12
V_SNAP = 13
V_SPAWNED = 16
V_FNAME_BUF = 17
V_BOARD = 30
V_DATA = 31
V_COMP = 40
V_CACHE = 41
V_OWNER = 20
V_ARRAY_21 = 21
V_HOLDER = 60
V_TARGET = 61


def arrange_mem(board=V_BOARD):
    return [M(V_UI_1E0, "0x1e8", "u64", H(board))]


def break_mem(count=1, index=2, limit=4, snap=None, extra=None,
              board=V_BOARD, data=V_DATA, owner=V_OWNER, array=V_ARRAY_21,
              actor=True):
    mem = [
        M(V_UI_1E0, "0x1e8", "u64", H(board)),
        M(V_INST, "0x38", "u32", index),
        M(V_EFFECT, "0x10", "u64", H(owner)),
        M(owner, "0x38", "u32", limit),
        M(owner, "0x30", "u64", H(array)),
        M(array, H(index * 8), "u64", H(V_INST + 0x30)),
        M(board, "0x318", "u32", count),
        M(board, "0x310", "u64", H(data)),
    ]
    if snap is not None:
        for i, g in enumerate(snap):
            mem.append(M(V_SNAP, H(i * 8), "u64", H(g)))
    if actor:
        mem.append(M(V_SPAWNED, "0x2a8", "u64", H(22)))
    if extra:
        mem.extend(extra)
    return mem


def break_comp_mem(cache=None, lo0="0x3fd0000000000000",
                   lo1="0xbfe0000000000000",
                   hi0="0x3fe8000000000000", hi1="0x3ff0000000000000",
                   transformed=True):
    mem = [
        M(V_GLASS, "0x1b8", "u64", H(V_COMP)),
        M(V_COMP, "0x210", "f64", "0x3ff8000000000000"),  # 1.5
        M(V_COMP, "0x218", "f64", "0xc000000000000000"),  # -2.0
        M(V_COMP, "0x220", "f64", "0x400a000000000000"),  # 3.25
        M(V_COMP, "0x1f0", "f64", lo0),
        M(V_COMP, "0x1f8", "f64", lo1),
        M(V_COMP, "0x200", "f64", hi0),
        M(V_COMP, "0x208", "f64", hi1),
    ]
    if cache is not None:
        mem.append(M(V_COMP, "0x1d8", "u64", H(cache)))
    if transformed:
        mem += [
            M(15, "0x0", "f64", "0x3fe0000000000000"),   # 0.5
            M(15, "0x8", "f64", "0xbfd0000000000000"),   # -0.25
            M(15, "0x10", "f64", "0x4000000000000000"),  # 2.0
        ]
    return mem


def remove_mem(count=0, snap=None, board=True, extra=None):
    mem = []
    if board:
        mem += [
            M(V_UI_1E0, "0x1e8", "u64", H(V_BOARD)),
            M(V_BOARD, "0x310", "u64", H(V_DATA)),
            M(V_BOARD, "0x318", "u32", count),
        ]
    if snap is not None:
        for i, g in enumerate(snap):
            mem.append(M(V_SNAP, H(i * 8), "u64", H(g)))
    if extra:
        mem.extend(extra)
    return mem


def label_board_mem(count, data_entries=None, extra=None):
    mem = [
        M(V_UI_1E0, "0x1e8", "u64", H(V_BOARD)),
        M(V_BOARD, "0x318", "u32", count),
        M(V_BOARD, "0x310", "u64", H(V_DATA)),
    ]
    if data_entries:
        mem.extend(data_entries)
    if extra:
        mem.extend(extra)
    return mem


def board_view_mem(comp=24, inner=25, fname="0x1234", include_inner=True):
    mem = [
        M(V_UI_1E0, "0x2a8", "u64", H(comp)),
        M(V_FNAME_BUF, "0x0", "u64", fname),
    ]
    if include_inner:
        mem.append(M(comp, "0x10", "u64", H(inner)))
    return mem


def effect_validation_mem(index=1, limit=3, entry=None, array=V_ARRAY_21,
                          owner=V_OWNER, sound=V_SOUND, effect=V_EFFECT):
    if entry is None:
        entry = H(sound + 0x30)
    return [
        M(sound, "0x38", "u32", index),
        M(effect, "0x10", "u64", H(owner)),
        M(owner, "0x38", "u32", limit),
        M(owner, "0x30", "u64", H(array)),
        M(array, H(index * 8), "u64", entry),
    ]


def countup_mem(step=False, holder=True, target=True, target_count=10,
                tick="0x123456789abcdef0", step_kwargs=None, extra=None):
    mem = []
    if holder:
        mem.append(M(V_SCENE, "0xb8", "u64", H(V_HOLDER)))
    if holder and target:
        mem.append(M(V_HOLDER, "0x340", "u64", H(V_TARGET)))
        mem.append(M(V_TARGET, "0x12c", "u32", target_count))
    mem.append(M(V_WORLD, "0x868", "u64", tick))
    if step:
        mem.extend(effect_validation_mem(**(step_kwargs or {})))
    if extra:
        mem.extend(extra)
    return mem


def preview_mem(step=False, tick="0x1122334455667788", step_kwargs=None,
                extra=None):
    mem = [M(V_WORLD, "0x858", "u64", tick)]
    if step:
        mem.extend(effect_validation_mem(**(step_kwargs or {})))
    if extra:
        mem.extend(extra)
    return mem


def build_vectors():
    vectors = []

    def add(handler, vid, fields=None, mem=None, call_returns=None, **overrides):
        cfg = dict(HOST_DEFAULTS)
        cfg.update(overrides)
        cfg["mem"] = list(mem or [])
        cfg["call_returns"] = dict(call_returns or {})
        cls = PREFIX + handler
        cmd = CommandBytesPy(fields or [])
        expect = py_simulate(handler, cmd, cfg)
        vectors.append({
            "id": "%s__%s" % (handler, vid),
            "handler": handler,
            "class": cls,
            "cmd_fields": fields or [],
            "host": cfg,
            "expect": expect,
        })

    # ------------------------------------------------------------------
    # AddGlass (0x144d6cc20)
    # ------------------------------------------------------------------
    add("AddGlass", "root_null", root=0)
    add("AddGlass", "save_null", save=0)
    add("AddGlass", "ui_null", ui_1e0=0)
    add("AddGlass", "glass_null",
        [F("0x98", "i32", 10), F("0x9c", "u8", 0)], glass=0)
    add("AddGlass", "selector_0",
        [F("0x98", "i32", 10), F("0x9c", "u8", 0)])
    add("AddGlass", "selector_1_placed2",
        [F("0x98", "i32", 10), F("0x9c", "u8", 1)])
    add("AddGlass", "selector_1_placed_null",
        [F("0x98", "i32", 10), F("0x9c", "u8", 1)], placed_by1=0)
    add("AddGlass", "selector_2_placed2",
        [F("0x98", "i32", -3), F("0x9c", "u8", 2)])
    add("AddGlass", "selector_2_placed_null",
        [F("0x98", "i32", -3), F("0x9c", "u8", 2)], placed_by2=0)
    add("AddGlass", "unknown_selector_3",
        [F("0x98", "i32", 10), F("0x9c", "u8", 3)])
    add("AddGlass", "unknown_selector_255",
        [F("0x98", "i32", 10), F("0x9c", "u8", 255)])

    # ------------------------------------------------------------------
    # ArrangeGlassesSymmetric (0x144d6cd10)
    # ------------------------------------------------------------------
    add("ArrangeGlassesSymmetric", "ok_default",
        [F("0x98", "f32", bits="0x40000000")], mem=arrange_mem())
    add("ArrangeGlassesSymmetric", "ok_gate_false_custom_spacing",
        [F("0x98", "f32", bits="0x41200000")], mem=arrange_mem(), gate=False)
    add("ArrangeGlassesSymmetric", "root_null",
        [F("0x98", "f32", bits="0x40000000")], mem=arrange_mem(), root=0)
    add("ArrangeGlassesSymmetric", "ui_null",
        [F("0x98", "f32", bits="0x40000000")], mem=arrange_mem(), ui_1e0=0)
    add("ArrangeGlassesSymmetric", "board_null",
        [F("0x98", "f32", bits="0x40000000")])
    add("ArrangeGlassesSymmetric", "weak_invalid_gate_true",
        [F("0x98", "f32", bits="0x40000000")], mem=arrange_mem(),
        weak_invalid=[V_BOARD])
    add("ArrangeGlassesSymmetric", "weak_invalid_gate_false",
        [F("0x98", "f32", bits="0x40000000")], mem=arrange_mem(),
        gate=False, weak_invalid=[V_BOARD])

    # ------------------------------------------------------------------
    # BreakAllGlasses (0x144d6ce20)
    # ------------------------------------------------------------------
    add("BreakAllGlasses", "root_null", root=0)
    add("BreakAllGlasses", "ui_null", ui_1e0=0)
    add("BreakAllGlasses", "board_null")
    add("BreakAllGlasses", "world_null",
        mem=break_mem(count=1, snap=[V_GLASS]), world=0)
    add("BreakAllGlasses", "weak_invalid_board",
        mem=break_mem(count=1, snap=[V_GLASS]), weak_invalid=[V_BOARD])
    add("BreakAllGlasses", "effect_null",
        mem=break_mem(count=1, snap=[V_GLASS]), effect=0)
    add("BreakAllGlasses", "validation_index_gt_limit",
        mem=break_mem(count=1, snap=[V_GLASS], index=2, limit=1))
    add("BreakAllGlasses", "validation_array_mismatch",
        mem=break_mem(count=1, snap=[V_GLASS], extra=[
            M(V_ARRAY_21, "0x10", "u64", "0xdead")]))
    add("BreakAllGlasses", "count_zero",
        mem=break_mem(count=0, snap=None))
    add("BreakAllGlasses", "glass_comp_null_spawned",
        mem=break_mem(count=1, snap=[V_GLASS]))
    add("BreakAllGlasses", "glass_comp_cache_null",
        [F("0xa8", "u64", "0x4024000000000000"),
         F("0xb0", "u64", "0x4034000000000000"),
         F("0xb8", "u64", "0x403e000000000000"),
         F("0xc0", "f32", bits="0x3d75c28f")],
        mem=break_mem(count=1, snap=[V_GLASS], extra=break_comp_mem()))
    add("BreakAllGlasses", "glass_comp_cache_match",
        [F("0xa8", "u64", "0x4024000000000000"),
         F("0xc0", "f32", bits="0x3d75c28f")],
        mem=break_mem(count=1, snap=[V_GLASS], extra=break_comp_mem(
            cache=V_CACHE, transformed=False) + [
                M(V_COMP, "0x1d8", "u64", H(V_CACHE)),
                M(V_CACHE, "0x0", "f64", "0x3fd0000000000000"),
                M(V_CACHE, "0x8", "f64", "0xbfe0000000000000"),
                M(V_CACHE, "0x10", "f64", "0x3fe8000000000000"),
                M(V_CACHE, "0x18", "f64", "0x3ff0000000000000"),
                M(V_CACHE, "0x20", "f64", "0x3ff0000000000000"),
                M(V_CACHE, "0x28", "f64", "0x4000000000000000"),
                M(V_CACHE, "0x30", "f64", "0x4008000000000000"),
            ]))
    add("BreakAllGlasses", "glass_comp_cache_mismatch",
        [F("0xa8", "u64", "0x4024000000000000"),
         F("0xc0", "f32", bits="0x3d75c28f")],
        mem=break_mem(count=1, snap=[V_GLASS], extra=break_comp_mem(
            cache=V_CACHE) + [
                M(V_COMP, "0x1d8", "u64", H(V_CACHE)),
                M(V_CACHE, "0x0", "f64", "0x0000000000000000"),
                M(V_CACHE, "0x8", "f64", "0x0000000000000000"),
                M(V_CACHE, "0x10", "f64", "0x0000000000000000"),
                M(V_CACHE, "0x18", "f64", "0x3ff0000000000000"),
            ]))
    add("BreakAllGlasses", "glass_comp_cache_nan",
        [F("0xc0", "f32", bits="0x3d75c28f")],
        mem=break_mem(count=1, snap=[V_GLASS], extra=break_comp_mem(
            cache=V_CACHE, lo0="0x7ff8000000000000") + [
                M(V_COMP, "0x1d8", "u64", H(V_CACHE)),
                M(V_CACHE, "0x0", "f64", "0x7ff8000000000000"),
                M(V_CACHE, "0x8", "f64", "0xbfe0000000000000"),
                M(V_CACHE, "0x10", "f64", "0x3fe8000000000000"),
                M(V_CACHE, "0x18", "f64", "0x3ff0000000000000"),
            ]))
    add("BreakAllGlasses", "spawned_null",
        mem=break_mem(count=1, snap=[V_GLASS], actor=False), spawned=0)
    add("BreakAllGlasses", "mixed_snapshot",
        mem=break_mem(count=3, snap=[V_GLASS, 0, 8]), weak_invalid=[8])
    add("BreakAllGlasses", "snapshot_null_edge",
        mem=break_mem(count=1, snap=None), snapshot=0)

    # ------------------------------------------------------------------
    # CountUpFamAlcoholMax (0x144d69520)
    # ------------------------------------------------------------------
    add("CountUpFamAlcoholMax", "world_null_ctx_null", mem=[], world=0)
    add("CountUpFamAlcoholMax", "scene_null", mem=[], scene=0)
    add("CountUpFamAlcoholMax", "holder_null_scene_min",
        mem=countup_mem(holder=False))
    add("CountUpFamAlcoholMax", "target_null",
        mem=countup_mem(holder=True, target=False))
    add("CountUpFamAlcoholMax", "scene_min_neg1",
        mem=countup_mem(), scene_min=-1)
    add("CountUpFamAlcoholMax", "min_eq_max",
        mem=countup_mem(target_count=3), scene_min=3)
    add("CountUpFamAlcoholMax", "min_gt_max",
        mem=countup_mem(target_count=3), scene_min=5)
    add("CountUpFamAlcoholMax", "success_no_step_gate_true",
        mem=countup_mem())
    add("CountUpFamAlcoholMax", "success_no_step_gate_false",
        mem=countup_mem(), gate=False)
    step_fields = [F("0xa0", "u64", "0x64"), F("0xa8", "u64", "0xc8")]
    add("CountUpFamAlcoholMax", "success_step_effect_gate_true",
        step_fields, mem=countup_mem(step=True))
    add("CountUpFamAlcoholMax", "success_step_effect_gate_false",
        step_fields, mem=countup_mem(step=True), gate=False)
    add("CountUpFamAlcoholMax", "make_effect_null_success",
        step_fields, mem=countup_mem(step=False), effect=0)
    add("CountUpFamAlcoholMax", "validation_index_gt_limit",
        step_fields, mem=countup_mem(step=True, step_kwargs={"index": 5, "limit": 3}))
    add("CountUpFamAlcoholMax", "validation_array_mismatch",
        step_fields, mem=countup_mem(step=True, step_kwargs={
            "entry": "0xdead"}))
    add("CountUpFamAlcoholMax", "root_flag_cancel",
        mem=countup_mem(), call_returns={"0x144d56750": 1})

    # ------------------------------------------------------------------
    # HideBoard (0x144d72f90)
    # ------------------------------------------------------------------
    speed_fields = [F("0x98", "f32", bits="0x3fc00000")]
    add("HideBoard", "ok", speed_fields, mem=board_view_mem())
    add("HideBoard", "inner_false", speed_fields, mem=board_view_mem(),
        inner_ok=False)
    add("HideBoard", "root_null", speed_fields, mem=board_view_mem(), root=0)
    add("HideBoard", "ui_null", speed_fields, mem=board_view_mem(), ui_1e0=0)
    add("HideBoard", "comp_null", speed_fields)
    add("HideBoard", "inner_zero", speed_fields,
        mem=board_view_mem(include_inner=False))

    # ------------------------------------------------------------------
    # RemoveAllGlasses (0x144d6d3d0)
    # ------------------------------------------------------------------
    add("RemoveAllGlasses", "root_null", root=0)
    add("RemoveAllGlasses", "ui_null", ui_1e0=0)
    add("RemoveAllGlasses", "gate_true_board_null")
    add("RemoveAllGlasses", "gate_false_board_null", gate=False)
    add("RemoveAllGlasses", "gate_true_weak_invalid",
        mem=remove_mem(count=0), weak_invalid=[V_BOARD])
    add("RemoveAllGlasses", "gate_false_weak_invalid",
        mem=remove_mem(count=0), gate=False, weak_invalid=[V_BOARD])
    add("RemoveAllGlasses", "count_zero", mem=remove_mem(count=0))
    add("RemoveAllGlasses", "mixed_snapshot",
        mem=remove_mem(count=3, snap=[V_GLASS, 0, 8]), weak_invalid=[8])
    add("RemoveAllGlasses", "snapshot_null_edge",
        mem=remove_mem(count=2, snap=None), snapshot=0)
    add("RemoveAllGlasses", "gate_false_loop_valid",
        mem=remove_mem(count=1, snap=[V_GLASS]), gate=False)

    # ------------------------------------------------------------------
    # SetGlassLabel (0x144d6d800)
    # ------------------------------------------------------------------
    add("SetGlassLabel", "root_null", [F("0x98", "i32", 10)], root=0)
    add("SetGlassLabel", "ui_null", [F("0x98", "i32", 10)], ui_1e0=0)
    add("SetGlassLabel", "board_null", [F("0x98", "i32", 10)])
    add("SetGlassLabel", "gate_true_weak_invalid",
        [F("0x98", "i32", 10)], mem=label_board_mem(0),
        weak_invalid=[V_BOARD])
    add("SetGlassLabel", "count_zero",
        [F("0x98", "i32", 10)], mem=label_board_mem(0))
    multi_data = [
        M(V_DATA, "0x0", "u64", "0x7"),
        M(V_DATA, "0x10", "u64", "0x8"),
        M(V_DATA, "0x18", "u64", "0x9"),
        M(V_DATA, "0x20", "u64", "0xa"),
        M(V_DATA, "0x28", "u64", "0xb"),
    ]
    multi_extra = [
        M(7, "0x2e0", "u64", "0x32"),
        M(50, "0x34", "u32", 10),
        M(10, "0x2e0", "u64", "0x33"),
        M(51, "0x34", "u32", 11),
        M(11, "0x2e0", "u64", "0x34"),
        M(52, "0x34", "u32", 10),
    ]
    add("SetGlassLabel", "multi_mixed", [F("0x98", "i32", 10)],
        mem=label_board_mem(6, multi_data, multi_extra), weak_invalid=[8])
    one_extra = [
        M(7, "0x2e0", "u64", "0x32"),
        M(50, "0x34", "u32", 10),
    ]
    add("SetGlassLabel", "match_gate_false", [F("0x98", "i32", 10)],
        mem=label_board_mem(1, [M(V_DATA, "0x0", "u64", "0x7")], one_extra),
        gate=False)
    add("SetGlassLabel", "negative_drink_id", [F("0x98", "i32", -1)],
        mem=label_board_mem(1, [M(V_DATA, "0x0", "u64", "0x7")], [
            M(7, "0x2e0", "u64", "0x37"),
            M(55, "0x34", "u32", 4294967295)]))

    # ------------------------------------------------------------------
    # ShowBoard (0x144d74790)
    # ------------------------------------------------------------------
    add("ShowBoard", "ok", speed_fields, mem=board_view_mem())
    add("ShowBoard", "inner_false", speed_fields, mem=board_view_mem(),
        inner_ok=False)
    add("ShowBoard", "root_null", speed_fields, mem=board_view_mem(), root=0)
    add("ShowBoard", "ui_null", speed_fields, mem=board_view_mem(), ui_1e0=0)
    add("ShowBoard", "comp_null", speed_fields)
    add("ShowBoard", "inner_zero", speed_fields,
        mem=board_view_mem(include_inner=False))

    # ------------------------------------------------------------------
    # ShowBoardPlayerAlcoholMaxPreview (0x144d717a0)
    # ------------------------------------------------------------------
    add("ShowBoardPlayerAlcoholMaxPreview", "root_null", root=0)
    add("ShowBoardPlayerAlcoholMaxPreview", "ui_null", ui_1e8=0)
    add("ShowBoardPlayerAlcoholMaxPreview", "ctx_null", world=0)
    add("ShowBoardPlayerAlcoholMaxPreview", "preview_not_ok",
        preview_ok=False)
    add("ShowBoardPlayerAlcoholMaxPreview", "min_eq_max",
        preview_min=2, preview_max=2)
    add("ShowBoardPlayerAlcoholMaxPreview", "min_gt_max",
        preview_min=7, preview_max=3)
    add("ShowBoardPlayerAlcoholMaxPreview", "root_flag_cancel",
        call_returns={"0x144d56750": 1})
    add("ShowBoardPlayerAlcoholMaxPreview", "duration_zero",
        [F("0x98", "f32", bits="0x00000000")])
    add("ShowBoardPlayerAlcoholMaxPreview", "duration_negative",
        [F("0x98", "f32", bits="0xbf800000")])
    add("ShowBoardPlayerAlcoholMaxPreview", "duration_nan_success",
        [F("0x98", "f32", bits="0x7fc00000")], mem=preview_mem())
    add("ShowBoardPlayerAlcoholMaxPreview", "success_no_step_gate_true",
        [F("0x98", "f32", bits="0x40200000")], mem=preview_mem())
    add("ShowBoardPlayerAlcoholMaxPreview", "success_no_step_gate_false",
        [F("0x98", "f32", bits="0x40200000")], mem=preview_mem(), gate=False)
    add("ShowBoardPlayerAlcoholMaxPreview", "success_min_nonzero_d8",
        [F("0x98", "f32", bits="0x3f800000")], mem=preview_mem(),
        preview_min=2, preview_max=5)
    preview_step_fields = [
        F("0x98", "f32", bits="0x3fc00000"),
        F("0xa0", "u64", "0x64"),
        F("0xa8", "u64", "0xc8"),
    ]
    add("ShowBoardPlayerAlcoholMaxPreview", "success_step_effect_gate_false",
        preview_step_fields, mem=preview_mem(step=True), gate=False)
    add("ShowBoardPlayerAlcoholMaxPreview", "success_step_effect_gate_true",
        preview_step_fields, mem=preview_mem(step=True), gate=True)
    add("ShowBoardPlayerAlcoholMaxPreview", "make_effect_null_success",
        preview_step_fields, mem=preview_mem(step=False), effect=0)
    add("ShowBoardPlayerAlcoholMaxPreview", "step_validation_fail",
        preview_step_fields,
        mem=preview_mem(step=True, step_kwargs={"index": 5, "limit": 3}))

    # ------------------------------------------------------------------
    # Ctor-default vectors: cmd_fields exactly equal each ctor's recovered
    # default bytes so initialize_command() drives Execute identically.
    # ------------------------------------------------------------------
    add("AddGlass", "ctor_defaults",
        [F("0x98", "i32", 0), F("0x9c", "u8", 0)])
    add("BreakAllGlasses", "ctor_defaults_spawn",
        [F("0x98", "u64", "0x0"), F("0xa0", "u64", "0x0"),
         F("0xa8", "u64", "0x0"), F("0xb0", "u64", "0x0"),
         F("0xb8", "u64", "0x4034000000000000"),
         F("0xc0", "f32", bits="0x3d75c28f")],
        mem=break_mem(count=1, snap=[V_GLASS]))
    add("CountUpFamAlcoholMax", "ctor_defaults",
        [F("0x98", "f32", bits="0x3f800000"), F("0x9c", "u8", 1),
         F("0xa0", "u64", "0x0"), F("0xa8", "u64", "0x0"),
         F("0xb0", "u64", "0x9"), F("0xb8", "u64", "0x0"),
         F("0xc0", "u64", "0x0"), F("0xc8", "u64", "0x0"),
         F("0xd0", "u64", "0x0"), F("0xd8", "u64", "0x0"),
         F("0xe0", "u64", "0x0"), F("0xe8", "u64", "0x0"),
         F("0xec", "u64", "0xffffffffffffffff"),
         F("0xf4", "u64", "0xffffffff"), F("0xf8", "u64", "0x0"),
         F("0x100", "u64", "0xbff0000000000000")],
        mem=countup_mem())
    add("HideBoard", "ctor_defaults",
        [F("0x98", "f32", bits="0x3f800000")], mem=board_view_mem())
    add("RemoveAllGlasses", "ctor_defaults", [],
        mem=remove_mem(count=0))
    add("SetGlassLabel", "ctor_defaults",
        [F("0x98", "i32", 0), F("0xa0", "u64", "0x0")],
        mem=label_board_mem(1, [M(V_DATA, "0x0", "u64", "0x7")], [
            M(7, "0x2e0", "u64", "0x32"), M(50, "0x34", "u32", 0)]))
    add("ShowBoard", "ctor_defaults",
        [F("0x98", "f32", bits="0x3f800000")], mem=board_view_mem())
    add("ShowBoardPlayerAlcoholMaxPreview", "ctor_defaults",
        [F("0x98", "f32", bits="0x3f800000"),
         F("0xa0", "u64", "0x0"), F("0xa8", "u64", "0x0"),
         F("0xb0", "u64", "0x9"), F("0xb8", "u64", "0x0"),
         F("0xc0", "u64", "0x0"), F("0xc8", "u64", "0x0"),
         F("0xd0", "u64", "0xffffffffffffffff"),
         F("0xd8", "u64", "0xffffffff"),
         F("0xdc", "u64", "0x0"), F("0xe8", "u64", "0x0")],
        mem=preview_mem())

    vectors.sort(key=lambda v: v["id"])
    payload = {
        "schema": "p17_agent18_glass_board_vectors/v1",
        "task": "p17",
        "agent": 18,
        "builder": "tools/gameplay/p17_agent18_glass_board_probe.py",
        "oracle": "independent Python mirror of Execute semantics; shared canonical trace format with test_p17_agent18_glass_board_handlers.cpp",
        "handler_count": len({v["handler"] for v in vectors}),
        "count": len(vectors),
        "vectors": vectors,
    }
    return payload


def dumps(obj) -> str:
    return json.dumps(obj, indent=1, sort_keys=True, ensure_ascii=False) + "\n"


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--build", action="store_true",
                      help="verify exe and write manifest + vectors")
    mode.add_argument("--check", action="store_true",
                      help="verify exe and compare regenerated outputs byte-exact")
    args = parser.parse_args(argv)

    pe = PeImage()
    checks = Checks()
    manifest = build_manifest(pe, checks)
    if checks.failures:
        print("EXE VERIFY FAILED: %d/%d checks failed" % (
            len(checks.failures), checks.total))
        for failure in checks.failures[:50]:
            print("  -", failure)
        return 1
    manifest["verification"]["checks_run"] = checks.total
    vectors = build_vectors()

    manifest_text = dumps(manifest)
    vectors_text = dumps(vectors)

    if args.build:
        MANIFEST_PATH.parent.mkdir(parents=True, exist_ok=True)
        VECTORS_PATH.parent.mkdir(parents=True, exist_ok=True)
        MANIFEST_PATH.write_text(manifest_text, encoding="utf-8", newline="\n")
        VECTORS_PATH.write_text(vectors_text, encoding="utf-8", newline="\n")
        print("wrote %s (%d bytes, sha256 %s)" % (
            MANIFEST_PATH.relative_to(ROOT).as_posix(),
            len(manifest_text.encode("utf-8")),
            hashlib.sha256(manifest_text.encode("utf-8")).hexdigest()))
        print("wrote %s (%d bytes, sha256 %s)" % (
            VECTORS_PATH.relative_to(ROOT).as_posix(),
            len(vectors_text.encode("utf-8")),
            hashlib.sha256(vectors_text.encode("utf-8")).hexdigest()))
        print("checks=%d failures=0 handlers=%d vectors=%d" % (
            checks.total, len(manifest["handlers"]), vectors["count"]))
        return 0

    ok = True
    for path, text, label in ((MANIFEST_PATH, manifest_text, "manifest"),
                              (VECTORS_PATH, vectors_text, "vectors")):
        if not path.exists():
            print("MISSING %s: %s" % (label, path))
            ok = False
            continue
        current = path.read_text(encoding="utf-8")
        if current != text:
            print("MISMATCH %s: %s" % (label, path.relative_to(ROOT).as_posix()))
            ok = False
        else:
            print("OK %s sha256 %s" % (
                label, hashlib.sha256(text.encode("utf-8")).hexdigest()))
    print("checks=%d failures=0 handlers=%d vectors=%d" % (
        checks.total, len(manifest["handlers"]), vectors["count"]))
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
