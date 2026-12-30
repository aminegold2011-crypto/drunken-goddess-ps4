#!/usr/bin/env python3
"""p41 agent-47 helper probe: residual slices U16 and U17.

U16: Base FText resolution for BCS_ChobiCommand_SetGlassLabel (cooked payload,
     localization tables, FText display/emptiness path, BCS_Glass label storage,
     HasGlassLabel thunk and the BCS_Glass native function table).
U17: CBS_Condition_ResultIndex ctor/eval/default/compare helper, propertyless
     condition defaults and distribution in decoded scripts, native condition /
     command constructor defaults, and the CS_EVENT_060_00 dead-script check.

Evidence classes:
  static     - PE bytes, disassembly snippets, vtables and jump tables read
               directly from the original shipping exe.
  emulated   - Unicorn x86-64 execution of small self-contained functions.
  asset-side - raw/decoded cooked JSON and localization tables already in
               analysis/gameplay (derived from the original game files).

The script is read-only with respect to game data and deterministically writes
analysis/rev/p41_agent47_facts.json.
"""
from __future__ import annotations

import argparse
import collections
import hashlib
import json
import struct
import sys
from pathlib import Path

try:
    import pefile
except ImportError as exc:  # pragma: no cover
    raise SystemExit("missing dependency: pip install pefile") from exc

try:
    from unicorn import Uc, UcError, UC_ARCH_X86, UC_HOOK_CODE, UC_MODE_64
    from unicorn.x86_const import (
        UC_X86_REG_EFLAGS,
        UC_X86_REG_RAX,
        UC_X86_REG_RCX,
        UC_X86_REG_RDX,
        UC_X86_REG_R8,
        UC_X86_REG_RIP,
        UC_X86_REG_RSP,
    )
except ImportError as exc:  # pragma: no cover
    raise SystemExit("missing dependency: pip install unicorn") from exc

REPO_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_EXE = Path(
    r"C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64"
    r"\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe"
)

EXE_SHA256 = "9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082"
EXE_SIZE = 151393064
IMAGE_BASE = 0x140000000

NS = "d313a61d-417b-7093-0a76-0580886f86a5"
KEY = "c4ca4238a0b923820dcc509a6f75849b"
BAR_DRINK = "/Game/Bacchus/EventScript/Search/CS_Search_BarDrink"

PROPERTYLESS_EXPECTED = [
    [29, "/Game/Bacchus/EventScript/Event/EVENT_000/CS_EVENT_000_00", 75, "CBS_Condition_ResultIndex_0"],
    [30, "/Game/Bacchus/EventScript/Event/EVENT_000/CS_EVENT_000_01", 147, "CBS_Condition_ResultIndex_0"],
    [35, "/Game/Bacchus/EventScript/Event/EVENT_030/CS_EVENT_030_00", 48, "CBS_Condition_ResultIndex_0"],
    [36, "/Game/Bacchus/EventScript/Event/EVENT_040/CS_EVENT_040_00", 58, "CBS_Condition_ResultIndex_0"],
    [40, "/Game/Bacchus/EventScript/Event/EVENT_070/CS_EVENT_070_00", 49, "CBS_Condition_ResultIndex_0"],
    [49, "/Game/Bacchus/EventScript/Event/EVENT_120/CS_EVENT_120_00", 226, "CBS_Condition_ResultIndex_0"],
    [49, "/Game/Bacchus/EventScript/Event/EVENT_120/CS_EVENT_120_00", 231, "CBS_Condition_ResultIndex_0"],
    [49, "/Game/Bacchus/EventScript/Event/EVENT_120/CS_EVENT_120_00", 235, "CBS_Condition_ResultIndex_0"],
    [49, "/Game/Bacchus/EventScript/Event/EVENT_120/CS_EVENT_120_00", 239, "CBS_Condition_ResultIndex_0"],
    [51, "/Game/Bacchus/EventScript/Event/EVENT_220/CS_EVENT_220_00", 77, "CBS_Condition_ResultIndex_0"],
    [83, "/Game/Bacchus/EventScript/Search/CS_Search_FamTalk_Normal", 288, "CBS_Condition_ResultIndex_0"],
    [83, "/Game/Bacchus/EventScript/Search/CS_Search_FamTalk_Normal", 295, "CBS_Condition_ResultIndex_0"],
    [83, "/Game/Bacchus/EventScript/Search/CS_Search_FamTalk_Normal", 301, "CBS_Condition_ResultIndex_0"],
    [83, "/Game/Bacchus/EventScript/Search/CS_Search_FamTalk_Normal", 307, "CBS_Condition_ResultIndex_0"],
    [83, "/Game/Bacchus/EventScript/Search/CS_Search_FamTalk_Normal", 312, "CBS_Condition_ResultIndex_0"],
    [83, "/Game/Bacchus/EventScript/Search/CS_Search_FamTalk_Normal", 315, "CBS_Condition_ResultIndex_0"],
    [95, "/Game/Bacchus/EventScript/Search/FamRoom/CS_Search_FamRoomDocuments", 8, "CBS_Condition_ResultIndex_0"],
    [96, "/Game/Bacchus/EventScript/Search/FamRoom/CS_Search_FamRoomDoor", 34, "CBS_Condition_ResultIndex_0"],
    [97, "/Game/Bacchus/EventScript/Search/FamRoom/CS_Search_FamRoomExit", 21, "CBS_Condition_ResultIndex_0"],
]

CONFIRM_ASSET = "/Game/Bacchus/EventScript/Search/CS_Serach_ConfirmFinishSearch"


class Failure(Exception):
    pass


def hx(value: int) -> str:
    return f"0x{value:x}"


class PEImage:
    """Read-only view of the shipping exe with VA -> raw conversion."""

    def __init__(self, path: Path):
        self.path = path
        self.data = path.read_bytes()
        self.size = len(self.data)
        self.sha256 = hashlib.sha256(self.data).hexdigest()
        self.pe = pefile.PE(data=self.data, fast_load=False)
        self.image_base = int(self.pe.OPTIONAL_HEADER.ImageBase)
        self.sections = []
        for s in self.pe.sections:
            name = s.Name.rstrip(b"\x00").decode("ascii", "replace")
            va = self.image_base + int(s.VirtualAddress)
            vsize = max(int(s.Misc_VirtualSize), int(s.SizeOfRawData))
            self.sections.append(
                {
                    "name": name,
                    "va": va,
                    "va_end": va + vsize,
                    "raw": int(s.PointerToRawData),
                    "raw_size": int(s.SizeOfRawData),
                    "virtual_size": int(s.Misc_VirtualSize),
                }
            )
        self.sections.sort(key=lambda x: x["va"])

    def section_for(self, va: int):
        for sec in self.sections:
            if sec["va"] <= va < sec["va_end"]:
                return sec
        return None

    def read(self, va: int, size: int) -> bytes:
        sec = self.section_for(va)
        if sec is None:
            raise Failure(f"unmapped VA {hx(va)}")
        rel = va - sec["va"]
        raw_off = sec["raw"] + rel
        avail = max(0, sec["raw"] + sec["raw_size"] - raw_off)
        take = min(size, avail)
        chunk = self.data[raw_off : raw_off + take]
        if take < size:
            chunk += b"\x00" * (size - take)
        return chunk

    def qword(self, va: int) -> int:
        return struct.unpack("<Q", self.read(va, 8))[0]

    def dword(self, va: int) -> int:
        return struct.unpack("<I", self.read(va, 4))[0]

    def ascii_z(self, va: int, maxlen: int = 80) -> str:
        raw = self.read(va, maxlen)
        return raw.split(b"\x00", 1)[0].decode("ascii", "replace")

    def u16(self, va: int, maxlen: int = 80) -> str:
        raw = self.read(va, maxlen * 2)
        chars = []
        for i in range(0, len(raw) - 1, 2):
            code = struct.unpack_from("<H", raw, i)[0]
            if code == 0:
                break
            chars.append(chr(code) if 32 <= code < 127 else ".")
        return "".join(chars)


class Checks:
    def __init__(self):
        self.items = []

    def add(self, cid: str, ok: bool, detail: str = "", evidence: str = "static"):
        self.items.append(
            {"id": cid, "ok": bool(ok), "evidence": evidence, "detail": detail}
        )
        return bool(ok)

    def eq(self, cid: str, got, expected, evidence: str = "static", detail: str | None = None):
        text = detail if detail is not None else f"got={got!r} expected={expected!r}"
        return self.add(cid, got == expected, text, evidence)

    def bytes(self, cid: str, img: PEImage, va: int, hexstr: str, evidence: str = "static"):
        want = bytes.fromhex(hexstr.replace(" ", ""))
        got = img.read(va, len(want))
        return self.add(
            cid, got == want, f"va={hx(va)} len={len(want)} got={got.hex()}", evidence
        )

    def call(self, cid: str, img: PEImage, va: int, target: int):
        raw = img.read(va, 5)
        resolved = va + 5 + int.from_bytes(raw[1:5], "little", signed=True)
        ok = raw[0] == 0xE8 and resolved == target
        return self.add(
            cid, ok, f"call@{hx(va)} bytes={raw.hex()} resolved={hx(resolved)} expected={hx(target)}"
        )

    def jmp(self, cid: str, img: PEImage, va: int, target: int):
        raw = img.read(va, 5)
        resolved = va + 5 + int.from_bytes(raw[1:5], "little", signed=True)
        ok = raw[0] == 0xE9 and resolved == target
        return self.add(
            cid, ok, f"jmp@{hx(va)} bytes={raw.hex()} resolved={hx(resolved)} expected={hx(target)}"
        )

    def rip(self, cid: str, img: PEImage, va: int, opcode_hex: str, target: int):
        op = bytes.fromhex(opcode_hex)
        raw = img.read(va, len(op) + 4)
        resolved = va + len(op) + 4 + int.from_bytes(raw[len(op):], "little", signed=True)
        ok = raw[: len(op)] == op and resolved == target
        return self.add(
            cid, ok, f"rip@{hx(va)} op={op.hex()} bytes={raw.hex()} resolved={hx(resolved)} expected={hx(target)}"
        )


class MiniEmu:
    """Tiny Unicorn harness: exact virtual pages + stack, stop at next ret."""

    STACK = 0x00100000
    STACK_SIZE = 0x20000

    def __init__(self):
        self.uc = Uc(UC_ARCH_X86, UC_MODE_64)
        self.uc.mem_map(self.STACK, self.STACK_SIZE)
        self.stack_top = self.STACK + self.STACK_SIZE - 0x1000
        self.mapped = set()
        self.steps = 0
        self.hit_ret = False
        self.uc.hook_add(UC_HOOK_CODE, self._hook)

    def _hook(self, uc, address, size, user_data):
        self.steps += 1
        if self.steps > 4096:
            uc.emu_stop()
            return
        if uc.mem_read(address, 1) == b"\xc3":
            self.hit_ret = True
            uc.emu_stop()

    def ensure_page(self, page: int):
        if page not in self.mapped:
            self.uc.mem_map(page, 0x1000)
            self.mapped.add(page)

    def map_bytes(self, addr: int, data: bytes):
        off = 0
        while off < len(data):
            cur = addr + off
            page = cur & ~0xFFF
            self.ensure_page(page)
            take = min(len(data) - off, 0x1000 - (cur & 0xFFF))
            self.uc.mem_write(cur, data[off : off + take])
            off += take

    def map_zero(self, page: int):
        self.ensure_page(page & ~0xFFF)

    def map_image(self, img: PEImage, va: int, size: int):
        first = va & ~0xFFF
        last = (va + size + 0xFFF) & ~0xFFF
        for page in range(first, last, 0x1000):
            self.ensure_page(page)
            self.uc.mem_write(page, img.read(page, 0x1000))

    def run(self, start: int, regs: dict):
        self.uc.reg_write(UC_X86_REG_RIP, start)
        self.uc.reg_write(UC_X86_REG_RSP, self.stack_top)
        self.uc.mem_write(self.stack_top, b"\xef\xbe\xad\xde\x00\x00\x00\x00")
        for reg, val in regs.items():
            self.uc.reg_write(reg, val)
        self.uc.reg_write(UC_X86_REG_EFLAGS, 0x202)
        self.steps = 0
        self.hit_ret = False
        try:
            self.uc.emu_start(start, 0)
        except UcError as exc:
            return {"ok": False, "error": str(exc), "steps": self.steps}
        if not self.hit_ret:
            return {"ok": False, "error": "no ret reached", "steps": self.steps}
        return {
            "ok": True,
            "steps": self.steps,
            "rax": self.uc.reg_read(UC_X86_REG_RAX),
        }


def load_json(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def file_sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def props_map(export: dict) -> dict:
    return {p["name"]: p for p in export.get("properties", [])}


def find_class(classes: dict, section: str, name: str):
    for item in classes.get(section, {}).get("classes", []):
        if item.get("name") == name:
            return item
    return None


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--root", default=str(REPO_ROOT), help="repo root")
    ap.add_argument("--exe", default=str(DEFAULT_EXE), help="shipping exe path")
    ap.add_argument(
        "--emit",
        default="analysis/rev/p41_agent47_facts.json",
        help="output JSON path relative to repo root",
    )
    ap.add_argument("--check", action="store_true", help="print all checks")
    args = ap.parse_args()

    root = Path(args.root).resolve()
    exe_path = Path(args.exe)
    out_path = root / args.emit
    ck = Checks()

    facts = {
        "schema": "dgps4.p41_agent47_facts/1",
        "task": "p41",
        "agent": 47,
        "scope": {
            "U16": "Base FText resolution for BCS_ChobiCommand_SetGlassLabel + BCS_Glass label path",
            "U17": "CBS_Condition_ResultIndex ctor/eval/default + propertyless condition defaults",
        },
        "tool": "tools/rev/p41_agent47_probe.py",
        "evidence_classes": {
            "static": "PE bytes/disassembly/vtables read directly from the shipping exe",
            "emulated": "Unicorn x86-64 execution of small self-contained functions",
            "asset-side": "raw/decoded cooked JSON and localization tables derived from game files",
        },
    }

    # ------------------------------------------------------------------ exe
    img = PEImage(exe_path)
    ck.eq("exe.size", img.size, EXE_SIZE)
    ck.eq("exe.sha256", img.sha256, EXE_SHA256)
    ck.eq("exe.image_base", img.image_base, IMAGE_BASE)
    sec_map = {s["name"]: s for s in img.sections}
    ck.eq("exe.section.text.va", sec_map[".text"]["va"], 0x140001000)
    ck.eq("exe.section.rdata.va", sec_map[".rdata"]["va"], 0x1468F1000)
    ck.eq("exe.section.data.va", sec_map[".data"]["va"], 0x14862C000)
    facts["inputs"] = {
        "exe_path": str(exe_path),
        "exe_size": img.size,
        "exe_sha256": img.sha256,
        "image_base": hx(img.image_base),
        "sections": {s["name"]: {"va": hx(s["va"]), "raw": hx(s["raw"])} for s in img.sections},
    }

    # ------------------------------------------------ U17 ResultIndex static
    facts["u17_result_index"] = {
        "class_name": "CBS_Condition_ResultIndex",
        "module": "/Script/ChobiScript",
        "parent": "CBS_Condition",
        "vtable_va": "0x147566188",
        "vtable_slots": {"0x2a0": "0x14448f730", "0x2a8": "0x1444870e0"},
        "name_utf16_va": "0x147566438",
        "ctor_va": "0x14448f6f0",
        "base_ctor_va": "0x14447e970",
        "base_vtable_va": "0x147565030",
        "eval_va": "0x14448f730",
        "eval_null_context_tail_va": "0x14448f780",
        "debug_label_va": "0x1444870e0",
        "context_getter_va": "0x144487040",
        "compare_helper_va": "0x14448d300",
        "compare_jump_table_va": "0x14448d34c",
        "compare_out_of_range_stub_va": "0x14448d346",
        "result_index_getter_va": "0x144487810",
        "selected_object_getter_va": "0x144487820",
        "fields": {
            "Op": {"offset": "0x38", "size": 1, "default": 0, "enum": "ECBS_CompareOp"},
            "Value": {"offset": "0x3c", "size": 4, "default": 1},
            "bNegate": {"offset": "0x28", "size": 1, "default": 0},
            "ActiveInstance": {"offset": "0x2c", "size": 8, "default": 0},
        },
        "context_fields": {
            "result_index": {"offset": "0x180", "size": 4},
            "selected_object": {"offset": "0x178", "size": 8},
        },
        "compare_ops": {
            "0": "Equal",
            "1": "NotEqual",
            "2": "Less",
            "3": "LessOrEqual",
            "4": "Greater",
            "5": "GreaterOrEqual",
            "6": "ECBS_MAX",
        },
        "semantics": (
            "0x14448f730: ctx=0x144487040(this,&scratch); ctx==0 -> false; "
            "cur=0x144487810(ctx) reads dword [ctx+0x180]; "
            "0x14448d300(cur, [this+0x3c] Value, byte [this+0x38] Op); true iff AL!=0."
        ),
        "notes": [
            "bNegate at +0x28 is initialised to 0 by 0x14447e970 but is not read in the "
            "disassembled ctor/eval bytes of CBS_Condition_ResultIndex.",
            "ActiveInstance at +0x2c is a weak object pointer resolved by 0x144487040.",
        ],
    }

    ck.eq(
        "u17.resultindex.name",
        img.u16(0x147566438, 40),
        "CBS_Condition_ResultIndex",
    )
    ck.eq(
        "u17.resultindex.vtable.2a0",
        img.qword(0x147566188 + 0x2A0),
        0x14448F730,
    )
    ck.eq(
        "u17.resultindex.vtable.2a8",
        img.qword(0x147566188 + 0x2A8),
        0x1444870E0,
    )
    ck.bytes(
        "u17.resultindex.ctor.bytes",
        img,
        0x14448F6F0,
        "40534883ec20488bd9e8022c06fd488bd0488bcbe867f2feff488d05786a0d03"
        "c6433800488903488bc3c7433c010000004883c4205bc3",
    )
    ck.call("u17.resultindex.ctor.call0", img, 0x14448F6F9, 0x1414F2300)
    ck.call("u17.resultindex.ctor.call_base", img, 0x14448F704, 0x14447E970)
    ck.rip("u17.resultindex.ctor.vtable", img, 0x14448F709, "488d05", 0x147566188)
    ck.bytes("u17.resultindex.ctor.op_default", img, 0x14448F710, "c6433800")
    ck.bytes("u17.resultindex.ctor.value_default", img, 0x14448F71A, "c7433c01000000")
    ck.bytes(
        "u17.resultindex.base_ctor.bytes",
        img,
        0x14447E970,
        "40534883ec20488bd9e872b206fd488d05ab660e03c643280048890333c04889432c"
        "488bc34883c4205bc3",
    )
    ck.call("u17.resultindex.base_ctor.call0", img, 0x14447E979, 0x1414E9BF0)
    ck.rip("u17.resultindex.base_ctor.vtable", img, 0x14447E97E, "488d05", 0x147565030)
    ck.bytes("u17.resultindex.base_ctor.bnegate_default", img, 0x14447E985, "c6432800")
    ck.bytes("u17.resultindex.eval.bytes", img, 0x14448F730,
             "40574883ec20488d54243848c744243800000000488bf9e8f478ffff4885c0742f"
             "48895c2430488bc88b5f3ce8af80ffff0fb64f38448bc38bd0e891dbffff488b5c2430"
             "84c07408b0014883c4205fc3")
    ck.bytes("u17.resultindex.eval.false_tail", img, 0x14448F780, "32c04883c4205fc3")
    ck.call("u17.resultindex.eval.get_ctx", img, 0x14448F747, 0x144487040)
    ck.call("u17.resultindex.eval.get_result", img, 0x14448F75C, 0x144487810)
    ck.call("u17.resultindex.eval.compare", img, 0x14448F76A, 0x14448D300)
    ck.bytes("u17.resultindex.ctx_getter.weakptr", img, 0x14448704A, "488d592c")
    ck.call("u17.resultindex.ctx_getter.valid1", img, 0x144487054, 0x141505FD0)
    ck.call("u17.resultindex.ctx_getter.resolve", img, 0x144487060, 0x141504AA0)
    ck.bytes("u17.resultindex.ctx_getter.instance", img, 0x144487065, "488b98c0000000")
    ck.call("u17.resultindex.ctx_getter.ctx_check", img, 0x144487073, 0x144486260)
    ck.call("u17.resultindex.ctx_getter.obj_check", img, 0x1444870A2, 0x144486260)
    ck.bytes("u17.resultindex.ctx_getter.list_ptr", img, 0x1444870A7, "488b4b10")
    ck.bytes("u17.resultindex.ctx_getter.index", img, 0x1444870AF, "48635008")
    ck.bytes("u17.resultindex.ctx_getter.bounds", img, 0x1444870B3, "3b5138")
    ck.bytes("u17.resultindex.ctx_getter.array", img, 0x1444870B8, "488b4930")
    ck.bytes("u17.resultindex.ctx_getter.member", img, 0x1444870BC, "483904d1")
    ck.bytes("u17.resultindex.getter.result", img, 0x144487810, "8b8180010000c3")
    ck.bytes("u17.resultindex.getter.selected", img, 0x144487820,
             "488b8178010000488902488bc2c3")
    ck.bytes("u17.resultindex.debug_label.none_str", img, 0x146925790,
             "4e006f006e0065000000")
    ck.rip("u17.resultindex.debug_label.none_ref", img, 0x1444870F6, "488d15", 0x146925790)

    cmp_bytes = (
        "80f90577414c8d0df42cb7fb0fb6c1418b84814cd348044903c1ffe0"
        "413bd00f94c0c3413bd00f95c0c3413bd00f9cc0c3413bd00f9ec0c3"
        "413bd00f9fc0c3413bd00f9dc0c332c0c3"
    )
    ck.bytes("u17.compare.bytes", img, 0x14448D300, cmp_bytes)
    cmp_table = []
    for i in range(6):
        rel = img.dword(0x14448D34C + i * 4)
        cmp_table.append(0x140000000 + rel)
    expected_cmp_targets = [
        0x14448D31C, 0x14448D323, 0x14448D32A,
        0x14448D331, 0x14448D338, 0x14448D33F,
    ]
    ck.eq("u17.compare.jump_table", cmp_table, expected_cmp_targets, detail=f"targets={[hx(x) for x in cmp_table]}")
    setcc = ["0f94c0c3", "0f95c0c3", "0f9cc0c3", "0f9ec0c3", "0f9fc0c3", "0f9dc0c3"]
    for i, target in enumerate(expected_cmp_targets):
        ck.bytes(f"u17.compare.op{i}", img, target, "413bd0" + setcc[i])
    ck.bytes("u17.compare.out_of_range", img, 0x14448D346, "32c0c3")
    facts["u17_result_index"]["compare_targets"] = [hx(x) for x in cmp_table]
    facts["u17_result_index"]["compare_opcodes"] = {
        "0": "sete", "1": "setne", "2": "setl", "3": "setle", "4": "setg", "5": "setge"
    }

    # classes.json + schema for ResultIndex
    classes = load_json(root / "analysis/gameplay/classes.json")
    ri_class = find_class(classes, "chobiscript_classes", "CBS_Condition_ResultIndex")
    ck.add("u17.resultindex.classes_entry", ri_class is not None)
    if ri_class:
        refl = ri_class.get("reflection", {})
        ck.eq("u17.resultindex.classes.record_name", ri_class.get("record_name"), "UCBS_Condition_ResultIndex")
        ck.eq("u17.resultindex.classes.module", ri_class.get("module"), "/Script/ChobiScript")
        ck.eq("u17.resultindex.classes.parent", ri_class.get("parent"), "CBS_Condition")
        ck.eq("u17.resultindex.classes.registration", refl.get("registration_func_va"), "0x144479600")
        ck.eq("u17.resultindex.classes.record_offset", refl.get("record_file_offset"), "0x7559500")
        ck.eq("u17.resultindex.classes.class_slot", refl.get("class_slot_va"), "0x148ad1cc8")
        facts["u17_result_index"]["reflection"] = refl

    schema = load_json(root / "analysis/gameplay/event_command_schema.json")
    ri_schema = schema["classes"]["CBS_Condition_ResultIndex"]
    ck.eq("u17.resultindex.schema.super", ri_schema.get("super_type"), "CBS_Condition")
    ck.eq("u17.resultindex.schema.own", ri_schema.get("own_property_count"), 2)
    ck.eq("u17.resultindex.schema.total", ri_schema.get("total_property_count"), 4)
    schema_props = [
        (
            p["name"],
            p["type"]["kind"],
            p["type"].get("enum"),
            p["type"].get("inner", {}).get("kind") if isinstance(p["type"].get("inner"), dict) else None,
        )
        for p in ri_schema["properties"]
    ]
    ck.eq(
        "u17.resultindex.schema.props",
        schema_props,
        [
            ("Op", "EnumProperty", "ECBS_CompareOp", "ByteProperty"),
            ("Value", "IntProperty", None, None),
            ("bNegate", "BoolProperty", None, None),
            ("ActiveInstance", "WeakObjectProperty", None, None),
        ],
        detail=str(schema_props),
    )
    enum_entries = [(e["value"], e["name"]) for e in schema["enums"]["ECBS_CompareOp"]["entries"]]
    ck.eq(
        "u17.compare_enum",
        enum_entries,
        [
            (0, "Equal"), (1, "NotEqual"), (2, "Less"), (3, "LessOrEqual"),
            (4, "Greater"), (5, "GreaterOrEqual"), (6, "ECBS_MAX"),
        ],
    )
    facts["u17_result_index"]["schema"] = {
        "super_type": ri_schema.get("super_type"),
        "own_property_count": ri_schema.get("own_property_count"),
        "total_property_count": ri_schema.get("total_property_count"),
        "properties": [
            {"index": p["index"], "name": p["name"], "type": p["type"]}
            for p in ri_schema["properties"]
        ],
        "enum": [{"value": e["value"], "name": e["name"]} for e in schema["enums"]["ECBS_CompareOp"]["entries"]],
    }

    # ------------------------------------------- U17 decoded asset evidence
    dec_path = root / "analysis/gameplay/event_scripts_decoded.json"
    dec = load_json(dec_path)
    dec_assets = dec["assets"]
    ck.eq("u17.decoded.asset_count", len(dec_assets), 126)
    ck.eq("u17.decoded.export_total", dec["counts"]["exports_total"], 6547)
    ck.eq("u17.decoded.errors", dec["counts"]["errors"], 0)

    propertyless = []
    with_props = 0
    prop_name_counts = collections.Counter()
    value_counts = collections.Counter()
    instances = 0
    for ai, asset in enumerate(dec_assets):
        for ex in asset["exports"]:
            if ex.get("class_name") != "CBS_Condition_ResultIndex":
                continue
            instances += 1
            props = props_map(ex)
            for pname in props:
                prop_name_counts[pname] += 1
            if not props:
                propertyless.append([ai, asset["asset_path"], ex["export_index"], ex["name"]])
            else:
                with_props += 1
                if "Value" in props:
                    value_counts[props["Value"]["value"]] += 1

    ck.eq("u17.resultindex.instances_total", instances, 70)
    ck.eq("u17.resultindex.instances_with_props", with_props, 51)
    ck.eq("u17.resultindex.instances_propertyless", len(propertyless), 19)
    ck.eq(
        "u17.resultindex.serialized_property_counts",
        dict(sorted(prop_name_counts.items())),
        {"Value": 51},
        evidence="asset-side",
    )
    expected_value_dist = {2: 19, 3: 14, 4: 10, 5: 6, 6: 1, 30: 1}
    ck.eq(
        "u17.resultindex.value_distribution",
        dict(sorted(value_counts.items())),
        expected_value_dist,
        evidence="asset-side",
    )
    ck.eq(
        "u17.resultindex.propertyless_list",
        propertyless,
        PROPERTYLESS_EXPECTED,
        evidence="asset-side",
        detail=f"count={len(propertyless)}",
    )
    never_serialized = sorted({"Op", "bNegate", "ActiveInstance"} - set(prop_name_counts))
    ck.eq(
        "u17.resultindex.never_serialized",
        never_serialized,
        ["ActiveInstance", "Op", "bNegate"],
    )
    facts["u17_condition_instances"] = {
        "source": "analysis/gameplay/event_scripts_decoded.json",
        "source_sha256": file_sha256(dec_path),
        "instances_total": instances,
        "instances_with_serialized_properties": with_props,
        "instances_propertyless": len(propertyless),
        "serialized_property_counts": dict(sorted(prop_name_counts.items())),
        "value_distribution": {str(k): v for k, v in sorted(value_counts.items())},
        "never_serialized_properties": ["Op", "bNegate", "ActiveInstance"],
        "propertyless_instances": propertyless,
        "defaults_applied_to_propertyless": {
            "Op": "0 (Equal) - default from 0x14448f6f0",
            "Value": "1 - default from 0x14448f6f0",
            "bNegate": "0 - default from 0x14447e970",
            "ActiveInstance": "null weak pointer - default from 0x14447e970",
        },
        "semantics_evidence": (
            "Peer agent-45 script analysis: omitted ResultIndex() is the first/default "
            "case and explicit Value=2..N index the remaining WaitChoice branches "
            "(1-based choice index); cf. CS_EVENT_060 dead-script analysis."
        ),
    }

    # ---------------------------------------- U17 native condition defaults
    native_facts = {}
    condition_ctors = [
        {
            "class": "BCS_ChobiCondition_GameLevel",
            "ctor": 0x144D91930,
            "vtable": 0x1478990B8,
            "ctor_hex": (
                "40534883ec20488bd9e8c20976fc488bd0488bcbe8a705f5ff"
                "488d056877b002c6433800488903488bc3c7433c01000000"
                "4883c4205bc3"
            ),
            "lea_va": 0x144D91949,
            "op_va": 0x144D91950,
            "val_va": 0x144D9195A,
        },
        {
            "class": "BCS_ChobiCondition_RemainLife",
            "ctor": 0x144D92740,
            "vtable": 0x14789B760,
            "ctor_hex": (
                "40534883ec20488bd9e8b2fb75fc488bd0488bcbe897f7f4ff"
                "488d050090b002c6433800488903488bc3c7433c01000000"
                "4883c4205bc3"
            ),
            "lea_va": 0x144D92759,
            "op_va": 0x144D92760,
            "val_va": 0x144D9276A,
        },
        {
            "class": "BCS_ChobiCondition_ChallengeBGMLevel",
            "ctor": 0x144D90A20,
            "vtable": 0x147894F08,
            "ctor_hex": (
                "40534883ec20488bd9e8d21876fc488bd0488bcbe8b714f5ff"
                "488d05c844b002c6433800488903488bc3c7433c01000000"
                "4883c4205bc3"
            ),
            "lea_va": 0x144D90A39,
            "op_va": 0x144D90A40,
            "val_va": 0x144D90A4A,
        },
        {
            "class": "BCS_ChobiCondition_DemoBuild",
            "ctor": 0x144D90F90,
            "vtable": 0x1478966E0,
            "ctor_hex": (
                "40534883ec20488bd9e8621376fc488bd0488bcbe8470ff5ff"
                "488d053057b002c7433800000000488903488bc34883c4205bc3"
            ),
            "lea_va": 0x144D90FA9,
            "op_va": 0x144D90FB0,
            "val_va": None,
        },
    ]
    for spec in condition_ctors:
        key = spec["class"]
        ck.bytes(f"u17.native.{key}.ctor_bytes", img, spec["ctor"], spec["ctor_hex"])
        ck.call(f"u17.native.{key}.ctor_base", img, spec["ctor"] + 9, 0x1414F2300)
        ck.call(f"u17.native.{key}.ctor_parent", img, spec["ctor"] + 0x14, 0x144CE1EF0)
        ck.rip(f"u17.native.{key}.vtable", img, spec["lea_va"], "488d05", spec["vtable"])
        if spec["val_va"] is not None:
            ck.bytes(f"u17.native.{key}.op_default", img, spec["op_va"], "c6433800")
            ck.bytes(f"u17.native.{key}.value_default", img, spec["val_va"], "c7433c01000000")
        else:
            ck.bytes(f"u17.native.{key}.ctor_field", img, spec["op_va"], "c7433800000000")
        entry = find_class(classes, "native_classes", key)
        ck.add(f"u17.native.{key}.classes_entry", entry is not None)
        native_facts[key] = {
            "ctor_va": hx(spec["ctor"]),
            "vtable_va": hx(spec["vtable"]),
            "defaults": (
                {"Op": 0, "Value": 1, "Op_offset": "0x38", "Value_offset": "0x3c"}
                if spec["val_va"] is not None
                else {"field_at_0x38": 0}
            ),
            "reflection": entry.get("reflection") if entry else None,
        }

    ck.jmp("u17.native.DemoBuild.eval_jmp", img, 0x144D90F80, 0x144480680)
    ck.bytes("u17.native.DemoBuild.eval_stub", img, 0x144480680, "32c0c3")
    native_facts["BCS_ChobiCondition_DemoBuild"]["eval_va"] = "0x144d90f80"
    native_facts["BCS_ChobiCondition_DemoBuild"]["eval_behavior"] = (
        "jmp 0x144480680 (xor al,al; ret) -> always false"
    )

    ck.bytes("u17.native.GameLevel.eval_r8", img, 0x144D91A16, "448b473c")
    ck.bytes("u17.native.GameLevel.eval_edx_gamelevel", img, 0x144D91A1A, "8b909c010000")
    ck.bytes("u17.native.GameLevel.eval_cl_op", img, 0x144D91A20, "0fb64f38")
    ck.jmp("u17.native.GameLevel.eval_cmp", img, 0x144D91A2E, 0x14448D300)
    native_facts["BCS_ChobiCondition_GameLevel"]["eval_tail"] = {
        "r8_value_va": "0x144d91a16", "edx_ctx_field": "[ctxobj+0x19c]",
        "cl_op_va": "0x144d91a20", "tail_jmp_to_compare_va": "0x144d91a2e",
    }

    ck.bytes("u17.native.RemainLife.eval_r8", img, 0x144D92826, "448b473c")
    ck.bytes("u17.native.RemainLife.eval_edx_remain", img, 0x144D9282A, "8b9044020000")
    ck.bytes("u17.native.RemainLife.eval_cl_op", img, 0x144D92830, "0fb64f38")
    ck.jmp("u17.native.RemainLife.eval_cmp", img, 0x144D9283E, 0x14448D300)
    native_facts["BCS_ChobiCondition_RemainLife"]["eval_tail"] = {
        "r8_value_va": "0x144d92826", "edx_ctx_field": "[ctxobj+0x244]",
        "cl_op_va": "0x144d92830", "tail_jmp_to_compare_va": "0x144d9283e",
    }

    ck.call("u17.native.ChallengeBGMLevel.eval_call", img, 0x144D90B09, 0x144E0A460)
    ck.bytes("u17.native.ChallengeBGMLevel.eval_r8", img, 0x144D90B0E, "448b463c")
    ck.bytes("u17.native.ChallengeBGMLevel.eval_edx", img, 0x144D90B12, "8bd0")
    ck.bytes("u17.native.ChallengeBGMLevel.eval_cl_op", img, 0x144D90B14, "0fb64e38")
    ck.jmp("u17.native.ChallengeBGMLevel.eval_cmp", img, 0x144D90B22, 0x14448D300)
    native_facts["BCS_ChobiCondition_ChallengeBGMLevel"]["eval_tail"] = {
        "call_va": "0x144d90b09", "callee": "0x144e0a460",
        "value_va": "0x144d90b0e", "tail_jmp_to_compare_va": "0x144d90b22",
    }

    command_ctors = [
        {
            "class": "BCS_ChobiCommand_AdvanceChallengeRounds",
            "ctor": 0x144D72540,
            "vtable": 0x14785F288,
            "hex": (
                "40534883ec20488bd9e8e23dfeff488d0533cdae02"
                "c7839800000005000000488903488bc34883c4205bc3"
            ),
            "lea_va": 0x144D7254E,
            "store_va": 0x144D72555,
            "store_hex": "c7839800000005000000",
            "prop": ["Count", "IntProperty"],
        },
        {
            "class": "BCS_ChobiCommand_AddCoin",
            "ctor": 0x144D724B0,
            "vtable": 0x14785E918,
            "hex": (
                "40534883ec20488bd9e8723efeff488d0553c4ae02"
                "c7839800000000000000488903488bc34883c4205bc3"
            ),
            "lea_va": 0x144D724BE,
            "store_va": 0x144D724C5,
            "store_hex": "c7839800000000000000",
            "prop": ["Amount", "IntProperty"],
        },
        {
            "class": "BCS_ChobiCommand_SetFamInRoom",
            "ctor": 0x144D73C50,
            "vtable": 0x14787CB90,
            "hex": (
                "40534883ec20488bd9e8d226feff488d052b8fb002"
                "c6839800000000488903488bc34883c4205bc3"
            ),
            "lea_va": 0x144D73C5E,
            "store_va": 0x144D73C65,
            "store_hex": "c6839800000000",
            "prop": ["bInRoom", "BoolProperty"],
        },
    ]
    for spec in command_ctors:
        key = spec["class"]
        ck.bytes(f"u17.native.{key}.ctor_bytes", img, spec["ctor"], spec["hex"])
        ck.call(f"u17.native.{key}.ctor_parent", img, spec["ctor"] + 9, 0x144D56330)
        ck.rip(f"u17.native.{key}.vtable", img, spec["lea_va"], "488d05", spec["vtable"])
        ck.bytes(f"u17.native.{key}.default", img, spec["store_va"], spec["store_hex"])
        sc = schema["classes"][key]
        ck.eq(f"u17.native.{key}.schema.super", sc.get("super_type"), "BCS_ChobiCommand")
        ck.eq(f"u17.native.{key}.schema.total", sc.get("total_property_count"), 4)
        first_prop = sc["properties"][0] if sc.get("properties") else {}
        first_kind = first_prop.get("type", {}).get("kind")
        ck.eq(
            f"u17.native.{key}.schema.first_prop",
            [first_prop.get("name"), first_kind],
            spec["prop"],
        )
        native_facts[key] = {
            "ctor_va": hx(spec["ctor"]),
            "vtable_va": hx(spec["vtable"]),
            "ctor_store_va": hx(spec["store_va"]),
            "ctor_store_bytes": spec["store_hex"],
            "schema_first_property": spec["prop"],
        }
    facts["u17_native_defaults"] = native_facts

    # ------------------------------------------------ U17 event 060 check
    confirm = next((a for a in dec_assets if a["asset_path"] == CONFIRM_ASSET), None)
    ck.add("u17.event060.confirm_asset_present", confirm is not None)
    event_facts = {"confirm_asset": CONFIRM_ASSET}
    if confirm is not None:
        ck.eq("u17.event060.confirm_export_count", len(confirm["exports"]), 51)
        by_idx = {e["export_index"]: e for e in confirm["exports"]}
        expected_conditions = {
            10: ("BCS_ChobiCondition_DemoBuild", []),
            12: ("BCS_ChobiCondition_GameLevel", []),
            13: ("BCS_ChobiCondition_GameLevel", [["Value", 2]]),
            14: ("BCS_ChobiCondition_GameLevel", [["Value", 3]]),
            15: ("BCS_ChobiCondition_HasKey", [["KeyItemID", "KEY_GOLD"]]),
            16: ("BCS_ChobiCondition_HasKey", [["KeyItemID", "KEY_SILVER"]]),
            17: ("BCS_ChobiCondition_HasKey", [["KeyItemID", "KEY_GOLD"]]),
            18: ("BCS_ChobiCondition_HasKey", [["KeyItemID", "KEY_SILVER"]]),
            19: ("BCS_ChobiCondition_HasKey", [["KeyItemID", "KEY_GOLD"]]),
        }
        observed_conditions = {}
        for idx, (cls_name, prop_pairs) in expected_conditions.items():
            ex = by_idx[idx]
            actual_pairs = [[p["name"], p["value"]] for p in ex.get("properties", [])]
            observed_conditions[str(idx)] = {
                "name": ex["name"], "class_name": ex["class_name"], "properties": actual_pairs
            }
            ck.eq(f"u17.event060.cond{idx}.class", ex["class_name"], cls_name)
            ck.eq(f"u17.event060.cond{idx}.props", actual_pairs, prop_pairs, evidence="asset-side")
            expected_name = f"{cls_name}_1" if idx == 19 else f"{cls_name}_0"
            ck.eq(f"u17.event060.cond{idx}.name", ex["name"], expected_name)
        event_facts["conditions_10_19"] = observed_conditions

        # Case conditions/commands 20..24 recorded for context.
        event_facts["exports_10_24"] = [
            {
                "export_index": e["export_index"],
                "name": e["name"],
                "class_name": e["class_name"],
                "property_names": [p["name"] for p in e.get("properties", [])],
            }
            for e in confirm["exports"]
            if 10 <= e["export_index"] <= 24
        ]

        def script_path(ex):
            script_prop = props_map(ex).get("Script", {}).get("value", {})
            return (
                script_prop.get("instanced_struct", {})
                .get("properties", {})
                .get("Path")
            )

        expected_targets = {
            44: "/Game/Bacchus/EventScript/Event/EVENT_060/CS_EVENT_060_00.CS_EVENT_060_00",
            45: "/Game/Bacchus/EventScript/Event/EVENT_040/CS_EVENT_040_00.CS_EVENT_040_00",
            46: "/Game/Bacchus/EventScript/Event/EVENT_070/CS_EVENT_070_00.CS_EVENT_070_00",
            47: "/Game/Bacchus/EventScript/Event/EVENT_120/CS_EVENT_120_00.CS_EVENT_120_00",
            48: "/Game/Bacchus/EventScript/Search/CS_Search_FamTalk_Normal.CS_Search_FamTalk_Normal",
        }
        observed_targets = {}
        for idx, target in expected_targets.items():
            got = script_path(by_idx[idx])
            observed_targets[str(idx)] = got
            ck.eq(f"u17.event060.runscript{idx}", got, target, evidence="asset-side")
            ck.eq(f"u17.event060.runscript{idx}.class", by_idx[idx]["class_name"], "CBS_Command_RunScript")
        event_facts["runscript_targets"] = observed_targets

    decoded_paths = [a["asset_path"] for a in dec_assets]
    raw = load_json(root / "analysis/gameplay/event_scripts.json")
    raw_paths = [a["asset_path"] for a in raw["assets"]]
    ck.add("u17.event060.decoded_060_00_absent", not any(p.endswith("CS_EVENT_060_00") for p in decoded_paths))
    ck.add("u17.event060.raw_060_00_absent", not any(p.endswith("CS_EVENT_060_00") for p in raw_paths))
    hits_060_00 = [a["asset_path"] for a in dec_assets if "CS_EVENT_060_00" in json.dumps(a)]
    ck.eq("u17.event060.only_reference_asset", hits_060_00, [CONFIRM_ASSET], evidence="asset-side")
    hits_060_01_paths = [p for p in decoded_paths if p.endswith("CS_EVENT_060_01")]
    ck.eq(
        "u17.event060.decoded_060_01_present",
        hits_060_01_paths,
        ["/Game/Bacchus/EventScript/Event/EVENT_060/CS_EVENT_060_01"],
        evidence="asset-side",
    )
    ck.add(
        "u17.event060.raw_060_01_present",
        any(p.endswith("CS_EVENT_060_01") for p in raw_paths),
    )
    ev060 = next(
        (a for a in dec_assets if a["asset_path"].endswith("/EVENT_060/CS_EVENT_060_01")),
        None,
    )
    ck.add("u17.event060.event060_01_present", ev060 is not None)
    ev060_exports = len(ev060["exports"]) if ev060 else 0
    ck.eq("u17.event060.event060_01_export_count", ev060_exports, 33)
    ev060_keys = {}
    for idx, key in [(0, "EVE_060_010"), (1, "EVE_060_020"), (3, "EVE_060_050")]:
        exd = next((e for e in ev060["exports"] if e["export_index"] == idx), None) if ev060 else None
        txt = props_map(exd).get("Text", {}).get("value", {}) if exd else {}
        ev060_keys[str(idx)] = txt.get("key")
        ck.eq(f"u17.event060.event060_01_export{idx}_key", txt.get("key"), key, evidence="asset-side")
    event_facts["event060_01_export_count"] = ev060_exports
    event_facts["event060_01_dialogue_keys"] = ev060_keys

    ev070 = next((a for a in dec_assets if a["asset_path"].endswith("CS_EVENT_070_00")), None)
    ck.add("u17.event060.event070_present", ev070 is not None)
    ev070_entry = None
    if ev070 is not None:
        ck.add(
            "u17.event060.event070_refs_060_01",
            "CS_EVENT_060_01.CS_EVENT_060_01" in json.dumps(ev070),
        )
        ck.add(
            "u17.event060.event070_no_060_00",
            "CS_EVENT_060_00" not in json.dumps(ev070),
        )
        rs = next((e for e in ev070["exports"] if e["export_index"] == 43), None)
        ck.add("u17.event060.event070_export43_present", rs is not None)
        if rs is not None:
            sp = props_map(rs).get("Script", {}).get("value", {})
            path_val = sp.get("instanced_struct", {}).get("properties", {}).get("Path")
            ck.eq(
                "u17.event060.event070_export43_target",
                path_val,
                "/Game/Bacchus/EventScript/Event/EVENT_060/CS_EVENT_060_01.CS_EVENT_060_01",
                evidence="asset-side",
            )
            ev070_entry = {
                "export_index": 43,
                "name": rs["name"],
                "class_name": rs["class_name"],
                "target": path_val,
            }
        ex0 = next((e for e in ev070["exports"] if e["export_index"] == 0), None)
        ex0_text = props_map(ex0).get("Text", {}).get("value", {}) if ex0 else {}
        ck.eq(
            "u17.event060.event070_export0_key",
            ex0_text.get("key"),
            "EVE_060_000",
            evidence="asset-side",
        )
        event_facts["event070_export0_key"] = ex0_text.get("key")
    event_facts["event060_00_absent_from_inventory"] = True
    event_facts["event060_00_referenced_only_by"] = hits_060_00
    event_facts["event060_01_asset_path"] = "/Game/Bacchus/EventScript/Event/EVENT_060/CS_EVENT_060_01"
    event_facts["event070_runscript_to_060_01"] = ev070_entry
    facts["u17_event060"] = event_facts

    # ------------------------------------------- Unicorn vector: compare
    emu = MiniEmu()
    emu.map_image(img, 0x14448D000, 0x1000)
    rows = 0
    mismatches = []
    all_ran = True
    for op in range(8):
        for cur in range(-3, 7):
            for val in range(-3, 7):
                res = emu.run(
                    0x14448D300,
                    {
                        UC_X86_REG_RCX: op,
                        UC_X86_REG_RDX: cur & 0xFFFFFFFF,
                        UC_X86_REG_R8: val & 0xFFFFFFFF,
                        UC_X86_REG_RAX: 0xAA,
                    },
                )
                if not res["ok"]:
                    all_ran = False
                    mismatches.append(["error", op, cur, val, res.get("error")])
                    continue
                got = res["rax"] & 0xFF
                rows += 1
                if op == 0:
                    want = int(cur == val)
                elif op == 1:
                    want = int(cur != val)
                elif op == 2:
                    want = int(cur < val)
                elif op == 3:
                    want = int(cur <= val)
                elif op == 4:
                    want = int(cur > val)
                elif op == 5:
                    want = int(cur >= val)
                else:
                    want = 0
                if got != want:
                    mismatches.append([op, cur, val, got, want])
    ck.add("vectors.compare_helper.ran", all_ran, f"rows={rows} steps_cap=4096", "emulated")
    ck.eq(
        "vectors.compare_helper.truth_table",
        mismatches,
        [],
        evidence="emulated",
        detail=f"rows={rows} mismatches={len(mismatches)}",
    )
    sample_vectors = []
    for op, cur, val in [
        (0, 1, 1), (0, 1, 2), (1, 1, 2), (2, 1, 2), (3, 2, 2),
        (4, 3, 2), (5, 2, 2), (6, 1, 1), (7, 1, 1),
    ]:
        res = emu.run(
            0x14448D300,
            {
                UC_X86_REG_RCX: op,
                UC_X86_REG_RDX: cur & 0xFFFFFFFF,
                UC_X86_REG_R8: val & 0xFFFFFFFF,
                UC_X86_REG_RAX: 0xAA,
            },
        )
        sample_vectors.append([op, cur, val, res["rax"] & 0xFF if res["ok"] else None])
    facts["vectors"] = {
        "compare_helper": {
            "va": "0x14448d300",
            "rows": rows,
            "mismatches": mismatches,
            "domain": "op 0..7 x cur -3..6 x val -3..6 (800 vectors)",
            "sample": sample_vectors,
        }
    }

    # ------------------------------- Unicorn vectors: accessors/getters
    emu2 = MiniEmu()
    emu2.map_image(img, 0x1411FF000, 0x1000)
    data = 0x20002000
    emu2.map_bytes(data, b"\x00" * 0x200)
    r1 = emu2.run(0x1411FFC40, {UC_X86_REG_RCX: data})
    ck.add(
        "vectors.ftext_display_accessor.inline",
        r1["ok"] and r1["rax"] == data + 0x20,
        f"rax={hx(r1['rax'])} expected={hx(data + 0x20)} ok={r1['ok']}",
        "emulated",
    )
    shared = 0x20002100
    emu2.uc.mem_write(data + 0x30, struct.pack("<Q", shared))
    r2 = emu2.run(0x1411FFC40, {UC_X86_REG_RCX: data})
    ck.add(
        "vectors.ftext_display_accessor.shared",
        r2["ok"] and r2["rax"] == shared + 8,
        f"rax={hx(r2['rax'])} expected={hx(shared + 8)} ok={r2['ok']}",
        "emulated",
    )

    emu3 = MiniEmu()
    emu3.map_image(img, 0x1411F5000, 0x1000)
    emu3.map_bytes(0x148812000, b"\x00" * 0x1000)
    sdata = 0x20002000
    emu3.map_bytes(sdata, b"\x00" * 0x100)
    pair_cases = [
        (0, -1, -1, 0),
        (0, 0, -1, 1),
        (0, -1, 0, 1),
        (1, -1, -1, 0),
        (2, 0, 0, 0),
        (3, -1, -1, 0),
        (3, 5, 5, 1),
    ]
    pair_results = []
    pair_ok = True
    for mode, lo, hi, want in pair_cases:
        emu3.uc.mem_write(0x1488120AC, struct.pack("<I", mode))
        emu3.uc.mem_write(sdata + 0x18, struct.pack("<ii", lo, hi))
        res = emu3.run(0x1411F55C0, {UC_X86_REG_RCX: sdata, UC_X86_REG_RAX: 0xAA})
        got = (res["rax"] & 0xFF) if res["ok"] else None
        pair_results.append([mode, lo, hi, got, want])
        if not res["ok"] or got != want:
            pair_ok = False
    ck.add(
        "vectors.ftext_localization_gate",
        pair_ok,
        f"vectors={pair_results}",
        "emulated",
    )
    facts["vectors"]["ftext_display_accessor"] = {
        "va": "0x1411ffc40",
        "inline": {"rax": hx(r1["rax"]), "expected": hx(data + 0x20)},
        "shared": {"rax": hx(r2["rax"]), "expected": hx(shared + 8)},
    }
    facts["vectors"]["ftext_localization_gate"] = {
        "va": "0x1411f55c0",
        "global_mode_va": "0x1488120ac",
        "vectors": [
            {"mode": m, "pair_lo": lo, "pair_hi": hi, "got": got, "expected": want}
            for m, lo, hi, got, want in pair_results
        ],
    }

    emu4 = MiniEmu()
    emu4.map_image(img, 0x144487000, 0x1000)
    gdata = 0x20002000
    emu4.map_bytes(gdata, b"\x00" * 0x200)
    emu4.uc.mem_write(gdata + 0x180, struct.pack("<I", 0x12345678))
    rg = emu4.run(0x144487810, {UC_X86_REG_RCX: gdata, UC_X86_REG_RAX: 0})
    ck.add(
        "vectors.result_index_getter",
        rg["ok"] and rg["rax"] == 0x12345678,
        f"rax={hx(rg['rax'])} ok={rg['ok']}",
        "emulated",
    )
    qword_val = 0x1122334455667788
    out_ptr = gdata + 0x100
    emu4.uc.mem_write(gdata + 0x178, struct.pack("<Q", qword_val))
    rs = emu4.run(0x144487820, {UC_X86_REG_RCX: gdata, UC_X86_REG_RDX: out_ptr, UC_X86_REG_RAX: 0})
    stored = struct.unpack("<Q", emu4.uc.mem_read(out_ptr, 8))[0]
    ck.add(
        "vectors.selected_object_getter",
        rs["ok"] and rs["rax"] == out_ptr and stored == qword_val,
        f"rax={hx(rs['rax'])} stored={hx(stored)} ok={rs['ok']}",
        "emulated",
    )
    facts["vectors"]["result_index_getter"] = {"va": "0x144487810", "rax": hx(rg["rax"])}
    facts["vectors"]["selected_object_getter"] = {
        "va": "0x144487820", "stored": hx(stored), "rax": hx(rs["rax"])
    }

    # ------------------------------------------------ U16 asset-side data
    bar_raw_idx = next(i for i, a in enumerate(raw["assets"]) if a["asset_path"] == BAR_DRINK)
    bar_raw = raw["assets"][bar_raw_idx]
    raw_exports = bar_raw["script"]["exports"]
    bar_raw_ex = next(e for e in raw_exports if e["export_index"] == 31)
    payload_hex = bar_raw_ex["payload_hex"]
    payload = bytes.fromhex(payload_hex)
    ck.eq("u16.bar_raw.index", bar_raw_idx, 134)
    ck.eq("u16.bar_raw.package_size", bar_raw["package_size"], 16219)
    ck.eq(
        "u16.bar_raw.package_sha256",
        bar_raw["package_sha256"],
        "af7eb26af0aad552349846558d935e423296a213643ddc39748a035eb1e5704e",
    )
    ck.eq("u16.bar_raw.chunk_id", bar_raw["container_chunk"]["chunk_id"], "0x5f2067bb9dc54d73")
    ck.eq("u16.bar_raw.chunk_offset", bar_raw["container_chunk"]["logical_offset"], 396099584)
    ck.eq("u16.bar_raw.chunk_length", bar_raw["container_chunk"]["logical_length"], 16219)
    ck.eq("u16.setglass.raw_export_index", bar_raw_ex["export_index"], 31)
    ck.eq("u16.setglass.raw_name", bar_raw_ex["name"], "BCS_ChobiCommand_SetGlassLabel_1")
    ck.eq("u16.setglass.raw_class", bar_raw_ex["class_name"], "BCS_ChobiCommand_SetGlassLabel")
    ck.eq("u16.setglass.raw_class_path", bar_raw_ex["class_path"], "/Script/Bacchus.BCS_ChobiCommand_SetGlassLabel")
    ck.eq("u16.setglass.raw_class_raw", bar_raw_ex["class_raw"], "0x539bd6b4ca040e11")
    ck.eq("u16.setglass.raw_outer", bar_raw_ex["outer_export_index"], 96)
    ck.eq("u16.setglass.raw_serial_size", bar_raw_ex["serial_size"], 99)
    ck.eq("u16.setglass.raw_top_level_order", bar_raw_ex["top_level_order"], 31)
    ck.eq("u16.setglass.payload_len", len(payload), 99)


    def read_fstring(buf: bytes, off: int):
        n = struct.unpack_from("<i", buf, off)[0]
        raw_s = buf[off + 4 : off + 4 + n]
        return raw_s, off + 4 + n

    frame = payload[0:2]
    drink_id = struct.unpack_from("<I", payload, 2)[0]
    flags = struct.unpack_from("<I", payload, 6)[0]
    hist = struct.unpack_from("<b", payload, 10)[0]
    ns_raw, p = read_fstring(payload, 11)
    key_raw, p = read_fstring(payload, p)
    src_raw, p = read_fstring(payload, p)
    trailing = payload[p:]
    ns_str = ns_raw[:-1].decode("ascii")
    key_str = key_raw[:-1].decode("ascii")
    src_str = src_raw[:-1].decode("ascii")

    ck.eq("u16.payload.frame", frame.hex(), "0005")
    ck.eq("u16.payload.drink_id", drink_id, 10)
    ck.eq("u16.payload.ftext_flags", flags, 0)
    ck.eq("u16.payload.history_byte", hist, 0)
    ck.eq("u16.payload.namespace_len", len(ns_raw), 37)
    ck.eq("u16.payload.namespace", ns_str, NS)
    ck.eq("u16.payload.namespace_nul", ns_raw[-1:], b"\x00")
    ck.eq("u16.payload.key_len", len(key_raw), 33)
    ck.eq("u16.payload.key", key_str, KEY)
    ck.eq("u16.payload.source_len", len(src_raw), 2)
    ck.eq("u16.payload.source_raw", src_raw, b"1\x00")
    ck.eq("u16.payload.source", src_str, "1")
    ck.eq("u16.payload.key_is_md5_source", hashlib.md5(src_raw[:-1]).hexdigest(), key_str)
    ck.eq("u16.payload.trailing", trailing, b"\x00" * 4)
    ck.eq("u16.payload.parsed_len", p, 95)

    bar_dec_idx = next(i for i, a in enumerate(dec_assets) if a["asset_path"] == BAR_DRINK)
    bar_dec = dec_assets[bar_dec_idx]
    bar_dec_ex = next(e for e in bar_dec["exports"] if e["export_index"] == 31)
    dec_props = props_map(bar_dec_ex)
    ck.eq("u16.bar_dec.index", bar_dec_idx, 76)
    ck.eq("u16.setglass.dec_export_name", bar_dec_ex["name"], "BCS_ChobiCommand_SetGlassLabel_1")
    ck.eq("u16.setglass.dec_class", bar_dec_ex["class_name"], "BCS_ChobiCommand_SetGlassLabel")
    ck.eq("u16.setglass.dec_prop_names", list(dec_props.keys()), ["DrinkID", "Text"])
    ck.eq(
        "u16.setglass.dec_drink",
        (dec_props["DrinkID"]["type"], dec_props["DrinkID"]["value"]),
        ("IntProperty", 10),
    )
    expected_text_val = {
        "flags": 0,
        "history_type": "Base",
        "namespace": NS,
        "key": KEY,
        "source_string": "1",
        "localized_string": "1",
    }
    ck.eq(
        "u16.setglass.dec_text",
        (dec_props["Text"]["type"], dec_props["Text"]["value"]),
        ("TextProperty", expected_text_val),
        evidence="asset-side",
    )

    census = collections.Counter()
    base_locs = []

    def walk_ftext(value, loc):
        if isinstance(value, dict):
            if "history_type" in value:
                ht = value["history_type"]
                census[ht] += 1
                if ht == "Base":
                    base_locs.append(loc)
            for k, v in value.items():
                walk_ftext(v, loc + (k,))
        elif isinstance(value, list):
            for i, v in enumerate(value):
                walk_ftext(v, loc + (i,))

    for ai, asset in enumerate(dec_assets):
        for ex in asset["exports"]:
            walk_ftext(ex, (ai, ex["export_index"]))
    ck.eq("u16.ftext.census_total", sum(census.values()), 1108)
    ck.eq("u16.ftext.census_base", census["Base"], 1)
    ck.eq("u16.ftext.census_stringtable", census["StringTableEntry"], 1107)
    ck.eq("u16.ftext.unique_base_location", len(base_locs), 1)
    if base_locs:
        ck.eq("u16.ftext.base_at_bar_export31", list(base_locs[0][:2]), [76, 31])
    ck.eq("u16.ftext.dec_stats_base", dec["stats"].get("text_history:Base"), 1)
    ck.eq("u16.ftext.dec_stats_stringtable", dec["stats"].get("text_history:StringTableEntry"), 1107)

    text_dir = root / "analysis/gameplay/extracted/text"
    text_index = load_json(text_dir / "index.json")
    loc_files = sorted(text_dir.glob("DA_LocalizeTextData_*.json"))
    ck.eq("u16.loc.table_files", len(loc_files), 17)
    ck.eq("u16.loc.index_tables", len(text_index["tables"]), 17)
    ck.eq("u16.loc.total_keys", text_index["totalKeys"], 1447)
    ck.eq("u16.loc.language_count", len(text_index["languageOrder"]), 15)
    ck.eq("u16.loc.index_key_sum", sum(t["keyCount"] for t in text_index["tables"]), 1447)
    loc_entries = 0
    loc_hits = []
    loc_keys = set()
    for f in loc_files:
        raw_text = f.read_text(encoding="utf-8")
        if NS in raw_text or KEY in raw_text:
            loc_hits.append(f.name)
        j = json.loads(raw_text)
        loc_entries += len(j["entries"])
        for entry in j["entries"]:
            loc_keys.add(entry["key"])
    ck.eq("u16.loc.entry_total", loc_entries, 1447)
    ck.eq("u16.loc.key_set_size", len(loc_keys), 1447)
    ck.eq("u16.loc.namespace_key_hits", loc_hits, [], evidence="asset-side")
    ck.add("u16.loc.key_not_in_tables", KEY not in loc_keys, f"key={KEY}", "asset-side")

    validate_text = (root / "tools/gameplay/validate_extracted.py").read_text(encoding="utf-8")
    ck.add(
        "u16.validator.expected_missing_entry",
        '("event_scripts/search.json", "d313a61d-417b-7093-0a76-0580886f86a5", "c4ca4238a0b923820dcc509a6f75849b")'
        in validate_text,
        "EXPECTED_MISSING_TEXT_REFS entry",
        "asset-side",
    )
    decoder_text = (root / "tools/gameplay/event_script_decoder.py").read_text(encoding="utf-8")
    ck.add("u16.decoder.base_history_map", '0: "Base"' in decoder_text)
    ck.add("u16.decoder.base_branch", 'if hist_name == "Base":' in decoder_text)

    facts["u16_ftext_reference"] = {
        "asset": BAR_DRINK,
        "raw_inventory_index": bar_raw_idx,
        "raw_container_chunk": bar_raw["container_chunk"],
        "raw_package_size": bar_raw["package_size"],
        "raw_package_sha256": bar_raw["package_sha256"],
        "raw_export": {
            "export_index": 31,
            "name": bar_raw_ex["name"],
            "class_name": bar_raw_ex["class_name"],
            "class_path": bar_raw_ex["class_path"],
            "class_raw": bar_raw_ex["class_raw"],
            "outer_export_index": bar_raw_ex["outer_export_index"],
            "serial_size": bar_raw_ex["serial_size"],
            "top_level_order": bar_raw_ex["top_level_order"],
            "payload_hex": payload_hex,
        },
        "payload_parse": {
            "framing": frame.hex(),
            "drink_id": drink_id,
            "ftext_flags": flags,
            "history_byte": hist,
            "history_name": "Base",
            "namespace": ns_str,
            "key": key_str,
            "source_string": src_str,
            "source_raw_hex": src_raw.hex(),
            "trailing_zero_bytes": len(trailing),
            "md5_source_equals_key": hashlib.md5(src_raw[:-1]).hexdigest() == key_str,
            "total_bytes": len(payload),
        },
        "decoded": {
            "asset_index": bar_dec_idx,
            "export_index": 31,
            "export_name": bar_dec_ex["name"],
            "class_name": bar_dec_ex["class_name"],
            "properties": dec_props,
            "note": "localized_string='1' is decoder fallback output, not runtime evidence",
        },
        "ftext_census_in_126_decoded_scripts": {
            "total": sum(census.values()),
            "by_history_type": dict(census),
            "base_location": list(base_locs[0]) if base_locs else None,
        },
        "localization_tables": {
            "tables": len(loc_files),
            "total_keys": text_index["totalKeys"],
            "languages": len(text_index["languageOrder"]),
            "entries": loc_entries,
            "namespace_key_hits": loc_hits,
            "key_present": KEY in loc_keys,
        },
        "validator": {
            "tool": "tools/gameplay/validate_extracted.py",
            "expected_missing_text_ref": [
                "event_scripts/search.json",
                "d313a61d-417b-7093-0a76-0580886f86a5",
                "c4ca4238a0b923820dcc509a6f75849b",
            ],
        },
    }

    # ------------------------------------------- U16 FText exe internals
    ftext_facts = {
        "empty_ctor_va": "0x1411e5940",
        "base_history_ctor_va": "0x1411e1cb0",
        "history_vtable_va": "0x146942860",
        "history_size": 0x38,
        "history_initial_fields": {
            "qword_0x18": "-1 (id pair sentinel -1,-1)",
            "qword_0x20": 0,
            "qword_0x28": 0,
            "qword_0x30": 0,
            "refcount_dword_0x08": 0,
        },
        "read_switch_va": "0x141215520",
        "read_switch_table_va": "0x141215c78",
        "read_switch_cases": 13,
        "read_switch_case0_target": "0x1412159be",
        "display_accessor_slot": "0x28",
        "display_accessor_va": "0x1411ffc40",
        "emptiness_check_va": "0x141205d30",
        "display_refresh_va": "0x14120d0e0",
        "localization_id_gate_slot": "0xa8",
        "localization_id_gate_va": "0x1411f55c0",
        "wiring_caveat": (
            "0x141213a00 (vtable+0x78) is the Base/other-history payload reader invoked by "
            "the read switch; its full field-by-field copy of serialized namespace/key/source "
            "into the history object was not exhaustively traced. The verified accessor/gate "
            "chain below determines display-string and emptiness behavior."
        ),
    }
    ck.bytes(
        "u16.ftext.empty_ctor.bytes",
        img,
        0x1411E5940,
        "40534883ec20488bd9e832a5010048c70300000000488b0848890b4885c97406488b01"
        "ff5008488bc3c74308000000004883c4205bc3",
    )
    ck.call("u16.ftext.empty_ctor.global_empty", img, 0x1411E5949, 0x1411FFE80)
    ck.bytes("u16.ftext.empty_ctor.flags_zero", img, 0x1411E5969, "c7430800000000")
    ck.bytes("u16.ftext.base_ctor.alloc_size", img, 0x1411E1CB9, "b938000000")
    ck.call("u16.ftext.base_ctor.alloc", img, 0x1411E1CBE, 0x144D37810)
    ck.rip("u16.ftext.base_ctor.vtable", img, 0x1411E1CCE, "488d0d", 0x146942860)
    ck.bytes("u16.ftext.base_ctor.id_sentinel", img, 0x1411E1CE5, "48c74018ffffffff")
    ck.bytes("u16.ftext.base_ctor.store_out", img, 0x1411E1CF9, "488903")
    ck.bytes("u16.ftext.base_ctor.refcount", img, 0x1411E1CFC, "f0ff4008")

    vtable_checks = {
        0x00: 0x1411ED180,
        0x08: 0x1411EDE40,
        0x10: 0x14120FD30,
        0x28: 0x1411FFC40,
        0x50: 0x14118CC80,
        0x60: 0x141202740,
        0x78: 0x141213A00,
        0xA8: 0x1411F55C0,
        0xB0: 0x1412192C0,
    }
    vtable_obs = {}
    for off, want in vtable_checks.items():
        got = img.qword(0x146942860 + off)
        vtable_obs[hx(off)] = hx(got)
        ck.eq(f"u16.ftext.vtable.{hx(off)}", got, want)
    ftext_facts["vtable_slots"] = vtable_obs

    ck.bytes("u16.ftext.read_switch.cmp", img, 0x1412159A2, "83f80c")
    ck.bytes("u16.ftext.read_switch.ja", img, 0x1412159A5, "0f87b2010000")
    ck.rip("u16.ftext.read_switch.base", img, 0x1412159AB, "488d15", 0x140000000)
    switch_table = [
        0x140000000 + img.dword(0x141215C78 + i * 4) for i in range(13)
    ]
    expected_switch = [
        0x1412159BE, 0x141215A5E, 0x141215A6C, 0x141215A7A, 0x141215A88,
        0x141215A96, 0x141215AA4, 0x141215AB2, 0x141215AC0, 0x141215ACE,
        0x141215ADC, 0x141215AEA, 0x141215AF8,
    ]
    ck.eq(
        "u16.ftext.read_switch.table",
        switch_table,
        expected_switch,
        detail=f"targets={[hx(x) for x in switch_table]}",
    )
    ck.bytes("u16.ftext.read_switch.case0_setup", img, 0x1412159BE, "488d4d60")
    ck.call("u16.ftext.read_switch.case0_ctor", img, 0x1412159C2, 0x1411E1CB0)
    ftext_facts["read_switch_targets"] = [hx(x) for x in switch_table]

    ck.bytes("u16.ftext.display_accessor.bytes", img, 0x1411FFC40,
             "488b51304883c1204885d2488d4208480f44c1c3")
    ck.bytes("u16.ftext.slot50.identity", img, 0x14118CC80, "488bc1c3")
    ck.bytes("u16.ftext.slot60.bytes", img, 0x141202740,
             "488b4118488902488bc2c3")
    ck.bytes(
        "u16.ftext.emptiness.bytes",
        img,
        0x141205D30,
        "40534883ec20488bd9e8a2730000488b0b488b01ff5028837808010f9ec04883c4205bc3",
    )
    ck.call("u16.ftext.emptiness.refresh", img, 0x141205D39, 0x14120D0E0)
    ck.bytes("u16.ftext.emptiness.vtable28", img, 0x141205D44, "ff5028")
    ck.bytes("u16.ftext.emptiness.len_le_1", img, 0x141205D47, "83780801")
    ck.bytes("u16.ftext.emptiness.setle", img, 0x141205D4B, "0f9ec0")

    ck.bytes("u16.ftext.refresh.head", img, 0x14120D0E0,
             "4883ec38488b094885c90f8420010000")
    ck.bytes("u16.ftext.refresh.call_slot50", img, 0x14120D0F8, "ff5050")
    ck.bytes("u16.ftext.refresh.load_slot_a8", img, 0x14120D101, "488b91a8000000")
    ck.bytes("u16.ftext.refresh.call_slot_a8", img, 0x14120D10B, "ffd2")
    ck.bytes("u16.ftext.refresh.if_false_return", img, 0x14120D10F, "0f84f6000000")
    ck.call("u16.ftext.refresh.manager", img, 0x14120D12E, 0x1411FE4F0)
    ck.bytes("u16.ftext.refresh.lookup_rcx", img, 0x14120D16E, "498d8fc8000000")
    ck.call("u16.ftext.refresh.lookup", img, 0x14120D178, 0x1411FB2A0)
    ck.bytes("u16.ftext.refresh.id_lo", img, 0x14120D162, "837d00ff")
    ck.bytes("u16.ftext.refresh.id_hi", img, 0x14120D168, "837d04ff")
    ck.bytes("u16.ftext.refresh.cmp_word0", img, 0x14120D1C0, "6644397710")
    ck.bytes("u16.ftext.refresh.cmp_word1", img, 0x14120D1C7, "66397712")
    ck.bytes("u16.ftext.refresh.call_slot_b0", img, 0x14120D1DC, "ff90b0000000")

    ck.bytes(
        "u16.ftext.id_gate.bytes",
        img,
        0x1411F55C0,
        "8b15e6ca610785d2740a83ea01740583fa01740c837918ff750983791cff7503"
        "32c0c3b001c3",
    )
    ck.rip("u16.ftext.id_gate.global_mode", img, 0x1411F55C0, "8b15", 0x1488120AC)
    ftext_facts["resolution_chain"] = {
        "display_string": (
            "vtable+0x28 (0x1411ffc40): if [obj+0x30]!=0 return [obj+0x30]+8 (shared "
            "localized FString), else return obj+0x20 (inline FString)."
        ),
        "emptiness": (
            "0x141205d30: refresh(obj via 0x14120d0e0), get display FString via "
            "vtable+0x28, return (length_field <= 1)."
        ),
        "localization_refresh_gate": (
            "0x14120d0e0: if [FText]==0 return; call slot+0x50 -> obj; call slot+0xa8 "
            "(0x1411f55c0); if false return; else look up id pair [obj+0x18] in manager "
            "table via 0x1411fb2a0(manager+0xc8,&pair) and update cached text ids."
        ),
        "id_gate": (
            "0x1411f55c0: mode 2 -> false; mode 0/1/other -> true iff [obj+0x18..0x1f] "
            "!= (-1,-1). Base-history ctor initialises [obj+0x18]=-1."
        ),
        "base_ftext_serialized": {
            "history_byte": 0,
            "history_name": "Base",
            "namespace": NS,
            "key": KEY,
            "source_string": "1",
        },
        "label_nonempty_result": (
            "With namespace/key absent from all 17 localization tables (0 hits), no localized "
            "string exists; inline source string '1' has FString length 2 (incl. NUL), so "
            "0x141205d30 returns false and HasGlassLabel (xor al,1) returns true."
        ),
    }
    facts["u16_ftext_exe"] = ftext_facts

    # ---------------------------------- U16 SetGlassLabel command class
    sg_schema = schema["classes"]["BCS_ChobiCommand_SetGlassLabel"]
    ck.eq("u16.setglass.schema.super", sg_schema.get("super_type"), "BCS_ChobiCommand")
    ck.eq("u16.setglass.schema.own", sg_schema.get("own_property_count"), 2)
    ck.eq("u16.setglass.schema.total", sg_schema.get("total_property_count"), 5)
    sg_props = [(p["name"], p["type"]["kind"]) for p in sg_schema["properties"]]
    expected_sg_props = [
        ("DrinkID", "IntProperty"),
        ("Text", "TextProperty"),
        ("RequiredContextClass", "ClassProperty"),
        ("ActiveInstance", "WeakObjectProperty"),
        ("TimerWorld", "WeakObjectProperty"),
    ]
    ck.eq("u16.setglass.schema.props", sg_props, expected_sg_props)

    sg_class = find_class(classes, "native_classes", "BCS_ChobiCommand_SetGlassLabel")
    ck.add("u16.setglass.classes_entry", sg_class is not None)
    if sg_class:
        refl = sg_class.get("reflection", {})
        ck.eq("u16.setglass.classes.record_name", sg_class.get("record_name"), "UBCS_ChobiCommand_SetGlassLabel")
        ck.eq("u16.setglass.classes.module", sg_class.get("module"), "/Script/Bacchus")
        ck.eq("u16.setglass.classes.parent", sg_class.get("parent"), "BCS_ChobiCommand")
        ck.eq("u16.setglass.classes.registration", refl.get("registration_func_va"), "0x144cd8a30")
        ck.eq("u16.setglass.classes.record_offset", refl.get("record_file_offset"), "0x7865600")
        ck.eq("u16.setglass.classes.class_slot", refl.get("class_slot_va"), "0x148afb838")

    ck.eq("u16.setglass.exename", img.u16(0x14787D4E0, 48), "BCS_ChobiCommand_SetGlassLabel")
    ck.eq("u16.setglass.module_str", img.u16(0x1478458C0, 32), "/Script/Bacchus")
    ck.rip("u16.setglass.reg.slot", img, 0x144CD8A3F, "488b05", 0x148AFB838)
    ck.rip("u16.setglass.reg.name", img, 0x144CD8A6F, "488d15", 0x14787D4E0)
    ck.rip("u16.setglass.reg.module", img, 0x144CD8A81, "488d0d", 0x1478458C0)
    ck.bytes(
        "u16.setglass.ctor.bytes",
        img,
        0x144D6D7C0,
        "40534883ec20488bd9e8628bfeff488d0523fab002c7839800000000000000"
        "488d8ba0000000488903e8528147fc488bc34883c4205bc3",
    )
    ck.call("u16.setglass.ctor.parent", img, 0x144D6D7C9, 0x144D56330)
    ck.rip("u16.setglass.ctor.vtable", img, 0x144D6D7CE, "488d05", 0x14787D1F8)
    ck.bytes("u16.setglass.ctor.drinkid_default", img, 0x144D6D7D5, "c7839800000000000000")
    ck.call("u16.setglass.ctor.text_empty", img, 0x144D6D7E9, 0x1411E5940)

    facts["u16_setglasslabel"] = {
        "command_class": {
            "name": "BCS_ChobiCommand_SetGlassLabel",
            "module": "/Script/Bacchus",
            "parent": "BCS_ChobiCommand",
            "reflection": sg_class.get("reflection") if sg_class else None,
            "schema": {
                "super_type": sg_schema.get("super_type"),
                "own_property_count": sg_schema.get("own_property_count"),
                "total_property_count": sg_schema.get("total_property_count"),
                "properties": [
                    {"index": p["index"], "name": p["name"], "type": p["type"]}
                    for p in sg_schema["properties"]
                ],
            },
            "ctor_va": "0x144d6d7c0",
            "vtable_va": "0x14787d1f8",
            "layout": {
                "DrinkID": {"offset": "0x98", "size": 4, "default": 0},
                "Text": {"offset": "0xa0", "size": 16, "default": "empty FText via 0x1411e5940"},
            },
        },
        "evidence_classes": {"ctor": "static", "payload": "asset-side"},
    }

    # --------------------------------------------- U16 BCS_Glass label path
    glass_class = find_class(classes, "native_classes", "BCS_Glass")
    ck.add("u16.glass.classes_entry", glass_class is not None)
    if glass_class:
        grefl = glass_class.get("reflection", {})
        ck.eq("u16.glass.classes.record_name", glass_class.get("record_name"), "ABCS_Glass")
        ck.eq("u16.glass.classes.module", glass_class.get("module"), "/Script/Bacchus")
        ck.eq("u16.glass.classes.parent", glass_class.get("parent"), "Actor")
        ck.eq("u16.glass.classes.registration", grefl.get("registration_func_va"), "0x144d08730")
        ck.eq("u16.glass.classes.record_offset", grefl.get("record_file_offset"), "0x78cbe40")
        ck.eq("u16.glass.classes.class_slot", grefl.get("class_slot_va"), "0x148afd698")
    ck.eq("u16.glass.exename", img.u16(0x1479077F0, 16), "BCS_Glass")
    ck.rip("u16.glass.reg.slot", img, 0x144D0873F, "488b05", 0x148AFD698)
    ck.rip("u16.glass.reg.name", img, 0x144D0877E, "488d15", 0x1479077F0)

    ck.bytes(
        "u16.glass.ctor.bytes",
        img,
        0x144DC4080,
        "40534883ec20488bd9e8f28062fd488d056b2fb402c683b002000000488903"
        "488d8bb8020000488d05ab36b402488983a8020000e8871842fc33c0"
        "c783c802000000004041806332fd488983d0020000488983d8020000"
        "488983e0020000488983f0020000488983f802000048898300030000"
        "48898308030000488bc3c783cc0200000000104148c783e80200000000803f"
        "4883c4205bc3",
    )
    ck.call("u16.glass.ctor.parent", img, 0x144DC4089, 0x1423EC180)
    ck.rip("u16.glass.ctor.vtable", img, 0x144DC408E, "488d05", 0x147907000)
    ck.rip("u16.glass.ctor.delegate_field", img, 0x144DC40A6, "488d05", 0x147907758)
    ck.call("u16.glass.ctor.label_empty", img, 0x144DC40B4, 0x1411E5940)
    ck.bytes("u16.glass.ctor.float_12", img, 0x144DC40BB, "c783c802000000004041")
    ck.bytes("u16.glass.ctor.byte32_clear", img, 0x144DC40C5, "806332fd")
    ck.bytes("u16.glass.ctor.float_9", img, 0x144DC40FD, "c783cc02000000001041")
    ck.bytes("u16.glass.ctor.qword_1f", img, 0x144DC4107, "48c783e80200000000803f")

    glass_table = []
    for i in range(8):
        rec = 0x147907770 + i * 16
        name_ptr = img.qword(rec)
        fn = img.qword(rec + 8)
        glass_table.append([img.ascii_z(name_ptr, 40), hx(fn)])
    expected_glass_table = [
        ["ApplyWideNumber", "0x144d1c220"],
        ["CloseFromPlayer", "0x144cf70c0"],
        ["Deselect", "0x144d1d8d0"],
        ["HasGlassLabel", "0x144d22d30"],
        ["IsSelectedByDrinker", "0x144d23e40"],
        ["OpenToPlayer", "0x144d26010"],
        ["Select", "0x144d27870"],
        ["SetGlassLabel", "0x144d28800"],
    ]
    ck.eq("u16.glass.native_table", glass_table, expected_glass_table, detail=str(glass_table))

    # SetGlassLabel thunk 0x144d28800
    ck.bytes("u16.setglass.thunk.head", img, 0x144D28800,
             "48895c24084889742418574883ec30")
    ck.bytes("u16.setglass.thunk.local_init", img, 0x144D28815, "488d4c2420")
    ck.call("u16.setglass.thunk.local_empty", img, 0x144D2881A, 0x1411E5940)
    ck.bytes("u16.setglass.thunk.arg_field20", img, 0x144D2882C, "48397b20")
    ck.bytes("u16.setglass.thunk.arg_field18", img, 0x144D28832, "488b5318")
    ck.call("u16.setglass.thunk.resolve_arg1", img, 0x144D2883B, 0x1414D5550)
    ck.bytes("u16.setglass.thunk.arg_field88", img, 0x144D28842, "4c8b8388000000")
    ck.call("u16.setglass.thunk.resolve_arg2", img, 0x144D28859, 0x1414D5580)
    ck.bytes("u16.setglass.thunk.pick_text", img, 0x144D2885E, "488b4338")
    ck.bytes("u16.setglass.thunk.cmovne", img, 0x144D2886D, "480f45d0")
    ck.call("u16.setglass.thunk.internal_setter", img, 0x144D28883, 0x144DC4C20)
    ck.bytes("u16.setglass.thunk.release_local", img, 0x144D2889A, "ff5010")

    # internal setter 0x144dc4c20
    ck.bytes(
        "u16.glass.setter.head",
        img,
        0x144DC4C20,
        "48895c2410488974241848897c242041564883ec20",
    )
    ck.bytes("u16.glass.setter.new_ptr", img, 0x144DC4C3B, "488b0a")
    ck.bytes("u16.glass.setter.old_label", img, 0x144DC4C3E, "488bbeb8020000")
    ck.bytes("u16.glass.setter.store_label", img, 0x144DC4C4A, "48898eb8020000")
    ck.bytes("u16.glass.setter.new_flags", img, 0x144DC4C6F, "418b4608")
    ck.bytes("u16.glass.setter.store_flags", img, 0x144DC4C7A, "8986c0020000")
    ck.call("u16.glass.setter.refresh", img, 0x144DC4C80, 0x141205D30)
    ck.bytes("u16.glass.setter.widget_ptr", img, 0x144DC4C89, "488b8ed0020000")
    ck.call("u16.glass.setter.widget_update", img, 0x144DC4C9A, 0x14270C410)
    ck.jmp("u16.glass.setter.notify", img, 0x144DC4CBE, 0x144D194E0)

    # HasGlassLabel thunk 0x144d22d30
    ck.bytes(
        "u16.glass.has_label.bytes",
        img,
        0x144D22D30,
        "40534883ec20488b42204533c94885c0498bd8410f95c14881c1b80200004c03c8"
        "4c894a20e8d62f4efc340188034883c4205bc3",
    )
    ck.bytes("u16.glass.has_label.label_offset", img, 0x144D22D47, "4881c1b8020000")
    ck.call("u16.glass.has_label.emptiness", img, 0x144D22D55, 0x141205D30)
    ck.bytes("u16.glass.has_label.invert", img, 0x144D22D5A, "3401")
    ck.bytes("u16.glass.has_label.store_result", img, 0x144D22D5C, "8803")

    # label-changed notify 0x144d194e0
    ck.bytes("u16.glass.notify.head", img, 0x144D194E0,
             "48895c24104889742418574883ec30")
    ck.call("u16.glass.notify.local_empty", img, 0x144D194FA, 0x1411E5940)
    ck.rip("u16.glass.notify.global_delegate", img, 0x144D19535, "488b15", 0x148AFE618)
    ck.call("u16.glass.notify.delegate_helper", img, 0x144D19540, 0x1414CA620)
    ck.bytes("u16.glass.notify.dispatch_slot", img, 0x144D19550, "4c8b8950020000")
    ck.bytes("u16.glass.notify.call_slot", img, 0x144D1955A, "41ffd1")
    ck.eq("u16.glass.notify.delegate_name", img.u16(0x1478FBE88, 32), "OnGlassLabelChanged")

    facts["u16_setglasslabel"]["glass_class"] = {
        "name": "BCS_Glass",
        "module": "/Script/Bacchus",
        "parent": "Actor",
        "reflection": glass_class.get("reflection") if glass_class else None,
        "vtable_va": "0x147907000",
        "ctor_va": "0x144dc4080",
        "label_ftext_offset": "0x2b8",
        "label_flags_offset": "0x2c0",
        "widget_ptr_offset": "0x2d0",
        "delegate_field_offset": "0x2a8",
        "delegate_field_initial": "0x147907758",
        "ctor_float_0x2c8": "12.0f (0x41400000)",
        "ctor_float_0x2cc": "9.0f (0x41100000)",
        "ctor_qword_0x2e8": "0x3f800000",
        "native_table_va": "0x147907770",
        "native_table": [
            {"name": name, "func": fn} for name, fn in glass_table
        ],
        "set_label_thunk_va": "0x144d28800",
        "internal_setter_va": "0x144dc4c20",
        "has_label_thunk_va": "0x144d22d30",
        "label_notify_va": "0x144d194e0",
        "label_notify_global_va": "0x148afe618",
        "label_notify_name": "OnGlassLabelChanged",
        "set_label_behavior": (
            "0x144d28800: creates an empty local FText (0x1411e5940), resolves/normalises the "
            "incoming text argument via 0x1414d5550/0x1414d5580, calls internal setter "
            "0x144dc4c20(glass, text), then releases the local FText via vtable+0x10."
        ),
        "internal_setter_behavior": (
            "0x144dc4c20: stores FText ptr at [glass+0x2b8], AddRef new / Release old, copies "
            "flags dword to [glass+0x2c0], calls 0x141205d30(&Label); if not empty and "
            "[glass+0x2d0]!=0 calls 0x14270c410(widget,0,1); tail-jumps to 0x144d194e0."
        ),
        "has_label_behavior": (
            "0x144d22d30: updates out-refcount, calls 0x141205d30(&Label@+0x2b8), xor al,1, "
            "stores bool to [r8] -> HasGlassLabel == !emptiness(Label)."
        ),
    }

    # --------------------------------------------------------- finalize
    facts["inputs"]["data_files"] = {
        "analysis/gameplay/event_scripts.json": file_sha256(
            root / "analysis/gameplay/event_scripts.json"
        ),
        "analysis/gameplay/event_scripts_decoded.json": file_sha256(dec_path),
        "analysis/gameplay/event_command_schema.json": file_sha256(
            root / "analysis/gameplay/event_command_schema.json"
        ),
        "analysis/gameplay/classes.json": file_sha256(
            root / "analysis/gameplay/classes.json"
        ),
    }
    failed = [c for c in ck.items if not c["ok"]]
    facts["checks"] = {
        "total": len(ck.items),
        "passed": len(ck.items) - len(failed),
        "failed": len(failed),
        "items": ck.items,
    }
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(
        json.dumps(facts, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    print(
        f"p41 agent-47 probe: {len(ck.items) - len(failed)}/{len(ck.items)} checks passed; "
        f"wrote {out_path} ({out_path.stat().st_size} bytes)"
    )
    if failed:
        for item in failed:
            print(f"FAIL {item['id']}: {item['detail']}")
        return 1
    if args.check:
        for item in ck.items:
            print(f"PASS {item['id']} [{item['evidence']}] {item['detail']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
