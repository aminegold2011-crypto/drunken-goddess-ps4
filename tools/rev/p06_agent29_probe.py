#!/usr/bin/env python3
"""p06 agent-29: raw-PE static byte facts for three BCS functions.

Targets (shipping exe PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe):
  * BCS_SoulSubsystem::MakeInteractPointData        0x144e2ee00
  * BCS_SearchModeSubsystem::RefreshKeyItemDisplays 0x144e1b940
  * BCS_SearchModeSubsystem::HandleInteractPointRewardRejected 0x144e1a480

Everything in the emitted JSON is derived directly from the PE bytes on disk
(pefile + capstone): no emulator assumptions. The probe records the section
map, pdata/unwind fragments and full extents, linear instruction counts,
direct and indirect call edges, RIP-relative references (with section /
in-raw / initial bytes), immediates, and the GC global byte 0x1489189c0
(zero-fill image state + the writer in 0x14141c990 and its source byte).

Usage:
  python tools/rev/p06_agent29_probe.py --out analysis/rev/p06_agent29_bytefacts.json
  python tools/rev/p06_agent29_probe.py --check
"""

import argparse
import hashlib
import json
import struct
import sys
from pathlib import Path

import capstone
import pefile
from capstone import x86 as cs_x86

EXE_SIZE = 151393064
EXE_SHA256 = "9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082"
DEFAULT_EXE = (
    r"C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64"
    r"\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe"
)

GC_BYTE = 0x1489189C0
GC_WRITER_FN = 0x14141C990
GC_WRITER_SITE = 0x14141CE66
GC_SOURCE_BYTE = 0x1489188CD
GC_SOURCE_READ_SITE = 0x14141CE5B
CLASS_GLOBAL = 0x148B00EF8
SECURITY_COOKIE = 0x1487EEE00
MIPD_LITERAL_RDX = 0x14697BA80

TARGETS = [
    {
        "name": "BCS_SoulSubsystem::MakeInteractPointData",
        "short": "MakeInteractPointData",
        "va": 0x144E2EE00,
        "expected_extent_end": 0x144E2F189,
        "expected_insn_count": 247,
        "expected_fragments": [
            (0x144E2EE00, 0x144E2F189),
        ],
        "expected_direct_calls": [
            (0x144E2EE39, 0x1411E5940),
            (0x144E2EE42, 0x1411E5940),
            (0x144E2EE4B, 0x1411E5940),
            (0x144E2EE54, 0x1411E5940),
            (0x144E2EE5D, 0x1411E5940),
            (0x144E2EE66, 0x1411E5940),
            (0x144E2EE6F, 0x1411E5940),
            (0x144E2EE78, 0x1411E5940),
            (0x144E2F004, 0x141205D30),
            (0x144E2F096, 0x144E2D9E0),
            (0x144E2F0B6, 0x1414EC840),
            (0x144E2F0BD, 0x144D00740),
            (0x144E2F0CA, 0x1414E9AA0),
            (0x144E2F0D9, 0x1414FDDA0),
            (0x144E2F11A, 0x14141A2A0),
            (0x144E2F134, 0x14113F360),
            (0x144E2F156, 0x14141A2A0),
            (0x144E2F169, 0x1467CA450),
        ],
        "expected_rip_targets": [
            (0x144E2EE17, SECURITY_COOKIE),
            (0x144E2F0A1, MIPD_LITERAL_RDX),
            (0x144E2F10E, GC_BYTE),
            (0x144E2F14A, GC_BYTE),
        ],
        "expected_immediates": [
            (0x144E2EE7D, 0x100),
            (0x144E2F08D, 0x100),
            (0x144E2F12C, 0x808),
        ],
    },
    {
        "name": "BCS_SearchModeSubsystem::RefreshKeyItemDisplays",
        "short": "RefreshKeyItemDisplays",
        "va": 0x144E1B940,
        "expected_extent_end": 0x144E1C1AF,
        "expected_insn_count": 570,
        "expected_fragments": [
            (0x144E1B940, 0x144E1B978),
            (0x144E1B978, 0x144E1C188),
            (0x144E1C188, 0x144E1C1AF),
        ],
        "expected_direct_calls": [
            (0x144E1B963, 0x144E1A3C0),
            (0x144E1B9A0, 0x144480680),
            (0x144E1B9DA, 0x144E2E7E0),
            (0x144E1BA40, 0x14113F800),
            (0x144E1BA51, 0x141144E90),
            (0x144E1BAF1, 0x144E20640),
            (0x144E1BB5C, 0x1411790A0),
            (0x144E1BB8C, 0x1411790A0),
            (0x144E1BD12, 0x141149F80),
            (0x144E1BD67, 0x141278800),
            (0x144E1BDA5, 0x144E20640),
            (0x144E1BDBC, 0x144E1D4D0),
            (0x144E1BDC9, 0x144E2D4B0),
            (0x144E1BE68, 0x141278800),
            (0x144E1BEA8, 0x144E20640),
            (0x144E1BEC3, 0x144E1D4D0),
            (0x144E1BEE5, 0x144E2E7E0),
            (0x144E1BF14, 0x1411C4430),
            (0x144E1C064, 0x14141A2A0),
            (0x144E1C094, 0x144E1A2A0),
            (0x144E1C0B2, 0x144E0C540),
            (0x144E1C0F3, 0x141504AA0),
            (0x144E1C12E, 0x144D19C10),
            (0x144E1C141, 0x141149F80),
            (0x144E1C188, 0x1411C4430),
            (0x144E1C191, 0x144D12910),
            (0x144E1C19D, 0x1467CA450),
        ],
        "expected_rip_targets": [
            (0x144E1B952, SECURITY_COOKIE),
            (0x144E1B9C0, CLASS_GLOBAL),
            (0x144E1C050, GC_BYTE),
        ],
        "expected_immediates": [
            (0x144E1BAC6, 0x10),
            (0x144E1BD76, 0x11),
        ],
    },
    {
        "name": "BCS_SearchModeSubsystem::HandleInteractPointRewardRejected",
        "short": "HandleInteractPointRewardRejected",
        "va": 0x144E1A480,
        "expected_extent_end": 0x144E1A692,
        "expected_insn_count": 135,
        "expected_fragments": [
            (0x144E1A480, 0x144E1A4AA),
            (0x144E1A4AA, 0x144E1A68B),
            (0x144E1A68B, 0x144E1A692),
        ],
        "expected_direct_calls": [
            (0x144E1A495, 0x144E19AD0),
            (0x144E1A4CC, 0x14141A2A0),
            (0x144E1A4EC, 0x14141A2A0),
            (0x144E1A4FB, 0x141502DF0),
            (0x144E1A51B, 0x144B0B300),
            (0x144E1A54F, 0x14113F360),
            (0x144E1A57C, 0x142F07690),
            (0x144E1A58D, 0x142FB0E70),
            (0x144E1A5A9, 0x141166460),
            (0x144E1A5C0, 0x141168230),
            (0x144E1A5DF, 0x14141A2A0),
            (0x144E1A600, 0x14141A2A0),
            (0x144E1A60E, 0x141502DF0),
            (0x144E1A62B, 0x1444D9BE0),
            (0x144E1A65E, 0x141179050),
            (0x144E1A672, 0x1411C4430),
        ],
        "expected_rip_targets": [
            (0x144E1A4A3, GC_BYTE),
            (0x144E1A4D1, GC_BYTE),
            (0x144E1A5B6, 0x146922B70),
            (0x144E1A5C9, 0x14756C100),
            (0x144E1A5D3, GC_BYTE),
            (0x144E1A5EF, GC_BYTE),
            (0x144E1A613, 0x144E1CC10),
        ],
        "expected_immediates": [
            (0x144E1A547, 0x408),
            (0x144E1A59C, 0x28),
            (0x144E1A64E, 0x10),
        ],
    },
]


def hx(v):
    if isinstance(v, bool):
        return v
    if isinstance(v, int):
        return "0x%x" % v
    if isinstance(v, (list, tuple)):
        return [hx(x) for x in v]
    if isinstance(v, dict):
        return {k: hx(x) for k, x in v.items()}
    return v


class PeImage:
    def __init__(self, path):
        self.path = Path(path)
        self.blob = self.path.read_bytes()
        self.size = len(self.blob)
        self.sha256 = hashlib.sha256(self.blob).hexdigest()
        self.pe = pefile.PE(data=self.blob, fast_load=True)
        self.base = int(self.pe.OPTIONAL_HEADER.ImageBase)
        self.sections = []
        for s in self.pe.sections:
            name = s.Name.rstrip(b"\0").decode("ascii", "replace")
            self.sections.append({
                "name": name,
                "va": self.base + int(s.VirtualAddress),
                "rva": int(s.VirtualAddress),
                "virtual_size": int(s.Misc_VirtualSize),
                "raw_ptr": int(s.PointerToRawData),
                "raw_size": int(s.SizeOfRawData),
                "characteristics": int(s.Characteristics),
            })
        self._pdata = None
        self._pdata_by_begin = None
        self.md = capstone.Cs(capstone.CS_ARCH_X86, capstone.CS_MODE_64)
        self.md.detail = True

    def section_of(self, va):
        for s in self.sections:
            span = max(s["virtual_size"], s["raw_size"])
            if s["va"] <= va < s["va"] + span:
                return s
        return None

    def raw_offset(self, va):
        s = self.section_of(va)
        if s is None:
            return None
        off = va - s["va"]
        if off < s["raw_size"]:
            return s["raw_ptr"] + off
        return None

    def read(self, va, n):
        off = self.raw_offset(va)
        if off is None:
            return b"\0" * n
        return self.blob[off:off + n]

    def in_raw(self, va):
        return self.raw_offset(va) is not None

    def pdata_entries(self):
        if self._pdata is None:
            entries = []
            dd = self.pe.OPTIONAL_HEADER.DATA_DIRECTORY[3]
            va = self.base + int(dd.VirtualAddress)
            size = int(dd.Size)
            raw = self.read(va, size)
            for i in range(0, len(raw) - 11, 12):
                b, e, u = struct.unpack_from("<III", raw, i)
                if b or e:
                    entries.append((self.base + b, self.base + e, self.base + u))
            entries.sort()
            self._pdata = entries
            self._pdata_by_begin = {b: (b, e, u) for b, e, u in entries}
        return self._pdata

    def pdata_entry(self, va):
        self.pdata_entries()
        return self._pdata_by_begin.get(va)

    def unwind_flags(self, unwind_va):
        raw = self.read(unwind_va, 4)
        if len(raw) < 4:
            return None
        return {
            "version": raw[0] & 7,
            "flags": (raw[0] >> 3) & 7,
            "prolog_size": raw[1],
            "code_count": raw[2],
            "frame_reg_offset": raw[3],
        }

    def function_extent(self, va):
        """Return (fragments, extent_end) following contiguous chained pdata entries."""
        entry = self.pdata_entry(va)
        if entry is None:
            return None, None
        fragments = [entry]
        end = entry[1]
        entries = self.pdata_entries()
        idx = entries.index(entry)
        while idx + 1 < len(entries):
            nb, ne, nu = entries[idx + 1]
            if nb != end:
                break
            flags = self.unwind_flags(nu)
            if not (flags and (flags["flags"] & 4)):  # UNW_FLAG_CHAININFO
                break
            fragments.append((nb, ne, nu))
            end = ne
            idx += 1
        return fragments, end

    def disassemble(self, begin, end):
        data = self.read(begin, end - begin)
        return list(self.md.disasm(data, begin))


def insn_rip_target(ins):
    if not ins.operands:
        return None
    for op in ins.operands:
        if op.type == cs_x86.X86_OP_MEM and op.mem.base == cs_x86.X86_REG_RIP:
            return (ins.address + ins.size + op.mem.disp) & 0xFFFFFFFFFFFFFFFF
    return None


def analyse_function(img, spec):
    va = spec["va"]
    fragments, extent_end = img.function_extent(va)
    if fragments is None:
        raise SystemExit("no pdata entry at 0x%x" % va)
    insns = img.disassemble(va, extent_end)
    direct_calls = []
    indirect_calls = []
    rip_refs = []
    immediates = []
    for ins in insns:
        is_branch = False
        if ins.mnemonic.startswith("call"):
            if ins.operands and ins.operands[0].type == cs_x86.X86_OP_IMM:
                target = ins.operands[0].imm & 0xFFFFFFFFFFFFFFFF
                callee = img.pdata_entry(target)
                callee_frags, callee_end = (img.function_extent(target)
                                            if callee else (None, None))
                direct_calls.append({
                    "site": ins.address,
                    "target": target,
                    "pdata_function": callee is not None,
                    "callee_extent_end": callee_end,
                    "callee_fragment_count": len(callee_frags) if callee_frags else 0,
                })
            else:
                indirect_calls.append({
                    "site": ins.address,
                    "text": ("%s %s" % (ins.mnemonic, ins.op_str)).strip(),
                    "bytes": ins.bytes.hex(),
                })
            is_branch = True
        if ins.mnemonic.startswith("j"):
            is_branch = True
        rt = insn_rip_target(ins)
        if rt is not None:
            sec = img.section_of(rt)
            in_raw = img.in_raw(rt)
            raw_bytes = img.read(rt, 16).hex() if in_raw else None
            rip_refs.append({
                "site": ins.address,
                "text": ("%s %s" % (ins.mnemonic, ins.op_str)).strip(),
                "bytes": ins.bytes.hex(),
                "target": rt,
                "target_section": sec["name"] if sec else None,
                "target_in_raw": in_raw,
                "target_raw_initial_16": raw_bytes,
            })
        for op in ins.operands:
            if op.type == cs_x86.X86_OP_IMM:
                immediates.append({
                    "site": ins.address,
                    "text": ("%s %s" % (ins.mnemonic, ins.op_str)).strip(),
                    "value": op.imm & 0xFFFFFFFFFFFFFFFF,
                    "branch": is_branch,
                })
    return {
        "name": spec["name"],
        "short": spec["short"],
        "va": va,
        "pdata_fragments": [
            {"begin": b, "end": e, "unwind": u,
             "unwind_flags": img.unwind_flags(u)}
            for b, e, u in fragments
        ],
        "extent_end": extent_end,
        "insn_count": len(insns),
        "first_insn_text": ("%s %s" % (insns[0].mnemonic, insns[0].op_str)).strip() if insns else None,
        "last_insn_text": ("%s %s" % (insns[-1].mnemonic, insns[-1].op_str)).strip() if insns else None,
        "direct_calls": direct_calls,
        "indirect_calls": indirect_calls,
        "rip_refs": rip_refs,
        "immediates": immediates,
    }


def describe_bytes_fact(img, va, length=16):
    sec = img.section_of(va)
    in_raw = img.in_raw(va)
    return {
        "va": va,
        "section": sec["name"] if sec else None,
        "rva": va - img.base,
        "in_raw": in_raw,
        "raw_initial_bytes": img.read(va, length).hex() if in_raw else None,
        "image_initial_bytes": img.read(va, length).hex(),
    }


def build_gc_global(img):
    writer_frags, writer_end = img.function_extent(GC_WRITER_FN)
    writer_insns = img.disassemble(GC_WRITER_FN, writer_end) if writer_end else []
    write_insn = next((i for i in writer_insns if i.address == GC_WRITER_SITE), None)
    read_insn = next((i for i in writer_insns if i.address == GC_SOURCE_READ_SITE), None)
    if write_insn is None or read_insn is None:
        raise SystemExit("GC writer instructions not found in 0x%x" % GC_WRITER_FN)
    write_target = insn_rip_target(write_insn)
    read_target = insn_rip_target(read_insn)
    if write_target != GC_BYTE or read_target != GC_SOURCE_BYTE:
        raise SystemExit("GC writer/source RIP target mismatch")
    return {
        "va": GC_BYTE,
        "image_state": describe_bytes_fact(img, GC_BYTE, 1),
        "image_initial_value": 0 if not img.in_raw(GC_BYTE) else img.read(GC_BYTE, 1)[0],
        "zero_fill_in_image": not img.in_raw(GC_BYTE),
        "writer": {
            "function_begin": GC_WRITER_FN,
            "function_extent_end": writer_end,
            "function_fragments": len(writer_frags),
            "site": GC_WRITER_SITE,
            "text": ("%s %s" % (write_insn.mnemonic, write_insn.op_str)).strip(),
            "bytes": write_insn.bytes.hex(),
            "target": write_target,
            "source_read": {
                "site": GC_SOURCE_READ_SITE,
                "text": ("%s %s" % (read_insn.mnemonic, read_insn.op_str)).strip(),
                "bytes": read_insn.bytes.hex(),
                "target": read_target,
                "target_fact": describe_bytes_fact(img, GC_SOURCE_BYTE, 1),
            },
        },
        "runtime_vectors_set_this_byte": True,
    }


def decode_utf16_at(img, va, max_bytes=256):
    if not img.in_raw(va):
        return None
    raw = img.read(va, max_bytes)
    out = bytearray()
    for i in range(0, len(raw) - 1, 2):
        unit = raw[i] | (raw[i + 1] << 8)
        if unit == 0:
            break
        out += struct.pack("<H", unit)
    try:
        return out.decode("utf-16le")
    except UnicodeDecodeError:
        return None


def build_facts(exe_path):
    img = PeImage(exe_path)
    functions = {}
    for spec in TARGETS:
        facts = analyse_function(img, spec)
        exp_direct = [(s, t) for s, t in spec["expected_direct_calls"]]
        got_direct = [(c["site"], c["target"]) for c in facts["direct_calls"]]
        if got_direct != exp_direct:
            raise SystemExit(
                "direct call edges mismatch for %s:\n  got=%s\n  exp=%s" % (
                    spec["short"],
                    [(hex(a), hex(b)) for a, b in got_direct],
                    [(hex(a), hex(b)) for a, b in exp_direct]))
        exp_rip = list(spec["expected_rip_targets"])
        got_rip = [(r["site"], r["target"]) for r in facts["rip_refs"]]
        if got_rip != exp_rip:
            raise SystemExit(
                "RIP refs mismatch for %s:\n  got=%s\n  exp=%s" % (
                    spec["short"],
                    [(hex(a), hex(b)) for a, b in got_rip],
                    [(hex(a), hex(b)) for a, b in exp_rip]))
        for site, val in spec["expected_immediates"]:
            hit = [i for i in facts["immediates"]
                   if i["site"] == site and i["value"] == val and not i["branch"]]
            if not hit:
                raise SystemExit(
                    "immediate mismatch for %s at 0x%x expected 0x%x" % (
                        spec["short"], site, val))
        functions[spec["short"]] = facts

    gc = build_gc_global(img)
    return {
        "schema": "p06_agent29_bytefacts_v1",
        "tool": "tools/rev/p06_agent29_probe.py",
        "exe": {
            "name": img.path.name,
            "size": img.size,
            "sha256": img.sha256,
            "image_base": img.base,
            "image_size": int(img.pe.OPTIONAL_HEADER.SizeOfImage),
            "headers_size": int(img.pe.OPTIONAL_HEADER.SizeOfHeaders),
            "section_count": len(img.sections),
            "pdata_entry_count": len(img.pdata_entries()),
        },
        "sections": img.sections,
        "functions": functions,
        "gc_global": gc,
        "notable_globals": {
            "soul_subsystem_class_global": describe_bytes_fact(img, CLASS_GLOBAL, 8),
            "security_cookie": describe_bytes_fact(img, SECURITY_COOKIE, 8),
            "mipd_literal_rdx": {
                **describe_bytes_fact(img, MIPD_LITERAL_RDX, 16),
                "utf16_string": decode_utf16_at(img, MIPD_LITERAL_RDX),
            },
            "hipr_vtable_1": describe_bytes_fact(img, 0x146922B70, 16),
            "hipr_vtable_2": describe_bytes_fact(img, 0x14756C100, 16),
        },
    }


def check_facts(facts):
    checks = []

    def ck(name, cond, detail=None):
        checks.append((name, bool(cond), detail))

    exe = facts["exe"]
    ck("exe_size", exe["size"] == EXE_SIZE, exe["size"])
    ck("exe_sha256", exe["sha256"] == EXE_SHA256, exe["sha256"])
    ck("section_count", exe["section_count"] == 8, exe["section_count"])
    ck("image_base", exe["image_base"] == 0x140000000, hex(exe["image_base"]))

    for spec in TARGETS:
        f = facts["functions"][spec["short"]]
        ck("%s_extent_end" % spec["short"],
           f["extent_end"] == spec["expected_extent_end"], hex(f["extent_end"]))
        ck("%s_insn_count" % spec["short"],
           f["insn_count"] == spec["expected_insn_count"], f["insn_count"])
        ck("%s_fragments" % spec["short"],
           [(x["begin"], x["end"]) for x in f["pdata_fragments"]]
           == spec["expected_fragments"], len(f["pdata_fragments"]))
        ck("%s_direct_calls" % spec["short"],
           [(c["site"], c["target"]) for c in f["direct_calls"]]
           == [(s, t) for s, t in spec["expected_direct_calls"]],
           len(f["direct_calls"]))
        ck("%s_rip_refs" % spec["short"],
           [(r["site"], r["target"]) for r in f["rip_refs"]]
           == list(spec["expected_rip_targets"]),
           len(f["rip_refs"]))

    gc = facts["gc_global"]
    ck("gc_global_va", gc["va"] == GC_BYTE, hex(gc["va"]))
    ck("gc_global_zero_fill", gc["zero_fill_in_image"] is True, gc["zero_fill_in_image"])
    ck("gc_global_image_initial_zero", gc["image_initial_value"] == 0,
       gc["image_initial_value"])
    ck("gc_writer_site", gc["writer"]["site"] == GC_WRITER_SITE,
       hex(gc["writer"]["site"]))
    ck("gc_writer_source_target", gc["writer"]["source_read"]["target"] == GC_SOURCE_BYTE,
       hex(gc["writer"]["source_read"]["target"]))

    # A few structural expectations that make the JSON self-checking without
    # hard-coding every byte in this script.
    mipd = facts["functions"]["MakeInteractPointData"]
    ck("mipd_indirect_call_count", len(mipd["indirect_calls"]) == 17,
       len(mipd["indirect_calls"]))
    ck("mipd_first_insn", mipd["first_insn_text"] == "mov qword ptr [rsp + 0x20], rbx",
       mipd["first_insn_text"])
    ck("mipd_last_insn", mipd["last_insn_text"] == "ret", mipd["last_insn_text"])
    rkid = facts["functions"]["RefreshKeyItemDisplays"]
    ck("rkid_indirect_call_count", len(rkid["indirect_calls"]) == 2,
       len(rkid["indirect_calls"]))
    hipr = facts["functions"]["HandleInteractPointRewardRejected"]
    ck("hipr_indirect_call_count", len(hipr["indirect_calls"]) == 1,
       len(hipr["indirect_calls"]))
    ck("mipd_literal_utf16_prefix",
       (facts["notable_globals"]["mipd_literal_rdx"]["utf16_string"] or "").startswith(
           "NewObject with empty name"),
       facts["notable_globals"]["mipd_literal_rdx"]["utf16_string"][:32]
       if facts["notable_globals"]["mipd_literal_rdx"]["utf16_string"] else None)
    return checks


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--exe", default=DEFAULT_EXE)
    repo_root = Path(__file__).resolve().parents[2]
    default_out = repo_root / "analysis" / "rev" / "p06_agent29_bytefacts.json"
    ap.add_argument("--out", default=str(default_out))
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--quiet", action="store_true")
    args = ap.parse_args(argv)

    facts = build_facts(args.exe)
    text = json.dumps(facts, indent=2, sort_keys=True) + "\n"
    out_path = Path(args.out)
    checks = check_facts(facts)
    failed_checks = [c for c in checks if not c[1]]

    if args.check:
        if not out_path.exists():
            print("FAIL --check: missing baseline %s" % out_path)
            return 1
        baseline = out_path.read_text(encoding="utf-8")
        if baseline != text:
            print("FAIL --check: %s differs from freshly probed PE facts" % out_path)
            return 1
    else:
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(text, encoding="utf-8")

    if not args.quiet:
        for spec in TARGETS:
            f = facts["functions"][spec["short"]]
            print("%-32s va=0x%x end=0x%x insns=%d direct=%d indirect=%d rip_refs=%d" % (
                spec["short"], f["va"], f["extent_end"], f["insn_count"],
                len(f["direct_calls"]), len(f["indirect_calls"]), len(f["rip_refs"])))
        print("exe sha256=%s size=%d sections=%d pdata=%d" % (
            facts["exe"]["sha256"], facts["exe"]["size"],
            facts["exe"]["section_count"], facts["exe"]["pdata_entry_count"]))
        print("gc_global 0x%x zero_fill=%s writer=0x%x source=0x%x" % (
            facts["gc_global"]["va"], facts["gc_global"]["zero_fill_in_image"],
            facts["gc_global"]["writer"]["site"],
            facts["gc_global"]["writer"]["source_read"]["target"]))
        print("checks=%d passed=%d failed=%d -> %s" % (
            len(checks), len(checks) - len(failed_checks), len(failed_checks), out_path))
        for name, ok, detail in failed_checks:
            print("  FAIL %s detail=%r" % (name, detail))
    if failed_checks:
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
