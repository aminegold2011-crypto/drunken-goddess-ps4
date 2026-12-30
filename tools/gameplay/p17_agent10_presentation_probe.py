#!/usr/bin/env python3
"""Exe probe + independent oracle + vectors for p17 agent-10 presentation slice.

Disassembles the 20 BCS_ChobiCommand_* presentation/UI/fade/effect/sublevel/
stop-effect Execute bodies and constructors from the original Windows UE 5.8
shipping executable, verifies p09 sizes, CFG extents, call targets, string
literals, ctor immediate defaults and zero data constants, and generates:
  analysis/gameplay/p17_agent10_presentation_handlers.json
  tests/vectors/p17_agent10_presentation_vectors.json

The Python PyHost/py_simulate implementation is an independent mirror of
src/story/src/recovered_bcs_presentation_handlers.cpp; both emit the same
canonical ordered trace.  Use --build to regenerate outputs, --check to verify
the checked-in generated files byte-exact against the shipping exe.
"""
from __future__ import annotations

import copy
import argparse
import hashlib
import json
import struct
import sys
from pathlib import Path

import capstone
import pefile

ROOT = Path(__file__).resolve().parents[2]
EXE_PATH = Path(
    r"C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64"
    r"\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe"
)
EXE_SHA256 = "9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082"
MANIFEST_PATH = ROOT / "analysis/gameplay/p17_agent10_presentation_handlers.json"
VECTORS_PATH = ROOT / "tests/vectors/p17_agent10_presentation_vectors.json"

P09_PATH = ROOT / "analysis/gameplay/eventscript_vm_recovered.json"

GLOBAL_COLOR_VA = 0x146945600
ZERO_DATA_BLOCKS = [
    (0x14862D270, 16),
    (0x14862D280, 8),
    (0x14862D388, 16),
    (0x14862D398, 8),
]

# name/string VAs
S_HIDE_INPUT = 0x147938FD0
S_SHOW_INPUT = 0x147939480
S_HIDE_FRAME = 0x147938FB8
S_CHOBI_PLAY_OUT = 0x1478A7128
S_SHOW_OVERKILL = 0x1479396A8
S_HIDE_OVERKILL = 0x1479396D0
S_SHOW_BLACKBELT = 0x147939270
S_BLACKBELT_WIDGET = 0x147939290
S_CHOBI_SET_TEXT = 0x1478A8A10
S_SHOW_MAIN_HUD = 0x147939688
S_SHOW_SUBLEVEL = 0x1479389C8
S_HIDE_SUBLEVEL = 0x1479389A8

SPEC = {
    "HideInputGuide": dict(
        cls="BCS_ChobiCommand_HideInputGuide", exec=0x144D7F610, size=482, ctor=0x144D7F5E0,
        contract="constant_false",
        calls=[0x144cee190, 0x144d61f60, 0x143dbe0a0, 0x144d0c9b0, 0x144d61d40, 0x144e4bb80],
        strings=[(S_HIDE_INPUT, "HideInputGuide")], writes=[], base=[0x144d56330],
        mismatch=[]),
    "ShowInputGuide": dict(
        cls="BCS_ChobiCommand_ShowInputGuide", exec=0x144D87750, size=561, ctor=0x144D87710,
        contract="constant_false",
        calls=[0x144cee190, 0x144d61f60, 0x143dbe0a0, 0x144d0c9b0, 0x144d61d40,
               0x144d61c90, 0x144d61bc0, 0x144e4bd30, 0x144e4bd20],
        strings=[(S_SHOW_INPUT, "ShowInputGuide")], writes=[(0x98, 1, 4)],
        base=[0x144d56330, 0x1411e5940],
        mismatch=["p09 schema has fields at 0x98/0xa0/0xb0 as expected; exe ctor writes byte 0x98=4 and calls 0x1411e5940 on +0xa0"]),
    "ShowNoise": dict(
        cls="BCS_ChobiCommand_ShowNoise", exec=0x144D8A090, size=271, ctor=0x144D8A050,
        contract="constant_false",
        calls=[0x142f072e0, 0x144d56750, 0x144d5c9e0, 0x144ce4b10],
        strings=[], writes=[(0x98, 4, 0x3dcccccd), (0x9c, 4, 0x3f800000), (0xa0, 4, 0x41c00000)],
        base=[0x144d56330], mismatch=[]),
    "HideNoise": dict(
        cls="BCS_ChobiCommand_HideNoise", exec=0x144D7F830, size=213, ctor=0x144D7F800,
        contract="constant_false", calls=[0x142f072e0, 0x144d56750, 0x144d5c920],
        strings=[], writes=[(0x98, 4, 0x3dcccccd)], base=[0x144d56330],
        mismatch=["p09 top metadata lists default FadeSeconds 0.2; exe ctor writes 0.1f (0x3dcccccd)"]),
    "ShowGlowImage": dict(
        cls="BCS_ChobiCommand_ShowGlowImage", exec=0x144D86C60, size=451, ctor=0x144D86BD0,
        contract="constant_false",
        calls=[0x142f1e400, 0x144484390, 0x144d56750, 0x144d5c940, 0x142f072e0],
        strings=[], writes=[(0xb8, 8, 0x42480000), (0xa8, 8, 0x4049000000000000),
                           (0xb0, 8, 0x4049000000000000), (0xc0, 4, 0x3f800000),
                           (0xc4, 4, 0x3f59999a), (0xc8, 4, 0x3f000000),
                           (0xcc, 4, 0x3f800000), (0xd0, 4, 0x3f99999a),
                           (0xd4, 4, 0x3f000000)],
        base=[0x144d56330, 0x14115eda0], mismatch=[]),
    "HideGlowImages": dict(
        cls="BCS_ChobiCommand_HideGlowImages", exec=0x144D7F500, size=213, ctor=0x144D7F4D0,
        contract="constant_false", calls=[0x142f072e0, 0x144d56750, 0x144d5c910],
        strings=[], writes=[(0x98, 4, 0x3e99999a)], base=[0x144d56330], mismatch=[]),
    "HideFrame": dict(
        cls="BCS_ChobiCommand_HideFrame", exec=0x144D7F270, size=390, ctor=0x144D7F240,
        contract="constant_false",
        calls=[0x144cee190, 0x143dbe0a0, 0x144d61d40, 0x144d61e60, 0x144cf5330],
        strings=[(S_HIDE_FRAME, "HideFrame"), (S_CHOBI_PLAY_OUT, "ChobiPlayOut")],
        writes=[], base=[0x144d56330], mismatch=[]),
    "ShowScreenImage": dict(
        cls="BCS_ChobiCommand_ShowScreenImage", exec=0x144D8A530, size=395, ctor=0x144D8A4D0,
        contract="constant_false",
        calls=[0x142f1e400, 0x144484390, 0x144d5dd50, 0x144ce6800],
        strings=[], writes=[(0xb8, 8, 0x42480000), (0xa8, 8, 0x4049000000000000),
                           (0xb0, 8, 0x4049000000000000), (0xc0, 4, 0x3e99999a)],
        base=[0x144d56330, 0x14115eda0], mismatch=[]),
    "HideScreenImage": dict(
        cls="BCS_ChobiCommand_HideScreenImage", exec=0x144D7F940, size=213, ctor=0x144D7F910,
        contract="constant_false", calls=[0x142f072e0, 0x144d56750, 0x144d5dd20],
        strings=[], writes=[(0x98, 4, 0x3e4ccccd)], base=[0x144d56330], mismatch=[]),
    "ShowOverkillBonus": dict(
        cls="BCS_ChobiCommand_ShowOverkillBonus", exec=0x144D8A290, size=566, ctor=0x144D8A1D0,
        contract="constant_false",
        calls=[0x144cee190, 0x143dbe0a0, 0x144d61d40, 0x144d61c90, 0x144e762c0,
               0x144e76380, 0x144d0a140],
        strings=[(S_SHOW_OVERKILL, "ShowOverkillBonus")], writes=[],
        base=[0x144d56330, 0x1411e5940],
        mismatch=[]),
    "HideOverkillBonus": dict(
        cls="BCS_ChobiCommand_HideOverkillBonus", exec=0x144D8A200, size=136, ctor=0x144D8A1A0,
        contract="constant_false", calls=[0x144d0a140, 0x144d61d40, 0x144e76320],
        strings=[(S_HIDE_OVERKILL, "HideOverkillBonus")], writes=[], base=[0x144d56330],
        mismatch=[]),
    "ShowBlackBelt": dict(
        cls="BCS_ChobiCommand_ShowBlackBelt", exec=0x144D84450, size=423, ctor=0x144D84420,
        contract="constant_false",
        calls=[0x144cee190, 0x143dbe0a0, 0x144d61c90, 0x144d61ee0, 0x144cf5500,
               0x144d61bc0],
        strings=[(S_SHOW_BLACKBELT, "ShowBlackBelt"),
                 (S_BLACKBELT_WIDGET, "WB_MessageBlackBelt"),
                 (S_CHOBI_SET_TEXT, "ChobiSetText")],
        writes=[], base=[0x144d56330, 0x1411e5940], mismatch=[]),
    "ShowMainGameHud": dict(
        cls="BCS_ChobiCommand_ShowMainGameHud", exec=0x144D89E00, size=591, ctor=0x144D89DC0,
        contract="constant_false",
        calls=[0x143dbe0a0, 0x143dcc070, 0x1413e9c20, 0x143dc4f40],
        strings=[(S_SHOW_MAIN_HUD, "ShowMainGameHud")], writes=[(0xa8, 8, 0), (0xb0, 4, 0)],
        base=[0x144d56330, 0x14115eda0],
        mismatch=["p09 schema names InitFunction NameProperty at 0xb0; exe Execute reads an 8-byte value at unaligned 0xac (overlapping 0xa8..0xb3) and passes it to 0x1413e9c20"]),
    "WhiteOut": dict(
        cls="BCS_ChobiCommand_WhiteOut", exec=0x144D8EF70, size=386, ctor=0x144D8EED0,
        contract="conditional_yield",
        calls=[0x144d56750, 0x144d563d0, 0x141166460, 0x141168230, 0x141502df0,
               0x144d5ca30, 0x144d56700],
        strings=[], writes=[(0x98, 4, 0x3f800000), (0xa0, 1, 1)], base=[0x144d56330],
        global_refs=[GLOBAL_COLOR_VA],
        mismatch=["p09 schema lists Color struct at 0xa0 and Wait bool at 0xb0; exe ctor writes f32 Duration at 0x98, u32 Color at 0x9c (global 0x146945600=0xffffffff) and byte Wait at 0xa0"]),
    "HideWhiteOut": dict(
        cls="BCS_ChobiCommand_HideWhiteOut", exec=0x144D7FB60, size=213, ctor=0x144D7FB30,
        contract="constant_false", calls=[0x142f072e0, 0x144d56750, 0x144d5c930],
        strings=[], writes=[(0x98, 4, 0x3f000000)], base=[0x144d56330], mismatch=[]),
    "ShowSubLevel": dict(
        cls="BCS_ChobiCommand_ShowSubLevel", exec=0x144D6F8A0, size=160, ctor=0x144D6F870,
        contract="conditional_yield",
        calls=[0x144d6fc40, 0x144d702e0, 0x142a06b30, 0x1429fb590, 0x144d6fbd0],
        strings=[(S_SHOW_SUBLEVEL, "ShowSubLevel")], writes=[], base=[0x144d6fb20],
        mismatch=["p09 presets list ShowSubLevel Wait default false/MaxWait 5.0 and HideSubLevel MaxWait 3.0; exe base ctor 0x144d6fb20 writes Wait=1 at 0xa8 and MaxWaitSeconds=20.0f at 0xac"]),
    "HideSubLevel": dict(
        cls="BCS_ChobiCommand_HideSubLevel", exec=0x144D6F6B0, size=160, ctor=0x144D6F680,
        contract="conditional_yield",
        calls=[0x144d6fc40, 0x144d702e0, 0x142a06b30, 0x1429fb590, 0x144d6fbd0],
        strings=[(S_HIDE_SUBLEVEL, "HideSubLevel")], writes=[], base=[0x144d6fb20],
        mismatch=[]),
    "SpawnEffect": dict(
        cls="BCS_ChobiCommand_SpawnEffect", exec=0x144D69000, size=304, ctor=0x144D68F80,
        contract="constant_false",
        calls=[0x1447e33d0, 0x144484390, 0x14475d590, 0x1412bc710],
        strings=[], writes=[], base=[0x144d56330, 0x14115eda0],
        data_refs=[0x14862d270, 0x14862d280, 0x14862d388, 0x14862d398],
        mismatch=["p09 schema places Rotation at 0xb8 and Name at 0xc8; exe ctor zeroes Location 24 bytes at 0xa8, Rotation 24 bytes at 0xc0, Name qword at 0xd8"]),
    "StopEffect": dict(
        cls="BCS_ChobiCommand_StopEffect", exec=0x144D69160, size=485, ctor=0x144D69130,
        contract="constant_false",
        calls=[0x141474ff0, 0x14462c410, 0x1414f3910, 0x142629a30, 0x1423f3900],
        strings=[], writes=[], base=[0x144d56330], mismatch=[]),
    "StopEffectImmediate": dict(
        cls="BCS_ChobiCommand_StopEffectImmediate", exec=0x144D69160, size=485, ctor=0x144D69350,
        contract="constant_false",
        calls=[0x141474ff0, 0x14462c410, 0x1414f3910, 0x142629a30, 0x1423f3900],
        strings=[], writes=[(0xa0, 1, 1)], base=[0x144d69130], mismatch=[]),
}


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


class PeImage:
    def __init__(self):
        if not EXE_PATH.exists():
            raise SystemExit("shipping exe not found: %s" % EXE_PATH)
        self.pe = pefile.PE(str(EXE_PATH), fast_load=True)
        self.pe.parse_data_directories()
        self.image_base = self.pe.OPTIONAL_HEADER.ImageBase
        self.data = EXE_PATH.read_bytes()
        self.sections = []
        for s in self.pe.sections:
            self.sections.append((self.pe.OPTIONAL_HEADER.ImageBase + s.VirtualAddress,
                                  s.Misc_VirtualSize, s.PointerToRawData, s.SizeOfRawData,
                                  s.Name.rstrip(b"\0").decode("ascii", "replace")))
        self.pdata = {}
        self.pdata_rows = {}
        for entry in getattr(self.pe, "DIRECTORY_ENTRY_EXCEPTION", []):
            r = entry.struct
            begin = self.image_base + r.BeginAddress
            end = self.image_base + r.EndAddress
            self.pdata.setdefault(begin, []).append((begin, end))
            self.pdata_rows[begin] = end
        self.md = capstone.Cs(capstone.CS_ARCH_X86, capstone.CS_MODE_64)
        self.md.detail = True

    def rva(self, va):
        return va - self.image_base

    def section_of(self, va):
        for start, vsize, _, _, name in self.sections:
            if start <= va < start + vsize:
                return name
        return None

    def read(self, va, size):
        rva = self.rva(va)
        off = self.pe.get_offset_from_rva(rva)
        return self.data[off:off + size]

    def u32(self, va):
        return struct.unpack("<I", self.read(va, 4))[0]

    def utf16(self, va, max_chars=128):
        raw = self.read(va, max_chars * 2)
        out = []
        for i in range(0, len(raw) - 1, 2):
            ch = raw[i] | (raw[i + 1] << 8)
            if ch == 0:
                break
            out.append(chr(ch))
        return "".join(out)

    def function_cfg(self, start):
        work = [start]
        seen = {}
        complete = True
        for _ in range(20000):
            if not work:
                break
            va = work.pop()
            while va not in seen:
                raw = self.read(va, 15)
                ins = list(self.md.disasm(raw, va, count=1))
                if not ins:
                    complete = False
                    break
                ins = ins[0]
                seen[va] = ins
                groups = set(ins.groups)
                if capstone.x86.X86_GRP_JUMP in groups:
                    if ins.mnemonic == "jmp" and ins.operands and ins.operands[0].type == capstone.x86.X86_OP_IMM:
                        work.append(ins.operands[0].imm)
                    elif ins.mnemonic != "jmp" and ins.operands and ins.operands[0].type == capstone.x86.X86_OP_IMM:
                        work.append(ins.operands[0].imm)
                        va = ins.address + ins.size
                        continue
                    else:
                        complete = False
                    break
                va = ins.address + ins.size
                if capstone.x86.X86_GRP_RET in groups:
                    break
        ordered = sorted(seen.values(), key=lambda i: i.address)
        if not ordered:
            return [], 0, False
        extent = max(i.address + i.size for i in ordered) - start
        return ordered, extent, complete

    def linear(self, start, size):
        return list(self.md.disasm(self.read(start, size), start))

    def rip_targets(self, insns):
        out = []
        for ins in insns:
            for op in ins.operands:
                if op.type == capstone.x86.X86_OP_MEM and op.mem.base == capstone.x86.X86_REG_RIP:
                    out.append(ins.address + ins.size + op.mem.disp)
        return out


class Checks:
    def __init__(self):
        self.total = 0
        self.failures = []

    def ok(self, cond, label):
        self.total += 1
        if not cond:
            self.failures.append(label)


def ctor_stores(insns):
    vals = {}
    stores = []
    for ins in insns:
        ops = ins.operands
        mn = ins.mnemonic
        if mn in ("mov", "movabs") and len(ops) == 2 and ops[0].type == capstone.x86.X86_OP_REG and ops[1].type == capstone.x86.X86_OP_IMM:
            vals[ins.reg_name(ops[0].reg)] = ops[1].imm & 0xFFFFFFFFFFFFFFFF
        elif mn == "xor" and len(ops) == 2 and ops[0].type == capstone.x86.X86_OP_REG and ops[1].type == capstone.x86.X86_OP_REG and ops[0].reg == ops[1].reg:
            vals[ins.reg_name(ops[0].reg)] = 0
        elif mn == "mov" and len(ops) == 2 and ops[0].type == capstone.x86.X86_OP_MEM and ops[1].type == capstone.x86.X86_OP_IMM:
            base = ins.reg_name(ops[0].mem.base)
            if base in ("rbx", "rcx") and ops[0].mem.index == 0:
                stores.append((ops[0].mem.disp, ops[0].size, ops[1].imm & ((1 << (8 * ops[0].size)) - 1)))
        elif mn == "mov" and len(ops) == 2 and ops[0].type == capstone.x86.X86_OP_MEM and ops[1].type == capstone.x86.X86_OP_REG:
            base = ins.reg_name(ops[0].mem.base)
            rname = ins.reg_name(ops[1].reg)
            alias = rname
            if alias not in vals:
                if alias.startswith("e"):
                    cand = "r" + alias[1:]
                elif alias.startswith("r"):
                    cand = "e" + alias[1:]
                else:
                    cand = alias
                if cand in vals:
                    alias = cand
            if base in ("rbx", "rcx") and ops[0].mem.index == 0 and ops[0].size <= 8 and alias in vals:
                mask = (1 << (8 * ops[0].size)) - 1
                stores.append((ops[0].mem.disp, ops[0].size, vals[alias] & mask))
    return stores


SEMANTICS = {
    "HideFrame": "registry_hide_frame",
    "HideGlowImages": "ui_component_fade_hide_0x144d5c910",
    "HideInputGuide": "registry_input_guide_hide",
    "HideNoise": "ui_component_fade_hide_0x144d5c920",
    "HideOverkillBonus": "registry_overkill_hide",
    "HideScreenImage": "ui_component_fade_hide_0x144d5dd20",
    "HideSubLevel": "sublevel_hide",
    "HideWhiteOut": "ui_component_fade_hide_0x144d5c930",
    "ShowBlackBelt": "registry_black_belt_set_text",
    "ShowGlowImage": "instanced_show_glow_image",
    "ShowInputGuide": "registry_input_guide_show",
    "ShowMainGameHud": "instanced_widget_main_game_hud",
    "ShowNoise": "ui_component_noise_show",
    "ShowOverkillBonus": "registry_overkill_show",
    "ShowScreenImage": "instanced_show_screen_image",
    "ShowSubLevel": "sublevel_show",
    "SpawnEffect": "spawn_effect",
    "StopEffect": "stop_effect",
    "StopEffectImmediate": "stop_effect_immediate",
    "WhiteOut": "fade_whiteout",
}


def build_manifest(pe: PeImage, checks: Checks):
    checks.ok(EXE_PATH.exists() and sha256_file(EXE_PATH) == EXE_SHA256, "exe.sha256")
    p09 = json.loads(P09_PATH.read_text(encoding="utf-8"))
    p09_cmds = {}
    for section in ("commands", "handlers", "classes"):
        val = p09.get(section)
        if isinstance(val, list):
            for item in val:
                if isinstance(item, dict) and item.get("class_name"):
                    p09_cmds[item["class_name"]] = item
        elif isinstance(val, dict):
            for k, v in val.items():
                if isinstance(v, dict):
                    p09_cmds.setdefault(k, v)

    constants = {}
    for va, size in ZERO_DATA_BLOCKS + [(GLOBAL_COLOR_VA, 4)]:
        constants[hex(va)] = pe.read(va, size).hex()
    checks.ok(pe.u32(GLOBAL_COLOR_VA) == 0xFFFFFFFF, "constants.global_color_ffffffff")
    for va, size in ZERO_DATA_BLOCKS:
        checks.ok(pe.read(va, size) == bytes(size), "constants.zero." + hex(va))

    out_handlers = []
    for short in sorted(SPEC.keys(), key=lambda s: SPEC[s]["cls"]):
        spec = SPEC[short]
        label = short
        exec_va = spec["exec"]
        ctor_va = spec["ctor"]
        checks.ok(pe.section_of(exec_va) == ".text", label + ".execute_in_text")
        checks.ok(pe.section_of(ctor_va) == ".text", label + ".ctor_in_text")
        groups = pe.pdata.get(exec_va)
        checks.ok(bool(groups), label + ".pdata_entry")
        # Chained unwind info partitions a function across several .pdata rows.
        pdata_end = exec_va
        pd = pe.pdata_rows
        target_end = exec_va + spec["size"]
        while pdata_end < target_end and pdata_end in pd and pd[pdata_end] > pdata_end:
            pdata_end = pd[pdata_end]
        checks.ok(pdata_end >= target_end, label + ".pdata_chain_covers_execute")
        insns, cfg_size, complete = pe.function_cfg(exec_va)
        checks.ok(complete and cfg_size == spec["size"], label + ".cfg_complete_size")
        exec_bytes = pe.read(exec_va, spec["size"])
        calls = sorted({ins.operands[0].imm for ins in insns
                        if ins.mnemonic == "call" and ins.operands and ins.operands[0].type == capstone.x86.X86_OP_IMM})
        for c in spec["calls"]:
            checks.ok(c in calls, label + ".call." + hex(c))
        for sva, text in spec["strings"]:
            checks.ok(pe.section_of(sva) in (".rdata", ".data"), label + ".string_section." + hex(sva))
            checks.ok(pe.utf16(sva) == text, label + ".string_text." + hex(sva))
            checks.ok(sva in pe.rip_targets(insns), label + ".string_rip_ref." + hex(sva))
        for target, text in spec["strings"]:
            if target != sva:
                pass
        for dva in spec.get("data_refs", []):
            checks.ok(pe.read(dva, 8) == bytes(8), label + ".data_zero." + hex(dva))

        ctor_groups = pe.pdata.get(ctor_va)
        checks.ok(bool(ctor_groups), label + ".ctor_pdata")
        ctor_end = ctor_groups[0][1] if ctor_groups else ctor_va + 16
        ctor_size = ctor_end - ctor_va
        ctor_insns = pe.linear(ctor_va, ctor_size)
        ctor_calls = sorted({ins.operands[0].imm for ins in ctor_insns
                             if ins.mnemonic == "call" and ins.operands and ins.operands[0].type == capstone.x86.X86_OP_IMM})
        for b in spec["base"]:
            checks.ok(b in ctor_calls, label + ".ctor_base_call." + hex(b))
        actual_stores = ctor_stores(ctor_insns)
        store_tuples = {(o, w, v) for (o, w, v) in actual_stores}
        for expected in spec["writes"]:
            checks.ok(tuple(expected) in store_tuples, label + ".ctor_store." + hex(expected[0]))
        for gva in spec.get("global_refs", []):
            checks.ok(gva in pe.rip_targets(ctor_insns), label + ".ctor_global_ref." + hex(gva))
            checks.ok(pe.u32(gva) == 0xFFFFFFFF, label + ".global_value_ffffffff")

        p09_item = p09_cmds.get(spec["cls"], {})
        p09_size = p09_item.get("execute_size")
        out_handlers.append({
            "class_name": spec["cls"],
            "short_name": short,
            "semantics_id": SEMANTICS[short],
            "execute_va": hex(exec_va),
            "execute_size": cfg_size,
            "p09_execute_size": p09_size,
            "p09_size_matches_cfg": p09_size == cfg_size if isinstance(p09_size, int) else None,
            "execute_sha256": hashlib.sha256(exec_bytes).hexdigest(),
            "pdata_end": hex(pdata_end),
            "ctor_va": hex(ctor_va),
            "ctor_size": ctor_size,
            "ctor_sha256": hashlib.sha256(pe.read(ctor_va, ctor_size)).hexdigest(),
            "ctor_calls": [hex(c) for c in ctor_calls],
            "ctor_immediate_stores": [
                {"offset": hex(o), "width": w, "value": hex(v)} for (o, w, v) in sorted(actual_stores)
            ],
            "return_contract": spec["contract"],
            "direct_calls": [hex(c) for c in calls],
            "required_calls": [hex(c) for c in spec["calls"]],
            "strings": [{"va": hex(va), "text": text} for va, text in spec["strings"]],
            "schema_mismatches": spec.get("mismatch", []),
        })

    manifest = {
        "schema": "p17_agent10_bcs_presentation_handlers/v1",
        "task": "p17",
        "agent": 10,
        "slice": "presentation/UI/fade/effect/sublevel/stop-effect unique 20 classes",
        "source_exe": {
            "path_hint": str(EXE_PATH).replace("\\", "/"),
            "sha256": EXE_SHA256,
        },
        "constants": constants,
        "handlers": out_handlers,
        "scope": {
            "modeled": len(out_handlers),
            "presentation_classes_in_p17": 24,
            "already_modeled_by_agent36": [
                "BCS_ChobiCommand_SetScreenDark", "BCS_ChobiCommand_ResetScreenDark",
                "BCS_ChobiCommand_SetVignette", "BCS_ChobiCommand_ResetVignette",
            ],
            "claimed_elsewhere": [
                "BCS_ChobiCommand_EnableDrunkEffect", "BCS_ChobiCommand_SetDrunkEffectLevel",
                "BCS_ChobiCommand_SetPresentationLevel", "BCS_ChobiCommand_SetKeyItemDisplayHidden",
            ],
        },
        "verification": {
            "checks_run": 0,
            "failures": 0,
            "method": "PE section/pdata/CFG extent, Execute byte sha256, call target membership, rip-relative UTF-16 string references, ctor base-call and immediate-store decode, rdata zero/global-0xffffffff checks",
        },
    }
    return manifest


# ---------------------------------------------------------------------------
# Independent Python oracle (mirrors recovered_bcs_presentation_handlers.cpp)
# ---------------------------------------------------------------------------

def R(kind, u=0, aux=0, text=None, data=b""):
    return {"kind": kind, "u": u, "aux": aux, "text": text, "data": data}


def handle(v): return R("handle", v)
def command(): return R("command")
def cmdptr(off): return R("cmdptr", 0, off)
def localptr(off): return R("localptr", 0, off)
def u8(v): return R("u8", v & 0xFF)
def u32(v): return R("u32", v & 0xFFFFFFFF)
def u64(v): return R("u64", v & 0xFFFFFFFFFFFFFFFF)
def f32_bits(bits): return R("f32", bits & 0xFFFFFFFF)
def string(va, text): return R("str", va, 0, text)
def fieldptr(h, off): return R("fieldptr", h, off)
def bytesarg(data): return R("bytes", len(data), len(data), None, bytes(data))


def fmt_arg(a):
    k, u, aux = a["kind"], a["u"], a["aux"]
    if k == "handle": return "h:0x%x" % u
    if k == "command": return "cmd"
    if k == "cmdptr": return "cmd+0x%x" % aux
    if k == "localptr": return "local+0x%x" % aux
    if k == "u8": return "u8:0x%x" % (u & 0xFF)
    if k == "u32": return "u32:0x%x" % (u & 0xFFFFFFFF)
    if k == "i32": return "i32:%d" % (u - (1 << 32) if u & 0x80000000 else u)
    if k == "u64": return "u64:0x%x" % u
    if k == "f32": return "f32:0x%08x" % (u & 0xFFFFFFFF)
    if k == "fname": return "fname:0x%x" % u
    if k == "str": return 'str:0x%x:"%s"' % (u, a["text"])
    if k == "fieldptr": return "f:h:0x%x+0x%x" % (u, aux)
    if k == "bytes": return "bt:%d:%s" % (len(a["data"]), a["data"].hex())
    return "?"


def fmt_args(args):
    return "[" + ", ".join(fmt_arg(a) for a in args) + "]"


def f32_bits_py(bits):
    return struct.unpack("<f", struct.pack("<I", bits & 0xFFFFFFFF))[0]


def f32_bits_from_py(value):
    return struct.unpack("<I", struct.pack("<f", value))[0]


class CommandBytesPy:
    def __init__(self):
        self.b = bytearray(0x100)

    def u8(self, off): return self.b[off]
    def u32(self, off): return struct.unpack_from("<I", self.b, off)[0]
    def u64(self, off): return struct.unpack_from("<Q", self.b, off)[0]
    def f32bits(self, off): return self.u32(off)
    def f32(self, off): return f32_bits_py(self.u32(off))

    def set_u8(self, off, v): self.b[off] = v & 0xFF
    def set_u32(self, off, v): struct.pack_into("<I", self.b, off, v & 0xFFFFFFFF)
    def set_u64(self, off, v): struct.pack_into("<Q", self.b, off, v & 0xFFFFFFFFFFFFFFFF)
    def set_f32bits(self, off, bits): self.set_u32(off, bits)


class PyHost:
    def __init__(self, cfg):
        self.ret = cfg.get("returns", {})
        self.u8m = cfg.get("u8", {})
        self.u32m = cfg.get("u32", {})
        self.u64m = cfg.get("u64", {})
        self.s64 = cfg.get("stack64", {})
        self.s32 = cfg.get("stack32", {})
        self.arr = cfg.get("array64", {})
        self.fname = cfg.get("fname", {})
        self.trace = []

    def call(self, va, args):
        res = self.ret.get(va, 0) & 0xFFFFFFFFFFFFFFFF
        self.trace.append("call 0x%x %s -> 0x%x" % (va, fmt_args(args), res))
        return res

    def vcall(self, obj, slot, args):
        res = self.ret.get(("vcall", obj, slot), 0) & 0xFFFFFFFFFFFFFFFF
        self.trace.append("vcall h:0x%x 0x%x %s -> 0x%x" % (obj, slot, fmt_args(args), res))
        return res

    def vcmd(self, cmd, slot, args):
        res = self.ret.get(("vcmd", slot), 0) & 0xFFFFFFFFFFFFFFFF
        self.trace.append("vcmd 0x%x %s -> 0x%x" % (slot, fmt_args(args), res))
        return res

    def weak(self, target, cand):
        res = bool(self.ret.get(("weak", target, cand), 0))
        self.trace.append("weak h:0x%x h:0x%x -> %s" % (target, cand, "true" if res else "false"))
        return res

    def load_u8(self, obj, off):
        val = self.u8m.get((obj, off), 0) & 0xFF
        self.trace.append("load8 h:0x%x +0x%x -> u8:0x%x" % (obj, off, val))
        return val

    def load_u32(self, obj, off):
        val = self.u32m.get((obj, off), 0) & 0xFFFFFFFF
        self.trace.append("load32 h:0x%x +0x%x -> u32:0x%x" % (obj, off, val))
        return val

    def load_u64(self, obj, off):
        val = self.u64m.get((obj, off), 0) & 0xFFFFFFFFFFFFFFFF
        self.trace.append("load64 h:0x%x +0x%x -> 0x%x" % (obj, off, val))
        return val

    def store_u64(self, obj, off, val):
        self.u64m[(obj, off)] = val
        self.trace.append("store64 h:0x%x +0x%x = 0x%x" % (obj, off, val & 0xFFFFFFFFFFFFFFFF))

    def fname_flags(self, idx):
        val = self.fname.get(idx & 0xFFFFFFFF, 0) & 0xFFFFFFFF
        self.trace.append("fname 0x%x -> flags 0x%08x" % (idx & 0xFFFFFFFF, val))
        return val

    def stack_load_u64(self, off):
        val = self.s64.get(off, 0) & 0xFFFFFFFFFFFFFFFF
        self.trace.append("stack64 +0x%x -> 0x%x" % (off, val))
        return val

    def stack_load_u32(self, off):
        val = self.s32.get(off, 0) & 0xFFFFFFFF
        self.trace.append("stack32 +0x%x -> u32:0x%x" % (off, val))
        return val

    def stack_store_u32(self, off, val):
        self.s32[off] = val & 0xFFFFFFFF
        self.trace.append("stackstore32 +0x%x = u32:0x%x" % (off, val & 0xFFFFFFFF))

    def array_load_u64(self, arr, idx):
        val = self.arr.get((arr, idx & 0xFFFFFFFF), 0) & 0xFFFFFFFFFFFFFFFF
        self.trace.append("array64 h:0x%x [0x%x] -> 0x%x" % (arr, idx & 0xFFFFFFFF, val))
        return val


def p_alive_weak(host, obj, weak_va):
    weak = host.call(weak_va, [u32(0)])
    return weak != 0 and host.weak(obj, weak)


def p_resolve_named(host, field, name_va, name, ref_fast, ref_slow, out_off, temp_fast, temp_slow):
    g = host.call(0x144CEE190, [u32(0)])
    if host.load_u64(g, 0x118) == 0:
        host.call(0x1413EE610, [handle(g)])
    reg = host.load_u64(g, 0x118)
    if reg != 0:
        host.call(0x144B64F60, [localptr(ref_fast), fieldptr(reg, field)])
        host.call(0x144D61F60, [localptr(out_off), localptr(ref_fast), string(name_va, name)])
        temp = host.stack_load_u64(temp_fast)
        if temp != 0:
            host.call(0x1411C4430, [handle(temp)])
    else:
        host.call(0x141178C10, [localptr(ref_slow)])
        host.call(0x144D61F60, [localptr(out_off), localptr(ref_slow), string(name_va, name)])
        temp = host.stack_load_u64(temp_slow)
        if temp != 0:
            host.call(0x1411C4430, [handle(temp)])
    return host.stack_load_u64(out_off)


def p_resolve_input(host, show):
    out = 0x98 if show else 0x88
    name = "ShowInputGuide" if show else "HideInputGuide"
    sva = S_SHOW_INPUT if show else S_HIDE_INPUT
    obj = p_resolve_named(host, 0x1F8, sva, name, 0x48, 0x20, out, 0x60, 0x38)
    if obj == 0: return 0
    if not p_alive_weak(host, obj, 0x143DBE0A0): return 0
    reload_ = host.stack_load_u64(out)
    if reload_ == 0: return 0
    weak2 = host.call(0x143DBE0A0, [u32(0)])
    selected = 0
    if weak2 != 0 and host.weak(reload_, weak2):
        selected = reload_
    weak3 = host.call(0x144D0C9B0, [u32(0)])
    if weak3 == 0: return 0
    if not host.weak(selected, weak3): return 0
    return reload_


def p_resolve_comp(host, weak_va):
    world = host.vcmd(None, 0x170, [])
    if world == 0: return 0
    weak = host.call(weak_va, [u32(0)])
    if weak != 0:
        weak2 = host.call(weak_va, [u32(0)])
        if weak2 == 0 or not host.weak(weak, weak2):
            weak = 0
    return host.call(0x142F072E0, [fieldptr(world, 0x9E8), handle(weak)])


def py_simulate(short, cmd, cfg):
    host = PyHost(cfg)
    res = p_execute(short, cmd, host)
    return res, host.trace


def p_execute(name, cmd, host):
    if name == "HideInputGuide":
        obj = p_resolve_input(host, False)
        if obj == 0: return False
        world = host.vcmd(None, 0x170, [])
        found = host.call(0x144D61D40, [handle(world), localptr(0x90), string(S_HIDE_INPUT, "HideInputGuide")])
        if found != 0:
            host.call(0x144E4BB80, [handle(found)])
        return False
    if name == "ShowInputGuide":
        obj = p_resolve_input(host, True)
        if obj == 0: return False
        world = host.vcmd(None, 0x170, [])
        target = host.call(0x144D61D40, [handle(world), localptr(0xA0), string(S_SHOW_INPUT, "ShowInputGuide")])
        if target == 0:
            world = host.vcmd(None, 0x170, [])
            target = host.call(0x144D61C90, [handle(world), localptr(0xA0), string(S_SHOW_INPUT, "ShowInputGuide")])
            if target == 0: return False
            if not (host.call(0x144D61BC0, [handle(target), string(S_SHOW_INPUT, "ShowInputGuide")]) & 0xFF):
                return False
        host.call(0x144E4BD30, [handle(target), u8(cmd.u8(0x98)), cmdptr(0xA0)])
        host.call(0x144E4BD20, [handle(target), u8(cmd.u8(0xB0))])
        return False
    if name == "ShowNoise":
        comp = p_resolve_comp(host, 0x144CE4B10)
        if comp == 0: return False
        fps = cmd.f32(0xA0)
        opacity = cmd.f32(0x9C)
        wait = host.call(0x144D56750, [command()]) & 0xFF
        duration = 0.0 if wait else cmd.f32(0x98)
        host.call(0x144D5C9E0, [handle(comp), f32_bits(f32_bits_from_py(duration)),
                                f32_bits(f32_bits_from_py(opacity)), f32_bits(f32_bits_from_py(fps))])
        return False
    if name == "HideNoise":
        comp = p_resolve_comp(host, 0x144CE4B10)
        if comp == 0: return False
        wait = host.call(0x144D56750, [command()]) & 0xFF
        duration = 0.0 if wait else cmd.f32(0x98)
        host.call(0x144D5C920, [handle(comp), f32_bits(f32_bits_from_py(duration))])
        return False
    if name == "HideGlowImages":
        comp = p_resolve_comp(host, 0x144CE4B10)
        if comp == 0: return False
        wait = host.call(0x144D56750, [command()]) & 0xFF
        duration = 0.0 if wait else cmd.f32(0x98)
        host.call(0x144D5C910, [handle(comp), f32_bits(f32_bits_from_py(duration))])
        return False
    if name == "HideScreenImage":
        comp = p_resolve_comp(host, 0x144CE6800)
        if comp == 0: return False
        wait = host.call(0x144D56750, [command()]) & 0xFF
        duration = 0.0 if wait else cmd.f32(0x98)
        host.call(0x144D5DD20, [handle(comp), f32_bits(f32_bits_from_py(duration))])
        return False
    if name == "HideWhiteOut":
        comp = p_resolve_comp(host, 0x144CE4B10)
        if comp == 0: return False
        wait = host.call(0x144D56750, [command()]) & 0xFF
        duration = 0.0 if wait else cmd.f32(0x98)
        host.call(0x144D5C930, [handle(comp), f32_bits(f32_bits_from_py(duration))])
        return False
    if name == "ShowGlowImage":
        typ = host.call(0x142F1E400, [u32(0)])
        inst = host.call(0x144484390, [cmdptr(0x98), command(), handle(typ)])
        if inst == 0: return False
        typ2 = host.call(0x142F1E400, [u32(0)])
        inner = host.load_u64(inst, 0x10)
        if not host.weak(inner, typ2): return False
        if not (cmd.f32(0xB8) > 0.0): return False
        world = host.vcmd(None, 0x170, [])
        if world == 0: return False
        weak = host.call(0x144CE4B10, [u32(0)])
        if weak != 0:
            weak2 = host.call(0x144CE4B10, [u32(0)])
            if weak2 == 0 or not host.weak(weak, weak2):
                weak = 0
        comp = host.call(0x142F072E0, [fieldptr(world, 0x9E8), handle(weak)])
        if comp == 0: return False
        wait = host.call(0x144D56750, [command()]) & 0xFF
        fade = 0.0 if wait else cmd.f32(0xD4)
        host.call(0x144D5C940, [handle(comp), handle(inst), bytesarg(bytes(cmd.b[0xA8:0xB8])),
                                f32_bits(cmd.u32(0xB8)), f32_bits(cmd.u32(0xBC)),
                                bytesarg(bytes(cmd.b[0xC0:0xD0])), f32_bits(cmd.u32(0xD0)),
                                f32_bits(f32_bits_from_py(fade))])
        return False
    if name == "ShowScreenImage":
        if not (cmd.f32(0xB8) > 0.0): return False
        typ = host.call(0x142F1E400, [u32(0)])
        inst = host.call(0x144484390, [cmdptr(0x98), command(), handle(typ)])
        if inst == 0: return False
        typ2 = host.call(0x142F1E400, [u32(0)])
        inner = host.load_u64(inst, 0x10)
        if not host.weak(inner, typ2): return False
        world = host.vcmd(None, 0x170, [])
        if world == 0: return False
        weak = host.call(0x144CE6800, [u32(0)])
        if weak != 0:
            weak2 = host.call(0x144CE6800, [u32(0)])
            if weak2 == 0 or not host.weak(weak, weak2):
                weak = 0
        comp = host.call(0x142F072E0, [fieldptr(world, 0x9E8), handle(weak)])
        if comp == 0: return False
        wait = host.call(0x144D56750, [command()]) & 0xFF
        fade = 0.0 if wait else cmd.f32(0xC0)
        host.call(0x144D5DD50, [handle(comp), handle(inst), bytesarg(bytes(cmd.b[0xA8:0xB8])),
                                f32_bits(cmd.u32(0xB8)), f32_bits(cmd.u32(0xBC)),
                                f32_bits(f32_bits_from_py(fade))])
        return False
    if name == "HideFrame":
        obj = p_resolve_named(host, 0x1D0, S_HIDE_FRAME, "HideFrame", 0x48, 0x20, 0x88, 0x60, 0x38)
        if obj == 0: return False
        if not p_alive_weak(host, obj, 0x143DBE0A0): return False
        world = host.vcmd(None, 0x170, [])
        found = host.call(0x144D61D40, [handle(world), localptr(0x90), string(S_HIDE_FRAME, "HideFrame")])
        if found != 0:
            if host.call(0x144D61E60, [handle(found), string(S_CHOBI_PLAY_OUT, "ChobiPlayOut")]) & 0xFF:
                host.call(0x144CF5330, [handle(found)])
            else:
                host.vcall(found, 0x2C0, [])
        return False
    if name == "ShowOverkillBonus":
        obj = p_resolve_named(host, 0x180, S_SHOW_OVERKILL, "ShowOverkillBonus", 0x48, 0x20, 0x98, 0x60, 0x38)
        if obj == 0: return False
        if not p_alive_weak(host, obj, 0x143DBE0A0): return False
        obj = host.stack_load_u64(0x98)
        if obj == 0: return False
        world = host.vcmd(None, 0x170, [])
        fast = host.call(0x144D61D40, [handle(world), localptr(0xA0), string(S_SHOW_OVERKILL, "ShowOverkillBonus")])
        if fast != 0:
            weak = host.call(0x144D0A140, [u32(0)])
            inner = host.load_u64(fast, 0x10)
            if host.weak(inner, weak):
                if host.load_u8(fast, 0x4A1) != 0:
                    host.call(0x144E762C0, [handle(fast)])
                host.call(0x144E76380, [handle(fast), cmdptr(0x98)])
                return False
        world2 = host.vcmd(None, 0x170, [])
        fb = host.call(0x144D61C90, [handle(world2), localptr(0xA8), string(S_SHOW_OVERKILL, "ShowOverkillBonus")])
        if fb == 0: return False
        weak2 = host.call(0x144D0A140, [u32(0)])
        inner = host.load_u64(fb, 0x10)
        if not host.weak(inner, weak2): return False
        if not (host.call(0x144D61BC0, [handle(fb), string(S_SHOW_OVERKILL, "ShowOverkillBonus")]) & 0xFF):
            return False
        host.call(0x144E762C0, [handle(fb)])
        host.call(0x144E76380, [handle(fb), cmdptr(0x98)])
        return False
    if name == "HideOverkillBonus":
        host.call(0x144D0A140, [u32(0)])
        world = host.vcmd(None, 0x170, [])
        obj = host.call(0x144D61D40, [handle(world), localptr(0x30), string(S_HIDE_OVERKILL, "HideOverkillBonus")])
        if obj == 0: return False
        weak2 = host.call(0x144D0A140, [u32(0)])
        inner = host.load_u64(obj, 0x10)
        if host.weak(inner, weak2):
            host.call(0x144E76320, [handle(obj)])
        return False
    if name == "ShowBlackBelt":
        obj = p_resolve_named(host, 0x158, S_SHOW_BLACKBELT, "ShowBlackBelt", 0x48, 0x20, 0x88, 0x60, 0x38)
        if obj == 0: return False
        if not p_alive_weak(host, obj, 0x143DBE0A0): return False
        world = host.vcmd(None, 0x170, [])
        target = host.call(0x144D61C90, [handle(world), localptr(0x90), string(S_SHOW_BLACKBELT, "ShowBlackBelt")])
        if target == 0: return False
        if not (host.call(0x144D61EE0, [handle(target), string(S_SHOW_BLACKBELT, "ShowBlackBelt"),
                                        string(S_BLACKBELT_WIDGET, "WB_MessageBlackBelt"),
                                        string(S_CHOBI_SET_TEXT, "ChobiSetText")]) & 0xFF):
            return False
        host.call(0x144CF5500, [handle(target), cmdptr(0x98)])
        host.call(0x144D61BC0, [handle(target), string(S_SHOW_BLACKBELT, "ShowBlackBelt")])
        return False
    if name == "ShowMainGameHud":
        widget = cmd.u64(0xA0)
        if widget == 0: return False
        weak1 = host.call(0x143DBE0A0, [u32(0)])
        created = host.vcall(widget, 0x8, [handle(weak1)])
        if created == 0: return False
        if not p_alive_weak(host, created, 0x143DBE0A0): return False
        world = host.vcmd(None, 0x170, [])
        if world == 0: return False
        host.call(0x143DCC070, [handle(world), localptr(0x20), localptr(0x40), u8(1)])
        out_ptr = host.stack_load_u64(0x20)
        out_count = host.stack_load_u32(0x28)
        aborted = False
        for i in range(out_count):
            entry = host.array_load_u64(out_ptr, i)
            if entry == 0: continue
            idx = host.load_u32(entry, 0xC)
            if (host.fname_flags(idx) & 0x10200000) == 0:
                aborted = True
                break
        if aborted:
            if out_ptr != 0: host.call(0x1411C4430, [handle(out_ptr)])
            return False
        init_owner = 0
        if cmd.u64(0xAC) != 0:
            weak3 = host.call(0x143DBE0A0, [u32(0)])
            if weak3 != 0 and host.weak(created, weak3):
                init_owner = created
            init = host.call(0x1413E9C20, [handle(init_owner), u64(cmd.u64(0xAC)), u32(1)])
            if init == 0:
                if out_ptr != 0: host.call(0x1411C4430, [handle(out_ptr)])
                return False
            if host.load_u8(init, 0xB4) != 0:
                if out_ptr != 0: host.call(0x1411C4430, [handle(out_ptr)])
                return False
            init_owner = init
        hud = host.call(0x144D61C90, [handle(world), localptr(0x40), string(S_SHOW_MAIN_HUD, "ShowMainGameHud")])
        if hud == 0:
            if out_ptr != 0: host.call(0x1411C4430, [handle(out_ptr)])
            return False
        if init_owner != 0:
            host.vcall(hud, 0x250, [handle(init_owner), u32(0)])
        host.call(0x143DC4F40, [handle(hud), u32(cmd.u32(0xA8))])
        if out_ptr != 0: host.call(0x1411C4430, [handle(out_ptr)])
        return False
    if name == "WhiteOut":
        world = host.vcmd(None, 0x170, [])
        if world == 0: return False
        comp = host.call(0x144D8EE50, [handle(world)])
        if comp == 0: return False
        wait = host.call(0x144D56750, [command()]) & 0xFF
        duration = 0.0 if wait else cmd.f32(0x98)
        color = cmd.u32(0x9C)
        if cmd.u8(0xA0) != 0 and duration > 0.0:
            host.call(0x144D563D0, [command()])
            d = host.call(0x141166460, [u32(0x28), localptr(0x20)])
            if d != 0:
                ctx = host.call(0x141168230, [])
                host.store_u64(d, 0x10, ctx)
                host.store_u64(d, 0x18, 0)
                host.call(0x141502DF0, [fieldptr(d, 0x18), localptr(0x60)])
                host.store_u64(d, 0x20, 0x144D56700)
            busy = host.call(0x144D5CA30, [handle(comp), f32_bits(f32_bits_from_py(duration)),
                                            u32(color), localptr(0x20)]) & 0xFF
            if busy: return True
            host.call(0x144D56700, [command()])
            return False
        host.call(0x144D5CA30, [handle(comp), f32_bits(f32_bits_from_py(duration)),
                                u32(color), localptr(0x20)])
        return False
    if name == "ShowSubLevel":
        host.call(0x144D6FC40, [command()])
        obj = host.call(0x144D702E0, [command(), string(S_SHOW_SUBLEVEL, "ShowSubLevel")])
        if obj == 0: return False
        host.vcall(obj, 0x2C0, [u8(1)])
        host.call(0x142A06B30, [handle(obj), u8(1)])
        if cmd.u8(0xA8) == 0: return False
        state = host.call(0x1429FB590, [handle(obj)]) & 0xFF
        if state == 6: return False
        waiting = host.vcmd(None, 0x2E8, [u8(state), localptr(0x38)]) & 0xFF
        if waiting: return False
        host.call(0x144D6FBD0, [command(), handle(obj)])
        return True
    if name == "HideSubLevel":
        host.call(0x144D6FC40, [command()])
        obj = host.call(0x144D702E0, [command(), string(S_HIDE_SUBLEVEL, "HideSubLevel")])
        if obj == 0: return False
        host.call(0x142A06B30, [handle(obj), u8(0)])
        host.vcall(obj, 0x2C0, [u8(0)])
        if host.vcall(obj, 0x2E0, []) & 0xFF:
            return False
        host.vcall(obj, 0x2D8, [])
        if cmd.u8(0xA8) != 0:
            state = host.call(0x1429FB590, [handle(obj)]) & 0xFF
            if ((state - 5) & 0xFF) <= 2:
                host.call(0x144D6FBD0, [command(), handle(obj)])
                return True
        return False
    if name == "SpawnEffect":
        typ = host.call(0x1447E33D0, [u32(0)])
        inst = host.call(0x144484390, [cmdptr(0x98), command(), handle(typ)])
        if inst == 0: return False
        typ2 = host.call(0x1447E33D0, [u32(0)])
        inner = host.load_u64(inst, 0x10)
        if not host.weak(inner, typ2): return False
        ones = struct.pack("<3d", 1.0, 1.0, 1.0)
        spawned = host.call(0x14475D590, [command(), handle(inst), bytesarg(bytes(cmd.b[0xA8:0xC0])),
                                          bytesarg(bytes(cmd.b[0xC0:0xD8])), bytesarg(ones),
                                          u8(1), u8(1), u8(0), u8(1)])
        if spawned != 0 and cmd.u64(0xD8) != 0:
            host.call(0x1412BC710, [fieldptr(spawned, 0x68), cmdptr(0xD8)])
        return False
    if name in ("StopEffect", "StopEffectImmediate"):
        if cmd.u64(0x98) == 0: return False
        world = host.vcmd(None, 0x170, [])
        if world == 0: return False
        sid = host.call(0x141474FF0, []) & 0xFFFFFFFF
        flags = sid | 0x90020000
        ctx = host.call(0x14462C410, [u32(0)])
        host.call(0x1414F3910, [handle(ctx), localptr(0x30), u8(1), u32(0x10), u32(flags)])
        def s32(v):
            v &= 0xFFFFFFFF
            return v - (1 << 32) if v & 0x80000000 else v
        index = host.stack_load_u32(0x40)
        count = host.stack_load_u32(0x38)
        arr = host.stack_load_u64(0x30)
        first_pass = True
        at_entry = False
        while True:
            if first_pass:
                first_pass = False
                index = (index + 1) & 0xFFFFFFFF
                host.stack_store_u32(0x40, index)
                if s32(index) < s32(count):
                    while True:
                        if host.array_load_u64(arr, index) != 0:
                            at_entry = True
                            break
                        index = (index + 1) & 0xFFFFFFFF
                        host.stack_store_u32(0x40, index)
                        if s32(index) >= s32(count):
                            break
            else:
                index = host.stack_load_u32(0x40)
                count = host.stack_load_u32(0x38)
                arr = host.stack_load_u64(0x30)
                while True:
                    index = (index + 1) & 0xFFFFFFFF
                    host.stack_store_u32(0x40, index)
                    if s32(index) >= s32(count):
                        at_entry = False
                        break
                    if host.array_load_u64(arr, index) != 0:
                        at_entry = True
                        break
            si = s32(index)
            if si < 0 or si >= s32(count):
                break
            entry = host.array_load_u64(arr, index)
            if entry != 0 and at_entry:
                idx = host.load_u32(entry, 0xC)
                if (host.fname_flags(idx) & 0x10200000) == 0:
                    owner = host.load_u64(entry, 0xB0)
                    if owner == 0:
                        owner = host.call(0x142629A30, [handle(entry)])
                    if owner == world:
                        names = host.load_u64(entry, 0x68)
                        ncount = s32(host.load_u32(entry, 0x70))
                        r9 = host.load_u64(entry, 0xA8)
                        matched = False
                        for j in range(ncount):
                            if host.array_load_u64(names, j) == cmd.u64(0x98):
                                matched = True
                                break
                        if matched or (r9 != 0 and (host.call(0x1423F3900, [handle(r9), u64(cmd.u64(0x98))]) & 0xFF)):
                            if cmd.u8(0xA0) != 0:
                                host.vcall(entry, 0xAD0, [])
                            else:
                                host.vcall(entry, 0x2B0, [])
        if arr != 0:
            host.call(0x1411C4430, [handle(arr)])
        return False
    return False


# ---------------------------------------------------------------------------
# Vectors
# ---------------------------------------------------------------------------

def base_host(**kw):
    cfg = {"returns": {}, "u8": {}, "u32": {}, "u64": {}, "stack64": {},
           "stack32": {}, "array64": {}, "fname": {}}
    for k, v in kw.items():
        if k in ("returns", "u8", "u32", "u64", "stack64", "stack32", "array64", "fname"):
            cfg[k].update(v)
        else:
            raise KeyError(k)
    return cfg


def enc_host(cfg):
    out = {}
    ret = {}
    for k, v in sorted(cfg["returns"].items(), key=lambda kv: str(kv[0])):
        if isinstance(k, tuple):
            if k[0] == "vcall":
                key = "vc:%x:%x:%x" % (k[1], k[2], 0)
            elif k[0] == "vcmd":
                key = "vcmd:%x" % k[1]
            elif k[0] == "weak":
                key = "weak:%x:%x" % (k[1], k[2])
            else:
                key = str(k)
        else:
            key = "0x%x" % k
        ret[key] = v
    out["returns"] = ret
    for sec, fmt in (("u8", "%x:%x"), ("u32", "%x:%x"), ("u64", "%x:%x"), ("array64", "%x:%x")):
        out[sec] = {fmt % k: v for k, v in sorted(cfg[sec].items())}
    out["stack64"] = {"0x%x" % k: v for k, v in sorted(cfg["stack64"].items())}
    out["stack32"] = {"0x%x" % k: v for k, v in sorted(cfg["stack32"].items())}
    out["fname"] = {"0x%x" % k: v for k, v in sorted(cfg["fname"].items())}
    return out


def H(**kw):
    return kw


class VBuilder:
    def __init__(self):
        self.vectors = []

    def add(self, vid, short, fields, host):
        cmd = CommandBytesPy()
        for off, kind, val in fields:
            if kind == "u8": cmd.set_u8(off, val)
            elif kind == "u32": cmd.set_u32(off, val)
            elif kind == "u64": cmd.set_u64(off, val)
            elif kind == "f32bits": cmd.set_f32bits(off, val)
            else: raise ValueError(kind)
        yield_, trace = py_simulate(short, cmd, copy.deepcopy(host))
        self.vectors.append({
            "id": vid,
            "class": SPEC[short]["cls"],
            "short": short,
            "fields": [{"offset": hex(o), "kind": k, "value": v} for o, k, v in fields],
            "host": enc_host(host),
            "expect": {"yield": bool(yield_), "trace": trace},
        })


def build_vectors():
    v = VBuilder()
    # common host builders
    def reg_host(extra=None, out=0x88, temp=0, slow=False):
        r = {0x144CEE190: 0x10, 0x144D61F60: 0x81, 0x144D61D40: 0x90, 0x144D61C90: 0x90,
             0x144D61BC0: 1, 0x143DBE0A0: 0x50, 0x144D0C9B0: 0x51, 0x144D61E60: 1,
             0x144D61EE0: 1, 0x144E4BD30: 0, 0x144E4BD20: 0, 0x144E4BB80: 0, 0x144CF5330: 0,
             0x144CF5500: 0, 0x144E762C0: 0, 0x144E76380: 0, 0x144E76320: 0,
             ("vcmd", 0x170): 0x30, ("weak", 0x60, 0x50): 1, ("weak", 0x60, 0x51): 1}
        u64 = {(0x10, 0x118): 0x20} if not slow else {}
        s64 = {out: 0x60}
        if temp:
            s64[0x60 if not slow else 0x38] = temp
            s64[0x38 if not slow else 0x60] = 0
        if extra:
            r.update(extra.get("returns", {}))
            u64.update(extra.get("u64", {}))
            s64.update(extra.get("stack64", {}))
        return base_host(returns=r, u64=u64, stack64=s64)

    # HideInputGuide
    v.add("HideInputGuide__fast_ok", "HideInputGuide", [], reg_host())
    v.add("HideInputGuide__fast_temp_freed", "HideInputGuide", [], reg_host({"stack64": {0x60: 0x99}}))
    v.add("HideInputGuide__slow_init_ok", "HideInputGuide", [], reg_host(slow=True, temp=0x77, out=0x88))
    v.add("HideInputGuide__weak1_fail", "HideInputGuide", [], base_host(
        returns={0x144CEE190: 0x10, 0x144D61F60: 0x81, 0x143DBE0A0: 0}, u64={(0x10, 0x118): 0x20}, stack64={0x88: 0x60}))
    v.add("HideInputGuide__lookup_null", "HideInputGuide", [], reg_host({"returns": {0x144D61D40: 0}}))
    v.add("HideInputGuide__weak3_match_false", "HideInputGuide", [], reg_host(
        {"returns": {("weak", 0x60, 0x51): 0}}))
    v.add("HideInputGuide__weak2_match_false", "HideInputGuide", [], reg_host(
        {"returns": {("weak", 0x60, 0x50): 0}}))

    # ShowInputGuide
    fi = [(0x98, "u8", 2), (0xB0, "u8", 1)]
    v.add("ShowInputGuide__fast_ok", "ShowInputGuide", fi, reg_host(out=0x98))
    v.add("ShowInputGuide__fallback_ok", "ShowInputGuide", fi, reg_host(out=0x98, extra={"returns": {0x144D61D40: 0}}))
    v.add("ShowInputGuide__fallback_alive_false", "ShowInputGuide", fi, reg_host(out=0x98, extra={"returns": {0x144D61D40: 0, 0x144D61BC0: 0}}))
    v.add("ShowInputGuide__fallback_null", "ShowInputGuide", fi, reg_host(out=0x98, extra={"returns": {0x144D61D40: 0, 0x144D61C90: 0}}))
    v.add("ShowInputGuide__slow_temp_freed", "ShowInputGuide", fi, reg_host(out=0x98, temp=0x55, slow=True))
    v.add("ShowInputGuide__weak3_fail", "ShowInputGuide", fi, reg_host(out=0x98, extra={"returns": {0x144D0C9B0: 0}}))
    v.add("ShowInputGuide__weak3_match_false", "ShowInputGuide", fi, reg_host(
        out=0x98, extra={"returns": {("weak", 0x60, 0x51): 0}}))
    v.add("ShowInputGuide__weak1_match_false", "ShowInputGuide", fi, reg_host(
        out=0x98, extra={"returns": {("weak", 0x60, 0x50): 0}}))

    # ShowNoise
    noise_wait_ret = {"u64": {}, "stack64": {}, "returns": {}, "u32": {}}
    def comp_host(weak_va, extra=None, reg_base=None):
        r = {0x144CE4B10: 0x40, 0x142F072E0: 0x70, 0x144D56750: 0, 0x144D5C9E0: 0,
             0x144D5C920: 0, 0x144D5C910: 0, 0x144D5C930: 0, 0x144D5DD20: 0,
             0x144D5C940: 0, 0x144D5DD50: 0, 0x144CE6800: 0x40}
        if weak_va == 0x144CE6800:
            r[0x144CE4B10] = 0
        if extra:
            r.update(extra)
        return base_host(returns=r)
    def comp_host2(weak_va, extra=None):
        h = comp_host(weak_va, extra)
        # remove weak calls with wrong VA by rebuilding
        h["returns"] = {k: val for k, val in h["returns"].items()}
        return h
    def vcmd_host(slot_ret=None, ret=None):
        cfg = base_host(returns={"vcmd:170": 0x30, 0x144CE4B10: 0x40, 0x144CE6800: 0x40,
                                 0x142F072E0: 0x70, 0x144D56750: 0, 0x144D5C9E0: 0,
                                 0x144D5C920: 0, 0x144D5C910: 0, 0x144D5C930: 0,
                                 0x144D5DD20: 0, 0x144D5C940: 0, 0x144D5DD50: 0})
        # weak callback keyed specifically; PyHost.weak looks up tuple key
        return cfg
    # Use direct tuple keys for weak/vcmd/vcall
    def h_with_weak(weak_va, extra_ret=None, weak_key_extra=None):
        r = {("vcmd", 0x170): 0x30, weak_va: 0x40, 0x142F072E0: 0x70,
             0x144D56750: 0, 0x144D5C9E0: 0, 0x144D5C920: 0, 0x144D5C910: 0,
             0x144D5C930: 0, 0x144D5DD20: 0, 0x144D5C940: 0, 0x144D5DD50: 0,
             ("weak", 0x40, 0x40): 1}
        if extra_ret: r.update(extra_ret)
        return base_host(returns=r)
    v.add("ShowNoise__ok_wait_false", "ShowNoise", [(0x98, "f32bits", 0x3DCCCCCD), (0x9C, "f32bits", 0x3F000000), (0xA0, "f32bits", 0x41C00000)], h_with_weak(0x144CE4B10))
    v.add("ShowNoise__wait_true_zero_duration", "ShowNoise", [(0x98, "f32bits", 0x3DCCCCCD), (0x9C, "f32bits", 0x3F000000), (0xA0, "f32bits", 0x41C00000)], h_with_weak(0x144CE4B10, {0x144D56750: 1}))
    v.add("ShowNoise__world_null", "ShowNoise", [], base_host(returns={("vcmd", 0x170): 0}))
    v.add("ShowNoise__component_null", "ShowNoise", [], h_with_weak(0x144CE4B10, {0x142F072E0: 0}))
    v.add("ShowNoise__weak_mismatch_uses_zero", "ShowNoise", [(0x98, "f32bits", 0x3DCCCCCD)], h_with_weak(0x144CE4B10, {("weak", 0x40, 0x40): 0}))

    v.add("HideNoise__ok", "HideNoise", [], h_with_weak(0x144CE4B10))
    v.add("HideNoise__wait_true", "HideNoise", [], h_with_weak(0x144CE4B10, {0x144D56750: 1}))
    v.add("HideNoise__component_null", "HideNoise", [], h_with_weak(0x144CE4B10, {0x142F072E0: 0}))
    v.add("HideGlowImages__ok", "HideGlowImages", [], h_with_weak(0x144CE4B10))
    v.add("HideGlowImages__wait_true", "HideGlowImages", [], h_with_weak(0x144CE4B10, {0x144D56750: 1}))
    v.add("HideScreenImage__ok", "HideScreenImage", [], h_with_weak(0x144CE6800))
    v.add("HideScreenImage__wait_true", "HideScreenImage", [], h_with_weak(0x144CE6800, {0x144D56750: 1}))
    v.add("HideWhiteOut__ok", "HideWhiteOut", [], h_with_weak(0x144CE4B10))
    v.add("HideWhiteOut__wait_true", "HideWhiteOut", [], h_with_weak(0x144CE4B10, {0x144D56750: 1}))
    v.add("HideWhiteOut__component_null", "HideWhiteOut", [], h_with_weak(0x144CE4B10, {0x142F072E0: 0}))

    # ShowGlowImage
    def glow_host(extra=None, world_zero=False, weak_va=0x144CE4B10):
        r = {("vcmd", 0x170): 0 if world_zero else 0x30, weak_va: 0x40, 0x142F072E0: 0x70,
             0x142F1E400: 0x60, 0x144484390: 0x80, 0x144D56750: 0, 0x144D5C940: 0,
             ("weak", 0x81, 0x60): 1, ("weak", 0x40, 0x40): 1}
        if extra: r.update(extra)
        return base_host(returns=r, u64={(0x80, 0x10): 0x81})
    gf = [(0xB8, "f32bits", 0x42480000), (0xBC, "f32bits", 0x3F000000),
          (0xA8, "u64", 0x4049000000000000), (0xB0, "u64", 0x4049000000000000),
          (0xC0, "u64", 0x3F59999A3F800000), (0xC8, "u64", 0x3F8000003F000000),
          (0xD0, "f32bits", 0x3F99999A), (0xD4, "f32bits", 0x3F000000)]
    v.add("ShowGlowImage__ok", "ShowGlowImage", gf, glow_host())
    v.add("ShowGlowImage__wait_true", "ShowGlowImage", gf, glow_host({0x144D56750: 1}))
    v.add("ShowGlowImage__height_zero", "ShowGlowImage", [(0xB8, "f32bits", 0)], glow_host({0x142F1E400: 0x60}))
    v.add("ShowGlowImage__instanced_null", "ShowGlowImage", gf, glow_host({0x144484390: 0}))
    v.add("ShowGlowImage__type_check_fail", "ShowGlowImage", gf, glow_host({("weak", 0x81, 0x60): 0}))
    v.add("ShowGlowImage__world_null", "ShowGlowImage", gf, glow_host(world_zero=True))
    v.add("ShowGlowImage__component_null", "ShowGlowImage", gf, glow_host({0x142F072E0: 0}))
    v.add("ShowGlowImage__weak_mismatch", "ShowGlowImage", gf, glow_host({("weak", 0x40, 0x40): 0}))
    # ShowScreenImage
    sf = [(0xB8, "f32bits", 0x42480000), (0xBC, "f32bits", 0x3F000000),
          (0xA8, "u64", 0x4049000000000000), (0xB0, "u64", 0x4049000000000000),
          (0xC0, "f32bits", 0x3E99999A)]
    def scr_host(extra=None, weak_va=0x144CE6800):
        r = {("vcmd", 0x170): 0x30, weak_va: 0x40, 0x142F072E0: 0x70,
             0x142F1E400: 0x60, 0x144484390: 0x80, 0x144D56750: 0, 0x144D5DD50: 0,
             ("weak", 0x81, 0x60): 1, ("weak", 0x40, 0x40): 1}
        if extra: r.update(extra)
        return base_host(returns=r, u64={(0x80, 0x10): 0x81})
    v.add("ShowScreenImage__ok", "ShowScreenImage", sf, scr_host())
    v.add("ShowScreenImage__wait_true", "ShowScreenImage", sf, scr_host({0x144D56750: 1}))
    v.add("ShowScreenImage__height_zero", "ShowScreenImage", [(0xB8, "f32bits", 0)], scr_host())
    v.add("ShowScreenImage__instanced_null", "ShowScreenImage", sf, scr_host({0x144484390: 0}))
    v.add("ShowScreenImage__type_check_fail", "ShowScreenImage", sf, scr_host({("weak", 0x81, 0x60): 0}))
    v.add("ShowScreenImage__weak_mismatch", "ShowScreenImage", sf, scr_host({("weak", 0x40, 0x40): 0}))
    v.add("ShowScreenImage__world_null", "ShowScreenImage", sf, scr_host({("vcmd", 0x170): 0}))
    v.add("ShowScreenImage__component_null", "ShowScreenImage", sf, scr_host({0x142F072E0: 0}))

    # HideFrame
    v.add("HideFrame__ok_playout", "HideFrame", [], reg_host())
    v.add("HideFrame__ok_vcall", "HideFrame", [], reg_host({"returns": {0x144D61E60: 0}}))
    v.add("HideFrame__lookup_null", "HideFrame", [], reg_host({"returns": {0x144D61D40: 0}}))
    v.add("HideFrame__weak_fail", "HideFrame", [], reg_host({"returns": {0x143DBE0A0: 0}}))
    v.add("HideFrame__slow", "HideFrame", [], reg_host(slow=True, temp=0x44))

    # ShowOverkillBonus
    def ok_host(extra=None, slow=False, fast_obj=0x90, fallback_obj=0xA0):
        r = {0x144CEE190: 0x10, 0x144D61F60: 0x81, 0x143DBE0A0: 0x50,
             0x144D61D40: fast_obj, 0x144D0A140: 0x52, 0x144E762C0: 0, 0x144E76380: 0,
             0x144D61C90: fallback_obj, 0x144D61BC0: 1, 0x144E76320: 0, ("vcmd", 0x170): 0x30,
             ("weak", 0x90, 0x50): 1, ("weak", 0x91, 0x52): 1, ("weak", 0xA1, 0x52): 1}
        if extra: r.update(extra)
        u64 = {(0x90, 0x10): 0x91, (0xA0, 0x10): 0xA1}
        if not slow:
            u64[(0x10, 0x118)] = 0x20
        return base_host(returns=r, u64=u64, stack64={0x98: 0x90},
                         u8={(0x90, 0x4A1): 1})
    v.add("ShowOverkillBonus__fast_4a1_true", "ShowOverkillBonus", [], ok_host())
    ok_false = ok_host()
    ok_false["u8"][(0x90, 0x4A1)] = 0
    v.add("ShowOverkillBonus__fast_4a1_false", "ShowOverkillBonus", [], ok_false)
    v.add("ShowOverkillBonus__fast_weak_mismatch_fallback", "ShowOverkillBonus", [],
          ok_host({("weak", 0x91, 0x52): 0}))
    v.add("ShowOverkillBonus__fast_null_fallback_ok", "ShowOverkillBonus", [], ok_host(fast_obj=0))
    v.add("ShowOverkillBonus__fallback_null", "ShowOverkillBonus", [],
          ok_host(fast_obj=0, fallback_obj=0))
    v.add("ShowOverkillBonus__fallback_weak_fail", "ShowOverkillBonus", [],
          ok_host(fast_obj=0, extra={("weak", 0xA1, 0x52): 0}))
    v.add("ShowOverkillBonus__fallback_alive_false", "ShowOverkillBonus", [],
          ok_host(fast_obj=0, extra={0x144D61BC0: 0}))
    v.add("ShowOverkillBonus__weak_zero", "ShowOverkillBonus", [],
          ok_host(extra={0x144D0A140: 0}))
    v.add("ShowOverkillBonus__resolved_alive_fail", "ShowOverkillBonus", [],
          ok_host({0x143DBE0A0: 0}))
    v.add("ShowOverkillBonus__slow_ok", "ShowOverkillBonus", [],
          ok_host(slow=True, fast_obj=0))

    # HideOverkillBonus
    def hide_ok(extra=None):
        r = {0x144D0A140: 0x52, ("vcmd", 0x170): 0x30, 0x144D61D40: 0x90,
             0x144E76320: 0, ("weak", 0x91, 0x52): 1}
        if extra: r.update(extra)
        return base_host(returns=r, u64={(0x90, 0x10): 0x91})
    v.add("HideOverkillBonus__ok", "HideOverkillBonus", [], hide_ok())
    v.add("HideOverkillBonus__weak2_null", "HideOverkillBonus", [], base_host(
        returns={0x144D0A140: 0, ("vcmd", 0x170): 0x30, 0x144D61D40: 0x90},
        u64={(0x90, 0x10): 0x91}))
    v.add("HideOverkillBonus__obj_null", "HideOverkillBonus", [], hide_ok({0x144D61D40: 0}))
    v.add("HideOverkillBonus__weak_mismatch", "HideOverkillBonus", [],
          hide_ok({("weak", 0x91, 0x52): 0}))

    # ShowBlackBelt
    v.add("ShowBlackBelt__ok", "ShowBlackBelt", [], reg_host())
    v.add("ShowBlackBelt__settext_false", "ShowBlackBelt", [], reg_host({"returns": {0x144D61EE0: 0}}))
    v.add("ShowBlackBelt__target_null", "ShowBlackBelt", [], reg_host({"returns": {0x144D61C90: 0}}))
    v.add("ShowBlackBelt__slow", "ShowBlackBelt", [], reg_host(slow=True, temp=0x33))

    # ShowMainGameHud
    def hud_host(extra=None, stack=None):
        r = {0x143DBE0A0: 0x50, ("vcmd", 0x170): 0x30, 0x143DCC070: 0,
             0x144D61C90: 0xA0, 0x143DC4F40: 0, 0x1413E9C20: 0xB0, 0x1411C4430: 0,
             ("weak", 0x90, 0x50): 1}
        if extra: r.update(extra)
        s64 = {0x20: 0x200}
        s32 = {0x28: 2}
        arr = {(0x200, 0): 0x201, (0x200, 1): 0x202}
        fn = {5: 0x10200000, 6: 0x10200000}
        u32 = {(0x201, 0xC): 5, (0x202, 0xC): 6, (0x200, 0xC): 9}
        u8 = {(0xB0, 0xB4): 0}
        if stack:
            s64.update(stack.get("s64", {})); s32.update(stack.get("s32", {}))
            arr.update(stack.get("arr", {})); fn.update(stack.get("fn", {}))
            u32.update(stack.get("u32", {})); u8.update(stack.get("u8", {}))
        return base_host(returns=r, stack64=s64, stack32=s32, array64=arr, fname=fn, u32=u32, u8=u8)
    hf = [(0xA0, "u64", 0x300), (0xA8, "u32", 3)]
    v.add("ShowMainGameHud__ok_no_init", "ShowMainGameHud", hf, hud_host())
    v.add("ShowMainGameHud__ok_with_init", "ShowMainGameHud", hf + [(0xAC, "u64", 0x1234)], hud_host())
    v.add("ShowMainGameHud__widget_null", "ShowMainGameHud", [], hud_host())
    v.add("ShowMainGameHud__vcall_null", "ShowMainGameHud", hf, hud_host({("vcall", 0x300, 0x8): 0}))
    v.add("ShowMainGameHud__created_weak_fail", "ShowMainGameHud", hf, hud_host({0x143DBE0A0: 0}))
    v.add("ShowMainGameHud__out_bad_flag", "ShowMainGameHud", hf, hud_host(stack={"fn": {6: 0}}))
    v.add("ShowMainGameHud__init_created_null", "ShowMainGameHud", hf + [(0xAC, "u64", 0x1234)], hud_host({0x1413E9C20: 0}))
    v.add("ShowMainGameHud__init_b4_nonzero", "ShowMainGameHud", hf + [(0xAC, "u64", 0x1234)], hud_host(stack={"u8": {(0xB0, 0xB4): 1}}))
    v.add("ShowMainGameHud__hud_null", "ShowMainGameHud", hf, hud_host({0x144D61C90: 0}))
    v.add("ShowMainGameHud__out_ptr_null", "ShowMainGameHud", hf, hud_host(stack={"s64": {0x20: 0}, "s32": {0x28: 0}}))
    v.add("ShowMainGameHud__world_null", "ShowMainGameHud", hf, hud_host({("vcmd", 0x170): 0}))
    # need vcall return keyed; add tuple to host ret
    v.vectors[-11]["host"]["returns"]["vc:300:8:0"] = 0x90
    # rebuild previous vectors that need vcall result: simpler patch all ShowMainGameHud vectors
    for vec in v.vectors:
        if vec["short"] == "ShowMainGameHud":
            if vec["id"] == "ShowMainGameHud__vcall_null":
                vec["host"]["returns"].setdefault("vc:300:8:0", 0)
            else:
                vec["host"]["returns"]["vc:300:8:0"] = 0x90
            # regenerate expectations with tuple return for vcall
    # regenerate ShowMainGameHud vectors properly
    v.vectors = [x for x in v.vectors if x["short"] != "ShowMainGameHud"]
    def hud_add(vid, fields, cfg):
        cfg["returns"][("vcall", 0x300, 0x8)] = cfg["returns"].get(("vcall", 0x300, 0x8), 0)
        v.add(vid, "ShowMainGameHud", fields, cfg)
    def mk_hud(extra=None, stack=None, vcall_ret=0x90):
        c = hud_host(extra, stack)
        c["returns"][("vcall", 0x300, 0x8)] = vcall_ret
        return c
    hud_add("ShowMainGameHud__ok_no_init", hf, mk_hud())
    hud_add("ShowMainGameHud__ok_with_init", hf + [(0xAC, "u64", 0x1234)], mk_hud())
    hud_add("ShowMainGameHud__widget_null", [], mk_hud())
    hud_add("ShowMainGameHud__vcall_null", hf, mk_hud(vcall_ret=0))
    hud_add("ShowMainGameHud__created_weak_fail", hf, mk_hud({0x143DBE0A0: 0}))
    hud_add("ShowMainGameHud__out_bad_flag", hf, mk_hud(stack={"fn": {6: 0}}))
    hud_add("ShowMainGameHud__init_created_null", hf + [(0xAC, "u64", 0x1234)], mk_hud({0x1413E9C20: 0}))
    hud_add("ShowMainGameHud__init_b4_nonzero", hf + [(0xAC, "u64", 0x1234)], mk_hud(stack={"u8": {(0xB0, 0xB4): 1}}))
    hud_add("ShowMainGameHud__hud_null", hf, mk_hud({0x144D61C90: 0}))
    hud_add("ShowMainGameHud__out_ptr_null", hf, mk_hud(stack={"s64": {0x20: 0}, "s32": {0x28: 0}}))
    hud_add("ShowMainGameHud__world_null", hf, mk_hud({("vcmd", 0x170): 0}))

    # WhiteOut
    def wh_host(extra=None, world=0x30, comp=0x40):
        r = {("vcmd", 0x170): world, 0x144D8EE50: comp, 0x144D56750: 0, 0x144D563D0: 0,
             0x141166460: 0xB0, 0x141168230: 0xCC, 0x141502DF0: 0, 0x144D5CA30: 0,
             0x144D56700: 0}
        if extra: r.update(extra)
        return base_host(returns=r)
    wf = [(0x98, "f32bits", 0x3F800000), (0x9C, "u32", 0xFFFFFFFF), (0xA0, "u8", 1)]
    v.add("WhiteOut__armed_yield", "WhiteOut", wf, wh_host({0x144D5CA30: 1}))
    v.add("WhiteOut__armed_no_yield", "WhiteOut", wf, wh_host())
    v.add("WhiteOut__armed_delegate_null", "WhiteOut", wf, wh_host({0x141166460: 0, 0x144D5CA30: 1}))
    v.add("WhiteOut__wait_pred_true_else", "WhiteOut", wf, wh_host({0x144D56750: 1}))
    v.add("WhiteOut__wait_byte0_else", "WhiteOut", [(0x98, "f32bits", 0x3F800000), (0xA0, "u8", 0)], wh_host())
    v.add("WhiteOut__duration_zero_else", "WhiteOut", [(0x98, "f32bits", 0), (0xA0, "u8", 1)], wh_host())
    v.add("WhiteOut__world_null", "WhiteOut", wf, wh_host(world=0))
    v.add("WhiteOut__component_null", "WhiteOut", wf, wh_host(comp=0))

    # ShowSubLevel / HideSubLevel
    def sub_host(extra=None):
        r = {0x144D6FC40: 0, 0x144D702E0: 0x90, ("vcmd", 0x2E8): 0,
             0x142A06B30: 0, 0x1429FB590: 4, 0x144D6FBD0: 0,
             0x144D702E0: 0x90}
        if extra: r.update(extra)
        return base_host(returns=r)
    v.add("ShowSubLevel__ok_yield", "ShowSubLevel", [(0xA8, "u8", 1)], sub_host())
    v.add("ShowSubLevel__wait_byte0_no_yield", "ShowSubLevel", [(0xA8, "u8", 0)], sub_host())
    v.add("ShowSubLevel__state6_no_yield", "ShowSubLevel", [(0xA8, "u8", 1)], sub_host({0x1429FB590: 6}))
    v.add("ShowSubLevel__pred_true_no_yield", "ShowSubLevel", [(0xA8, "u8", 1)], sub_host({("vcmd", 0x2E8): 1}))
    v.add("ShowSubLevel__obj_null", "ShowSubLevel", [(0xA8, "u8", 1)], sub_host({0x144D702E0: 0}))
    def hsub_host(extra=None):
        r = {0x144D6FC40: 0, 0x144D702E0: 0x90, 0x142A06B30: 0, 0x1429FB590: 5,
             0x144D6FBD0: 0, ("vcall", 0x90, 0x2E0): 0}
        if extra: r.update(extra)
        return base_host(returns=r)
    v.add("HideSubLevel__state5_yield", "HideSubLevel", [(0xA8, "u8", 1)], hsub_host())
    v.add("HideSubLevel__state8_yield", "HideSubLevel", [(0xA8, "u8", 1)], hsub_host({0x1429FB590: 8}))
    v.add("HideSubLevel__state4_no_yield", "HideSubLevel", [(0xA8, "u8", 1)], hsub_host({0x1429FB590: 4}))
    v.add("HideSubLevel__wait_byte0", "HideSubLevel", [(0xA8, "u8", 0)], hsub_host())
    v.add("HideSubLevel__vcall_2e0_true", "HideSubLevel", [(0xA8, "u8", 1)], hsub_host({("vcall", 0x90, 0x2E0): 1}))
    v.add("HideSubLevel__obj_null", "HideSubLevel", [(0xA8, "u8", 1)], hsub_host({0x144D702E0: 0}))

    # SpawnEffect
    spf = [(0xA8, "u64", 0x1111111111111111), (0xB0, "u64", 0x2222222222222222),
           (0xB8, "u64", 0x3333333333333333), (0xC0, "u64", 0x4444444444444444),
           (0xC8, "u64", 0x5555555555555555), (0xD0, "u64", 0x6666666666666666),
           (0xD8, "u64", 0x7777777777777777)]
    def sp_host(extra=None):
        r = {0x1447E33D0: 0x60, 0x144484390: 0x80, 0x14475D590: 0x90, 0x1412BC710: 0,
             ("weak", 0x81, 0x60): 1}
        if extra: r.update(extra)
        return base_host(returns=r, u64={(0x80, 0x10): 0x81})
    v.add("SpawnEffect__ok_with_name", "SpawnEffect", spf, sp_host())
    v.add("SpawnEffect__ok_no_name", "SpawnEffect", spf[:6] + [(0xD8, "u64", 0)], sp_host())
    v.add("SpawnEffect__spawn_null", "SpawnEffect", spf, sp_host({0x14475D590: 0}))
    v.add("SpawnEffect__instanced_null", "SpawnEffect", spf, sp_host({0x144484390: 0}))
    v.add("SpawnEffect__type_check_fail", "SpawnEffect", spf, sp_host({("weak", 0x81, 0x60): 0}))

    # StopEffect
    def stop_host(entries=None, extra=None):
        r = {("vcmd", 0x170): 0x30, 0x141474FF0: 0x1234, 0x14462C410: 0x40,
             0x1414F3910: 0, 0x142629A30: 0x30, 0x1423F3900: 1, 0x1411C4430: 0}
        arr = {}
        if entries is None:
            entries = [0x100, 0] + [0] * 20
        for i, e in enumerate(entries):
            arr[(0x30, i)] = e
        if extra: r.update(extra)
        return base_host(returns=r, stack64={0x30: 0x30}, stack32={0x38: len(entries), 0x40: 0xFFFFFFFF},
                         array64=arr, u32={(0x101, 0xC): 1, (0x102, 0xC): 2, (0x103, 0xC): 3,
                                           (0x104, 0xC): 4, (0x105, 0xC): 5},
                         fname={1: 0x10200000, 2: 0x10200000, 3: 0x10200000, 4: 0x10200000, 5: 0x10200000},
                         u64={(0x101, 0xB0): 0x30, (0x102, 0x68): 0x600, (0x103, 0xB0): 0x31,
                              (0x104, 0xA8): 0x700, (0x104, 0x68): 0x601, (0x105, 0xB0): 0})
    def stop_extra(weak_entries=()):
        h = stop_host()
        h["array64"]["30:0"] = 0
        return h
    # vector 1: zero name early return
    v.add("StopEffect__name_zero", "StopEffect", [(0x98, "u64", 0)], stop_host())
    # v2: world null
    v.add("StopEffect__world_null", "StopEffect", [(0x98, "u64", 0x7777)], stop_host(extra={("vcmd", 0x170): 0}))
    # v3: empty array
    v.add("StopEffect__empty_array", "StopEffect", [(0x98, "u64", 0x7777)], stop_host(entries=[]))
    # v4: complex entries: index numbering: loop increments index before processing, so first entry index1;
    # entries[0]=0x100 is skipped; entries[1]=0x101 processed.
    h = stop_host(entries=[0x100, 0x101, 0, 0x102, 0x103, 0])
    h["array64"].update({(0x30, 0): 0x100, (0x30, 1): 0x101, (0x30, 2): 0,
                         (0x30, 3): 0x102, (0x30, 4): 0x103, (0x30, 5): 0})
    h["fname"][1] = 0x10200000; h["fname"][2] = 0; h["fname"][3] = 0x10200000
    h["array64"][(0x600, 0)] = 0x7777
    h["u64"][(0x101, 0x68)] = 0x600; h["u32"][(0x101, 0x70)] = 1; h["u64"][(0x101, 0xA8)] = 0
    h["u64"][(0x102, 0x68)] = 0; h["u32"][(0x102, 0x70)] = 0
    v.add("StopEffect__mixed_entries", "StopEffect", [(0x98, "u64", 0x7777)], h)
    # v5: r9 match trigger
    h2 = stop_host(entries=[0, 0, 0x104])
    h2["u64"][(0x104, 0xA8)] = 0x700
    v.add("StopEffect__r9_match", "StopEffect", [(0x98, "u64", 0x7777)], h2)
    # v6: r9 false no trigger
    h3 = stop_host(entries=[0, 0, 0x104], extra={0x1423F3900: 0})
    h3["u64"][(0x104, 0xA8)] = 0x700
    v.add("StopEffect__r9_false", "StopEffect", [(0x98, "u64", 0x7777)], h3)
    # v7: owner null resolved via 0x142629a30 == world, name array no match, r9=0
    h4 = stop_host(entries=[0, 0x105])
    h4["u64"][(0x105, 0xB0)] = 0
    h4["u64"][(0x105, 0x68)] = 0x600
    h4["u32"][(0x105, 0x70)] = 1
    h4["array64"][(0x600, 0)] = 0x9999
    h4["u64"][(0x105, 0xA8)] = 0
    v.add("StopEffect__owner_null_name_no_match", "StopEffect", [(0x98, "u64", 0x7777)], h4)
    # v8: owner mismatch skips name checks
    h5 = stop_host(entries=[0, 0x103])
    h5["u64"][(0x103, 0xB0)] = 0x31
    v.add("StopEffect__owner_mismatch", "StopEffect", [(0x98, "u64", 0x7777)], h5)
    # Immediate variant vectors
    v.add("StopEffectImmediate__trigger", "StopEffectImmediate", [(0x98, "u64", 0x7777)], h)
    v.add("StopEffectImmediate__name_zero", "StopEffectImmediate", [(0x98, "u64", 0)], stop_host())
    v.add("StopEffectImmediate__r9_match", "StopEffectImmediate", [(0x98, "u64", 0x7777)], h2)
    v.add("StopEffectImmediate__array_null", "StopEffectImmediate", [(0x98, "u64", 0x7777)], base_host(
        returns={("vcmd", 0x170): 0x30, 0x141474FF0: 0x1234, 0x14462C410: 0x40},
        stack64={0x30: 0}, stack32={0x38: 0, 0x40: 0xFFFFFFFF}))

    v.vectors.sort(key=lambda x: x["id"])
    payload = {
        "schema": "p17_agent10_presentation_vectors/v1",
        "task": "p17",
        "agent": 10,
        "builder": "tools/gameplay/p17_agent10_presentation_probe.py",
        "oracle": "independent Python mirror of Execute semantics; canonical trace shared with test_p17_agent10_presentation.cpp",
        "handler_count": len({x["class"] for x in v.vectors}),
        "count": len(v.vectors),
        "vectors": v.vectors,
    }
    return payload


def dumps(obj):
    return json.dumps(obj, indent=1, sort_keys=True, ensure_ascii=False) + "\n"


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    mode = ap.add_mutually_exclusive_group(required=True)
    mode.add_argument("--build", action="store_true")
    mode.add_argument("--check", action="store_true")
    args = ap.parse_args(argv)
    pe = PeImage()
    checks = Checks()
    manifest = build_manifest(pe, checks)
    if checks.failures:
        print("EXE VERIFY FAILED: %d/%d checks failed" % (len(checks.failures), checks.total))
        for failure in checks.failures[:80]:
            print("  -", failure)
        return 1
    manifest["verification"]["checks_run"] = checks.total
    manifest["verification"]["failures"] = 0
    vectors = build_vectors()
    manifest_text = dumps(manifest)
    vectors_text = dumps(vectors)
    if args.build:
        MANIFEST_PATH.parent.mkdir(parents=True, exist_ok=True)
        VECTORS_PATH.parent.mkdir(parents=True, exist_ok=True)
        MANIFEST_PATH.write_text(manifest_text, encoding="utf-8", newline="\n")
        VECTORS_PATH.write_text(vectors_text, encoding="utf-8", newline="\n")
        print("wrote %s (%d bytes, sha256 %s)" % (
            MANIFEST_PATH.relative_to(ROOT).as_posix(), len(manifest_text.encode()),
            hashlib.sha256(manifest_text.encode()).hexdigest()))
        print("wrote %s (%d bytes, sha256 %s)" % (
            VECTORS_PATH.relative_to(ROOT).as_posix(), len(vectors_text.encode()),
            hashlib.sha256(vectors_text.encode()).hexdigest()))
        print("checks=%d failures=0 handlers=%d vectors=%d" % (
            checks.total, len(manifest["handlers"]), vectors["count"]))
        return 0
    ok = True
    for path, text, label in ((MANIFEST_PATH, manifest_text, "manifest"), (VECTORS_PATH, vectors_text, "vectors")):
        if not path.exists():
            print("MISSING %s" % label); ok = False; continue
        if path.read_text(encoding="utf-8") != text:
            print("MISMATCH %s" % path.relative_to(ROOT).as_posix()); ok = False
        else:
            print("OK %s sha256 %s" % (label, hashlib.sha256(text.encode()).hexdigest()))
    print("checks=%d failures=0 handlers=%d vectors=%d" % (
        checks.total, len(manifest["handlers"]), vectors["count"]))
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
