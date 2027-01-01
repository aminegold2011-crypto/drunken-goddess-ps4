#!/usr/bin/env python3
"""p17 helper (agent-2): close p09 schema/layout unknowns U11, U12, U9, U2.

The tool emits derived metadata only (property names/types/offsets and the
instruction addresses/bytes that prove each offset).  It never emits raw game
bytes, assets, or code sections.

Ground truth:
  * UClass property names/types/order/super chains: regenerated .usmap dumped
    by tools/gameplay/p17_agent2_schema_dump (see analysis/gameplay/
    p17_agent2_usmap_schema.json; usmap sha256 d43af4f5...ad0de).
  * Property offsets/defaults: capstone disassembly of the shipping exe
    constructors (pdata-bounded), cross-checked against the usmap declaration
    order and, where available, handler read offsets from p09.

Modes:
  --build   requires the shipping exe + pefile + capstone; re-derives the JSON.
  --check   stdlib-only; validates the committed JSON against committed sources.
"""
from __future__ import annotations

import argparse
import hashlib
import io
import json
import os
import struct
import sys

REPO = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

EXE_DEFAULT = r"C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe"
EXPECTED_EXE_SHA256 = "9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082"
EXPECTED_USMAP_SHA256 = "d43af4f51953947968efc9240a9eb132e35e58495910d6eb671f879fc08ad0de"

UMP_JSON = os.path.join(REPO, "analysis", "gameplay", "p17_agent2_usmap_schema.json")
REC_JSON = os.path.join(REPO, "analysis", "gameplay", "eventscript_vm_recovered.json")
INP_JSON = os.path.join(REPO, "analysis", "gameplay", "eventscript_vm_inputs.json")
OUT_JSON = os.path.join(REPO, "analysis", "gameplay", "p17_agent2_layout_closure.json")

SCHEMA_ID = "dgps4.p17_agent2_layout_closure/1"

# Base class constructors independently disassembled for this closure.
CBS_COMMAND_DIALOGUE_CTOR = 0x14448E1E0
BCS_SUBLEVELBASE_CTOR = 0x144D6FB20
BCS_BASE_CTOR = 0x144D56330
CBS_CONDITION_CTOR = 0x14447E970
BCS_CONDITION_CTOR = 0x144CE1EF0

# Exe .rdata reflection descriptor for BCS_ChobiCommand_Dialogue.VoiceComponent:
# qword at +0x30 encodes (offset << 16) | 1 -> 0xd0.  See build checks.
VOICE_COMPONENT_DESCRIPTOR_VA = 0x14783EAB0
VOICE_COMPONENT_EXPECTED_OFFSET = 0xD0

# The 7 classes named in p09 U11 (5 dialogue + 2 sublevel) and their missing
# property pairs.  Base declaring classes are included for resolution.
U11_DIALOGUE_BASE = "CBS_Command_Dialogue"
U11_DIALOGUE_CLASSES = [
    "BCS_ChobiCommand_AcceptDialogue",
    "BCS_ChobiCommand_ChoiceDialogue",
    "BCS_ChobiCommand_Dialogue",
    "BCS_ChobiCommand_DialogueNoVoice",
    "BCS_ChobiCommand_VoiceSyncDialogue",
]
U11_SUBLEVEL_BASE = "BCS_ChobiCommand_SubLevelBase"
U11_SUBLEVEL_CLASSES = [
    "BCS_ChobiCommand_HideSubLevel",
    "BCS_ChobiCommand_ShowSubLevel",
]
U11_EXPECTED_PROPERTY_OFFSETS = {
    ("CBS_Command_Dialogue", "Speaker"): 0x80,
    ("CBS_Command_Dialogue", "Text"): 0x88,
    (U11_SUBLEVEL_BASE, "Level"): 0x98,
    (U11_SUBLEVEL_BASE, "Wait"): 0xA8,
    (U11_SUBLEVEL_BASE, "MaxWaitSeconds"): 0xAC,
}
U11_EXPECTED_MISSING_PAIRS = (
    [(n, "Speaker") for n in U11_DIALOGUE_CLASSES]
    + [(n, "Text") for n in U11_DIALOGUE_CLASSES]
    + [(n, p) for n in U11_SUBLEVEL_CLASSES for p in ("Level", "Wait", "MaxWaitSeconds")]
)

CONDITION_BASE_OFFSETS = {"bNegate": 0x28, "ActiveInstance": 0x2C}
CONDITION_OWN_START = 0x38
CONDITION_BASE_SIZE = 0x38

CBS_CONDITION_U9 = [
    "CBS_Condition_ArgTag",
    "CBS_Condition_Bool",
    "CBS_Condition_Random",
    "CBS_Condition_ResultTag",
]

# Packed sizes calibrated from shipping-exe constructors (see report).
STRUCT_SIZES = {
    "GameplayTag": (8, 8),
    "InstancedStruct": (16, 8),
    "Vector": (24, 8),
    "Rotator": (24, 8),
    "Color": (4, 4),
    "Vector2D": (16, 8),
}
TYPE_SIZES = {
    "BoolProperty": (1, 1),
    "ByteProperty": (1, 1),
    "IntProperty": (4, 4),
    "UInt32Property": (4, 4),
    "FloatProperty": (4, 4),
    "NameProperty": (8, 8),
    "ObjectProperty": (8, 8),
    "ClassProperty": (8, 8),
    "WeakObjectProperty": (8, 8),
    "StrProperty": (16, 8),
    "TextProperty": (16, 8),
    "ArrayProperty": (16, 8),
}


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_file(path: str) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def load_json(path: str):
    with io.open(path, "r", encoding="utf-8") as fh:
        return json.load(fh)


def align_up(v: int, a: int) -> int:
    return (v + a - 1) // a * a


def prop_size_align(t: dict):
    kind = t.get("kind")
    if kind == "EnumProperty":
        inner = t.get("inner") or {}
        if inner.get("kind") in (None, "ByteProperty"):
            return (1, 1)
        raise ValueError(f"unsupported enum inner type: {t}")
    if kind == "StructProperty":
        s = t.get("struct")
        if s in STRUCT_SIZES:
            return STRUCT_SIZES[s]
        raise ValueError(f"unsupported struct type: {t}")
    if kind in TYPE_SIZES:
        return TYPE_SIZES[kind]
    raise ValueError(f"unsupported property type: {t}")


def pack_layout(own_props, start: int, end_align: int = 8):
    cur = start
    out = []
    for p in own_props:
        size, align = prop_size_align(p["type"])
        cur = align_up(cur, align)
        out.append({"name": p["name"], "type": p["type"], "offset": cur, "size": size, "align": align})
        cur += size
    return out, align_up(cur, end_align)


def type_brief(t: dict) -> str:
    k = t.get("kind")
    if k == "StructProperty":
        return f"StructProperty({t.get('struct')})"
    if k == "EnumProperty":
        return f"EnumProperty({t.get('enum')})"
    return k


def schema_entry(cls: dict) -> dict:
    def clean_props(props, with_inherited):
        out = []
        for p in props:
            e = {"index": p["index"], "name": p["name"], "type": p["type"]}
            if with_inherited and "inherited" in p:
                e["inherited"] = p["inherited"]
            out.append(e)
        return out

    return {
        "mapped": True,
        "super_type": cls.get("super_type"),
        "mapping_chain": list(cls.get("mapping_chain", [])),
        "own_property_count": len(cls.get("own_properties", [])),
        "total_property_count": len(cls.get("properties", [])),
        "own_properties": clean_props(cls.get("own_properties", []), False),
        "properties": clean_props(cls.get("properties", []), True),
        "schema_source": "analysis/gameplay/p17_agent2_usmap_schema.json",
    }


# ---------------------------------------------------------------------------
# Exe analysis (capstone + pefile), only imported in --build mode
# ---------------------------------------------------------------------------
class ExeAnalyzer:
    def __init__(self, exe_path: str):
        import capstone
        import pefile

        self.capstone = capstone
        with open(exe_path, "rb") as fh:
            self.data = fh.read()
        self.sha256 = sha256_bytes(self.data)
        if self.sha256 != EXPECTED_EXE_SHA256:
            raise SystemExit(f"shipping exe sha256 mismatch: {self.sha256} != {EXPECTED_EXE_SHA256}")
        self.pe = pefile.PE(data=self.data, fast_load=True)
        self.pe.parse_data_directories(
            directories=[pefile.DIRECTORY_ENTRY["IMAGE_DIRECTORY_ENTRY_EXCEPTION"]]
        )
        self.image_base = self.pe.OPTIONAL_HEADER.ImageBase
        self.sections = [
            (
                s.VirtualAddress,
                s.Misc_VirtualSize,
                s.PointerToRawData,
                s.SizeOfRawData,
                s.Name.rstrip(b"\0"),
            )
            for s in self.pe.sections
        ]
        self.pdata = {
            e.struct.BeginAddress + self.image_base: e.struct.EndAddress + self.image_base
            for e in self.pe.DIRECTORY_ENTRY_EXCEPTION
        }
        self.md = capstone.Cs(capstone.CS_ARCH_X86, capstone.CS_MODE_64)
        self.md.detail = True
        # fast section lookup baked
        self._text_ranges = []
        for vaddr, vsize, raw, rlen, name in self.sections:
            if name == b".text":
                self._text_ranges.append((vaddr, vsize))

    def va_to_off(self, va: int):
        rva = va - self.image_base
        for vaddr, vsize, raw, rlen, _name in self.sections:
            if vaddr <= rva < vaddr + max(vsize, rlen):
                if rva - vaddr < rlen:
                    return raw + (rva - vaddr)
                return None
        return None

    def read(self, va: int, n: int):
        off = self.va_to_off(va)
        if off is None:
            return None
        return self.data[off:off + n]

    def dis_func(self, va: int):
        end = self.pdata.get(va)
        if end is None:
            for b, e in self.pdata.items():
                if b <= va < e:
                    end = e
                    break
        if end is None:
            end = va + 0x200
        code = self.read(va, end - va)
        if code is None:
            raise ValueError(f"cannot read code at {va:#x}")
        out = []
        for ins in self.md.disasm(code, va):
            out.append(ins)
            if ins.mnemonic.startswith("ret") or ins.mnemonic == "int3":
                break
        return out

    def analyze_ctor(self, va: int) -> dict:
        """Extract stores/lea-member-calls of a constructor (this == first arg)."""
        x86 = self.capstone.x86
        insns = self.dis_func(va)

        def norm(reg_id: int) -> str:
            rn = self.md.reg_name(reg_id)
            table = {
                "eax": "rax", "ax": "rax", "al": "rax", "ah": "rax",
                "ebx": "rbx", "bx": "rbx", "bl": "rbx", "bh": "rbx",
                "ecx": "rcx", "cx": "rcx", "cl": "rcx", "ch": "rcx",
                "edx": "rdx", "dx": "rdx", "dl": "rdx", "dh": "rdx",
                "esi": "rsi", "si": "rsi", "sil": "rsi",
                "edi": "rdi", "di": "rdi", "dil": "rdi",
                "ebp": "rbp", "bp": "rbp", "bpl": "rbp",
                "esp": "rsp", "sp": "rsp", "spl": "rsp",
            }
            if rn in table:
                return table[rn]
            if rn.startswith("r") and rn[-1:] in ("d", "w", "b") and rn[1:-1].isdigit():
                return rn[:-1]
            return rn

        this_regs = {"rcx"}
        zero_regs = set()
        stores = []
        member_calls = []
        calls = []
        pending_rcx = None

        for ins in insns:
            ops = ins.operands
            # copy propagation
            if ins.mnemonic == "mov" and len(ops) == 2 and ops[0].type == x86.X86_OP_REG and ops[1].type == x86.X86_OP_REG:
                dst = norm(ops[0].reg)
                src = norm(ops[1].reg)
                if src in this_regs:
                    this_regs.add(dst)
                elif dst in this_regs and dst != "rcx":
                    this_regs.discard(dst)
                if src in zero_regs:
                    zero_regs.add(dst)
                else:
                    zero_regs.discard(dst)
            elif ins.mnemonic in ("xor", "xorps", "xorpd", "pxor") and len(ops) == 2 and ops[0].type == x86.X86_OP_REG and ops[1].type == x86.X86_OP_REG and ops[0].reg == ops[1].reg:
                zero_regs.add(norm(ops[0].reg))
            # lea tracking
            if ins.mnemonic == "lea" and len(ops) == 2 and ops[0].type == x86.X86_OP_REG and ops[1].type == x86.X86_OP_MEM:
                mem = ops[1].mem
                if not mem.index and mem.base != 0:
                    base = norm(mem.base)
                    dst = norm(ops[0].reg)
                    if base in this_regs:
                        if mem.disp == 0:
                            this_regs.add(dst)
                        if dst == "rcx":
                            pending_rcx = {
                                "offset": int(mem.disp),
                                "lea_va": ins.address,
                                "lea_bytes": ins.bytes.hex(),
                                "lea_text": f"{ins.mnemonic} {ins.op_str}",
                            }
            if ins.mnemonic == "call":
                target = ops[0].imm if ops and ops[0].type == x86.X86_OP_IMM else None
                calls.append({"va": ins.address, "target": f"0x{target:x}" if target else None})
                if pending_rcx is not None:
                    mc = dict(pending_rcx)
                    mc.update({
                        "call_va": ins.address,
                        "call_bytes": ins.bytes.hex(),
                        "call_text": f"{ins.mnemonic} {ins.op_str}",
                        "target": f"0x{target:x}" if target else None,
                    })
                    member_calls.append(mc)
                    pending_rcx = None
                else:
                    pending_rcx = None
                # calls clobber rcx; this_regs copy regs like rbx survive
                this_regs.discard("rcx")
            elif ins.mnemonic.startswith("mov") and len(ops) >= 1 and ops[0].type == x86.X86_OP_REG and norm(ops[0].reg) == "rcx":
                pending_rcx = None

            # stores to [this + disp]
            if ops and ops[0].type == x86.X86_OP_MEM and ins.mnemonic.startswith("mov") and len(ops) == 2:
                mem = ops[0].mem
                if not mem.index and mem.base != 0 and norm(mem.base) in this_regs:
                    size = ops[0].size
                    src = ops[1]
                    kind = None
                    val = None
                    if src.type == x86.X86_OP_IMM:
                        kind = "imm"
                        val = int(src.imm) & ((1 << (size * 8)) - 1)
                    elif src.type == x86.X86_OP_REG:
                        sreg = norm(src.reg)
                        if sreg in zero_regs:
                            kind = "zero"
                            val = 0
                        else:
                            kind = "reg"
                            val = self.md.reg_name(src.reg)
                    else:
                        kind = "other"
                    stores.append({
                        "offset": int(mem.disp),
                        "size": int(size),
                        "mnemonic": ins.mnemonic,
                        "value_kind": kind,
                        "value": val,
                        "va": ins.address,
                        "bytes": ins.bytes.hex(),
                        "text": f"{ins.mnemonic} {ins.op_str}",
                    })
        return {
            "ctor_va": f"0x{va:x}",
            "calls": calls,
            "stores": stores,
            "member_calls": member_calls,
        }


def evidence_for_property(layout_p, ctor_info):
    lo = layout_p["offset"]
    hi = lo + layout_p["size"]
    ev = []
    for st in ctor_info["stores"]:
        if st["offset"] < hi and st["offset"] + st["size"] > lo:
            ev.append({
                "kind": "ctor_store",
                "offset": f"0x{st['offset']:x}",
                "size": st["size"],
                "mnemonic": st["mnemonic"],
                "value_kind": st["value_kind"],
                "value": st["value"],
                "va": f"0x{st['va']:x}",
                "bytes": st["bytes"],
                "text": st["text"],
            })
    for mc in ctor_info["member_calls"]:
        if lo <= mc["offset"] < hi:
            ev.append({
                "kind": "ctor_member_init_call",
                "offset": f"0x{mc['offset']:x}",
                "target": mc["target"],
                "lea_va": f"0x{mc['lea_va']:x}",
                "lea_bytes": mc["lea_bytes"],
                "lea_text": mc["lea_text"],
                "call_va": f"0x{mc['call_va']:x}",
                "call_bytes": mc["call_bytes"],
                "call_text": mc["call_text"],
            })
    return ev


def decode_scalar_default(layout_p, ctor_info):
    kind = layout_p["type"].get("kind")
    if kind not in ("FloatProperty", "IntProperty", "UInt32Property", "BoolProperty", "EnumProperty"):
        return None
    lo = layout_p["offset"]
    size = layout_p["size"]
    # Prefer a store starting exactly at the property; otherwise accept an
    # overlapping wider store (e.g. a 2-byte enum store covering two byte props).
    st = None
    for cand in ctor_info["stores"]:
        if cand["offset"] == lo:
            st = cand
            break
    if st is None:
        for cand in ctor_info["stores"]:
            if cand["offset"] <= lo and cand["offset"] + cand["size"] >= lo + size:
                st = cand
                break
    if st is None:
        return None
    raw = 0
    if st["value_kind"] == "imm":
        raw = int(st["value"])
    elif st["value_kind"] == "zero":
        raw = 0
    else:
        return None
    shift = (lo - st["offset"]) * 8
    bits = (raw >> shift) & ((1 << (size * 8)) - 1)
    if kind == "FloatProperty":
        return {"kind": "float", "raw": f"0x{bits:08x}", "value": struct.unpack("<f", struct.pack("<I", bits))[0]}
    if kind in ("IntProperty", "UInt32Property"):
        if kind == "IntProperty" and bits & 0x80000000:
            sv = bits - (1 << 32)
        else:
            sv = bits
        return {"kind": "int", "raw": f"0x{bits:08x}", "value": sv}
    if kind == "BoolProperty":
        return {"kind": "bool", "raw": f"0x{bits:02x}", "value": bool(bits)}
    if kind == "EnumProperty":
        return {"kind": "enum_byte", "raw": f"0x{bits:02x}", "value": bits}
    return None


# ---------------------------------------------------------------------------
# Build
# ---------------------------------------------------------------------------
def build_layout_closure(exe_path: str, out_path: str):
    um = load_json(UMP_JSON)
    rec = load_json(REC_JSON)
    inp = load_json(INP_JSON)

    # source consistency
    usmap_sha = (um.get("usmap") or {}).get("sha256")
    if usmap_sha != EXPECTED_USMAP_SHA256 or not (um.get("usmap") or {}).get("matches_expected"):
        raise SystemExit(f"usmap dump sha mismatch: {usmap_sha}")
    if (um.get("exe") or {}).get("sha256") != EXPECTED_EXE_SHA256:
        raise SystemExit("usmap dump exe sha mismatch")
    exe = ExeAnalyzer(exe_path)
    if exe.sha256 != EXPECTED_EXE_SHA256:
        raise SystemExit("exe sha mismatch")

    names_in_ump = um["classes"]

    # ---- base condition class ------------------------------------------------
    base_cond = exe.analyze_ctor(CBS_CONDITION_CTOR)
    base_stores = {st["offset"]: st for st in base_cond["stores"]}
    for prop, off in CONDITION_BASE_OFFSETS.items():
        if off not in base_stores:
            raise AssertionError(f"CBS_Condition base ctor missing store at 0x{off:x} ({prop})")
    if base_stores[0x28]["size"] != 1:
        raise AssertionError("bNegate base store size != 1")
    if base_stores[0x2C]["size"] not in (4, 8):
        raise AssertionError("ActiveInstance base store unexpected size")

    # ---- U12: all 53 conditions --------------------------------------------
    condition_table = {}
    own_prop_class_count = 0
    base_only_count = 0
    for name in sorted(rec["conditions"]):
        c = rec["conditions"][name]
        handler = c["handler"]
        ctor_va = int(handler["ctor_va"], 16)
        class_size = int(handler["class_size"])
        if name not in names_in_ump:
            raise AssertionError(f"condition {name} missing from usmap dump")
        cls = names_in_ump[name]
        own_props = cls["own_properties"]
        own_layout, packed_end = pack_layout(own_props, CONDITION_OWN_START)
        if packed_end != class_size:
            raise AssertionError(f"{name}: packed end 0x{packed_end:x} != ctor class_size 0x{class_size:x}")
        ctor = exe.analyze_ctor(ctor_va)
        props_out = []
        # base properties are inherited from CBS_Condition
        for bp, off in CONDITION_BASE_OFFSETS.items():
            st = base_stores[off]
            props_out.append({
                "name": bp,
                "type": next(p["type"] for p in names_in_ump["CBS_Condition"]["own_properties"] if p["name"] == bp),
                "offset": f"0x{off:x}",
                "declared_on": "CBS_Condition",
                "evidence": [{
                    "kind": "base_ctor_store",
                    "offset": f"0x{st['offset']:x}",
                    "size": st["size"],
                    "mnemonic": st["mnemonic"],
                    "value_kind": st["value_kind"],
                    "value": st["value"],
                    "va": f"0x{st['va']:x}",
                    "bytes": st["bytes"],
                    "text": st["text"],
                }],
            })
        own_props_out = []
        for lp in own_layout:
            ev = evidence_for_property(lp, ctor)
            if not ev:
                raise AssertionError(f"{name}: no ctor store/member-init covering property {lp['name']} @0x{lp['offset']:x}")
            default = decode_scalar_default(lp, ctor)
            entry = {
                "name": lp["name"],
                "type": lp["type"],
                "type_brief": type_brief(lp["type"]),
                "offset": f"0x{lp['offset']:x}",
                "declared_on": name,
                "evidence": ev,
            }
            if default is not None:
                entry["ctor_default"] = default
            props_out.append(entry)
            own_props_out.append(entry)
        if own_props:
            own_prop_class_count += 1
        else:
            base_only_count += 1
        handler_offsets = [str(x) for x in (c.get("handler_summary") or {}).get("offsets", [])]
        condition_table[name] = {
            "name": name,
            "family": c.get("family"),
            "mapping_chain": list(cls["mapping_chain"]),
            "ctor_va": f"0x{ctor_va:x}",
            "vtable": handler.get("vtable"),
            "evaluate_va": handler.get("evaluate_va"),
            "evaluate_size": handler.get("evaluate_size"),
            "registration_func_va": handler.get("registration_func_va"),
            "class_size": class_size,
            "packed_own_end": f"0x{packed_end:x}",
            "own_property_count": len(own_props),
            "own_properties": own_props_out,
            "properties": props_out,
            "handler_offsets_observed": handler_offsets,
            "handler_reads_own_property_offsets": sorted(
                [f"0x{lp['offset']:x}" for lp in own_layout if f"0x{lp['offset']:x}" in handler_offsets]
            ),
            "ctor_calls": [c2["target"] for c2 in ctor["calls"]],
            "status": "confirmed_from_exe_ctor_disassembly_plus_usmap",
        }
    if len(condition_table) != 53:
        raise AssertionError(f"expected 53 conditions, got {len(condition_table)}")
    if own_prop_class_count != 23 or base_only_count != 30:
        raise AssertionError(f"condition split mismatch: own={own_prop_class_count} base_only={base_only_count}")

    # ---- U11: 7 dialogue/sublevel classes + 2 base classes ------------------
    def find_first_call_target(ctor_va):
        info = exe.analyze_ctor(ctor_va)
        if not info["calls"]:
            raise AssertionError(f"no calls in ctor 0x{ctor_va:x}")
        return int(info["calls"][0]["target"], 16)

    dlg_base_ctor = find_first_call_target(int(rec["commands"]["BCS_ChobiCommand_Dialogue"]["handler"]["ctor_va"], 16))
    if dlg_base_ctor != CBS_COMMAND_DIALOGUE_CTOR:
        raise AssertionError(f"unexpected CBS_Command_Dialogue ctor 0x{dlg_base_ctor:x}")
    sub_base_ctor = find_first_call_target(int(rec["commands"]["BCS_ChobiCommand_HideSubLevel"]["handler"]["ctor_va"], 16))
    if sub_base_ctor != BCS_SUBLEVELBASE_CTOR:
        raise AssertionError(f"unexpected BCS_ChobiCommand_SubLevelBase ctor 0x{sub_base_ctor:x}")

    dlg_base_ctor_info = exe.analyze_ctor(CBS_COMMAND_DIALOGUE_CTOR)
    sub_base_ctor_info = exe.analyze_ctor(BCS_SUBLEVELBASE_CTOR)
    dlg_base_cls = names_in_ump[U11_DIALOGUE_BASE]
    sub_base_cls = names_in_ump[U11_SUBLEVEL_BASE]
    dlg_base_own, dlg_base_end = pack_layout(dlg_base_cls["own_properties"], 0x80)
    if dlg_base_end != 0x98:
        raise AssertionError(f"CBS_Command_Dialogue computed end 0x{dlg_base_end:x} != 0x98")
    sub_base_own, sub_base_end = pack_layout(sub_base_cls["own_properties"], 0x98)
    # SubLevelBase has native non-reflected state after MaxWaitSeconds -> class_size 0xc8
    if sub_base_end != 0xB0:
        raise AssertionError(f"SubLevelBase reflected end 0x{sub_base_end:x} != 0xb0")

    # Determine vtables for base classes from ctor store [this]=vtable lea
    def ctor_vtable(ctor_info):
        # the store at offset 0 with reg value is preceded by lea reg,[rip+...]; find in disasm text
        # fallback: parse instruction stream for lea rax, [rip+...] then mov [rbx], rax
        insns = exe.dis_func(int(ctor_info["ctor_va"], 16))
        pending = {}
        x86 = exe.capstone.x86
        for ins in insns:
            ops = ins.operands
            if ins.mnemonic == "lea" and len(ops) == 2 and ops[0].type == x86.X86_OP_REG and ops[1].type == x86.X86_OP_MEM and ops[1].mem.base == x86.X86_REG_RIP:
                target = ins.address + ins.size + ops[1].mem.disp
                pending[exe.md.reg_name(ops[0].reg)] = target
            if ins.mnemonic == "mov" and len(ops) == 2 and ops[0].type == x86.X86_OP_MEM and ops[1].type == x86.X86_OP_REG:
                mem = ops[0].mem
                if mem.disp == 0 and not mem.index and exe.md.reg_name(ops[1].reg) in pending:
                    return pending[exe.md.reg_name(ops[1].reg)]
        return None

    dlg_base_vt = ctor_vtable(dlg_base_ctor_info)
    sub_base_vt = ctor_vtable(sub_base_ctor_info)
    if dlg_base_vt != 0x1475631E0:
        raise AssertionError(f"CBS_Command_Dialogue vtable unexpected: {dlg_base_vt and hex(dlg_base_vt)}")
    if sub_base_vt != 0x14788D590:
        raise AssertionError(f"SubLevelBase vtable unexpected: {sub_base_vt and hex(sub_base_vt)}")

    u11_properties = {}
    dlg_base_props = []
    for lp in dlg_base_own:
        ev = evidence_for_property(lp, dlg_base_ctor_info)
        if not ev:
            raise AssertionError(f"CBS_Command_Dialogue missing evidence for {lp['name']}")
        default = decode_scalar_default(lp, dlg_base_ctor_info)
        e = {"name": lp["name"], "type": lp["type"], "type_brief": type_brief(lp["type"]),
             "offset": f"0x{lp['offset']:x}", "declared_on": U11_DIALOGUE_BASE, "evidence": ev}
        if default is not None:
            e["ctor_default"] = default
        dlg_base_props.append(e)
        u11_properties[(U11_DIALOGUE_BASE, lp["name"])] = e
    sub_base_props = []
    for lp in sub_base_own:
        ev = evidence_for_property(lp, sub_base_ctor_info)
        if not ev:
            raise AssertionError(f"SubLevelBase missing evidence for {lp['name']}")
        default = decode_scalar_default(lp, sub_base_ctor_info)
        e = {"name": lp["name"], "type": lp["type"], "type_brief": type_brief(lp["type"]),
             "offset": f"0x{lp['offset']:x}", "declared_on": U11_SUBLEVEL_BASE, "evidence": ev}
        if default is not None:
            e["ctor_default"] = default
        sub_base_props.append(e)
        u11_properties[(U11_SUBLEVEL_BASE, lp["name"])] = e

    # Check expected offsets resolved from ctor/reflection
    for (cls_name, prop), off in U11_EXPECTED_PROPERTY_OFFSETS.items():
        got = int(u11_properties[(cls_name, prop)]["offset"], 16)
        if got != off:
            raise AssertionError(f"U11 expected {cls_name}.{prop}@0x{off:x}, got 0x{got:x}")

    # Confirm derived ctors call the base ctor named by p09 schema chain and do
    # not introduce reflected own stores (only vtable and native flags).
    u11_classes = {}
    u11_classes[U11_DIALOGUE_BASE] = {
        "name": U11_DIALOGUE_BASE,
        "mapping_chain": list(dlg_base_cls["mapping_chain"]),
        "ctor_va": f"0x{CBS_COMMAND_DIALOGUE_CTOR:x}",
        "vtable": f"0x{dlg_base_vt:x}",
        "class_size": 0x98,
        "own_properties": dlg_base_props,
        "properties": dlg_base_props,
        "status": "confirmed_from_exe_ctor_disassembly",
        "notes": "Speaker NameProperty @0x80, Text TextProperty @0x88 (FText ctor 0x1411e5940); class ends at 0x98.",
    }
    u11_classes[U11_SUBLEVEL_BASE] = {
        "name": U11_SUBLEVEL_BASE,
        "mapping_chain": list(sub_base_cls["mapping_chain"]),
        "ctor_va": f"0x{BCS_SUBLEVELBASE_CTOR:x}",
        "vtable": f"0x{sub_base_vt:x}",
        "class_size": 0xC8,
        "own_properties": sub_base_props,
        "properties": sub_base_props,
        "status": "confirmed_from_exe_ctor_disassembly",
        "notes": "Level InstancedStruct @0x98 (16 B), Wait Bool @0xa8 default true, MaxWaitSeconds Float @0xac default 20.0f; native state 0xb0..0xc8; derived classes add no reflected properties.",
    }

    # Dialogue own (BCS_ChobiCommand_Dialogue) properties: derive via pack from 0x98
    dlg_cls = names_in_ump["BCS_ChobiCommand_Dialogue"]
    dlg_ctor_info = exe.analyze_ctor(int(rec["commands"]["BCS_ChobiCommand_Dialogue"]["handler"]["ctor_va"], 16))
    # Own reflected props in usmap order: 5 scalars until 0xb0, then Voice (16 B),
    # then VoiceComponent after a 12-byte native gap (0xc0 flags + 0xc4 qword?) -> 0xd0.
    # We pack the scalar prefix and then apply the reflection-descriptor offset for VoiceComponent.
    prefix_props = [p for p in dlg_cls["own_properties"] if p["name"] != "VoiceComponent"]
    dlg_prefix_layout, dlg_prefix_end = pack_layout(prefix_props, 0x98)
    if dlg_prefix_end != 0xC0:
        raise AssertionError(f"dialogue reflected prefix packed end 0x{dlg_prefix_end:x} != 0xc0")
    # verify VoiceComponent reflection descriptor in exe rdata: qword at +0x30 -> offset<<16|1
    desc_name_ptr = struct.unpack("<Q", exe.read(VOICE_COMPONENT_DESCRIPTOR_VA, 8))[0]
    desc_name_raw = exe.read(desc_name_ptr, 32) or b""
    desc_name = desc_name_raw.split(b"\0")[0].decode("ascii", "replace")
    if desc_name != "VoiceComponent":
        raise AssertionError(f"descriptor at 0x{VOICE_COMPONENT_DESCRIPTOR_VA:x} names {desc_name!r}, expected VoiceComponent")
    desc_packed = struct.unpack("<Q", exe.read(VOICE_COMPONENT_DESCRIPTOR_VA + 0x30, 8))[0]
    desc_offset = (desc_packed >> 16) & 0xFFFF
    if desc_offset != VOICE_COMPONENT_EXPECTED_OFFSET:
        raise AssertionError(f"VoiceComponent descriptor offset 0x{desc_offset:x} != 0xd0")
    voice_comp_layout = next(p for p in dlg_cls["own_properties"] if p["name"] == "VoiceComponent")
    vc_size, vc_align = prop_size_align(voice_comp_layout["type"])
    dlg_full_layout = dlg_prefix_layout + [{
        "name": "VoiceComponent", "type": voice_comp_layout["type"],
        "offset": VOICE_COMPONENT_EXPECTED_OFFSET, "size": vc_size, "align": vc_align,
    }]

    dlg_own_out = []
    for lp in dlg_full_layout:
        ev = evidence_for_property(lp, dlg_ctor_info)
        if not ev:
            # VoiceComponent is zeroed by the qword store at 0xd0 (covered by direct store)
            raise AssertionError(f"dialogue missing ctor evidence for {lp['name']} @0x{lp['offset']:x}")
        default = decode_scalar_default(lp, dlg_ctor_info)
        e = {"name": lp["name"], "type": lp["type"], "type_brief": type_brief(lp["type"]),
             "offset": f"0x{lp['offset']:x}", "declared_on": "BCS_ChobiCommand_Dialogue", "evidence": ev}
        if lp["name"] == "VoiceComponent":
            e["reflection_descriptor"] = {
                "va": f"0x{VOICE_COMPONENT_DESCRIPTOR_VA:x}",
                "packed_qword_at_plus30": f"0x{desc_packed:x}",
                "decoded_offset": f"0x{desc_offset:x}",
                "name": desc_name,
            }
            e["note"] = ("p09 schema listed VoiceComponent@0xc0; exe ctor zeros only a word at 0xc0 and qword at 0xc4, "
                         "exe reflection descriptor encodes 0xd0, and ctor has qword store at 0xd0. 0xc0/0xc1 are native "
                         "flags written true by DialogueNoVoice/VoiceSyncDialogue ctors.")
        if default is not None:
            e["ctor_default"] = default
        dlg_own_out.append(e)
    if int(next(p for p in dlg_own_out if p["name"] == "VoiceComponent")["offset"], 16) != 0xD0:
        raise AssertionError("VoiceComponent offset assertion failed")

    # base props (Speaker/Text) inherited for dialogue classes
    dlg_inherited_props = []
    for bp in dlg_base_props:
        dlg_inherited_props.append({
            "name": bp["name"], "type": bp["type"], "type_brief": bp["type_brief"],
            "offset": bp["offset"], "declared_on": U11_DIALOGUE_BASE,
            "inherited_via": U11_DIALOGUE_BASE,
            "evidence": bp["evidence"],
        })

    def base_props_for_sub():
        return [{
            "name": bp["name"], "type": bp["type"], "type_brief": bp["type_brief"],
            "offset": bp["offset"], "declared_on": U11_SUBLEVEL_BASE,
            "inherited_via": U11_SUBLEVEL_BASE,
            "evidence": bp["evidence"],
        } for bp in sub_base_props]

    # Validate 5 dialogue derived ctors chain to Dialogue/NoVoice and expected offsets
    for name in U11_DIALOGUE_CLASSES:
        h = rec["commands"][name]["handler"]
        ctor_va = int(h["ctor_va"], 16)
        info = exe.analyze_ctor(ctor_va)
        target = int(info["calls"][0]["target"], 16) if info["calls"] else None
        if name == "BCS_ChobiCommand_Dialogue":
            if target != CBS_COMMAND_DIALOGUE_CTOR:
                raise AssertionError("Dialogue ctor base call mismatch")
        elif name == "BCS_ChobiCommand_DialogueNoVoice":
            if target != int(rec["commands"]["BCS_ChobiCommand_Dialogue"]["handler"]["ctor_va"], 16):
                raise AssertionError("DialogueNoVoice ctor base call mismatch")
        elif name == "BCS_ChobiCommand_VoiceSyncDialogue":
            if target != int(rec["commands"]["BCS_ChobiCommand_DialogueNoVoice"]["handler"]["ctor_va"], 16):
                raise AssertionError("VoiceSyncDialogue ctor base call mismatch")
        else:
            if target != int(rec["commands"]["BCS_ChobiCommand_Dialogue"]["handler"]["ctor_va"], 16):
                raise AssertionError(f"{name} ctor base call mismatch")
        # class size from recovered
        if int(h["class_size"]) != 0x150:
            raise AssertionError(f"{name} class_size != 0x150")
        u11_classes[name] = {
            "name": name,
            "mapping_chain": list(names_in_ump[name]["mapping_chain"]),
            "ctor_va": f"0x{ctor_va:x}",
            "vtable": h.get("vtable"),
            "class_size": int(h["class_size"]),
            "own_properties": dlg_own_out if name == "BCS_ChobiCommand_Dialogue" else [],
            "properties": dlg_inherited_props + dlg_own_out,
            "ctor_calls": [c["target"] for c in info["calls"]],
            "ctor_extra_stores": [
                {"offset": f"0x{st['offset']:x}", "size": st["size"], "value": st["value"],
                 "va": f"0x{st['va']:x}", "bytes": st["bytes"], "text": st["text"]}
                for st in info["stores"] if st["offset"] != 0
            ] if name != "BCS_ChobiCommand_Dialogue" else [],
            "status": "confirmed_from_exe_ctor_disassembly_plus_usmap",
        }

    for name in U11_SUBLEVEL_CLASSES:
        h = rec["commands"][name]["handler"]
        ctor_va = int(h["ctor_va"], 16)
        info = exe.analyze_ctor(ctor_va)
        target = int(info["calls"][0]["target"], 16) if info["calls"] else None
        if target != BCS_SUBLEVELBASE_CTOR:
            raise AssertionError(f"{name} ctor base call mismatch")
        if int(h["class_size"]) != 0xC8:
            raise AssertionError(f"{name} class_size != 0xc8")
        u11_classes[name] = {
            "name": name,
            "mapping_chain": list(names_in_ump[name]["mapping_chain"]),
            "ctor_va": f"0x{ctor_va:x}",
            "vtable": h.get("vtable"),
            "class_size": int(h["class_size"]),
            "own_properties": [],
            "properties": base_props_for_sub(),
            "ctor_calls": [c["target"] for c in info["calls"]],
            "ctor_extra_stores": [
                {"offset": f"0x{st['offset']:x}", "size": st["size"], "value": st["value"],
                 "va": f"0x{st['va']:x}", "bytes": st["bytes"], "text": st["text"]}
                for st in info["stores"] if st["offset"] != 0
            ],
            "status": "confirmed_from_exe_ctor_disassembly_plus_usmap",
        }

    # Build the 16 (class, property) missing-offset resolutions
    u11_missing = []
    for cls_name, prop_name in U11_EXPECTED_MISSING_PAIRS:
        if cls_name in U11_DIALOGUE_CLASSES:
            declared = U11_DIALOGUE_BASE
            base_prop = next(p for p in dlg_base_props if p["name"] == prop_name)
        else:
            declared = U11_SUBLEVEL_BASE
            base_prop = next(p for p in sub_base_props if p["name"] == prop_name)
        e = {
            "class": cls_name,
            "property": prop_name,
            "offset": base_prop["offset"],
            "type": base_prop["type"],
            "type_brief": base_prop["type_brief"],
            "declared_on": declared,
            "evidence_class": declared,
            "evidence": base_prop["evidence"],
        }
        if "ctor_default" in base_prop:
            e["ctor_default"] = base_prop["ctor_default"]
        u11_missing.append(e)

    # The p09 recovered schema wrote VoiceComponent@0xc0 by packing after the
    # 16-byte Voice InstancedStruct; the shipping-exe reflection descriptor
    # encodes 0xd0 and the ctor zeroes qword [this+0xd0].  Cross-check the prior
    # p09 value from the committed recovered JSON before recording the fix.
    p09_corrections = []
    for name in U11_DIALOGUE_CLASSES:
        p09_props = {
            p["name"]: p for p in rec["commands"][name]["schema"].get("properties", [])
        }
        prior = p09_props.get("VoiceComponent", {}).get("offset")
        if prior != "0xc0":
            raise AssertionError(
                f"{name}: expected p09 VoiceComponent offset 0xc0, found {prior!r}"
            )
        p09_corrections.append({
            "class": name,
            "property": "VoiceComponent",
            "p09_offset": prior,
            "confirmed_offset": "0xd0",
            "evidence": "exe reflection descriptor 0x14783eab0 encodes 0xd0; ctor zeroes qword [this+0xd0]; "
                        "0xc0/0xc1 are native flag bytes set by DialogueNoVoice/VoiceSyncDialogue ctors.",
        })

    u11 = {
        "missing_offset_property_pairs": u11_missing,
        "missing_offset_pair_count": len(u11_missing),
        "missing_offset_distinct_properties": sorted({p for _, p in U11_EXPECTED_MISSING_PAIRS}),
        "class_count": len(u11_classes),
        "classes": u11_classes,
        "p09_schema_corrections": p09_corrections,
    }

    # ---- U9: the 4 zero-export CBS condition schema entries ----------------
    u9_classes = {}
    for name in CBS_CONDITION_U9:
        if name not in condition_table:
            raise AssertionError(f"U9 class missing from condition table: {name}")
        ct = condition_table[name]
        cls = names_in_ump[name]
        u9_classes[name] = {
            "name": name,
            "family": "CBS",
            "schema": schema_entry(cls),
            "class_size": ct["class_size"],
            "mapping_chain": ct["mapping_chain"],
            "ctor_va": ct["ctor_va"],
            "vtable": ct["vtable"],
            "evaluate_va": ct["evaluate_va"],
            "evaluate_size": ct["evaluate_size"],
            "registration_func_va": ct["registration_func_va"],
            "own_properties": ct["own_properties"],
            "properties": ct["properties"],
            "handler_offsets_observed": ct["handler_offsets_observed"],
            "handler_reads_own_property_offsets": ct["handler_reads_own_property_offsets"],
            "decoded_exports": rec["conditions"][name].get("decoded_exports"),
            "status": "schema_and_offsets_confirmed_from_exe_ctor_disassembly_plus_usmap",
        }
    u9 = {
        "class_count": len(u9_classes),
        "classes": u9_classes,
        "note": "4 CBS conditions have 0 decoded exports across the 126 scripts; schema now recovered from "
                "the shipping exe usmap and offsets confirmed from their constructors.",
    }

    # ---- U2: 45 uncalled native classes missing schema ---------------------
    cross = inp["cross_reference"]["schema"]
    miss_cmds = list(cross["commands_missing_from_schema"])
    miss_conds = list(cross["conditions_missing_from_schema"])
    if len(miss_cmds) != 33 or len(miss_conds) != 12:
        raise AssertionError(f"unexpected missing counts: {len(miss_cmds)} cmds, {len(miss_conds)} conds")
    u2_cmds = {}
    for name in sorted(miss_cmds):
        if name not in names_in_ump:
            raise AssertionError(f"U2 command missing from usmap dump: {name}")
        entry = schema_entry(names_in_ump[name])
        entry["category"] = "command"
        entry["layout_offsets"] = None
        entry["layout_status"] = "schema_names_types_order_from_usmap_only"
        if name in u11_classes:
            entry["layout_status"] = "schema_plus_u11_resolved_offsets"
            entry["resolved_offsets_reference"] = "u11.classes"
        u2_cmds[name] = entry
    u2_conds = {}
    for name in sorted(miss_conds):
        if name not in names_in_ump or name not in condition_table:
            raise AssertionError(f"U2 condition missing: {name}")
        ct = condition_table[name]
        entry = schema_entry(names_in_ump[name])
        entry["category"] = "condition"
        entry["class_size"] = ct["class_size"]
        entry["ctor_va"] = ct["ctor_va"]
        entry["layout"] = {
            "properties": ct["properties"],
            "own_properties": ct["own_properties"],
        }
        entry["layout_status"] = "schema_plus_ctor_offsets_confirmed"
        u2_conds[name] = entry
    u2 = {
        "missing_class_count": len(u2_cmds) + len(u2_conds),
        "command_count": len(u2_cmds),
        "condition_count": len(u2_conds),
        "commands": u2_cmds,
        "conditions": u2_conds,
        "note": "All 45 uncalled native classes absent from event_command_schema.json are present in the "
                "regenerated shipping-exe usmap. 12 conditions also have ctor-confirmed offsets (see u12); "
                "33 commands are schema-only (names/types/declaration order/super chain) because they are "
                "uncalled by all 126 scripts and their offsets were not ctor-verified in this pass.",
    }

    # ---- provenance & output ------------------------------------------------
    out = {
        "schema": SCHEMA_ID,
        "task": "p17 helper agent-2: close p09 U11/U12/U9/U2",
        "sources": {
            "shipping_exe": {
                "file": os.path.basename(exe_path),
                "bytes": len(exe.data),
                "sha256": exe.sha256,
                "image_base": f"0x{exe.image_base:x}",
            },
            "usmap": {
                "sha256": usmap_sha,
                "expected_sha256": EXPECTED_USMAP_SHA256,
                "format_version": (um.get("usmap") or {}).get("format_version"),
                "engine_version": (um.get("usmap") or {}).get("engine_version"),
                "classes_total": (um.get("usmap") or {}).get("types_total"),
                "enums_total": (um.get("usmap") or {}).get("enums_total"),
                "dump_file": "analysis/gameplay/p17_agent2_usmap_schema.json",
                "dump_sha256": sha256_file(UMP_JSON),
            },
            "p09_recovered": {
                "file": "analysis/gameplay/eventscript_vm_recovered.json",
                "sha256": sha256_file(REC_JSON),
            },
            "p09_inputs": {
                "file": "analysis/gameplay/eventscript_vm_inputs.json",
                "sha256": sha256_file(INP_JSON),
            },
            "tools": {
                "capstone": __import__("capstone").__version__,
                "pefile": __import__("pefile").__version__,
                "p17_agent2_layout_closure": "tools/gameplay/p17_agent2_layout_closure.py",
            },
        },
        "method": {
            "property_identity": "regenerated .usmap (property names/types/declaration order/super chains)",
            "property_offsets": "capstone disassembly of shipping-exe constructors (pdata-bounded)",
            "packing_rules": {
                "Vector": "24 B align 8", "Rotator": "24 B align 8", "Color": "4 B align 4",
                "GameplayTag": "8 B align 8", "InstancedStruct": "16 B align 8",
                "Name/Object/Class/WeakObject": "8 B align 8", "FText/FString/Array": "16 B align 8",
                "Int/Float": "4 B align 4", "Bool/Byte/Enum-as-byte": "1 B align 1",
            },
            "condition_own_start": "0x38 (after CBS_Condition bNegate@0x28 + ActiveInstance@0x2c)",
            "class_size_rule": "align_up(end_of_own_properties, 8) verified against p09 recovered ctor class_size; "
                               "SubLevelBase/Dialogue have additional native non-reflected state verified by ctor stores",
        },
        "u11": u11,
        "u12": {
            "condition_count": len(condition_table),
            "own_property_class_count": own_prop_class_count,
            "base_only_class_count": base_only_count,
            "base_properties": [
                {"name": "bNegate", "offset": "0x28", "declared_on": "CBS_Condition", "type": {"kind": "BoolProperty"}},
                {"name": "ActiveInstance", "offset": "0x2c", "declared_on": "CBS_Condition", "type": {"kind": "WeakObjectProperty"}},
            ],
            "base_ctor": {
                "ctor_va": f"0x{CBS_CONDITION_CTOR:x}",
                "stores": [
                    {k: (f"0x{st[k]:x}" if k in ("offset", "va") else st[k]) for k in ("offset", "size", "mnemonic", "value_kind", "value", "va", "bytes", "text")}
                    for st in base_cond["stores"] if st["offset"] in (0x28, 0x2C)
                ],
            },
            "conditions": condition_table,
        },
        "u9": u9,
        "u2": u2,
    }
    with io.open(out_path, "w", encoding="utf-8", newline="\n") as fh:
        json.dump(out, fh, indent=1, sort_keys=True)
        fh.write("\n")
    mb = os.path.getsize(out_path)
    print(
        f"[p17-agent2-build] OK conditions={len(condition_table)} "
        f"u11_pairs={len(u11_missing)} u11_classes={len(u11_classes)} "
        f"u9={len(u9_classes)} u2_commands={len(u2_cmds)} u2_conditions={len(u2_conds)} "
        f"out={out_path} bytes={mb} sha256={sha256_file(out_path)}"
    )


# ---------------------------------------------------------------------------
# Stdlib-only check
# ---------------------------------------------------------------------------
def check_layout_closure(path: str):
    data = load_json(path)
    um = load_json(UMP_JSON)
    rec = load_json(REC_JSON)
    inp = load_json(INP_JSON)
    errors = []

    def check(cond, msg):
        if not cond:
            errors.append(msg)

    check(data.get("schema") == SCHEMA_ID, "schema id mismatch")
    src = data.get("sources") or {}
    check((src.get("shipping_exe") or {}).get("sha256") == EXPECTED_EXE_SHA256, "exe sha mismatch")
    check((src.get("usmap") or {}).get("sha256") == EXPECTED_USMAP_SHA256, "usmap sha mismatch")
    check((src.get("usmap") or {}).get("dump_sha256") == sha256_file(UMP_JSON), "usmap dump sha mismatch")
    check((src.get("p09_recovered") or {}).get("sha256") == sha256_file(REC_JSON), "recovered sha mismatch")
    check((src.get("p09_inputs") or {}).get("sha256") == sha256_file(INP_JSON), "inputs sha mismatch")
    um_classes = um["classes"]

    # U12
    u12 = data.get("u12") or {}
    conds = u12.get("conditions") or {}
    check(u12.get("condition_count") == 53, "u12 condition_count != 53")
    check(set(conds) == set(rec["conditions"]), "u12 condition set != recovered condition set")
    check(u12.get("own_property_class_count") == 23, "u12 own prop class count != 23")
    check(u12.get("base_only_class_count") == 30, "u12 base only count != 30")
    own_cls = 0
    base_cls = 0
    for name, c in sorted(rec["conditions"].items()):
        ct = conds.get(name)
        if not ct:
            errors.append(f"u12 missing {name}")
            continue
        try:
            own_layout, end = pack_layout(um_classes[name]["own_properties"], CONDITION_OWN_START)
        except Exception as exc:  # unsupported type should not happen
            errors.append(f"pack {name}: {exc}")
            continue
        if end != int(c["handler"]["class_size"]):
            errors.append(f"{name}: packed end 0x{end:x} != class_size {c['handler']['class_size']}")
        if ct.get("class_size") != int(c["handler"]["class_size"]):
            errors.append(f"{name}: class_size mismatch")
        if ct.get("ctor_va") != c["handler"]["ctor_va"]:
            errors.append(f"{name}: ctor_va mismatch")
        props = ct.get("properties") or []
        byname = {p["name"]: p for p in props}
        if byname.get("bNegate", {}).get("offset") != "0x28":
            errors.append(f"{name}: bNegate offset != 0x28")
        if byname.get("ActiveInstance", {}).get("offset") != "0x2c":
            errors.append(f"{name}: ActiveInstance offset != 0x2c")
        own_out = ct.get("own_properties") or []
        if len(own_out) != len(own_layout):
            errors.append(f"{name}: own_property count mismatch")
        else:
            if own_layout:
                own_cls += 1
            else:
                base_cls += 1
            for lp, op in zip(own_layout, own_out):
                if op.get("name") != lp["name"] or op.get("offset") != f"0x{lp['offset']:x}":
                    errors.append(f"{name}.{lp['name']}: offset/name mismatch")
                ev = op.get("evidence") or []
                if not ev:
                    errors.append(f"{name}.{lp['name']}: no ctor evidence")
                for e in ev:
                    if e.get("kind") == "ctor_store":
                        if not e.get("bytes") or not e.get("text") or not e.get("va"):
                            errors.append(f"{name}.{lp['name']}: incomplete ctor store evidence")
                    elif e.get("kind") == "ctor_member_init_call":
                        if not e.get("call_bytes") or not e.get("target"):
                            errors.append(f"{name}.{lp['name']}: incomplete member-call evidence")
                    else:
                        errors.append(f"{name}.{lp['name']}: unknown evidence kind")
    check(own_cls == 23 and base_cls == 30, f"u12 own/base class count derived {own_cls}/{base_cls}")

    # U11
    u11 = data.get("u11") or {}
    pairs = u11.get("missing_offset_property_pairs") or []
    check(len(pairs) == 16, "u11 missing pair count != 16")
    check(u11.get("missing_offset_pair_count") == 16, "u11 declared missing pair count != 16")
    check(set(u11.get("missing_offset_distinct_properties") or []) ==
          {"Speaker", "Text", "Level", "Wait", "MaxWaitSeconds"}, "u11 distinct properties mismatch")
    pair_map = {(p["class"], p["property"]): p for p in pairs}
    check(set(pair_map) == set(U11_EXPECTED_MISSING_PAIRS), "u11 missing pair set mismatch")
    for (cls_name, prop), off in U11_EXPECTED_PROPERTY_OFFSETS.items():
        p = pair_map.get((cls_name, prop))
        if not p:
            continue
        if p.get("offset") != f"0x{off:x}":
            errors.append(f"u11 {cls_name}.{prop}: offset {p.get('offset')} != 0x{off:x}")
        if not p.get("evidence"):
            errors.append(f"u11 {cls_name}.{prop}: no evidence")
    classes = u11.get("classes") or {}
    expected_u11_classes = {U11_DIALOGUE_BASE, U11_SUBLEVEL_BASE} | set(U11_DIALOGUE_CLASSES) | set(U11_SUBLEVEL_CLASSES)
    check(set(classes) == expected_u11_classes, "u11 class set mismatch")
    check(u11.get("class_count") == 9, "u11 class_count != 9")
    if (classes.get("CBS_Command_Dialogue") or {}).get("class_size") != 0x98:
        errors.append("CBS_Command_Dialogue class_size != 0x98")
    if (classes.get("BCS_ChobiCommand_SubLevelBase") or {}).get("class_size") != 0xC8:
        errors.append("SubLevelBase class_size != 0xc8")
    for name in U11_DIALOGUE_CLASSES:
        c = classes.get(name) or {}
        if c.get("class_size") != 0x150:
            errors.append(f"{name}: class_size != 0x150")
        props = {p["name"]: p for p in (c.get("properties") or [])}
        if (props.get("Speaker") or {}).get("offset") != "0x80":
            errors.append(f"{name}: Speaker offset != 0x80")
        if (props.get("Text") or {}).get("offset") != "0x88":
            errors.append(f"{name}: Text offset != 0x88")
        if (props.get("VoiceComponent") or {}).get("offset") != "0xd0":
            errors.append(f"{name}: VoiceComponent offset != 0xd0")
        if (props.get("WaitTimeAfterFinishTextAnimation") or {}).get("offset") != "0x98":
            errors.append(f"{name}: WaitTime offset != 0x98")
        if (props.get("MaxWaitSeconds") or {}).get("offset") != "0xa0":
            errors.append(f"{name}: dialogue MaxWaitSeconds offset != 0xa0")
        if (props.get("Level") or {}):
            errors.append(f"{name}: unexpected Level property")
    for name in U11_SUBLEVEL_CLASSES:
        c = classes.get(name) or {}
        if c.get("class_size") != 0xC8:
            errors.append(f"{name}: class_size != 0xc8")
        props = {p["name"]: p for p in (c.get("properties") or [])}
        if (props.get("Level") or {}).get("offset") != "0x98":
            errors.append(f"{name}: Level offset != 0x98")
        if (props.get("Wait") or {}).get("offset") != "0xa8":
            errors.append(f"{name}: Wait offset != 0xa8")
        if (props.get("MaxWaitSeconds") or {}).get("offset") != "0xac":
            errors.append(f"{name}: MaxWaitSeconds offset != 0xac")
    sub_base_props = {p["name"]: p for p in (classes.get(U11_SUBLEVEL_BASE, {}).get("own_properties") or [])}
    if (sub_base_props.get("Wait") or {}).get("ctor_default", {}).get("value") is not True:
        errors.append("SubLevelBase Wait default != true")
    if abs((sub_base_props.get("MaxWaitSeconds") or {}).get("ctor_default", {}).get("value", 0) - 20.0) > 1e-6:
        errors.append("SubLevelBase MaxWaitSeconds default != 20.0f")
    dlg_own = {p["name"]: p for p in (classes.get("BCS_ChobiCommand_Dialogue", {}).get("own_properties") or [])}
    if (dlg_own.get("VoiceComponent") or {}).get("offset") != "0xd0":
        errors.append("Dialogue VoiceComponent own offset != 0xd0")
    check(len(u11.get("p09_schema_corrections") or []) == 5, "u11 p09 corrections count != 5")

    # U9
    u9 = data.get("u9") or {}
    u9c = u9.get("classes") or {}
    check(set(u9c) == set(CBS_CONDITION_U9), "u9 class set mismatch")
    check(u9.get("class_count") == 4, "u9 class_count != 4")
    expected_offsets = {
        "CBS_Condition_ArgTag": {"Key": "0x38", "Tag": "0x40"},
        "CBS_Condition_Bool": {"Value": "0x38"},
        "CBS_Condition_Random": {"Probability": "0x38"},
        "CBS_Condition_ResultTag": {"Tag": "0x38"},
    }
    for name, offs in expected_offsets.items():
        c = u9c.get(name) or {}
        props = {p["name"]: p for p in (c.get("own_properties") or [])}
        for pn, off in offs.items():
            if (props.get(pn) or {}).get("offset") != off:
                errors.append(f"u9 {name}.{pn}: offset != {off}")
        if name == "CBS_Condition_Bool":
            d = (props.get("Value") or {}).get("ctor_default", {})
            if d.get("value") is not False:
                errors.append("u9 Bool.Value default != false")
        if name == "CBS_Condition_Random":
            d = (props.get("Probability") or {}).get("ctor_default", {})
            if abs(d.get("value", 0) - 0.5) > 1e-6 or d.get("raw") != "0x3f000000":
                errors.append("u9 Random.Probability default != 0.5f/0x3f000000")
        schema_props = (c.get("schema") or {}).get("properties") or []
        if not schema_props:
            errors.append(f"u9 {name}: missing schema properties")
        # ensure schema matches usmap dump own props
        um_own = [(p["name"], p["type"]) for p in um_classes[name]["own_properties"]]
        got_own = [(p["name"], p["type"]) for p in (c.get("schema") or {}).get("own_properties", [])]
        if um_own != got_own:
            errors.append(f"u9 {name}: schema own props != usmap")

    # U2
    u2 = data.get("u2") or {}
    cross = inp["cross_reference"]["schema"]
    miss_cmds = cross["commands_missing_from_schema"]
    miss_conds = cross["conditions_missing_from_schema"]
    check(u2.get("missing_class_count") == 45, "u2 missing_class_count != 45")
    check(set(u2.get("commands") or {}) == set(miss_cmds), "u2 command set mismatch")
    check(set(u2.get("conditions") or {}) == set(miss_conds), "u2 condition set mismatch")
    check(len(miss_cmds) == 33 and len(miss_conds) == 12, "inputs missing lists changed")
    for section, names in (("commands", miss_cmds), ("conditions", miss_conds)):
        for name in names:
            e = (u2.get(section) or {}).get(name) or {}
            umc = um_classes.get(name)
            if not umc:
                errors.append(f"u2 {name}: not in usmap")
                continue
            if e.get("mapping_chain") != umc["mapping_chain"]:
                errors.append(f"u2 {name}: chain mismatch")
            if e.get("own_properties") != [
                {"index": p["index"], "name": p["name"], "type": p["type"]} for p in umc["own_properties"]
            ]:
                errors.append(f"u2 {name}: own_properties mismatch")
            if e.get("total_property_count") != len(umc["properties"]):
                errors.append(f"u2 {name}: total_property_count mismatch")
            if section == "conditions":
                if e.get("layout_status") != "schema_plus_ctor_offsets_confirmed":
                    errors.append(f"u2 {name}: condition layout status mismatch")
                ct = (u12.get("conditions") or {}).get(name)
                if not ct or e.get("class_size") != ct.get("class_size"):
                    errors.append(f"u2 {name}: condition layout mismatch vs u12")
            else:
                if e.get("layout_status") not in (
                    "schema_names_types_order_from_usmap_only", "schema_plus_u11_resolved_offsets"
                ):
                    errors.append(f"u2 {name}: unexpected layout status")
                if e.get("layout_status") == "schema_plus_u11_resolved_offsets" and name not in classes:
                    errors.append(f"u2 {name}: claims u11 offsets but missing from u11")

    if errors:
        print(f"[p17-agent2-check] FAILED ({len(errors)} errors)")
        for e in errors[:40]:
            print("  -", e)
        return 1
    print(
        "[p17-agent2-check] OK conditions=53 own_prop_classes=23 base_only=30 "
        "u11_pairs=16 u11_classes=9 u9_classes=4 u2_commands=33 u2_conditions=12 total_missing=45 "
        f"json_bytes={os.path.getsize(path)} json_sha256={sha256_file(path)}"
    )
    return 0


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    g = ap.add_mutually_exclusive_group(required=True)
    g.add_argument("--build", action="store_true", help="re-derive output JSON from shipping exe disassembly")
    g.add_argument("--check", action="store_true", help="stdlib-only validation of committed output JSON")
    ap.add_argument("--exe", default=EXE_DEFAULT, help="shipping exe path (build only)")
    ap.add_argument("--out", default=OUT_JSON, help="output/checked JSON path")
    args = ap.parse_args(argv)
    if args.build:
        build_layout_closure(args.exe, args.out)
        return 0
    return check_layout_closure(args.out)


if __name__ == "__main__":
    sys.exit(main())
